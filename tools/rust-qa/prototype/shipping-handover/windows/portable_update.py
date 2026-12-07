"""Cross-check the archived donor, relocated shell link and editor processes observed by Windows."""
from contextlib import closing
import json
from pathlib import Path, PureWindowsPath
import sqlite3
import sys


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
    profile = old['arguments'].split('"')[1]
    for session, phase in [(opened, 'update'), (login, 'login'), (restarted, 'restart')]:
        evidence = session['relocation']
        entry = evidence['after']
        assert entry['arguments'] == old['arguments'] and entry['path'] == old['path']
        assert entry['description'] == old['description'] and evidence['oldPathMissing']
        assert PureWindowsPath(entry['directory']) == PureWindowsPath(newer).parent
        assert evidence['editor'].lower() == entry['target'].lower() == newer.lower()
        assert PureWindowsPath(evidence['worker']) == PureWindowsPath(newer).with_name('immich-folder-watch-worker.exe')
        assert evidence['phase'] == phase and profile in evidence['workerCommand']
        assert evidence['neighbour'] == configured['relocation']['neighbour']
        if phase != 'update':
            assert old['arguments'] in evidence['editorCommand']
    assert result['observations']['live'] == result['observations']['restart']
    assert {r['assetId'] for r in result['observations']['resumed']['rows'].values()} < {
        r['assetId'] for r in result['observations']['live']['rows'].values()}
    installer = result['runtimePrerequisite']
    assert installer['signature'] == 'Valid' and installer['sha256'] == donor['redistributableSha256'] and installer['exitCode'] == 0
    assert all(image['runtime'].lower() == installer['systemDll'].lower() for session in result['sessions']
               for image in session['runtimeImages'])
    signin = result['windowsLogin']
    assert signin['previousLogon'] != signin['currentLogon'] and signin['previousExplorer'] != signin['explorer']
    assert signin['session'] > 0 and signin['editorPid'] != signin['workerPid'] and signin['quit']
    assert len(signin['shortcutSha256']) == 64 and signin['startupArguments'] == old['arguments']
    assert PureWindowsPath(signin['startupTarget']) == PureWindowsPath(newer)
    assert PureWindowsPath(signin['startupDirectory']) == PureWindowsPath(newer).parent
    assert signin['editor'].lower() == newer.lower() and old['arguments'] in signin['editorCommand']
    assert result['profile'] == profile and profile in signin['workerCommand']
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
            assert flag in run['editorCommand'] and profile in run['workerCommand']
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


def main():
    # Keep SQLite clocks and NTFS identities in the original Python JSON representation.
    action, report_file, *paths = sys.argv[1:]
    report = json.loads(Path(report_file).read_bytes())
    if action == 'history' and len(paths) == 1:
        result = history(report)
    elif action == 'merge' and len(paths) in (3, 4):
        login = json.loads(Path(paths[0]).read_bytes())
        login['history'] = json.loads(Path(paths[1]).read_bytes())
        if len(paths) == 4:
            login['online'] = json.loads(Path(paths[2]).read_bytes())
        report['windowsLogin'] = login
        result = report
    else:
        raise ValueError('Expected history REPORT OUT or merge REPORT LOGIN HISTORY OUT.')
    Path(paths[-1]).write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
