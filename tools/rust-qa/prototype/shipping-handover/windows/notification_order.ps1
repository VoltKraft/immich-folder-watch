$mode = 'combined desktop warnings'
$first = $env:IFW_NOTICE_FIRST
$second = if ($first -eq 'sync') {'access'} else {'sync'}
$wording = @{sync=$env:IFW_NOTICE_SYNC;access=$env:IFW_NOTICE_ACCESS}
$events = Join-Path $dir 'events'
function Record([string]$message) {
    Add-Content -LiteralPath $events -Encoding UTF8 -Value ((Get-Date).ToUniversalTime().ToString('o')+' '+$message)
}
function Mark([string]$name) { [IO.File]::WriteAllText((Join-Path $dir $name),'ready') }
function Shown {
    return @(Select-String -LiteralPath $stderr -SimpleMatch 'Explorer notification: shown' -ErrorAction SilentlyContinue).Count
}
function Invoke-Button([string]$name) {
    (Wait-Label $app @($name) -Exact).GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
}
function Permission-Detail {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class NoticeScroll {
    [DllImport("user32")] public static extern void mouse_event(uint flags,int x,int y,int data,UIntPtr extra);
}
'@
    Focus-ReopenedEditor
    $window=[Windows.Automation.AutomationElement]::FromHandle($hwnd)
    $rect=$window.Current.BoundingRectangle
    $point=[ProductTray+Pt]::new();$point.X=[int]($rect.Left+$rect.Width*.7);$point.Y=[int]($rect.Top+$rect.Height*.65)
    if(-not [ProductTray]::Hover($point,$app.Id)){throw 'The retained editor did not own the permission scroll area'}
    $name='album.update '+[char]0xb7+' Failed'
    $condition=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$name)
    try {
        for($i=0;$i -lt 12;$i++){
            foreach($label in $window.FindAll([Windows.Automation.TreeScope]::Descendants,$condition)){
                if(-not $label.Current.IsOffscreen -and $label.Current.ProcessId -eq $app.Id){return $label.Current.Name}
            }
            [NoticeScroll]::mouse_event(0x800,0,0,-240,[UIntPtr]::Zero)
            Start-Sleep -Milliseconds 240
        }
        throw 'The permission table did not reveal the failed album.update row'
    }finally{
        [NoticeScroll]::mouse_event(0x800,0,0,3000,[UIntPtr]::Zero)
        Start-Sleep -Milliseconds 300
    }
}
function Hide-FromSettings {
    Select-Page 'Settings'
    $null=Wait-Label $app @('Start in background at login') -Exact
    if(-not $app.CloseMainWindow()){throw 'Could not hide the connected editor'}
    $end=(Get-Date).AddSeconds(6)
    while([ProductTray]::IsWindowVisible($hwnd) -and (Get-Date) -lt $end){Start-Sleep -Milliseconds 80}
    if(-not [ProductTray]::IsWindow($hwnd) -or [ProductTray]::IsWindowVisible($hwnd)){throw 'Hidden editor was not retained'}
}
function Trigger([string]$kind) {
    if($kind -eq 'access') {
        Select-Page 'Connection'
        Mark 'deny'
        Invoke-Button 'Check saved connection'
        $wait=Join-Path $dir 'waiting';$end=(Get-Date).AddSeconds(12)
        while(-not (Test-Path -LiteralPath $wait) -and (Get-Date) -lt $end){Start-Sleep -Milliseconds 80}
        if(-not (Test-Path -LiteralPath $wait)){throw 'Required permission probe did not reach the server'}
        Hide-FromSettings
        Mark 'dispatch'
    } else {
        Hide-FromSettings
        Mark 'sync'
    }
    Record "Triggered $kind"
}
function Receive([string]$kind, [int]$index, [bool]$suppressed) {
    $expect=$wording[$kind]
    $end=(Get-Date).AddSeconds($(if($suppressed){10}else{38}))
    do {
        $owners=@(Get-Process explorer,ShellExperienceHost,ShellHost -ErrorAction SilentlyContinue | Where-Object SessionId -eq $app.SessionId | Select-Object -ExpandProperty Id)
        $popup=Find-Popup ([NoticeSurface]::Visible([int[]]$owners))
        if ($popup -and ($suppressed -or (Shown) -ge $index)) {break}
        Start-Sleep -Milliseconds 100
    } until ((Get-Date) -ge $end)
    if ($suppressed) {
        if($popup -or (Shown) -ne ($index-1)){throw 'Control displayed another warning'}
        Record "Observed suppressed $kind; first shell banner already clicked"
        $secondary=Start-Editor $env:IFW_NOTICE_PROFILE
        if(-not $secondary.WaitForExit(12000) -or $secondary.ExitCode -ne 0){throw 'Ordinary editor relaunch failed'}
        $null=Wait-Label $app @('Start in background at login') -Exact
        Focus-ReopenedEditor
        return
    }
    if(-not $popup -or (Shown) -ne $index){throw "Shell did not display $kind warning $index; observed callbacks $(Shown)"}
    if([ProductTray]::IsWindowVisible($hwnd)){throw 'Editor opened before the shell click'}
    $seenAt=$timer.ElapsedMilliseconds
    Snapshot (Join-Path $dir ($kind+'.jpg'))
    [ProductTray]::Click($popup.point,$popup.pid,$false)
    $overview=$kind -eq 'sync' -or $index -eq 2
    $page=if($overview){'Overview'}else{'Connection'}
    if($overview){
        $null=Wait-Label $app @('Sync error') -Exact
        $detail=(Wait-Label $app @($env:IFW_NOTICE_MEDIA+': ')).Current.Name
        if(-not $detail.Contains('503')){throw 'Wrong file diagnosis after the shell click'}
    }else{
        $null=Wait-Label $app @('Check saved connection') -Exact
        $detail=(Wait-Label $app @('Connection check failed')).Current.Name
    }
    Focus-ReopenedEditor
    Record "Clicked $kind warning in $($popup.class) and reached $page"
    return @{message=$popup.message;page=$page;detail=$detail;shellPid=$popup.pid;shellHwnd=$popup.hwnd;class=$popup.class;timeMs=$seenAt}
}
$app=Start-Process -PassThru -FilePath $gui -ArgumentList @('--profile',('"'+$env:IFW_NOTICE_PROFILE+'"')) -RedirectStandardError $stderr
$identity=Get-Process -Id $app.Id -ErrorAction Stop;$held=$identity.Handle
try {
    $null=Wait-Label $app @('0 failed')
    $hwnd=$app.MainWindowHandle
    Focus-ReopenedEditor
    $watch=@(Watcher $app);if($watch.Count -ne 1){throw 'Expected one active watcher'}
    $watchId=$watch[0].ProcessId
    Select-Page 'Connection'
    $null=Wait-Label $app @('Connection check passed')
    $timer=[Diagnostics.Stopwatch]::StartNew()
    $popups=@()
    Trigger $first
    $popups+=Receive $first 1 $false
    Trigger $second
    $secondPopup=Receive $second 2 $old
    if($secondPopup){$popups+=$secondPopup}
    if($old){
        Select-Page 'Overview'
        $null=Wait-Label $app @('Sync error') -Exact
        $null=Wait-Label $app @($env:IFW_NOTICE_MEDIA+': ')
        Select-Page 'Connection'
    }else{
        Invoke-Button 'View connection check'
    }
    $null=Wait-Label $app @('Check saved connection') -Exact
    $null=Wait-Label $app @('Connection check failed')
    $permission=if(-not $old){Permission-Detail}
    $before=Shown
    Invoke-Button 'Check saved connection'
    $null=Wait-Label $app @('Connection check failed')
    Start-Sleep -Seconds 4
    if((Shown) -ne $before){throw 'Repeated active failures produced an additional banner'}
    Mark 'release'
    Select-Page 'Overview'
    $null=Wait-Label $app @('1 unchanged')
    if((@(Watcher $app))[0].ProcessId -ne $watchId){throw 'Original watcher was replaced'}
    Invoke-Button 'Quit'
    $exitCode=[NativeEditor]::ExitCode($held,15000)
    if($exitCode -ne 0){throw "Native Quit returned $exitCode"}
    $elapsed=if($popups.Count -eq 2){($popups[1].timeMs-$popups[0].timeMs)/1000}else{$null}
    @{editorPid=$app.Id;editorHwnd=$hwnd.ToInt64();watcher=$watchId;popups=$popups;secondsBetween=$elapsed;
      shown=(Shown);quitExit=$exitCode;permission=$permission;directConnectionButton=(-not $old)} | ConvertTo-Json -Depth 6 -Compress
}finally{
    $identity.Dispose()
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit(8000)|Out-Null}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}
