"""Observe two independent native desktop applications on the offline Windows guest."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import subprocess
import tempfile


def sha(path):
    with path.open('rb') as src:
        return hashlib.file_digest(src, 'sha256').hexdigest()


def rejected_start(notebook, parent, *details):
    p = subprocess.run([notebook, '--profile', parent], capture_output=True, timeout=15)
    diagnostic = p.stderr.decode('utf-8','replace').strip()
    assert p.returncode == 1, (p.returncode,diagnostic)
    expected = {f'Error: Custom {{ kind: PermissionDenied, error: "{detail}" }}' for detail in details}
    assert diagnostic in expected, diagnostic
    return dict(exit=p.returncode, diagnostic=diagnostic)


def check_private_profile(notebook, base, qa):
    """Broaden one original log, then the empty directory; inspect both before any writes."""
    acl = runpy.run_path(str(qa/'checkpoint_acl.py'))
    inspect = """
        $sid=[Security.Principal.SecurityIdentifier]
        $acl=Get-Acl -LiteralPath $env:IFW_CHECK_PATH
        $rules=@($acl.GetAccessRules($true,$true,$sid) | ForEach-Object {
            @{sid=$_.IdentityReference.Value;rights=$_.FileSystemRights.ToString();
              allow=$_.AccessControlType -eq 'Allow';inherited=$_.IsInherited;
              inheritance=$_.InheritanceFlags.ToString();propagation=$_.PropagationFlags.ToString()}
        })
        @{user=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;owner=$acl.Owner;
          protected=$acl.AreAccessRulesProtected;rules=$rules} | ConvertTo-Json -Depth 4 -Compress
    """
    original = base/'job-notebook'
    identity = original.stat().st_ino
    private = acl['command'](inspect, IFW_CHECK_PATH=original)
    expected = {private['user'], 'S-1-5-18', 'S-1-5-32-544'}
    assert private['protected'] and len(private['rules']) == 3
    assert {rule['sid'] for rule in private['rules']} == expected
    assert all(rule['rights'] == 'FullControl' and rule['allow'] and not rule['inherited'] for rule in private['rules'])

    def files():
        return {p.name:dict(ntfsId=p.stat().st_ino, sha256=sha(p)) for p in original.iterdir()}

    before = files()
    assert set(before) == {'activity.log', 'profile.lock', 'settings.txt'}
    activity = original/'activity.log'
    log_before = acl['command'](inspect, IFW_CHECK_PATH=activity)
    subprocess.run(['icacls.exe', str(activity), '/grant', '*S-1-5-32-546:(R)'], check=True, capture_output=True, timeout=15)
    log_after = acl['command'](inspect, IFW_CHECK_PATH=activity)
    assert len(log_after['rules']) == len(log_before['rules'])+1
    assert [r for r in log_after['rules'] if r['sid'] != 'S-1-5-32-546'] == log_before['rules']
    assert acl['command'](inspect, IFW_CHECK_PATH=original) == private
    log_result = rejected_start(notebook, base, 'the file does not have the private profile permissions',
                                'the file did not inherit the private directory permissions')
    assert files() == before
    log_result.update(filesBefore=before, filesAfter=files(), originalAcl=log_before, changedAcl=log_after)
    subprocess.run(['icacls.exe', str(activity), '/remove:g', '*S-1-5-32-546'], check=True, capture_output=True, timeout=15)
    assert acl['command'](inspect, IFW_CHECK_PATH=activity) == log_before

    parent = base/'permissions-control'
    test = parent/'job-notebook'
    parent.mkdir()
    original.rename(test)
    parked = base/'saved-notebook-files'
    parked.mkdir()
    for member in test.iterdir():
        member.rename(parked/member.name)
    assert {p.name for p in parked.iterdir()} == {'activity.log', 'profile.lock', 'settings.txt'}
    assert test.stat().st_ino == identity and acl['command'](inspect, IFW_CHECK_PATH=test) == private
    acl['add_parent_rule'](test)
    broad = acl['command'](inspect, IFW_CHECK_PATH=test)
    assert broad['protected'] and len(broad['rules']) == 4 and broad['owner'] == private['owner']
    assert [r for r in broad['rules'] if r['sid'] != 'S-1-5-32-546'] == private['rules']
    assert not list(test.iterdir())
    directory_result = rejected_start(notebook, parent, 'the filesystem did not preserve the private directory permissions')
    assert not list(test.iterdir())
    return dict(private=private, broad=broad, ntfsId=identity, entriesAfter=[], activity=log_result, **directory_result)


def verify(report, inputs):
    ui = report['ui']
    assert report['consumerSha256'] == inputs['consumerSha256']
    assert report['packageSha256'] == inputs['packageSha256']
    assert report['sourceRevision'] == inputs['revision']
    assert set(report['authenticode']) == set(report['sha256']) | {'job-notebook.exe'}
    assert all(report['authenticode'].values())
    assert set(report['productStateBefore']) == {'config.yaml', 'sync-state.db'}
    assert report['productStateBefore'] == report['productStateAfter']
    assert ui['productWindow'] and ui['activatedBy'] != ui['secondPid']
    assert len({ui['productPid'], ui['firstPid'], ui['secondPid']}) == 3
    assert ui['firstPid'] == ui['openOwner'] == ui['quitOwner']
    assert ui['openLabel'] == 'Open' and ui['quitLabel'] == 'Quit'
    for key in ('openMenu','quitMenu'):
        assert all(value in ui[key] for value in (f"owner={ui['firstPid']},", '1/Open ', '2/Quit '))
    assert ui['explorerPid'] and ui['hiddenDuringWork'] and ui['hiddenAtCompletion']
    assert ui['restoredCheck'] == 'On' and ui['secondStartedHidden'] and ui['secondaryExit'] == 0
    assert ui['productExit'] == ui['firstExit'] == ui['secondExit'] == 0
    assert report['settings'] == 'long batches\n' and report['sumOfSquares'] == sum(i*i for i in range(1,41))
    permissions = report['permissions']
    assert permissions['exit'] == 1 and not permissions['entriesAfter']
    assert permissions['activity']['exit'] == 1 and permissions['activity']['filesBefore'] == permissions['activity']['filesAfter']
    assert {r['sid'] for r in permissions['broad']['rules']} - {r['sid'] for r in permissions['private']['rules']} == {'S-1-5-32-546'}


def run(program):
    if (platform.machine().upper() != 'AMD64' or os.environ.get('COMPUTERNAME','').lower() != 'ifw-desktop-qa'
            or os.environ.get('USERNAME','').lower() != 'ifw-ui' or ctypes.windll.shell32.IsUserAnAdmin()
            or os.environ.get('GITHUB_ACTIONS')):
        raise RuntimeError('Expected the disposable standard-user x64 desktop.')
    here = Path(__file__).resolve().parent
    qa = here.parent/'prototype'
    spec = json.loads((here.parents[2]/'manifest.json').read_bytes())
    product = program.resolve(strict=True)
    notebook = product.with_name('job-notebook.exe')
    images = {name: sha(product.with_name(name)) for name in spec['packageExecutables']}
    assert images == spec['packageExecutables'] and sha(notebook) == spec['consumerSha256']
    with tempfile.TemporaryDirectory(prefix='two-desktops-') as name:
        base = Path(name)
        legacy = base/'product'
        before = base/'before.json'
        log = base/'job-notebook/activity.log'
        desc = [str(product.with_name('immich-folder-watch-worker.exe')), '--profile', str(legacy), 'describe']
        subprocess.run(desc, check=True, stdout=subprocess.DEVNULL)
        # Keep the application alive during both observations. Snapshot the two user-data files
        # only while the launcher is idle and the helper has returned.
        env = dict(os.environ, NOTEBOOK_IMAGE=str(notebook), NOTEBOOK_ROOT=str(base), PRODUCT_IMAGE=str(product),
                   PRODUCT_PROFILE=str(legacy), PRODUCT_BASELINE=str(before), NOTEBOOK_LOG=str(log))
        frame = runpy.run_path(str(qa/'windows_editor.py'))['EDITOR_INPUT']
        tray = runpy.run_path(str(qa/'windows_tray.py'))['TRAY_NATIVE']
        ps = frame + tray + (qa/'shipping-handover/windows/launch_controls.ps1').read_text('utf-8')
        ps += (here/'windows_trial.ps1').read_text('utf-8')
        # A script file avoids the Windows command line length limit for the UI and tray helpers.
        observer = base/'observe.ps1'
        observer.write_text("$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)\n"+ps,encoding='utf-8-sig')
        result = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
                                 '-File',str(observer)], capture_output=True, timeout=215, env=env)
        if result.returncode:
            raise RuntimeError(result.stderr.decode('utf-8','replace')[-3200:])
        ui = json.loads(result.stdout.decode('utf-8-sig'))
        lines = log.read_text('utf-8').splitlines()
        total = sum(i*i for i in range(1,41))
        labels = ['Application started', 'Settings saved: long batches', 'Job started: long batches', 'Window hidden',
                  f'Job completed: long batches (40 batches, sum of squares {total})', 'Window opened',
                  'Application stopped', 'Application started', 'Window opened', 'Application stopped']
        start = 0
        for label in labels:
            start = next(i+1 for i,line in enumerate(lines) if i>=start and line.endswith(label))
        assert sum('Job completed:' in line for line in lines) == 1
        assert sum(line.endswith('Application started') for line in lines) == 2
        assert sum(line.endswith('Application stopped') for line in lines) == 2
        authenticode = runpy.run_path(str(qa/'checkpoint_acl.py'))['command']("""
            $output=@{}
            foreach($name in 'immich-folder-watch.exe','immich-folder-watch-worker.exe','job-notebook.exe'){
                $output[$name]=(Get-AuthenticodeSignature -LiteralPath (Join-Path $env:IFW_APP_DIR $name)).Status.ToString()
            }
            $output | ConvertTo-Json -Compress
        """, IFW_APP_DIR=product.parent)
        report = dict(sourceRevision=spec['sourceRevision'], packageSha256=spec['packageSha256'], sha256=images,
                      standardUser=True, architecture=platform.machine(), consumerSha256=sha(notebook), ui=ui,
                      authenticode=authenticode,
                      productStateBefore=json.loads(before.read_text('utf-8-sig')),
                      productStateAfter=ui.pop('productStateAfter'), activity=lines, sumOfSquares=total,
                      settings=(base/'job-notebook/settings.txt').read_bytes().decode('ascii'),
                      permissions=check_private_profile(notebook, base, qa))
        verify(report, dict(revision=spec['sourceRevision'], packageSha256=spec['packageSha256'],
                            consumerSha256=spec['consumerSha256']))
        return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('product', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(run(args.product),indent=2)+'\n',encoding='utf-8')
