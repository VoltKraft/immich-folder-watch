"""Verify a live unlink after 257 real uploads to a disposable Immich 3.4.2 instance."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

import immich_server
from large_folder_deletion import album, rows


def trial(worker, area, api, preserve):
    token, (key,) = immich_server.create_api_keys(api, immich_server.PERMISSIONS)
    headers = {'x-api-key': key}
    version = api.call('GET', '/server/version', headers=headers)
    assert (version['major'], version['minor'], version['patch']) == (3, 4, 2)
    profile = area / 'profile'
    media = area / '257 photos'
    media.mkdir()
    title = 'Live removal of one original'
    album_id = api.call('POST', '/albums', {'albumName': title}, headers)['id']
    base = album.BASE_COUNT
    images = {f'{i:03}.png': immich_server.png() for i in range(base + 1)}
    tail = f'{base:03}.png'
    for name, data in images.items():
        if name != tail:
            (media / name).write_bytes(data)
    digest = lambda data: hashlib.sha256(data).hexdigest()
    assert len({digest(data) for data in images.values()}) == len(images)
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    argv = [str(worker), '--profile', str(profile)]

    def run(action, draft=None, valid=(0,)):
        proc = subprocess.run([*argv, action], input=json.dumps(draft) if draft else None, text=True,
                              encoding='utf-8', capture_output=True, timeout=90, env=env)
        assert key not in proc.stdout + proc.stderr and token not in proc.stdout + proc.stderr
        assert proc.returncode in valid, (action, proc.returncode, proc.stderr)
        return json.loads(proc.stdout)

    def members():
        result = set()
        page = 1
        while page <= 4:
            assets = api.call('POST', '/search/metadata', {'albumIds': [album_id], 'page': page, 'size': 100}, headers)['assets']
            result.update(item['id'] for item in assets['items'])
            if not assets['nextPage']:
                return result
            page += 1
            assert int(assets['nextPage']) == page
        raise AssertionError('The disposable album exceeded the expected page count')

    draft = dict(run('describe'), serverUrl=api.url, apiKey=key, allowInsecureHttp=True,
                 batchIntervalSeconds=1, maxBatchSize=100, fileReadyTimeoutSeconds=2,
                 sources=[{'path': str(media), 'mode': 'sync', 'albumName': title, 'extensions': ['.png']}])
    run('save', draft)
    with album.watch['monitoring'](argv, env) as (proc, reports):
        def settled(count):
            return album.watch['wait_report'](reports, lambda r: not r['failed'] and not r['pending']
                                               and len(rows(profile)) == count, timeout=240)

        settled(base)
        assert len(members()) == base
        path = media / tail
        path.write_bytes(images[tail])
        settled(base + 1)
        initial = rows(profile)
        asset = initial[tail][1]
        all_ids = {row[1] for row in initial.values()}
        assert len(all_ids) == base + 1 and members() == all_ids
        assert not api.call('GET', '/assets/' + asset, headers=headers)['isTrashed']
        assert api.call('GET', '/assets/' + asset + '/original', headers=headers, raw=True) == images[tail]
        held = set()
        for fd in Path('/proc', str(proc.pid), 'fd').iterdir():
            try:
                opened = Path(os.readlink(fd))
            except FileNotFoundError:
                continue
            if opened.parent == media and opened.suffix == '.png':
                held.add(opened.name)
        if preserve:
            assert len(held) == base and tail not in held
        path.unlink()
        # Observe multiple completed passes, letting both the local debounce and the network check finish.
        expected = 0 if preserve else 1
        started = time.monotonic()
        observed = album.watch['wait_report'](reports, lambda r: time.monotonic() - started > 3 and
                                               rows(profile)[tail][3] == expected, timeout=60)
        after = rows(profile)
        assert set(initial) == set(after) and all(initial[n] == after[n] for n in initial if n != tail)
        assert initial[tail][:3] == after[tail][:3] and bool(after[tail][4]) != preserve
        assert not path.exists()
        assert album.watch['stop'](proc) == 0
    restarted = run('scan', valid=(1,) if preserve else (0,))
    assert restarted['failed'] == int(preserve) and restarted['unchanged'] == base
    assert rows(profile) == after and not path.exists()
    visible = members()
    assert visible == (all_ids if preserve else all_ids - {asset})
    assert api.call('GET', '/assets/' + asset, headers=headers)['isTrashed'] != preserve
    for name, data in images.items():
        current = initial[name][1]
        assert api.call('GET', '/assets/' + current + '/original', headers=headers, raw=True) == data
        if name != tail:
            assert (media / name).read_bytes() == data
    return {'version': version, 'serverImage': immich_server.SERVER, 'workerSha256': digest(worker.read_bytes()),
            'uploadedAssets': len(all_ids), 'activeAlbumMembers': len(visible), 'targetAsset': asset,
            'initialHandles': {'count': len(held), 'tail': tail in held},
            'trashed': not preserve, 'targetOriginalSha256': digest(images[tail]), 'checkedOriginals': len(images),
            'before': initial[tail], 'after': after[tail], 'liveFailed': observed['failed'], 'restart':
            {k: restarted[k] for k in ('uploaded', 'downloaded', 'unchanged', 'pending', 'failed')}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--expect-preserved', action='store_true', help='verify the previous package retains the remote original')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with immich_server.disposable_server() as (root, peer):
        report = trial(args.worker.resolve(strict=True), root, peer, args.expect_preserved)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
