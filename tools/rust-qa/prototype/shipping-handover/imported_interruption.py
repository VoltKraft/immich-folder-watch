"""Kill a fresh Linux worker after reservation or first backup publication, before removing expired rows."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from first_claim import locked, snapshot
from imported_tombstone import HOLD, album_peer, database_family, mapping, stopped_history, trial


MARKER = 'import-mapping-checkpoint-v1.json'
LINKS = {
    'snapshot-links': ('snapshot.partial', 'snapshot.db'),
    'manifest-links': ('recovery.partial', 'recovery.manifest'),
}


def digest(path):
    with path.open('rb') as binary:
        return hashlib.file_digest(binary, 'sha256').hexdigest()


def wait_stopped(child, worker):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        info = os.waitid(os.P_PID, child.pid, os.WSTOPPED | os.WEXITED | os.WNOWAIT | os.WNOHANG)
        if info is not None:
            assert info.si_pid == child.pid and info.si_code == os.CLD_STOPPED, (info.si_code, info.si_status)
            assert info.si_status == signal.SIGSTOP
            assert Path(f'/proc/{child.pid}/exe').samefile(worker)
            return
        time.sleep(0.01)
    raise TimeoutError('No matching backup publication in this private worker')


def incomplete(directory, cut):
    """Capture each name and identity before process loss and compare on each restart."""
    linked = LINKS.get(cut, ())
    names = {'snapshot.db', *linked}
    if cut == 'manifest-links':
        names.add('config.yaml')
    assert {item.name for item in directory.iterdir()} == names
    info = directory.lstat()
    assert stat.S_ISDIR(info.st_mode)
    members = {}
    for name in sorted(names):
        item = directory/name
        meta = item.lstat()
        assert stat.S_ISREG(meta.st_mode) and meta.st_nlink == (2 if name in linked else 1)
        assert meta.st_size > 0
        if name.startswith('recovery.'):
            assert meta.st_size == 132
        members[name] = dict(device=meta.st_dev, inode=meta.st_ino, links=meta.st_nlink, sha256=digest(item))
    if linked:
        assert members[linked[0]] == members[linked[1]]
    return dict(device=info.st_dev, inode=info.st_ino, members=members)


def verify_seal(directory, profile_id, old):
    assert {p.name for p in directory.iterdir()} == {'recovery.manifest', 'snapshot.db', 'config.yaml'}
    data = (directory/'recovery.manifest').read_bytes()
    assert len(data) == 132 and data[:8] == b'IFWREC01' and data[16:48].hex() == profile_id
    assert data[48:52] == bytes([1, 7, 0, 0])
    sequence = int.from_bytes(data[8:16], 'big')
    assert directory.name == f'ifw-backup-{sequence:016x}'
    for offset, name in ((52, 'config.yaml'), (92, 'snapshot.db')):
        member = directory/name
        assert member.stat().st_nlink == 1 and member.stat().st_size == int.from_bytes(data[offset:offset+8], 'big')
        assert digest(member) == data[offset+8:offset+40].hex()
    assert mapping(directory/'snapshot.db') == old
    return sequence


def run_case(home, worker, observer, cut, control, *, replace=False, partial_control=False, wal=False, large=False):
    partial = cut == 'snapshot' or cut in LINKS
    assert not replace or ((cut == 'reserved' or partial) and not control)
    retained_copy = None
    after_loss = None
    restarts = 0

    def interrupt(worker, env, profile, profile_id, receipt, peer, old):
        nonlocal verify_restart, retained_copy, after_loss, restore_original
        marker, backup_root = profile/MARKER, profile/'backups'
        assert not marker.exists() and not any(backup_root.iterdir())
        database = profile/'active/sync-state.db'
        initial = database.stat()
        identity = initial.st_dev, initial.st_ino
        if large:
            assert initial.st_size > 128 * 1024**2
            history = stopped_history(database)
        reads = peer.album_reads
        target = profile if cut == 'reserved' else backup_root
        injected = dict(env, LD_PRELOAD=str(observer), IFW_QA_WORKER=str(worker),
                        IFW_QA_DIRECTORY=str(target), IFW_QA_CUT=cut)
        with subprocess.Popen([worker, 'scan'], env=injected, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as child:
            try:
                wait_stopped(child, worker)
                assert locked(profile)
                if control:
                    assert cut == 'sealed' and not marker.exists()
                else:
                    before = json.loads(marker.read_bytes())
                    sequence = before['sequence']
                    assert type(sequence) is int and sequence > 0
                    assert before == dict(profile=profile_id, donor=receipt['sourceGeneration'],
                                          sequence=sequence, reserved=True)
                    assert before['reserved'] is True
                if cut == 'reserved':
                    assert not any(backup_root.iterdir())
                else:
                    generation, = backup_root.iterdir()
                    if partial:
                        assert generation.name == f'ifw-backup-{sequence:016x}'
                        retained_copy = incomplete(generation, cut)
                    else:
                        assert (generation/'recovery.manifest').stat().st_nlink == 1
            finally:
                if child.poll() is None:
                    child.kill()
                child.wait(timeout=10)
            assert child.returncode == -signal.SIGKILL
        assert not locked(profile) and peer.album_reads == reads and not peer.uploads
        current = database.stat()
        assert identity == (current.st_dev, current.st_ino)
        assert digest(database) == receipt['stagedDatabase']['sync-state.db']['sha256']
        if wal:
            after_loss = database_family(database.parent)
            assert mapping(database, main_only=True) == old
        assert mapping(database) == old
        if large:
            assert stopped_history(database) == history
            marker_stat = marker.stat()
            if partial:
                assert stopped_history(generation/'snapshot.db') == history
                if cut == 'manifest-links':
                    assert digest(generation/'config.yaml') == receipt['configSha256']
        sealed_before = None
        if cut == 'sealed':
            actual = verify_seal(generation, profile_id, old)
            if large:
                assert stopped_history(generation/'snapshot.db') == history
                assert digest(generation/'config.yaml') == receipt['configSha256']
            if control:
                sequence = actual
            assert sequence == actual
            sealed_before = snapshot(backup_root)
        if replace:
            retained_db = home/'before-replacement.db'
            database.rename(retained_db)
            shutil.copyfile(retained_db, database)
            database.chmod(0o600)
            assert not database.samefile(retained_db) and digest(database) == digest(retained_db)
            replacement_id = database.stat().st_ino
            if cut == 'reserved':
                assert not any(backup_root.iterdir())

        def verify(*, restored=False):
            nonlocal restarts
            if not restored:
                restarts += 1
            saved = backup_root/f'ifw-backup-{sequence:016x}'
            if control:
                assert not marker.exists()
            else:
                after = json.loads(marker.read_bytes())
                assert all(after[k] == before[k] for k in ('profile', 'donor', 'sequence'))
                if large:
                    assert after == before and os.path.samestat(marker_stat, marker.stat())
                    assert digest(profile/'active/config.yaml') == receipt['configSha256']
            if partial:
                previous, = [p for p in backup_root.iterdir() if p.lstat().st_ino == retained_copy['inode']]
                assert (previous == saved) == (replace or partial_control)
                assert incomplete(previous, cut) == retained_copy
                assert mapping(previous/'snapshot.db') == old
                if partial_control:
                    return
            if replace:
                assert saved.exists() == partial
                assert (displaced if restored else database).stat().st_ino == replacement_id
                original = database if restored else retained_db
                assert os.path.samestat(initial, original.stat())
                if not restored:
                    assert digest(original) == receipt['stagedDatabase']['sync-state.db']['sha256']
                assert mapping(database) == old
                return
            assert verify_seal(saved, profile_id, old) == sequence
            if sealed_before is not None:
                retained = snapshot(backup_root)
                assert all(retained[k] == v for k, v in sealed_before.items())

        verify_restart = verify
        if replace and large:
            displaced = home/'displaced'/database.name

            def restore(call):
                # The refused starts created their own startup backups. Keep both
                # generations. Restoring one inode cannot discard that history.
                reserved = backup_root/f'ifw-backup-{sequence:016x}'
                previous = [p for p in backup_root.iterdir() if p != reserved]
                assert len(previous) == 2
                for folder in previous:
                    assert verify_seal(folder, profile_id, old) > sequence
                    assert stopped_history(folder/'snapshot.db') == history
                    assert digest(folder/'config.yaml') == receipt['configSha256']
                protected = snapshot(backup_root)
                replacement = database_family(database.parent)
                assert set(replacement) <= {database.name + ext for ext in ('', '-wal', '-shm')}
                displaced.parent.mkdir(mode=0o700)
                for name in replacement:
                    (database.parent/name).rename(displaced.parent/name)
                retained_db.rename(database)
                assert os.path.samestat(initial, database.stat())
                assert digest(database) == receipt['stagedDatabase']['sync-state.db']['sha256']
                assert stopped_history(database) == history
                report = call('scan', refused=True)
                assert report['failed'] and any(HOLD in error for error in report['errors'])
                assert not any(report[k] for k in ('uploaded', 'downloaded', 'pending'))
                verify(restored=True)
                observed = snapshot(backup_root)
                assert all(observed[k] == v for k, v in protected.items())
                assert database_family(displaced.parent) == replacement
                return dict(originalIdentityRestored=True, priorSealsPreserved=len(previous),
                            displacedFamily=replacement, stillHeld=True,
                            uploaded=report['uploaded'], failed=report['failed'])

            restore_original = restore

    verify_restart = restore_original = None
    with album_peer() as peer:
        result = trial(home, worker, peer, save=False, extra_tick=False, control=control,
                       intervention='after-reservation' if replace or partial_control else None,
                       interrupt=interrupt, after_scan=lambda: verify_restart(), wal=wal, large=large,
                       restore_original=(lambda call: restore_original(call)) if replace and large else None)
    if wal:
        assert after_loss == result['walImport']['staged'], after_loss
        result['walImport']['afterLoss'] = after_loss
    assert restarts == 2
    return dict(result, interruptedAfter=cut, stoppedWithWriter=True, killedBeforeExpiry=True,
                firstBackupPresentAtLoss=cut == 'sealed', reservationMatchedAfterRestart=not control,
                partialGenerationPreserved=partial, retainedCopy=retained_copy, verifiedRestarts=restarts,
                firstGenerationVerified=not (replace or partial_control), replacementDeniedReservedSequence=replace,
                noTransferBeforeLoss=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('observer', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--wal', action='store_true',
                      help='run both link stops with a committed WAL donor and both database identities')
    mode.add_argument('--links-control', action='store_true', help='require refusal with both backup names present')
    mode.add_argument('--snapshot-control', action='store_true', help='require refusal after an unsealed copy')
    mode.add_argument('--control', action='store_true', help='require missing provenance after the old first seal')
    parser.add_argument('--large', action='store_true',
                        help='with --wal, test a large donor at reservation, both hard-link stops and publication')
    args = parser.parse_args()
    if args.large and not args.wal:
        parser.error('--large requires --wal')
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace and keep Python assertions enabled.')
    worker, observer = args.worker.resolve(strict=True), args.observer.resolve(strict=True)
    result = dict(workerSha256=digest(worker), observerSha256=digest(observer), control=args.control)
    result.update(snapshotControl=args.snapshot_control, linksControl=args.links_control)
    if args.control:
        cases = ('sealed',)
    elif args.snapshot_control:
        cases = ('snapshot',)
    elif args.links_control:
        cases = tuple(LINKS)
    elif args.large:
        result['largeWal'] = True
        cases = ('reserved', 'sealed', 'replaced', *LINKS, *(cut + '-replaced' for cut in LINKS))
    elif args.wal:
        cases = (*LINKS, *(cut + '-replaced' for cut in LINKS))
    else:
        cases = ('reserved', 'sealed', 'replaced', 'snapshot', 'snapshot-replaced',
                 *LINKS, *(cut + '-replaced' for cut in LINKS))
    for label in cases:
        with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
            cut = 'reserved' if label == 'replaced' else label.removesuffix('-replaced')
            result[label] = run_case(Path(tmp), worker, observer, cut, args.control,
                                     replace=label.endswith('replaced'),
                                     partial_control=args.snapshot_control or args.links_control, wal=args.wal,
                                     large=args.large)
    print(json.dumps(result, indent=2))
