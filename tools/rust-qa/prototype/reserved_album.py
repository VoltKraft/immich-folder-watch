"""Follow a mapped Immich album through a reserved title, a watcher restart and recovery."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duplicate_album_titles as albums
from upload_new_stop import monitoring, stop, wait_report

FIRST_PATH = 'Holiday/first.jpg'
WAITING_PATH = 'Holiday/second.jpg'
RESERVED = '.ifw-internal-test'


def settings(worker, profile, media, peer, env):
    args = [worker, '--profile', profile]
    opened = subprocess.run([*args, 'describe'], capture_output=True, check=True, env=env, timeout=30)
    draft = albums.settings(json.loads(opened.stdout), media, peer)
    subprocess.run([*args, 'save'], input=json.dumps(draft).encode(), capture_output=True, check=True, env=env, timeout=30)


def verify_change(peer, profile, media, old, settle, restart):
    """Run the same transitions with a CLI process or the ordinary native desktop."""
    stages = {}

    def record(label, expected, originals, failed):
        observed = settle(label, failed)
        rows, clock = albums.state(profile)
        albums.verify_files(media, peer, rows, expected)
        files = {path.relative_to(media).as_posix() for path in media.rglob('*.jpg')}
        assert files == set(expected), (label, files, expected)
        assert sorted(peer.originals) == sorted(originals), (label, peer.originals, originals)
        assert not peer.mutations, (label, peer.mutations)
        assert all(not a['trashed'] for a in peer.assets.values())
        identities = {}
        for path in [*expected, 'Holiday']:
            info = (media / path).stat()
            assert info.st_ino
            identities[path] = [info.st_dev, info.st_ino]
        stages[label] = dict(rows=rows, fileIds=identities, clock=clock, downloaded=list(peer.originals),
                             albumQueries=observed)

    record('initial', albums.BEFORE, [albums.FIRST], False)
    peer.albums = {albums.LEFT: RESERVED, albums.FAMILY: 'Family'}
    peer.assets = {**peer.assets, albums.SECOND: albums.photo(albums.LEFT, 'second.jpg', albums.SECOND),
                   albums.CONTROL: albums.photo(albums.FAMILY, 'family.jpg', albums.CONTROL),
                   albums.ROOT: albums.photo(None, 'root.jpg', albums.ROOT)}
    during = albums.BEFORE if old else {**albums.BEFORE, **albums.UNRELATED}
    original_ids = list(during.values())
    record('reserved', during, original_ids, True)
    assert not (media / RESERVED).exists()
    if not old:
        # A reserved component must still be rejected before native separators are sanitized.
        for title in ('Trips/.ifw-internal-test', r'Trips\.ifw-internal-test'):
            peer.albums = {**peer.albums, albums.LEFT: title}
            record('embedded-' + ('slash' if '/' in title else 'backslash'), during, original_ids, True)
            assert not (media / 'Trips_.ifw-internal-test').exists()
    first, second = restart()
    assert first != second
    record('restartWithReservedTitle', during, original_ids, True)
    assert stages['restartWithReservedTitle']['rows'] == stages['reserved']['rows']
    assert stages['restartWithReservedTitle']['clock'] == stages['reserved']['clock']
    peer.albums = {**peer.albums, albums.LEFT: 'Holiday'}
    recovered = {**albums.BEFORE, **albums.UNRELATED, WAITING_PATH: albums.SECOND}
    record('restoredTitle', recovered, list(recovered.values()), False)
    for stage in stages.values():
        for path in ('Holiday', FIRST_PATH):
            assert stage['fileIds'][path] == stages['initial']['fileIds'][path]
        assert stage['rows'][FIRST_PATH] == stages['initial']['rows'][FIRST_PATH]
    for path in during:
        assert stages['restoredTitle']['rows'][path] == stages['reserved']['rows'][path]
        assert stages['restoredTitle']['fileIds'][path] == stages['reserved']['fileIds'][path]
    assert peer.assets[albums.FIRST]['album'] == peer.assets[albums.SECOND]['album'] == albums.LEFT
    assert peer.assets[albums.CONTROL]['album'] == albums.FAMILY and peer.assets[albums.ROOT]['album'] is None
    return dict(control=old, stages=stages, watcherPids=[first, second], albumId=albums.LEFT,
                remoteMutations=list(peer.mutations), memberships={k:v['album'] for k,v in peer.assets.items()})


def trial(worker, home, old):
    profile, media = home / 'profile', home / 'mirror'
    media.mkdir()
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    with albums.running_peer() as peer, ExitStack() as children:
        settings(worker, profile, media, peer, env)
        argv = [str(worker), '--profile', str(profile)]
        proc, reports = children.enter_context(monitoring(argv, env))

        def restart():
            nonlocal proc, reports
            first = proc.pid
            stop(proc)
            proc, reports = children.enter_context(monitoring(argv, env))
            return first, proc.pid

        def settle(label, failed):
            start = peer.album_reads
            report = wait_report(reports, lambda r: peer.album_reads >= start + 6
                                 and bool(r['failed']) == failed and not r['pending'], timeout=45)
            assert not report['uploaded'], (label, report)
            return peer.album_reads - start

        result = verify_change(peer, profile, media, old, settle, restart)
        stop(proc)
        result['workerSha256'] = albums.duplicate_names.digest(worker.read_bytes())
        return result


def protected_files(worker, home):
    """Check withheld destructive work and the original directory witness in a live process."""
    profile, media = home / 'guard-profile', home / 'guard-mirror'
    media.mkdir()
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    guard = 'protected-root-original'
    watched = media / 'Holiday'
    prior = watched / 'first.jpg'
    held = media / 'protected.jpg'
    with albums.running_peer() as peer:
        peer.assets[guard] = albums.photo(None, held.name, guard)
        settings(worker, profile, media, peer, env)
        with monitoring([str(worker), '--profile', str(profile)], env) as (proc, reports):
            def rounds(failed):
                start = peer.album_reads
                wait_report(reports, lambda r: peer.album_reads >= start + 6
                            and bool(r['failed']) == failed and not r['pending'], timeout=45)

            rounds(False)
            rows, clock = albums.state(profile)
            albums.verify_files(media, peer, rows, {**albums.BEFORE, held.name:guard})
            directory_id, photo_id, guard_id = [p.stat() for p in (watched, prior, held)]
            peer.albums = {albums.LEFT: r'Trips\.ifw-internal-test'}
            rounds(True)
            peer.assets[guard]['trashed'] = True
            # The former folder and the title as a flattened path are both unsafe upload destinations.
            stale = watched / 'local.jpg'
            flat = media / 'Trips_.ifw-internal-test'
            flat.mkdir()
            during_flat = flat / 'injected.jpg'
            for path in (stale, during_flat):
                path.write_bytes(b'local photo for ' + path.name.encode())
            root_upload = media / 'permitted.jpg'
            upload = b'new photo at the library root'
            peer.allowed_uploads = {root_upload.name: (upload, None)}
            root_upload.write_bytes(upload)
            rounds(True)
            current, during_clock = albums.state(profile)
            uploaded_id = 'uploaded-' + root_upload.name
            assert set(current) == {FIRST_PATH, held.name, root_upload.name}
            assert current[root_upload.name][1] == uploaded_id and peer.assets[uploaded_id]['bytes'] == upload
            assert all(current[key] == row for key, row in rows.items())
            assert os.path.samestat(guard_id, held.stat()) and held.read_bytes() == peer.assets[guard]['bytes']
            assert all(p.read_bytes() == b'local photo for ' + p.name.encode() for p in (stale, during_flat))
            permitted_mutations = [['POST', root_upload.name, albums.duplicate_names.digest(upload)]]
            assert peer.mutations == permitted_mutations, peer.mutations
            assert guard not in peer.details
            for path in (stale, during_flat):
                path.unlink()
            flat.rmdir()
            peer.assets[guard]['trashed'] = False
            peer.albums = {albums.LEFT:'Recovered'}
            rounds(False)
            expected = media / 'Recovered' / 'first.jpg'
            final, final_clock = albums.state(profile)
            assert set(final) == {'Recovered/first.jpg', held.name, root_upload.name}, final
            assert final['Recovered/first.jpg'][1:3] == [albums.FIRST, 'Recovered']
            assert expected.read_bytes() == peer.assets[albums.FIRST]['bytes']
            assert os.path.samestat(directory_id, expected.parent.stat()) and os.path.samestat(photo_id, expected.stat())
            assert os.path.samestat(guard_id, held.stat()) and final[held.name] == rows[held.name]
            assert not watched.exists() and peer.mutations == permitted_mutations
            assert sorted(peer.originals) == sorted([albums.FIRST, guard])
            stop(proc)
            assert albums.state(profile) == (final, final_clock)
        return dict(watcherPid=proc.pid, renamedAlbumId=albums.LEFT, before=rows, during=current, restored=final,
                    clocks=[clock,during_clock,final_clock], retainedGuardFileId=guard_id.st_ino,
                    reusedDirectoryId=directory_id.st_ino, reusedFileId=photo_id.st_ino,
                    remoteMutations=peer.mutations, originals=peer.originals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--old', action='store_true', help='observe the whole-source refusal at 32bf9ce')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as name:
        worker = args.worker.resolve(strict=True)
        result = trial(worker, Path(name), args.old)
        if not args.old:
            import reserved_album_restart
            import reserved_album_retry
            import reserved_album_refresh
            import reserved_album_owned
            result['guards'] = protected_files(worker, Path(name))
            result['coldRestart'] = reserved_album_restart.verify(worker, Path(name))
            result['liveRetries'] = reserved_album_retry.verify(worker, Path(name))
            result['folderChanges'] = reserved_album_refresh.verify(worker, Path(name))
            result['ownedReplacement'] = reserved_album_owned.verify(worker, Path(name))
        print(json.dumps(result, indent=2))
