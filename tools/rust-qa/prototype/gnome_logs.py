"""Observe saved activity and a relative file-log destination on the disposable GNOME desktop."""
import hashlib
import json
import subprocess

from worker_flow import KEY, PHOTO


def invoke(exe, profile, action, draft=None):
    child = subprocess.run([exe.with_name('immich-folder-watch-worker'), '--profile', profile, action],
                           input=json.dumps(draft) if draft is not None else '', text=True,
                           capture_output=True, check=True, timeout=20)
    return json.loads(child.stdout)


def prepare(exe, profile, media, url):
    draft = invoke(exe, profile, 'describe')
    draft.update(serverUrl=url, apiKey=KEY, allowInsecureHttp=True,
                 sources=[{'path': str(media), 'mode': 'uploadAll', 'extensions': ['.jpg']}])
    draft['logging']['target'] = 'journald'
    invoke(exe, profile, 'save', draft)
    (media / 'previous-session.jpg').write_bytes(PHOTO)


def verify(app, exe, profile, peer, output, ui):
    first = app.pid
    ui.control('1 uploaded', ('label',), prefix=True)
    ui.click('Quit')
    assert app.wait(timeout=12) == 0 and peer.uploads == [PHOTO]
    saved = invoke(exe, profile, 'describe')
    previous, = [line for line in saved['activity'] if 'Scan finished. Uploaded 1,' in line]
    assert KEY not in previous
    app = ui.relaunch('desktop-reopened.log')
    second = app.pid
    assert first != second
    ui.control('0 uploaded', ('label',), prefix=True)
    watching = ui.wait(ui.worker_pid, 'restarted monitoring process')
    config = profile / 'active/config.yaml'
    before = config.read_bytes()
    ui.click('Connection')
    edited = 'http://127.0.0.1:9/api'
    ui.type_field('Immich API URL', edited)
    ui.click('Open logs')
    ui.control('Close log', ('button',))
    ui.control(previous, ('label',))
    ui.snapshot('priorSessionLog')
    ui.click('Close log')
    assert ui.displayed_url() == edited and ui.worker_pid() == watching and config.read_bytes() == before
    ui.click('Quit')
    ui.click('Discard and quit')
    assert app.wait(timeout=12) == 0

    relative = 'diagnostics from the saved profile'
    saved = invoke(exe, profile, 'describe')
    saved['logging'].update(target='file', logDirectory=relative)
    invoke(exe, profile, 'save', saved)
    assert invoke(exe, profile, 'describe')['logging']['logDirectory'] == relative
    folder = profile / 'active' / relative
    daily, = folder.glob('immich-folder-watch-*.log')
    assert 'Settings saved.' in daily.read_text() and KEY not in daily.read_text()
    app = ui.relaunch('desktop-file-log.log')
    third = app.pid
    ui.control('0 uploaded', ('label',), prefix=True)
    watcher = ui.wait(ui.worker_pid, 'monitoring with file logging')
    ui.click('Connection')
    ui.click('Open logs')
    uri = folder.as_uri()
    ui.wait(lambda: uri in [location.rstrip('/') for location in ui.open_locations()],
            'saved relative directory in the native file manager', 25)
    assert ui.worker_pid() == watcher and peer.uploads == [PHOTO]
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    result = {'desktop': subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
              'protocol': 'Wayland', 'processes': [first, second, third], 'previousSessionLine': previous,
              'watcherWithUnsavedDraft': watching, 'unchangedSavedYamlSha256': hashlib.sha256(before).hexdigest(),
              'editedUrlPreserved': True, 'fileTargetWatcher': watcher, 'savedDirectorySpelling': relative,
              'fileManagerOpenedUri': uri, 'uploadedOnce': True, 'normalQuit': True,
              'sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in (exe, exe.with_name('immich-folder-watch-worker'))}}
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
