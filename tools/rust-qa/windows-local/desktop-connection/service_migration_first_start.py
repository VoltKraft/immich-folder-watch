"""Private standard-account controls before the first service import.

After retiring the actual donor, call verify(editor, hashes, lambda: candidate(...)).
The callback performs the ordinary successful migration and transfer just once.
"""
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path, PureWindowsPath
import runpy
import sqlite3
import stat
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
DESKTOP = runpy.run_path(str(HERE / 'service_migration_desktop.py'))
FIXTURE = DESKTOP['FIXTURE']


def refused(exit_code):
    return type(exit_code) is int and exit_code != 0


def check_quarantine_refusal(result):
    if not refused(result['exit']) or 'database was quarantined' not in result['diagnostic']:
        raise ValueError(f"Expected quarantine refusal, got exit {result['exit']} "
                         f"and diagnostic {result['diagnostic']!r}")


def tree(root):
    """NTFS identities and original file hashes, without traversing reparse points."""
    found = {}
    pending = [root]
    while pending:
        path = pending.pop()
        info = path.stat(follow_symlinks=False)
        if getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT or path.is_symlink():
            raise ValueError('An unexpected reparse point occupies the private trial profile.')
        if len(found) >= 128 or info.st_size > 4 * 1024 * 1024:
            raise ValueError('Unexpected trial profile size.')
        key = str(path.relative_to(root))
        if path.is_dir():
            found[key] = dict(directoryId=info.st_ino)
            pending.extend(sorted(path.iterdir()))
        else:
            found[key] = FIXTURE['file_state'](path)
    return found


@contextmanager
def control(path, contents):
    """Keep the original file/ACL/identity and restore only a verified fixture."""
    original = path.read_bytes() if path.exists() else None
    original_state = FIXTURE['file_state'](path)
    with path.open('r+b' if original is not None else 'xb') as stream:
        stream.write(contents)
        stream.truncate()
    staged = FIXTURE['file_state'](path)
    try:
        yield staged
    finally:
        if FIXTURE['file_state'](path) != staged:
            raise RuntimeError('The refused import changed the private control file.')
        if original is None:
            path.unlink()
        else:
            with path.open('r+b') as stream:
                stream.write(original)
                stream.truncate()
        assert FIXTURE['file_state'](path) == original_state


def verify(editor, expected, migrate):
    if (os.name != 'nt' or os.environ.get('COMPUTERNAME', '').upper() != 'IFW-DESKTOP-QA'
            or os.environ.get('USERNAME', '').lower() != 'ifw-ui'):
        raise ValueError('The first-start trial requires the disposable Windows account.')
    identity = FIXTURE['ps']('identity')
    assert not identity['admin'] and identity['explorer'] > 0
    editor = Path(editor)
    worker = editor.with_name('immich-folder-watch-worker.exe')
    for binary in (editor, worker):
        assert FIXTURE['digest'](binary) == expected[binary.name]
    local = Path(os.environ['LOCALAPPDATA'])
    default = local / 'immich-folder-watch-prototype'
    donor = Path(os.environ['ProgramData']) / 'Immich Folder Watch/config.yaml'
    recovery = local / 'IFW Service 1.6.3 Recovery/config.yaml'
    selection = local / 'immich-folder-watch-imports/installed-profile-v1.json'
    destination = local / 'immich-folder-watch-imported'
    journal = local / 'immich-folder-watch-service-migration'
    absent = [selection, destination, local / 'Immich Folder Watch/config.yaml',
              journal / 'service-copy.json', journal / 'login-complete.json', journal / 'import-login-complete.json']
    state = FIXTURE['file_state']
    protected = {donor: state(donor), recovery: state(recovery)}
    assert protected[donor] and not default.exists()
    assert not any(path.exists() for path in absent)

    def untouched_donor():
        assert all(state(path) == proof for path, proof in protected.items())
        assert not any(path.exists() for path in absent)

    def setting(action):
        command = [Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe',
                   '-NoProfile', '-NonInteractive', '-File', HERE / 'service_migration_first_start.ps1',
                   action, editor, default]
        result = subprocess.run(command, capture_output=True, timeout=150)
        if result.returncode:
            raise RuntimeError(f'{action} first-start observer failed: {result.stderr.decode(errors="replace")[-1400:]}')
        observation = json.loads(result.stdout.decode('utf-8-sig'))
        assert observation['sid'] == identity['sid'] and observation['exit'] == 0
        return observation

    def denied():
        before = tree(default)
        links = DESKTOP['shell']('shortcuts', editor, default)['links']
        result = DESKTOP['invoke'](editor)
        assert refused(result['exit']) and tree(default) == before
        assert DESKTOP['shell']('shortcuts', editor, default)['links'] == links
        untouched_donor()
        return result

    enabled = setting('enable')
    assert enabled['enabled'] and refused(enabled['activeRefusal']) and enabled['editorPid'] == enabled['stillOpen']
    assert Path(enabled['shortcut']['target']) == editor
    untouched_donor()
    login = Path(enabled['shortcut']['path'])
    login_before = state(login)
    login_refusal = denied()
    assert state(login) == login_before
    disabled = setting('disable')
    assert disabled['enabled'] is False and not login.exists()
    untouched_donor()
    baseline = tree(default)
    active = default / 'active'
    settings = active / 'config.yaml'
    database = active / 'sync-state.db'
    assert settings.read_bytes() == b'logging: {target: eventLog}\n'
    assert not list((default / 'backups').iterdir())
    first_selection = json.loads(subprocess.check_output([worker, 'select-profile'], timeout=30))
    assert first_selection == dict(path=str(default), selection='default')

    with tempfile.TemporaryDirectory(prefix='ifw-unused-', dir=local) as scratch:
        copy = Path(scratch) / 'history.db'
        copy.write_bytes(database.read_bytes())
        with closing(sqlite3.connect(copy)) as db:
            assert db.execute('SELECT count(*) FROM sync_account_status').fetchone() == (0,)
            db.execute("INSERT INTO sync_account_status VALUES (?,?)", ('private-first-start-trial', '2026-01-01T12:00:00Z'))
            db.commit()
            assert db.execute('SELECT count(*) FROM sync_account_status').fetchone() == (1,)
        wpf = local / 'Immich Folder Watch'
        created = not wpf.exists()
        if created:
            wpf.mkdir()
        # This is the disposable per-user donor, distinct from the retained
        # ProgramData donor. Never replace an existing file in this directory.
        try:
            if len(tree(wpf)) != 1:
                raise ValueError('Expected an empty private WPF donor directory.')
            quarantine = wpf / 'sync-state.db.corrupt-first-start'
            with control(quarantine, copy.read_bytes()) as staged:
                refusal = denied()
                check_quarantine_refusal(refusal)
                preserved = state(quarantine)
                assert preserved == staged and len(tree(wpf)) == 2
                quarantine_proof = dict(filename=quarantine.name, before=staged, after=preserved,
                                        result=refusal, userYamlAbsent=not (wpf/'config.yaml').exists(),
                                        selectionAbsent=not selection.exists(), completionAbsent=not (journal/'login-complete.json').exists())
        finally:
            if created:
                wpf.rmdir()
        cases = [('changedSettings', settings, b'logging: {target: eventLog, level: Debug}\n'),
                 ('accountHistory', database, copy.read_bytes()),
                 ('retainedBackup', default / 'backups/earlier-checkpoint', b'Private saved checkpoint'),
                 ('pendingFile', active / ('upload-new-' + '0' * 64 + '-0.pending'), b'Private retained queue bytes')]
        refusals = {}
        for name, path, contents in cases:
            with control(path, contents) as staged:
                refusals[name] = dict(file=staged, path=str(path.relative_to(default)), result=denied())
            assert tree(default) == baseline

    desktop = migrate()
    assert desktop['migrated']['exit'] == 0 and desktop['repeat']['exit'] == 0
    assert Path(desktop['destination']) == destination and desktop['serviceMigration'] is True
    assert desktop['transfer']['upload'] == desktop['transfer']['restart']
    assert all(state(path) == proof for path, proof in protected.items())
    assert tree(default) == baseline and not login.exists()
    assert json.loads(subprocess.check_output([worker, 'select-profile'], timeout=30)) == desktop['selection']
    return dict(desktop=desktop, firstStart=dict(defaultSelection=first_selection, source=protected[donor],
                enabled=enabled, enabledLink=login_before, enabledRefusal=login_refusal, disabled=disabled,
                profileBefore=baseline, profileAfter=tree(default), refusals=refusals, quarantine=quarantine_proof,
                importedSelection=desktop['selection'], importedShortcut=desktop['shortcut']))


def verify_result(result):
    """Check both requested native observations against the original migration."""
    user = result['desktop']
    trial, login = result['firstStart'], result['loginRepair']
    original = trial['defaultSelection']
    assert original['selection'] == 'default' and PureWindowsPath(original['path']).name == 'immich-folder-watch-prototype'
    assert trial['importedSelection'] == user['selection'] == login['selection']
    assert trial['importedShortcut'] == user['shortcut'] and trial['source'] == user['source']
    baseline = trial['profileBefore']
    assert baseline == trial['profileAfter']
    assert all(baseline[n]['fileId'] and baseline[n]['bytes'] for n in
               ('prototype-v1', r'active\config.yaml', r'active\sync-state.db'))
    on, off = trial['enabled'], trial['disabled']
    assert on['sid'] == off['sid'] == user['identity']['sid'] and on['exit'] == off['exit'] == 0
    assert on['enabled'] is True and off['enabled'] is False
    assert on['editorPid'] == on['stillOpen'] and refused(on['activeRefusal'])
    assert refused(trial['enabledRefusal']['exit']) and trial['enabledLink']['fileId']
    assert set(trial['refusals']) == {'changedSettings', 'accountHistory', 'retainedBackup', 'pendingFile'}
    assert all(case['file']['fileId'] and refused(case['result']['exit']) for case in trial['refusals'].values())
    q = trial['quarantine']
    assert q['filename'] == 'sync-state.db.corrupt-first-start'
    assert q['before'] == q['after'] and q['after']['sha256'] == trial['refusals']['accountHistory']['file']['sha256']
    assert q['before']['fileId'] and q['userYamlAbsent'] and q['selectionAbsent'] and q['completionAbsent']
    check_quarantine_refusal(q['result'])
    assert login['journal'] == user['loginCompletion'] and login['registration']['sha256'] == user['selection']['selection']
    assert login['ordinaryWithoutShortcut']['exitCode'] == 0 and login['ordinaryWithoutShortcut']['sid'] == user['identity']['sid']
    assert refused(login['rejected']['exit']) and login['repaired']['exit'] == login['repeat']['exit'] == 0
    assert login['restoredOriginal'] == login['original'] and login['repairedFile']['fileId'] != login['original']['fileId']
    assert login['collision']['sha256'] == login['foreignShortcut']['sha256'] == user['foreignShortcut']['sha256']
    assert login['original']['sha256'] == user['shortcut']['sha256']
    for field in ('arguments', 'target', 'directory', 'description'):
        assert login['repairedShortcut'][field] == user['shortcut'][field]
