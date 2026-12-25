"""Verify large-album membership loss against the disposable Immich 3.4.2 server."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

import immich_server
from large_album_unassign import album, errors_relative_to, local_files, mapping_change, rows


def inventory(api, headers, selected=None):
    result = set()
    for page in range(1, 5):
        query = {'size': 100, 'page': page}
        if selected is not None:
            query['albumIds'] = [selected]
        found = api.call('POST', '/search/metadata', query, headers)['assets']
        result.update(i['id'] for i in found['items'])
        if not found['nextPage']:
            return result
        assert int(found['nextPage']) == page + 1
    raise AssertionError('The disposable server exceeded the test inventory')


def trial(worker, area, api, preserve):
    token, (key,) = immich_server.create_api_keys(api, immich_server.PERMISSIONS)
    headers = {'x-api-key': key}
    version = api.call('GET', '/server/version', headers=headers)
    assert (version['major'], version['minor'], version['patch']) == (3, 4, 2)
    profile, seed = area / 'receiver', area / 'sender'
    media, source = area / 'mirror', area / 'source'
    for p in (media, source):
        p.mkdir()
    keep, chosen = 'Kept server album', 'Large mirrored album'
    keep_id, chosen_id = [api.call('POST', '/albums', {'albumName': title}, headers)['id'] for title in (keep, chosen)]
    base = album.BASE_COUNT
    images = {f'{i:03}.png': immich_server.png() for i in range(base + 1)}
    for name, data in images.items():
        (source / name).write_bytes(data)
    assert len({hashlib.sha256(d).digest() for d in images.values()}) == base + 1
    tail = f'{base:03}.png'
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    def run(root, command, draft=None, status=0):
        result = subprocess.run([worker, '--profile', root, command], input=json.dumps(draft) if draft else None,
                                text=True, capture_output=True, timeout=100, env=env)
        assert key not in result.stdout + result.stderr and token not in result.stdout + result.stderr
        assert result.returncode == status, (command, result.returncode, result.stderr)
        return json.loads(result.stdout)
    def configure(root, folder, mode, title):
        run(root, 'save', dict(run(root, 'describe'), serverUrl=api.url, apiKey=key, allowInsecureHttp=True,
                               batchIntervalSeconds=1, maxBatchSize=100, fileReadyTimeoutSeconds=2,
                               sources=[dict(path=str(folder), mode=mode, albumName=title, extensions=['.png'])]))
    def ready(queue, root, count):
        return album.watch['wait_report'](queue, lambda r: not (r['failed'] or r['pending'])
                                           and len(rows(root)) == count, timeout=240)
    def change(method, ids):
        reply = api.call(method, '/albums/' + chosen_id + '/assets', {'ids': ids}, headers)
        assert len(reply) == len(ids) and all(i['success'] for i in reply) and {i['id'] for i in reply} == set(ids)

    configure(seed, source, 'uploadAll', keep)
    with album.watch['monitoring']([str(worker), '--profile', str(seed)], env) as (proc, queue):
        ready(queue, seed, base + 1)
        assert album.watch['stop'](proc) == 0
    seed_rows = rows(seed)
    ids = {n: v[1] for n, v in seed_rows.items()}
    all_ids = set(ids.values())
    assert len(all_ids) == base + 1 and inventory(api, headers, keep_id) == all_ids
    first_group = [asset for n, asset in ids.items() if n != tail]
    for i in range(0, len(first_group), 100):
        change('PUT', first_group[i:i+100])
    assert inventory(api, headers, chosen_id) == set(first_group)

    configure(profile, media, 'sync', chosen)
    evidence = {}
    with album.watch['monitoring']([str(worker), '--profile', str(profile)], env) as (proc, queue):
        ready(queue, profile, base)
        change('PUT', [ids[tail]])
        ready(queue, profile, base + 1)
        album.watch['wait_report'](queue, lambda r: r['unchanged'] == base + 1 and not r['failed'], timeout=60)
        assert all((media / n).read_bytes() == d for n, d in images.items())
        initial = rows(profile)
        assert {n: v[1] for n, v in initial.items()} == ids
        early = min(initial, key=lambda n: initial[n][0])
        assert initial[early][0] == 1 and initial[tail][0] == base + 1
        held = set()
        for fd in Path('/proc', str(proc.pid), 'fd').iterdir():
            try:
                loc = Path(os.readlink(fd))
            except FileNotFoundError:
                continue
            if loc.parent == media and loc.suffix == '.png':
                held.add(loc.name)
        assert len(held) == base and tail not in held and early in held
        previous = initial
        original_stats = {n: (media / n).stat() for n in (early, tail)}
        members = all_ids.copy()
        for name in (tail, early):
            change('DELETE', [ids[name]])
            members.remove(ids[name])
            assert inventory(api, headers, chosen_id) == members
            recovered = name == early or not preserve
            started = time.monotonic()
            report = album.watch['wait_report'](queue, lambda r: r['unchanged'] == len(members)
                                                and r['failed'] == int(preserve) and not r['pending']
                                                and time.monotonic() - started > 3, timeout=90)
            after = rows(profile)
            mapping_change(previous, after, name, recovered)
            path = local_files(media, name, original_stats[name], images[name], recovered)
            evidence[name] = dict(asset=ids[name], recoveryPath=path, before=initial[name], after=after[name],
                                  initiallyHeld=name in held, liveErrors=errors_relative_to(media, report))
            previous = after
        assert album.watch['stop'](proc) == 0
    restart = run(profile, 'scan', status=int(preserve))
    assert restart['failed'] == int(preserve) and restart['unchanged'] == base - 1
    assert not (restart['uploaded'] or restart['downloaded'] or restart['pending']) and rows(profile) == previous
    assert inventory(api, headers) == inventory(api, headers, keep_id) == all_ids
    assert inventory(api, headers, chosen_id) == members
    for name, content in images.items():
        asset = ids[name]
        assert api.call('GET', '/assets/' + asset + '/original', headers=headers, raw=True) == content
        if name in evidence:
            assert not api.call('GET', '/assets/' + asset, headers=headers)['isTrashed']
            path = local_files(media, name, original_stats[name], content, name == early or not preserve)
            assert path == evidence[name]['recoveryPath']
        else:
            assert (media / name).read_bytes() == content and initial[name] == previous[name]
    return dict(server=version, image=immich_server.SERVER, workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(),
                originalCount=len(images), otherLocalOriginalsUnchanged=base-1, activeAssets=len(all_ids),
                remainingMembers=len(members), secondAlbumMembers=len(all_ids), byFilename=evidence,
                restart={**{k: restart[k] for k in ('uploaded','downloaded','unchanged','pending','failed')},
                         'errors': errors_relative_to(media, restart)})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--expect-tail-preserved', action='store_true', help='check the earlier 256-file limit')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with immich_server.disposable_server() as (root, peer):
        report = trial(args.worker.resolve(strict=True), root, peer, args.expect_tail_preserved)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
