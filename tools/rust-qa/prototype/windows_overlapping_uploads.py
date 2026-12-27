"""Observe two ordinary Windows editor starts with overlapping upload sources."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import runpy
import sqlite3
import time

HERE = Path(__file__).resolve().parent
CONTROLS = r"""
$gui=$env:IFW_EDITOR_EXE
$mode='overlapping upload sources'
try {
    $null=Find-Control 'Stop watching' 'Button'
    $watch=@(Watcher $proc)
    if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){throw 'Missing the profile watcher'}
    $child=Get-Process -Id $watch[0].ProcessId -ErrorAction Stop
    $null=$child.Handle
    [IO.File]::WriteAllText((Join-Path $env:IFW_OVERLAP_SIGNALS 'running'),'')
    $end=(Get-Date).AddSeconds(75)
    while(-not [IO.File]::Exists((Join-Path $env:IFW_OVERLAP_SIGNALS 'complete'))){
        if($proc.HasExited -or $child.HasExited -or (Get-Date) -ge $end){throw 'Missing the observed mappings while watching'}
        Start-Sleep -Milliseconds 100
    }
    Click-Control 'Stop watching' 'Button'
    $null=Find-Control 'Watching stopped'
    if(-not $child.WaitForExit(12000)){throw 'The watcher did not stop'}
    Click-Control 'Quit' 'Button'
    if([NativeEditor]::ExitCode($heldProcess,12000) -ne 0){throw 'The editor did not quit normally'}
    @{editorPid=$proc.Id;watcherPid=$child.Id;stopped=$true;normalQuit=$true} | ConvertTo-Json -Compress
} finally {
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    $identity.Dispose()
}
"""


def desktop(gui, worker, area, expected):
    profile, media = area / 'profile', area / 'source'
    source = runpy.run_path(str(HERE / 'overlapping_uploads.py'))
    host = runpy.run_path(str(HERE / 'windows_guest.py'))
    script = (runpy.run_path(str(HERE / 'windows_editor.py'))['EDITOR_HOST']
              + (HERE / 'launch_controls.ps1').read_text(encoding='ascii') + CONTROLS)
    database = profile / 'active/sync-state.db'
    old = expected == 'old'
    expected_rows = source['expected_rows'](True, old, False)
    # Later passes can also reconcile the shared original into the other album.
    def ownership():
        return sorted((src, rel, asset) for src, rel, _, asset in source['rows'](database))

    original_rows = sorted((src, rel, asset) for src, rel, _, asset in expected_rows)
    with source['serving'](desktop_checks=True) as peer, ThreadPoolExecutor(1) as pool:
        sources = source['prepare'](media, peer, True)
        settings = source['call'](worker, profile, 'describe')
        settings['localization']['language'] = 'en'
        source['call'](worker, profile, 'save', dict(settings, sources=sources, apiKey=source['KEY'],
                       serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True,
                       batchIntervalSeconds=1, maxAttempts=1))
        photo_root = media / 'Pictures'
        identities = {name: (photo_root / name).stat().st_ino for name in source['FILES']}
        fresh = 'new-arrival.jpg'
        reports = []
        for phase in ('initial', 'reopened'):
            signals = area / phase
            signals.mkdir()
            env = dict(os.environ, IFW_EDITOR_EXE=str(gui), IFW_EDITOR_PROFILE=str(profile),
                       IFW_OVERLAP_SIGNALS=str(signals))
            result = pool.submit(host['run_ps'], script, env=env, timeout=100)

            def wait(predicate, label):
                limit = time.monotonic() + 40
                while time.monotonic() < limit:
                    if result.done():
                        result.result()
                        raise RuntimeError('Editor exited before ' + label)
                    try:
                        if predicate():
                            return
                    except sqlite3.OperationalError:
                        pass  # The first watcher is still initializing its database.
                    time.sleep(.1)
                state = source['rows'](database) if database.is_file() else []
                raise TimeoutError(f"{label}. Mappings {state}, posted originals {peer.posts}, album updates {peer.puts}")

            try:
                wait((signals / 'running').is_file, 'ordinary watcher on the current profile')
                wait(lambda: database.is_file() and ownership() == original_rows, 'three distinct mapped originals')
                if phase == 'reopened':
                    wait(lambda: ('Parent', 'both.jpg') in peer.membership, 'shared original in the parent album')
                    assert not peer.posts
                    peer.originals[fresh] = hashlib.sha256(fresh.encode('ascii')).digest()
                    relative = 'Camera/' + fresh
                    path = photo_root / relative
                    path.write_bytes(peer.originals[fresh])
                    identities[relative] = path.stat().st_ino
                    new_rows = [('camera', fresh, 'id-' + fresh)]
                    if old:
                        new_rows.append(('pictures', relative, 'id-' + fresh))
                    wait(lambda: ownership() == sorted(original_rows + new_rows), 'one mapping owner per eligible original')
                    wait(lambda: ('Child', fresh) in peer.membership, 'new original in the child album')
            finally:
                (signals / 'complete').touch()
            desktop_result = result.result(timeout=30)
            assert not peer.unexpected
            if phase == 'initial':
                assert Counter(peer.posts) == Counter(['root.jpg', 'parent-only.png', 'both.jpg'] + (['both.jpg'] if old else []))
                assert {('Parent', 'root.jpg'), ('Parent', 'parent-only.png'), ('Child', 'both.jpg')} <= peer.membership
            else:
                assert peer.posts == [fresh] * (2 if old else 1)
            reports.append(dict(desktop_result, posts=peer.posts.copy(), membership=sorted(peer.membership),
                                rows=source['rows'](database)))
            peer.posts.clear()
            peer.puts.clear()
        assert len({r['editorPid'] for r in reports}) == len({r['watcherPid'] for r in reports}) == 2
        for name, file_id in identities.items():
            path = photo_root / name
            assert path.stat().st_ino == file_id and path.read_bytes() == peer.originals[path.name]
        return {'starts': reports, 'originalFileIds': identities}
