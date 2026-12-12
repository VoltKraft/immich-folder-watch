"""Confirm the copy in the installed GNOME editor and restart its actual packaged watcher."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from types import SimpleNamespace

from flatpak_import_advice import Atspi, DesktopInput, PROGRAM, REF, app_process, control, sha, start_shell
from import_desktop import watcher_pid
from import_pointer import click_dialog_button
from gi.repository import Gio
sys.path[:0] = ['/portal-fixture', '/apphost-fixture']
from import_profile import stopped_rows
from session import checked_start, check_alive, wait_for


def visible_controls():
    pending = [Atspi.get_desktop(0)]
    labels = []
    for _ in range(600):
        if not pending:
            break
        node = pending.pop()
        if node is None:
            continue
        node.clear_cache()
        if node.get_role_name() in ('button', 'push button', 'label', 'heading', 'alert'):
            labels.append(node.get_name())
        pending.extend(node.get_child_at_index(i) for i in range(min(70, node.get_child_count())))
    return labels


def observe(spec_path):
    spec = json.loads(spec_path.read_bytes())
    root = spec_path.parent
    destination = Path(spec['destination'])
    already_imported = 'existingIds' in spec
    expected_ids = spec.get('existingIds', ['signed-first-id']) + [spec.get('newId', 'installed-rust-id')]
    records = []
    with ExitStack() as stack:
        pipe_log = root / 'installed-copy-pipewire.log'
        pipe = checked_start(stack, ['pipewire'], pipe_log)
        wait_for(lambda: check_alive(pipe, pipe_log) or (Path(os.environ['XDG_RUNTIME_DIR']) / 'pipewire-0').is_socket(),
                 7, 'Private PipeWire did not start')
        checked_start(stack, ['wireplumber'], root / 'installed-copy-wireplumber.log')
        shell_version = subprocess.check_output(['gnome-shell', '--version'], text=True).split()[-1]
        Gio.Settings.new('org.gnome.shell').set_string('welcome-dialog-last-shown-version', shell_version)
        appearance = Gio.Settings.new('org.gnome.desktop.interface')
        appearance.set_boolean('enable-animations', False)
        appearance.set_boolean('enable-hot-corners', False)
        Gio.Settings.sync()
        start_shell(stack, root, 'installed-copy-shell')
        seat = DesktopInput(stack)
        for index in range(2):
            log = root / f'installed-copy-{index}.log'
            child = checked_start(stack, ['flatpak', 'run', '--user', '--env=LC_ALL=en_US.UTF-8', REF], log)
            main = wait_for(lambda: check_alive(child, log) or app_process(PROGRAM), 20, 'Missing installed editor')
            editor = SimpleNamespace(pid=int(main.name), poll=child.poll)
            record = dict(pid=editor.pid, editor=sha(main / 'exe'))
            assert record['editor'] == spec['guiSha256']
            names = (main / 'environ').read_bytes().split(b'\0')
            assert b'SSL_CERT_FILE=/trust.pem' not in names and b'SSL_CERT_DIR=/tmp/empty-certs' not in names
            certificate_bundle = '/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem'
            roots = main / 'root' / certificate_bundle.lstrip('/')
            assert b'-----BEGIN CERTIFICATE-----' in roots.read_bytes()
            record['runtimeTrust'] = dict(path=certificate_bundle, sha256=sha(roots))
            information = (main / 'root/.flatpak-info').read_text().splitlines()
            assert 'app-commit=' + spec['commit'] in information
            record['instance'], = [line.partition('=')[2] for line in information if line.startswith('instance-id=')]
            if index == 0 and not already_imported:
                record['source'] = control(spec['source'], ('label',)).get_name()
                record['destination'] = control(str(destination), ('label',)).get_name()
                if spec['preparedFlatpak']:
                    guidance = ('The update preserved your original .NET profile. Rust will copy its settings and sync history '
                                'to the destination above and start monitoring its folders.')
                else:
                    guidance = ('Quit the .NET app in all sessions and uninstall it, keeping its app data. Rust will open a '
                                'writable copy of its settings and sync history and monitor its configured folders.')
                record['guidance'] = control(guidance, ('label',)).get_name()
                pending = app_process(PROGRAM + '-worker')
                assert pending is None or b'watch' not in (pending / 'cmdline').read_bytes().split(b'\0')
                seat.uncover()
                click_dialog_button(editor, root / 'installed-import-click', 'Import profile',
                                    installed_paths=(record['source'], record['destination']))

            installed = main / 'root/app/bin' / (PROGRAM + '-worker')
            try:
                watcher = wait_for(lambda: watcher_pid(editor, installed), 25, 'No installed watcher under the displayed editor')
            except TimeoutError:
                (root / 'installed-watcher-missing.json').write_text(json.dumps(visible_controls(), indent=2))
                raise
            proc = Path('/proc', str(watcher))
            argv = (proc / 'cmdline').read_bytes().split(b'\0')
            assert argv[argv.index(b'--profile') + 1] == bytes(destination)
            assert 'app-commit=' + spec['commit'] in (proc / 'root/.flatpak-info').read_text()
            record.update(workerPid=watcher, worker=sha(proc / 'exe'), selection=argv[argv.index(b'--expect-profile') + 1].decode())
            assert record['worker'] == spec['workerSha256']
            if already_imported:
                assert record['selection'] == spec['selection']
            clock = spec['oldClock'] if index == 0 else records[0]['nextClock']
            record['clock'] = control('.*' + re.escape(clock), ('label',), pattern=True).get_name()
            try:
                count = len(expected_ids) - 1 + index
                record['initialScan'] = control(f'0 uploaded.*{count} unchanged.*0 failed', ('label',), pattern=True).get_name()
            except TimeoutError:
                (root / 'installed-missing-scan.json').write_text(json.dumps(visible_controls(), indent=2))
                raise
            if index == 0:
                with Path(spec['photo']).open('xb') as photo:
                    photo.write(bytes.fromhex(spec['bodyHex']))
                record['transfer'] = control('1 uploaded.*0 failed', ('label',), pattern=True).get_name()
            elif not already_imported:
                (root / 'installed-watcher.json').write_text(json.dumps(record))
                wait_for(lambda: check_alive(child, log) or (root / 'old-visit-finished').is_file(), 110,
                         'The independent signed editor and restore attempt did not finish in time')
                assert watcher_pid(editor, installed) == watcher

            seat.uncover()
            assert Atspi.Action.do_action(control('Quit', ('button',)), 0)
            try:
                status = child.wait(timeout=6)
            except subprocess.TimeoutExpired:
                seat.close_window()
                status = child.wait(timeout=14)
            assert status == 0
            wait_for(lambda: not (proc / 'exe').exists(), 8, 'Watcher survived normal Quit')
            state = stopped_rows(destination / 'active/sync-state.db')
            record['rows'] = state
            record['nextClock'] = state['sync_account_status'][0]['last_successful_sync_utc']
            (root / f'installed-stopped-{index}.json').write_text(json.dumps(record, indent=2))
            asset_ids = [row['asset_id'] for row in state['sync_entries']]
            assert asset_ids == expected_ids, asset_ids
            assert record['nextClock'] > spec['oldClock']
            records.append(record)
    assert records[0]['rows'] == records[1]['rows'] and records[0]['selection'] == records[1]['selection']
    assert records[0]['pid'] != records[1]['pid'] and records[0]['workerPid'] != records[1]['workerPid']
    assert records[0]['instance'] != records[1]['instance']
    (root / 'installed-gui.json').write_text(json.dumps(records, indent=2) + '\n')


if __name__ == '__main__':
    observe(Path(sys.argv[1]))
