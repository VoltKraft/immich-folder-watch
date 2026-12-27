"""Edit an album download between publication and the first SQLite mapping on Linux."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from accepted_clock import ALBUM, KEY, ClockPeer, digest, identity, invoke, running_peer, state
from download_clock import publish


NAME = 'published.jpg'
ORIGINAL = b'\xff\xd8remote original\xff\xd9'
EDIT = b'\xff\xd8locally edited original with different length\xff\xd9'
SAME_LENGTH = ORIGINAL.replace(b'remote', b'edited')
ORIGINAL_DATE = '2026-02-02T04:05:06.0000000Z'
EDIT_SECONDS = 1772859967  # 2026-03-07 05:06:07 UTC


class PublicationPeer(ClockPeer):
    expected_photos = ((NAME, ORIGINAL), (NAME, EDIT), (NAME, SAME_LENGTH))


def edit(path, payload, preserve_time, replace=False):
    """Change content and verify which fingerprint fields actually changed."""
    before = identity(path)
    target = path.with_suffix('.tmp') if replace else path
    target.write_bytes(payload)
    stamp = before[2] if preserve_time else EDIT_SECONDS * 1_000_000_000
    os.utime(target, ns=(stamp, stamp))
    if replace:
        target.replace(path)
    current = identity(path)
    assert (current[:2] != before[:2]) == replace
    assert (current[2] == before[2]) == preserve_time and current[2] == stamp
    assert before[3] == digest(ORIGINAL) and current[3] == digest(payload) != before[3]
    assert (path.stat().st_size == len(ORIGINAL)) == (payload == SAME_LENGTH)
    return current


def download(argv, env, hook, photo, db, mode, payload, preserve_time):
    """Pause only the downloading process after the real destination directory sync."""
    gate, child = socket.socketpair()
    with gate, child:
        gate.settimeout(30)
        delayed = dict(env, LD_PRELOAD=str(hook), IFW_QA_CHANNEL=str(child.fileno()),
                       IFW_QA_MEDIA=str(photo.parent))
        with subprocess.Popen([*argv, 'scan'], env=delayed, pass_fds=(child.fileno(),),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
            child.close()
            try:
                assert gate.recv(1) == b'P', 'Missed the directory sync after publication'
                assert photo.read_bytes() == ORIGINAL and not state(db)['sync_entries']
                if mode in ('during', 'replace'):
                    expected = edit(photo, payload, preserve_time, replace=mode == 'replace')
                else:
                    expected = identity(photo)
                gate.sendall(b'R')
                stdout, stderr = proc.communicate(timeout=40)
            finally:
                if proc.poll() is None:
                    proc.kill()
            if mode == 'replace':
                assert proc.returncode == 1, (stdout, stderr)
                assert json.loads(stderr) == {'error': 'scan ended with pending or failed files'}
            else:
                assert proc.returncode == 0 and not stderr, (stdout, stderr)
            return json.loads(stdout), expected


def trial(worker, hook, mode, fields='both'):
    assert fields in ('both', 'size', 'mtime', 'neither')
    payload = SAME_LENGTH if fields in ('mtime', 'neither') else EDIT
    preserve_time = fields in ('size', 'neither')
    with tempfile.TemporaryDirectory() as work, running_peer(0, KEY, handler=PublicationPeer) as peer:
        root = Path(work).resolve()
        media = root / 'media'
        media.mkdir()
        photo = media / NAME
        db = root / 'profile/active/sync-state.db'
        argv = [str(worker), '--profile', str(root / 'profile')]
        env = dict(HOME=str(root), PATH=os.defpath, LANG='C.UTF-8', NO_PROXY='127.0.0.1')
        asset = publish(peer, NAME, ORIGINAL, ORIGINAL_DATE)
        draft = invoke(argv, env, 'describe')
        invoke(argv, env, 'save', dict(draft, serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
               allowInsecureHttp=True, apiKey=KEY, batchIntervalSeconds=1, maxAttempts=1,
               sources=[dict(path=str(media), mode='sync', albumName=ALBUM, extensions=['.jpg'])]))

        report, expected = download(argv, env, hook, photo, db, mode, payload, preserve_time)
        initial = state(db)
        assert identity(photo) == expected and peer.reads == [asset] and not peer.posts
        assert peer.assets[asset][0] == ORIGINAL and not peer.unexpected
        if mode == 'replace':
            assert report['failed'] == 1 and not report['downloaded'] and not initial['sync_entries'], report
            assert any('published download changed identity' in e for e in report['errors']), report
            return dict(refused=True, retained=expected[-1])

        assert report['downloaded'] == 1 and not report['failed'], report
        if mode == 'after':
            expected = edit(photo, payload, preserve_time)
        # Both restarts are ordinary processes without the sync observer.
        resumed = invoke(argv, env, 'scan')
        after = state(db)
        quiet = invoke(argv, env, 'scan')
        original, = initial['sync_entries']
        assert (original['asset_id'], original['direction'], original['status']) == (asset, 1, 0)
        assert (original['file_size'], original['last_write_time_utc']) == (
            len(ORIGINAL), ORIGINAL_DATE.replace('Z', '+00:00')), (mode, original, resumed, peer.posts)
        # Equal fingerprints are a comparison with the historical fast path.
        changed = mode != 'unchanged' and fields != 'neither'
        assert (resumed['uploaded'], resumed['unchanged']) == (int(changed), int(not changed)), resumed
        assert (quiet['uploaded'], quiet['unchanged']) == (0, 1), quiet
        for scan in (resumed, quiet):
            assert not any(scan[k] for k in ('downloaded', 'failed', 'pending')), scan
        assert identity(photo) == expected and state(db) == after
        assert peer.assets[asset][0] == ORIGINAL and not peer.unexpected
        row, = after['sync_entries']
        if changed:
            post, = peer.posts
            assert post['httpStatus'] == 201 and post['id'] == digest(payload)
            assert peer.assets[post['id']][0] == payload and peer.members == {asset, post['id']}
            assert (row['asset_id'], row['direction'], row['status'], row['file_size']) == (post['id'], 0, 0, len(payload))
            assert resumed['lastSuccessfulSync'] > report['lastSuccessfulSync']
        else:
            assert after == initial and not peer.posts and peer.members == {asset}
        return dict(uploaded=len(peer.posts), local=expected[-1], mapped=row['asset_id'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--metadata', action='store_true', help='compare single-field edits and equal fingerprints')
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    if sys.platform != 'linux' or not __debug__:
        parser.error('Use Linux with Python assertions enabled')
    with tempfile.TemporaryDirectory() as area:
        hook = Path(area).resolve() / 'download_publication_sync.so'
        source = Path(__file__).with_name('download_publication_sync.c')
        subprocess.run(['cc', '-shared', '-fPIC', '-Wall', '-Wextra', '-Werror', '-o', hook, source, '-ldl'],
                       check=True, timeout=30)
        print(json.dumps(dict(workerSha256=digest(worker.read_bytes()))), flush=True)
        if args.metadata:
            for fields in ('size', 'mtime', 'neither'):
                for mode in ('after', 'during'):
                    print(json.dumps(dict(field=fields, mode=mode, **trial(worker, hook, mode, fields))), flush=True)
        else:
            for mode in ('unchanged', 'after', 'replace', 'during'):
                print(json.dumps({mode: trial(worker, hook, mode)}), flush=True)


if __name__ == '__main__':
    main()
