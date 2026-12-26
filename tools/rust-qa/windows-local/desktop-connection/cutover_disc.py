"""Private MSI cutover media and independent replay of the system and user receipts."""
import hashlib
import json
from pathlib import Path, PureWindowsPath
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
RUST = runpy.run_path(str(HERE/'cutover_rust.py'))
stage_rust = RUST['stage']


def check_package(checksum, installed_profile):
    packages = runpy.run_path(str(BUILDER/'build.py'))['SUCCESSOR_PACKAGES']
    if checksum not in packages or installed_profile != (checksum != PACKAGE):
        raise ValueError('The selected cutover mode requires its pinned successor archive.')
    return packages[checksum][1]


def stage_client(client_archive, directory, prefix=''):
    origin = json.loads(client_archive.with_name('origin.json').read_bytes())
    if (origin['workflow'] != '.github/workflows/rust-windows-x64-build.yaml'
            or origin['archiveSha256'] != SHA(client_archive)):
        raise ValueError('The compiler ZIP differs from its verified GitHub origin.')
    with zipfile.ZipFile(client_archive) as source:
        if sorted(source.namelist()) != sorted((UPGRADE, 'build.json')):
            raise ValueError('Unexpected compiler ZIP members')
        info = json.loads(source.read('build.json'))
        data = source.read(UPGRADE)
        if (info['target'] != 'x86_64-pc-windows-msvc' or hashlib.sha256(data).hexdigest() != info['sha256']
                or info['revision'] != origin['revision'] or info['sha256'] != origin['sha256']):
            raise ValueError('Invalid native installer client compiler receipt.')
        (directory/(prefix+UPGRADE)).write_bytes(data)
        (directory/(prefix+'client-build.json')).write_bytes(source.read('build.json'))
    return origin


def stage(root, seed, package, client_archive, sdk, extension, shipping, *, installed_profile=False, minor_update=None, minor_guard_probe=False, minor_guard_client=None, minor_shortcut_starts=False):
    checksum = SHA(package)
    revision = check_package(checksum, installed_profile)
    files = {'release.msi': shipping, 'new.zip': package, 'wix.nupkg': sdk, 'util.nupkg': extension,
             'prototype_msi_system.py': HERE/'cutover_system.py', 'msi_support.py': HERE/'prototype_msi_system.py',
             'cutover_events.py': HERE/'cutover_events.py',
             'prototype_msi_launch.ps1': HERE/'prototype_msi_launch.ps1'}
    for n in ('build.py', 'seal_client.py', 'ShippingSuccessor.wxs', 'Prototype.wxs'):
        files[n] = BUILDER/n
    expected = {**SUPPORT['EXPECTED'], 'release.msi': WPF_MSI, 'new.zip': checksum}
    directory = seed/'prototype-msi'
    directory.mkdir()
    origin = stage_client(client_archive, directory)
    if installed_profile:
        (directory/'installed-profile').write_text(revision+'\n', encoding='ascii')
    for name, source in files.items():
        dest = directory/name
        shutil.copyfile(source, dest)
        if name in expected and SHA(dest) != expected[name]:
            raise ValueError(f'Unexpected cutover input {name}')
    minor = {}
    if minor_update:
        target, archived = minor_update
        pins = runpy.run_path(str(BUILDER/'build.py'))['MINOR_PACKAGES']
        target_hash = SHA(target)
        if target_hash not in pins or not installed_profile:
            raise ValueError('Expected the verified 3.0.6 target package and a guarded 3.0.5 source.')
        old = archived/'build.json'
        if SHA(old) != '33c94cfaaa379019e065a9614f7e73c7058435d5f37e970662bfd7cacb21be83':
            raise ValueError('The installed profile requires its archived 3.0.5 MSI receipt.')
        facts = json.loads(old.read_bytes())
        if (facts['archiveSha256'] != checksum or SHA(archived/'prototype.msi') != facts['sha256']
                or SHA(archived/UPGRADE) != facts['client']['sealedSha256']
                or facts['client']['unsealedSha256'] != origin['sha256']):
            raise ValueError('The original MSI, client or portable archive differs from the original guest.')
        for name in ('prototype.msi', UPGRADE, 'build.json', 'wix-1.log', 'wix-2.log'):
            shutil.copyfile(archived/name, directory/('prior-'+name))
        shutil.copyfile(target, directory/'minor.zip')
        shutil.copyfile(BUILDER/'RustMinorUpdate.wxs', directory/'RustMinorUpdate.wxs')
        shutil.copyfile(HERE/'cutover_minor_system.py', directory/'cutover_minor_system.py')
        minor['minorUpdate'] = dict(sourceMsiSha256=facts['sha256'], sourcePackageCode=facts['packageCode'],
                                    targetArchiveSha256=target_hash, targetRevision=pins[target_hash][1])
        if minor_guard_probe:
            guard = HERE/'cutover_directory_probe.py'
            shutil.copyfile(guard, directory/guard.name)
            minor['minorUpdate']['directoryProbe'] = SHA(guard)
        if minor_shortcut_starts:
            (directory/'observe-shortcut').touch(exist_ok=False)
            minor['minorUpdate']['shortcutStarts'] = True
        if minor_guard_client:
            minor['minorUpdate']['boundClient'] = stage_client(minor_guard_client, directory, 'minor-')
            for name in ('cutover_bound_minor.py', 'cutover_directory_probe.py'):
                shutil.copyfile(HERE/name, directory/name)
    SUPPORT['create_evidence_disk'](root, directory)
    return dict(clientRevision=origin['revision'], compilerArchiveSha256=origin['archiveSha256'],
                compilerRun=origin['run'], compilerArtifact=origin['artifact'],
                files={x.name: SHA(x) for x in directory.iterdir()}, **minor)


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
    local = ('prototype_msi_user.ps1', 'prototype_msi_user.py', 'cutover_user.py', 'cutover_profile.py', 'cutover_minor_user.py')
    for src, name in [(HERE/n,n) for n in local] + [
        (REPO/'tools/rust-qa/prototype/shipping-handover/windows/launch_controls.ps1','launch_controls.ps1')]:
        shutil.copyfile(src, job/name)
        files[name] = SHA(job/name)
    paths = ['packaging/windows/Test-InstalledUpgrade.ps1','tools/rust-qa/windows-msi-interop/reverse/quit-source.ps1',
             *('tools/rust-qa/prototype/'+n for n in ('worker_flow.py','windows_guest.py','windows_editor.py',
               *('shipping-handover/windows/'+file for file in ('import_trial.py','quit.ps1','guided_import.py',
                                                                  'guided_import.ps1','fresh_guided.py','launch_controls.ps1'))))]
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
    if inputs.get('installedProfile'):
        verify_profile(result)
        return
    assert result['firstRustTransfer']==result['rustRestart'] and result['rustRestart']['rows'][0][2]=='msi-photo-1'
    assert len(result['installedSessions'])==2 and all(r['quit'] for r in result['installedSessions'])
    assert result['installedSessions'][0]['editorPid']!=result['installedSessions'][1]['editorPid']


def verify_profile(result):
    g = result['guardedImport']
    assert 'MSI' in result['wpfInstalledImportRefusal'] and 'uninstall' in result['wpfInstalledImportRefusal']
    source, dest = PureWindowsPath(g['source']), PureWindowsPath(g['destination'])
    assert source == PureWindowsPath(g['offer']['source']) and dest == PureWindowsPath(g['offer']['destination'])
    assert source != dest and dest == PureWindowsPath(result['privateRustProfile'])
    assert source != PureWindowsPath(g['movedOriginal']) and result['shippingFiles'] == g['originalFiles']
    assert result['shippingMediaId'] == g['original']['ntfsId']
    assert result['shippingUploads'] == [g['original']['sha256']]
    rows = g['rows']
    assert rows['sync_entries'][:-1] == result['shippingRows']['sync_entries']
    assert rows['sync_entries'][-1]['asset_id'] == 'guided-rust-asset'
    assert rows['sync_entries'][-1]['relative_path'] == PureWindowsPath(g['transfer']['path']).name
    assert g['nextClock'] == rows['sync_account_status'][0]['last_successful_sync_utc']
    assert g['firstClock'] == result['shippingRows']['sync_account_status'][0]['last_successful_sync_utc'] < g['nextClock']
    expected = hashlib.sha256(b'\xff\xd8new original after the guided WPF import\xff\xd9').hexdigest()
    assert g['uploads'] == 1 and g['uploadSha256'] == g['transfer']['sha256'] == expected
    assert all(word in g['independentRefusal'].lower() for word in ('registered', 'worker'))
    first, second = g['sessions']
    assert first['prompt']['source'] == str(source) and first['prompt']['destination'] == str(dest)
    assert first['case'] == 'confirm' and second['case'] == 'reopen'
    assert first['clock'].endswith(g['firstClock']) and second['clock'].endswith(g['nextClock'])
    assert '1 uploaded' in first['newScan'] and '0 uploaded' in second['initialScan'] and '2 unchanged' in second['initialScan']
    assert all(v['exit'] == 0 and g['claimSha256'] in v['watcher']['command'] for v in (first,second))
    guard = g['guard']
    if result['sourceRevision'] == RUST['REVISION']:
        runpy.run_path(str(HERE/'prototype_msi_user.py'))['verify_inventory'](guard['session'], 2)
    assert len({first['pid'], second['pid'], guard['session']['editorPid']}) == 3 and guard['session']['quit']
    assert guard['session']['clockLabel'].endswith(g['nextClock']) and PureWindowsPath(guard['session']['profile']) == dest
    digest = result['shippingFiles']['config.yaml'][1]
    assert guard['held'] == guard['heldAfterDowngrade'] == {'Read':32,'Write':32,'sha256':digest}
    assert guard['released'] == {'Read':0,'Write':0,'sha256':digest}
    retained = guard['retainedWpf']
    assert retained['sha256'] == WPF and retained['uploadCountBefore'] == retained['uploadCountAfter'] == 1
    assert retained['sharing'] == guard['held'] and retained['pid'] == retained['quit']['pid']
    assert retained['hwnd'] == retained['quit']['root'] and 'nativeMouseClick' in retained['quit']['interaction']
    assert PureWindowsPath(retained['app']).parts[-2:] == ('retained-wpf','ImmichFolderWatch.exe')
    assert guard['downgrade']['exitCode'] == 1603 and guard['downgrade']['productStates'] == [-1,5]
    assert guard['downgrade']['files'] == result['stages']['commit']['files'] and guard['downgrade']['detected']
    assert g['reinstall']['afterRemoval'] == [-1,-1] and g['reinstall']['productStates'] == [5,-1]
    assert g['reinstall']['image']['sha256'] == WPF and g['reinstall']['releaseSha256'] == WPF_MSI
    assert g['exported']['configSha256'] == digest and PureWindowsPath(g['exported']['directory']).parent == dest
    if 'minorUpdate' in g:
        verifier = runpy.run_path(str(HERE/'cutover_minor_verify.py'))
        rows = verifier['profile_after_update'](g)
        assert g['exported']['lastSuccessfulSync'] == verifier['account_clock'](rows)
    visit = g['returnedWpf']
    reopened = g['reopenedWpf']
    assert visit['before'] == rows and visit['after'] == reopened['before'] == reopened['after'] and not reopened['uploads']
    witness = hashlib.sha256(b'third original uploaded only by the reinstalled .NET worker\n').hexdigest()
    assert visit['uploads'] == [witness] and visit['after']['sync_entries'][:-1] == rows['sync_entries']
    assert visit['after']['sync_entries'][-1]['asset_id'] == 'after-return-id'
    assert visit['after']['sync_account_status'][0]['last_successful_sync_utc'] > rows['sync_account_status'][0]['last_successful_sync_utc']
    assert (visit['ui']['pid'], visit['ui']['created']) != (reopened['ui']['pid'], reopened['ui']['created'])
    for session in (visit['ui'], reopened['ui']):
        assert session['visibleClock']['text'] == session['visibleClock']['expected']
        assert session['visibleClock']['pid'] == session['pid'] and session['visibleClock']['hwnd'] == session['root']
        assert 'queued 0 changed file(s)' in session['initialScan']


def retrieve(root, out, required):
    disk=root/'msi-results.fat'
    dest=out/'installer'
    dest.mkdir()
    results=['started.json','runtime.json','compile.log','direct.log','shipping-install.log','rollback-events.xml',
             'candidate/build.json','candidate/prototype.msi','candidate/'+UPGRADE,
             *(v+'.json' for v in STAGES)]
    if not json.loads((out/'inputs.json').read_bytes()).get('rustCutover'):
        results.extend(('candidate/wix-1.log','candidate/wix-2.log'))
    if json.loads((out/'inputs.json').read_bytes()).get('installedProfile'):
        results.extend(('downgrade.json','downgrade.log','return.json','successor-uninstall.log','shipping-return.log'))
    pins = json.loads((out/'inputs.json').read_bytes())['cutoverInputs'].get('minorUpdate')
    if pins:
        results.extend('minor/'+n for n in ('build.json','prototype.msi','wix-1.log','wix-2.log'))
        results.extend('minor-'+stage+'.json' for stage in ('active','rollback','update'))
        results.append('minor-active.log')
        if 'boundClient' in pins:
            results.extend(('minor/'+UPGRADE, 'minor/client.json'))
            if not pins.get('shortcutStarts'):
                results.append('minor-bound-observation.json')
            results.extend('minor-'+stage+suffix for stage in ('active','rollback','update')
                           for suffix in ('-client.json','-events.xml'))
        else:
            results.extend(('minor-rollback.log','minor-update.log'))
        if 'directoryProbe' in pins:
            results.extend('minor-'+stage+'-directory-probe.json' for stage in ('active','rollback','update'))
    failures=[]
    for name in [*results, 'error.txt', 'rollback.log', 'rollback-unconfirmed.log',
                 'minor-overlap-client.json', 'minor-overlap-events.xml']:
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
    assert build['archiveSha256']==inputs['packageSha256']
    if inputs.get('rustCutover'):
        RUST['verify'](dest, inputs, build)
    else:
        assert build['revision'] == inputs['revision'] == check_package(inputs['packageSha256'], bool(inputs.get('installedProfile')))
    if inputs.get('installedProfile'):
        g = native['guardedImport']
        assert json.loads((dest/'downgrade.json').read_bytes()) == g['guard']['downgrade']
        assert json.loads((dest/'return.json').read_bytes()) == g['reinstall']
        log = (dest/'downgrade.log').read_bytes()
        decoded = log.decode('utf-16' if log.startswith((b'\xff\xfe',b'\xfe\xff')) else 'cp1252', errors='replace')
        assert all(line in decoded for line in g['guard']['downgrade']['detected'])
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
    if not inputs.get('rustCutover'):
        SUPPORT['read_cabinet'](dest/'candidate/prototype.msi',build['files'])
    minor_update = 'minorUpdate' in inputs['cutoverInputs']
    assert minor_update == ('minorUpdate' in native.get('guardedImport', {}))
    if minor_update:
        verifier = runpy.run_path(str(HERE/'cutover_minor_verify.py'))
        verifier['verify_installer'](dest, inputs, native, build, SHA, SUPPORT['read_cabinet'])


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
    if inputs.get('installedProfile'):
        receipts.extend(out/'installer'/name for name in ('downgrade.json','downgrade.log','return.json',
                                                           'successor-uninstall.log','shipping-return.log'))
    if 'minorUpdate' in inputs['cutoverInputs']:
        minor = runpy.run_path(str(HERE/'cutover_minor_verify.py'))
        receipts.extend(out/'installer'/(stage+'.json') for stage, _ in minor['STAGES'])
        receipts.extend(sorted((out/'installer').glob('minor-*.log')))
        receipts.extend(sorted((out/'installer').glob('minor-*-directory-probe.json')))
        if 'boundClient' in inputs['cutoverInputs']['minorUpdate']:
            receipts.extend(sorted((out/'installer').glob('minor-*-client.json')))
            receipts.extend(sorted((out/'installer').glob('minor-*-events.xml')))
            receipts.extend((out/'installer/minor'/UPGRADE, out/'installer/minor/client.json'))
            if not inputs['cutoverInputs']['minorUpdate'].get('shortcutStarts'):
                receipts.append(out/'installer/minor-bound-observation.json')
        receipts.extend(out/'installer/minor'/name for name in ('build.json','prototype.msi','wix-1.log','wix-2.log'))
    compiler = 'compilerArchiveSha256'
    if inputs.get('rustCutover'):
        compiler = 'compilerReceiptSha256'
        receipts.extend(out/'installer'/name for name in ('started.json', 'runtime.json', 'compile.log',
                         'direct.log', 'shipping-install.log', 'candidate/build.json'))
    verified = dict(client=build['client'], revision=inputs['revision'], candidateSha256=build['sha256'],
                    **{compiler: inputs['cutoverInputs'][compiler]}, originalMsiSha256=WPF_MSI,
                    originalImage=result['stages']['rollback']['after'], guestRamMiB=ram, guestSlotAvailable=True,
                    profile=result['privateRustProfile'], actor=result['userSid'], originalProfileRetained=True,
                    receiptSha256={p.relative_to(out).as_posix(): SHA(p) for p in receipts})
    if 'minorUpdate' in inputs['cutoverInputs']:
        successor = json.loads((out/'installer/minor/build.json').read_bytes())
        profile = result['guardedImport']
        verified['minorUpdate'] = {
            'from': {key: build[key] for key in ('version', 'revision', 'packageCode', 'sha256')},
            'to': {key: successor[key] for key in ('version', 'revision', 'packageCode', 'sha256')},
            'assetIdsAfterUpdate': [row['asset_id'] for row in profile['minorUpdate']['restart']['sync_entries']],
            'assetIdsAfterReturn': [row['asset_id'] for row in profile['reopenedWpf']['after']['sync_entries']],
        }
        if inputs['cutoverInputs']['minorUpdate'].get('shortcutStarts'):
            verified['minorUpdate']['shortcutStarts'] = {
                stage: dict(attempt, transaction=minor['verify_shortcut'](out/'installer', stage, attempt, result))
                for stage, attempt in profile['minorUpdate']['shortcutStarts'].items()
            }
        elif 'boundClient' in inputs['cutoverInputs']['minorUpdate']:
            observed = profile['minorUpdate']['boundOverlap']
            verified['minorUpdate']['concurrentLaunch'] = observed
    (out/'verified.json').write_text(json.dumps(verified, indent=2, sort_keys=True)+'\n', encoding='utf-8')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path)
    verify_trial(parser.parse_args().evidence)
