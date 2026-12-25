$mode='folder album Undo'
function Button([string]$name){
    (Wait-Label $app @($name) -Exact).GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
}
function Album-Field {
    $win=[Windows.Automation.AutomationElement]::FromHandle($hwnd)
    $condition=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ControlTypeProperty,[Windows.Automation.ControlType]::Edit)
    foreach($n in $win.FindAll([Windows.Automation.TreeScope]::Descendants,$condition)){
        if($n.Current.Name -ceq 'Immich album' -and -not $n.Current.IsOffscreen){return $n}
    }
    throw 'Missing visible album input'
}
function Album {
    return (Album-Field).GetCurrentPattern([Windows.Automation.TextPattern]::Pattern).DocumentRange.GetText(-1).TrimEnd([char]13,[char]10)
}
function Edit-Album([string]$before,[string]$after){
    if((Album) -cne $before){throw "Expected $before before editing the album"}
    $rect=(Album-Field).Current.BoundingRectangle
    [NativeEditor]::Click($app.Id,[int]($rect.Left+$rect.Width/2),[int]($rect.Top+$rect.Height/2))
    [NativeEditor]::Replace($app.Id,$after)
    Start-Sleep -Milliseconds 1250
    if((Album) -cne $after){throw "Could not enter $after"}
}
function Quit-Clean {
    Button 'Quit'
    $code=[NativeEditor]::ExitCode($held,15000)
    if($code -ne 0){throw "Native Quit returned $code"}
}
$app=Start-Editor $env:IFW_NOTICE_PROFILE;$identity=Get-Process -Id $app.Id -ErrorAction Stop;$held=$identity.Handle
try{
    $null=Wait-Label $app @('0 failed');$hwnd=$app.MainWindowHandle
    Focus-ReopenedEditor
    $r=@{editorPid=$app.Id;beforeWatcher=(@(Watcher $app))[0].ProcessId}
    Select-Page 'Folders';Select-Page $env:IFW_SOURCE_A
    Edit-Album 'Alpha' 'aardvark album'
    Button 'Remove from watched folders';Button 'Remove folder'
    $null=Wait-Label $app @($env:IFW_SOURCE_B) -Exact
    Edit-Album 'Beta' 'bravo album'
    $shell=New-Object -ComObject WScript.Shell
    $values=@()
    for($i=0;$i -lt 18;$i++){
        if(-not [NativeEditor]::Active($app.Id) -or -not (Album-Field).Current.HasKeyboardFocus){throw 'Album input lost focus before Ctrl+Z'}
        $shell.SendKeys('^z');Start-Sleep -Milliseconds 180
        $values+=Album
        if($values[-1] -cin @('aardvark album','Alpha') -or ($values.Count -ge 4 -and @($values[-4..-1] | Select-Object -Unique).Count -eq 1)){break}
    }
    $r.undo=@($values)
    if($values[-1] -cne $env:IFW_ALBUM_EXPECT -or (-not $old -and ($values -ccontains 'Alpha' -or $values -ccontains 'aardvark album'))){
        throw "Unexpected native Undo history: $($values -join ' | ')"
    }
    Snapshot (Join-Path $dir 'after-undo.jpg')
    Button 'Save and apply';Select-Page 'Overview'
    $limit=(Get-Date).AddSeconds(25)
    do{$w=@(Watcher $app);if($w.Count -eq 1 -and $w[0].ProcessId -ne $r.beforeWatcher){break};Start-Sleep -Milliseconds 120}until((Get-Date) -ge $limit)
    if($w.Count -ne 1 -or $w[0].ProcessId -eq $r.beforeWatcher){throw 'Apply did not install the new watcher'}
    $r.appliedWatcher=$w[0].ProcessId
    [IO.File]::WriteAllText((Join-Path $dir 'applied'),'yes')
    $limit=(Get-Date).AddSeconds(40)
    while (-not (Test-Path -LiteralPath (Join-Path $dir 'mapped'))){if((Get-Date) -ge $limit){throw 'Missing committed B transfer'};Start-Sleep -Milliseconds 100}
    $null=Wait-Label $app @('1 unchanged')
    Quit-Clean;$identity.Dispose()
    $app=Start-Editor $env:IFW_NOTICE_PROFILE;$identity=Get-Process -Id $app.Id -ErrorAction Stop;$held=$identity.Handle
    $r.reopened=$app.Id;$r.cold=(Wait-Label $app @('1 unchanged')).Current.Name
    if(-not $r.cold.Contains('0 uploaded') -or -not $r.cold.Contains('0 failed')){throw 'Unexpected cold-start transfer or failure'}
    $r.coldWatcher=(@(Watcher $app))[0].ProcessId
    $hwnd=$app.MainWindowHandle;Focus-ReopenedEditor;Select-Page 'Folders';Select-Page $env:IFW_SOURCE_B
    $r.reopenedAlbum=Album
    if($r.reopenedAlbum -cne $env:IFW_ALBUM_EXPECT){throw 'Cold editor displayed a different album'}
    Quit-Clean;$r.quitExit=0;$r | ConvertTo-Json -Compress
}finally{
    $identity.Dispose()
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit(8000)|Out-Null}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}
