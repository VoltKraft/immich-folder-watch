"""Use the installed successor as an ordinary user and return its transfer history to WPF."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess


HERE = Path(__file__).resolve().parent
HANDOVER = HERE/'tools/rust-qa/prototype/shipping-handover/windows'
FRESH = runpy.run_path(str(HANDOVER/'fresh_guided.py'))
GUIDED = FRESH['GUIDED']
WPF = FRESH['TRIAL']
SOURCE, DEST = WPF['SOURCE'], GUIDED['DEST']


def command(worker, *args, refused=False):
    p = subprocess.run([worker, *args], capture_output=True, timeout=70)
    if WPF['FIXTURE']['KEY'].encode() in p.stdout + p.stderr:
        raise ValueError('Worker printed the synthetic key.')
    if refused:
        assert p.returncode != 0
        return json.loads(p.stderr.splitlines()[-1])['error']
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors='replace')[-1800:])
    return [json.loads(line) for line in p.stdout.splitlines()]


def open_donor(held, expected):
    # FileMode.Open never creates or truncates the donor. Ask for the same
    # access and sharing as an ordinary .NET read/write, then just close.
    script = """
    $path=$env:IFW_TEST_DONOR
    $r=@{}
    foreach($access in 'Read','Write') {
        try {
            $h=[IO.File]::Open($path,[IO.FileMode]::Open,[IO.FileAccess]$access,[IO.FileShare]::Read)
            $h.Dispose()
            $r[$access]=0
        } catch {
            $r[$access]=$_.Exception.GetBaseException().HResult -band 65535
        }
    }
    $h=[IO.File]::Open($path,'Open','Read',([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
    try {
        $sha=[Security.Cryptography.SHA256]::Create()
        try {$r.sha256=[BitConverter]::ToString($sha.ComputeHash($h)).Replace('-','').ToLowerInvariant()}
        finally {$sha.Dispose()}
    } finally {$h.Dispose()}
    $r|ConvertTo-Json -Compress
    """
    result = WPF['WINDOWS']['run_ps'](script, env=dict(os.environ, IFW_TEST_DONOR=str(SOURCE/'config.yaml')))
    assert result == {'Read': 32 if held else 0, 'Write': 32 if held else 0, 'sha256': expected}, result
    return result


def retained_wpf(server, rows, cfg_sha, *, console_session=None):
    seen = {}
    def observe(proc):
        script = """
        Add-Type -AssemblyName UIAutomationClient
        $p=Get-Process -Id ([int]$env:IFW_TEST_WPF_PID)
        $until=(Get-Date).AddSeconds(24)
        $msg=$null
        do {
            $p.Refresh()
            if($p.HasExited){throw 'The retained WPF desktop exited before observation.'}
            if($p.MainWindowHandle -ne 0){
                $root=[Windows.Automation.AutomationElement]::FromHandle($p.MainWindowHandle)
                $items=$root.FindAll([Windows.Automation.TreeScope]::Descendants,
                                    [Windows.Automation.Condition]::TrueCondition)
                foreach($item in $items){
                    $v=$item.Current
                    if($v.ProcessId -eq $p.Id -and -not $v.IsOffscreen -and $v.Name -and
                      ($v.Name.StartsWith('The existing configuration could not be loaded') -or
                       $v.Name.StartsWith('Die bestehende Konfiguration konnte nicht geladen werden'))){
                        $msg=$v.Name
                        break
                    }
                }
            }
            if(-not $msg){Start-Sleep -Milliseconds 200}
        } until($msg -or (Get-Date) -ge $until)
        if($p.MainWindowHandle -eq 0){throw 'The retained WPF desktop did not open its own window.'}
        @{pid=$p.Id;session=$p.SessionId;hwnd=$p.MainWindowHandle.ToInt64();app=$p.Path;defaultGuidance=$msg}|ConvertTo-Json -Compress
        """
        seen.update(WPF['WINDOWS']['run_ps'](script, env=dict(os.environ, IFW_TEST_WPF_PID=str(proc.pid))))
        if console_session is not None:
            assert seen['session'] == console_session and seen['defaultGuidance']
            # Keep the matched localization only, never the underlying exception.
            seen['defaultGuidance'] = 'de' if seen['defaultGuidance'].startswith('Die ') else 'en'
        else:
            del seen['session']
        seen['sharing'] = open_donor(True, cfg_sha)
    def held_rows():
        return WPF['rows'](DEST/'active', stopped=False) == rows
    visits = len(server.uploads)
    expected = [GUIDED['NEW']] if console_session is None else []
    quit = WPF['wpf_visit'](server, expected, held_rows, fresh=True, after_start=observe, retained=True)
    assert quit['pid'] == seen['pid'] and quit['root'] == seen['hwnd']
    assert Path(seen['app']) == WPF['AREA']/'retained-wpf'/WPF['APP'].name and not WPF['APP'].exists()
    assert len(server.uploads) == visits and WPF['digest'](Path(seen['app'])) == WPF['WPF_HASH']
    return dict(**seen, quit=quit, sha256=WPF['WPF_HASH'], uploadCountBefore=visits, uploadCountAfter=len(server.uploads))


def guarded_visit(editor, desktop, stage, clock, config_sha, server, rows):
    with subprocess.Popen([editor], cwd=editor.parent) as proc:
        try:
            session = desktop['powershell']('inspect', editor, DEST, proc.pid, clock=clock, unchanged=2)
            assert Path(session['worker']) == editor.with_name('immich-folder-watch-worker.exe')
            before = open_donor(True, config_sha)
            retained = retained_wpf(server, rows, config_sha)
            downgrade = stage('downgrade')
            assert proc.poll() is None
            after = open_donor(True, config_sha)
            ended = desktop['powershell']('quit', editor, DEST, proc.pid, clock=clock, unchanged=2)
            assert ended['workerPid'] == session['workerPid'] and proc.wait(timeout=20) == 0
        finally:
            if proc.poll() is None:
                proc.terminate()
    return dict(session=ended, held=before, heldAfterDowngrade=after, released=open_donor(False, config_sha),
                downgrade=downgrade, retainedWpf=retained)


def preserved(directory):
    return {p.name: [p.stat().st_ino, WPF['digest'](p)] for p in directory.iterdir()
            if p.name == 'config.yaml' or p.name.startswith('sync-state.db')}


def trial(editor, previous, desktop, stage):
    worker = editor.with_name('immich-folder-watch-worker.exe')
    assert all(desktop['sha'](editor.with_name(n)) == previous['stages']['commit']['files'][n] for n in desktop['EXES'])
    cfg_sha = previous['shippingFiles']['config.yaml'][1]
    original = WPF['MEDIA']/'from-dotnet.jpg'
    before = previous['shippingRows']
    first_clock = FRESH['clock'](before)
    identity = GUIDED['photo'](original)
    select, = command(worker, 'select-profile', '--offer-import')
    offer = select['importOffer']
    assert Path(offer['destination']) == DEST and Path(offer['source']) == SOURCE
    assert not any(p.exists() for p in (DEST, GUIDED['REGISTRY'], GUIDED['DEFAULT']))
    independent = WPF['AREA']/'independent'/worker.name
    independent.parent.mkdir()
    shutil.copyfile(worker, independent)
    assert WPF['digest'](independent) == WPF['digest'](worker)
    refusal = command(independent, '--profile', DEST, 'import-legacy', SOURCE,
                      '--expect-offer', offer['token'], refused=True)
    assert 'registered' in refusal.lower() and 'worker' in refusal.lower(), refusal
    assert not any(p.exists() for p in (DEST, GUIDED['REGISTRY'], GUIDED['DEFAULT']))
    with WPF['peer'](previous['shippingPort'], 'guided-rust-asset') as server:
        visits = [GUIDED['observe']('confirm', editor, first_clock)]
        claim = json.loads(GUIDED['CLAIM'].read_bytes())
        assert claim == json.loads((DEST/'legacy-import.json').read_bytes())
        assert Path(claim['source']) == SOURCE and Path(claim['destination']) == DEST
        active = DEST/'active'
        assert WPF['digest'](active/'config.yaml') == cfg_sha
        rows = WPF['rows'](active, stopped=True)
        old, new = rows['sync_entries']
        assert old == before['sync_entries'][0]
        assert new['relative_path'] == GUIDED['PHOTO'].name and new['asset_id'] == 'guided-rust-asset'
        clock = FRESH['clock'](rows)
        assert clock > first_clock and server.uploads == [GUIDED['NEW']]
        photo = GUIDED['photo'](GUIDED['PHOTO'])
        visits.append(GUIDED['observe']('reopen', editor, clock))
        assert visits[0]['pid'] != visits[1]['pid'] and server.uploads == [GUIDED['NEW']]
        binding = WPF['digest'](GUIDED['CLAIM'])
        assert all(binding in v['watcher']['command'] for v in visits)
        guard = guarded_visit(editor, desktop, stage, clock, cfg_sha, server, rows)
        assert WPF['rows'](active, stopped=True) == rows and GUIDED['photo'](GUIDED['PHOTO']) == photo
        imported = dict(offer=offer, sessions=visits, claimSha256=binding, source=str(SOURCE), destination=str(DEST),
                        original=identity, independentRefusal=refusal, rows=rows, transfer=photo,
                        uploadSha256=hashlib.sha256(GUIDED['NEW']).hexdigest(), uploads=len(server.uploads),
                        firstClock=first_clock, nextClock=clock, guard=guard)
        expected_uploads = [GUIDED['NEW']]
        extra = {}
        if Path('C:/ifw-runtime/prototype-msi/minor.zip').is_file():
            with Path('C:/ifw-ui/verified-imported-profile.json').open('x', encoding='utf-8') as receipt:
                json.dump(imported, receipt)
            minor = runpy.run_path(str(HERE/'cutover_minor_user.py'))
            updated = minor['apply'](editor,DEST,stage,clock,desktop,WPF,GUIDED,server,rows)
            extra['minorUpdate'] = updated
            rows = updated['restart']
            clock = FRESH['clock'](rows)
            expected_uploads.append(minor['BODY'])
        *_, sealed = command(worker, '--profile', DEST, 'export-for-dotnet')
        exported = sealed['dotnetExport']
        copy = Path(exported['directory']).resolve(strict=True)
        assert copy.parent == DEST and WPF['digest'](copy/'config.yaml') == cfg_sha == exported['configSha256']
        assert WPF['digest'](copy/'sync-state.db') == exported['databaseSha256']
        assert WPF['rows'](copy, stopped=True) == rows
        assert server.uploads == expected_uploads and GUIDED['photo'](original) == identity
    assert WPF['fingerprints']() == previous['shippingFiles'] and WPF['rows'](SOURCE, stopped=True) == before
    returned = stage('return')
    assert WPF['fingerprints']() == previous['shippingFiles'] and WPF['digest'](WPF['APP']) == WPF['WPF_HASH']
    saved = WPF['AREA']/'original-installed-donor'
    restored = WPF['AREA']/'wpf-return'
    shutil.copytree(copy, restored)
    SOURCE.rename(saved)
    try:
        restored.rename(SOURCE)
    except OSError:
        saved.rename(SOURCE)
        raise
    peer_args = {'port': previous['shippingPort']}
    wpf = FRESH['returned_visit'](peer_args, rows, add_witness=True)
    assert wpf['before'] == rows and wpf['uploads'] == [hashlib.sha256(FRESH['WITNESS']).hexdigest()]
    final_rows = wpf['after']
    assert final_rows['sync_entries'][:-1] == rows['sync_entries']
    assert final_rows['sync_entries'][-1]['asset_id'] == 'after-return-id' and FRESH['clock'](final_rows) > clock
    reopened = FRESH['returned_visit'](peer_args, final_rows, add_witness=False)
    assert reopened['before'] == reopened['after'] == final_rows and not reopened['uploads']
    assert WPF['rows'](saved, stopped=True) == before and preserved(saved) == previous['shippingFiles']
    assert WPF['rows'](active, stopped=True) == rows and GUIDED['photo'](original) == identity
    return dict(privateRustProfile=str(DEST), guardedImport=dict(**imported, originalFiles=preserved(saved),
                movedOriginal=str(saved), exported=exported, reinstall=returned, **extra,
                returnedWpf=wpf, reopenedWpf=reopened))
