"""Check shallow folder defaults and a stale manual scan on a fresh NTFS desktop."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path, PureWindowsPath
import re
import runpy
import subprocess
import sys
import tempfile
import traceback


HERE = Path(__file__).resolve().parent
MODE = 'folder-scope'
EDITOR = 'immich-folder-watch.exe'
WORKER = 'immich-folder-watch-worker.exe'
OLD, NEW = 'shown-original.png', 'external-original.png'
PHASES = ('baseline', 'stale', 'reload', 'scan', 'restart')
STANDARD_SESSION = 'c721bf15d63ca0f32307babf3278df71315fd256773c331519cc3cc4e45ec9b0'
FOLDER_SESSION = '34885193959599e639fb69cac678edcb74f001969d8cbbd180d32b4605abed1e'
check_package = runpy.run_path(str(HERE/'candidate_pair.py'))['check_package']


def failure_report(exc):
    """Keep the original frames. Accept only the complete fixed-format folder diagnostic."""
    frames = traceback.extract_tb(exc.__traceback__)[-6:]
    report = dict(error=type(exc).__name__, frames=[(Path(t.filename).name, t.lineno) for t in frames])
    if type(exc) is not RuntimeError or len(exc.args) != 1 or not isinstance(exc.args[0], str):
        return report
    match = re.fullmatch(
        r'IFW_SCOPE_V1 (initial|recursive|reopen) ([a-z]+) ([1-9][0-9]{0,4}) ([0-9A-F]{8}) '
        r'([1-9][0-9]{0,9}) (0|[1-9][0-9]{0,9}) (-1|[01]) (-1|[01]) (-1|[0-5])(?:\r?\n)?', exc.args[0])
    if not match:
        return report
    phase, step, line, hr, pid, hwnd, active, foreground, posts = match.groups()
    common = {'toggle', 'overview', 'start', 'inventory', 'watcher', 'settled', 'quit'}
    apply = {'save', 'applied', 'source'}
    allowed = {'initial': apply | {'add', 'path', 'album', 'root', 'fence', 'stop'},
               'recursive': apply | {'select', 'child'}, 'reopen': {'select', 'child'}}
    if step not in common | allowed[phase] or int(pid) >= 2**31 or int(hwnd) >= 2**32:
        return report
    state = {'-1': None, '0': False, '1': True}
    report['folder'] = dict(phase=phase, step=step, scriptLine=int(line), hresult=hr, editorPid=int(pid),
                            mainWindow=int(hwnd), editorActive=state[active], windowForeground=state[foreground],
                            receipts=int(posts) if posts != '-1' else None)
    return report


def require(condition, message):
    if not condition:
        raise ValueError(message)


def session_script(original):
    """Derive the dedicated login script without changing the historical snapshot seed."""
    require(sha256(original).hexdigest() == STANDARD_SESSION, 'Review the changed standard session script.')
    entry = b"        'album-names' { 'album_names.py' }\n"
    modes = b"'clock-notifications','album-names','device-recovery','no-tray','ntfs-unchanged','pipe-loss')"
    # The same mode list selects the DVD root, the timeout and failure without retries.
    require(original.count(entry) == 1 and original.count(modes) == 3, 'Unexpected session dispatch table.')
    script = original.replace(entry, entry + b"        'folder-scope' { 'folder_scope.py' }\n")
    script = script.replace(modes, modes[:-1] + b",'folder-scope')")
    require(sha256(script).hexdigest() == FOLDER_SESSION, 'Unexpected folder scope session script.')
    return script


def stage_session(seed):
    """Modify only the fresh seed copy and read it back before the ISO is built."""
    destination = seed/'session.ps1'
    require(not destination.is_symlink() and not destination.samefile(HERE/'session.ps1')
            and destination.stat().st_nlink == 1, 'Expected a separate standard seed copy.')
    destination.write_bytes(session_script(destination.read_bytes()))
    digest = sha256(destination.read_bytes()).hexdigest()
    require(digest == FOLDER_SESSION, 'The login medium changed during staging.')
    return digest


def observer_sources():
    """Stage both existing observers side by side, including the fresh-console preflight."""
    qa = HERE.parents[1]/'prototype'
    handover = qa/'shipping-handover/windows'
    sources = [Path(__file__), HERE/'candidate_pair.py', qa/'worker_flow.py', qa/'windows_editor.py',
               qa/'windows_folder_default.py', qa/'windows_folder_default.ps1', handover/'launch_controls.ps1',
               handover/'scan_revision.py', handover/'scan_revision.ps1', handover/'real_immich_guest.py']
    files = {path.name: path.read_bytes() for path in sources}
    adapted = runpy.run_path(str(HERE/'clock_notifications.py'))['observer_sources']()
    files['windows_guest.py'] = next(data for name, data in adapted if name == 'windows_guest.py')
    return files


def stage(job, output):
    files = observer_sources()
    png = runpy.run_path(str(HERE.parents[1]/'prototype/immich_server.py'))['png']
    for name in (OLD, NEW):
        files[name] = png()
        with (output/name).open('xb') as stream:
            stream.write(files[name])
    require(files[OLD] != files[NEW], 'The two sources need distinct photos.')
    for name, data in files.items():
        with (job/name).open('xb') as stream:
            stream.write(data)
    return {name: sha256(data).hexdigest() for name, data in files.items()}


def verify_default(report):
    first = ['initial-fence', 'initial-root']
    nested = ['recursive-nested', 'reopened-nested']
    again = report['secondStart']
    require(report['initialToggle'] == 'Off' and report['initialSavedScope'] is False
            and sorted(report['initialPosts']) == first and sorted(report['postedSamples']) == first + nested
            and report['mappedFiles'] == sorted([n+'.jpg' for n in first] + ['Nested/'+n+'.jpg' for n in nested]),
            'The shallow and recursive uploads or SQLite paths differ.')
    require(report['reopenedMode'] == 'uploadNew' and report['savedAlbum'] == ''
            and report['reopenedRecursive'] is True and again['visibleToggle'] == 'On'
            and re.fullmatch('[a-f0-9]{64}', report['savedYamlSha256'])
            and report['normalQuit'] is True and again['normalQuit'] is True
            and report['editorPid'] != again['editorPid'] and len(report['watcherPids']) == 2
            and len(set([*report['watcherPids'], again['watcherPid']])) == 3,
            'The desktop did not reopen the recursive source with a new watcher.')


def verify_scan(files, scan):
    phases = scan['phases']
    require(scan['scanCase'] == 'fixed' and tuple(phases) == PHASES
            and scan['displayedRevision'] != scan['externallySavedRevision']
            and files[OLD] != files[NEW], 'Expected two revisions, two photos and five ordered checks.')
    ui = {phase: item['ui'] for phase, item in phases.items()}
    old, new = ui['baseline']['displayed'], ui['reload']['displayed']
    require(PureWindowsPath(old).name == 'Displayed source' and PureWindowsPath(new).name == 'Externally saved source'
            and old == ui['stale']['displayed'] == ui['stale']['afterScan'] and new == ui['restart']['displayed']
            and ui['stale']['overviewDiagnosis'] == 'Sync error'
            and 'Saved settings changed before the scan could start. Reload the profile.' in ui['stale']['outcome']
            and ui['scan']['overviewAfterScan'] == 'Inactive', 'The editor missed the refusal, reload or restart.')
    for phase, uploaded, unchanged in [('baseline', 0, 0), ('scan', 1, 0), ('restart', 0, 1)]:
        counts = f'{uploaded} uploaded  ·  0 downloaded  ·  {unchanged} unchanged  ·  0 pending  ·  0 failed'
        field = 'initial' if phase == 'baseline' else 'outcome'
        require(ui[phase]['scanHeading'] == 'Last scan' and ui[phase][field] == counts,
                'Unexpected last scan counts at ' + phase)
    require(all(ui[p]['window'] == ui['baseline']['window'] and ui[p]['editorPid'] == ui['baseline']['editorPid']
                for p in PHASES[:-1]) and ui['restart']['editorPid'] != ui['baseline']['editorPid'],
            'Expected one editor through the scan and a new process after Quit.')
    originals = phases['baseline']['snapshot']['originals']
    require(set(originals) == {OLD, NEW} and all(originals[n]['id'] and originals[n]['sha256'] == files[n]
                                                for n in originals) and originals[OLD]['id'] != originals[NEW]['id'],
            'The two NTFS originals do not match the disc.')
    for phase in PHASES:
        snap = phases[phase]['snapshot']
        require(snap['originals'] == originals and snap['revision'] == scan['externallySavedRevision']
                and ui[phase]['phase'] == ('prepare' if phase == 'baseline' else phase),
                'Unexpected saved source or original at ' + phase)
        if phase in ('baseline', 'stale', 'reload'):
            require(snap['rows'] == [] and not snap['clock'], 'Unexpected transfer before the explicit scan.')
    after = phases['scan']['snapshot']
    row, = after['rows']
    require(after == phases['restart']['snapshot'] and after['clock'] and row['source_path'] == new
            and row['relative_path'] == NEW and row['asset_id'] and row['status'] == row['direction'] == 0,
            'The externally selected transfer did not survive restart.')


def verify(inputs, desktop, result):
    require(inputs['trial'] == MODE and result['session'] == desktop['session']
            and inputs['folderSessionSha256'] == result['folderSessionSha256'] == FOLDER_SESSION
            and result['packageSha256'] == inputs['packageSha256'] and result['profilesRemoved'] is True,
            'Wrong guest, package or temporary profile cleanup.')
    check_package(inputs['revision'], inputs['packageSha256'], result['sha256'])
    verify_default(result['folderDefaultDesktop'])
    verify_scan(inputs['files'], result['scanRevision'])


def scan_trial(editor, root, spec, guest):
    """Use the installed test pair, a separate English profile and the fresh COM3 bridge."""
    observer = runpy.run_path(str(HERE/'scan_revision.py'))
    relay = runpy.run_path(str(HERE/'real_immich_guest.py'))
    profile = root/'profile'

    def describe():
        return json.loads(subprocess.check_output([editor.with_name(WORKER), '--profile', profile, 'describe'],
                                                  timeout=20))

    require(not describe()['sources'], 'Expected a new profile.')
    (profile/'active/config.yaml').write_text('localization:\n  language: en\nwatch:\n  sources: []\n', encoding='utf-8')
    with relay['bridge'](fresh=True) as server:
        env = dict(os.environ, IFW_EDITOR_PROFILE=str(profile), IFW_EDITOR_EXE=str(editor),
                   IFW_TRIAL_URL=f'http://127.0.0.1:{server.server_port}/api', IFW_TRIAL_KEY=relay['MARKER'])
        return observer['guest_trial'](root, profile, server, dict(spec, scanRevision='fixed'), env,
                                       guest['run_ps'], describe)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    work = Path(r'C:\ifw-ui')
    require(sys.platform == 'win32' and __debug__ and sys.flags.isolated and args.editor == work/'app'/EDITOR
            and args.output == work/'result-1.json' and not args.output.exists(), 'Expected one fresh console trial.')
    guest = runpy.run_path(str(HERE/'windows_guest.py'))
    guest['preflight']()
    spec = json.loads((HERE/'manifest.json').read_bytes())
    login = sha256(Path(r'C:\ifw-runtime\session.ps1').read_bytes()).hexdigest()
    require(login == spec['folderSessionSha256'] == FOLDER_SESSION, 'Wrong runtime session script.')
    pair = {name: sha256((args.editor.parent/name).read_bytes()).hexdigest() for name in (EDITOR, WORKER)}
    revision = args.editor.with_name('REVISION.txt').read_text('ascii').strip()
    require(spec['mode'] == MODE and spec['sourceRevision'] == revision and spec['packageExecutables'] == pair,
            'The installed pair differs from the observer disc.')
    check_package(revision, spec['packageSha256'], pair)
    session = guest['run_ps']('(Get-Process -Id $PID).SessionId | ConvertTo-Json')
    with tempfile.TemporaryDirectory(dir=work, prefix='scope-') as name:
        root = Path(name)
        desktop = runpy.run_path(str(HERE/'windows_folder_default.py'))['desktop']
        scope = desktop(args.editor, args.editor.with_name(WORKER), root/'shallow', 'fixed')
        scan = scan_trial(args.editor, root, spec, guest)
    report = dict(standardUser=True, architecture='AMD64', session=session, sourceRevision=revision, folderSessionSha256=login,
                  sha256=pair, packageSha256=spec['packageSha256'], folderDefaultDesktop=scope,
                  scanRevision=scan, profilesRemoved=not root.exists())
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, allow_nan=False, separators=(',', ':'))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(json.dumps(failure_report(exc)), file=sys.stderr)
        sys.exit(1)
