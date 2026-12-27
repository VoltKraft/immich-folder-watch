"""Cross-check the archived donor, relocated shell link and editor processes observed by Windows."""
from contextlib import closing
import json
import re
from pathlib import Path, PureWindowsPath
import runpy
import sqlite3
import sys


def command_args(command):
    # The fixture emits complete quoted paths or single unquoted words. Windows
    # paths cannot contain a quote; reject other quoting instead of guessing.
    token = r'"[^"\r\n]*"|[^"\s]+'
    assert re.fullmatch(rf'(?:{token})(?:[ \t]+(?:{token}))*[ \t]*', command)
    return [word.strip('"') for word in re.findall(token, command)]


def editor_command(command, program, arguments):
    image, *rest = command_args(command)
    assert PureWindowsPath(image) == PureWindowsPath(program) and rest == arguments


def worker_command(command, program, profile):
    image, *args = command_args(command)
    assert PureWindowsPath(image) == PureWindowsPath(program)
    assert args[:2] == ['--profile', profile]
    assert not any(word.lower().split('=', 1)[0] == '--profile' for word in args[2:])
    assert args[2:3] == ['watch'] or args[2:5] == ['--expect-profile', 'default', 'watch']


def process_sample(sample, editor, profile):
    shell, app, child = (sample[key] for key in ('explorer', 'editor', 'worker'))
    assert all(type(p['pid']) is int and p['pid'] > 0 for p in (shell, app, child))
    assert len({p['pid'] for p in (shell, app, child)}) == 3
    assert 0 < shell['session'] == app['session'] == child['session']
    assert app['parent'] == shell['pid'] and child['parent'] == app['pid']
    # Win32 FILETIME ticks preserve the precision of GetProcessTimes.
    assert all(type(p['started']) is int for p in (shell, app, child))
    assert 0 < shell['started'] <= app['started'] <= child['started']
    assert PureWindowsPath(shell['image']) == PureWindowsPath(r'C:\Windows\explorer.exe')
    worker = PureWindowsPath(editor).with_name('immich-folder-watch-worker.exe')
    assert PureWindowsPath(app['image']) == PureWindowsPath(editor) and PureWindowsPath(child['image']) == worker
    editor_command(app['command'], editor, ['--autostart', '--profile', profile])
    worker_command(child['command'], worker, profile)


def signin_commands(signin, editor, profile):
    worker = PureWindowsPath(editor).with_name('immich-folder-watch-worker.exe')
    assert signin['parentPid'] == signin['explorer']
    editor_command(signin['editorCommand'], editor, ['--autostart', '--profile', profile])
    worker_command(signin['workerCommand'], worker, profile)


def verify_lifetime(signin, editor, profile, required):
    if not required and 'processLifetime' not in signin:
        return
    before, after = (signin['processLifetime'][phase] for phase in ('before', 'after'))
    assert before == after and signin['previousSid'] == signin['sid']
    process_sample(before, editor, profile)
    for role, pid, raw in (('editor', 'editorPid', 'editorCommand'), ('worker', 'workerPid', 'workerCommand')):
        assert before[role]['pid'] == signin[pid] and before[role]['command'] == signin[raw]
    assert before['explorer']['pid'] == signin['explorer'] and before['explorer']['session'] == signin['session']


def verify(inputs, result, *, require_disabled_check=False):
    donor = inputs['portableUpdate']
    configured, opened, login, restarted = result['sessions']
    old = configured['relocation']['before']
    while_open = configured['relocation']['whileOpen']
    assert donor['controlRevision'] != inputs['revision'] and result['sourceRevision'] == inputs['revision']
    assert configured['portableLaunch']['editor'].lower() == old['target'].lower()
    assert configured['portableLaunch']['explicitProfile'] and not opened['portableLaunch']['explicitProfile']
    newer = opened['portableLaunch']['editor']
    assert PureWindowsPath(old['target']).parent != PureWindowsPath(newer).parent
    assert old['sha256'] != while_open['sha256'] and while_open['target'].lower() == newer.lower()
    assert old['arguments'].startswith('--autostart --profile "') and old['arguments'] == while_open['arguments']
    assert configured['relocation']['oldWatcher'] == configured['workerPids'][-1]
    # Archived receipts predating this observation still verify the enabled-login path.
    disabled = configured['relocation'].get('whileDisabled')
    if disabled is not None and 'error' not in disabled:
        assert disabled['before'] == disabled['after'] and disabled['setting'] == 'Off'
        assert PureWindowsPath(disabled['update']) == PureWindowsPath(newer) and disabled['exitCode'] == 0
        assert disabled['originalEditor'] == configured['editorPid'] != disabled['activation']
        assert disabled['worker'] == configured['relocation']['oldWatcher']
    elif require_disabled_check:
        detail = disabled['error'] if disabled else 'The guest did not record the observation.'
        raise ValueError(f'Could not verify disabled login startup: {detail}')
    profile = result['profile']
    assert command_args(old['arguments']) == ['--autostart', '--profile', profile]
    for session, phase in [(opened, 'update'), (login, 'login'), (restarted, 'restart')]:
        evidence = session['relocation']
        entry = evidence['after']
        assert entry['arguments'] == old['arguments'] and entry['path'] == old['path']
        assert entry['description'] == old['description'] and evidence['oldPathMissing']
        assert PureWindowsPath(entry['directory']) == PureWindowsPath(newer).parent
        assert evidence['editor'].lower() == entry['target'].lower() == newer.lower()
        assert PureWindowsPath(evidence['worker']) == PureWindowsPath(newer).with_name('immich-folder-watch-worker.exe')
        assert evidence['phase'] == phase
        worker_command(evidence['workerCommand'], evidence['worker'], profile)
        assert evidence['neighbour'] == configured['relocation']['neighbour']
        if phase != 'update':
            editor_command(evidence['editorCommand'], newer, ['--autostart', '--profile', profile])
    assert result['observations']['live'] == result['observations']['restart']
    assert {r['assetId'] for r in result['observations']['resumed']['rows'].values()} < {
        r['assetId'] for r in result['observations']['live']['rows'].values()}
    installer = result['runtimePrerequisite']
    assert installer['signature'] == 'Valid' and installer['sha256'] == donor['redistributableSha256'] and installer['exitCode'] == 0
    if donor.get('systemUcrt'):
        verify_images = runpy.run_path(str(Path(__file__).with_name('portable_runtime.py')))['verify_images']
        vc = PureWindowsPath(installer['systemDll'])
        assert vc == PureWindowsPath(r'C:\Windows\System32\vcruntime140.dll')
        verify_images(configured, old['target'], vc)
        for session in (opened, login, restarted):
            verify_images(session, newer)
    else:
        assert all(image['runtime'].lower() == installer['systemDll'].lower() for session in result['sessions']
                   for image in session['runtimeImages'])
    signin = result['windowsLogin']
    assert all(re.fullmatch(r'S-1-5-5-\d+-\d+', signin[key]) for key in ('previousLogon', 'currentLogon'))
    assert signin['previousLogon'] != signin['currentLogon']
    assert signin['session'] > 0 and signin['editorPid'] != signin['workerPid'] and signin['quit']
    assert len(signin['shortcutSha256']) == 64 and signin['startupArguments'] == old['arguments']
    assert PureWindowsPath(signin['startupTarget']) == PureWindowsPath(newer)
    assert PureWindowsPath(signin['startupDirectory']) == PureWindowsPath(newer).parent
    assert signin['editor'].lower() == newer.lower() and result['profile'] == profile
    signin_commands(signin, newer, profile)
    verify_lifetime(signin, newer, profile, donor.get('checkProcessLifetime', False))
    prior = result['observations']['restart']
    assert signin['history']['clock'] == prior['clock'] and signin['history']['ids'] == {
        name: row['assetId'] for name, row in prior['rows'].items()}

    if donor.get('checkLaunchAliases'):
        direct, starter = signin['launchAliases']
        for run, flag, entry in [(direct, '--AUTOSTART', PureWindowsPath(newer)),
                                 (starter, '--BaCkGrOuNd', PureWindowsPath(newer).with_name('Start-Immich-Folder-Watch.exe'))]:
            assert run['alias'] == flag and PureWindowsPath(run['entry']) == entry
            assert run['session'] == signin['session'] and run['profile'] == profile
            assert run['hiddenWindowCounts'] == [0, 0] and run['openedWindow'] > 0
            assert run['editorPid'] != run['workerPid'] and run['activatedSameWorker'] and run['quit']
            assert PureWindowsPath(run['editor']) == PureWindowsPath(newer)
            assert PureWindowsPath(run['worker']) == PureWindowsPath(newer).with_name('immich-folder-watch-worker.exe')
            args = ['--profile', profile, flag] if run is direct else [flag, '--profile', profile]
            editor_command(run['editorCommand'], entry, args)
            worker_command(run['workerCommand'], run['worker'], profile)
        assert direct['entryPid'] == direct['editorPid'] and starter['entryPid'] != starter['editorPid']


def history(report):
    uri = (Path(report['profile'])/'active/sync-state.db').as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute('BEGIN')
        ids = dict(db.execute('SELECT relative_path, asset_id FROM sync_entries'))
        clocks = [row[0] for row in db.execute('SELECT last_successful_sync_utc FROM sync_account_status')]
    prior = report['observations']['restart']
    assert ids == {name: row['assetId'] for name, row in prior['rows'].items()} and clocks == [prior['clock']]
    return {'clock': clocks[0], 'ids': ids}


def encoded_result_bytes(report):
    # Keep both complete worker matrices within the standard COM1 result frame.
    return (json.dumps(report, separators=(',', ':')) + '\n').encode('utf-8')


def main():
    # Keep SQLite clocks and NTFS identities in the original Python JSON representation.
    action, report_file, *paths = sys.argv[1:]
    report = json.loads(Path(report_file).read_bytes())
    if action == 'history' and len(paths) in (1, 2):
        if len(paths) == 2:
            process_sample(json.loads(Path(paths[0]).read_bytes()), report['sessions'][-1]['relocation']['editor'], report['profile'])
        result = history(report)
    elif action in ('merge', 'merge-encoded') and len(paths) in (3, 4):
        login = json.loads(Path(paths[0]).read_bytes())
        login['history'] = json.loads(Path(paths[1]).read_bytes())
        if len(paths) == 4:
            login['online'] = json.loads(Path(paths[2]).read_bytes())
        report['windowsLogin'] = login
        if action == 'merge-encoded':
            import runpy
            comparison = Path(__file__).resolve().with_name('encoded_update.py')
            spec = json.loads((Path(comparison.anchor)/'manifest.json').read_bytes())
            report['encodedInventory'] = runpy.run_path(str(comparison))['compare_workers'](spec, report)
        result = report
    else:
        raise ValueError('Expected history REPORT OUT or merge REPORT LOGIN HISTORY OUT.')
    if action == 'merge-encoded':
        Path(paths[-1]).write_bytes(encoded_result_bytes(result))
    else:
        Path(paths[-1]).write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
