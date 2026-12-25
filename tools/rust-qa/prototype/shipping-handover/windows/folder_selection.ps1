$mode='selected album after source reorder'
function Button([string]$name){
    (Wait-Label $app @($name) -Exact).GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
}
function Mark([string]$name){[IO.File]::WriteAllText((Join-Path $dir $name),'ready')}
function Await([string]$name){
    $path=Join-Path $dir $name;$end=(Get-Date).AddSeconds(30)
    while((Get-Date) -lt $end){if(Test-Path -LiteralPath $path){return}; Start-Sleep -Milliseconds 100}
    throw "The private test coordinator did not produce $name"
}
function Open-Editor {
    Start-Process -PassThru -FilePath $gui -ArgumentList @('--profile',('"'+$env:IFW_NOTICE_PROFILE+'"'))
}
function Field([string]$name) {
    $target=[Windows.Automation.AutomationElement]::FromHandle($hwnd)
    $condition=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ControlTypeProperty,[Windows.Automation.ControlType]::Edit)
    foreach($n in $target.FindAll([Windows.Automation.TreeScope]::Descendants,$condition)){
        if($n.Current.Name -ceq $name -and -not $n.Current.IsOffscreen){return $n}
    }
    throw "Missing visible $name input"
}
function Value([string]$name) {
    return (Field $name).GetCurrentPattern([Windows.Automation.TextPattern]::Pattern).DocumentRange.GetText(-1).TrimEnd([char]13,[char]10)
}
function Expect([string]$name,[string]$wanted) {
    $end=(Get-Date).AddSeconds(5)
    do { $value=Value $name; if($value -ceq $wanted){return $value};Start-Sleep -Milliseconds 120 }until((Get-Date) -ge $end)
    throw "$name displayed '$value' instead of '$wanted'"
}
function Quit-Clean {
    Button 'Quit'
    $code=[NativeEditor]::ExitCode($held,15000)
    if($code -ne 0){throw "Native Quit returned $code"}
}
$app=Open-Editor;$identity=Get-Process -Id $app.Id -ErrorAction Stop;$held=$identity.Handle
try{
    $r=@{editorPid=$app.Id}
    $null=Wait-Label $app @('0 failed')
    $hwnd=$app.MainWindowHandle;$r.hwnd=$hwnd.ToInt64()
    Focus-ReopenedEditor
    Button 'Stop watching'
    $null=Wait-Label $app @('Watching stopped')
    Select-Page 'Folders'
    Select-Page $env:IFW_SOURCE_B
    $r.before=Expect 'Local folder' $env:IFW_SOURCE_B
    $r.albumBefore=Expect 'Immich album' $env:IFW_ALBUM_B
    Mark 'selected-b';Await 'reordered'
    Select-Page 'Overview'
    Button 'Scan once'
    $r.stale=(Wait-Label $app @('Saved settings changed before the scan could start. Reload the profile.')).Current.Name
    Button 'Reload saved profile'
    $null=Wait-Label $app @('Profile opened') -Exact
    Select-Page 'Folders'
    $selected=if($old){$env:IFW_SOURCE_A}else{$env:IFW_SOURCE_B}
    $original=if($old){$env:IFW_ALBUM_A}else{$env:IFW_ALBUM_B}
    $r.reloaded=Expect 'Local folder' $selected
    $r.reloadedAlbum=Expect 'Immich album' $original
    Snapshot (Join-Path $dir 'selected-folder.jpg')
    $field=Field 'Immich album';$rect=$field.Current.BoundingRectangle
    [NativeEditor]::Click($app.Id,[int]($rect.Left+$rect.Width/2),[int]($rect.Top+$rect.Height/2))
    [NativeEditor]::Replace($app.Id,$env:IFW_ALBUM_EDIT)
    $r.edited=Expect 'Immich album' $env:IFW_ALBUM_EDIT
    Button 'Save changes'
    $null=Wait-Label $app @('Configuration saved') -Exact
    Mark 'saved';Await 'ready'
    Select-Page 'Overview'
    Button 'Start watching'
    $null=Wait-Label $app @('2 unchanged')
    $watch=@(Watcher $app);if($watch.Count -ne 1){throw 'Expected one active watcher after saving the folder'}
    $r.watcher=$watch[0].ProcessId
    Mark 'transferred';Await 'restart'
    Quit-Clean;$identity.Dispose()
    $app=Open-Editor;$identity=Get-Process -Id $app.Id -ErrorAction Stop;$held=$identity.Handle
    $r.reopened=$app.Id
    $r.inventory=(Wait-Label $app @('2 unchanged')).Current.Name
    if(-not $r.inventory.Contains('0 uploaded') -or -not $r.inventory.Contains('0 failed')){throw 'Unexpected repeat upload or failure'}
    $hwnd=$app.MainWindowHandle
    Focus-ReopenedEditor
    Select-Page 'Folders'
    Select-Page $selected
    $r.reopenedPath=Expect 'Local folder' $selected
    $r.reopenedAlbum=Expect 'Immich album' $env:IFW_ALBUM_EDIT
    Quit-Clean
    $r.quitExit=0;$r | ConvertTo-Json -Compress
}finally{
    $identity.Dispose()
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit(8000)|Out-Null}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}
