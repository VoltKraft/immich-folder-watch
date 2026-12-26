Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class ContrastCrop {
    [StructLayout(LayoutKind.Sequential)] public struct Point {public int X,Y;}
    [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(Point pt);
    [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h,uint what);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x,int y);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr app);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr app,int mode);
    [DllImport("user32.dll")] static extern bool IsWindow(IntPtr app);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr app);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr app,out uint pid);
    [DllImport("kernel32.dll")] static extern uint WaitForSingleObject(IntPtr process,uint millis);
    public static string Describe(IntPtr app,IntPtr process) {
        uint owner,active;
        uint thread=GetWindowThreadProcessId(app,out owner);
        IntPtr front=GetForegroundWindow();
        GetWindowThreadProcessId(front,out active);
        return String.Format("valid={0} visible={1} iconic={2} root={3} owner={4} thread={5} foreground={6} active={7} wait={8}",
            IsWindow(app),IsWindowVisible(app),IsIconic(app),GetAncestor(app,2),owner,thread,front,active,
            WaitForSingleObject(process,0));
    }
    [StructLayout(LayoutKind.Sequential)] public struct Rect {public int Left,Top,Right,Bottom;}
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr app,out Rect rect);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr app,IntPtr after,int x,int y,int w,int h,uint flags);
    public static Rect Bounds(IntPtr app) {
        Rect r;
        if(!GetWindowRect(app,out r))throw new InvalidOperationException("Missing contrast window bounds");
        return r;
    }
    public static bool Move(IntPtr app,int x,int y) {
        // SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE
        return SetWindowPos(app,IntPtr.Zero,x,y,0,0,0x15);
    }
    public static string Obstruction(IntPtr app,int x,int y) {
        IntPtr root=GetAncestor(WindowFromPoint(new Point {X=x,Y=y}),2);
        if(root==app)return null;
        uint owner;
        GetWindowThreadProcessId(root,out owner);
        return String.Format("point={0},{1} root={2} owner={3}",x,y,root,owner);
    }
}
'@
$dir=$env:IFW_CONTRAST_AREA
$focus=New-Object -ComObject WScript.Shell
function Request-ContrastFocus([IntPtr]$window,[string[]]$names) {
    try {
        $root=[Windows.Automation.AutomationElement]::FromHandle($window)
        $state=$root.Current
        if($state.ProcessId -ne $proc.Id -or $state.NativeWindowHandle -ne $window.ToInt64() -or
           $state.IsOffscreen -or -not $state.IsEnabled){return 'unavailable'}
        $target=$null
        foreach($node in $root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)){
            $s=$node.Current
            if($s.ProcessId -ne $proc.Id -or $s.IsOffscreen -or $s.Name -cnotin $names -or
               $s.ControlType.ProgrammaticName -cne 'ControlType.Button'){continue}
            if($target){return 'ambiguous'}
            $target=$node
        }
        if(-not $target){return 'missing'}
        $s=$target.Current
        if($s.ProcessId -ne $proc.Id -or $s.IsOffscreen -or -not $s.IsEnabled -or
           $s.Name -cnotin $names -or $s.ControlType.ProgrammaticName -cne 'ControlType.Button' -or
           -not $s.IsKeyboardFocusable -or $proc.HasExited -or $proc.MainWindowHandle -ne $window){return 'changed'}
        $null=$target.SetFocus()
        return 'requested'
    }catch [Windows.Automation.ElementNotAvailableException]{return 'stale'}
    catch [InvalidOperationException]{return 'refused'}
}
function Assert-ContrastWindow([IntPtr]$window,[string]$step,[switch]$requireFocus) {
    $proc.Refresh()
    $exited=$proc.HasExited
    $actual=if($exited){'exited'}else{$proc.MainWindowHandle}
    if(-not $exited -and $window -ne [IntPtr]::Zero -and $actual -eq $window -and
       (-not $requireFocus -or [NativeEditor]::Foreground($proc.Id,$window))){return}
    # Sample the original process before cleanup. Never include window titles or profile data.
    $details=[ContrastCrop]::Describe($window,$heldProcess)
    $code=try{[NativeEditor]::ExitCode($heldProcess,0)}catch{'unknown'}
    throw "Contrast phase=$phase step=$step pid=$($proc.Id) expected=$window actual=$actual exited=$exited code=$code $details"
}
function Activate-Product([string[]]$names=@('Connection'),[IntPtr]$window=$proc.MainWindowHandle) {
    $limit=(Get-Date).AddSeconds(12)
    $attempt=0
    $request='untried'
    do {
        Assert-ContrastWindow $window "activation-$attempt-$request"
        if([NativeEditor]::Foreground($proc.Id,$window)){return}
        if($attempt -eq 0){$null=$focus.AppActivate($proc.Id)}
        if($attempt -in @(4,12,24,48)){$request=Request-ContrastFocus $window $names}
        $attempt++
        Start-Sleep -Milliseconds 150
    } until((Get-Date) -ge $limit)
    throw "The ordinary test editor did not return to the foreground (focus $request)"
}
function Place-ContrastWindow([IntPtr]$window,$work) {
    Assert-ContrastWindow $window placement -requireFocus
    $r=[ContrastCrop]::Bounds($window)
    $width=$r.Right-$r.Left
    $height=$r.Bottom-$r.Top
    if($width -le 0 -or $height -le 0 -or $width -gt $work.Width -or $height -gt $work.Height){
        throw "Contrast window cannot fit work area $work without resizing"
    }
    $left=[Math]::Max($work.Left,[Math]::Min($r.Left,$work.Right-$width))
    $top=[Math]::Max($work.Top,[Math]::Min($r.Top,$work.Bottom-$height))
    if($left -eq $r.Left -and $top -eq $r.Top){return}
    if(-not [ContrastCrop]::Move($window,$left,$top)){throw 'Failed to place the contrast window'}
    Assert-ContrastWindow $window moved -requireFocus
    $after=[ContrastCrop]::Bounds($window)
    if($after.Left -ne $left -or $after.Top -ne $top -or
       $after.Right-$left -ne $width -or $after.Bottom-$top -ne $height){throw 'Unexpected contrast window placement'}
}
function Assert-ClearCrop([IntPtr]$window,$node,$snapshot,[int[]]$bounds,$key,$deadline,[switch]$afterCopy) {
    $x,$y,$w,$h=$bounds
    do {
        Assert-ContrastWindow $window "crop-$key" -requireFocus
        $live=$node.Current
        if($live.ProcessId -ne $proc.Id -or $live.IsOffscreen -or $live.Name -cne $snapshot.name -or
           $live.IsEnabled -ne $snapshot.enabled -or -not $snapshot.rect.Equals($live.BoundingRectangle)){
            throw "Changed contrast control $key in $phase"
        }
        $blocked=$null
        :grid foreach($i in @(0,[int]($w/2),($w-1))){
            foreach($j in @(0,[int]($h/2),($h-1))){
                $blocked=[ContrastCrop]::Obstruction($window,$x+$i,$y+$j)
                if($blocked){break grid}
            }
        }
        if(-not $blocked){return}
        if($afterCopy -or (Get-Date) -ge $deadline){
            throw "Occluded $phase/$key afterCopy=$afterCopy hwnd=$window rect=$x,$y,$w,$h $blocked work=$workArea"
        }
        Start-Sleep -Milliseconds 150
    } while($true)
}
function Write-Result([string]$name,$item) {
    $base=Join-Path $dir $name
    [IO.File]::WriteAllText(($base+'.tmp'),($item | ConvertTo-Json -Compress -Depth 6),[Text.UTF8Encoding]::new($false))
    [IO.File]::Move(($base+'.tmp'),($base+'.json'))
}
function Measure-Element([string]$name,[string]$key,[string]$phase,[IntPtr]$window) {
    $node=Find-Control $name
    $v=$node.Current
    if($v.Name -cne $name -or $v.ProcessId -ne $proc.Id -or $v.IsOffscreen){throw "Missing exact visible $name"}
    $rect=$v.BoundingRectangle
    $x=[int][Math]::Ceiling($rect.Left)+1
    $y=[int][Math]::Ceiling($rect.Top)+1
    $w=[int][Math]::Floor($rect.Right)-$x-1
    $h=[int][Math]::Floor($rect.Bottom)-$y-1
    if($w -lt 7 -or $w -gt 512 -or $h -lt 6 -or $h -gt 96){throw "Unexpected bounds $w x $h of $name"}
    $snapshot=@{rect=$rect;name=$name;enabled=$v.IsEnabled}
    Assert-ClearCrop $window $node $snapshot @($x,$y,$w,$h) $key $cropDeadline
    $bmp=[Drawing.Bitmap]::new($w,$h,[Drawing.Imaging.PixelFormat]::Format24bppRgb)
    try{
        $g=[Drawing.Graphics]::FromImage($bmp)
        try{$g.CopyFromScreen($x,$y,0,0,$bmp.Size,[Drawing.CopyPixelOperation]::SourceCopy)}finally{$g.Dispose()}
        Assert-ClearCrop $window $node $snapshot @($x,$y,$w,$h) $key $cropDeadline -afterCopy
        $bmp.Save((Join-Path $dir ($phase+'-'+$key+'.bmp')),[Drawing.Imaging.ImageFormat]::Bmp)
    }finally{$bmp.Dispose()}
    return @{name=$name;enabled=$v.IsEnabled;kind=$v.ControlType.ProgrammaticName;rect=@($x,$y,$w,$h)}
}
