"""Kill a fresh Linux worker after reservation or first backup publication, before removing expired rows."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from first_claim import locked, snapshot
from imported_tombstone import album_peer, mapping, trial


MARKER = 'import-mapping-checkpoint-v1.json'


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
    raise TimeoutError('No matching directory flush in this private worker')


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


def run_case(home, worker, observer, cut, control, *, replace=False, partial_control=False):
    assert not replace or (cut in ('reserved', 'snapshot') and not control)
    def interrupt(worker, env, profile, profile_id, receipt, peer, old):
        nonlocal verify_restart
        marker, backup_root = profile/MARKER, profile/'backups'
        assert not marker.exists() and not any(backup_root.iterdir())
        database = profile/'active/sync-state.db'
        initial = database.stat()
        identity = initial.st_dev, initial.st_ino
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
                    if cut == 'snapshot':
                        image, = generation.iterdir()
                        assert image.name == 'snapshot.db' and image.stat().st_nlink == 1
                        original_inode = generation.stat().st_ino
                        image_inode, image_hash = image.stat().st_ino, digest(image)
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
        assert mapping(database) == old
        sealed_before = None
        if cut == 'sealed':
            actual = verify_seal(generation, profile_id, old)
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

        def verify():
            saved = backup_root/f'ifw-backup-{sequence:016x}'
            if control:
                assert not marker.exists()
            else:
                after = json.loads(marker.read_bytes())
                assert all(after[k] == before[k] for k in ('profile', 'donor', 'sequence'))
            if cut == 'snapshot':
                previous, = [p for p in backup_root.iterdir() if p.stat().st_ino == original_inode]
                assert (previous == saved) == (replace or partial_control)
                item, = previous.iterdir()
                assert item.name == 'snapshot.db' and item.stat().st_ino == image_inode
                assert digest(item) == image_hash and mapping(item) == old
                if partial_control:
                    return
            if replace:
                assert saved.exists() == (cut == 'snapshot')
                assert database.stat().st_ino == replacement_id
                assert retained_db.stat().st_ino == initial.st_ino
                assert digest(retained_db) == receipt['stagedDatabase']['sync-state.db']['sha256']
                assert mapping(database) == old
                return
            assert verify_seal(saved, profile_id, old) == sequence
            if sealed_before is not None:
                retained = snapshot(backup_root)
                assert all(retained[k] == v for k, v in sealed_before.items())

        verify_restart = verify

    verify_restart = None
    with album_peer() as peer:
        result = trial(home, worker, peer, save=False, extra_tick=False, control=control,
                       intervention='after-reservation' if replace or partial_control else None, interrupt=interrupt)
    assert verify_restart is not None
    verify_restart()
    return dict(result, interruptedAfter=cut, stoppedWithWriter=True, killedBeforeExpiry=True,
                firstBackupPresentAtLoss=cut == 'sealed', reservationMatchedAfterRestart=not control,
                partialGenerationPreserved=cut == 'snapshot',
                firstGenerationVerified=not (replace or partial_control), replacementDeniedReservedSequence=replace,
                noTransferBeforeLoss=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('observer', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--snapshot-control', action='store_true', help='require refusal after an unsealed copy')
    mode.add_argument('--control', action='store_true', help='require missing provenance after the old first seal')
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace and keep Python assertions enabled.')
    worker, observer = args.worker.resolve(strict=True), args.observer.resolve(strict=True)
    result = dict(workerSha256=digest(worker), observerSha256=digest(observer), control=args.control)
    result['snapshotControl'] = args.snapshot_control
    cases = ('reserved', 'sealed', 'replaced', 'snapshot', 'snapshot-replaced')
    for label in (('sealed',) if args.control else ('snapshot',) if args.snapshot_control else cases):
        with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
            cut = 'reserved' if label == 'replaced' else label.removesuffix('-replaced')
            result[label] = run_case(Path(tmp), worker, observer, cut, args.control,
                                     replace=label.endswith('replaced'), partial_control=args.snapshot_control)
    print(json.dumps(result, indent=2))
