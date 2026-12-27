try{
    $phase='ready'
    $null=Wait-ContrastNode @('Connection') Button -discover
    Activate-Product -window $original
    $workArea=[Windows.Forms.Screen]::FromHandle($original).WorkingArea
    Place-ContrastWindow $original $workArea
    $null=Click-ContrastButton @('Connection')
    $null=Wait-ContrastNode @('Immich API URL') Text
    Assert-ContrastWindow $original ready -requireFocus
    $root=[Windows.Automation.AutomationElement]::FromHandle($original)
    $edge=$root.Current.BoundingRectangle
    $null=[ContrastCrop]::SetCursorPos([int]($edge.Left+$edge.Width/2),[int]($edge.Top+5))
    $hwnd=$original.ToInt64()
    Write-Result 'ready' @{pid=$proc.Id;hwnd=$hwnd}
    foreach($phase in @('ordinary','dark','light','restored')){
        $limit=(Get-Date).AddSeconds(100)
        while(-not (Test-Path -LiteralPath (Join-Path $dir ($phase+'.request')))){
            if(Test-Path -LiteralPath (Join-Path $dir 'cancel')){throw 'Theme supervisor cancelled'}
            if((Get-Date) -ge $limit){throw "Missing capture request for $phase"}
            Start-Sleep -Milliseconds 100
        }
        Assert-ContrastWindow $original request -allowMinimized:($phase -eq 'light')
        $wasMinimized=[ContrastCrop]::IsIconic($original)
        if($phase -eq 'light'){
            if(-not $wasMinimized){throw 'The light theme must change while the editor is minimized'}
            $null=[ContrastCrop]::ShowWindow($original,9)
        }
        Activate-Product -window $original
        Start-Sleep -Milliseconds 1050
        Assert-ContrastWindow $original before -requireFocus
        $items=@{}
        $cropDeadline=(Get-Date).AddSeconds(6)
        $items.label=Measure-Element 'Immich API URL' label $phase $original
        $items.tab=Measure-Element 'Connection' tab $phase $original
        $items.disabled=Measure-Element 'Save changes' disabled $phase $original
        Assert-ContrastWindow $original after -requireFocus
        if($items.disabled.enabled){throw 'Expected the unchanged editor to disable Save changes'}
        if($phase -eq 'dark'){
            $null=[ContrastCrop]::ShowWindow($original,6)
            if(-not [ContrastCrop]::IsIconic($original)){throw 'Minimize did not reach the owned window'}
        }
        Write-Result $phase @{pid=$proc.Id;hwnd=$hwnd;foregroundAtCapture=$true;resumedFromMinimize=$wasMinimized;controls=$items}
    }
    $null=Click-ContrastButton @('Quit')
    $exit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($exit -ne 0){throw "Ordinary editor exit code $exit"}
    @{pid=$proc.Id;hwnd=$hwnd;quitExit=$exit} | ConvertTo-Json -Compress
}finally{
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    $identity.Dispose()
}
