function Receive-LibraryOriginals([string]$root,[string]$album){
    $incoming=@((Join-Path $root 'remote-root.png'),(Join-Path (Join-Path $root $album) 'remote-album.png'))
    $end=(Get-Date).AddSeconds(50)
    foreach($path in $incoming){
        while(-not [IO.File]::Exists($path)){
            if($proc.HasExited -or (Get-Date) -ge $end){throw "Missing expected library download: $path"}
            Start-Sleep -Milliseconds 120
        }
    }
    $digests=@($incoming | ForEach-Object {(Get-FileHash -Algorithm SHA256 -LiteralPath $_).Hash})
    if($digests[0] -eq $digests[1]){throw 'The two independent originals must differ'}
    return $digests
}

function Add-LibraryOriginals([string]$root,[string]$album){
    $disc=Split-Path $env:IFW_TRIAL_SAMPLE -Parent
    [IO.File]::Copy((Join-Path $disc 'local-root.png'),(Join-Path $root 'local-root.png'),$false)
    [IO.File]::Copy((Join-Path $disc 'local-album.png'),(Join-Path (Join-Path $root $album) 'local-album.png'),$false)
}

function Wait-LibraryReconciliation {
    $line=Wait-Label $proc @('4 unchanged')
    foreach($expected in @('0 uploaded','0 downloaded','0 pending','0 failed')){
        if(-not $line.Current.Name.Contains($expected)){throw "Unexpected library inventory: $($line.Current.Name)"}
    }
    return $line
}
