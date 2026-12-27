"""Read the packaged GNOME editor's language, selected preference and local version with GitHub unavailable."""
import argparse
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

from gnome_desktop import RefusingReleaseProxy
from gnome_portable_update import TABS, extract, sha

QA = Path(__file__).resolve().parents[1]
# Expected languages match the signed .NET Linux application's startup-language corpus.
CASES = (
    ('german-over-english', 'DE', {'LANG': 'en_US.UTF-8'}, 'de', 'Deutsch'),
    ('english-over-german', ' En ', {'LANG': 'de_CH.UTF-8'}, 'en', 'English'),
    ('empty-lc-all', 'AUTO', {'LC_ALL': '', 'LC_MESSAGES': 'de_CH.UTF-8'}, 'en', 'System default'),
    ('iso-three', 'auto', {'LANG': 'deu_DE'}, 'de', 'Systemsprache'),
    ('unknown-code', 'de-DE', {'LANG': 'en_US.UTF-8'}, 'en', 'System default'),
)


def observe(args):
    sys.path[:0] = [str(QA/'prototype/shipping-handover'), str(QA/'gui'), str(QA/'performance'), str(QA/'gui/flatpak')]
    from import_desktop import Atspi, checked_start, control_in, nodes, start_shell, wait_for

    worker = args.executable.with_name('immich-folder-watch-worker')
    with ExitStack() as stack:
        start_shell(stack, args.output, 'gnome')
        proxy = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), RefusingReleaseProxy))
        proxy.attempts = []
        thread = threading.Thread(target=proxy.serve_forever, daemon=True)
        thread.start()
        stack.callback(thread.join)
        stack.callback(proxy.shutdown)
        reports = []
        for name, saved, locale, expected, selected in CASES:
            profile = args.work / name
            env = {k:v for k,v in os.environ.items() if k not in ('LC_ALL', 'LC_MESSAGES', 'LANG', 'LANGUAGE')}
            env.update(locale, HTTPS_PROXY=f'http://127.0.0.1:{proxy.server_port}', NO_PROXY='127.0.0.1')
            subprocess.run([worker, '--profile', profile, 'describe'], check=True, stdout=subprocess.DEVNULL, env=env)
            config = profile/'active/config.yaml'
            raw = f"# Existing user setting\nlocalization: {{language: '{saved}'}}\nwatch: {{sources: []}}\n".encode()
            config.write_bytes(raw)
            identity = config.stat().st_ino
            german = expected == 'de'
            settings, language, quit_label = ('Einstellungen', 'Sprache', 'Beenden') if german else ('Settings', 'Language', 'Quit')
            version_title = 'Version des Rust-Prototyps' if german else 'Rust prototype version'
            version_label = f'{version_title}: 0.0.0 ({args.revision[:12]})'
            log = args.output / (name + '.log')
            before = len(proxy.attempts)
            app = checked_start(stack, [args.executable, '--profile', profile], log, env=env)

            def control(label, roles):
                try:
                    return control_in(app, log, label, roles)
                except TimeoutError:
                    visible = [(n.get_role_name(), n.get_name()) for n in nodes(app.pid) if n.get_name()]
                    (args.output/(name + '-controls.json')).write_text(json.dumps(visible, indent=2) + '\n')
                    raise

            def click(label, roles):
                assert Atspi.Action.do_action(control(label, roles), 0), label

            control('Profil geöffnet' if german else 'Profile opened', 'label')
            wait_for(lambda: len(proxy.attempts) > before, 15, 'Release lookup did not reach the refusing proxy')
            assert control(version_label, 'label').get_name() == version_label
            click(settings, TABS)
            click(language, 'combo box')
            option = control(selected, TABS)
            states = [state.value_nick for state in option.get_state_set().get_states()]
            assert any(s in states for s in ('checked', 'selected', 'pressed')), (name, selected, states)
            live = []
            if name == 'german-over-english':
                # Returning to System must resolve against the original English
                # environment while the same German editor is open.
                click('Systemsprache', TABS)
                english = f'Rust prototype version: 0.0.0 ({args.revision[:12]})'
                live.append(control(english, 'label').get_name())
                click('Language', 'combo box')
                click('Deutsch', TABS)
                live.append(control(version_label, 'label').get_name())
            else:
                assert Atspi.Action.do_action(option, 0)
            click(quit_label, 'button')
            if live:
                click('Verwerfen und beenden', 'button')
            assert app.wait(timeout=12) == 0
            assert config.stat().st_ino == identity and config.read_bytes() == raw
            requests = proxy.attempts[before:]
            assert requests and all(request == ('api.github.com:443', False) for request in requests)
            reports.append(dict(case=name, saved=saved, locale=locale, language=expected, selection=selected,
                                controlStates=states, header=version_label, liveLanguageSwitch=live,
                                editorPid=app.pid, quitExit=app.returncode,
                                unchangedConfigSha256=sha(config), releaseRequests=requests))
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--work', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--executable', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--revision', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.work:
        (args.output/'observations.json').write_text(json.dumps(observe(args), indent=2) + '\n')
        return
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='ifw-gnome-profile-language-') as name:
        work = Path(name)
        exe, package = extract(args.archive.resolve(), work/'package')
        env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy') and k not in
               ('DISPLAY','WAYLAND_DISPLAY','DBUS_SESSION_BUS_ADDRESS','DBUS_SYSTEM_BUS_ADDRESS','LD_PRELOAD')}
        for key in ('HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_CACHE_HOME','XDG_STATE_HOME','XDG_RUNTIME_DIR'):
            path = work / key.lower()
            path.mkdir(mode=0o700)
            env[key] = str(path)
        env.update(XDG_CURRENT_DESKTOP='GNOME', XDG_SESSION_TYPE='wayland', GSETTINGS_BACKEND='keyfile',
                   GIO_USE_VFS='local', ATSPI_DBUS_IMPLEMENTATION='dbus-daemon', LC_ALL='C.UTF-8')
        cmd = ['dbus-run-session','--',sys.executable,'-B',Path(__file__).resolve(),args.archive.resolve(),
               '--output',output,'--work',work,'--executable',exe,'--revision',package['revision']]
        with (output/'session.log').open('w') as log:
            subprocess.run(cmd, check=True, timeout=220, env=env, stdout=log, stderr=subprocess.STDOUT)
        result = dict(package=package, gnome=subprocess.check_output(['gnome-shell','--version'],text=True).strip(),
                      protocol='Wayland', observations=json.loads((output/'observations.json').read_bytes()))
        (output/'result.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
