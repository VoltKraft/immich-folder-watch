"""Observe the ordinary saved-key controls on a private GNOME desktop without retaining credentials."""
from contextlib import closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import subprocess
import sys
import threading

from gnome_logs import invoke
from worker_flow import KEY, Peer


# Retired Flatpak profile from the signed cbf4e11 repeat-import trial.
DONOR = {
    'config.yaml': 'cc0412e3a387bcb70c8847b1fb137381f96e1b6a6a5fd70741942f0e2f01a3e8',
    'sync-state.db': '2d0f50a0043277cf1f4f29578a6ee37fc81a63b03995d592b63e5136c419aeb6',
}


class LocalPeer(Peer):
    def accept(self):
        if self.headers.get('x-api-key') == self.server.key:
            self.server.authenticated += 1
            self.headers.replace_header('x-api-key', KEY)
        return self.request()

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = accept


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def history(path):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
        return {table: db.execute(f'SELECT rowid,* FROM {table} ORDER BY rowid').fetchall()
                for table in ('sync_entries', 'sync_account_status')}


def prepare(stack, exe, profile, media, archive):
    worker = exe.with_name('immich-folder-watch-worker')
    peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), LocalPeer))
    peer.rejected_key_requests = peer.authenticated = 0
    peer.key = secrets.token_hex(18)
    donor = None
    if archive:
        donor = Path.home() / '.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
        donor.mkdir(parents=True, mode=0o700)
        (Path.home() / '.local/share').mkdir(mode=0o700, parents=True, exist_ok=True)
        for name, expected in DONOR.items():
            raw = (archive / name).read_bytes()
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError('Expected the retained synthetic cbf4e11 Flatpak handover profile')
            (donor / name).write_bytes(raw)
        match = re.search(rb"^\s*apiKey:[ \t]*'([A-Za-z0-9_-]+)'[ \t]*$", (donor / 'config.yaml').read_bytes(), re.M)
        if not match:
            raise ValueError('Unexpected credential representation in pinned synthetic YAML')
        peer.key = match[1].decode('ascii')
        receipt = subprocess.run([worker, '--profile', profile, 'import-legacy', donor], check=True,
                                 capture_output=True, timeout=30)
        assert not json.loads(receipt.stdout)['alreadyImported']
        assert digest(profile / 'active/config.yaml') == DONOR['config.yaml']
        records = history(donor / 'sync-state.db')
        assert records['sync_entries'] and history(profile / 'active/sync-state.db') == records
    threading.Thread(target=peer.serve_forever, daemon=True).start()
    stack.callback(peer.shutdown)
    draft = invoke(exe, profile, 'describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True,
                 sources=[{'path': str(media), 'mode': 'uploadAll', 'extensions': ['.jpg']}])
    draft['logging']['target'] = 'journald'
    draft['apiKey'] = peer.key
    saved = invoke(exe, profile, 'save', draft)
    assert saved['hasApiKey']
    return peer, donor


def verify(app, exe, profile, trial, mode, diagnostics, evidence, ui, atspi):
    from gi.repository import GLib

    peer, donor = trial
    original = peer.key
    replacement, newer = secrets.token_hex(18), secrets.token_hex(18)
    redacted = (original, replacement, newer)
    fixed = mode == 'saved'
    toggle = 'Show API key' if fixed else 'Show entered API key'
    copy = 'Copy saved API key'
    roles = ('entry', 'text', 'password text')
    yaml = profile / 'active/config.yaml'
    saved_digest = digest(yaml)
    processes = [app.pid]
    result = {'desktop': subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
              'protocol': os.environ['XDG_SESSION_TYPE'], 'mode': mode, 'imported': bool(donor),
              'sha256': {p.name: digest(p) for p in (exe, exe.with_name('immich-folder-watch-worker'))}}

    def stage(name):
        # A failed run retains the last operation without collecting a window tree or child output.
        (evidence / 'stage.txt').write_text(name + '\n')

    def visible_text():
        for node in ui.nodes():
            yield node.get_name() or ''
            if 'Text' in node.get_interfaces():
                yield atspi.Text.get_text(node, 0, -1) or ''

    def safe(words):
        assert all(secret not in text for text in words for secret in redacted), 'Credential visible outside its reveal'

    def field():
        return ui.control('API key', roles)

    def value():
        return atspi.Text.get_text(field(), 0, -1)

    def checked():
        return ui.control(toggle, ('check box',)).get_state_set().contains(atspi.StateType.CHECKED)

    def unmapped():
        try:
            return not any(node.get_role_name() == 'frame' for node in ui.nodes())
        except GLib.Error:
            # Mutter can retire the frame between two accessibility queries.
            return False

    def hidden():
        def masked_tree():
            try:
                assert not checked()
                saw_toggle = False
                for text in visible_text():
                    # Check each value immediately, even if a later node
                    # disappears from the AT-SPI tree during this traversal.
                    safe((text,))
                    assert text != copy
                    saw_toggle |= text == toggle
                return saw_toggle
            except GLib.Error:
                return False
        ui.wait(masked_tree, 'a complete masked accessibility tree')

    def show_saved(expected):
        ui.click(toggle)
        ui.control(copy, ('button',))
        ui.wait(lambda: any(t == expected for t in visible_text()), 'the previously saved test value')
        assert checked() and value() != expected

    def inspect_outputs():
        safe([json.dumps(invoke(exe, profile, action)) for action in ('describe', 'logs')])
        safe([p.read_text(errors='replace') for p in diagnostics.glob('*.log')])
        assert not list(diagnostics.glob('*.png')) and not list((diagnostics.parent / 'frames').iterdir())

    def reopen():
        ui.click('Quit')
        assert app.wait(timeout=12) == 0
        child = ui.relaunch()
        processes.append(child.pid)
        assert len(set(processes)) == len(processes)
        ui.wait(ui.worker_pid, 'new editor monitoring the saved profile')
        return child

    stage('restart')
    ui.wait(ui.worker_pid, 'initial saved watcher')
    app = reopen()
    ui.click('Connection')
    hidden()
    stage('saved reveal')
    if fixed:
        show_saved(original)
        ui.click(toggle)
        hidden()
        show_saved(original)
        ui.click('Overview')
        safe(visible_text())
        ui.click('Connection')
        hidden()
        show_saved(original)
        close_other = ui.focus_away()
        try:
            ui.wait(lambda: not checked(), 'saved value hidden while the second application holds focus')
            hidden()
        finally:
            close_other()
        ui.tray_reopen()
        hidden()
        show_saved(original)
        ui.focus()
        ui.key(0xffe9, True)
        ui.tap(0xffc1)
        ui.key(0xffe9, False)
        ui.wait(unmapped, 'key-bearing editor hidden')
        ui.tray_reopen()
        hidden()
        show_saved(original)
        ui.click(copy)
        # Native paste into the masked replacement input proves clipboard equality entirely
        # inside the private editor. The original value never leaves the disposable session.
        assert atspi.Component.grab_focus(field())
        ui.wait(lambda: field().get_state_set().contains(atspi.StateType.FOCUSED), 'masked replacement focus')
        ui.key(0xffe3, True)
        ui.tap(ord('v'))
        ui.key(0xffe3, False)
        ui.control('Unsaved changes', ('label',))
        hidden()
        ui.click(toggle)
        ui.wait(lambda: value() == original, 'native paste of the explicitly copied saved value')
        ui.click(toggle)
        result.update(savedRevealedAfterRestart=True, remasked=True, navigationRemasked=True, otherApplicationFocusRemasked=True,
                      trayHideAndOpenRemasked=True, nativeClipboardMatched=True, pasteHidStoredValue=True)
    else:
        ui.click(toggle)
        safe(visible_text())
        result['savedRevealedAfterRestart'] = False
        ui.click(toggle)

    stage('replacement and discard')
    ui.enter(replacement)
    hidden()
    ui.click(toggle)
    ui.wait(lambda: value() == replacement, 'explicitly revealed unsaved replacement')
    assert all(original not in text for text in visible_text())
    assert not any(n.get_name() == copy for n in ui.nodes())
    if fixed:
        ui.click('Folders')
        ui.click('Connection')
        hidden()
    else:
        ui.click(toggle)
    ui.click('Quit')
    ui.click('Discard and quit')
    assert app.wait(timeout=12) == 0 and digest(yaml) == saved_digest
    app = ui.relaunch()
    processes.append(app.pid)
    ui.wait(ui.worker_pid, 'watching after discard and restart')
    ui.click('Connection')
    hidden()
    if fixed:
        show_saved(original)
        ui.click(toggle)
        hidden()
    result.update(replacementRevealed=True, discardPreservedConfiguration=True)

    if fixed:
        stage('stale revision during monitoring')
        watcher = ui.wait(ui.worker_pid, 'saved watcher before external comment')
        ui.click('Folders')
        ui.click('Include subfolders')
        ui.click('Connection')
        # A comment on this disposable configuration changes its revision without changing
        # any credential, monitored folder or worker operation.
        with yaml.open('ab') as stream:
            stream.write(b'\n# Synthetic revision changed outside the editor.\n')
        commented = digest(yaml)
        msg = 'Could not show the saved API key. Reload the saved profile and try again.'
        ui.click(toggle)
        ui.control(msg, ('label',))
        hidden()
        resume = 'Stop watching and reload saved profile'
        ui.click(resume)
        ui.click('Keep editing')
        ui.control('Unsaved changes', ('label',))
        assert ui.worker_pid() == watcher and digest(yaml) == commented
        ui.click(resume)
        ui.click('Reload saved settings')
        ui.control('Profile opened', ('label',))
        ui.click('Overview')
        ui.control('Start watching', ('button',))
        assert not ui.worker_pid() and digest(yaml) == commented
        ui.click('Connection')
        hidden()
        show_saved(original)
        ui.click(toggle)
        hidden()
        result.update(staleRefusedWhileWatching=True, keepEditingPreservedWatcherAndDraft=True,
                      explicitDrainReloadedAndStayedPaused=True)
        stage('stale revision while paused')
        draft = invoke(exe, profile, 'describe')
        new_version = invoke(exe, profile, 'save', dict(draft, apiKey=newer))
        assert new_version['revision'] != draft['revision']
        peer.key = newer
        after_change = digest(yaml)
        ui.click('Connection')
        ui.click(toggle)
        ui.control(msg, ('label',))
        hidden()
        ui.click('Reload saved profile')
        ui.control('Profile opened', ('label',))
        ui.click('Connection')
        hidden()
        show_saved(newer)
        ui.click(toggle)
        hidden()
        assert digest(yaml) == after_change
        result.update(staleRefusedBeforeShowingEitherValue=True, reloadRevealedNewValue=True)
    stage('ordinary status and logs')
    ui.click('Overview')
    safe(visible_text())
    ui.click('Open logs')
    ui.control('Close log', ('button',))
    safe(visible_text())
    ui.click('Close log')
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    inspect_outputs()
    assert peer.authenticated and len(set(processes)) == len(processes)
    if donor:
        assert all(digest(donor / name) == expected for name, expected in DONOR.items())
        records = history(donor / 'sync-state.db')
        assert history(profile / 'active/sync-state.db') == records
        result.update(retiredDonorUnchanged=True, importedMappings=len(records['sync_entries']),
                      importedMappingsAndClocksPreserved=True)
    result.update(noCredentialInStatusDescribeOrLogs=True, capturedFrames=0, editorProcesses=processes)
    (evidence / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    stage('passed')


def focus_witness(marker):
    import gi
    gi.require_version('Gtk', '4.0')
    from gi.repository import Gtk

    app = Gtk.Application(application_id='org.example.IfwPrivateFocus')
    def activate(application):
        window = Gtk.ApplicationWindow(application=application, title='Private focus witness')
        window.set_default_size(360, 140)
        window.connect('map', lambda *args: marker.with_suffix('.mapped').touch())
        def activated(w, prop):
            if w.is_active():
                marker.touch()
            else:
                marker.unlink(missing_ok=True)
        window.connect('notify::is-active', activated)
        window.present()
    app.connect('activate', activate)
    app.run([])


if __name__ == '__main__' and len(sys.argv) == 3 and sys.argv[1] == '--focus-witness':
    focus_witness(Path(sys.argv[2]))
