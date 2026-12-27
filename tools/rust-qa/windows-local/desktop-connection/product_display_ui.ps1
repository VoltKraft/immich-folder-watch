# NativeEditor and the product's standard UI Automation helpers precede this script.
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$mode='mixed DPI product'
$phase=$env:IFW_DISPLAY_ACTION
$gui=$env:IFW_EDITOR_EXE
$label='Immich API URL'
$first='mmmmmmmm'
$second='iiiiiiii'
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
public static class DisplayField {
    [StructLayout(LayoutKind.Sequential)] struct Point {public int X,Y;}
    [DllImport("user32")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32")] static extern IntPtr WindowFromPoint(Point point);
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr handle,out uint owner);
    static void Check(IntPtr hwnd,uint pid,int x,int y,int width,int height) {
        uint owner;
        if(GetWindowThreadProcessId(hwnd,out owner)==0 || owner!=pid || GetForegroundWindow()!=hwnd)
            throw new InvalidOperationException("Editor lost foreground");
        foreach(int dx in new int[]{0,width/2,width-1})
            foreach(int dy in new int[]{0,height/2,height-1})
                if(WindowFromPoint(new Point {X=x+dx,Y=y+dy})!=hwnd)
                    throw new InvalidOperationException("Field occluded");
    }
    public static byte[] Read(IntPtr hwnd,uint pid,int[] r) {
        int width=r[2]-r[0], height=r[3]-r[1];
        if(width<32 || width>2560 || height<8 || height>180)
            throw new InvalidOperationException("Unexpected URL geometry");
        Check(hwnd,pid,r[0],r[1],width,height);
        using(Bitmap bitmap=new Bitmap(width,height)){
            using(Graphics g=Graphics.FromImage(bitmap))
                g.CopyFromScreen(r[0],r[1],0,0,bitmap.Size,CopyPixelOperation.SourceCopy);
            Check(hwnd,pid,r[0],r[1],width,height);
            byte[] data=new byte[3*width*height];
            int i=0;
            for(int y=0;y<height;y++)for(int x=0;x<width;x++){
                Color c=bitmap.GetPixel(x,y);
                data[i++]=c.R;data[i++]=c.G;data[i++]=c.B;
            }
            return data;
        }
    }
    public static int[] Difference(byte[] a,byte[] b,int width) {
        if(a.Length!=b.Length)throw new InvalidOperationException("Capture changed size");
        int pixels=0,columns=0,rows=0;
        bool[] xSeen=new bool[width],ySeen=new bool[a.Length/(width*3)];
        for(int i=0;i<a.Length;i+=3){
            if(Math.Abs(a[i]-b[i])<12 && Math.Abs(a[i+1]-b[i+1])<12 && Math.Abs(a[i+2]-b[i+2])<12)continue;
            int x=i/3%width,y=i/3/width;
            if(!xSeen[x]){columns++;xSeen[x]=true;}
            if(!ySeen[y]){rows++;ySeen[y]=true;}
            pixels++;
        }
        return new int[]{pixels,columns,rows};
    }
    public static string Digest(byte[] data){
        using(SHA256 sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(data)).Replace("-","").ToLowerInvariant();
    }
}
'@
function Read-Field([string]$expected) {
    $end=[DateTime]::UtcNow.AddSeconds(8)
    do{
        if(-not [NativeEditor]::Foreground($app.Id,$hwnd)){throw 'Lost foreground editor'}
        try{
            $node=Find-Control $label 'Edit'
            if($node -and $node.Current.HasKeyboardFocus -and -not $node.Current.IsPassword -and
               [Windows.Automation.Automation]::Compare($node,[Windows.Automation.AutomationElement]::FocusedElement)){
                $text=$node.GetCurrentPattern([Windows.Automation.TextPattern]::Pattern)
                $value=$node.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern)
                if($text.DocumentRange.GetText(64) -ceq $expected -and $value.Current.Value -ceq $expected){
                    return $node
                }
            }
        }catch [Windows.Automation.ElementNotAvailableException]{}
        Start-Sleep -Milliseconds 80
    }until([DateTime]::UtcNow -gt $end)
    throw 'Expected the original focused URL and exact visible draft'
}
function Rect($field) {
    $r=$field.Current.BoundingRectangle
    return @([int][Math]::Ceiling($r.Left),[int][Math]::Ceiling($r.Top),
             [int][Math]::Floor($r.Right),[int][Math]::Floor($r.Bottom))
}
function Invoke-Button([string]$name) {
    $button=Wait-Label $app @($name) -Exact
    $button.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
}
try{
    $app=Get-Process -Id ([int]$env:IFW_DISPLAY_PID)
    $null=$app.Handle
    if($app.Path -ine $gui -or $app.SessionId -ne (Get-Process -Id $PID).SessionId -or
       $prior -eq [IntPtr]::Zero){throw 'Wrong editor or coordinate space'}
    if($phase -ceq 'prime'){
        $null=Wait-Label $app @('Connection') -Exact
        $hwnd=$app.MainWindowHandle
        if(-not [NativeEditor]::Foreground($app.Id,$hwnd)){
            $shell=New-Object -ComObject WScript.Shell
            $null=$shell.AppActivate($app.Id)
            Start-Sleep -Milliseconds 350
        }
        Use-SettingsControl (Scroll-To 'Connection' 'Button') 'Select'
        (Scroll-To $label 'Edit').SetFocus()
        $null=Read-Field ''
        [NativeEditor]::Replace($app.Id,$first)
        $null=Read-Field $first
        @{hwnd=$hwnd.ToInt64()} | ConvertTo-Json -Compress
        return
    }
    $hwnd=[IntPtr]::new([long]$env:IFW_DISPLAY_HWND)
    if($hwnd -ne $app.MainWindowHandle -or -not [NativeEditor]::Foreground($app.Id,$hwnd)){throw 'Window changed'}
    if($phase -ceq 'quit'){
        Invoke-Button 'Quit'
        Invoke-Button 'Discard and quit'
        @{} | ConvertTo-Json -Compress
        return
    }
    if($phase -ceq 'source'){$before=$first;$after=$second}
    elseif($phase -ceq 'destination'){$before=$second;$after=$first}
    else{throw 'Wrong UI phase'}
    # Do not request focus after the move. Both providers must still expose the draft.
    $field=Read-Field $before
    $focusedBefore=$field.Current.HasKeyboardFocus
    $observedBefore=$field.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).Current.Value
    $r=@(Rect $field)
    $crop=@(($r[0]+2),($r[1]+2),($r[2]-2),($r[3]-2))
    $a=[DisplayField]::Read($hwnd,$app.Id,$crop)
    $null=Read-Field $before
    [NativeEditor]::Replace($app.Id,$after)
    $end=[DateTime]::UtcNow.AddSeconds(8)
    do{
        Start-Sleep -Milliseconds 150
        $next=Read-Field $after
        if((@(Rect $next) -join ',') -cne ($r -join ',')){throw 'URL field moved during the edit'}
        $b=[DisplayField]::Read($hwnd,$app.Id,$crop)
        $delta=[DisplayField]::Difference($a,$b,($crop[2]-$crop[0]))
    }until(($delta[1] -ge 24 -and $delta[2] -ge 8) -or [DateTime]::UtcNow -gt $end)
    $next=Read-Field $after
    $observedAfter=$next.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).Current.Value
    @{pid=$app.Id;hwnd=$hwnd.ToInt64();session=$app.SessionId;rect=$r;crop=$crop;
      name=$field.Current.Name;role=$field.Current.ControlType.ProgrammaticName;
      focusedBefore=$focusedBefore;focusedAfter=$next.Current.HasKeyboardFocus;owned=$true;
      before=$observedBefore;after=$observedAfter;beforeSha256=[DisplayField]::Digest($a);afterSha256=[DisplayField]::Digest($b);
      pixels=$delta[0];columns=$delta[1];rows=$delta[2]} | ConvertTo-Json -Compress -Depth 4
}catch{
    @{errorLine=$_.InvocationInfo.ScriptLineNumber} | ConvertTo-Json -Compress
}
