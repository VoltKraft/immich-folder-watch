"""Inspect recovery directory permissions on the synthetic native Windows fixture."""
import json
import os
import subprocess


def command(script, **paths):
    result = subprocess.run(["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command",
                             "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);$ErrorActionPreference='Stop';" + script],
                            env={**os.environ, **{k: str(v) for k, v in paths.items()}},
                            capture_output=True, encoding="utf-8", errors="replace", timeout=20)
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return json.loads(result.stdout)


def add_parent_rule(path):
    # The folder is new and empty. A Guests read ACE makes accidental inheritance observable.
    assert path.is_dir() and not list(path.iterdir())
    # Grant only the DACL entry as its owner. Set-Acl also requests audit privileges on this host.
    subprocess.run(["icacls.exe", str(path), "/grant", "*S-1-5-32-546:(OI)(CI)(RX)"],
                   capture_output=True, check=True, timeout=20)
    issued = command("""
        $guests=[Security.Principal.SecurityIdentifier]::new('S-1-5-32-546')
        $verified=(Get-Acl -LiteralPath $env:IFW_PARENT).GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])
        [bool]($verified | Where-Object {$_.IdentityReference -eq $guests -and $_.AccessControlType -eq 'Allow'}) | ConvertTo-Json
    """, IFW_PARENT=path)
    assert issued is True


def verify(profile, donor):
    # The newly created generation is a direct sibling of active and backups.
    assert donor.parent == profile
    report = command("""
        $sid=[Security.Principal.SecurityIdentifier]
        $user=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        $wanted=@($user,'S-1-5-18','S-1-5-32-544') | Sort-Object -Unique
        $profileAcl=Get-Acl -LiteralPath $env:IFW_PROFILE
        if(-not ($profileAcl.GetAccessRules($true,$true,$sid) | Where-Object {$_.IdentityReference.Value -eq 'S-1-5-32-546'})){
            throw 'Synthetic profile parent did not inherit the broad observation ACE'
        }
        function Check-Access([string]$path,[bool]$root,[bool]$container){
            $acl=Get-Acl -LiteralPath $path
            if($root -and -not $acl.AreAccessRulesProtected){throw 'Export root lacks a protected DACL'}
            $rules=@($acl.GetAccessRules($true,$true,$sid))
            $observed=@($rules | ForEach-Object {$_.IdentityReference.Value} | Sort-Object -Unique)
            if(($observed -join ',') -ne ($wanted -join ',') -or $rules.Count -ne $wanted.Count){throw 'Unexpected export access identities'}
            foreach($ace in $rules){
                if($ace.AccessControlType -ne 'Allow' -or $ace.FileSystemRights -ne 'FullControl' -or $ace.IsInherited -eq $root){throw 'Incorrect export access rights'}
                if($container -and ([int]$ace.InheritanceFlags -ne 3 -or [int]$ace.PropagationFlags -ne 0)){throw 'Export ACL does not propagate to files and directories'}
            }
        }
        Check-Access $env:IFW_DONOR $true $true
        Check-Access (Join-Path $env:IFW_DONOR 'config.yaml') $false $false
        Check-Access (Join-Path $env:IFW_DONOR 'sync-state.db') $false $false
        @{protectedRoot=$true;parentGuestsExcluded=$true;inheritedMembers=$true;principalCount=$wanted.Count} | ConvertTo-Json -Compress
    """, IFW_PROFILE=profile, IFW_DONOR=donor)
    assert report["principalCount"] == 3
    return report
