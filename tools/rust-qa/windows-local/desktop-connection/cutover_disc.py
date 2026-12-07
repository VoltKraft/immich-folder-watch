"""Private MSI cutover media and independent replay of the system and user receipts."""
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import zipfile


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
BUILDER = REPO/'tools/rust-qa/prototype/msi'
SUPPORT = runpy.run_path(str(HERE/'prototype_msi_disc.py'))
SHA = SUPPORT['sha']
WPF_MSI = '419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187'
WPF = 'b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675'
PACKAGE = '748edbfd4f5f783ddd4c1b2dae63bf7d41f92864fbe07c22fc6b377cc29b51b2'
UPGRADE = 'immich-folder-watch-upgrade.exe'
STAGES = ('install', 'mismatch', 'active', 'rollback', 'commit')


def stage(root, seed, package, client_archive, sdk, extension, shipping):
    origin = json.loads(client_archive.with_name('origin.json').read_bytes())
    if (origin['workflow'] != '.github/workflows/rust-windows-x64-build.yaml'
            or origin['archiveSha256'] != SHA(client_archive)):
        raise ValueError('The compiler ZIP differs from its verified GitHub origin.')
    files = {'release.msi': shipping, 'new.zip': package, 'wix.nupkg': sdk, 'util.nupkg': extension,
             'prototype_msi_system.py': HERE/'cutover_system.py', 'msi_support.py': HERE/'prototype_msi_system.py',
             'cutover_events.py': HERE/'cutover_events.py',
             'prototype_msi_launch.ps1': HERE/'prototype_msi_launch.ps1'}
    for n in ('build.py', 'seal_client.py', 'ShippingSuccessor.wxs', 'Prototype.wxs'):
        files[n] = BUILDER/n
    expected = {**SUPPORT['EXPECTED'], 'release.msi': WPF_MSI, 'new.zip': PACKAGE}
    directory = seed/'prototype-msi'
    directory.mkdir()
    for name, source in files.items():
        dest = directory/name
        shutil.copyfile(source, dest)
        if name in expected and SHA(dest) != expected[name]:
            raise ValueError(f'Unexpected cutover input {name}')
    with zipfile.ZipFile(client_archive) as source:
        if sorted(source.namelist()) != sorted((UPGRADE, 'build.json')):
            raise ValueError('Unexpected compiler ZIP members')
        info = json.loads(source.read('build.json'))
        data = source.read(UPGRADE)
        if (info['target'] != 'x86_64-pc-windows-msvc' or hashlib.sha256(data).hexdigest() != info['sha256']
                or info['revision'] != origin['revision'] or info['sha256'] != origin['sha256']):
            raise ValueError('Invalid native installer client compiler receipt.')
        (directory/UPGRADE).write_bytes(data)
        (directory/'client-build.json').write_bytes(source.read('build.json'))
    SUPPORT['create_evidence_disk'](root, directory)
    return dict(clientRevision=info['revision'], compilerArchiveSha256=origin['archiveSha256'],
                compilerRun=origin['run'], compilerArtifact=origin['artifact'],
                files={x.name: SHA(x) for x in directory.iterdir()})


def observers(job):
    job.mkdir(parents=True, exist_ok=True)
    if job.name.startswith('retry-inputs-'):
        for marker, script in [('observe-cutover-paths', 'cutover_paths.py'), ('observe-cutover-log', 'cutover_log_observer.py')]:
            if (job.parent/marker).is_file():
                target = job / 'cutover_user.py'
                shutil.copyfile(HERE / script, target)
                files = {target.name: SHA(target)}
                if script == 'cutover_log_observer.py':
                    helper = job/'cutover_events.py'
                    shutil.copyfile(HERE/helper.name, helper)
                    files[helper.name] = SHA(helper)
                return files
    files = {}
    local = ('prototype_msi_user.ps1', 'prototype_msi_user.py', 'cutover_user.py')
    for src, name in [(HERE/n,n) for n in local] + [
        (REPO/'tools/rust-qa/prototype/shipping-handover/windows/launch_controls.ps1','launch_controls.ps1')]:
        shutil.copyfile(src, job/name)
        files[name] = SHA(job/name)
    paths = ['packaging/windows/Test-InstalledUpgrade.ps1','tools/rust-qa/windows-msi-interop/reverse/quit-source.ps1',
             *('tools/rust-qa/prototype/'+n for n in ('worker_flow.py','windows_guest.py',
               'shipping-handover/windows/import_trial.py','shipping-handover/windows/quit.ps1'))]
    for name in paths:
        dest = job/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO/name, dest)
        files[name] = SHA(dest)
    return files


def verify_user(inputs, desktop, result):
    assert result['userSid'] == desktop['sid'] and result['explorerPid'] == desktop['explorer']
    stages = result['stages']
    assert set(stages)==set(STAGES)
    assert stages['install']['oldImage']['sha256']==WPF
    assert stages['mismatch']['exitCode']==stages['active']['exitCode']==1
    assert stages['rollback']['exitCode']==1603 and stages['commit']['exitCode']==0
    assert stages['rollback']['before']==stages['rollback']['after']==stages['install']['oldImage']
    assert stages['rollback']['sharingViolation'] and stages['commit']['sharingViolation']
    assert stages['rollback']['rollbackAction'] == 'TrialFailure after InstallExecute'
    assert stages['commit']['productStates']==[-1,5] and not stages['commit']['oldFilePresent']
    assert result['originalProfileRetained'] and len(result['shippingRows']['sync_entries'])==1
    assert result['shippingRows']['sync_entries'][0]['asset_id']=='old-wpf-asset'
    assert len(result['shippingRows']['sync_account_status']) == 1 and result['shippingMediaId']
    first_upload = hashlib.sha256(b'first original from the installed .NET desktop\n').hexdigest()
    assert result['shippingUploads'] == [first_upload]
    assert len({(result[visit]['pid'], result[visit]['created']) for visit in ('seedWpf', 'activeWpf', 'restoredWpf')}) == 3
    assert result['firstRustTransfer']==result['rustRestart'] and result['rustRestart']['rows'][0][2]=='msi-photo-1'
    assert len(result['installedSessions'])==2 and all(r['quit'] for r in result['installedSessions'])
    assert result['installedSessions'][0]['editorPid']!=result['installedSessions'][1]['editorPid']


def retrieve(root, out, required):
    disk=root/'msi-results.fat'
    dest=out/'installer'
    dest.mkdir()
    results=['started.json','runtime.json','compile.log','direct.log','shipping-install.log','rollback-events.xml',
             'candidate/build.json','candidate/prototype.msi','candidate/'+UPGRADE,
             'candidate/wix-1.log','candidate/wix-2.log',*(v+'.json' for v in STAGES)]
    failures=[]
    for name in [*results, 'error.txt', 'rollback.log', 'rollback-unconfirmed.log']:
        p=dest/name
        p.parent.mkdir(exist_ok=True)
        if subprocess.run(['mcopy','-i',disk,'::'+name,p],capture_output=True).returncode:
            if name in results: failures.append(name)
    if failures:
        (dest/'missing.json').write_text(json.dumps(failures)+'\n')
        if required: raise ValueError(f'Missing guest cutover receipts: {failures}')
    if required:
        verify_installer(out)


def verify_installer(out):
    dest = out / "installer"
    inputs=json.loads((out/'inputs.json').read_bytes())
    native=json.loads((out/'native-com1-result.json').read_bytes())
    build=json.loads((dest/'candidate/build.json').read_bytes())
    for s in STAGES:
        assert json.loads((dest/(s+'.json')).read_bytes())==native['stages'][s]
    assert SHA(dest/'candidate/prototype.msi')==build['sha256']==build['repeatedSha256']
    assert build['archiveSha256']==inputs['packageSha256']==PACKAGE
    bound = build['client']
    assert SHA(dest/'candidate'/UPGRADE) == bound['sealedSha256'] == bound['repeatedSha256']
    assert bound['unsealedSha256'] == inputs['cutoverInputs']['files'][UPGRADE]
    assert bound['revision'] == inputs['cutoverInputs']['clientRevision']
    assert bound['embeddedMsiSha256'] == build['sha256']
    assert bound['compilerReceiptSha256'] == inputs['cutoverInputs']['files']['client-build.json']
    assert native['stages']['commit']['files'] == build['files']
    rollback = native['stages']['rollback']
    if rollback['rollbackEvents']:
        parser = runpy.run_path(str(HERE/'cutover_events.py'))
        assert parser['rollback_events']((dest/'rollback-events.xml').read_bytes(), rollback['eventBaseline']) == rollback['rollbackEvents']
    if rollback['verboseLog']:
        assert (dest/'rollback.log').is_file()
    assert rollback['verboseLog'] or rollback['rollbackEvents']
    SUPPORT['read_cabinet'](dest/'candidate/prototype.msi',build['files'])


def verify_trial(out):
    import fcntl
    inputs = json.loads((out/'inputs.json').read_bytes())
    installation = json.loads((out/'installation.json').read_bytes())
    native = out/'native-com1-result.json'
    result = json.loads(native.read_bytes())
    assert installation['trial'] == inputs['trial'] == 'installed-cutover'
    assert installation['completed'] and installation['uiResultAccepted'] and installation['shutdownAcknowledged']
    assert installation['scratchRemoved'] and installation['encryptedDisk']['keyDestroyed'] and installation['encryptedDisk']['removed']
    ram = installation['ramMiB']
    assert ram in (2048, 3072, 4096) and installation['qemuMemory']['base-memory'] == ram * 1024**2
    assert installation['qemuMemory'].get('plugged-memory', 0) == 0
    assert any(e.get('guest') is True and e.get('reason') == 'guest-shutdown' for e in installation['shutdownEvents'])
    assert installation['nativeDesktopSha256'] == SHA(native)
    verify_user(inputs, installation['desktop'], result)
    verify_installer(out)
    with (Path.home()/'.local/share/ifw-qa/server2025-x64/guest-slot.lock').open('rb') as slot:
        fcntl.flock(slot, fcntl.LOCK_EX | fcntl.LOCK_NB)
    build = json.loads((out/'installer/candidate/build.json').read_bytes())
    receipts = [native, out/'installation.json', out/'inputs.json', out/'installer/rollback-events.xml',
                *(out/'installer'/(name+'.json') for name in STAGES)]
    if (out/'installer/rollback.log').is_file():
        receipts.append(out/'installer/rollback.log')
    verified = dict(client=build['client'], revision=inputs['revision'], candidateSha256=build['sha256'],
                    compilerArchiveSha256=inputs['cutoverInputs']['compilerArchiveSha256'], originalMsiSha256=WPF_MSI,
                    originalImage=result['stages']['rollback']['after'], guestRamMiB=ram, guestSlotAvailable=True,
                    profile=result['privateRustProfile'], actor=result['userSid'], originalProfileRetained=True,
                    receiptSha256={p.relative_to(out).as_posix(): SHA(p) for p in receipts})
    (out/'verified.json').write_text(json.dumps(verified, indent=2, sort_keys=True)+'\n', encoding='utf-8')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path)
    verify_trial(parser.parse_args().evidence)
