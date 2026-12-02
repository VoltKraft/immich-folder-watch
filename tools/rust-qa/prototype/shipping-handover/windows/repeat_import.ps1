$gui=$env:IFW_LAUNCH_GUI
$mode=$env:IFW_REPEAT_MODE
$app=Start-Editor ''
try {
    $launch=Get-CimInstance Win32_Process -Filter ('ProcessId = '+$app.Id)
    if($launch.ExecutablePath -ine $gui -or $launch.CommandLine -match '\s--profile(?:\s|$)'){throw 'Expected ordinary desktop launch'}
    $held=$app.Handle
    $r=@{pid=$app.Id;mode=$mode;command=$launch.CommandLine}
    $startup=[Environment]::GetFolderPath('Startup')
    $shell=New-Object -ComObject WScript.Shell
    $r.startupLinks=@(Get-ChildItem -LiteralPath $startup -Filter 'Immich Folder Watch Prototype *.lnk' | ForEach-Object {
        $link=$shell.CreateShortcut($_.FullName)
        @{name=$_.Name;target=$link.TargetPath;arguments=$link.Arguments}
    })
    if($mode -ceq 'old'){
        $heading=Wait-Label $app @('Could not open the saved profile',$env:IFW_REPEAT_ERROR) -Exact
        $detail=Wait-Label $app @('changed since handover')
        $null=Wait-Label $app @('Try again','Erneut versuchen') -Exact
        if(@(Watcher $app).Count -ne 0){throw 'Blocked profile launched a watcher'}
        $r.heading=$heading.Current.Name
        $r.detail=$detail.Current.Name
    }
    if($mode -in 'cancel','confirm'){
        $heading=Wait-Label $app @('Import the updated .NET profile?',$env:IFW_REPEAT_TITLE) -Exact
        $previousLabel=Wait-Label $app @('Previous Rust profile','Bisheriges Rust-Profil') -Exact
        $from=Wait-Label $app @($env:IFW_REPEAT_SOURCE) -Exact
        $previous=Wait-Label $app @($env:IFW_REPEAT_PREVIOUS) -Exact
        $to=Wait-Label $app @($env:IFW_REPEAT_DEST) -Exact
        $confirm=Wait-Label $app @('Import updated profile',$env:IFW_REPEAT_CONFIRM) -Exact
        if(@(Watcher $app).Count -ne 0 -or (Test-Path -LiteralPath $env:IFW_REPEAT_DEST)){throw 'Unconfirmed import created a watcher or destination'}
        $r.prompt=@{heading=$heading.Current.Name;previousLabel=$previousLabel.Current.Name;source=$from.Current.Name;
                    previous=$previous.Current.Name;destination=$to.Current.Name;confirm=$confirm.Current.Name}
        if($mode -ceq 'confirm'){Click-Label $app @($confirm.Current.Name)}
    }
    if($mode -in 'confirm','arrival','reopen'){
        $count=if($mode -ceq 'reopen'){4}else{3}
        $clock=Wait-Label $app @($env:IFW_REPEAT_CLOCK)
        $scan=Wait-Label $app @("$count unchanged")
        if(-not $scan.Current.Name.Contains('0 uploaded')){throw 'Repeated a previously mapped original'}
        $watch=@(Watcher $app)
        if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($env:IFW_REPEAT_DEST)){throw 'The watcher did not use the updated destination'}
        $r.watcher=@{pid=$watch[0].ProcessId;command=$watch[0].CommandLine}
        $r.clock=$clock.Current.Name
        $r.scan=$scan.Current.Name
        if($mode -ceq 'arrival'){
            $photo=[Convert]::FromBase64String($env:IFW_REPEAT_BYTES)
            $f=[IO.File]::Open($env:IFW_REPEAT_FILE,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
            try{$f.Write($photo,0,$photo.Length);$f.Flush($true)}finally{$f.Dispose()}
            $updated=Wait-Label $app @('1 uploaded')
            $r.arrival=$updated.Current.Name
        }
    }
    $r.hwnd=$app.MainWindowHandle.ToInt64()
    Click-Label $app @('Quit','Beenden')
    $r.exit=[NativeEditor]::ExitCode($held,15000)
    if($r.exit -ne 0){throw 'The ordinary editor did not exit after Quit'}
    $r|ConvertTo-Json -Compress -Depth 4
} finally {
    if(-not $app.HasExited){$app.Kill();$null=$app.WaitForExit(12000)}
    $app.Dispose()
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}
