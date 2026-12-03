"""Import two distinctly spelled Linux album folders written by the signed .NET worker."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from checkpoint import database, sha
from duplicate_album_titles import photo, running_peer
from duplicate_names import digest
from shipping_reserved_albums import observe


def stopped_database(path):
    # Inspect the complete stopped family without creating or changing the donor's WAL/SHM.
    with tempfile.TemporaryDirectory() as work:
        for member in path.parent.glob(path.name + '*'):
            shutil.copyfile(member, Path(work) / member.name)
        return database(Path(work) / path.name)


def file_identity(path):
    stat = path.stat()
    return dict(device=stat.st_dev, inode=stat.st_ino, mtimeNs=stat.st_mtime_ns, sha256=sha(path))


def trial(worker, sdk, package, home, peer, control):
    donor = home / '.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    shipping = observe(worker, sdk, package, home, peer, donor)
    mirror, destination = home / 'mirror', home / 'imported'
    original = stopped_database(donor / 'sync-state.db')
    expected = shipping['paths']
    assert {row['relative_path']: row['asset_id'] for row in original['sync_entries']} == expected
    assert all(row['album_name'] == peer.albums[row['asset_id']] for row in original['sync_entries'])
    clock, = original['sync_account_status']
    assert clock['last_successful_sync_utc']
    witnesses = {path: file_identity(mirror / path) for path in expected}
    assert len({v['inode'] for v in witnesses.values()}) == len({v['sha256'] for v in witnesses.values()}) == 2

    def donor_files():
        return {p.name: file_identity(p) for p in donor.iterdir() if p.is_file()}

    donor_before = donor_files()
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(home), NO_PROXY='127.0.0.1')
    data = home / '.local/share'
    data.mkdir(mode=0o700, parents=True)
    env['XDG_DATA_HOME'] = str(data)
    for key in ('XDG_RUNTIME_DIR', 'XDG_CONFIG_HOME', 'XDG_STATE_HOME',
                'FLATPAK_CONFIG_DIR', 'FLATPAK_SYSTEM_DIR', 'FLATPAK_USER_DIR'):
        directory = home / key.lower()
        directory.mkdir(mode=0o700)
        env[key] = str(directory)

    def run(*args, expected_failure=False):
        process = subprocess.run([worker, '--profile', destination, *args], env=env, text=True,
                                 capture_output=True, timeout=60)
        assert process.returncode == int(expected_failure), (args, process.returncode, process.stderr, process.stdout)
        return json.loads(process.stdout)

    record = run('import-legacy', donor)
    assert not record['alreadyImported']
    active = destination / 'active'
    for file in ('config.yaml', 'sync-state.db'):
        assert not (active / file).samefile(donor / file)
    assert (active / 'config.yaml').read_bytes() == (donor / 'config.yaml').read_bytes()
    assert stopped_database(active / 'sync-state.db') == original
    assert run('describe')['lastSuccessfulSync'] == clock['last_successful_sync_utc']
    signed_requests = list(peer.originals)
    assert sorted(signed_requests) == sorted(expected.values()) and not peer.mutations
    scans = []

    def scan(uploads=0):
        start = len(peer.events)
        result = run('scan', expected_failure=control)
        queries = [album for event, album in peer.events[start:] if event == 'list']
        assert (set(queries) >= {'literal', 'underscore'}) == (not control), (result, queries)
        assert bool(result['failed']) == control and result['uploaded'] == uploads, (result, peer.mutations)
        if control:
            assert any('same local directory' in e for e in result['errors']), result
        scans.append(dict(report=result, queriedAlbums=queries))
        return result

    for _ in range(2):
        report = scan()
        assert not report['downloaded']
        assert stopped_database(active / 'sync-state.db') == original
        assert {k: file_identity(mirror / k) for k in expected} == witnesses
        assert peer.originals == signed_requests and not peer.mutations

    # Both albums add an independently identifiable original with the same basename.
    new = {}
    for key, title in peer.albums.items():
        identifier = key + '-new'
        peer.assets[identifier] = photo(key, 'next.jpg', identifier)
        new[title + '/next.jpg'] = identifier
    report = scan()
    updates = {} if control else new
    assert report['downloaded'] == len(updates) and sorted(peer.originals[len(signed_requests):]) == sorted(updates.values())
    paths = {**expected, **updates}
    saved = stopped_database(active / 'sync-state.db')
    assert {r['relative_path']: r['asset_id'] for r in saved['sync_entries']} == paths
    assert all(row in saved['sync_entries'] for row in original['sync_entries'])
    for row in saved['sync_entries']:
        relative, identifier = row['relative_path'], row['asset_id']
        assert (mirror / relative).read_bytes() == peer.assets[identifier]['bytes']
        assert row['album_name'] == peer.albums[peer.assets[identifier]['album']]
    assert set(p.relative_to(mirror).as_posix() for p in mirror.rglob('*.jpg')) == set(paths)
    assert {p: file_identity(mirror / p) for p in expected} == witnesses
    after_download = {p: file_identity(mirror / p) for p in paths}
    requests = list(peer.originals)
    assert not scan()['downloaded']
    assert stopped_database(active / 'sync-state.db') == saved
    assert {p: file_identity(mirror / p) for p in paths} == after_download
    assert peer.originals == requests and not peer.mutations and not any(a['trashed'] for a in peer.assets.values())
    if not control:
        expected_posts, expected_puts = [], []
        for key, title in peer.albums.items():
            path = Path(title) / (key + '-local.jpg')
            content = ('private local original for ' + key).encode()
            (mirror / path).write_bytes(content)
            peer.allowed_uploads[path.name] = (content, key)
            asset = 'uploaded-' + path.name
            paths[path.as_posix()] = asset
            expected_posts.append(['POST', path.name, digest(content)])
            expected_puts.append(['PUT', f'/api/albums/{key}/assets', {'ids': [asset]}])
        assert not scan(uploads=2)['downloaded']
        assert sorted(m for m in peer.mutations if m[0] == 'POST') == sorted(expected_posts)
        assert sorted(m for m in peer.mutations if m[0] == 'PUT') == sorted(expected_puts)
        assert len(peer.mutations) == 4
        after_upload = stopped_database(active / 'sync-state.db')
        assert {r['relative_path']: r['asset_id'] for r in after_upload['sync_entries']} == paths
        assert all(row in after_upload['sync_entries'] for row in saved['sync_entries'])
        for row in after_upload['sync_entries']:
            asset = peer.assets[row['asset_id']]
            assert row['album_name'] == peer.albums[asset['album']] == Path(row['relative_path']).parent.name
            assert (mirror / row['relative_path']).read_bytes() == asset['bytes']
        assert not scan()['downloaded'] and peer.originals == requests and len(peer.mutations) == 4
        assert stopped_database(active / 'sync-state.db') == after_upload
        assert {p: file_identity(mirror / p) for p in after_download} == after_download
        saved = after_upload
    assert donor_files() == donor_before and stopped_database(donor / 'sync-state.db') == original
    return dict(workerSha256=sha(worker), control=control, shipping=shipping, importReceipt=record,
                originalMappings=original, originalFiles=witnesses, finalMappings=saved,
                finalFiles={p: file_identity(mirror / p) for p in paths},
                scans=scans, originalRequests=peer.originals, serverMutations=peer.mutations, donorPreserved=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--sdk', required=True, type=Path)
    parser.add_argument('--signed-package', required=True, type=Path)
    parser.add_argument('--control', action='store_true', help='verify the earlier flattened album collision')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work, running_peer() as peer:
        print(json.dumps(trial(args.worker.resolve(strict=True), args.sdk.resolve(strict=True),
                               args.signed_package.resolve(strict=True), Path(work), peer, args.control), indent=2))
