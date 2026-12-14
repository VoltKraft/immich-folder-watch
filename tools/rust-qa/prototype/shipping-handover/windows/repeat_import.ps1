$gui=$env:IFW_LAUNCH_GUI
$mode=$env:IFW_REPEAT_MODE
$app=if($mode -ceq 'stale'){
    Start-Process -FilePath $env:IFW_REPEAT_LOGIN_TARGET -ArgumentList $env:IFW_REPEAT_LOGIN_ARGS -PassThru
}else{Start-Editor ''}
try {
    $held=$app.Handle
    $launch=Get-CimInstance Win32_Process -Filter ('ProcessId = '+$app.Id)
    if($launch.ExecutablePath -ine $gui){throw 'Wrong executable for the Windows profile switch'}
    if($mode -ceq 'stale'){
        Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class RepeatLoginArguments {
    [DllImport("shell32.dll", CharSet=CharSet.Unicode, ExactSpelling=true, SetLastError=true)]
    private static extern IntPtr CommandLineToArgvW(string command, out int count);
    [DllImport("kernel32.dll")]
    private static extern IntPtr LocalFree(IntPtr block);
    public static string[] Parse(string command) {
        int count;
        var argv=CommandLineToArgvW(command, out count);
        if(argv==IntPtr.Zero) throw new System.ComponentModel.Win32Exception();
        try {
            var args=new string[count];
            for(int i=0;i<count;i++) args[i]=Marshal.PtrToStringUni(Marshal.ReadIntPtr(argv, i*IntPtr.Size));
            return args;
        } finally { LocalFree(argv); }
    }
}
'@
        $actualArgs=[RepeatLoginArguments]::Parse($launch.CommandLine)
        $wantedArgs=[RepeatLoginArguments]::Parse(('"'+$env:IFW_REPEAT_LOGIN_TARGET+'" '+$env:IFW_REPEAT_LOGIN_ARGS))
        if($actualArgs.Count -ne $wantedArgs.Count -or $actualArgs[0] -ine $env:IFW_REPEAT_LOGIN_TARGET){
            throw ("Windows login argument count or executable differs: "+$launch.CommandLine+" / "+$env:IFW_REPEAT_LOGIN_ARGS)
        }
        for($i=1;$i -lt $wantedArgs.Count;$i++){
            if($actualArgs[$i] -cne $wantedArgs[$i]){throw ("Different Windows login argument "+$i+": "+$actualArgs[$i]+" / "+$wantedArgs[$i])}
        }
    }elseif($launch.CommandLine -match '\s--profile(?:\s|$)'){throw 'Expected ordinary desktop launch'}
    $r=@{pid=$app.Id;mode=$mode;command=$launch.CommandLine}
    if($mode -ceq 'stale'){$r.loginArgv=$actualArgs}
    $startup=[Environment]::GetFolderPath('Startup')
    $shell=New-Object -ComObject WScript.Shell
    $r.startupLinks=@(Get-ChildItem -LiteralPath $startup -Filter 'Immich Folder Watch Prototype *.lnk' | ForEach-Object {
        $link=$shell.CreateShortcut($_.FullName)
        @{name=$_.Name;target=$link.TargetPath;arguments=$link.Arguments}
    })
    if($mode -in 'old','stale'){
        $heading=Wait-LabelText $app @('Could not open the saved profile',$env:IFW_REPEAT_ERROR) -Exact
        $reason=if($mode -ceq 'old'){'changed since handover'}else{'reserved for an earlier import'}
        $detail=Wait-LabelText $app @($reason)
        $null=Wait-LabelText $app @('Try again','Erneut versuchen') -Exact
        if(@(Watcher $app).Count -ne 0){throw 'Blocked profile launched a watcher'}
        $r.heading=$heading
        $r.detail=$detail
        $r.watcherCount=@(Watcher $app).Count
    }
    if($mode -ceq 'unregistered'){
        $r.reason=Wait-LabelText $app @('An unregistered copy interrupted the profile switch.',$env:IFW_REPEAT_STAGE_DE) -Exact
        $r.stage=Wait-LabelText $app @($env:IFW_REPEAT_STAGE,('\\?\'+$env:IFW_REPEAT_STAGE)) -Exact
        $r.advice=Wait-LabelText $app @('Keep the copy.',$env:IFW_REPEAT_KEEP_DE)
        $null=Wait-LabelText $app @('Try again','Erneut versuchen') -Exact
        $r.watcherCount=@(Watcher $app).Count
        if($r.watcherCount -ne 0 -or (Test-Path -LiteralPath $env:IFW_REPEAT_DEST)){throw 'Unregistered copy activated'}
    }
    if($mode -in 'preserve','preserve-first'){
        $heading=Wait-LabelText $app @('The .NET profile has changed',$env:IFW_CHANGED_TITLE) -Exact
        $from=Wait-LabelText $app @($env:IFW_REPEAT_SOURCE) -Exact
        $null=Wait-LabelText $app @('Reserved destination for the copy',$env:IFW_CHANGED_RESERVED) -Exact
        $to=Wait-LabelText $app @($env:IFW_REPEAT_DEST) -Exact
        $keep=Wait-LabelText $app @('Keep copy and review',$env:IFW_CHANGED_KEEP) -Exact
        $r.prompt=@{heading=$heading;source=$from;destination=$to;confirm=$keep}
        if($mode -ceq 'preserve-first'){
            $root=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
            foreach($label in 'Previous Rust profile','Bisheriges Rust-Profil'){
                $match=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$label)
                if($root.FindFirst([Windows.Automation.TreeScope]::Descendants,$match)){throw 'Unexpected previous Rust profile'}
            }
        }else{
            $r.prompt.previous=Wait-LabelText $app @($env:IFW_REPEAT_PREVIOUS) -Exact
        }
        $r.beforeKeep=@(Watcher $app).Count
        if($r.beforeKeep -or (Test-Path -LiteralPath $to)){throw 'Reserved copy was activated before consent'}
        $button=Wait-Label $app @($keep) -Exact
        $button.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
        $r.review=Wait-LabelText $app @('Import the updated .NET profile?',$env:IFW_REPEAT_TITLE) -Exact
        $null=Wait-LabelText $app @($from) -Exact
        $null=Wait-LabelText $app @($to) -Exact
        $null=Wait-LabelText $app @('Import updated profile',$env:IFW_REPEAT_CONFIRM) -Exact
        if($mode -ceq 'preserve-first'){
            $r.nextDestination=Wait-LabelText $app @(($to+'-2')) -Exact
            if(Test-Path -LiteralPath $r.nextDestination){throw 'Updated copy created before confirmation'}
        }
        $r.beforeImport=@(Watcher $app).Count
        if($r.beforeImport -or -not (Test-Path -LiteralPath $to -PathType Container)){throw 'Unexpected activation after preservation'}
        # Quit this offer. Confirm the new destination only on the next launch.
    }
    if($mode -in 'cancel','confirm','confirm-current','confirm-first'){
        $heading=Wait-LabelText $app @('Import the updated .NET profile?',$env:IFW_REPEAT_TITLE) -Exact
        $previousLabel=Wait-LabelText $app @('Previous Rust profile','Bisheriges Rust-Profil') -Exact
        $from=Wait-LabelText $app @($env:IFW_REPEAT_SOURCE) -Exact
        $previous=Wait-LabelText $app @($env:IFW_REPEAT_PREVIOUS) -Exact
        $to=Wait-LabelText $app @($env:IFW_REPEAT_DEST) -Exact
        $confirm=Wait-LabelText $app @('Import updated profile',$env:IFW_REPEAT_CONFIRM) -Exact
        if(@(Watcher $app).Count -ne 0 -or (Test-Path -LiteralPath $env:IFW_REPEAT_DEST)){throw 'Unconfirmed import created a watcher or destination'}
        $r.prompt=@{heading=$heading;previousLabel=$previousLabel;source=$from;
                    previous=$previous;destination=$to;confirm=$confirm}
        $r.watcherCount=@(Watcher $app).Count
        if($mode -in 'confirm','confirm-current','confirm-first'){
            if($env:IFW_REPEAT_FRESH -eq '1'){
                $button=Wait-Label $app @($confirm) -Exact
                $button.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
            }else{Click-Label $app @($confirm)}
        }
    }
    if($mode -in 'confirm','arrival','reopen','capture','confirm-current','confirm-first','reopen-first'){
        $count=if($mode -in 'confirm-first','reopen-first'){1}elseif($mode -in 'reopen','capture','confirm-current'){4}else{3}
        $clock=Wait-LabelText $app @($env:IFW_REPEAT_CLOCK)
        $scan=Wait-Scan $app @{uploaded=0;unchanged=$count}
        $watch=@(Watcher $app)
        if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($env:IFW_REPEAT_DEST)){throw 'The watcher did not use the updated destination'}
        $r.watcher=@{pid=$watch[0].ProcessId;command=$watch[0].CommandLine}
        $r.clock=$clock
        $r.scan=$scan.canonical
        $r.scanHeading=$scan.heading
        $r.visibleScan=$scan.visible
        if($mode -ceq 'capture'){
            $profile=$env:IFW_REPEAT_DEST
            $r.loginShortcut=Check-StartupLink $app -UseUIA
        }
        if($mode -ceq 'arrival'){
            $photo=[Convert]::FromBase64String($env:IFW_REPEAT_BYTES)
            $f=[IO.File]::Open($env:IFW_REPEAT_FILE,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
            try{$f.Write($photo,0,$photo.Length);$f.Flush($true)}finally{$f.Dispose()}
            $updated=Wait-Scan $app @{uploaded=1}
            $r.arrival=$updated.canonical
            $r.visibleArrival=$updated.visible
            if($updated.heading -cne $scan.heading){throw 'Overview language changed during transfer'}
        }
    }
    $r.hwnd=$app.MainWindowHandle.ToInt64()
    if($env:IFW_REPEAT_FRESH -eq '1'){Quit-Editor $app}else{Click-Label $app @('Quit','Beenden')}
    $r.exit=[NativeEditor]::ExitCode($held,15000)
    if($r.exit -ne 0){throw 'The ordinary editor did not exit after Quit'}
    $r|ConvertTo-Json -Compress -Depth 4
} finally {
    if(-not $app.HasExited){$app.Kill();$null=$app.WaitForExit(12000)}
    $app.Dispose()
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}
