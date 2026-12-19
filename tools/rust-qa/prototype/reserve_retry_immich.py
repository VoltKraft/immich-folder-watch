"""Change album membership on isolated Immich while the running mirror is short of space."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import immich_server
from download_free_space import ENGLISH, Volume
from duplicate_names import state
from gnome_named_mirror import observe_transfers, publish
from large_album_unassign_immich import inventory
from upload_new_stop import monitoring, stop, wait_report


def trial(worker, area, media, api):
    profile, inbox, donor = (area / d for d in ('profile', 'inbox', 'camera.png'))
    inbox.mkdir()
    photo = inbox / 'independent.png'
    old, new, independent = (immich_server.png() for _ in range(3))
    assert len({old, new, independent}) == 3
    token, (key,) = immich_server.create_api_keys(api, immich_server.PERMISSIONS)
    headers = {'x-api-key': key}
    title = 'Private camera album'
    album = api.call('POST', '/albums', {'albumName': title}, headers)['id']
    donor.write_bytes(old)
    former = publish(api, token, album, donor, 'former-original')
    argv = [str(worker), '--profile', str(profile)]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(area), XDG_CONFIG_HOME=str(area/'config'), XDG_STATE_HOME=str(area/'state'), XDG_DATA_HOME=str(area/'data'))

    def run(verb, draft=None):
        proc = subprocess.run([*argv, verb], input=json.dumps(draft) if draft else None, env=env,
                              capture_output=True, text=True, timeout=30, check=True)
        assert key not in proc.stdout + proc.stderr and token not in proc.stdout + proc.stderr
        return json.loads(proc.stdout)

    with observe_transfers(api) as (url, transfers, _):
        run('save', dict(run('describe'), serverUrl=url, allowInsecureHttp=True, apiKey=key,
            batchIntervalSeconds=1, maxBatchSize=1, sources=[
                dict(path=str(media), mode='sync', albumName=title, extensions=['.png']),
                dict(path=str(inbox), mode='uploadAll', albumName='', extensions=['.png'])]))
        with monitoring(argv, env) as (watcher, reports):
            first = wait_report(reports, lambda r: r['failed'] == 1)
            assert first['syncError'] == f'{media / donor.name}: {ENGLISH}' and state(profile) == ({}, None)
            assert [r['id'] for r in transfers] == [former] and not (media / donor.name).exists()
            photo.write_bytes(independent)
            uploaded = wait_report(reports, lambda r: r['uploaded'] == 1)
            assert uploaded['syncError'] == first['syncError']
            rows, clock = state(profile)
            assert set(rows) == {photo.name} and clock
            inbox_id = rows[photo.name][1]
            assert inventory(api, headers, album) == {former}
            removed, = api.call('DELETE', '/albums/'+album+'/assets', {'ids': [former]}, headers)
            assert removed['success'] and removed['id'] == former
            wait_report(reports, lambda r: not (r['failed'] or r['syncError']))
            assert not (media / donor.name).exists() and state(profile) == (rows, clock)
            Volume(media).grow()
            donor.write_bytes(new)
            replacement = publish(api, token, album, donor, 'replacement-original')
            assert len({former, replacement, inbox_id}) == 3
            received = wait_report(reports, lambda r: r['downloaded'] == 1)
            assert not received['syncError'] and (media / donor.name).read_bytes() == new
            saved, final_clock = state(profile)
            assert saved[photo.name] == rows[photo.name] and saved[donor.name][1] == replacement
            assert final_clock >= clock and stop(watcher) == 0
        expected = [('GET', former), ('POST', inbox_id), ('GET', replacement)]
        assert [(r['method'], r['id']) for r in transfers] == expected, transfers
        reopened = run('scan')
        assert reopened['unchanged'] == 2 and not (reopened['uploaded'] or reopened['downloaded'] or reopened['failed'])
        assert state(profile) == (saved, final_clock) and len(transfers) == len(expected)
        assert inventory(api, headers) == {former, inbox_id, replacement} and inventory(api, headers, album) == {replacement}
        for asset, data in ((former, old), (inbox_id, independent), (replacement, new)):
            assert api.call('GET', '/assets/'+asset+'/original', headers=headers, raw=True) == data
        return dict(version=api.call('GET', '/server/version', headers=headers), image=immich_server.SERVER,
                    workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(), watcherPid=watcher.pid, transfers=transfers,
                    previousAsset=former, inboxAsset=inbox_id, selectedAsset=replacement, album=album, mappings=saved, reopened=reopened)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--private-mount', nargs=3, metavar=('PARENT', 'AREA', 'SERVER'), help=argparse.SUPPRESS)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    if args.private_mount:
        parent, name, ip = args.private_mount
        area = Path(name).resolve(strict=True)
        assert os.readlink('/proc/self/ns/mnt') != parent and area.parent == Path('/tmp') and area.name.startswith('ifw-proto-')
        media = area / 'mirror'
        media.mkdir()
        subprocess.run(['mount', '-t', 'tmpfs', '-o', 'size=128m,nodev,nosuid,noexec', 'tmpfs', media], check=True)
        try:
            assert Volume(media).info()['capacityBytes'] == 128 << 20
            result = trial(worker, area, media, immich_server.Peer(ip))
        finally:
            subprocess.run(['umount', media], check=True)
        args.output.write_text(json.dumps(result, indent=2) + '\n')
    else:
        with immich_server.disposable_server() as (area, api):
            subprocess.run(['unshare', '--user', '--map-root-user', '--mount', '--propagation', 'private',
                sys.executable, '-IB', __file__, worker, '--output', args.output.resolve(), '--private-mount',
                os.readlink('/proc/self/ns/mnt'), area, urlsplit(api.url).hostname], check=True)


if __name__ == '__main__':
    main()
