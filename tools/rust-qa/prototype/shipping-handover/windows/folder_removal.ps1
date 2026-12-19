$mode='remove a watched folder'
function Button([string]$name){
    (Wait-Label $app @($name) -Exact).GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
}
function Mark([string]$name){[IO.File]::WriteAllText((Join-Path $dir $name),'ready')}
function Await([string]$name){
    $path=Join-Path $dir $name;$end=(Get-Date).AddSeconds(35)
    while((Get-Date) -lt $end){if(Test-Path -LiteralPath $path){return}; Start-Sleep -Milliseconds 100}
    throw "The private test coordinator did not produce $name"
}
function Inventory([int]$count){
    $sep='  '+[char]183+'  '
    $text=('0 uploaded','0 downloaded',"$count unchanged",'0 pending','0 failed') -join $sep
    return (Wait-Label $app @($text) -Exact).Current.Name
}
function Watcher-Id {
    $end=(Get-Date).AddSeconds(15)
    do { $found=@(Watcher $app);if($found.Count -eq 1){return $found[0].ProcessId};Start-Sleep -Milliseconds 150 } until((Get-Date) -ge $end)
    throw 'Expected one active watcher of the running desktop'
}
function Visible-Source([string]$name){
    $root=[Windows.Automation.AutomationElement]::FromHandle($hwnd)
    $condition=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$name)
    foreach($n in $root.FindAll([Windows.Automation.TreeScope]::Descendants,$condition)){
        if(-not $n.Current.IsOffscreen){return $true}
    }
    return $false
}
function Remove-Prompt {
    Button 'Remove from watched folders'
    $null=Wait-Label $app @('Remove watched folder?') -Exact
    return (Wait-Label $app @('Saving this change stops synchronization for this folder. Your local files stay in place.') -Exact).Current.Name
}
function Quit-Clean {
    Button 'Quit'
    $code=[NativeEditor]::ExitCode($held,15000)
    if($code -ne 0){throw "Native Quit returned $code"}
}
$app=Start-Editor $env:IFW_NOTICE_PROFILE;$identity=Get-Process -Id $app.Id -ErrorAction Stop;$held=$identity.Handle
try{
    $r=@{editorPid=$app.Id}
    $r.initial=Inventory 2;$hwnd=$app.MainWindowHandle
    Focus-ReopenedEditor
    $r.originalWatcher=Watcher-Id
    Mark 'initial';Await 'allow-cancel'
    Select-Page 'Folders';Select-Page $env:IFW_SOURCE_B
    $r.confirm=Remove-Prompt;Snapshot (Join-Path $dir 'remove-confirmation.jpg')
    Button 'Keep folder'
    $null=Wait-Label $app @($env:IFW_SOURCE_B) -Exact
    if((Watcher-Id) -ne $r.originalWatcher){throw 'Cancelling the edit replaced the watcher'}
    Mark 'cancelled';Await 'checked-cancelled'
    $null=Remove-Prompt;Button 'Remove folder'
    $null=Wait-Label $app @('Unsaved changes') -Exact
    if((Visible-Source $env:IFW_SOURCE_B) -or -not (Visible-Source $env:IFW_SOURCE_A)){throw 'Incorrect draft source list after removal'}
    if((Watcher-Id) -ne $r.originalWatcher){throw 'The draft removal replaced the watcher before Apply'}
    Mark 'draft-removal';Await 'checked-draft-removal'
    Button 'Save and apply'
    Select-Page 'Overview'
    $r.afterApply=Inventory 1
    $r.appliedWatcher=Watcher-Id
    if($r.appliedWatcher -eq $r.originalWatcher){throw 'The saved source list did not replace the original watcher'}
    Mark 'applied';Await 'live-files'
    $r.live=Inventory 2
    if((Watcher-Id) -ne $r.appliedWatcher){throw 'The live sync changed its watcher unexpectedly'}
    Mark 'live-settled';Await 'allow-restart'
    Quit-Clean;$identity.Dispose()
    $app=Start-Editor $env:IFW_NOTICE_PROFILE;$identity=Get-Process -Id $app.Id -ErrorAction Stop;$held=$identity.Handle
    $r.reopened=$app.Id;$r.cold=Inventory 2;$hwnd=$app.MainWindowHandle
    Focus-ReopenedEditor
    $r.coldWatcher=Watcher-Id
    Select-Page 'Folders'
    $null=Wait-Label $app @($env:IFW_SOURCE_A) -Exact
    if(Visible-Source $env:IFW_SOURCE_B){throw 'Removed folder returned after an ordinary restart'}
    Select-Page 'Overview'
    Mark 'cold-settled';Await 'cold-files'
    $r.final=Inventory 3
    if((Watcher-Id) -ne $r.coldWatcher){throw 'A new file replaced the cold-started watcher'}
    Quit-Clean;$r.quitExit=0;$r | ConvertTo-Json -Compress
}finally{
    $identity.Dispose()
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit(8000)|Out-Null}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}
