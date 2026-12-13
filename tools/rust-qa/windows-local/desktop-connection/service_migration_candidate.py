"""Install the package-bound successor, then migrate and restart a standard user's service profile."""
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
FIXTURE = runpy.run_path(str(HERE/'service_migration.py'))
STAGES = ('install', 'no-backup', 'rollback', 'commit', 'uninstall')
WORK = Path('C:/ifw-ui')
STATE = Path('C:/ifw-runtime/msi-state')
PROTECTED = STATE.parent/'prototype-msi'


def stage(root, seed, package, receipt, old, sdk, extension, receipt_sha, *, connected_sample=None):
    builder = HERE.parents[1]/'prototype/msi'
    build = runpy.run_path(str(builder/'build_service_update.py'))
    approved = build['service_package']((receipt, receipt_sha))
    assert FIXTURE['digest'](package) == approved['packageSha256'] and FIXTURE['digest'](old) == FIXTURE['LEGACY']
    assert FIXTURE['digest'](sdk) == build['WIX'] and FIXTURE['digest'](extension) == build['UTIL']
    directory = seed/'prototype-msi'
    directory.mkdir()
    sources = {'new.zip':package, 'windows-package.json':receipt, 'legacy-service.msi':old, 'wix.nupkg':sdk, 'util.nupkg':extension}
    for name in ('build.py','build_service_update.py','Prototype.wxs','ServiceSuccessor.wxs','ServiceUpgradeNative.cs','service_upgrade.ps1'):
        sources[name] = builder/name
    for name in ('prototype_msi_system.py','prototype_msi_launch.ps1','service_migration.py',
                 'service_migration.ps1','service_migration_candidate.py','service_migration_operations.ps1'):
        sources[name] = HERE/name
    if connected_sample is not None:
        tls = root/'service-tls'
        runpy.run_path(str(HERE/'https_disc.py'))['make_certificates'](tls)
        (tls/'service-connected.json').write_text(json.dumps({'rootDerSha256':FIXTURE['digest'](tls/'qa-root.der')}))
        shutil.copyfile(HERE/'service_migration_connected.py',tls/'service_migration_connected.py')
        sources.update({name:tls/name for name in ('qa-root.der','service-connected.json','service_migration_connected.py')})
        sources['sample.png'] = connected_sample
    for name,path in sources.items(): shutil.copyfile(path,directory/name)
    (directory/'service-successor.json').write_text(json.dumps({'revision':approved['revision'],'receiptSha256':receipt_sha}),encoding='ascii')
    runpy.run_path(str(HERE/'prototype_msi_disc.py'))['create_evidence_disk'](root,directory)
    return {f.name:FIXTURE['digest'](f) for f in directory.iterdir()}


def helper(mode, receipt='', *, expect_failure=False):
    binary = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    cmd = [binary,'-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',PROTECTED/'service_migration_operations.ps1',mode]
    if receipt: cmd.append(receipt)
    proc = subprocess.run(cmd, capture_output=True, timeout=300)
    if expect_failure:
        if proc.returncode==0: raise RuntimeError(f'{mode} succeeded without the standard-user backup.')
        return dict(exit=proc.returncode,diagnosticSha256=hashlib.sha256(proc.stderr).hexdigest())
    if proc.returncode:
        raise RuntimeError(f'{mode} failed: {proc.stderr.decode(errors="replace")[-1700:]}')
    return json.loads(proc.stdout.decode('utf-8-sig'))


def machine_record():
    import winreg
    key = r'SOFTWARE\VoltKraft\Immich Folder Watch\ServiceUpgrade163'
    try:
        registry = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,key,0,winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
    except FileNotFoundError:
        return None
    keys = ('Predecessor','Successor','PackageCode','PackageSha256','UserSid','SourceSha256','SourceVolume','SourceFileId',
            'RecoveryVolume','RecoveryFileId','Prepared','Complete')
    result = {}
    with registry:
        for name in keys:
            try: result[name] = winreg.QueryValueEx(registry,name)[0]
            except FileNotFoundError: pass
    return result


def observe_legacy_start(windows, donor):
    start = subprocess.run([windows/'sc.exe','start','ImmichFolderWatch'],capture_output=True,timeout=55)
    observed = FIXTURE['ps']('service')
    if observed['state'] != 'Stopped':
        subprocess.run([windows/'sc.exe','stop','ImmichFolderWatch'],capture_output=True,timeout=55)
        until = time.monotonic()+35
        while FIXTURE['ps']('service')['state']!='Stopped':
            if time.monotonic()>=until: raise RuntimeError('The original service did not stop in time.')
            time.sleep(.5)
    logs = []
    for path in sorted((donor.parent/'logs').glob('immich-folder-watch-????????.log')):
        lines = path.read_text(encoding='utf-8-sig').splitlines()
        failures = [line for line in lines if '[Critical] Startup: Startup failed' in line]
        if failures:
            assert 'synthetic-key-for-local-test' not in failures[-1]
        logs.append(dict(name=path.name,sha256=FIXTURE['digest'](path),lastStartupFailure=failures[-1] if failures else None))
    return dict(exit=start.returncode,afterStart=observed,logs=logs)


def system_trial(system, volume):
    runtime_path = system['STATE'].parent/'vc-runtime.json'
    system['wait_file'](runtime_path)
    runtime = json.loads(runtime_path.read_bytes())
    assert runtime['signature']=='Valid' and runtime['exitCode']==0
    shutil.copyfile(runtime_path, volume/'runtime.json')
    if (HERE/'service-connected.json').is_file():
        connected = runpy.run_path(str(HERE/'service_migration_connected.py'))
        with connected['connected_machine_trust'](HERE):
            _system_trial(system,volume,connected)
        system['protected_result']('trust-cleanup',dict(actorSid='S-1-5-18',removed=True),volume)
    else:
        _system_trial(system,volume)


def _system_trial(system, volume, connected=None):
    state, windows = system['STATE'], system['SYSTEM']
    donor = Path(os.environ['ProgramData'])/'Immich Folder Watch/config.yaml'
    installed = Path(os.environ['ProgramFiles'])/'Immich Folder Watch Rust Successor/immich-folder-watch.exe'
    build = Path(os.environ['ProgramFiles'])/'IFW Service Trial/build'
    assert not donor.exists() and not installed.exists() and machine_record() is None
    assert FIXTURE['ps']('identity')['sid']=='S-1-5-18'
    inputs = json.loads((HERE/'service-successor.json').read_bytes())
    pin = inputs['receiptSha256']
    assert FIXTURE['digest'](HERE/'windows-package.json')==pin
    with (state/'compiler.log').open('wb') as log:
        proc = subprocess.run([sys.executable,'-X','utf8','-IB',HERE/'build_service_update.py',HERE/'new.zip',HERE/'wix.nupkg',HERE/'util.nupkg',
                               build,HERE/'windows-package.json',pin],cwd=state,stdout=log,stderr=subprocess.STDOUT,timeout=780)
    exported = volume/'new'; exported.mkdir()
    shutil.copyfile(state/'compiler.log',exported/'compiler.log')
    for f in ('prototype.msi','build.json','wix-1.log','wix-2.log'):
        if (build/f).is_file(): shutil.copyfile(build/f,exported/f)
    if proc.returncode: raise RuntimeError('The native service-successor build failed; see compiler.log.')
    receipt_sha = FIXTURE['digest'](build/'build.json')
    receipt = json.loads((build/'build.json').read_bytes())
    assert receipt['sha256']==receipt['repeatedSha256']==FIXTURE['digest'](build/'prototype.msi')
    def publish(name, **fields):
        system['protected_result'](name,dict(stage=name,actorSid='S-1-5-18',**fields),volume)
    def request(name): system['wait_file'](WORK/('msi-'+name+'.request'),550)
    def installer(action, msi, name):
        log = state/(name+'.log')
        proc = subprocess.run([windows/'msiexec.exe',action,msi,'/qn','/norestart','/l*v',log],timeout=260)
        shutil.copyfile(log,volume/log.name)
        if proc.returncode: raise RuntimeError(f'{name} returned {proc.returncode}.')
        return dict(exit=proc.returncode,msiSha256=FIXTURE['digest'](msi),logSha256=FIXTURE['digest'](log))
    original = HERE/'legacy-service.msi'; assert FIXTURE['digest'](original)==FIXTURE['LEGACY']
    setup = installer('/i',original,'old-install')
    assert FIXTURE['digest'](donor)==FIXTURE['DEFAULT']
    original_acl = FIXTURE['ps']('source-acl')
    config = FIXTURE['yaml_bytes']('FromService')
    donor.write_bytes(connected['config_bytes'](config) if connected else config)
    photos = Path('C:/IFW Service Photos/FromService')
    photos.mkdir(parents=True)
    account = os.environ['COMPUTERNAME'] + r'\ifw-ui:(OI)(CI)M'
    subprocess.run([windows/'icacls.exe', photos, '/grant', account],check=True,capture_output=True,timeout=20)
    source = FIXTURE['file_state'](donor)
    service = FIXTURE['ps']('service'); assert service['name']=='ImmichFolderWatch' and service['mode']=='Manual'
    assert FIXTURE['ps']('source-acl') == original_acl
    startup = connected['run_service'](HERE,windows,donor,photos,FIXTURE['ps']) if connected else observe_legacy_start(windows,donor)
    publish('install',msi=setup,service=service,source=source,sourceAcl=original_acl,receiptSha256=receipt_sha,legacyStart=startup)
    request('no-backup')
    denied = helper('Commit',receipt_sha,expect_failure=True)
    assert FIXTURE['ps']('service')['name']=='ImmichFolderWatch' and machine_record() is None and not installed.exists()
    assert FIXTURE['file_state'](donor)==source
    publish('no-backup',denied=denied,service=FIXTURE['ps']('service'),source=source)
    request('rollback')
    undone = helper('Rollback',receipt_sha)
    assert undone['complete'] is False and undone['oldRegistered'] is True and undone['msiExit']==1603
    assert FIXTURE['file_state'](donor)==source and FIXTURE['ps']('service')['name']=='ImmichFolderWatch' and not installed.exists()
    roll_record = machine_record(); assert roll_record['Prepared']==1 and roll_record.get('Complete',0)==0
    # The helper checks the private verbose log before returning. Publish only its digest.
    rollback_sha = FIXTURE['digest'](Path(undone['log']))
    publish('rollback',result=undone,rollbackLogSha256=rollback_sha,machineRecord=roll_record,source=source,sourceAcl=FIXTURE['ps']('source-acl'))
    request('commit')
    committed = helper('Commit',receipt_sha)
    record = machine_record()
    assert committed['complete'] and record['Complete']==1 and record['UserSid']==committed['userSid']
    assert FIXTURE['file_state'](donor)==source and FIXTURE['ps']('service') is None
    portable = json.loads((HERE/'windows-package.json').read_bytes())
    assert FIXTURE['digest'](installed)==portable['entries'][installed.name]
    publish('commit',result=committed,machineRecord=record,source=source,sourceAcl=FIXTURE['ps']('source-acl'),editorSha256=FIXTURE['digest'](installed))
    request('uninstall')
    removed = installer('/x',build/'prototype.msi','new-uninstall')
    assert not installed.exists() and FIXTURE['file_state'](donor)==source
    publish('uninstall',msi=removed,source=source,sourceAcl=FIXTURE['ps']('source-acl'),service=FIXTURE['ps']('service'))


def user_trial(work,spec):
    if (HERE/'service-connected.json').is_file():
        connected = runpy.run_path(str(HERE/'service_migration_connected.py'))
        with connected['connected_session'](HERE) as peer:
            return _user_trial(work,spec,peer)
    return _user_trial(work,spec)


def desktop_observations(editor, spec, **options):
    hashes = spec['packageExecutables']
    candidate = runpy.run_path(str(HERE/'service_migration_desktop.py'))['candidate']
    if not spec.get('serviceProfileGuards'):
        return dict(desktop=candidate(editor, hashes, **options))
    first = runpy.run_path(str(HERE/'service_migration_first_start.py'))['verify']
    repeat = runpy.run_path(str(HERE/'service_migration_repeat.py'))['verify']
    observations = first(editor, hashes, lambda: candidate(editor, hashes, **options))
    observations['loginRepair'] = repeat(editor, hashes, observations['desktop'])
    return observations


def verify_profile_guards(inputs, result):
    if inputs.get('serviceProfileGuards'):
        runpy.run_path(str(HERE/'service_migration_first_start.py'))['verify_result'](result)


def _user_trial(work,spec,peer=None):
    (work/'install-vc-runtime.request').touch(exist_ok=False)
    result = {}
    def receive(name):
        if name not in ('install','trust-cleanup'): (work/('msi-'+name+'.request')).touch(exist_ok=False)
        until = time.monotonic()+(1000 if name=='install' else 500)
        while time.monotonic()<until:
            for path in (STATE/'error.txt',STATE.parent/'msi-task-error.txt',STATE.parent/'vc-runtime-error.txt'):
                if path.exists(): raise RuntimeError(path.read_text(encoding='utf-8-sig')[-2000:])
            path = STATE/(name+'.json')
            if path.exists():
                result[name]=json.loads(path.read_bytes()); return result[name]
            time.sleep(.35)
        raise TimeoutError('No protected service upgrade result for '+name)
    if peer:
        peer.add_legacy_photo()
    receive('install')
    if peer:
        peer.check_legacy(result['install']['legacyStart'])
    observer = runpy.run_path(str(HERE/'service_migration_desktop.py'))
    local = Path(os.environ['LOCALAPPDATA'])
    backup = local/'IFW Service 1.6.3 Recovery/config.yaml'
    user_config = local/'Immich Folder Watch/config.yaml'
    destination = local/'immich-folder-watch-imported'
    selection = local/'immich-folder-watch-imports/installed-profile-v1.json'
    staged_editor = HERE/'app/immich-folder-watch.exe'
    assert FIXTURE['digest'](staged_editor)==spec['packageExecutables'][staged_editor.name]
    links_before = observer['shell']('shortcuts',staged_editor,destination)['links']
    premature = observer['invoke'](staged_editor)
    assert premature['exit']!=0 and not any(p.exists() for p in (backup,user_config,destination,selection))
    assert observer['shell']('shortcuts',staged_editor,destination)['links']==links_before
    receive('no-backup')
    saved = helper('Backup')
    assert saved['userSid']==FIXTURE['ps']('identity')['sid'] and saved['sourceSha256']==FIXTURE['digest'](backup)
    receive('rollback')
    after_rollback = observer['invoke'](staged_editor)
    assert after_rollback['exit']!=0 and not any(p.exists() for p in (user_config,destination,selection))
    receive('commit')
    editor = Path(os.environ['ProgramW6432'])/'Immich Folder Watch Rust Successor/immich-folder-watch.exe'
    try:
        observations = desktop_observations(editor, spec, recovery=backup, peer=peer)
    finally:
        receive('uninstall')
        if peer:
            cleanup=receive('trust-cleanup')
            assert cleanup['removed'] and cleanup['actorSid']=='S-1-5-18'
    if peer:
        observations['desktop']['legacyAssetId']=result['install']['legacyStart']['assetId']
    return dict(stages=result,sourceRevision=spec['sourceRevision'],packageSha256=spec['packageSha256'],sha256=spec['packageExecutables'],
                standardUser=True,architecture=platform.machine(),premature=premature,afterRollback=after_rollback,backup=saved,**observations)


def verify(inputs,desktop,result):
    verify_profile_guards(inputs, result)
    ui = result['desktop']; who = ui['identity']; assert who['sid']==desktop['sid'] and who['explorer']==desktop['explorer'] and who['session']==desktop['session']
    expected_stages = set(STAGES)
    if inputs.get('connectedService'):
        expected_stages.add('trust-cleanup')
        assert ui['legacyAssetId']==result['stages']['install']['legacyStart']['assetId']
        assert result['stages']['trust-cleanup']['removed']
    assert set(result['stages'])==expected_stages and result['packageSha256']==inputs['packageSha256']
    assert result['premature']['exit']!=0 and result['afterRollback']['exit']!=0 and ui['migrated']['exit']==ui['repeat']['exit']==0
    assert set(ui['conflicts'])=={'sameBytesWithoutState','separateWpf'} and all(c['result']['exit']!=0 and c['before']==c['after'] for c in ui['conflicts'].values())
    assert ui['settings']['mode']=='uploadNew' and ui['firstCounts']['sync_entries']==ui['afterRestarts']['sync_entries']==0 and ui['finalCounts']['sync_entries']>=1 and ui['transfer']
    assert set(ui['transfer'])=={'upload','restart'} and ui['transfer']['upload']==ui['transfer']['restart']
    assert len(ui['normalLaunches'])==2 and ui['normalLaunches'][0]['editorPid']!=ui['normalLaunches'][1]['editorPid']


def retrieve(root,output,required):
    dest=output/'installer'; (dest/'new').mkdir(parents=True)
    names=['started.json','preflight.json','runtime.json',*(s+'.json' for s in STAGES),'old-install.log','new-uninstall.log',
           *('new/'+s for s in ('build.json','prototype.msi','compiler.log','wix-1.log','wix-2.log'))]
    if 'service-connected.json' in json.loads((output/'inputs.json').read_bytes())['msiBuildInputs']:
        names.append('trust-cleanup.json')
    for name in ['error.txt',*names]:
        proc=subprocess.run(['mcopy','-i',root/'msi-results.fat','::'+name,dest/name],capture_output=True)
        if required and name in names and proc.returncode: raise RuntimeError('Missing service successor result '+name)


def verify_native_outputs(directory, inputs):
    result=json.loads((directory.parent/'native-com1-result.json').read_bytes())
    binding=json.loads((directory/'started.json').read_bytes())
    assert binding['userSid']=='S-1-5-18' and binding['builderSha256']==inputs['msiBuildInputs']['build.py']
    assert binding['scriptSha256']==inputs['msiBuildInputs']['prototype_msi_system.py']
    stages={stage:json.loads((directory/(stage+'.json')).read_bytes()) for stage in STAGES}
    if inputs.get('connectedService'):
        stages['trust-cleanup']=json.loads((directory/'trust-cleanup.json').read_bytes())
    assert stages==result['stages'] and all(s['actorSid']=='S-1-5-18' for s in stages.values())
    build=json.loads((directory/'new/build.json').read_bytes())
    if 'build_service_update.py' in inputs['msiBuildInputs']:
        assert build['serviceBuilderSha256']==inputs['msiBuildInputs']['build_service_update.py']
        assert build['builderSha256']==inputs['msiBuildInputs']['build.py']
        assert build['portableReceiptSha256']==inputs['msiBuildInputs']['windows-package.json']
    assert build['archiveSha256']==inputs['packageSha256'] and build['sha256']==build['repeatedSha256']==FIXTURE['digest'](directory/'new/prototype.msi')
    assert build['servicePredecessor']=='{6763A86C-D420-4F63-8AF1-966E66548DEA}' and stages['commit']['machineRecord']['PackageSha256']==build['sha256']
    assert stages['rollback']['result']['msiExit']==1603 and stages['commit']['machineRecord']['Complete']==1
    assert len({s['source']['fileId'] for s in stages.values() if 'source' in s})==1 and len({s['source']['sha256'] for s in stages.values() if 'source' in s})==1
    assert stages['commit']['machineRecord']['UserSid']==result['desktop']['identity']['sid']
    return dict(legacyMsiSha256=FIXTURE['LEGACY'],successorSha256=build['sha256'],packageSha256=build['archiveSha256'],
                rollback=True,commit=True,standardSid=result['desktop']['identity']['sid'],sourceFile=stages['commit']['source'],
                receiptSha256=FIXTURE['digest'](directory/'new/build.json'))
