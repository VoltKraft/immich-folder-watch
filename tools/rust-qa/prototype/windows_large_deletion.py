"""Exercise a local deletion or remote album unassignment on the ordinary NTFS desktop."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import http.client
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import subprocess
import threading
import time


HERE = Path(__file__).resolve().parent
ALBUM_TRIAL = runpy.run_path(str(HERE / 'large_folder_deletion.py'))
album = ALBUM_TRIAL['album']
rows = ALBUM_TRIAL['rows']


DESKTOP = r"""
$gui=$env:IFW_LARGE_GUI
$mode='large album'
$app=Start-Editor $env:IFW_LARGE_PROFILE
$held=@()
function Wait-Observer {
    $limit=(Get-Date).AddSeconds(180)
    while(-not [IO.File]::Exists((Join-Path $env:IFW_LARGE_ROOT 'ready'))){
        if([IO.File]::Exists((Join-Path $env:IFW_LARGE_ROOT 'cancel')) -or (Get-Date) -ge $limit){throw 'Missing initial 256 downloads'}
        Start-Sleep -Milliseconds 100
    }
}
function Signal([string]$name){[IO.File]::WriteAllText((Join-Path $env:IFW_LARGE_ROOT $name),'ready')}
function Wait-Inventory([string]$name){
    $deadline=(Get-Date).AddSeconds(90)
    while(-not [IO.File]::Exists((Join-Path $env:IFW_LARGE_ROOT $name))){
        if([IO.File]::Exists((Join-Path $env:IFW_LARGE_ROOT 'cancel')) -or (Get-Date) -ge $deadline){throw "Missing $name inventory"}
        Start-Sleep -Milliseconds 100
    }
}
function Get-Scan([int]$count,[int]$failed){
    $sep='  '+[char]183+'  '
    $label=('0 uploaded','0 downloaded',"$count unchanged",'0 pending',"$failed failed") -join $sep
    $start=(Wait-Label $app @('Last scan') -Exact).Current.BoundingRectangle.Bottom
    $end=(Wait-Label $app @('Activity log') -Exact).Current.BoundingRectangle.Top
    $limit=(Get-Date).AddSeconds(50)
    do{
        $root=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
        $condition=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$label)
        $matches=$root.FindAll([Windows.Automation.TreeScope]::Descendants,$condition)
        foreach($candidate in $matches){
            try{
                $current=$candidate.Current
                $box=$current.BoundingRectangle
                if(-not $current.IsOffscreen -and $box.Top -ge $start -and $box.Bottom -le $end){return $current.Name}
            }catch [Windows.Automation.ElementNotAvailableException]{}
        }
        Start-Sleep -Milliseconds 100
    }until((Get-Date) -ge $limit)
    throw "Last scan did not display $label"
}
function Get-Watcher {
    $limit=(Get-Date).AddSeconds(10)
    do{
        $watch=@(Watcher $app)
        if($watch.Count){break}
        Start-Sleep -Milliseconds 100
    }until((Get-Date) -ge $limit)
    if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($env:IFW_LARGE_PROFILE)){throw 'Missing unique watcher on the selected profile'}
    $heldWatch=Get-Process -Id $watch[0].ProcessId -ErrorAction Stop
    $null=$heldWatch.Handle
    return $heldWatch
}
try {
    Wait-Observer
    $start=Get-Scan 256 0
    $first=Get-Watcher
    $held+=@($first)
    Signal 'add'
    $initial=Get-Scan 257 0
    Signal 'remove'
    Wait-Inventory 'observed'
    $last=Get-Scan 256 ([int]$env:IFW_LARGE_FAILURES)
    Click-Label $app @('Stop watching')
    if(-not $first.WaitForExit(15000)){throw 'Stop did not drain the original watcher'}
    $null=Wait-Label $app @('Watching stopped') -Exact
    Click-Label $app @('Start watching')
    $null=Wait-Label $app @('Stop watching') -Exact
    $second=Get-Watcher
    $held+=@($second)
    if($first.Id -eq $second.Id){throw 'Start did not open a new watcher'}
    Signal 'restarted'
    Wait-Inventory 'restart-observed'
    $restart=Get-Scan 256 ([int]$env:IFW_LARGE_FAILURES)
    Quit-Editor $app
    if(-not $second.WaitForExit(15000)){throw 'Quit did not drain the restarted watcher'}
    @{editorPid=$app.Id;watchers=@($first.Id,$second.Id);initial=$start;before=$initial;after=$last;
      restart=$restart;normalQuit=$true}|ConvertTo-Json -Compress
} finally {
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit(8000)|Out-Null}
    foreach($child in $held){$child.Dispose()}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}
"""


def trial(gui, worker, area, expected, *, album_unassigned=False):
    gui, worker = Path(gui).resolve(strict=True), Path(worker).resolve(strict=True)
    outcomes = ('preserve', 'recover') if album_unassigned else ('preserve', 'trash')
    if worker != gui.with_name('immich-folder-watch-worker.exe') or expected not in outcomes:
        raise ValueError('Expected the matching portable executables and a known album outcome')
    area.mkdir()
    media, profile = area / 'media', area / 'profile'
    media.mkdir()
    argv = [worker, '--profile', profile]
    env = dict(os.environ, IFW_LARGE_GUI=str(gui), IFW_LARGE_PROFILE=str(profile),
               IFW_LARGE_ROOT=str(area), IFW_LARGE_FAILURES=str(int(expected == 'preserve')))
    host = runpy.run_path(str(HERE / 'windows_guest.py'))
    controls = (HERE / 'launch_controls.ps1').read_text(encoding='ascii')
    script = runpy.run_path(str(HERE / 'windows_editor.py'))['EDITOR_INPUT'] + controls + DESKTOP
    with ThreadingHTTPServer(('127.0.0.1', 0), ALBUM_TRIAL['Peer']) as peer:
        peer.albums = {album.ALBUM: album.TITLE}
        peer.assets = {album.photo(i): album.original(album.photo(i)) for i in range(album.BASE_COUNT)}
        peer.originals, peer.mutations, peer.details, peer.pages = [], [], [], []
        peer.wrong_original = None
        server = threading.Thread(target=peer.serve_forever, daemon=True)
        server.start()
        try:
            draft = json.loads(subprocess.check_output([*argv, 'describe'], timeout=30))
            draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=album.flow['KEY'],
                         allowInsecureHttp=True, batchIntervalSeconds=1, maxBatchSize=100, maxAttempts=1,
                         fileReadyTimeoutSeconds=3, localization=dict(draft['localization'], language='en'),
                         sources=[dict(path=str(media), mode='sync', albumName=album.TITLE, extensions=['.jpg'])])
            subprocess.run([*argv, 'save'], input=json.dumps(draft), text=True, capture_output=True, check=True, timeout=30)
            with ThreadPoolExecutor(1) as pool:
                gui_result = pool.submit(host['run_ps'], script, env=env, timeout=280)

                def wait(condition, description, timeout):
                    deadline = time.monotonic() + timeout
                    while not condition():
                        if gui_result.done():
                            gui_result.result()
                            raise RuntimeError('Editor exited before ' + description)
                        if time.monotonic() >= deadline:
                            raise TimeoutError(description)
                        time.sleep(.1)

                try:
                    wait(lambda: len(peer.originals) == album.BASE_COUNT and len(rows(profile)) == album.BASE_COUNT,
                         'first 256 files', 180)
                    (area / 'ready').touch()
                    wait((area / 'add').is_file, 'first complete scan in the visible editor', 30)
                    target = album.photo(album.BASE_COUNT)
                    original = album.original(target)
                    peer.assets = dict(peer.assets, **{target: original})
                    wait((area / 'remove').is_file, 'tail mapping in the visible editor', 60)
                    before = rows(profile)
                    path = media / original['name']
                    assert len(before) == 257 and path.read_bytes() == original['bytes'] and not peer.mutations
                    page_start = len(peer.pages)
                    if album_unassigned:
                        local_files = runpy.run_path(str(HERE / 'large_album_unassign.py'))['local_files']
                        confirmed = path.stat()
                        original['album'] = None
                    else:
                        path.unlink()
                    wait(lambda: peer.pages[page_start:].count((album.ALBUM, 2)) >= 3,
                         'three post-removal inventory pages', 85)
                    if album_unassigned:
                        recovery = local_files(media, path.name, confirmed, original['bytes'], expected == 'recover')
                    (area / 'observed').touch()
                    wait((area / 'restarted').is_file, 'new watcher after the Stop and Start buttons', 90)
                    restart_page = len(peer.pages)
                    wait(lambda: peer.pages[restart_page:].count((album.ALBUM, 2)) >= 3,
                         'three new inventory pages from the restarted watcher', 85)
                    (area / 'restart-observed').touch()
                    result = gui_result.result()
                finally:
                    (area / 'cancel').touch()
            after = rows(profile)
            requested = [['DELETE', '/api/assets', {'ids': [target], 'force': False}]] if expected == 'trash' else []
            assert peer.mutations == requested and original['trashed'] == (expected == 'trash'), (
                peer.mutations, requested, after.get(path.name), result)
            assert before.keys() == after.keys() and before[path.name][:3] == after[path.name][:3]
            assert after[path.name][3] == int(expected != 'preserve') and bool(after[path.name][4]) == (expected != 'preserve')
            if album_unassigned:
                assert recovery == local_files(media, path.name, confirmed, original['bytes'], expected == 'recover')
                assert original['album'] is None
                with closing(http.client.HTTPConnection('127.0.0.1', peer.server_port, timeout=5)) as conn:
                    conn.request('GET', f'/api/assets/{target}/original', headers={'x-api-key': album.flow['KEY']})
                    response = conn.getresponse()
                    assert response.status == 200 and response.read() == original['bytes']
                result.update(recoveryFile=recovery, localFileId=confirmed.st_ino, originalActive=True,
                              remoteOriginalSha256=hashlib.sha256(original['bytes']).hexdigest())
            else:
                assert not path.exists()
            for asset, item in peer.assets.items():
                if asset != target:
                    assert before[item['name']] == after[item['name']] and not item['trashed']
                    assert (media / item['name']).read_bytes() == item['bytes']
            return dict(result, initialCount=len(before), unaffectedOriginals=album.BASE_COUNT,
                        restartInventoryPages=peer.pages[restart_page:].count((album.ALBUM, 2)),
                        targetBefore=before[path.name], targetAfter=after[path.name], requests=peer.mutations,
                        binaries={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (gui, worker)})
        finally:
            peer.shutdown()
            server.join()
