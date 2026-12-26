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
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr app);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr app,out uint pid);
    [DllImport("kernel32.dll")] static extern uint WaitForSingleObject(IntPtr process,uint millis);
    [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h,uint what);
    [DllImport("user32.dll")] static extern bool IsWindowEnabled(IntPtr h);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr h,System.Text.StringBuilder name,int count);
    [DllImport("user32.dll",EntryPoint="GetWindowLongW")] static extern int GetWindowLong(IntPtr h,int index);
    delegate bool Callback(IntPtr h,IntPtr data);
    [DllImport("user32.dll")] static extern bool EnumWindows(Callback callback,IntPtr data);
    public static string Identity(IntPtr h,IntPtr process,uint pid) {
        uint owner;
        uint tid=GetWindowThreadProcessId(h,out owner);
        Rect r;
        var name=new System.Text.StringBuilder(256);
        // Ignore zero-size event receivers, tool windows and non-activating popups.
        if(tid==0 || owner!=pid || WaitForSingleObject(process,0)!=258 || !IsWindow(h) ||
           !IsWindowVisible(h) || !IsWindowEnabled(h) || GetAncestor(h,2)!=h || GetWindow(h,4)!=IntPtr.Zero ||
           (GetWindowLong(h,-20)&0x08000080)!=0 || !GetWindowRect(h,out r) ||
           r.Right<=r.Left || r.Bottom<=r.Top || GetClassName(h,name,256)==0)return null;
        return tid+":"+name;
    }
    public static IntPtr[] Candidates(IntPtr process,uint pid) {
        var result=new System.Collections.Generic.List<IntPtr>();
        if(!EnumWindows(delegate(IntPtr h,IntPtr ignored) {
            if(Identity(h,process,pid)!=null && !IsIconic(h))result.Add(h);
            return true;
        },IntPtr.Zero))throw new InvalidOperationException("Failed to enumerate contrast windows");
        return result.ToArray();
    }
    public static string Describe(IntPtr app,IntPtr process) {
        uint owner,active;
        uint thread=GetWindowThreadProcessId(app,out owner);
        IntPtr front=GetForegroundWindow();
        GetWindowThreadProcessId(front,out active);
        var name=new System.Text.StringBuilder(256);
        GetClassName(app,name,256);
        Rect r;
        GetWindowRect(app,out r);
        return "class="+name+" size="+(r.Right-r.Left)+"x"+(r.Bottom-r.Top)+" "+String.Format("valid={0} visible={1} iconic={2} root={3} owner={4} thread={5} foreground={6} active={7} wait={8}",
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
           -not $s.IsKeyboardFocusable -or $proc.HasExited -or $window -ne $original -or
           [ContrastCrop]::Identity($window,$heldProcess,$proc.Id) -cne $windowIdentity){return 'changed'}
        $null=$target.SetFocus()
        return 'requested'
    }catch [Windows.Automation.ElementNotAvailableException]{return 'stale'}
    catch [InvalidOperationException]{return 'refused'}
}
function Read-ContrastRoot([IntPtr]$window) {
    $root=[Windows.Automation.AutomationElement]::FromHandle($window)
    $state=$root.Current
    if($state.ProcessId -eq $proc.Id -and $state.NativeWindowHandle -eq $window.ToInt64() -and
       -not $state.IsOffscreen -and $state.IsEnabled){return $root}
}
function Assert-ContrastWindow([IntPtr]$window,[string]$step,[switch]$requireFocus,[switch]$allowMinimized) {
    $proc.Refresh()
    $exited=$proc.HasExited
    $observed=[ContrastCrop]::Identity($window,$heldProcess,$proc.Id)
    if(-not $exited -and $window -eq $original -and $observed -and $observed -ceq $windowIdentity -and
       ($allowMinimized -or -not [ContrastCrop]::IsIconic($window)) -and
       (-not $requireFocus -or ([NativeEditor]::Foreground($proc.Id,$window) -and (Read-ContrastRoot $window)))){return}
    # MainWindowHandle can select a different top-level window. Use it only for diagnostics.
    $actual=if($exited){'exited'}else{$proc.MainWindowHandle}
    $details=[ContrastCrop]::Describe($window,$heldProcess)
    if(-not $exited -and $actual -ne $window){$details+=" alternate "+[ContrastCrop]::Describe($actual,$heldProcess)}
    $code=try{[NativeEditor]::ExitCode($heldProcess,0)}catch{'unknown'}
    throw "Contrast phase=$phase step=$step pid=$($proc.Id) expected=$window actual=$actual exited=$exited code=$code $details"
}
function Activate-Product([string[]]$names=@('Connection'),[IntPtr]$window=$original) {
    $limit=(Get-Date).AddSeconds(12)
    $attempt=0
    $request='untried'
    do {
        Assert-ContrastWindow $window "activation-$attempt-$request"
        if([NativeEditor]::Foreground($proc.Id,$window)){return}
        if($attempt -eq 0){$null=[ContrastCrop]::SetForegroundWindow($window)}
        if($attempt -in @(4,12,24,48)){$request=Request-ContrastFocus $window $names}
        $attempt++
        Start-Sleep -Milliseconds 150
    } until((Get-Date) -ge $limit)
    throw "The ordinary test editor did not return to the foreground (focus $request)"
}
function Find-ContrastNode([IntPtr]$window,[string[]]$names,[string]$kind) {
    $root=Read-ContrastRoot $window
    if(-not $root){return}
    $target=$null
    foreach($node in $root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)){
        $state=$node.Current
        if($state.ProcessId -ne $proc.Id -or $state.IsOffscreen -or $state.Name -cnotin $names -or
           $state.ControlType.ProgrammaticName -cne "ControlType.$kind"){continue}
        if($target){throw "Ambiguous $kind in $phase"}
        $target=$node
    }
    return $target
}
function Wait-ContrastNode([string[]]$names,[string]$kind,[switch]$discover) {
    $end=(Get-Date).AddSeconds(26)
    $failures=0
    do {
        if($proc.HasExited){throw "Editor exited in $phase"}
        if($discover){
            $candidates=[ContrastCrop]::Candidates($heldProcess,$proc.Id)
            if($candidates.Length -ne 1){Start-Sleep -Milliseconds 150;continue}
            $window=$candidates[0]
            $token=[ContrastCrop]::Identity($window,$heldProcess,$proc.Id)
        }else{
            $window=$original
            Assert-ContrastWindow $window lookup -requireFocus
        }
        try {
            $node=Find-ContrastNode $window $names $kind
            if($node){
                if($discover){
                    if(-not $token -or $token -cne [ContrastCrop]::Identity($window,$heldProcess,$proc.Id)){
                        throw 'Contrast window changed during discovery'
                    }
                    $script:original=$window
                    $script:windowIdentity=$token
                }
                return $node
            }
        }catch{
            $cause=$_.Exception.GetBaseException()
            $failures++
            if($failures -gt 3 -or -not ($cause -is [Windows.Automation.ElementNotAvailableException] -or
                ($cause -is [Runtime.InteropServices.COMException] -and $cause.HResult -eq 0x80004005))){throw}
        }
        Start-Sleep -Milliseconds 150
    }while((Get-Date) -lt $end)
    throw "Missing unique $kind in $phase"
}
function Read-ContrastButton([string[]]$names) {
    $item=(Wait-ContrastNode $names Button).Current
    $rect=$item.BoundingRectangle
    if($item.ProcessId -ne $proc.Id -or $item.IsOffscreen -or -not $item.IsEnabled -or
       $item.ControlType.ProgrammaticName -cne 'ControlType.Button' -or $item.Name -cnotin $names -or
       $rect.Width -lt 7 -or $rect.Height -lt 6){throw 'Missing the verified contrast button'}
    return $rect
}
function Click-ContrastButton([string[]]$names) {
    # Recheck the target after hover. Never repeat a dispatched action.
    for($attempt=1;$attempt -le 8;$attempt++){
        $rect=Read-ContrastButton $names
        $x=[int]($rect.Left+$rect.Width/2)
        $y=[int]($rect.Top+$rect.Height/2)
        Assert-ContrastWindow $original aim -requireFocus
        if(-not [NativeEditor]::Aim($proc.Id,$original,$x,$y)){throw 'Contrast button obstructed'}
        Start-Sleep -Milliseconds 250
        if(-not $rect.Equals((Read-ContrastButton $names))){continue}
        Assert-ContrastWindow $original click -requireFocus
        if([NativeEditor]::TryClickOrScroll($proc.Id,$original,$x,$y,0)){return $attempt}
    }
    throw 'No stable foreground button to click'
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
           $live.ControlType.ProgrammaticName -cne $snapshot.kind -or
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
    $kind=if($key -eq 'label'){'Text'}else{'Button'}
    $node=Wait-ContrastNode @($name) $kind
    $v=$node.Current
    if($v.ControlType.ProgrammaticName -cne "ControlType.$kind" -or $v.Name -cne $name -or $v.ProcessId -ne $proc.Id -or $v.IsOffscreen){throw "Missing exact visible $name"}
    $rect=$v.BoundingRectangle
    $x=[int][Math]::Ceiling($rect.Left)+1
    $y=[int][Math]::Ceiling($rect.Top)+1
    $w=[int][Math]::Floor($rect.Right)-$x-1
    $h=[int][Math]::Floor($rect.Bottom)-$y-1
    if($w -lt 7 -or $w -gt 512 -or $h -lt 6 -or $h -gt 96){throw "Unexpected bounds $w x $h of $name"}
    $snapshot=@{rect=$rect;name=$name;kind=$v.ControlType.ProgrammaticName;enabled=$v.IsEnabled}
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
