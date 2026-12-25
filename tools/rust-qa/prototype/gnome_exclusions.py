"""Transfer only the allowed files after importing a .NET profile on GNOME."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess

import unicode_filters as filters
from gnome_logs import invoke
from gnome_scan import ScanLabels, read_last_scan


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mappings(path):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        return dict(db.execute('SELECT relative_path, asset_id FROM sync_entries'))


def prepare(exe, profile, shipping_database, peer):
    worker = exe.with_name('immich-folder-watch-worker')
    donor = Path.home() / '.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    donor.mkdir(mode=0o700, parents=True)
    (Path.home() / '.local/share').mkdir(mode=0o700, parents=True, exist_ok=True)
    media = donor.parent.parent / 'synthetic-media'
    bodies = filters.prepare_media(media)
    identities = {name: (media / name).stat() for name in bodies.values()}
    original = (filters.HERE / 'dotnet/filter-profile.yaml').read_bytes()
    (donor / 'config.yaml').write_bytes(original)
    database = donor / 'sync-state.db'
    # Keep the original account's history from the signed Flatpak handover fixture.
    database.write_bytes(shipping_database.read_bytes())
    assert mappings(database) == {'shipping.jpg': 'shipping-id'}
    subprocess.run([worker, '--profile', profile, 'import-legacy', donor],
                   check=True, stdout=subprocess.DEVNULL, timeout=30)
    active = profile / 'active'
    assert (active / 'config.yaml').read_bytes() == original
    assert mappings(active / 'sync-state.db') == mappings(database)
    opened = invoke(exe, profile, 'describe')
    source, = opened['sources']
    assert source['path'] == '../../synthetic-media'
    assert source['excludeDirectories'] == ['Trips/??'] and source['excludeFileNames'] == ['??.jpg']
    assert (donor / source['path']).resolve() == media
    updated = invoke(exe, profile, 'save', dict(opened, apiKey=filters.KEY, serverUrl=f'http://127.0.0.1:{peer.server_port}/api'))
    assert updated['sources'] == [source] and updated['hasApiKey']
    return donor, media, bodies, identities


def verify(app, exe, profile, trial, peer, output, ui):
    donor, media, bodies, identities = trial
    db = profile / 'active/sync-state.db'
    source_digest = digest(donor / 'sync-state.db')
    config_digest = digest(profile / 'active/config.yaml')
    expected = {'shipping.jpg': 'shipping-id', **{
        name: hashlib.sha256(body).hexdigest() for body, name in bodies.items() if name in filters.ALLOWED
    }}
    first = ui.wait(ui.worker_pid, 'watcher on the normally launched imported profile')
    scan = ScanLabels()
    ui.wait(lambda: read_last_scan(ui, scan, scan.worker(uploaded=2)), 'two uploads in the imported profile')
    ui.snapshot('allowedUploads')
    assert sorted(bodies[body] for body in peer.uploads) == sorted(filters.ALLOWED)
    ui.click('Quit')
    assert app.wait(timeout=12) == 0 and mappings(db) == expected

    app = ui.relaunch()
    second = ui.wait(ui.worker_pid, 'restarted watcher on the imported profile')
    assert first != second
    idle = scan.worker(unchanged=2)
    ui.wait(lambda: read_last_scan(ui, scan, idle), 'two unchanged files in the reopened profile')
    ui.snapshot('exclusionsAfterRestart')
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    assert len(peer.uploads) == 2 and mappings(db) == expected and digest(profile / 'active/config.yaml') == config_digest
    assert digest(donor / 'sync-state.db') == source_digest
    assert (donor / 'config.yaml').read_bytes() == (filters.HERE / 'dotnet/filter-profile.yaml').read_bytes()
    assert all((media / name).read_bytes() == body and os.path.samestat((media / name).stat(), identities[name])
               for body, name in bodies.items())
    result = {'desktop': subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
              'protocol': os.environ['XDG_SESSION_TYPE'], 'watcherPids': [first, second],
              'shippingConfigSha256': digest(donor / 'config.yaml'), 'shippingDatabaseSha256': source_digest,
              'savedConfigSha256': config_digest, 'postedOriginals': sorted(bodies[body] for body in peer.uploads),
              'excludedOriginals': sorted(filters.EXCLUDED), 'allLocalIdentitiesPreserved': True,
              'rowsAfterRestart': expected, 'reopenedOverview': idle,
              'sha256': {p.name: digest(p) for p in (exe, exe.with_name('immich-folder-watch-worker'))}}
    (output / 'result.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('desktop', type=Path)
    parser.add_argument('--shipping-db', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    isolated_desktop(args.desktop, args.output, args.shipping_db, '/shipping.db', ['--imported-exclusions', '/shipping.db'])


def isolated_desktop(exe, destination, fixture, mounted_name, arguments):
    desktop = exe.resolve(strict=True)
    worker = desktop.with_name('immich-folder-watch-worker').resolve(strict=True)
    source = fixture.resolve(strict=True)
    output = destination.resolve()
    output.mkdir(parents=True, mode=0o700)
    # Keep the host Flatpak session outside the test and create a private root
    # whose ownership the ordinary importer can validate.
    subprocess.run(['bwrap', '--unshare-all', '--die-with-parent', '--clearenv',
                    '--setenv', 'PATH', '/usr/bin:/bin', '--setenv', 'LANG', 'C.UTF-8',
                    '--ro-bind', '/usr', '/usr', '--ro-bind', '/etc', '/etc',
                    '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/sbin', '/sbin',
                    '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
                    '--dev', '/dev', '--dev-bind-try', '/dev/dri', '/dev/dri', '--proc', '/proc',
                    '--ro-bind', '/sys', '/sys', '--tmpfs', '/tmp', '--dir', '/run', '--dir', '/var',
                    '--ro-bind', filters.HERE, '/prototype', '--ro-bind', desktop, '/portable/immich-folder-watch',
                    '--ro-bind', worker, '/portable/immich-folder-watch-worker', '--ro-bind', source, mounted_name,
                    '--bind', output, '/evidence', '--chdir', '/tmp', '--', '/usr/bin/python3', '-B',
                    '/prototype/gnome_desktop.py', '--exe', '/portable/immich-folder-watch',
                    '--output', '/evidence', *arguments], check=True, timeout=215)


if __name__ == '__main__':
    main()
