"""Compare saved activity with the configured file sink at three logging levels."""
import argparse
import json
import os
from pathlib import Path
import tempfile

from accepted_clock import ALBUM, KEY, SEED, digest, invoke, run_trial, running_peer, state
from download_clock import publish


def messages(lines):
    marker = ' [Information] Worker: '
    entries = []
    for line in lines:
        _, found, message = line.partition(marker)
        if found and message.startswith(('Upload succeeded for ', 'Downloaded asset ')):
            entries.append(message)
    return entries


def recovery(worker, mode, control):
    with tempfile.TemporaryDirectory() as work, running_peer(0, KEY) as peer:
        root = Path(work).resolve()
        profile = root / 'profile'
        case = run_trial(worker, profile, root / 'seed', peer, mode=mode, cleanup=False, expected='atomic')
        # The fixture has stopped the original watcher, retried the transfer
        # with a new process and completed a further scan of unchanged files.
        activity = invoke([str(worker), '--profile', str(profile)], os.environ, 'logs')['activity']
        entries = messages(activity)
        expected = []
        for row in case['recovered']['sync_entries']:
            if not control and row['direction'] == 0:
                path = Path(row['source_path']) / row['relative_path']
                expected.append(f"Upload succeeded for {path} (Album: {row['album_name'] or ''}, AssetId: {row['asset_id']}).")
        assert len(entries) == len(expected) and all(sum(e.startswith(m) for e in entries) == 1 for m in expected)
        return dict(mode=mode, acceptedId=case['assetId'], responses=[p['httpStatus'] for p in case['posts']],
                    successEntries=entries, unchangedAfterRestart=case['quietRestart']['unchanged'])


def trial(worker, level, control):
    with tempfile.TemporaryDirectory() as work, running_peer(0, KEY) as peer:
        root = Path(work).resolve()
        profile, logs = root / 'profile', root / 'saved logs'
        media = root / ('Pictures ' + KEY + '\u2028Summer')
        media.mkdir()
        local, incoming = media / 'existing.jpg', media / 'été.jpg'
        remote_bytes = b'\xff\xd8synthetic original from the album\xff\xd9'
        remote_id = publish(peer, incoming.name, remote_bytes, '2026-02-01T04:05:06.0000000Z')
        local.write_bytes(SEED)
        argv = [str(worker), '--profile', str(profile)]
        env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
        env['NO_PROXY'] = '127.0.0.1'
        draft = invoke(argv, env, 'describe')
        settings = dict(draft, apiKey=KEY, allowInsecureHttp=True, serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                        sources=[dict(path=str(media), mode='sync', albumName=ALBUM, extensions=['.jpg'])])
        settings['logging'] = dict(draft['logging'], target='file', logDirectory=str(logs), level=level)
        invoke(argv, env, 'save', settings)
        first = invoke(argv, env, 'scan')
        assert first['uploaded'] == first['downloaded'] == 1 and not (first['failed'] or first['pending']), first
        assert incoming.read_bytes() == remote_bytes and peer.assets[digest(SEED)][0] == local.read_bytes()
        rows = state(profile / 'active/sync-state.db')['sync_entries']
        assert {(r['source_path'], r['relative_path'], r['asset_id'], r['direction'], r['album_name']) for r in rows} == {
            (str(media), local.name, digest(SEED), 0, ALBUM), (str(media), incoming.name, remote_id, 1, ALBUM)}

        def verify():
            description = invoke(argv, env, 'describe')
            streams = [description['activity']]
            for directory in (profile / 'active/activity', logs):
                lines = []
                for file in sorted(directory.glob('*.log')):
                    contents = file.read_text(encoding='utf-8')
                    assert KEY not in contents and '\u2028' not in contents
                    lines.extend(contents.splitlines())
                streams.append(lines)
            groups = [sorted(messages(s)) for s in streams]
            assert groups[0] == groups[1] == groups[2]
            if level == 'information' and not control:
                # The exact path keeps its Unicode filename. The synthetic key
                # and the Unicode line separator in the directory are sanitized.
                directory = str(media).replace(KEY, '[redacted]').replace('\u2028', ' ')
                assert groups[0] == sorted([
                    f'Upload succeeded for {Path(directory) / local.name} (Album: {ALBUM}, AssetId: {digest(SEED)}).',
                    f'Downloaded asset {remote_id} to {Path(directory) / incoming.name}.'])
            else:
                assert groups[0] == []
            return groups[0]

        first_messages = verify()
        quiet = invoke(argv, env, 'scan')
        assert quiet['unchanged'] == 2 and not any(quiet[k] for k in ('uploaded', 'downloaded', 'failed', 'pending'))
        assert verify() == first_messages and len(peer.posts) == 1 and peer.reads == [remote_id]
        return dict(level=level, successfulMessages=first_messages, unchangedAfterRestart=quiet['unchanged'],
                    uploadId=digest(SEED), downloadId=remote_id, matchingProfileAndFileLogs=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--control', action='store_true', help='check the former summary-only worker')
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    print(json.dumps(dict(workerSha256=digest(worker.read_bytes()), control=args.control,
                          cases=[trial(worker, level, args.control) for level in ('information', 'warning', 'none')],
                          recovery=[recovery(worker, mode, args.control) for mode in ('uploadAll', 'sync')]),
                     ensure_ascii=False, indent=2))
