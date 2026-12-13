# Called by service_rdp.ps1 only on the opt-in guest's second, standard Explorer desktop.
param([Parameter(Mandatory)][Collections.IDictionary]$Identity)
$ErrorActionPreference='Stop'
$runtime='C:\ifw-runtime'
$work='C:\ifw-ui'
if ($PSScriptRoot -ine $runtime -or $env:COMPUTERNAME -ine 'IFW-DESKTOP-QA' -or
    $env:USERNAME -ine 'ifw-ui' -or $Identity.admin -ne $false -or $Identity.protocol -ne 2 -or
    $Identity.session -ne (Get-Process -Id $PID).SessionId -or $Identity.state -ne 0){
    throw 'Expected the disposable standard RDP session.'
}
$request=Join-Path $work 'display-request.json'
$response=Join-Path $work 'display-response.json'
$until=[DateTime]::UtcNow.AddSeconds(150)
while(-not [IO.File]::Exists($request)){
    if([DateTime]::UtcNow -gt $until){throw 'Missing display request from the console'}
    Start-Sleep -Milliseconds 150
}
$asked=[IO.File]::ReadAllText($request) | ConvertFrom-Json
if($asked.nonce -cnotmatch '^[a-f0-9]{32}$' -or $asked.console -eq $Identity.session){throw 'Invalid display request'}
$phase='observer medium'
try {
    $jobs=@([IO.DriveInfo]::GetDrives() | Where-Object {
        $_.DriveType -eq 'CDRom' -and $_.IsReady -and $_.VolumeLabel -ceq 'IFWGUIJOB'
    })
    if ($jobs.Count -ne 1){throw 'Expected one observer DVD'}
    $dvd=$jobs[0].RootDirectory.FullName
    $job=Get-Content -Raw (Join-Path $dvd 'manifest.json') | ConvertFrom-Json
    $pin=Get-Content -Raw (Join-Path $runtime 'service-rdp-package.json') | ConvertFrom-Json
    if ($job.mode -cne 'product-display' -or $job.sourceRevision -cne $pin.revision -or
        $job.packageExecutables.'immich-folder-watch.exe' -cne $pin.sha256){throw 'Unexpected display job'}
    foreach($entry in $job.files.PSObject.Properties){
        if ((Get-FileHash -LiteralPath (Join-Path $dvd $entry.Name)).Hash -ine $entry.Value){throw 'Media mismatch'}
    }
    $phase='remote product window'
    $env:Path=$runtime+';'+$env:Path
    $env:IFW_DISPLAY_IDENTITY=$Identity | ConvertTo-Json -Compress
    $env:IFW_DISPLAY_CONSOLE=[string]$asked.console
    $raw=& 'C:\ifw-runtime\python.exe' -X utf8 -IB (Join-Path $dvd 'product_display.py') 'C:\ifw-ui\app\immich-folder-watch.exe' --remote
    if ($LASTEXITCODE -ne 0){throw 'Display observer failed'}
    $remote=$raw | ConvertFrom-Json
    if($remote.error){$phase=$remote.error;throw 'Display measurement failed'}
    $answer=@{nonce=$asked.nonce;remote=$remote}
}catch{
    $answer=@{nonce=$asked.nonce;error=($phase+' line '+$_.InvocationInfo.ScriptLineNumber)}
}
[IO.File]::WriteAllText($response+'.partial',($answer | ConvertTo-Json -Depth 10 -Compress))
[IO.File]::Move($response+'.partial',$response)
