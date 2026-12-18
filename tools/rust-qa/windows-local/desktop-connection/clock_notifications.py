"""Clock recovery and Explorer warnings on one disposable offline Windows x64 console."""
import argparse
from contextlib import redirect_stdout
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import traceback
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
MODE = 'clock-notifications'
EDITOR = 'immich-folder-watch.exe'
WORKER = 'immich-folder-watch-worker.exe'
pins = runpy.run_path(str(HERE/'candidate_pair.py'))
# Preserve the original comparison as a distinct replay control.
REVISION, PACKAGE, PAIR = pins['PREVIOUS'], pins['PREVIOUS_PACKAGE'], pins['PREVIOUS_PAIR']
check_package = pins['check_package']
# Original Windows ZIP recorded in docs/status.md under "8fb49b5/windows-x64".
CONTROL = dict(revision='8fb49b545e929c0fcfbf3c8d9244a0bf788d9eac',
               packageSha256='661688650e68b26be2d30aebe3ce58711df73f438f2b723ba2e2492c0a3dff02',
               workerSha256='dc46c650ec80f363a50416e73bdabc6a108d7cbef99ee56b7712cfabb0c9357a')
CLOCKS = ('split', 'atomic', 'upgrade-refusal', 'live', 'upgrade')
MISSED = 'Missed the interval before the mapping commit'
LIVE_ATTEMPTS = 8
CASES = (('uploadAll', False), ('uploadNew', False), ('sync', False), ('uploadAll', True))
NOTICES = ('action', 'order', 'delivery')  # The last observer restarts its own Explorer.
MESSAGES = {'access': 'Check the server connection, API key and permissions in Connection.',
            'sync': 'Synchronization needs attention. Open Overview for details.'}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def control_worker(archive):
    require(sha256(archive.read_bytes()).hexdigest() == CONTROL['packageSha256'], 'Different 8fb49b5 archive.')
    with ZipFile(archive) as kit:
        prefix = 'immich-folder-watch-windows-x64/'
        data = kit.read(prefix + WORKER)
        require(sha256(data).hexdigest() == CONTROL['workerSha256'] and
                kit.read(prefix + 'REVISION.txt').decode('ascii').strip() == CONTROL['revision'],
                'Different clock control worker or revision.')
        return data


# Explorer can start a fresh logon without a SESSIONNAME. Always compare
# the process session with the active physical console, including on rechecks.
CONSOLE_PY = b'''
def on_console():
    actual = ctypes.c_uint32()
    kernel = ctypes.windll.kernel32
    return (os.environ.get("SESSIONNAME", "").lower() in ("", "console")
            and kernel.ProcessIdToSessionId(os.getpid(), ctypes.byref(actual))
            and 0 < actual.value < 0xffffffff
            and actual.value == kernel.WTSGetActiveConsoleSessionId())

'''
CONSOLE_PS = b'''try {
Add-Type -TypeDefinition @'
public static class IfwNoticeConsole {
    [System.Runtime.InteropServices.DllImport("kernel32.dll")]
    public static extern uint WTSGetActiveConsoleSessionId();
}
'@
$noticeSession=[Diagnostics.Process]::GetCurrentProcess().SessionId
if($noticeSession -le 0 -or $noticeSession -ne [IfwNoticeConsole]::WTSGetActiveConsoleSessionId()){
    throw 'Expected the active Windows console'
}
'''
NOTICE_FAILURE = br'''
} catch {
    # Keep line numbers only. A raw PowerShell exception can include a profile or command.
    $failure=$_
    $numbers=@([regex]::Matches($failure.ScriptStackTrace, '\d+(?=\s*(?:\r?\n|$))') |
        ForEach-Object {[int]$_.Value} | Select-Object -First 8)
    $detail=@{line=[int]$failure.InvocationInfo.ScriptLineNumber; stack=$numbers;
              hr=[int]$failure.Exception.HResult}
    [IO.File]::WriteAllText((Join-Path $env:IFW_NOTICE_AREA 'notice-failure.json'),
                            ($detail | ConvertTo-Json -Compress))
    throw
}
'''


def notice_failure(home, stages):
    detail = {}
    marker = home / 'notice-failure.json'
    if marker.is_file():
        try:
            data = json.loads(marker.read_bytes())
        except (OSError, ValueError):
            data = None
        if (isinstance(data, dict) and all(type(data.get(k)) is int for k in ('line', 'hr'))
                and isinstance(data.get('stack'), list)
                and len(data['stack']) <= 8 and all(type(n) is int for n in data['stack'])):
            detail = {k: data[k] for k in ('line', 'stack', 'hr')}
    detail['stages'] = [name for name in stages if (home / name).is_file()]
    return detail


def delivery_failure(home):
    return notice_failure(home, ('begin-check', 'waiting-for-shell', 'return-denial',
                          'delivery-guidance.jpg', 'publish-photo', 'accepted-notification.jpg',
                          'check-again', 'restored-warning.jpg'))


def order_failure(home):
    stages = ('deny', 'waiting', 'dispatch', 'sync', 'access.jpg', 'sync.jpg', 'release')
    return {first: notice_failure(home / first, stages)
            for first in ('access', 'sync') if (home / first).is_dir()}


def observer_sources():
    qa = HERE.parents[1] / 'prototype'
    hand = qa / 'shipping-handover/windows'
    sources = [Path(__file__), HERE / 'candidate_pair.py', *(qa / name for name in (
        'accepted_clock.py', 'upload_new_stop.py', 'worker_flow.py', 'windows_guest.py',
        'windows_editor.py', 'windows_tray.py', 'download_order.py', 'sync_flow.py',
        'duplicate_names.py', 'duplicate_album_titles.py', 'missing_named_album.py'))]
    sources += [hand / name for name in ('launch_controls.ps1', 'notification_settings.ps1', 'notification_surface.ps1')]
    sources += [hand / f'notification_{case}.{ext}' for case in NOTICES for ext in ('py', 'ps1')]
    for source in sources:
        data = source.read_bytes()
        # Only the DVD copy changes account names. Preserve all original conditions,
        # including the independent Windows identity and Explorer ownership checks.
        if source.name == 'windows_guest.py':
            require(sha256(data).hexdigest() == '056a7bb85c35b1ac217b7b55906b1f1c4feda9fefeec6af915f16dd62f681c6e',
                    'Review the changed console preflight before staging.')
            data = data.replace(b'ifw-qa25', b'ifw-desktop-qa').replace(b'ifw-test', b'ifw-ui')
            data = data.replace(b'def preflight():', CONSOLE_PY + b'def preflight():')
            data = data.replace(b'os.environ.get("SESSIONNAME", "").lower() != "console"', b'not on_console()')
        if source.name == 'notification_delivery.ps1':
            require(sha256(data).hexdigest() == 'f0c30cffcd8d00e4df41393b1559d66b5ecb72c1ade74d0c6650d5aa00d06754',
                    'Review the changed delivery observer before staging.')
            data = data.replace(b'IFW-QA25', b'IFW-DESKTOP-QA').replace(b'ifw-test', b'ifw-ui')
            data = CONSOLE_PS + data.replace(b"$env:SESSIONNAME -ine 'Console'",
                                             b"($env:SESSIONNAME -and $env:SESSIONNAME -ine 'Console')") + NOTICE_FAILURE
        if source.name == 'notification_order.ps1':
            data = b'try {\n' + data + NOTICE_FAILURE
        yield source.name, data


def control_archive(controls):
    return controls / CONTROL['revision'][:7] / 'windows-x64/immich-folder-watch-windows-x64.zip'


def stage(job, archive=None):
    if archive is None:
        archive = control_archive(HERE.parents[3] / 'artifacts/rust/prototype')
    files = dict(observer_sources())
    files['clock-control/' + WORKER] = control_worker(archive)
    (job / 'clock-control').mkdir()
    for name, data in files.items():
        with (job / name).open('xb') as stream:
            stream.write(data)
    return {name: sha256(data).hexdigest() for name, data in files.items()}


def check_clocks(label, observation, worker):
    cases = observation['cases']
    require(observation['workerSha256'] == (worker if label == 'atomic' else CONTROL['workerSha256'])
            and observation['recoveryWorkerSha256'] == (CONTROL['workerSha256'] if label in ('split', 'live') else worker),
            'Unexpected interrupted or recovery worker.')
    require(len(cases) == len(CASES), 'Incomplete clock report.')
    for case, (mode, cleanup) in zip(cases, CASES, strict=True):
        live = label in ('live', 'upgrade')
        atomic = label == 'atomic'
        expected = 'atomic' if atomic else 'split'
        old, cut, new = (case[k] for k in ('before', 'interrupted', 'recovered'))
        before, = old['sync_account_status']
        interrupted, = cut['sync_account_status']
        after, = new['sync_account_status']
        stamp = 'last_successful_sync_utc'
        require((case['mode'], case['cleanup'], case['expected']) == (mode, cleanup, expected)
                and case['workerPid'] > 0 and case['killedProcessExit'] != 0
                and case['interruption'] == ('writer reservation between commits' if live else
                                             'mapping schema refused after server acknowledgement')
                and (case['mappingDiagnostic'] is None if live else bool(case['mappingDiagnostic']))
                and len(old['sync_entries']) == 1 and cut['sync_entries'] == old['sync_entries']
                and old['sync_entries'][0] in new['sync_entries']
                and before['account_scope'] == interrupted['account_scope'] == after['account_scope']
                and before['rowid'] == interrupted['rowid'] == after['rowid']
                and (interrupted == before if atomic else interrupted[stamp] > before[stamp]),
                'Different interruption, history or account clock in ' + label)
        sync = mode == 'sync'
        asset = case['assetId']
        quiet = case['quietRestart']
        require([post['httpStatus'] for post in case['posts']] == ([201] if sync else [201, 200])
                and all(post['id'] == post['originalSha256'] == asset for post in case['posts'])
                and case['albumAssignments'] == [asset] * len(case['posts'])
                and case['recoveryScan']['lastSuccessfulSync'] == after[stamp]
                and (after == interrupted if sync else after[stamp] > interrupted[stamp])
                and len(new['sync_entries']) == (1 if cleanup else 2)
                and (case['recoveredFileIdentity'] is None if cleanup else
                     case['recoveredFileIdentity'][:2] == case['newFileIdentity'][:2]
                     and any(row['asset_id'] == asset for row in new['sync_entries']))
                and quiet['unchanged'] == len(new['sync_entries'])
                and not any(quiet[k] for k in ('uploaded', 'downloaded', 'pending', 'failed')),
                'Unexpected retry or restart in ' + label)


def check_notices(reports, explorer):
    action, order, delivery = (reports[name] for name in NOTICES)
    for result, restored in ((action, action['restoredSettings']['after']), (order, order['restored'])):
        require(result['notificationSettings']['before'] == restored
                and result['notificationSettings']['after'] == {'master': 'On', 'dnd': 'Off'},
                'Notification preferences were not restored.')
    ui = action['ui']
    # notification_surface.ps1 also accepts ShellHost and ShellExperienceHost in the same session.
    require(action['previous'] is False and ui['wasHidden'] and ui['activatedByShellClick']
            and ui['nativeShown'] and ui['shellPid'] > 0 and ui['uiAfterActivation'] == 'Overview'
            and ui['message'] == MESSAGES['sync'] and ui['exit'] == 0 and ui['recovered']
            and ui['savedHttp'] == 'On' and ui['draftHttpBefore'] == ui['draftHttpAfter'] == 'Off'
            and action['row'][1] == 'failure-notice-original' and action['transferClock'],
            'The Explorer click did not preserve the original draft and recover.')
    for first, other in (('access', 'sync'), ('sync', 'access')):
        result = order['orders'][first]
        ui = result['ui']
        require(result['first'] == first and result['previous'] is False and ui['directConnectionButton']
                and ui['shown'] == 2 and ui['quitExit'] == 0 and 0 <= ui['secondsBetween'] < 300
                and result['row'][1] == 'order-original' and result['transferClock']
                and all(p['shellPid'] > 0 for p in ui['popups'])
                and [(p['message'], p['page']) for p in ui['popups']] == [
                    (MESSAGES[first], 'Connection' if first == 'access' else 'Overview'),
                    (MESSAGES[other], 'Overview')], 'Incorrect notification order: ' + first)
    ui = delivery['ui']
    require(delivery['previous'] is False and ui['knownShellRefusal'] and ui['deliveryBanner']
            and ui['visibleAcceptedWarning'] and ui['watcherPreserved'] and ui['draft'] == 'staged'
            and ui['quitExit'] == 0 and ui['editorPid'] != ui['reopenedEditor']
            and ui['oldExplorer'] == explorer and ui['restoredExplorer'] > 0 and ui['restoredExplorer'] != explorer
            and ui['diagnosis']['acceptedBody'] == 'Your requested scan has finished.'
            and ui['diagnosis']['nextBody'] == MESSAGES['access']
            and delivery['row'][1] == 'independent-during-delivery-failure' and delivery['clock'],
            'Explorer or the original watcher failed to recover.')


def verify(inputs, desktop, result):
    files = inputs['files']
    pair = {name: files['app/' + name] for name in (EDITOR, WORKER)}
    check_package(inputs['revision'], inputs['packageSha256'], pair)
    require(inputs['trial'] == MODE and inputs['clockControl'] == result['control'] == CONTROL
            and files['clock-control/' + WORKER] == CONTROL['workerSha256']
            and result['packageSha256'] == inputs['packageSha256'] and result['sha256'] == pair
            and result['sourceRevision'] == inputs['revision']
            and result['session'] == desktop['session'] and result['profilesRemoved'] is True,
            'Wrong control, candidate, session or profile cleanup.')
    require(result['errors'] == {}, f"Failed native observations: {sorted(result['errors'])}")
    require(set(result['clocks']) == set(CLOCKS) and set(result['notices']) == set(NOTICES)
            and isinstance(result['missedIntervals'], list), 'Incomplete native observations.')
    counts = {}
    for miss in result['missedIntervals']:
        label, mode, cleanup = miss['label'], miss['mode'], miss['cleanup']
        key = label, mode, cleanup
        counts[key] = counts.get(key, 0) + 1
        require(label in ('live', 'upgrade') and (mode, cleanup) in CASES and miss['reason'] == MISSED
                and miss['attempt'] == counts[key] < LIVE_ATTEMPTS, 'Unexpected live observation miss.')
    for label in CLOCKS:
        check_clocks(label, result['clocks'][label], pair[WORKER])
    check_notices(result['notices'], desktop['explorer'])


def run_clocks(label, old, current, area, misses):
    fixture = runpy.run_path(str(HERE / 'accepted_clock.py'))
    worker = current if label == 'atomic' else old
    recovery = current if label.startswith('upgrade') else worker
    live = label in ('live', 'upgrade')
    results = []
    for mode, cleanup in CASES:
        # A live observer can miss the old worker's two-commit interval. Only that
        # exact miss can be observed again, always on another disposable profile.
        for attempt in range(1, LIVE_ATTEMPTS + 1):
            with tempfile.TemporaryDirectory(dir=area) as profile, fixture['running_peer'](0, fixture['KEY']) as peer:
                root = Path(profile)
                try:
                    case = fixture['run_trial'](
                        worker, root / 'profile', root / 'seed', peer, mode=mode, cleanup=cleanup,
                        expected='atomic' if label == 'atomic' else 'split', live=live, recovery_worker=recovery)
                except AssertionError as error:
                    if not live or error.args != (MISSED,):
                        raise
                    misses.append(dict(label=label, mode=mode, cleanup=cleanup, reason=MISSED, attempt=attempt))
                    if attempt == LIVE_ATTEMPTS:
                        raise
                    continue
                results.append(case)
                break
    return dict(workerSha256=sha256(worker.read_bytes()).hexdigest(),
                recoveryWorkerSha256=sha256(recovery.read_bytes()).hexdigest(), cases=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    work = Path(r'C:\ifw-ui')
    require(sys.platform == 'win32' and __debug__ and sys.flags.isolated and args.editor == work / 'app' / EDITOR
            and args.output == work / 'result-1.json' and not args.output.exists(), 'Expected one fresh console trial.')
    job = json.loads((HERE / 'manifest.json').read_bytes())
    pair = {name: sha256((args.editor.parent / name).read_bytes()).hexdigest() for name in (EDITOR, WORKER)}
    check_package(job['sourceRevision'], job['packageSha256'], pair)
    require(job['mode'] == MODE and job['packageExecutables'] == pair and job['clockControl'] == CONTROL
            and args.editor.with_name('REVISION.txt').read_text('ascii').strip() == job['sourceRevision'],
            'Wrong guest input.')
    sys.path.insert(0, str(HERE))
    guest = runpy.run_path(str(HERE / 'windows_guest.py'))
    guest['preflight']()
    session = guest['run_ps']('(Get-Process -Id $PID).SessionId | ConvertTo-Json')
    report = dict(standardUser=True, architecture='AMD64', session=session, sourceRevision=job['sourceRevision'],
                  sha256=pair, packageSha256=job['packageSha256'], control=CONTROL, clocks={}, notices={}, errors={}, missedIntervals=[])
    with tempfile.TemporaryDirectory(dir=work, prefix='clock-notices-') as name:
        area = Path(name)
        old = area / WORKER
        old.write_bytes((HERE / 'clock-control' / WORKER).read_bytes())
        require(sha256(old.read_bytes()).hexdigest() == CONTROL['workerSha256'], 'Different control worker.')
        for label in (*CLOCKS, *NOTICES):
            try:
                if label in CLOCKS:
                    report['clocks'][label] = run_clocks(label, old, args.editor.with_name(WORKER), area,
                                                         report['missedIntervals'])
                else:
                    observer = runpy.run_path(str(HERE / f'notification_{label}.py'))
                    # Images and native debug output stay on the disposable desktop.
                    with tempfile.TemporaryDirectory(dir=area) as home, open(os.devnull, 'w') as sink, redirect_stdout(sink):
                        try:
                            report['notices'][label] = observer['trial'](args.editor, Path(home), False)
                        except Exception:
                            if label == 'delivery':
                                report['deliveryFailure'] = delivery_failure(Path(home))
                            elif label == 'order':
                                report['orderFailure'] = order_failure(Path(home))
                            raise
            except Exception as error:
                frames = traceback.extract_tb(error.__traceback__)[-4:]
                # Preserve the failing phase, never command arguments or raw profile text.
                report['errors'][label] = dict(error=type(error).__name__,
                    frames=[f'{Path(frame.filename).name}:{frame.lineno}' for frame in frames])
                if label in NOTICES:
                    # Do not reuse the console after a failed UI or settings restoration.
                    break
    report['profilesRemoved'] = not area.exists()
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, allow_nan=False, separators=(',', ':'))


if __name__ == '__main__':
    main()
