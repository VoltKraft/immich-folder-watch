$ErrorActionPreference = 'Stop'
function Wait-InputMethod([bool]$finished) {
    $until = (Get-Date).AddSeconds(360)
    $receipt = 'C:\ifw-runtime\product-ime-capability.json'
    while ((Get-Date) -lt $until) {
        if ([IO.File]::Exists('C:\ifw-runtime\ime-failed')) { throw 'IME servicing failed.' }
        if ([IO.File]::Exists($receipt)) {
            $record = [IO.File]::ReadAllText($receipt) | ConvertFrom-Json
            if ($finished -and $record.state -ceq 'restored' -and [IO.File]::Exists('C:\ifw-runtime\ime-finished')) { return $record }
            if (-not $finished -and $record.state -ceq 'ready') { return $record }
        }
        Start-Sleep 1
    }
    throw 'The IME servicing receipt did not arrive in time.'
}
function Restore-InputMethod {
    [IO.File]::WriteAllText('C:\ifw-ui\ime-complete','done')
    return Wait-InputMethod $true
}
# Only the console owns COM1. The opted-in RDP observer starts through Explorer.
if ((Test-Path -LiteralPath 'C:\ifw-runtime\service_rdp.ps1') -and $env:SESSIONNAME -like 'RDP-*') { return }
$port = [IO.Ports.SerialPort]::new('COM1', 115200, 'None', 8, 'One')
$port.Open()
try {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($id)
    $session = (Get-Process -Id $PID).SessionId
    if ($env:USERNAME -ine 'ifw-ui' -or $session -eq 0 -or
        $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Expected an interactive standard Windows account.'
    }
    $until = (Get-Date).AddSeconds(90)
    do {
        $shells = @(Get-Process explorer -ErrorAction SilentlyContinue | Where-Object SessionId -eq $session)
        if ($shells) { break }
        Start-Sleep 1
    } until ((Get-Date) -ge $until)
    if (-not $shells) { throw 'The standard desktop does not have an Explorer shell.' }
    $until = (Get-Date).AddSeconds(60)
    while (-not (Test-Path -LiteralPath 'C:\ifw-runtime\session-clean')) {
        if ((Get-Date) -ge $until) { throw 'One-time logon cleanup did not complete.' }
        Start-Sleep 1
    }
    $media = @([IO.DriveInfo]::GetDrives() | Where-Object { $_.DriveType -eq 'CDRom' -and $_.IsReady })
    if ('IFWGUISEED' -in $media.VolumeLabel) { throw 'Provisioning medium still visible.' }
    $volume = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'"
    $runtime = Get-Item 'C:\ifw-runtime\vcruntime140.dll'
    $ready = @{user=$env:USERNAME; sid=$id.User.Value; session=$session; administrator=$false
               explorer=$shells[0].Id; edition=(Get-CimInstance Win32_OperatingSystem).Caption
               fs=$volume.FileSystem; label=$volume.VolumeName; runtimeVersion=$runtime.VersionInfo.FileVersion
               runtimeSha256=(Get-FileHash $runtime.FullName).Hash; ntBuild=[Environment]::OSVersion.Version.Build
               preparationMediumAbsent=$true; logonCleanup=$true}
    if (Test-Path -LiteralPath 'C:\ifw-runtime\service_rdp.ps1') {
        $ready.rdpCertificateSha256 = & 'C:\ifw-runtime\service_rdp.ps1' Certificate
    }
    $port.WriteLine('IFW-DESKTOP READY ' + ($ready | ConvertTo-Json -Compress))
    $nextLogin='C:\ifw-ui\portable-next-login.json'
    $test = $media | Where-Object VolumeLabel -eq 'IFWGUIJOB'
    if (-not $test -and [IO.File]::Exists($nextLogin)) {
        $test = $media | Where-Object VolumeLabel -Match '^IFWGUIR0[234]$'
    }
    if (-not $test -and 'IFWGUIWAIT' -in $media.VolumeLabel) {
        $until = [DateTime]::UtcNow.AddMinutes(12)
        do {
            $test = [IO.DriveInfo]::GetDrives() | Where-Object { $_.DriveType -eq 'CDRom' -and $_.IsReady -and $_.VolumeLabel -eq 'IFWGUIJOB' }
            if ($test) { break }
            Start-Sleep 1
        } until ([DateTime]::UtcNow -gt $until)
    }
    if (-not $test) { throw 'The verified desktop observer DVD was not supplied.' }
    $jobs = $test.RootDirectory.FullName
    function Confirm-Disc([string]$jobs) {
        $manifest = Get-Content -Raw (Join-Path $jobs 'manifest.json') | ConvertFrom-Json
        foreach ($entry in $manifest.files.PSObject.Properties) {
            if ((Get-FileHash -LiteralPath (Join-Path $jobs $entry.Name)).Hash -ine $entry.Value) {
                throw ('Input hash mismatch: ' + $entry.Name)
            }
        }
    }
    Confirm-Disc $jobs
    $job = Get-Content -Raw (Join-Path $jobs 'manifest.json') | ConvertFrom-Json
    if ($job.mode -ceq 'session-end') {
        & (Join-Path $jobs 'session_end.ps1') -Ready $ready -Port $port
        return
    }
    if ($job.portableUpdate -and [IO.File]::Exists($nextLogin)) {
        $observeLogin=Join-Path $jobs 'tools\rust-qa\prototype\shipping-handover\windows\portable_signin.ps1'
        $checked=& $observeLogin -Pending $nextLogin -Edition $ready -CheckLaunchAliases:([bool]$job.portableUpdate.checkLaunchAliases)
        $bytes=[IO.File]::ReadAllBytes($checked)
        if ($bytes.Length -gt 131072) {throw "Portable sign-in result has $($bytes.Length) bytes; maximum is 131072."}
        if ($job.portableUpdate.checkConnectionDetails -or $job.portableUpdate.checkTrayRestart -or $job.portableUpdate.checkBuildLanguage -or $job.portableUpdate.checkRealtimeHistory -or $job.logTargetControl -or $job.portableUpdate.checkCleanupPermissions) {
            $port.WriteLine('IFW-DESKTOP LOGINPROOF ' + [Convert]::ToBase64String($bytes))
            $login = Get-Content -Raw -Encoding UTF8 -LiteralPath $checked | ConvertFrom-Json
        }
        if ($job.logTargetControl) {
            $script=Join-Path $jobs 'tools\rust-qa\prototype\shipping-handover\windows\log_target.py'
            $out='C:\ifw-ui\foreign-log-target.json'
            $diagnostic='C:\ifw-ui\foreign-log-target.err'
            $previous='C:\ifw-ui\log-target-control\immich-folder-watch-worker.exe'
            $observer=Start-Process -FilePath 'C:\ifw-runtime\python.exe' -PassThru -Wait -NoNewWindow -RedirectStandardError $diagnostic -ArgumentList @(
                '-X','utf8','-IB',('"'+$script+'"'),('"'+$login.windowsLogin.startupTarget+'"'),'--previous-worker',('"'+$previous+'"'),'--output',('"'+$out+'"'))
            if ($observer.ExitCode -eq 0) {
                $observed=[IO.File]::ReadAllBytes($out)
                if ($observed.Length -gt 65536) {throw 'Unexpected log target report size.'}
                $port.WriteLine('IFW-DESKTOP LOGTARGET '+[Convert]::ToBase64String($observed))
            } else {
                $message=[IO.File]::ReadAllText($diagnostic)
                $message=$message.Substring([Math]::Max(0,$message.Length-3500))
                $port.WriteLine('IFW-DESKTOP LOGTARGETFAILURE '+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($message)))
            }
        }
        if ($job.portableUpdate.checkConnectionDetails) {
            $script = Join-Path $jobs 'tools\rust-qa\prototype\shipping-handover\windows\connection_history_ui.py'
            $out = 'C:\ifw-ui\portable-connection-details.json'
            & 'C:\ifw-runtime\python.exe' -X utf8 -IB $script $login.windowsLogin.startupTarget --output $out --connection-details
            if ($LASTEXITCODE) {throw 'The connection diagnostics observer failed after the verified sign-in.'}
            $observed = [IO.File]::ReadAllBytes($out)
            if ($observed.Length -gt 131072) {throw 'Unexpected connection diagnostics result size.'}
            $port.WriteLine('IFW-DESKTOP CONNECTIONDETAILS ' + [Convert]::ToBase64String($observed))
        }
        if ($job.portableUpdate.checkCleanupPermissions) {
            # Keep the original sign-in result deliverable even if this independent observation fails.
            $script=Join-Path $jobs 'tools\rust-qa\prototype\shipping-handover\windows\permission_report.py'
            $out='C:\ifw-ui\cleanup-permissions.json'
            $diagnostic='C:\ifw-ui\cleanup-permissions.err'
            $observer=$null
            try {
                $observer=Start-Process -FilePath 'C:\ifw-runtime\python.exe' -PassThru -NoNewWindow -RedirectStandardError $diagnostic -ArgumentList @(
                    '-X','utf8','-IB',('"'+$script+'"'),('"'+$login.windowsLogin.startupTarget+'"'),'--output',('"'+$out+'"'))
                $null=$observer.Handle
                if (-not $observer.WaitForExit(900000)) {
                    $observer.Kill()
                    throw 'The permission observer did not finish in 15 minutes.'
                }
                if ($observer.ExitCode -ne 0) { throw ('Permission observer failed. '+[IO.File]::ReadAllText($diagnostic)) }
                $observed=[IO.File]::ReadAllBytes($out)
                if ($observed.Length -gt 131072) {throw 'Unexpected permission report size.'}
                $port.WriteLine('IFW-DESKTOP CLEANUPPERMISSIONS '+[Convert]::ToBase64String($observed))
            } catch {
                $message=$_.Exception.Message
                $message=$message.Substring([Math]::Max(0,$message.Length-3500))
                $port.WriteLine('IFW-DESKTOP CLEANUPFAILURE '+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($message)))
            } finally { if ($observer) { $observer.Dispose() } }
        }
        if ($job.portableUpdate.checkBuildLanguage) {
            $script=Join-Path $jobs 'tools\rust-qa\prototype\shipping-handover\windows\build_language.py'
            $out='C:\ifw-ui\build-language.json'
            $diagnostic='C:\ifw-ui\build-language.err'
            $observer=Start-Process -FilePath 'C:\ifw-runtime\python.exe' -PassThru -Wait -NoNewWindow -RedirectStandardError $diagnostic -ArgumentList @(
                '-X','utf8','-IB',('"'+$script+'"'),('"'+$login.windowsLogin.startupTarget+'"'),$job.sourceRevision,('"'+$out+'"'))
            if ($observer.ExitCode -eq 0) {
                $observed=[IO.File]::ReadAllBytes($out)
                if ($observed.Length -gt 131072) {throw 'Unexpected build and language report size.'}
                $port.WriteLine('IFW-DESKTOP BUILDLANGUAGE '+[Convert]::ToBase64String($observed))
            } else {
                $message=[IO.File]::ReadAllText($diagnostic)
                $message=$message.Substring([Math]::Max(0,$message.Length-3500))
                $port.WriteLine('IFW-DESKTOP LANGUAGEFAILURE '+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($message)))
            }
        }
        if ($job.portableUpdate.checkTrayRestart) {
            $script=Join-Path $jobs 'tools\rust-qa\prototype\shipping-handover\windows\tray_restart.py'
            $out='C:\ifw-ui\portable-tray-restart.json'
            $diagnostic='C:\ifw-ui\portable-tray-restart.err'
            $observer=Start-Process -FilePath 'C:\ifw-runtime\python.exe' -PassThru -Wait -NoNewWindow -RedirectStandardError $diagnostic -ArgumentList @(
                '-X','utf8','-IB',('"'+$script+'"'),('"'+$login.windowsLogin.startupTarget+'"'),'--output',('"'+$out+'"'))
            if ($observer.ExitCode -eq 0) {
                $tray=[IO.File]::ReadAllBytes($out)
                if ($tray.Length -gt 131072) {throw 'Unexpected tray observation size.'}
                $port.WriteLine('IFW-DESKTOP TRAYRESTART '+[Convert]::ToBase64String($tray))
            } else {
                $message=[IO.File]::ReadAllText($diagnostic)
                $message=$message.Substring([Math]::Max(0,$message.Length-3500))
                $port.WriteLine('IFW-DESKTOP TRAYFAILURE '+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($message)))
            }
        }
        $port.WriteLine('IFW-DESKTOP RESULT ' + [Convert]::ToBase64String($bytes))
        return
    }
    if (-not ($job.runtimeControl -or $job.portableUpdate -or $job.mode -in 'prototype-msi','installed-cutover')) { $env:Path = 'C:\ifw-runtime;' + $env:Path }
    $entry = switch ($job.mode) {
        'connection-history' { 'connection_history_ui.py' }
        'connection-details' { 'connection_history_ui.py' }
        'log-target' { 'log_target.py' }
        'cleanup-permissions' { 'permission_report.py' }
        'tray-restart' { 'tray_restart.py' }
        'screen-reader' { 'screen_reader.py' }
        'product-display' { 'product_display.py' }
        'clock-notifications' { 'clock_notifications.py' }
        'album-names' { 'album_names.py' }
        'device-recovery' { 'device_recovery.py' }
        'no-tray' { 'no_tray.py' }
        'ntfs-unchanged' { 'ntfs_unchanged.py' }
        'pipe-loss' { 'pipe_loss.py' }
        'product-ime' { 'product_ime.py' }
        'build-language' { 'build_language.py' }
        'real-immich' { 'real_immich_guest.py' }
        'paired-desktops' { 'real_immich_guest.py' }
        'real-immich-https' { 'real_immich_guest.py' }
        'real-immich-video' { 'video_guest.py' }
        'three-folders' { 'three_folders.py' }
        'album-selection' { 'album_selection.py' }
        'upload-new-in-place' { 'upload_new_in_place.py' }
        'ntfs-unlink' { 'ntfs_unlink.py' }
        'smb-loopback' { 'smb_loopback.py' }
        'product-budget' { 'product_budget\observer.py' }
        'offline-membership' { 'offline_membership.py' }
        'offline-connection' { 'offline_connection_ui.py' }
        'membership-interruption' { 'membership_interruption.py' }
        'installed-cutover' { 'cutover_user.py' }
        'prototype-msi' { 'prototype_msi_user.py' }
        'desktop-consumer' { 'windows_trial.py' }
        'guided-handover' { 'fresh_guided.py' }
        'guided-return' { 'fresh_guided.py' }
        'guided-repeat' { 'fresh_guided.py' }
        default { throw 'Unknown desktop trial.' }
    }
    $work = 'C:\ifw-ui'
    if ($job.mode -ceq 'installed-cutover') {
        $applicationDirectory = Join-Path $env:ProgramW6432 'Immich Folder Watch Rust Successor'
    } elseif ($job.mode -ceq 'prototype-msi') {
        $applicationDirectory = Join-Path $env:ProgramW6432 'Immich Folder Watch Rust Prototype'
    } else {
        Copy-Item (Join-Path $jobs 'app') -Destination $work -Recurse
        $applicationDirectory = Join-Path $work 'app'
    }
    if ($job.portableUpdate -and $job.consumerSha256) {
        Copy-Item (Join-Path $jobs 'job-notebook.exe') -Destination $work
    }
    if ($job.runtimeControl -or $job.portableUpdate) {
        if (-not $job.runtimeControl.systemUcrt) {
            Copy-Item (Join-Path $jobs 'runtime-control') -Destination $work -Recurse
        }
        $applicationDirectory = Join-Path $work 'Portable application'
        if ($job.portableUpdate) {
            # Keep the script readable by Windows PowerShell's legacy code page.
            $applicationDirectory = Join-Path $work ('Portable Gr' + [char]0x00F6 + [char]0x00DF + 'e 50%=Fotos')
        }
        Move-Item -LiteralPath (Join-Path $work 'app') -Destination $applicationDirectory
    }
    if ($job.albumControl) {
        Copy-Item (Join-Path $jobs 'album-control') -Destination $work -Recurse
    }
    if ($job.syncInventoryControl) {
        Copy-Item (Join-Path $jobs 'sync-inventory-control') -Destination $work -Recurse
    }
    if ($job.membershipControl) {
        Copy-Item (Join-Path $jobs 'membership-control') -Destination $work -Recurse
    }
    if ($job.rollbackControl) {
        Copy-Item (Join-Path $jobs 'rollback-control') -Destination $work -Recurse
    }
    if ($job.firstStartControl) {
        Copy-Item (Join-Path $jobs 'first-start-control') -Destination $work -Recurse
    }
    if ($job.batchControl) {
        Copy-Item (Join-Path $jobs 'batch-control') -Destination $work -Recurse
    }
    if ($job.connectionControl) {
        Copy-Item (Join-Path $jobs 'connection-control') -Destination $work -Recurse
    }
    if ($job.logTargetControl) {
        Copy-Item (Join-Path $jobs 'log-target-control') -Destination $work -Recurse
    }
    if ($job.hotJournalControl) {
        Copy-Item (Join-Path $jobs 'hot-journal-control') -Destination $work -Recurse
    }
    $comparison = $job.albumControl -or $job.syncInventoryControl
    Set-Location $work
    if ($job.mode -ceq 'product-ime') {
        $imeStarted = $true
        $null = Wait-InputMethod $false
    }
    foreach ($attempt in 1..4) {
        $port.WriteLine('IFW-DESKTOP ATTEMPT ' + $attempt)
        $script = Join-Path $jobs ('tools\rust-qa\prototype\shipping-handover\windows\' + $entry)
        if ($job.mode -ceq 'desktop-consumer') { $script = Join-Path $jobs ('tools\rust-qa\desktop-consumer\' + $entry) }
        if ($job.mode -cin 'clock-notifications','album-names','device-recovery','no-tray','ntfs-unchanged','pipe-loss') { $script = Join-Path $jobs $entry }
        if ($job.mode -in 'offline-membership','membership-interruption','offline-connection','prototype-msi','installed-cutover','upload-new-in-place','ntfs-unlink','smb-loopback','product-budget','product-ime','product-display') { $script = Join-Path $jobs $entry }
        if ($comparison) { $script = Join-Path $jobs 'guided_with_albums.py' }
        if ($job.mode -ceq 'guided-handover' -and $job.membershipControl) {
            $script = Join-Path $jobs 'guided_with_membership.py'
        }
        $output = Join-Path $work ('result-' + $attempt + '.json')
        $native = [Diagnostics.ProcessStartInfo]::new()
        $native.FileName = 'C:\ifw-runtime\python.exe'
        $native.Arguments = '-X utf8 -IB "'+$script+'" "'+(Join-Path $applicationDirectory 'immich-folder-watch.exe')+'" --output "'+$output+'"'
        if ($job.mode -ceq 'connection-details') { $native.Arguments += ' --connection-details' }
        if ($job.logTargetControl -and $job.mode -ceq 'log-target') { $native.Arguments += ' --previous-worker "C:\ifw-ui\log-target-control\immich-folder-watch-worker.exe"' }
        if ($job.mode -ceq 'tray-restart' -and $job.consumerSha256) { $native.Arguments += ' --consumer' }
        $native.WorkingDirectory = $work
        $native.UseShellExecute = $false
        $native.RedirectStandardOutput = $true
        $native.RedirectStandardError = $true
        $process = [Diagnostics.Process]::Start($native)
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        $timeout = if ($job.mode -ceq 'ntfs-unlink' -and $job.unlinkWorkspace.albumHistoryInputs) { 55 * 60 * 1000 }
                   elseif ($job.mode -in 'prototype-msi','installed-cutover','ntfs-unlink') { 1500000 }
                   elseif ($job.mode -ceq 'product-budget') { 200 * 60 * 1000 }
                   elseif ($job.mode -cin 'clock-notifications','album-names','device-recovery','no-tray','ntfs-unchanged','pipe-loss') { 30 * 60 * 1000 }
                   elseif ($job.mode -eq 'smb-loopback') { 1200000 }
                   elseif ($job.mode -ceq 'screen-reader') { 900000 }
                   elseif ($job.syncInventoryControl) { 3300000 }
                   elseif ($job.mode -in 'real-immich','paired-desktops','real-immich-https','real-immich-video','guided-handover','guided-return','guided-repeat','three-folders','album-selection','cleanup-permissions','offline-membership','membership-interruption','offline-connection','upload-new-in-place') { 900000 }
                   else { 360000 }
        if (-not $process.WaitForExit($timeout)) { throw 'The Windows UI observer timed out.' }
        if ($job.checkUploadNewReplacement -and $attempt -eq 1) {
            $report = Join-Path $work 'ntfs-upload-new.json'
            try {
                $diagnostic = Join-Path $work 'ntfs-upload-new.err'
                $probe = Start-Process -FilePath 'C:\ifw-runtime\python.exe' -PassThru -NoNewWindow -RedirectStandardError $diagnostic -ArgumentList @(
                    '-X','utf8','-IB',('"'+(Join-Path $jobs 'ntfs_upload_new.py')+'"'),'--output',('"'+$report+'"'))
                if (-not $probe.WaitForExit(240000)) { $probe.Kill(); throw 'The NTFS uploadNew comparison timed out.' }
                if ($probe.ExitCode) { throw ([IO.File]::ReadAllText($diagnostic)) }
                $payload = [IO.File]::ReadAllBytes($report)
                if ($payload.Length -gt 32768) { throw 'Unexpected NTFS comparison length.' }
                $port.WriteLine('IFW-DESKTOP NTFS-UPLOAD-NEW '+[Convert]::ToBase64String($payload))
            } catch {
                $message = $_.Exception.Message
                $message = $message.Substring([Math]::Max(0,$message.Length-3500))
                $port.WriteLine('IFW-DESKTOP NTFS-UPLOAD-FAILURE '+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($message)))
            }
        }
        if ($job.mode -ceq 'guided-handover' -and $job.membershipControl) {
            $trace = Join-Path $work 'membership-in-progress.trace.json'
            if ([IO.File]::Exists($trace)) {
                $traceBytes = [IO.File]::ReadAllBytes($trace)
                if ($traceBytes.Length -gt 131072) { throw 'Unexpected membership diagnostic length.' }
                $port.WriteLine('IFW-DESKTOP MEMBERSHIP-TRACE '+$attempt+' '+[Convert]::ToBase64String($traceBytes))
            }
        }
        if ($process.ExitCode) {
            if ($job.hotJournalControl) {
                foreach ($phase in @('gui','replay')) {
                    $prefix = Join-Path $work ('hot-' + $phase + '-completed.json')
                    if ([IO.File]::Exists($prefix)) {
                        $bytes = [IO.File]::ReadAllBytes($prefix)
                        if ($bytes.Length -gt 131072) { throw 'Unexpected hot-journal phase result size.' }
                        $port.WriteLine('IFW-DESKTOP HOT-' + $phase.ToUpperInvariant() + ' ' + [Convert]::ToBase64String($bytes))
                    }
                }
            }
            $guided = Join-Path $work 'guided-completed.json'
            if (($comparison -or ($job.mode -ceq 'guided-handover' -and $job.membershipControl)) -and [IO.File]::Exists($guided)) {
                $finished = [IO.File]::ReadAllBytes($guided)
                if ($finished.Length -gt 131072) { throw 'Unexpected completed desktop result size.' }
                $port.WriteLine('IFW-DESKTOP GUIDED ' + [Convert]::ToBase64String($finished))
            }
            $errorText = $stderr.GetAwaiter().GetResult()
            $message = $errorText.Substring([Math]::Max(0,$errorText.Length-3500))
            if ($job.wpfRdpGuard -or $attempt -eq 4 -or $job.mode -in 'upload-new-in-place','ntfs-unlink','smb-loopback','product-budget','screen-reader','product-ime','product-display','clock-notifications','album-names','device-recovery','no-tray','ntfs-unchanged','pipe-loss') { throw ('Observer exit ' + $process.ExitCode + ' ' + $message) }
            $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($message))
            $port.WriteLine('IFW-DESKTOP OBSERVER64 ' + $attempt + ' ' + $encoded)
            $expectedLabel = 'IFWGUIR0' + ($attempt+1)
            $until = (Get-Date).AddSeconds(240)
            do {
                $disc = [IO.DriveInfo]::GetDrives() | Where-Object { $_.DriveType -eq 'CDRom' -and $_.IsReady -and $_.VolumeLabel -eq $expectedLabel }
                if ($disc) { break }
                Start-Sleep 2
            } until ((Get-Date) -ge $until)
            if (-not $disc) { throw ('No corrected observer was supplied after attempt ' + $attempt) }
            $jobs = $disc.RootDirectory.FullName
            Confirm-Disc $jobs
            $retry = Get-Content -Raw (Join-Path $jobs 'manifest.json') | ConvertFrom-Json
            if ($retry.mode -cne $job.mode -or $retry.sourceRevision -cne $job.sourceRevision -or
                $retry.packageSha256 -cne $job.packageSha256) { throw 'Retry medium changed scenario or package.' }
            if ($retry.syncInventoryControl.nonce -cne $job.syncInventoryControl.nonce) {
                throw 'Retry medium changed the inventory job.'
            }
            if ($retry.membershipControl.nonce -cne $job.membershipControl.nonce) {
                throw 'Retry medium changed the offline membership job.'
            }
            continue
        }
        break
    }
    if ($job.portableUpdate.checkRealtimeHistory) {
        try {
            $script = Join-Path $jobs 'tools\rust-qa\prototype\realtime_history_pair.py'
            $previous = Join-Path $work 'runtime-control\immich-folder-watch-worker.exe'
            $current = Join-Path $applicationDirectory 'immich-folder-watch-worker.exe'
            $out = Join-Path $work 'realtime-history.json'
            $diagnostic = Join-Path $work 'realtime-history.err'
            $observer = Start-Process -FilePath 'C:\ifw-runtime\python.exe' -PassThru -NoNewWindow -RedirectStandardError $diagnostic -ArgumentList @(
                '-X','utf8','-IB',('"'+$script+'"'),('"'+$previous+'"'),('"'+$current+'"'),'--output',('"'+$out+'"'))
            $null=$observer.Handle
            if (-not $observer.WaitForExit(120000)) {
                $observer.Kill()
                throw 'The worker log comparison did not finish in two minutes.'
            }
            if ($observer.ExitCode) { throw ([IO.File]::ReadAllText($diagnostic)) }
            $data = [IO.File]::ReadAllBytes($out)
            if ($data.Length -gt 32768) {throw 'Unexpected packaged worker report size.'}
            $port.WriteLine('IFW-DESKTOP REALTIMEHISTORY '+[Convert]::ToBase64String($data))
        } catch {
            $errorText=$_.Exception.Message
            $errorText=$errorText.Substring([Math]::Max(0,$errorText.Length-3500))
            $port.WriteLine('IFW-DESKTOP REALTIMEFAILURE '+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($errorText)))
        }
    }
    if ($job.portableUpdate) {
        $loginId=(& whoami.exe /logonid | Out-String).Trim()
        $pending=@{report=$output;logonId=$loginId;explorer=$ready.explorer;sid=$ready.sid}
        [IO.File]::WriteAllText($nextLogin,($pending | ConvertTo-Json -Compress))
        $port.WriteLine('IFW-DESKTOP RELOGIN '+(@{user=$ready.user;sid=$ready.sid;explorer=$ready.explorer} | ConvertTo-Json -Compress))
        & shutdown.exe /l
        if($LASTEXITCODE){throw 'Windows refused the standard user sign-out.'}
        return
    }
    $bytes = [IO.File]::ReadAllBytes($output)
    if ($imeStarted) {
        $restored = Restore-InputMethod
        $imeStarted = $false
        $report = [Text.Encoding]::UTF8.GetString($bytes) | ConvertFrom-Json
        $report | Add-Member -NotePropertyName capabilityRestored -NotePropertyValue $restored
        $bytes = [Text.Encoding]::UTF8.GetBytes(($report | ConvertTo-Json -Depth 20 -Compress))
    }
    if ($job.mode -in 'guided-handover','guided-return','guided-repeat') {
        $stages = @('install','remove','reinstall')
        if ($job.mode -ceq 'guided-repeat') { $stages += 'remove-again' }
        foreach ($stage in $stages) {
            $receipt = [IO.File]::ReadAllText(('C:\ifw-runtime\msi-'+$stage+'.json'))
            $port.WriteLine('IFW-DESKTOP MSI '+$receipt)
        }
    }
    # Keep every recorded response and all six inventory ledgers in the budget trial.
    $resultLimit = if ($job.mode -ceq 'product-budget') { 2MB }
                   elseif ($job.mode -ceq 'ntfs-unlink' -and $job.unlinkWorkspace.replacementSha256) { 256KB }
                   else { 131072 }
    if ($bytes.Length -gt $resultLimit) { throw 'Unexpected UI result size.' }
    if ($job.albumControl) {
        $albumBytes = [IO.File]::ReadAllBytes([IO.Path]::ChangeExtension($output, 'albums.json'))
        if ($albumBytes.Length -gt 131072) { throw 'Unexpected album result size.' }
        $port.WriteLine('IFW-DESKTOP ALBUMS ' + [Convert]::ToBase64String($albumBytes))
    }
    if ($job.syncInventoryControl) {
        $inventory = [IO.File]::ReadAllBytes([IO.Path]::ChangeExtension($output, 'inventory.json'))
        if ($inventory.Length -gt 131072) { throw 'Unexpected inventory result size.' }
        $port.WriteLine('IFW-DESKTOP INVENTORY ' + [Convert]::ToBase64String($inventory))
    }
    if ($job.mode -ceq 'guided-handover' -and $job.membershipControl) {
        $membership = [IO.File]::ReadAllBytes([IO.Path]::ChangeExtension($output, 'membership.json'))
        if ($membership.Length -gt 131072) { throw 'Unexpected membership result size.' }
        $guiDigest = (Get-FileHash -LiteralPath $output -Algorithm SHA256).Hash.ToLowerInvariant()
        $port.WriteLine('IFW-DESKTOP MEMBERSHIP ' + $guiDigest + ' ' + [Convert]::ToBase64String($membership))
    }
    $port.WriteLine('IFW-DESKTOP RESULT ' + [Convert]::ToBase64String($bytes))
} catch {
    $details = [Text.Encoding]::UTF8.GetBytes($_.Exception.Message)
    if ($imeStarted) {
        try { $null = Restore-InputMethod }
        catch { $details = [Text.Encoding]::UTF8.GetBytes('IME observer failed and restoration was not confirmed.') }
    }
    $port.WriteLine('IFW-DESKTOP ERROR64 ' + [Convert]::ToBase64String($details))
    throw
} finally { $port.Close() }
