# Called by the checked IFWGUIJOB branch only, in the two disposable console logins.
param([Parameter(Mandatory)][hashtable]$Ready, [Parameter(Mandatory)][IO.Ports.SerialPort]$Port)
$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$owner = [Security.Principal.WindowsPrincipal]::new($identity)
$drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($PSScriptRoot))
if ($env:COMPUTERNAME -ine 'IFW-DESKTOP-QA' -or $identity.Name -ine 'IFW-DESKTOP-QA\ifw-ui' -or
    $owner.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) -or
    $identity.User.Value -cne $Ready.sid -or $Ready.session -ne [Diagnostics.Process]::GetCurrentProcess().SessionId -or
    $Ready.fs -cne 'NTFS' -or $Ready.label -cne 'IFWDesktop' -or -not $Ready.logonCleanup -or
    -not $Ready.preparationMediumAbsent -or $drive.DriveType -ne 'CDRom' -or $drive.VolumeLabel -cne 'IFWGUIJOB' -or
    $Port.PortName -cne 'COM1' -or -not $Port.IsOpen) { throw 'Expected the disposable standard console and job DVD.' }
$job = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'manifest.json') | ConvertFrom-Json
$packages = @{
    '55eead6822509b025979cf925052a50540d51928' = '1a9085e61a6e612aa52be6d1f48f4cdef9da4b6a8556ad2ea36d47b00f60573f'
    '239ac522b75e520faef213caf4c8eb60f67006d4' = '94f63bcc3bc5864d9ec65c0ff467477224023ec5e85a78f5057a50311abfd92d'
    '1e7ddbf0afe509286597cd4ccfcfa2b820c5948f' = '57bf71a3733bf67fef5973afab5f59e0e266af61a06b50687ae631a684d06f0d'
    '089b679d0bf7d2ad8dd049741880dc111fb9be71' = 'de20fa04193cb511d7c4e30c294a08efd31c1f88b09fa030a7d5637337f76940'
    '04b07ae3bc045409d0c16af98aebc5d40e0700a6' = '27d1ad636c4ad317de9d7bee60698b6125213a23f68e63ce139f63141e210eec'
    '45924d7e08441ee5e244d18eb462d8bd6001cc9c' = '36989bc5821f16969833eec5142557ede8c142214491a9e6dca62186a4faa52a'
    'f685f996f37dac4c818e0c3bd62e5eeeccef16cd' = '3d39f97cbb36924881d11b6aae93a9a288579bc8c287d45d73504be7d80beebd'
    '43976a0479b5139ecf1fe094486fcd25fff20d47' = 'c0f1c241786b24a1ed1df83612cae6e5c2ff707b228aee1516398aa20e286c37'
    'd20952e97b6760df008c3c2ed99d5b7e6c6dc17d' = '333ffb91e623265422d34946534995d482ff01358bcd032bce3f90df7fe72a07'
    '44fb4fa42b348de1486359c37bc80fbe2d0d8920' = 'c2061d4441b5baee22e7dd9db5de740e6cee529e69ed0a124e9f672bb660b6cd'
    '98cc6afe2fbe5bb306585a733a246aff424912af' = '39edbfe58b40bff2b64b00c55302cb65ac7ee8798848a81dec6010f038dde3ac'
    '0e2739813656741a71b6a1222638ae322f29e89a' = 'ecb4677287bcece579c0d60b342b2c70bc7b39be45571f5e5b98b6aa6566d83c'
    '38ed921dfec50b5d487bc96c90ce2124aba99f7a' = 'da561a299bccb96f289cc64ae6ee4fe6ff031c5014205d43a8aa90d8eb2fa72a'
    '107e3955b6c62560ca9f5c94031367e427d46303' = '0544d147eb00f8ad18a3740f72e341c71762dd4209c56388e45f7aefd39a529d'
    '20c5c34db724969e0a8f744ecb28a091fcebbca8' = 'f0da50eacb5c5160edad12a36410178f303939238a9e3863afc083394d2041be'
    'e2845a6cfe4b4f342c2170cfa41317ab2933a243' = '5e8649671de9553024eddd94b863b32f36c6787746be18af805ac26f9544cd72'
    '6860e9607a6d1a4e52ca5ead4f8699ad35b927c0' = '1dd45f9c0bf0c1ad7c5a22a214e2836c90468ee552191c8a3ee3709f00bff0fd'
    '35097ab0763ca096a4f72f31693caed26507bf6c' = 'bec73d5dcb9fbfe94b649ccc6e013b4f160e2572910a2240a35ef7db25eda13b'
    'c77a5a00379ad3899d7860458a85ad81f07f77d2' = '93571566818f82bcd888545c485675085a607e3450ea3aebc7053ad8a8641fb6'
    'af03720db80a6bea63d3183c8def3a8851b4f468' = '1bf61ddd60de03bd68c4dc9e51917e889dd453d37d91bb616116378474a8105d'
    '0caf81653c615fa148419f7e68d19b46aa8a39ba' = '018fc3ae3b3668e01b55553a065157d7dc416f565f2c3716f7a932fe328a1348'
    '07e3a7efc245916cccf2236985b6cb91d56fd93c' = 'b18bc0836512834a78d5a35eb29cf0c9218e8fcb8c8ff4de5e815f67096d609f'
    '6db1b8ece884a478711654c55f791936b1730699' = '08a3b72167a356a07083cd7f862f8a119dfdd76bd64f27dab86ec1a6b209076d'
    '56a250079d0ebbe4f2751c9714648ad801ea706e' = '0bd25c8d00eb58db765de5901c22c75f07f0e577ca781bdd97d5d9b2dd1ff0ee'
    'bcb582c189ec9a4f81e98ce75241614e716cdd5d' = 'f59827ff29f951bce0e74f66c2f27be5fd320954bd9a6b9d9e77127c84b2260f'
    'd0e8d92e854256ad7416fcade700aa41049c9293' = '46cf2230a718d278574aa541a8336fa477cf81d9b77522676f19ccd8e99fcd8b'
}
if ($job.mode -cne 'session-end' -or $job.sourceRevision -cnotin $packages.Keys -or
    $job.packageSha256 -cne $packages[$job.sourceRevision]) {
    throw 'Unexpected release pair or job.'
}
$work = 'C:\ifw-ui'
$area = Join-Path $work 'session-end'
$first = -not [IO.Directory]::Exists($area)
$report = Join-Path $work 'result-1.json'
if ([IO.File]::Exists($report) -or ((Test-Path -LiteralPath (Join-Path $work 'app')) -eq $first)) {
    throw 'Unexpected initial or resumed console state.'
}
$explorer = Get-Process -Id $Ready.explorer
$null = $explorer.Handle
$old = @(Get-Process -Name immich-folder-watch,immich-folder-watch-worker -ErrorAction SilentlyContinue)
if ($old.Count -ne 0 -or $explorer.SessionId -ne $Ready.session -or $explorer.ProcessName -ine 'explorer') {
    throw 'The console already owns a product process or has no shell.'
}
$logon = (& whoami.exe /logonid | Out-String).Trim()
if ($LASTEXITCODE -or $logon -notmatch 'S-1-5-5-\d+-\d+') { throw 'Missing interactive logon identity.' }
$hash = [Security.Cryptography.SHA256]::Create()
try { $logonId = [BitConverter]::ToString($hash.ComputeHash([Text.Encoding]::ASCII.GetBytes($Matches[0]))).Replace('-','').ToLowerInvariant() }
finally { $hash.Dispose() }
$login = @{sid=$Ready.sid; session=$Ready.session; explorer=$Ready.explorer; logonId=$logonId
           explorerStarted=$explorer.StartTime.ToUniversalTime().ToFileTimeUtc(); beforeProcesses=@()}
if ($first) {
    $Port.WriteLine('IFW-DESKTOP ATTEMPT 1')
    Copy-Item (Join-Path $PSScriptRoot 'app') -Destination $work -Recurse
} elseif (-not [IO.File]::Exists((Join-Path $area 'sign-out.json'))) {
    throw 'No open-request witness from the previous login.'
}
$env:Path = 'C:\ifw-runtime;' + $env:Path
$observer = [Diagnostics.Process]::new()
$observer.StartInfo.FileName = 'C:\ifw-runtime\python.exe'
$observer.StartInfo.Arguments = '-X utf8 -IB "'+(Join-Path $PSScriptRoot 'session_end_guest.py')+'"'
$observer.StartInfo.WorkingDirectory = $work
$observer.StartInfo.UseShellExecute = $false
$observer.StartInfo.CreateNoWindow = $true
$observer.StartInfo.RedirectStandardInput = $true
$observer.StartInfo.RedirectStandardOutput = $true
$observer.StartInfo.RedirectStandardError = $true
if (-not $observer.Start()) { throw 'Could not start the session observer.' }
$null = $observer.Handle
$errors = $observer.StandardError.ReadToEndAsync()
$observer.StandardInput.WriteLine(($login | ConvertTo-Json -Compress))
if ($first) {
    $line = $observer.StandardOutput.ReadLineAsync()
    if (-not $line.Wait(270000)) { throw 'No open upload within the observation period.' }
    if ($line.Result -cnotmatch '^HELD ([0-9a-f]{64})$' -or $observer.HasExited -or $explorer.HasExited) {
        if ($line.Result -cmatch '^FAILED [a-zA-Z0-9_]+ [a-zA-Z0-9_.,:]+$') { throw $line.Result }
        throw 'Missing live observer or acceptance.'
    }
    $held = $Matches[1]
    if ((Get-FileHash (Join-Path $area 'held.json')).Hash -ine $held) { throw 'Unexpected acceptance hash.' }
    $Port.WriteLine('IFW-DESKTOP RELOGIN '+(@{user=$Ready.user;sid=$Ready.sid;explorer=$Ready.explorer;heldSha256=$held} | ConvertTo-Json -Compress))
    # Do not force application closure. The peer must observe the still-open upload after this request.
    $request = [Diagnostics.Process]::Start('C:\Windows\System32\shutdown.exe', '/l')
    $observer.StandardInput.WriteLine($request.Id)
    $response = $observer.StandardOutput.ReadLineAsync()
    if (-not $response.Wait(10000) -or $response.Result -cne 'WITNESSED') { throw 'Missing sign-out witness.' }
    if (-not $request.WaitForExit(10000) -or $request.ExitCode -ne 0) { throw 'Windows refused sign-out.' }
    return
}
$lines = $observer.StandardOutput.ReadToEndAsync()
if (-not $observer.WaitForExit(340000)) { throw 'Recovery did not complete.' }
if ($observer.ExitCode -ne 0) {
    if ($lines.Result.Trim() -cmatch '^FAILED [a-zA-Z0-9_]+ [a-zA-Z0-9_.,:]+$') { throw $lines.Result.Trim() }
    throw 'Failed to recover the upload in the new login.'
}
$bytes = [IO.File]::ReadAllBytes($report)
if ($bytes.Length -gt 131072 -or $explorer.HasExited) { throw 'Invalid result or second shell.' }
$Port.WriteLine('IFW-DESKTOP RESULT '+[Convert]::ToBase64String($bytes))
