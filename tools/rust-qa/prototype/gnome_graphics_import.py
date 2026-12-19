"""Private GNOME graphics trial for a confirmed, delayed .NET profile import."""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess


CALLS = Path('/tmp/import-calls')
DONOR = Path('/tmp/home/.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch')


def prepare(desktop, worker):
    assert Path.home() == Path('/tmp/home') and os.environ['IFW_QA_ISOLATED'] == '1'
    for name in ('FLATPAK_SYSTEM_DIR', 'FLATPAK_USER_DIR', 'FLATPAK_CONFIG_DIR'):
        directory = Path('/tmp') / name.lower()
        directory.mkdir(mode=0o700)
        os.environ[name] = str(directory)
    subprocess.run(['ostree', f"--repo={os.environ['FLATPAK_SYSTEM_DIR']}/repo",
                    'init', '--mode=bare-user-only'], check=True)
    DONOR.mkdir(mode=0o700, parents=True)
    subprocess.run([worker, '--profile', '/tmp/profile', 'scan'], stdout=subprocess.DEVNULL,
                   check=True, timeout=10)
    for name in ('config.yaml', 'sync-state.db'):
        shutil.copyfile(Path('/tmp/profile/active')/name, DONOR/name)
    original = {entry.name: entry.read_bytes() for entry in DONOR.iterdir()}
    selection = json.loads(subprocess.check_output([worker, 'select-profile', '--offer-import']))
    offer = selection['importOffer']
    assert not offer['resume'] and offer['source'] == str(DONOR)
    assert not Path(offer['destination']).exists()
    # The editor resolves its worker next to its executable. Keep the two
    # original binaries read-only and place the delay only in this private pair.
    pair = Path('/tmp/pair')
    pair.mkdir(mode=0o700)
    shutil.copy(desktop, pair/desktop.name)
    shim = pair/worker.name
    shim.write_text("""#!/usr/bin/python3
import json, os, signal, sys
args = sys.argv[1:]
with open('/tmp/import-calls', 'a') as log:
    print(json.dumps([os.getpid(), os.getppid(), args]), file=log)
if 'import-legacy' in args:
    os.kill(os.getpid(), signal.SIGSTOP)
worker = '/app/immich-folder-watch-worker'
os.execv(worker, [worker, *args])
""")
    shim.chmod(0o700)
    return pair/desktop.name, offer, original


def calls(verb):
    return [row for row in map(json.loads, CALLS.read_text().splitlines()) if verb in row[2]]


def single_import(rows, editor, offer):
    (pid, parent, args), = rows
    assert parent == editor
    assert args == ['--profile', offer['destination'], 'import-legacy',
                    offer['source'], '--expect-offer', offer['token']]
    return pid


def decision(rows, editor, selected, destination, quit_requested):
    assert selected['path'] == destination and len(selected['selection']) == 64
    choices = [args for _, parent, args in rows if parent == editor]
    expected = [['select-profile', '--offer-import']]
    if not quit_requested:
        expected.append(['--profile', destination, '--expect-profile', selected['selection'], 'select-profile'])
    assert choices == expected


def stopped(pid, parent):
    fields = dict(line.split(':', 1) for line in Path(f'/proc/{pid}/status').read_text().splitlines())
    assert int(fields['PPid']) == parent
    return fields['State'].split()[0] == 'T'


def check(mode, app, worker, display, events, log, control, watcher, peer, offer, original):
    from desktop_input import Atspi, GLib
    from gnome_graphics import replaced
    from session import wait_for
    from worker_flow import PHOTO

    def election():
        def query(method, args=None):
            return display.bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
                                         'org.freedesktop.DBus', method, args, None,
                                         display.flags, 3000, None).unpack()[0]

        name, = [name for name in query('ListNames')
                 if name.startswith('io.github.voltkraft.ImmichFolderWatch.Prototype.p')]
        assert query('GetConnectionUnixProcessID', GLib.Variant('(s)', (name,))) == app.pid
        return name

    def activate():
        subprocess.run(['/app/immich-folder-watch'], check=True, timeout=8)

    def shown(label):
        assert app.poll() is None
        return display.poll() and events.read_bytes().count(b'F') >= 2 and control(label)

    def pending():
        assert app.poll() is None and stopped(pid, app.pid)
        assert not watcher() and not Path(offer['destination']).exists()
        assert single_import(calls('import-legacy'), app.pid, offer) == pid
        assert election() == initial

    report = dict(importLoss=mode, editorPid=app.pid)
    try:
        button = wait_for(lambda: shown('Import profile'), 25, 'Initial import confirmation')
        initial = election()
        assert not calls('import-legacy')
        assert Atspi.Action.do_action(button, 0)
        wait_for(lambda: shown('Importing profile…') and calls('import-legacy'), 8, 'Confirmed import')
        pid = single_import(calls('import-legacy'), app.pid, offer)
        wait_for(lambda: stopped(pid, app.pid), 3, 'Import gate')
        pending()
        report.update(importPid=pid, confirmed=True)
        Path('/qa/fault-on-next-submit').touch(exist_ok=False)
        wait_for(lambda: 'GRAPHICS_DRIVER_SIGNAL vkQueueSubmit returned VK_ERROR_DEVICE_LOST' in log.read_text(),
                 8, 'No driver loss during import')
        assert 'GRAPHICS_DRIVER_QUEUE_IDLE result=0 ' in log.read_text()
        report.update(lost=True, queueFinished=True)
        wait_for(lambda: shown('Importing profile…') and len(display.events) >= 3, 12, 'Restored import dialog')
        assert replaced(display.events) and len(display.mapped) == 1
        pending()
        activate()
        pending()
        report.update(pendingActivation=True, retainedElection=True)
        if mode == 'quit':
            display.bus.call_sync(initial, '/io/github/voltkraft/ImmichFolderWatch/Prototype',
                                  'org.freedesktop.Application', 'ActivateAction',
                                  GLib.Variant('(sava{sv})', ('quit', [], {})), None, display.flags, 3000, None)
            frames = events.read_bytes().count(b'F')
            wait_for(lambda: events.read_bytes().count(b'F') >= frames + 3, 5, 'Quit while pending')
            pending()
        report['released'] = True
        os.kill(pid, signal.SIGCONT)
        if mode == 'complete':
            def watching():
                assert not shown('Review paths again'), 'The import returned an error'
                return shown('Stop watching') and watcher()

            active = wait_for(watching, 20, 'Watching imported profile')
            changed = election()
            assert changed != initial
            activate()
            assert election() == changed and watcher() == active
            Path('/tmp/media/imported.jpg').write_bytes(PHOTO)
            wait_for(lambda: peer.uploads, 20, 'Upload after import')
            assert watcher() == active and peer.uploads == [PHOTO]
            report.update(watcherPid=active, destinationActivation=True)
            # The peer sees the request before the UI presents its next
            # frame. Resolve the action in that new accessibility tree.
            frames = events.read_bytes().count(b'F')
            button = wait_for(lambda: events.read_bytes().count(b'F') > frames and shown('Quit'),
                              15, 'No presented Quit action after the imported upload')
            assert election() == changed and watcher() == active and peer.uploads == [PHOTO]
            report['presentedAfterUpload'] = events.read_bytes().count(b'F') - frames
            assert Atspi.Action.do_action(button, 0)
        assert app.wait(timeout=15) == 0
        assert not Path(f'/proc/{pid}').exists()
        assert single_import(calls('import-legacy'), app.pid, offer) == pid
        selected = json.loads(subprocess.check_output([worker, 'select-profile']))
        decision(calls('select-profile'), app.pid, selected, offer['destination'], mode == 'quit')
        if mode == 'quit':
            assert not calls('watch') and not peer.uploads
        else:
            assert not Path(f'/proc/{active}').exists() and peer.uploads == [PHOTO]
            (child, parent, args), = calls('watch')
            assert child == active and parent == app.pid
            assert args[:5] == ['--profile', selected['path'], '--expect-profile', selected['selection'], 'watch']
        assert {entry.name: entry.read_bytes() for entry in DONOR.iterdir()} == original
        report.update(oneImport=True, donorPreserved=True, decisionVerified=True, passed=True)
    finally:
        display.poll()
        if report.get('confirmed') and not report.get('released'):
            status = Path(f'/proc/{pid}/status')
            if status.exists():
                fields = dict(line.split(':', 1) for line in status.read_text().splitlines())
                report.update(pendingParent=int(fields['PPid']), pendingState=fields['State'].split()[0])
        report.update(exit=app.poll(), events=display.events, uploads=len(peer.uploads))
        Path('/qa/result.json').write_text(json.dumps(report, indent=2)+'\n')
