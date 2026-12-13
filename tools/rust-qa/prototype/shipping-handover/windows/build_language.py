"""Read the build label and the selected language from two standard-user packaged editors."""
import argparse
from contextlib import closing
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import platform
from pathlib import Path, PureWindowsPath
import re
import runpy
import sqlite3
import subprocess
import tempfile
import threading

HERE = Path(__file__).resolve().parent
CASES = {'eN': ('English', 'Rust prototype version'), 'DE': ('Deutsch', 'Version des Rust-Prototyps')}
LABELS = {'eN': ('Overview', 'Folders', 'Connection', 'Immich API URL', 'API key'),
          'DE': ('Übersicht', 'Ordner', 'Verbindung', 'Immich-API-Adresse', 'API-Schlüssel')}


class RefusingProxy(BaseHTTPRequestHandler):
    def do_CONNECT(self):
        self.send_error(403)
        with self.server.log.open('a', encoding='ascii') as out:
            print(self.path, 'key' if 'x-api-key' in self.headers else 'none', 403, file=out)

    def log_message(self, *_):
        pass


def history(path):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        return {name: db.execute(f'SELECT * FROM {name} ORDER BY rowid').fetchall()
                for name in ('sync_entries', 'owned_albums', 'sync_account_status', 'sync_timestamp_repairs')}


def verify_navigation(case):
    assert case['consoleSession'] == case['session'] > 0
    overview, folders, connection, url, key = LABELS[case['saved']]
    expected = [('Focus', overview, 'Button'), ('Tab', folders, 'Button'), ('Tab', connection, 'Button'),
                ('Space', url, 'Edit'), ('Focus', url, 'Edit'), ('Tab', key, 'Edit'), ('Shift+Tab', url, 'Edit')]
    for row, (action, name, kind) in zip(case['navigation'], expected, strict=True):
        assert row['action'] == action and row['name'] == name and row['kind'] == 'ControlType.' + kind
        assert row['pid'] == case['editorPid'] and row['masked'] is (name == key)
        if action != 'Space':
            assert row['focused'] is True


def verify(report, revision, login, exe_digest, *, legacy=False, pending_scan=False):
    """Only opt into legacy mode when replaying an archived language-only report."""
    assert re.fullmatch('[a-f0-9]{40}', revision) and report['revision'] == revision
    assert report['executableSha256'] == exe_digest and report['rows'] == {
        'sync_entries':4, 'owned_albums':2, 'sync_account_status':2, 'sync_timestamp_repairs':1}
    cases = report['cases']
    assert [case['saved'] for case in cases] == list(CASES)
    assert len({PureWindowsPath(case['profile']) for case in cases}) == 2
    for case in cases:
        selected, title = CASES[case['saved']]
        assert case['selection'] == selected and case['state'] in ('On', 'Selected', 'Value')
        assert case['header'] == case['before'] == case['after'] == f'{title}: 0.0.0 ({revision[:12]})'
        assert case['editorPid'] > 0 and case['session'] == login['session']
        assert PureWindowsPath(case['editor']) == PureWindowsPath(login['startupTarget'])
        assert case['initialRequests'] >= 1 and case['manualRequests'] >= 1
        assert len(case['requests']) >= case['initialRequests'] + case['manualRequests']
        assert set(case['requests']) == {'api.github.com:443 none 403'}
        assert case['configFileId'] > 0 and re.fullmatch('[a-f0-9]{64}', case['unchangedConfigSha256'])
        if legacy:
            assert 'navigation' not in case and 'consoleSession' not in case
        else:
            verify_navigation(case)
    imported, explicit = cases
    assert '--profile' not in imported['command'] and '--profile' in explicit['command']
    assert explicit['profile'].casefold() in explicit['command'].casefold()
    assert PureWindowsPath(report['importDestination']) == PureWindowsPath(imported['profile'])
    assert report['unchangedDonorSha256'] == imported['unchangedConfigSha256']
    assert PureWindowsPath(report['registeredAfterQuit']) == PureWindowsPath(imported['profile'])
    if pending_scan:
        assert not legacy
        runpy.run_path(str(HERE/'pending_scan.py'))['verify'](report['pendingScan'], login)


def observe(exe, revision, output, *, pending_scan=False):
    import ctypes
    if (os.name != 'nt' or os.environ.get('USERNAME', '').lower() != 'ifw-ui'
            or os.environ.get('COMPUTERNAME', '').upper() != 'IFW-DESKTOP-QA'
            or platform.machine().upper() != 'AMD64' or ctypes.sizeof(ctypes.c_void_p) != 8
            or ctypes.windll.shell32.IsUserAnAdmin() or output.parent != Path('C:/ifw-ui')
            or not re.fullmatch('[a-f0-9]{40}', revision)):
        raise RuntimeError('Expected the disposable standard-user x64 desktop')
    qa = HERE.parents[1]
    fixture = qa.parents[2]/'language-fixtures'
    # A corrected observer can repeat within this guest only with the same synthetic donor.
    donor = Path(os.environ['LOCALAPPDATA'])/'Immich Folder Watch'
    root = output.parent/'language-fixture'
    marker = root/'donor-identity.json'
    template = (fixture/'config/defaults.written.yaml').read_bytes()
    assert template.count(b'language: auto') == 1
    source = donor/'config.yaml'
    db_path = donor/'sync-state.db'
    if not marker.exists():
        root.mkdir(exist_ok=False)
        donor.mkdir(exist_ok=False)
        source.write_bytes(template.replace(b'language: auto', b'language: eN'))
        with closing(sqlite3.connect(db_path)) as db:
            db.executescript((fixture/'sqlite/insensitive.sql').read_text(encoding='utf-8'))
        marker.write_text(json.dumps([donor.stat().st_ino, source.stat().st_ino, db_path.stat().st_ino,
                                      sha256(db_path.read_bytes()).hexdigest()]))
    else:
        assert json.loads(marker.read_text()) == [donor.stat().st_ino, source.stat().st_ino,
                                                 db_path.stat().st_ino, sha256(db_path.read_bytes()).hexdigest()]
        assert source.read_bytes() == template.replace(b'language: auto', b'language: eN')
    original = history(db_path)
    run = Path(tempfile.mkdtemp(prefix='run-', dir=root))
    ps = run/'observe.ps1'
    shared = runpy.run_path(str(qa/'windows_editor.py'))['EDITOR_INPUT']
    ps.write_text(shared + '\n' + (HERE/'launch_controls.ps1').read_text() + '\n'
                  + (HERE/'settings_controls.ps1').read_text(encoding='ascii')
                  + (HERE/'build_language.ps1').read_text(encoding='utf-8'), encoding='utf-8-sig')
    worker = exe.with_name('immich-folder-watch-worker.exe')
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    cases = []
    for code, (selected, title) in CASES.items():
        profile = root/selected
        if code == 'eN':
            reply = subprocess.check_output([worker, '--profile', profile, 'import-legacy', donor], env=env)
            imported = json.loads(reply)['importedProfile']
            assert Path(imported['source']) == donor and Path(imported['destination']) == profile
            ordinary = json.loads(subprocess.check_output([worker, 'select-profile'], env=env))
            assert Path(ordinary['path']) == profile
            assert history(profile/'active/sync-state.db') == original
        else:
            subprocess.run([worker, '--profile', profile, 'describe'], check=True, stdout=subprocess.DEVNULL, env=env)
            (profile/'active/config.yaml').write_bytes(template.replace(b'language: auto', b'language: DE'))
        config = profile/'active/config.yaml'
        before, ident = config.read_bytes(), config.stat().st_ino
        assert before == template.replace(b'language: auto', ('language: '+code).encode())
        attempts = run/(code+'-requests.txt')
        attempts.touch()
        with ThreadingHTTPServer(('127.0.0.1', 0), RefusingProxy) as proxy:
            proxy.log = attempts
            thread = threading.Thread(target=proxy.serve_forever)
            thread.start()
            try:
                trial_env = dict(env, HTTPS_PROXY=f'http://127.0.0.1:{proxy.server_port}', NO_PROXY='127.0.0.1',
                                 IFW_EDITOR_EXE=str(exe), IFW_TEST_PROFILE=str(profile), IFW_PROXY_LOG=str(attempts),
                                 IFW_TEST_LANGUAGE=code, IFW_TEST_VERSION=f'{title}: 0.0.0 ({revision[:12]})')
                reply = subprocess.check_output(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',ps],
                                                env=trial_env, timeout=160, cwd=root)
                case = json.loads(reply.decode('utf-8-sig'))
                verify_navigation(case)
            finally:
                proxy.shutdown()
                thread.join()
        assert config.read_bytes() == before and config.stat().st_ino == ident
        cases.append(dict(case, configFileId=ident, unchangedConfigSha256=sha256(before).hexdigest(),
                          requests=attempts.read_text(encoding='ascii').splitlines()))
    if pending_scan:
        pending = runpy.run_path(str(HERE/'pending_scan.py'))['observe'](exe, run, env, RefusingProxy, history)
    assert history(root/'English/active/sync-state.db') == original == history(donor/'sync-state.db')
    pair = {p.name: sha256(p.read_bytes()).hexdigest() for p in (exe, worker)}
    registered = json.loads(subprocess.check_output([worker, 'select-profile'], env=env))
    assert registered == ordinary
    report = dict(cases=cases, registeredAfterQuit=registered['path'], revision=revision, executableSha256=pair[exe.name], sourceRevision=revision,
                  sha256=pair, architecture=platform.machine(), standardUser=not ctypes.windll.shell32.IsUserAnAdmin(),
                  rows={name:len(rows) for name,rows in original.items()}, importDestination=imported['destination'],
                  unchangedDonorSha256=sha256(source.read_bytes()).hexdigest())
    if pending_scan:
        report['pendingScan'] = pending
    output.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exe', type=Path)
    parser.add_argument('revision', nargs='?')
    parser.add_argument('destination', type=Path, nargs='?')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.output:
        manifest = json.loads((Path(HERE.anchor)/'manifest.json').read_bytes())
        assert not args.revision and not args.destination and manifest['mode'] == 'build-language'
        revision = manifest['sourceRevision']
        assert args.exe.with_name('REVISION.txt').read_text().strip() == revision
        assert {name: sha256(args.exe.with_name(name).read_bytes()).hexdigest()
                for name in manifest['packageExecutables']} == manifest['packageExecutables']
        observe(args.exe, revision, args.output, pending_scan=True)
    else:
        if not (args.revision and args.destination):
            parser.error('Supply --output for a standalone trial or REVISION DESTINATION after portable sign-in.')
        observe(args.exe, args.revision, args.destination)
