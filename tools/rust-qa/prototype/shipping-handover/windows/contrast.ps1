Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class ContrastCrop {
    [StructLayout(LayoutKind.Sequential)] public struct Point {public int X,Y;}
    [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(Point pt);
    [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h,uint what);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x,int y);
    public static bool Owned(IntPtr app,int x,int y) {
        return GetAncestor(WindowFromPoint(new Point {X=x,Y=y}),2)==app;
    }
}
'@
$dir=$env:IFW_CONTRAST_AREA
$focus=New-Object -ComObject WScript.Shell
function Activate-Product {
    $limit=(Get-Date).AddSeconds(12)
    do {
        if([NativeEditor]::Active($proc.Id)){return}
        $null=$focus.AppActivate($proc.Id)
        Start-Sleep -Milliseconds 150
    } until((Get-Date) -ge $limit)
    throw 'The ordinary test editor did not return to the foreground'
}
function Write-Result([string]$name,$item) {
    $base=Join-Path $dir $name
    [IO.File]::WriteAllText(($base+'.tmp'),($item | ConvertTo-Json -Compress -Depth 6),[Text.UTF8Encoding]::new($false))
    [IO.File]::Move(($base+'.tmp'),($base+'.json'))
}
function Measure-Element([string]$name,[string]$key,[string]$phase) {
    $node=Find-Control $name
    $v=$node.Current
    if($v.Name -cne $name -or $v.ProcessId -ne $proc.Id -or $v.IsOffscreen){throw "Missing exact visible $name"}
    $rect=$v.BoundingRectangle
    $x=[int][Math]::Ceiling($rect.Left)+1
    $y=[int][Math]::Ceiling($rect.Top)+1
    $w=[int][Math]::Floor($rect.Right)-$x-1
    $h=[int][Math]::Floor($rect.Bottom)-$y-1
    if($w -lt 7 -or $w -gt 512 -or $h -lt 6 -or $h -gt 96){throw "Unexpected bounds $w x $h of $name"}
    foreach($i in @(0,[int]($w/2),($w-1))){
        foreach($j in @(0,[int]($h/2),($h-1))){
            if(-not [ContrastCrop]::Owned($proc.MainWindowHandle,$x+$i,$y+$j)){throw "Occluded crop for $name"}
        }
    }
    $bmp=[Drawing.Bitmap]::new($w,$h,[Drawing.Imaging.PixelFormat]::Format24bppRgb)
    try{
        $g=[Drawing.Graphics]::FromImage($bmp)
        try{$g.CopyFromScreen($x,$y,0,0,$bmp.Size,[Drawing.CopyPixelOperation]::SourceCopy)}finally{$g.Dispose()}
        $bmp.Save((Join-Path $dir ($phase+'-'+$key+'.bmp')),[Drawing.Imaging.ImageFormat]::Bmp)
    }finally{$bmp.Dispose()}
    return @{name=$name;enabled=$v.IsEnabled;kind=$v.ControlType.ProgrammaticName;rect=@($x,$y,$w,$h)}
}
try{
    $null=Find-Control 'Connection'
    Activate-Product
    Click-Control 'Connection'
    $null=Find-Control 'Immich API URL'
    $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $edge=$root.Current.BoundingRectangle
    $null=[ContrastCrop]::SetCursorPos([int]($edge.Right-30),[int]($edge.Top+5))
    $hwnd=$proc.MainWindowHandle.ToInt64()
    Write-Result 'ready' @{pid=$proc.Id;hwnd=$hwnd}
    foreach($phase in @('ordinary','dark','light','restored')){
        $limit=(Get-Date).AddSeconds(100)
        while(-not (Test-Path -LiteralPath (Join-Path $dir ($phase+'.request')))){
            if(Test-Path -LiteralPath (Join-Path $dir 'cancel')){throw 'Theme supervisor cancelled'}
            if((Get-Date) -ge $limit){throw "Missing capture request for $phase"}
            Start-Sleep -Milliseconds 100
        }
        Activate-Product
        Start-Sleep -Milliseconds 1050
        if($proc.MainWindowHandle.ToInt64() -ne $hwnd -or -not [NativeEditor]::Active($proc.Id)){throw 'Editor ownership changed'}
        $items=@{}
        $items.label=Measure-Element 'Immich API URL' label $phase
        $items.tab=Measure-Element 'Connection' tab $phase
        $items.disabled=Measure-Element 'Save changes' disabled $phase
        if($items.disabled.enabled){throw 'Expected the unchanged editor to disable Save changes'}
        Write-Result $phase @{pid=$proc.Id;hwnd=$hwnd;foreground=$true;controls=$items}
    }
    Click-Control 'Quit' 'Button'
    $exit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($exit -ne 0){throw "Ordinary editor exit code $exit"}
    @{pid=$proc.Id;hwnd=$hwnd;quitExit=$exit} | ConvertTo-Json -Compress
}finally{
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    $identity.Dispose()
}
