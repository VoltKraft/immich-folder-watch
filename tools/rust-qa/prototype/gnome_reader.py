"""Observe Orca speech and keyboard masking in the packaged Linux editor on a private GNOME desktop."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


APP = 'immich-folder-watch'
WORK = Path('/qa')
NAMESPACES = ('mnt', 'pid', 'net', 'ipc', 'user')
KEYS = 'xyz'
CONTROLS = {
    'en': ('Profile opened', 'Connection', 'Immich API URL', 'API key', 'Show API key',
           'Quit', 'Discard and quit'),
    'de': ('Profil geöffnet', 'Verbindung', 'Immich-API-Adresse', 'API-Schlüssel', 'API-Schlüssel anzeigen',
           'Beenden', 'Verwerfen und beenden'),
}


def verify_speech(spoken, audio, labels):
    indices = []
    for label in labels:
        start = indices[-1]+1 if indices else 0
        index = next((i for i in range(start, len(spoken)) if spoken[i].startswith(label)), None)
        if index is None:
            raise ValueError('Missing or out-of-order control announcement')
        indices.append(index)
    protected = spoken[indices[1]+1:indices[2]]
    if protected.count('•') != len(KEYS) or any(re.search(r'\b[xyz]+\b', s, re.I) for s in spoken):
        raise ValueError('The protected keystrokes were not individually masked')
    if len(audio) < 8192 or not any(audio):
        raise ValueError('No non-silent PCM from the traversal')
    return dict(labels=labels, maskedEchoes=len(KEYS), pcmBytes=len(audio),
                pcmSha256=hashlib.sha256(audio).hexdigest())


def package(directory):
    hashes = {name: digest for digest, name in
              (line.split(None, 1) for line in (directory/'SHA256SUMS').read_text().splitlines())}
    for name in (APP, APP+'-worker', 'REVISION.txt'):
        if hashlib.sha256((directory/name).read_bytes()).hexdigest() != hashes[name]:
            raise ValueError('Package digest mismatch for '+name)
    return dict(revision=(directory/'REVISION.txt').read_text().strip(),
                desktopSha256=hashes[APP], workerSha256=hashes[APP+'-worker'])


def exercise(stack, observer, reader, language):
    from desktop_input import Atspi, GLib, nodes, tap
    from session import checked_start, check_alive, german_editor_env, wait_for

    opened, page, address, key_name, toggle, quit_label, discard = CONTROLS[language]
    labels = (address+' entry', key_name+' password text', toggle+' check box')
    profile = Path('/tmp/test-profile')
    log = WORK/'desktop.log'
    env = german_editor_env() if language == 'de' else os.environ.copy()
    app = checked_start(stack, ['/app/'+APP, '--profile', str(profile)], log, env=env)

    def control(name, roles=(), focused=False):
        def find():
            check_alive(app, log)
            try:
                for node in nodes(app.pid):
                    if node.get_name() == name and (not roles or node.get_role_name() in roles):
                        if not focused or node.get_state_set().contains(Atspi.StateType.FOCUSED):
                            return node
            except GLib.Error:
                return None
        return wait_for(find, 10, 'Missing control or focus on '+name)

    def click(name):
        item = control(name, ('button', 'push button', 'toggle button', 'radio button'))
        if not Atspi.Action.do_action(item, 0):
            raise RuntimeError('Cannot invoke '+name)

    def heard(label):
        wait_for(lambda: any(s.startswith(label) for s in reader.spoken()[start:]), 8, 'Missing speech for '+label)

    def password():
        return control(key_name, ('password text',), True)

    control(opened)
    observer.focus_for_input()
    initial = (profile/'active/config.yaml').read_bytes()
    click(page)
    url = control(address, ('entry', 'text'))
    start = len(reader.spoken())
    pcm_start = reader.audio.stat().st_size if reader.audio.exists() else 0
    if not Atspi.Component.grab_focus(url):
        raise RuntimeError('Cannot establish initial keyboard focus')
    control(address, ('entry', 'text'), True)
    heard(labels[0])
    tap(observer, 0xff09)
    password()
    heard(labels[1])
    for count, key in enumerate(KEYS, 1):
        tap(observer, ord(key))
        wait_for(lambda: Atspi.Text.get_text(password(), 0, -1) == '•'*count, 4, 'Unexpected protected text')
        wait_for(lambda: reader.spoken()[start:].count('•') == count, 4, 'Missing protected key echo')
    tap(observer, 0xff09)
    reveal = control(toggle, ('check box',), True)
    if reveal.get_state_set().contains(Atspi.StateType.CHECKED):
        raise RuntimeError('Keyboard traversal revealed the replacement')
    heard(labels[2])
    wait_for(lambda: reader.audio.is_file() and reader.audio.stat().st_size > pcm_start+8192,
             8, 'No private speech audio')
    spoken = verify_speech(reader.spoken()[start:], reader.audio.read_bytes()[pcm_start:], labels)
    click(quit_label)
    click(discard)
    if app.wait(timeout=12) != 0 or (profile/'active/config.yaml').read_bytes() != initial:
        raise RuntimeError('The editor did not discard the synthetic draft cleanly')
    return dict(speech=spoken, language=language, orca=reader.version, keyboardTabs=2, protectedLengths=[1, 2, 3],
                revealChecked=False, settingsUnchanged=True, normalExit=True)


def inside():
    if (Path(__file__) != Path('/gnome_reader.py') or Path.home() != Path('/tmp/home')
            or os.environ.get('DBUS_SESSION_BUS_ADDRESS') != 'unix:path=/tmp/session-bus'
            or os.environ.get('XDG_RUNTIME_DIR') != '/tmp/runtime'):
        raise RuntimeError('Use the private namespace launcher')
    outer = json.loads((WORK/'namespace.json').read_text())
    if any(os.readlink('/proc/self/ns/'+key) == outer[key] for key in NAMESPACES):
        raise RuntimeError('The GNOME trial needs separate namespaces')
    sys.path[:0] = ['/driver', '/gui']
    from desktop_input import start_accessibility
    from screen_reader import ScreenReader
    from session import private_session, wait_for
    from wayland import WaylandObserver
    from wayland_input import prepare_shell
    os.umask(0o077)
    Path.home().mkdir()
    Path('/tmp/runtime').mkdir()
    report = package(Path('/app'))
    with ExitStack() as stack:
        private_session(stack)
        prepare_shell(stack, False, False, None)
        observer = WaylandObserver(stack, shell=True, window_title='Immich Folder Watch')
        wait_for(lambda: 'GNOME Shell started at ' in observer.log.read_text(), 15, 'Private GNOME did not start')
        observer.bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties',
                               'Set', observer.variant('(ssv)', ('org.gnome.Shell', 'OverviewActive',
                                                             observer.variant('b', False))),
                               None, observer.flags, 3000, None)
        start_accessibility(stack)
        reader = ScreenReader(stack)
        report.update(exercise(stack, observer, reader, os.environ['IFW_READER_LANGUAGE']))
        report.update(protocol='Wayland', desktop=subprocess.check_output(['gnome-shell', '--version'], text=True).strip())
    (WORK/'result.json').write_text(json.dumps(report, indent=2)+'\n')


def launch(exe, output, language):
    parent = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(parent/'performance'))
    from linux import namespace
    if exe.name != APP:
        raise ValueError('Use the extracted Linux product executable')
    package(exe.parent)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='ifw-reader-') as tmp:
        work = Path(tmp)
        (work/'namespace.json').write_text(json.dumps({k: os.readlink('/proc/self/ns/'+k) for k in NAMESPACES}))
        cmd = namespace(work, exe.parent, None, desktop_spike=True)
        cmd[cmd.index('--chdir'):] = ['--ro-bind', str(parent/'gui'), '/gui',
                                      '--ro-bind', str(Path(__file__).resolve()), '/gnome_reader.py',
                                      '--setenv', 'XDG_RUNTIME_DIR', '/tmp/runtime',
                                      '--setenv', 'IFW_READER_LANGUAGE', language,
                                      '--chdir', '/qa', '--', '/usr/bin/python3', '-B', '/gnome_reader.py', '--inside']
        subprocess.run(cmd, check=True, timeout=100)
        (output/'result.json').write_bytes((work/'result.json').read_bytes())


if __name__ == '__main__':
    if sys.argv[1:] == ['--inside']:
        inside()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--exe', type=Path, required=True)
        parser.add_argument('--output', type=Path, required=True)
        parser.add_argument('--language', choices=CONTROLS, default='en')
        args = parser.parse_args()
        launch(args.exe.resolve(), args.output.resolve(), args.language)
