$mode='local validation and real permission rejection'
function Button([string]$name){
    (Wait-Label $app @($name) -Exact).GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
}
function Mark([string]$name){[IO.File]::WriteAllText((Join-Path $dir $name),'ready')}
function Shown {return @(Select-String -LiteralPath $stderr -SimpleMatch 'Explorer notification: shown' -ErrorAction SilentlyContinue).Count}
function Observe-Banner([bool]$wanted,[int]$shown){
    $end=(Get-Date).AddSeconds($(if($wanted){8}else{4}))
    do {
        $ids=@(Get-Process explorer,ShellExperienceHost,ShellHost -ErrorAction SilentlyContinue | Where-Object SessionId -eq $app.SessionId | Select-Object -ExpandProperty Id)
        $popup=Find-Popup ([NoticeSurface]::Visible([int[]]$ids))
        if($popup -and (Shown) -eq ($shown+1)){
            if(-not $wanted){throw 'Explorer displayed an unexpected access warning'}
            Snapshot (Join-Path $dir 'shell-banner.jpg')
            [ProductTray]::Click($popup.point,$popup.pid,$false)
            return @{message=$popup.message;class=$popup.class;shellPid=$popup.pid}
        }
        Start-Sleep -Milliseconds 100
    } until((Get-Date) -ge $end)
    if($wanted -or (Shown) -ne $shown){throw "Shell warning expected=$wanted callbacks=$(Shown), prior=$shown"}
}
$app=Start-Process -PassThru -FilePath $gui -ArgumentList @('--profile',('"'+$env:IFW_NOTICE_PROFILE+'"')) -RedirectStandardError $stderr
$identity=Get-Process -Id $app.Id -ErrorAction Stop;$held=$identity.Handle
try{
    $null=Wait-Label $app @('1 unchanged');$hwnd=$app.MainWindowHandle
    Focus-ReopenedEditor
    $r=@{editorPid=$app.Id;watcher=(@(Watcher $app))[0].ProcessId}
    $worker=Join-Path ([IO.Path]::GetDirectoryName($gui)) 'immich-folder-watch-worker.exe'
    $profileState=(& $worker --profile $env:IFW_NOTICE_PROFILE describe) | ConvertFrom-Json
    $r.initialClock=$profileState.lastSuccessfulSync
    if(-not $r.initialClock -or (Shown) -ne 0){throw 'Missing the initial transfer or unexpected startup warning'}
    Select-Page 'Connection';$null=Wait-Label $app @('Connection check passed')
    Select-Page 'Folders';Button 'Remove from watched folders';Button 'Remove folder'
    $null=Wait-Label $app @('No folders configured') -Exact
    Mark 'applying-empty';$timer=[Diagnostics.Stopwatch]::StartNew();Button 'Save and apply'
    $r.localValidation=(Wait-Label $app @('watch.sources must contain at least one source.')).Current.Name
    Snapshot (Join-Path $dir 'local-rejection.jpg')
    $r.localBanner=Observe-Banner $old 0
    if((@(Watcher $app))[0].ProcessId -ne $r.watcher){throw 'Local validation replaced the watcher'}
    Focus-ReopenedEditor;Select-Page 'Folders';Button 'Add folder'
    $null=Wait-Label $app @('Local folder') -Exact
    $root=[Windows.Automation.AutomationElement]::FromHandle($hwnd)
    $condition=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ControlTypeProperty,[Windows.Automation.ControlType]::Edit)
    $field=@($root.FindAll([Windows.Automation.TreeScope]::Descendants,$condition) | Where-Object {$_.Current.Name -ceq 'Local folder' -and -not $_.Current.IsOffscreen})
    if($field.Count -ne 1){throw 'Expected one visible folder path editor'}
    $rect=$field[0].Current.BoundingRectangle
    [NativeEditor]::Click($app.Id,[int]($rect.Left+$rect.Width/2),[int]($rect.Top+$rect.Height/2))
    [Windows.Forms.Clipboard]::SetText($env:IFW_SOURCE)
    try {
        [NativeEditor]::Paste($app.Id)
        $limit=(Get-Date).AddSeconds(4)
        do {
            $text=$field[0].GetCurrentPattern([Windows.Automation.TextPattern]::Pattern).DocumentRange.GetText(-1).TrimEnd([char]13,[char]10)
            if($text -ceq $env:IFW_SOURCE){break}
            Start-Sleep -Milliseconds 80
        }until((Get-Date) -ge $limit)
        if($text -cne $env:IFW_SOURCE){throw 'The proposed replacement folder was not entered'}
    } finally {[Windows.Forms.Clipboard]::Clear()}
    Select-Page 'Connection';Mark 'deny';$count=Shown;Button 'Save and apply'
    $r.remoteValidation=(Wait-Label $app @('Immich did not accept the proposed connection, key or required permissions')).Current.Name
    if(-not $r.remoteValidation.Contains('asset.upload')){throw 'Wrong denied permission'}
    Snapshot (Join-Path $dir 'remote-denial.jpg')
    $r.remoteBanner=Observe-Banner (-not $old) $count
    $r.shown=Shown;$r.elapsed=$timer.Elapsed.TotalSeconds
    if((@(Watcher $app))[0].ProcessId -ne $r.watcher -or $r.elapsed -ge 300 -or $r.shown -ne 1){throw 'Wrong watcher, cooldown interval, or notification count'}
    Focus-ReopenedEditor;Button 'Quit';Button 'Discard and quit'
    $code=[NativeEditor]::ExitCode($held,15000);if($code -ne 0){throw "Native Quit returned $code"}
    $r.quitExit=$code;$r | ConvertTo-Json -Depth 4 -Compress
}finally{
    $identity.Dispose()
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit(8000)|Out-Null}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}
