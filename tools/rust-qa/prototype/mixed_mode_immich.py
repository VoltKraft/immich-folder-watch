"""Verify three working folder modes and recoverable trash on a disposable Immich 3.4.2."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

import immich_server
from large_album_unassign_immich import inventory
from mixed_mode_delete import ALL, MIRROR, NEW, album, rows


def trial(worker, area, api, preserve):
    token, (key,) = immich_server.create_api_keys(api, immich_server.PERMISSIONS)
    headers = {'x-api-key': key}
    version = api.call('GET', '/server/version', headers=headers)
    assert (version['major'], version['minor'], version['patch']) == (3, 4, 2)
    title = 'Selected sync album'
    selected = api.call('POST', '/albums', {'albumName': title}, headers)['id']
    profile, sender = area / 'profile', area / 'seed-profile'
    original, neighbor, arrival, backlog = 'mirror-target.png', 'mirror-neighbor.png', 'new-arrival.png', 'all-backlog.png'
    images = {n: immich_server.png() for n in (original, neighbor, arrival, backlog)}
    assert len({hashlib.sha256(d).digest() for d in images.values()}) == 4
    for folder in ('seed', MIRROR, NEW, ALL):
        (area / folder).mkdir()
    env = {k: v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    def run(root, command, draft=None, status=0):
        result = subprocess.run([worker, '--profile', root, command], input=json.dumps(draft) if draft else None,
                                text=True, capture_output=True, timeout=90, env=env)
        assert key not in result.stdout + result.stderr and token not in result.stdout + result.stderr
        assert result.returncode == status, (command, result.returncode, result.stderr)
        return json.loads(result.stdout)
    def configure(root, source_specs):
        sources = [dict(path=str(area / folder), mode=mode, albumName=album_name, extensions=['.png'])
                   for folder, mode, album_name in source_specs]
        run(root, 'save', dict(run(root, 'describe'), serverUrl=api.url, apiKey=key, allowInsecureHttp=True,
                               batchIntervalSeconds=1, maxBatchSize=100, fileReadyTimeoutSeconds=2, sources=sources))
    for name in (original, neighbor):
        (area / 'seed' / name).write_bytes(images[name])
    configure(sender, [('seed','uploadAll',title)])
    assert run(sender, 'scan')['uploaded'] == 2
    seed = rows(sender)
    mirror_ids = {name: seed['seed',name][1] for name in (original, neighbor)}
    assert inventory(api, headers, selected) == set(mirror_ids.values())

    configure(profile, [(MIRROR,'sync',title), (NEW,'uploadNew',''), (ALL,'uploadAll','')])
    (area / ALL / backlog).write_bytes(images[backlog])
    with album.watch['monitoring']([str(worker), '--profile', str(profile)], env) as (proc, queue):
        def wait(predicate):
            return album.watch['wait_report'](queue, predicate, timeout=100)
        wait(lambda r: not (r['failed'] or r['pending']) and len(rows(profile)) == 3)
        assert all((area / MIRROR / n).read_bytes() == images[n] for n in (original, neighbor))
        (area / NEW / arrival).write_bytes(images[arrival])
        wait(lambda r: not (r['failed'] or r['pending']) and len(rows(profile)) == 4)
        before = rows(profile)
        expected = [(MIRROR, original), (MIRROR, neighbor), (NEW, arrival), (ALL, backlog)]
        assert set(before) == set(expected)
        ids = {n: before[f,n][1] for f,n in expected}
        assert len(set(ids.values())) == 4 and inventory(api, headers) == set(ids.values())
        assert all(before[MIRROR,n][1] == item for n,item in mirror_ids.items())
        assert all(before[f,n][5] == int(f == MIRROR) for f,n in expected)
        target = ids[original]
        path = area / MIRROR / original
        path.unlink()
        start = time.monotonic()
        live = wait(lambda r: time.monotonic() - start > 3 and not r['pending'] and r['failed'] == int(preserve)
                    and r['unchanged'] == 3 and rows(profile)[MIRROR,original][3] == int(not preserve))
        after = rows(profile)
        assert not path.exists() and set(before) == set(after)
        old, new = before[MIRROR,original], after[MIRROR,original]
        assert all(before[f,n] == after[f,n] for f,n in expected if n != original)
        assert old[:3] == new[:3] and old[3:] == [0,None,1]
        if preserve:
            assert new == old
        else:
            assert new[3] == 1 and new[4] and new[5] == 1
        assert api.call('GET', '/assets/' + target, headers=headers)['isTrashed'] != preserve
        assert album.watch['stop'](proc) == 0
    restart = run(profile, 'scan', status=int(preserve))
    assert restart['failed'] == int(preserve) and restart['unchanged'] == 3
    assert not (restart['uploaded'] or restart['downloaded'] or restart['pending']) and rows(profile) == after
    assert not path.exists() and inventory(api, headers) == (set(ids.values()) if preserve else set(ids.values()) - {target})
    assert inventory(api, headers, selected) == (set(mirror_ids.values()) if preserve else {ids[neighbor]})
    for folder, name in expected:
        asset = ids[name]
        assert api.call('GET', '/assets/' + asset, headers=headers)['isTrashed'] == (not preserve and name == original)
        assert api.call('GET', '/assets/' + asset + '/original', headers=headers, raw=True) == images[name]
        if name != original:
            assert (area / folder / name).read_bytes() == images[name]
    return dict(server=version, image=immich_server.SERVER, workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(),
                assetIds=ids, targetTrashed=not preserve, targetBefore=old, targetAfter=new, liveErrors=live['failed'],
                originalDigests={n: hashlib.sha256(d).hexdigest() for n,d in images.items()},
                restart={**{k: restart[k] for k in ('uploaded','downloaded','unchanged','pending','failed')},
                         'errors':[s.replace(str(area) + os.sep,'') for s in restart['errors']]})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--expect-retained', action='store_true', help='check the earlier mixed-profile refusal')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with immich_server.disposable_server() as (root, peer):
        report = trial(args.worker.resolve(strict=True), root, peer, args.expect_retained)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(report,indent=2) + '\n')
