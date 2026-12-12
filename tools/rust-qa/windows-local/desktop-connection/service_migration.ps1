param([ValidateSet('identity','service','signature','profile','source-acl')][string]$Action,[string]$Target)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
if ($env:COMPUTERNAME -ine 'IFW-DESKTOP-QA') { throw 'Expected the disposable guest.' }
$id=[Security.Principal.WindowsIdentity]::GetCurrent()
if ($Action -eq 'service') {
    $s=Get-CimInstance Win32_Service -Filter "Name='ImmichFolderWatch'"
    if ($s) { @{name=$s.Name;mode=$s.StartMode;state=$s.State;account=$s.StartName;image=$s.PathName;pid=$s.ProcessId} | ConvertTo-Json -Compress } else { 'null' }
} elseif ($Action -eq 'signature') {
    $s=Get-AuthenticodeSignature -LiteralPath $Target
    @{status=$s.Status.ToString();subject=if ($s.SignerCertificate) {$s.SignerCertificate.Subject};thumbprint=if ($s.SignerCertificate) {$s.SignerCertificate.Thumbprint}} | ConvertTo-Json -Compress
} elseif ($Action -eq 'source-acl') {
    $folder=Join-Path $env:ProgramData 'Immich Folder Watch'
    $items=@(foreach ($path in @([IO.Path]::GetPathRoot($folder),$env:ProgramData,$folder,(Join-Path $folder 'config.yaml'))) {
        $acl=Get-Acl -LiteralPath $path
        @{path=$path;ownerSid=$acl.GetOwner([Security.Principal.SecurityIdentifier]).Value;sddl=$acl.Sddl}
    })
    ConvertTo-Json -InputObject $items -Compress
} elseif ($Action -eq 'identity') {
    $s=(Get-Process -Id $PID).SessionId
    $shell=@(Get-Process explorer -ErrorAction SilentlyContinue | Where-Object SessionId -eq $s)
    @{sid=$id.User.Value;name=$id.Name;session=$s;explorer=if ($shell.Count -eq 1){$shell[0].Id};admin=([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)} | ConvertTo-Json -Compress
} else {
    $local=[Environment]::GetFolderPath('LocalApplicationData')
    $startup=[Environment]::GetFolderPath('Startup')
    $localPath=[Environment]::GetFolderPath('LocalApplicationData','DoNotVerify')
    $startupPath=[Environment]::GetFolderPath('Startup','DoNotVerify')
    if (-not $localPath) { $localPath=Join-Path $env:USERPROFILE 'AppData\Local' }
    if (-not $startupPath) { $startupPath=Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Startup' }
    $cfg=Join-Path $localPath 'Immich Folder Watch\config.yaml'
    $link=Join-Path $startupPath 'Immich Folder Watch.lnk'
    $v=@{sid=$id.User.Value;config=$cfg;startup=$link;reportedLocalAppData=$local;reportedStartup=$startup;target=$null;arguments=$null;workingDirectory=$null}
    if ([IO.File]::Exists($link)) { $shortcut=(New-Object -ComObject WScript.Shell).CreateShortcut($link);$v.target=$shortcut.TargetPath;$v.arguments=$shortcut.Arguments;$v.workingDirectory=$shortcut.WorkingDirectory }
    $v | ConvertTo-Json -Compress
}
