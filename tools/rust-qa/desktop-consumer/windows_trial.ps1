$mode='independent desktop consumer'
$rootDir=$env:NOTEBOOK_ROOT
$log=$env:NOTEBOOK_LOG
$bar=[ProductTray]::FindWindow('Shell_TrayWnd',$null)
$explorer=[ProductTray]::Pid($bar)
if($bar -eq [IntPtr]::Zero -or (Get-Process -Id $explorer).Name -ne 'explorer'){throw 'Missing Explorer taskbar'}
Add-Type -TypeDefinition @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public static class NotebookWindows {
    delegate bool Each(IntPtr h, IntPtr u);
    [DllImport("user32")] static extern bool EnumWindows(Each f,IntPtr u);
    [DllImport("user32",CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h,StringBuilder s,int n);
    [DllImport("user32",CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr h,StringBuilder s,int n);
    [DllImport("user32")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr h,out uint p);
    public static string List(uint pid,bool notebookOnly) {
        var result=new StringBuilder(); EnumWindows(delegate(IntPtr h,IntPtr unused) {
            uint owner; GetWindowThreadProcessId(h,out owner); if(owner!=pid)return true;
            var title=new StringBuilder(160);GetWindowText(h,title,title.Capacity);
            var cls=new StringBuilder(160);GetClassName(h,cls,cls.Capacity);
            bool visible=IsWindowVisible(h);
            if(!notebookOnly || (visible && title.ToString()=="Job Notebook"))
                result.AppendFormat("[{0} {1} {2} {3}]",h,cls,title,visible);
            return true;
        },IntPtr.Zero); return result.ToString();
    }
}
"@
function Await([scriptblock]$test,[string]$message,[int]$seconds=20){
    $end=[DateTime]::UtcNow.AddSeconds($seconds)
    do {
        $value=& $test
        if($value){return $value}
        Start-Sleep -Milliseconds 120
    } until([DateTime]::UtcNow -gt $end)
    throw $message
}
function Press([Diagnostics.Process]$app,[string]$name){
    $element=Wait-Label $app @($name) -Exact
    $element.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
}
function NoVisibleWindow([Diagnostics.Process]$app){
    $app.Refresh()
    if($app.HasExited){throw "Unexpected application exit $($app.ExitCode)"}
    return [NotebookWindows]::List($app.Id,$true).Length -eq 0
}
function Read-Product {
    $out=@{}
    foreach($name in 'config.yaml','sync-state.db'){
        $out[$name]=(Get-FileHash -LiteralPath (Join-Path $env:PRODUCT_PROFILE "active\$name")).Hash
    }
    return $out
}
function Find-Button([IntPtr]$parent,[string[]]$names){
    if(-not $parent.ToInt64() -or -not [ProductTray]::IsWindowVisible($parent)){return}
    $r=[Windows.Automation.AutomationElement]::FromHandle($parent)
    $q=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ControlTypeProperty,[Windows.Automation.ControlType]::Button)
    foreach($node in $r.FindAll([Windows.Automation.TreeScope]::Descendants,$q)){
        try {
            $v=$node.Current
            if($v.ProcessId -eq $explorer -and $v.IsEnabled -and -not $v.IsOffscreen -and ($v.Name -in $names -or $v.HelpText -in $names)){
                $rect=$v.BoundingRectangle
                if($rect.Width -gt 0 -and $rect.Height -gt 0){
                    $pt=[ProductTray+Pt]::new()
                    $pt.X=[int]($rect.Left+$rect.Width/2);$pt.Y=[int]($rect.Top+$rect.Height/2)
                    return $pt
                }
            }
        } catch [Windows.Automation.ElementNotAvailableException]{}
    }
}
function Find-NotebookIcon([Diagnostics.Process]$app){
    foreach($cls in 'NotifyIconOverflowWindow','TopLevelWindowForOverflowXamlIsland','Shell_TrayWnd'){
        $pt=Find-Button ([ProductTray]::Owned($explorer,$cls)) @('Job Notebook')
        if($pt){return $pt}
    }
    $receiver=[ProductTray]::Owned($app.Id,'JobNotebook.Tray')
    $pt=[ProductTray+Pt]::new()
    if(-not $receiver.ToInt64() -or -not [ProductTray]::IconPoint($receiver,1,$explorer,[ref]$pt)){return}
    $item=[Windows.Automation.AutomationElement]::FromPoint([Windows.Point]::new($pt.X,$pt.Y))
    for($i=0;$i -lt 8 -and $item;$i++){
        if($item.Current.ProcessId -ne $explorer){return}
        if(-not $item.Current.IsOffscreen -and ('Job Notebook' -in @($item.Current.Name,$item.Current.HelpText))){return $pt}
        $item=[Windows.Automation.TreeWalker]::RawViewWalker.GetParent($item)
    }
}
function Tray-Command([Diagnostics.Process]$app,[uint32]$id,[string]$label){
    for($attempt=0;$attempt -lt 3;$attempt++){
        $point=Find-NotebookIcon $app
        if(-not $point){
            $show=Find-Button $bar @('Show hidden icons','Show hidden icons.','Ausgeblendete Symbole einblenden','Ausgeblendete Symbole anzeigen')
            if(-not $show){throw 'Missing Explorer overflow button'}
            [ProductTray]::Click($show,$explorer,$false)
            $point=Await {Find-NotebookIcon $app} 'Missing Job Notebook icon in Explorer'
        }
        [ProductTray]::Click($point,$explorer,$true)
        try {
            $target=Await {
                $pt=[ProductTray+Pt]::new()
                if([ProductTray]::MenuPoint($app.Id,$id,$label,$label,[ref]$pt)){return $pt}
            } "Missing process-owned tray menu command $label" 4
        } catch {
            $observed=[ProductTray]::MenuState($app.Id)
            if($observed -ne 'no visible native menu' -or $attempt -eq 2){throw "Could not select $label. $observed"}
            continue
        }
        $observed=[ProductTray]::MenuState($app.Id)
        [ProductTray]::Click($target,$app.Id,$false)
        return @{owner=$app.Id;label=$label;menu=$observed}
    }
}
function Start-Notebook([bool]$background){
    $argsList=@('--profile',('"'+$rootDir+'"'))
    if($background){$argsList+='--background'}
    return Start-Process -PassThru -FilePath $env:NOTEBOOK_IMAGE -ArgumentList $argsList
}
$all=@()
try{
    $product=Start-Process -PassThru -FilePath $env:PRODUCT_IMAGE -ArgumentList @('--profile',('"'+$env:PRODUCT_PROFILE+'"'))
    $all+=$product
    $null=Wait-Label $product @('Settings','Einstellungen') -Exact
    $productWindow=$product.MainWindowHandle.ToInt64()
    [IO.File]::WriteAllText($env:PRODUCT_BASELINE,((Read-Product)|ConvertTo-Json -Compress))
    $app=Start-Notebook $false
    $all+=$app
    $toggle=(Wait-Label $app @('Use long batches') -Exact).GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern)
    if($toggle.Current.ToggleState -ne 'Off'){throw 'Wrong initial setting'}
    $toggle.Toggle()
    Press $app 'Save settings'
    $null=Await {if(Test-Path $log){Select-String -Quiet -SimpleMatch 'Settings saved: long batches' -LiteralPath $log}} 'Setting was not saved'
    Press $app 'Run background job'
    $null=Await {Select-String -Quiet -SimpleMatch 'Job started: long batches' -LiteralPath $log} 'Job did not start'
    $windowBeforeHide=[NotebookWindows]::List($app.Id,$true)
    if(-not $windowBeforeHide){throw 'Job Notebook has no visible native window before Hide'}
    Click-Label $app @('Hide window')
    $null=Await {NoVisibleWindow $app} 'First window remained visible'
    if(Select-String -Quiet -SimpleMatch 'Job completed:' -LiteralPath $log){throw 'Job completed before hidden observation'}
    $null=Await {Select-String -Quiet -SimpleMatch 'Job completed: long batches (40 batches, sum of squares 22140)' -LiteralPath $log} 'Hidden process failed to finish work'
    if(-not (NoVisibleWindow $app)){throw 'Finishing background work unexpectedly opened the window'}
    $open=Tray-Command $app 1 'Open'
    $null=Wait-Label $app @('Use long batches') -Exact
    $quit=Tray-Command $app 2 'Quit'
    if(-not $app.WaitForExit(15000) -or $app.ExitCode -ne 0){throw 'Tray Quit failed'}
    $second=Start-Notebook $true
    $all+=$second
    $null=Await {[ProductTray]::Owned($second.Id,'JobNotebook.Tray').ToInt64() -ne 0} 'Restarted tray failed to register'
    if(-not(NoVisibleWindow $second)){throw 'Background restart unexpectedly visible'}
    $secondary=Start-Notebook $false
    $all+=$secondary
    if(-not $secondary.WaitForExit(15000) -or $secondary.ExitCode -ne 0){throw 'Second launch failed to activate the primary'}
    $setting=(Wait-Label $second @('Use long batches') -Exact).GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern)
    $state=$setting.Current.ToggleState.ToString()
    if($state -ne 'On'){throw 'Saved setting missing after restart'}
    Press $second 'Quit'
    if(-not $second.WaitForExit(15000)){throw 'Restarted application did not quit'}
    $null=Wait-Label $product @('Settings','Einstellungen') -Exact
    if($product.MainWindowHandle.ToInt64() -ne $productWindow){throw 'Product window was replaced'}
    $after=Read-Product
    Quit-Editor $product
    @{productPid=$product.Id;productWindow=$productWindow;firstPid=$app.Id;secondPid=$second.Id;
      activatedBy=$secondary.Id;explorerPid=$explorer;
      openOwner=$open.owner;openLabel=$open.label;openMenu=$open.menu;
      quitOwner=$quit.owner;quitLabel=$quit.label;quitMenu=$quit.menu;hiddenDuringWork=$true;
      originalWindow=$windowBeforeHide;hiddenAtCompletion=$true;secondStartedHidden=$true;restoredCheck=$state;firstExit=$app.ExitCode;
      secondExit=$second.ExitCode;secondaryExit=$secondary.ExitCode;productExit=$product.ExitCode;
      productStateAfter=$after} | ConvertTo-Json -Depth 4 -Compress
}catch{
    $windows=if($app -and -not $app.HasExited){[NotebookWindows]::List($app.Id,$false)}else{'(closed)'}
    $entries=if(Test-Path $log){(Get-Content -LiteralPath $log -Tail 10) -join ' | '}else{'(no log)'}
    throw ("$($_.Exception.Message) | Windows $windows | Activity $entries")
}finally{
    foreach($item in $all){if(-not $item.HasExited){$item.Kill();$item.WaitForExit()};$item.Dispose()}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}
