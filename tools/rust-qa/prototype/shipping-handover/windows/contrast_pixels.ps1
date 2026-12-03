Add-Type -AssemblyName System.Drawing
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
