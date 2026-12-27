# First interactive Administrator logon. Only the standard account runs the editor.
$ErrorActionPreference = 'Stop'
$port = [IO.Ports.SerialPort]::new('COM1', 115200, 'None', 8, 'One')
$port.Open()
try {
    $port.WriteLine('IFW-DESKTOP PROVISION')
    $runtime = 'C:\ifw-runtime'
    $work = 'C:\ifw-ui'
    New-Item $runtime,$work -ItemType Directory | Out-Null
    $handover = Test-Path -LiteralPath (Join-Path $PSScriptRoot 'shipping_msi.ps1')
    & icacls.exe $runtime /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-32-545:(OI)(CI)RX' | Out-Null
    if ($LASTEXITCODE) { throw 'Cannot protect the provisioning runtime.' }
    $python = Join-Path $PSScriptRoot 'python.zip'
    if ((Get-FileHash $python).Hash -ine '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38') {
        throw 'Unexpected embedded Python archive.'
    }
    Expand-Archive -LiteralPath $python -DestinationPath $runtime
    Copy-Item (Join-Path $PSScriptRoot 'session.ps1') $runtime
    Copy-Item (Join-Path $PSScriptRoot 'finish.ps1') $runtime
    Copy-Item (Join-Path $PSScriptRoot 'clear-logon.ps1') $runtime
    $user = Get-LocalUser -Name 'ifw-ui'
    $admins = Get-LocalGroupMember -SID ([Security.Principal.SecurityIdentifier]'S-1-5-32-544')
    if ($user.SID.Value -in $admins.SID.Value) { throw 'The test account has administrator rights.' }
    & icacls.exe $work /grant ('*' + $user.SID.Value + ':(OI)(CI)M') | Out-Null
    if ($LASTEXITCODE) { throw 'Cannot grant write access to the private QA directory.' }
    if (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'service_rdp.ps1')) {
        Copy-Item (Join-Path $PSScriptRoot 'service_rdp.ps1') $runtime
        $wpfRdp = Test-Path -LiteralPath (Join-Path $PSScriptRoot 'wpf_rdp.py')
        if ($wpfRdp) {
            if (-not $handover) { throw 'Expected the shipping installer for the WPF session trial.' }
            foreach ($script in 'wpf_rdp.py','service_rdp_workers.py') {
                Copy-Item -LiteralPath (Join-Path $PSScriptRoot $script) -Destination $runtime
            }
        }
        if (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'product_display_peer.ps1')) {
            Copy-Item (Join-Path $PSScriptRoot 'product_display_peer.ps1') $runtime
        }
        Copy-Item (Join-Path $PSScriptRoot 'service-rdp-package.json') $runtime
        & (Join-Path $runtime 'service_rdp.ps1') Setup
    }
    $volumeSpec = Join-Path $PSScriptRoot 'hot-space.json'
    if ([IO.File]::Exists($volumeSpec)) {
        $binding = Get-Content -Raw -LiteralPath $volumeSpec | ConvertFrom-Json
        $disks = @([IO.DriveInfo]::GetDrives() | Where-Object {
            $_.IsReady -and $_.DriveType -in @('Removable','Fixed') -and $_.RootDirectory.Name.TrimEnd('\') -ine $env:SystemDrive -and
            $_.DriveFormat -ceq 'NTFS' -and $_.VolumeLabel -ceq 'IFWHOTSPACE' -and
            $_.TotalSize -ge 28MB -and $_.TotalSize -le 32MB -and
            [IO.File]::ReadAllText((Join-Path $_.RootDirectory.FullName 'IFW-HOT.ID')) -ceq $binding.nonce
        })
        if ($disks.Count -ne 1 -or $binding.imageBytes -ne 32MB) { throw 'Missing private 32 MiB NTFS test disk.' }
        $test = Join-Path $disks[0].RootDirectory.FullName 'IFW-HOT-TESTS'
        New-Item -Path $test -ItemType Directory | Out-Null
        & icacls.exe $test /grant:r ('*' + $user.SID.Value + ':(OI)(CI)M') | Out-Null
        if ($LASTEXITCODE) { throw 'Cannot prepare the private NTFS test directory.' }
    }
    $principal = New-ScheduledTaskPrincipal -UserId ($env:COMPUTERNAME+'\ifw-ui') -LogonType Interactive -RunLevel Limited
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoLogo -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File C:\ifw-runtime\session.ps1'
    $logon = New-ScheduledTaskTrigger -AtLogon -User ($env:COMPUTERNAME+'\ifw-ui')
    Register-ScheduledTask -TaskName IFWDesktopQA -Action $action -Trigger $logon -Principal $principal | Out-Null
    $system = New-ScheduledTaskPrincipal -UserId 'S-1-5-18' -LogonType ServiceAccount
    if ([IO.File]::Exists((Join-Path $PSScriptRoot 'ime_servicing.ps1'))) {
        if ($handover -or @(Get-NetAdapter).Count) { throw 'Expected an offline IME test guest.' }
        foreach ($script in 'ime_servicing.ps1','product_ime_capability.ps1') {
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot $script) -Destination $runtime
        }
        $ime = New-ScheduledTaskAction -Execute 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe' -Argument '-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File C:\ifw-runtime\ime_servicing.ps1'
        $limits = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 25)
        Register-ScheduledTask -TaskName IFWProductIME -Action $ime -Trigger $logon -Principal $system -Settings $limits | Out-Null
    }
    if ([IO.File]::Exists((Join-Path $PSScriptRoot 'smb-loopback'))) {
        $jobs = @([IO.DriveInfo]::GetDrives() | Where-Object {
            $_.DriveType -eq 'CDRom' -and $_.IsReady -and $_.VolumeLabel -ceq 'IFWGUIJOB'
        })
        if ($jobs.Count -ne 1 -or $handover -or @(Get-NetAdapter).Count) { throw 'Expected an offline SMB test guest.' }
        $jobRoot = $jobs[0].RootDirectory.FullName
        $job = Get-Content -Raw -LiteralPath (Join-Path $jobRoot 'manifest.json') | ConvertFrom-Json
        $nonce = $job.smbWorkspace.nonce
        if ($job.mode -cne 'smb-loopback' -or $nonce -cnotmatch '^[a-f0-9]{32}$') { throw 'Unexpected SMB task.' }
        $control = Join-Path $runtime 'smb_control.ps1'
        Copy-Item -LiteralPath (Join-Path $jobRoot 'smb_control.ps1') -Destination $control
        if ((Get-FileHash -LiteralPath $control).Hash -ine $job.smbWorkspace.controllerSha256) {
            throw 'Unexpected SMB controller script.'
        }
        $share = New-ScheduledTaskAction -Execute 'powershell.exe' -WorkingDirectory $runtime -Argument (
            '-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File C:\ifw-runtime\smb_control.ps1 -Nonce ' + $nonce)
        $limits = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 17)
        Register-ScheduledTask -TaskName IFWLoopbackShare -Action $share -Trigger $logon -Principal $system -Settings $limits | Out-Null
    }
    if ([IO.File]::Exists((Join-Path $PSScriptRoot 'etw_controller.py'))) {
        $jobs = @([IO.DriveInfo]::GetDrives() | Where-Object {
            $_.DriveType -eq 'CDRom' -and $_.IsReady -and $_.VolumeLabel -ceq 'IFWGUIJOB'
        })
        if ($jobs.Count -ne 1 -or -not $handover -or -not [IO.File]::Exists((Join-Path $PSScriptRoot 'install-only'))) {
            throw 'The ETW task requires the disposable product comparison.'
        }
        $jobRoot = $jobs[0].RootDirectory.FullName
        $job = Get-Content -Raw -LiteralPath (Join-Path $jobRoot 'manifest.json') | ConvertFrom-Json
        if ($job.mode -cne 'product-budget') { throw 'Unexpected ETW job.' }
        $capture = Join-Path $runtime 'budget-etw'
        New-Item -Path $capture -ItemType Directory | Out-Null
        & icacls.exe $capture /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' ('*' + $user.SID.Value + ':(OI)(CI)RX') | Out-Null
        if ($LASTEXITCODE) { throw 'Cannot protect the private ETW controller.' }
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'etw_controller.py') -Destination $capture
        if ((Get-FileHash -LiteralPath (Join-Path $capture 'etw_controller.py')).Hash -ine $job.etwControllerSha256) {
            throw 'Unexpected ETW controller.'
        }
        foreach ($binary in 'present.exe','file-observer.exe') {
            Copy-Item -LiteralPath (Join-Path $jobRoot ('product_budget\etw\' + $binary)) -Destination $capture
        }
        [IO.File]::WriteAllText((Join-Path $capture 'standard.sid'), $user.SID.Value)
        $recorder = New-ScheduledTaskAction -Execute 'C:\ifw-runtime\python.exe' -WorkingDirectory $capture -Argument '-X utf8 -IB C:\ifw-runtime\budget-etw\etw_controller.py'
        $deadline = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 210)
        Register-ScheduledTask -TaskName IFWProductBudgetETW -Action $recorder -Trigger $logon -Principal $system -Settings $deadline | Out-Null
    }
    if (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'install_vc_runtime.ps1')) {
        Copy-Item (Join-Path $PSScriptRoot 'VC_redist.x64.exe') $runtime
        Copy-Item (Join-Path $PSScriptRoot 'install_vc_runtime.ps1') $runtime
        $arguments = '-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File C:\ifw-runtime\install_vc_runtime.ps1'
        $vc = New-ScheduledTaskAction -Execute 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe' -Argument $arguments
        Register-ScheduledTask -TaskName IFWDesktopVcRuntime -Action $vc -Trigger $logon -Principal $system | Out-Null
    }
    $prototype = Join-Path $PSScriptRoot 'prototype-msi'
    if ([IO.Directory]::Exists($prototype)) {
        Copy-Item -LiteralPath $prototype -Destination $runtime -Recurse
        $launcher = Join-Path $runtime 'prototype-msi\prototype_msi_launch.ps1'
        if (-not [IO.File]::Exists($launcher)) { throw 'Private MSI provisioning launcher was not staged.' }
        $arguments = '-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File C:\ifw-runtime\prototype-msi\prototype_msi_launch.ps1'
        $build = New-ScheduledTaskAction -Execute 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe' -Argument $arguments -WorkingDirectory $runtime
        Register-ScheduledTask -TaskName IFWPrototypeInstaller -Action $build -Trigger $logon -Principal $system | Out-Null
        $batchObserver = Join-Path $runtime 'prototype-msi\cutover_bound_minor.py'
        if ([IO.File]::Exists($batchObserver) -and -not [IO.File]::Exists((Join-Path $runtime 'prototype-msi\observe-shortcut'))) {
            # A second logon of the same standard account opens only the private import.
            # Supply its disposable setup credential directly to Task Scheduler.
            $batchAction = New-ScheduledTaskAction -Execute (Join-Path $runtime 'python.exe') -Argument ('-X utf8 -IB '+$batchObserver)
            $batchPassword = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'logon.txt'))
            try {
                Register-ScheduledTask -TaskName IFWMinorUpdateStandardBatch -Action $batchAction -RunLevel Limited `
                    -User ($env:COMPUTERNAME+'\ifw-ui') -Password $batchPassword -ErrorAction Stop | Out-Null
            } catch {
                [IO.File]::WriteAllText((Join-Path $runtime 'minor-batch-unavailable.txt'), [string]$_.Exception.HResult)
            } finally { Remove-Variable batchPassword }
        }
    }
    if ($handover) {
        Copy-Item (Join-Path $PSScriptRoot 'shipping_msi.ps1') $runtime
        & 'C:\ifw-runtime\shipping_msi.ps1' -Operation install -WpfRdpGuard:([bool]$wpfRdp)
        $port.WriteLine('IFW-DESKTOP MSI ' + [IO.File]::ReadAllText('C:\ifw-runtime\msi-install.json'))
        if (-not [IO.File]::Exists((Join-Path $PSScriptRoot 'install-only'))) {
            $arguments = '-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File C:\ifw-runtime\shipping_msi.ps1 -Operation handover'
            if ($wpfRdp) { $arguments += ' -WpfRdpGuard' }
            if ([IO.File]::Exists((Join-Path $PSScriptRoot 'repeat-import'))) { $arguments += ' -RepeatImport' }
            if ([IO.File]::Exists((Join-Path $PSScriptRoot 'powercut-retire-only'))) { $arguments += ' -RetireOnly' }
            $msi = New-ScheduledTaskAction -Execute 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe' -Argument $arguments
            Register-ScheduledTask -TaskName IFWDesktopShippingMsi -Action $msi -Trigger $logon -Principal $system | Out-Null
        }
    }
    $clear = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File C:\ifw-runtime\clear-logon.ps1'
    Register-ScheduledTask -TaskName IFWClearSetupLogon -Action $clear -Trigger $logon -Principal $system | Out-Null
    $finish = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File C:\ifw-runtime\finish.ps1'
    Register-ScheduledTask -TaskName IFWDesktopFinish -Action $finish -Trigger (New-ScheduledTaskTrigger -AtStartup) -Principal $system | Out-Null
    New-ItemProperty 'HKLM:\SOFTWARE\Microsoft\ServerManager' -Name DoNotOpenServerManagerAtLogon -PropertyType DWord -Value 1 -Force | Out-Null
    $login = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon'
    Set-ItemProperty $login DefaultUserName 'ifw-ui'
    Set-ItemProperty $login DefaultDomainName $env:COMPUTERNAME
    Set-ItemProperty $login DefaultPassword ([IO.File]::ReadAllText((Join-Path $PSScriptRoot 'logon.txt')))
    Set-ItemProperty $login AutoAdminLogon '1'
    New-ItemProperty $login -Name AutoLogonCount -PropertyType DWord -Value 1 -Force | Out-Null
    $snapshot = Test-Path -LiteralPath (Join-Path $PSScriptRoot 'snapshot-before-login')
    $port.WriteLine('IFW-DESKTOP RELEASE-SEED')
    $until = (Get-Date).AddSeconds(35)
    while (@([IO.DriveInfo]::GetDrives() | Where-Object { $_.DriveType -eq 'CDRom' -and $_.IsReady -and $_.VolumeLabel -eq 'IFWGUISEED' }).Count) {
        if ((Get-Date) -ge $until) { throw 'The preparation medium was not ejected.' }
        Start-Sleep 1
    }
    if ($snapshot) {
        $port.WriteLine('IFW-DESKTOP SNAPSHOT')
        shutdown.exe /s /t 4
    } else {
        $port.WriteLine('IFW-DESKTOP RESTART')
        shutdown.exe /r /t 4
    }
    if ($LASTEXITCODE) { throw 'Windows rejected the installation power transition.' }
} catch {
    $port.WriteLine('IFW-DESKTOP ERROR provision ' + $_.Exception.Message)
    throw
} finally { $port.Close() }
