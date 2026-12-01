"""Transfer files selected by comma, semicolon and multiline entries in the folder editor."""
from contextlib import closing
import hashlib
import json
import os
import sqlite3
import subprocess

from gnome_logs import invoke
from worker_flow import KEY


def verify(app, exe, profile, media, peer, url, expected, output, ui):
    bodies = {}
    def create(name):
        body = hashlib.sha256(name.encode()).digest()
        path = media / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        bodies[body] = name

    def rows():
        db = profile / 'active/sync-state.db'
        with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as reader:
            return dict(reader.execute('SELECT relative_path, asset_id FROM sync_entries'))

    def transfers(names):
        expected_rows = {name: hashlib.sha256(body).hexdigest() for body, name in bodies.items() if name in names}
        ui.wait(lambda: rows() == expected_rows, 'mappings for files selected by the saved filter fields', 35)
        posted = sorted(bodies[body] for body in peer.uploads)
        assert posted == sorted(names), posted
        return posted

    def saved_filters():
        source, = invoke(exe, profile, 'describe')['sources']
        assert source['mode'] == 'uploadAll' and source['includeSubdirectories'] and source['path'] == str(media)
        return {key: source[key] for key in ('extensions', 'excludeDirectories', 'excludeFileNames')}

    for name in ('root-ok.jpg', 'Vacation/visible.jpg', 'private.jpg', 'passport.jpg', 'skip.jpg',
                 'Hidden/one.jpg', 'Archive/two.jpg', 'Vault/newline.jpg', 'map.png', 'leaf.webp', 'ignored.gif'):
        create(name)
    ui.type_field('Local folder', str(media))
    ui.select('Synchronization mode', 'Upload all files')
    ui.click('Include subfolders')
    ui.click('File filters')
    ui.edit_list('File extensions', '.jpg')
    ui.edit_list('Excluded folders', 'Hidden,Archive\nVault')
    ui.edit_list('Excluded filenames', 'private.jpg;passport.jpg\nskip.jpg')
    ui.snapshot('enteredFolderFilters')
    ui.click('Connection')
    ui.type_field('Immich API URL', url)
    ui.type_field('API key', KEY)
    ui.click('Allow an unencrypted HTTP connection')
    ui.click('Save changes')
    ui.control('Configuration saved', ('label',))
    fixed = expected == 'separated'
    expected_filters = {
        'extensions': ['.jpg'],
        'excludeDirectories': ['Hidden', 'Archive', 'Vault'] if fixed else ['Hidden,Archive', 'Vault'],
        'excludeFileNames': ['private.jpg', 'passport.jpg', 'skip.jpg'] if fixed else ['private.jpg;passport.jpg', 'skip.jpg'],
    }
    initial = saved_filters()
    assert initial == expected_filters, initial
    ui.click('Overview')
    ui.click('Scan once')
    allowed = {'root-ok.jpg', 'Vacation/visible.jpg'}
    if not fixed:
        allowed.update(('private.jpg', 'passport.jpg', 'Hidden/one.jpg', 'Archive/two.jpg'))
    ui.control(f'{len(allowed)} uploaded', ('label',), prefix=True)
    first = transfers(allowed)
    ui.snapshot('firstFilteredScan')
    result = {'desktop': subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
              'protocol': os.environ['XDG_SESSION_TYPE'], 'firstSavedLists': initial,
              'firstUploadedFiles': first, 'firstMappings': rows()}
    if fixed:
        ui.click('Folders')
        ui.open_filters()
        ui.edit_list('File extensions', '.jpg; .png, .webp')
        ui.click('Save changes')
        ui.control('Configuration saved', ('label',))
        expected_filters['extensions'] = ['.jpg', '.png', '.webp']
        assert saved_filters() == expected_filters
        config = profile / 'active/config.yaml'
        saved = config.read_bytes()
        ui.click('Overview')
        ui.click('Scan once')
        ui.control('2 uploaded  ·  0 downloaded  ·  2 unchanged', ('label',), prefix=True)
        allowed.update(('map.png', 'leaf.webp'))
        transfers(allowed)
        ui.click('Quit')
        assert app.wait(timeout=12) == 0
        app = ui.relaunch()
        ui.wait(ui.worker_pid, 'watcher reopened with the three saved filter lists')
        ui.control('0 uploaded  ·  0 downloaded  ·  4 unchanged  ·  0 pending  ·  0 failed', ('label',))
        assert saved_filters() == expected_filters and config.read_bytes() == saved
        create('Archive/after-restart.png')
        create('Vacation/after-restart.webp')
        allowed.add('Vacation/after-restart.webp')
        transfers(allowed)
        ui.control('0 uploaded  ·  0 downloaded  ·  5 unchanged  ·  0 pending  ·  0 failed', ('label',))
        ui.snapshot('filteredWatcherAfterRestart')
        result.update(savedListsAfterRestart=saved_filters(), configSha256=hashlib.sha256(saved).hexdigest(),
                      postedAfterRestart=transfers(allowed), mappingsAfterRestart=rows())
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    assert all((media / name).read_bytes() == data for data, name in bodies.items())
    result['sha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in (exe, exe.with_name('immich-folder-watch-worker'))}
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
