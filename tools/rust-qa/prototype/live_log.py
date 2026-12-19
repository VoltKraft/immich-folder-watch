"""Exercise the packaged worker's live history, profile binding and sanitized file diagnostics."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import queue
import subprocess
import tempfile
import threading
import time

from accepted_clock import FILENAME, ORIGINAL, SEED, digest, invoke, running_peer, state
from upload_new_stop import monitoring, stop, wait_report
from worker_flow import KEY, PHOTO, Peer


@contextmanager
def stream(argv, env):
    with subprocess.Popen(argv, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, encoding='utf-8') as child:
        events = queue.Queue()

        def read():
            try:
                for line in child.stdout:
                    events.put(json.loads(line))
            finally:
                events.put(None)

        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        try:
            yield child, events
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=8)
            reader.join(5)


def quiet(events):
    try:
        extra = events.get(timeout=1.3)
    except queue.Empty:
        return
    raise AssertionError(f'Unexpected idle log report: {extra!r}')


def history(worker, root, env):
    profile = root / 'history'
    argv = [worker, '--profile', profile]
    invoke(argv, env, 'describe')
    active = profile / 'active'
    logs = active / 'activity'
    logs.mkdir(exist_ok=True)
    header = b'Immich Folder Watch prototype activity v1\n'
    first = logs / 'immich-folder-watch-20991230.log'
    second = logs / 'immich-folder-watch-20991231.log'
    first.write_bytes(header + b'previous day\n')
    baseline = invoke(argv, env, 'logs')['activity']
    assert baseline[-1] == 'previous day'
    with stream([*argv, 'logs', '--follow'], env) as (child, events):
        assert events.get(timeout=8) == {'activity': baseline}
        quiet(events)
        second.write_bytes(header + b'complete line\npending \xc3')
        assert events.get(timeout=8) == {'activity': baseline + ['complete line']}
        quiet(events)
        with second.open('ab') as out:
            out.write(b'\xa4\n')
        full = baseline + ['complete line', 'pending ä']
        assert events.get(timeout=8) == {'activity': full}
        detached = root / 'original-active-directory'
        active.rename(detached)
        try:
            (active / 'activity').mkdir(parents=True, mode=0o700)
            (active / 'activity' / first.name).write_bytes(header + b'substitute\n')
            assert events.get(timeout=8) == {'activity': None}
            quiet(events)
        finally:
            active.rename(root / 'substitute-active-directory')
            detached.rename(active)
        assert events.get(timeout=8) == {'activity': full}
        child.stdin.close()
        assert child.wait(timeout=8) == 0 and events.get(timeout=8) is None
    with stream([*argv, 'logs', '--follow'], env) as (child, events):
        assert events.get(timeout=8) == {'activity': full}
        child.stdin.write('\n')
        child.stdin.flush()
        assert child.wait(timeout=8) == 0 and events.get(timeout=8) is None
    for flags in (['--follow', '--open'], ['--open', '--follow']):
        result = subprocess.run([*argv, 'logs', *flags], input='', env=env, text=True, capture_output=True, timeout=8)
        assert result.returncode != 0 and not result.stdout
    return dict(previousDay=baseline[-1], partialRecord='pending ä', noIdleDuplicates=True,
                rejectedReplacementDirectory=True, originalViewRecovered=True, eofAndEnterClosed=True)


def save_upload_source(argv, env, inbox, peer, **settings):
    draft = invoke(argv, env, 'describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                 allowInsecureHttp=True, apiKey=KEY,
                 sources=[dict(path=str(inbox), mode='uploadAll', extensions=['.jpg'])],
                 **settings)
    invoke(argv, env, 'save', draft)


def uploads_visible(report, expected, system_log_unavailable):
    """Wait for full upload records and require the selected log sink's exact outcome."""
    suffix = ' System log unavailable. Saved in this profile.' if system_log_unavailable else ''
    lines = [line.partition('[Information] Worker: ')[2] for line in report['activity']
             if 'Worker: Upload succeeded for ' in line]
    wanted = [message + suffix for message in expected]
    assert lines == wanted[:len(lines)], (lines, wanted)
    return len(lines) == len(wanted)


def live_batch(worker, root, env, system_log_unavailable):
    profile, inbox = root / 'batch-profile', root / 'Batch'
    inbox.mkdir()
    argv = [worker, '--profile', profile]
    with running_peer(0, KEY) as peer:
        save_upload_source(argv, env, inbox, peer, transferOrder='oldestFirst')
        for i, (name, data) in enumerate([('existing.jpg', SEED), (FILENAME, ORIGINAL)]):
            photo = inbox / name
            photo.write_bytes(data)
            os.utime(photo, (1_700_000_000 + i,) * 2)
        db = profile / 'active/sync-state.db'
        with stream([*argv, 'logs', '--follow'], env) as (reader, updates):
            assert updates.get(timeout=8)['activity']
            with monitoring(argv, env) as (watcher, reports):
                try:
                    assert peer.received.wait(18), 'The second upload did not reach the peer'
                    first_id, second_id = digest(SEED), digest(ORIGINAL)
                    initial, = state(db)['sync_entries']
                    assert initial['asset_id'] == first_id and watcher.poll() is None
                    first_line = f'Upload succeeded for {inbox / "existing.jpg"} (Album: , AssetId: {first_id}).'
                    snapshot = wait_report(updates, lambda r: uploads_visible(r, [first_line], system_log_unavailable), 8)
                    assert all(second_id not in line for line in snapshot['activity'])
                finally:
                    peer.release.set()
                done = wait_report(reports, lambda r: r['uploaded'] == 2, 15)
                assert not done['failed'] and stop(watcher) == 0
            second_line = f'Upload succeeded for {inbox / FILENAME} (Album: , AssetId: {second_id}).'
            wait_report(updates, lambda r: uploads_visible(r, [first_line, second_line], system_log_unavailable), 8)
            reader.stdin.close()
            assert reader.wait(timeout=8) == 0
        assert {row['asset_id'] for row in state(db)['sync_entries']} == {first_id, second_id}
        assert [p['id'] for p in peer.posts] == [first_id, second_id]
        return dict(firstId=first_id, secondId=second_id, firstVisibleDuringSecondUpload=True,
                    confirmedPhotos=2, successLines=2, systemLogUnavailable=system_log_unavailable)


class RefuseUpload(Peer):
    def do_POST(self):
        if self.path == '/api/assets':
            assert self.headers.get('x-api-key') == KEY
            body = self.rfile.read(int(self.headers['Content-Length']))
            assert PHOTO in body
            self.server.posts.append('refused')
            return self.respond(403, {})
        return self.request()


def file_errors(worker, root, env, old):
    profile, inbox = root / 'error-profile', root / 'Inbox'
    inbox.mkdir()
    photo = inbox / ('camera-' + KEY + '\u2028last.jpg')
    photo.write_bytes(PHOTO)
    argv = [worker, '--profile', profile]
    with running_peer(0, KEY, handler=RefuseUpload) as peer:
        save_upload_source(argv, env, inbox, peer, maxAttempts=1)
        expected = str(photo) if old else str(photo).replace(KEY, '[redacted]').replace('\u2028', ' ')
        observations = {}
        for action in ('scan', 'watch'):
            with stream([*argv, action, '--progress'], env) as (child, events):
                paths = []
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline:
                    event = events.get(timeout=max(0, deadline - time.monotonic()))
                    assert event is not None, (action, 'worker stopped before reporting the refused upload')
                    if transfer := event.get('transfer'):
                        paths.append(transfer['path'])
                    if event.get('failed'):
                        break
                else:
                    raise TimeoutError(f'{action} did not report the refused upload')
                assert paths and all(p == expected for p in paths), action
                assert event['failed'] == 1 and len(event['errors']) == 1
                assert event['syncError'] == event['errors'][0] and event['syncError'].startswith(expected)
                if action == 'watch':
                    child.stdin.write('stop\n')
                    child.stdin.flush()
                assert child.wait(timeout=8) == (1 if action == 'scan' else 0)
                observations[action] = dict(livePathContainedMarker=KEY in paths[0],
                                            errorContainedMarker=KEY in event['syncError'],
                                            errorContainedSeparator='\u2028' in event['syncError'])
        assert len(peer.posts) == 2 and photo.read_bytes() == PHOTO
    saved = invoke(argv, env, 'logs')['activity']
    errors = [line for line in saved if 'camera-' in line and '403' in line]
    assert errors and all('camera-[redacted] last.jpg' in line and KEY not in line and '\u2028' not in line for line in errors)
    return dict(observed=observations, savedErrorsMasked=True, filePreserved=True, refusedUploads=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--old-control', action='store_true', help='check the earlier unmasked CLI reports')
    modes.add_argument('--expect-system-log-unavailable', action='store_true',
                       help='require both upload lines to report the unavailable system log')
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='ifw-live-history-') as name:
        root = Path(name)
        env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
        env.update(HOME=name, XDG_CONFIG_HOME=str(root / 'config'),
                   XDG_DATA_HOME=str(root / 'data'), NO_PROXY='127.0.0.1')
        result = dict(workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(),
                      fileErrors=file_errors(worker, root, env, args.old_control))
        if not args.old_control:
            result['history'] = history(worker, root, env)
            result['batch'] = live_batch(worker, root, env, args.expect_system_log_unavailable)
        print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
