"""Remove and re-add a named mirror while a separate upload folder keeps syncing."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

import immich_server
from large_album_unassign_immich import inventory
from mixed_mode_delete import rows


def trial(worker, area, api):
    token, (key,) = immich_server.create_api_keys(api, immich_server.PERMISSIONS)
    headers = {'x-api-key': key}
    version = api.call('GET', '/server/version', headers=headers)
    assert (version['major'], version['minor'], version['patch']) == (3, 4, 2)
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}

    def run(profile, action, settings=None):
        proc = subprocess.run([worker, '--profile', profile, action], env=env, text=True,
                              input=json.dumps(settings) if settings is not None else None,
                              capture_output=True, timeout=90)
        assert all(secret not in proc.stdout + proc.stderr for secret in (token, key))
        assert proc.returncode == 0, (action, proc.stderr)
        return json.loads(proc.stdout)

    profile, publisher = area / 'profile', area / 'publisher'
    inbox, mirror, remote = (area / folder for folder in ('Inbox', 'Mirror', 'Publisher'))
    for folder in (inbox, mirror, remote):
        folder.mkdir()
    inbox_album, mirror_album = 'Camera uploads', 'Selected mirror'
    album_ids = {name: api.call('POST', '/albums', {'albumName': name}, headers)['id']
                 for name in (inbox_album, mirror_album)}
    images = {name: immich_server.png() for name in (
        'inbox-before.png', 'inbox-after.png', 'mirror-before.png', 'mirror-local.png', 'mirror-remote.png')}
    digests = {name: hashlib.sha256(data).hexdigest() for name, data in images.items()}
    assert len(set(digests.values())) == len(images)

    def source(folder, mode, album):
        return dict(path=str(folder), mode=mode, albumName=album, extensions=['.png'])

    def configure(root, sources):
        draft = run(root, 'describe')
        draft.update(serverUrl=api.url, allowInsecureHttp=True, apiKey=key, sources=sources,
                     batchIntervalSeconds=1, maxBatchSize=100, fileReadyTimeoutSeconds=2)
        run(root, 'apply', draft)

    def scan(root, upload, download):
        result = run(root, 'scan')
        counts = {k: result[k] for k in ('uploaded', 'downloaded', 'unchanged', 'pending', 'failed')}
        assert [counts[k] for k in ('uploaded', 'downloaded', 'pending', 'failed')] == [upload, download, 0, 0], counts
        return counts

    active = source(inbox, 'uploadAll', inbox_album)
    removed = source(mirror, 'sync', mirror_album)
    configure(publisher, [source(remote, 'uploadAll', mirror_album)])
    (remote / 'mirror-before.png').write_bytes(images['mirror-before.png'])
    scan(publisher, 1, 0)
    configure(profile, [active, removed])
    (inbox / 'inbox-before.png').write_bytes(images['inbox-before.png'])
    scan(profile, 1, 1)
    first = rows(profile)
    assert set(first) == {('Inbox', 'inbox-before.png'), ('Mirror', 'mirror-before.png')}
    originals = [inbox / 'inbox-before.png', mirror / 'mirror-before.png']
    identity = {p.name: (p.stat().st_dev, p.stat().st_ino) for p in originals}
    assert all(p.read_bytes() == images[p.name] for p in originals)
    clock = run(profile, 'describe')['lastSuccessfulSync']
    assert clock

    configure(profile, [active])
    paused = scan(profile, 0, 0)
    assert paused['unchanged'] == 1 and rows(profile) == first
    assert run(profile, 'describe')['lastSuccessfulSync'] == clock
    assert all(p.read_bytes() == images[p.name] for p in originals)
    (remote / 'mirror-remote.png').write_bytes(images['mirror-remote.png'])
    scan(publisher, 1, 0)
    (mirror / 'mirror-local.png').write_bytes(images['mirror-local.png'])
    (inbox / 'inbox-after.png').write_bytes(images['inbox-after.png'])
    scan(profile, 1, 0)
    active_only = scan(profile, 0, 0)
    current = rows(profile)
    assert active_only['unchanged'] == 2 and not (mirror / 'mirror-remote.png').exists()
    assert all(current[k] == row for k, row in first.items())
    assert set(current) == set(first) | {('Inbox', 'inbox-after.png')}
    inbox_ids = {current['Inbox', n][1] for n in ('inbox-before.png', 'inbox-after.png')}
    publisher_ids = {n: row[1] for (_, n), row in rows(publisher).items()}
    assert current['Mirror', 'mirror-before.png'][1] == publisher_ids['mirror-before.png']
    assert inventory(api, headers, album_ids[inbox_album]) == inbox_ids
    assert inventory(api, headers, album_ids[mirror_album]) == set(publisher_ids.values())
    assert inventory(api, headers) == inbox_ids | set(publisher_ids.values())

    configure(profile, [active, removed])
    resumed = scan(profile, 1, 1)
    last = scan(profile, 0, 0)
    final = rows(profile)
    assert all(final[k] == row for k, row in current.items())
    assert set(final) == set(current) | {('Mirror', 'mirror-local.png'), ('Mirror', 'mirror-remote.png')}
    ids = {n: row[1] for (_, n), row in final.items()}
    assert set(ids) == set(images) and len(set(ids.values())) == 5
    assert ids['mirror-remote.png'] == publisher_ids['mirror-remote.png']
    assert inventory(api, headers) == set(ids.values())
    assert inventory(api, headers, album_ids[inbox_album]) == inbox_ids
    assert inventory(api, headers, album_ids[mirror_album]) == set(ids.values()) - inbox_ids
    assert last['unchanged'] == 5
    for name, asset_id in ids.items():
        assert api.call('GET', '/assets/' + asset_id, headers=headers)['isTrashed'] is False
        assert api.call('GET', '/assets/' + asset_id + '/original', headers=headers, raw=True) == images[name]
        folder = inbox if asset_id in inbox_ids else mirror
        assert (folder / name).read_bytes() == images[name]
    assert identity == {p.name: (p.stat().st_dev, p.stat().st_ino) for p in originals}
    return dict(workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(), server=version,
                serverImage=immich_server.SERVER, albums=album_ids, assetIds=ids, originalDigests=digests,
                originalFileIdentities=identity, clockBeforeAndAfterRemoval=clock, firstScanAfterRemoval=paused,
                restartWithRemovedFolder=active_only, firstScanAfterReadding=resumed, finalRestart=last)


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('worker', type=Path)
    args.add_argument('--output', type=Path, required=True)
    options = args.parse_args()
    with immich_server.disposable_server() as (area, peer):
        report = trial(options.worker.resolve(strict=True), area, peer)
    with options.output.open('x', encoding='utf-8') as output:
        output.write(json.dumps(report, indent=2) + '\n')
