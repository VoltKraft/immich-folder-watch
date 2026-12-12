"""Compare a released service-to-WPF upgrade and explicit migration on an isolated Windows desktop."""
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import shutil
import subprocess
import time

HERE = Path(__file__).resolve().parent
LEGACY = '70ff2813002b223a9f6a5e9f11ccc90cd8451ec9752b4b5f39c4940822b11319'
SHIPPING = '419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187'
WPF = 'b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675'
DEFAULT = 'b1db0c96be5bf38345121ac2fc67091d904be4d15ede91415256972f699276cf'
STAGES = ('service','upgraded','prepared','finished')
WORK = Path('C:/ifw-ui')
STATE = Path('C:/ifw-runtime/msi-state')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def yaml_bytes(marker):
    return (f'''# Private service migration fixture {marker}\nimmich:\n  serverApiUrl: "https://127.0.0.1:1/api"\n  apiKey: "synthetic-key-for-local-test"\nwatch:\n  sources:\n    - path: 'C:\\IFW Service Photos\\{marker}'\n      albumName: 'Legacy Album {marker}'\n      includeSubdirectories: false\n      extensions: ['.jpeg', '.png']\n      excludeDirectories: ['cache-{marker}', '**/thumbnails']\n      excludeFileNames: ['*-{marker}.jpeg', 'Thumbs.db']\n  batchIntervalSeconds: 5\n  maxBatchSize: 13\n  fileReadyTimeoutSeconds: 30\nretry:\n  maxAttempts: 5\n  baseDelayMilliseconds: 500\nlogging:\n  level: Information\n  logDirectory: 'C:\\ProgramData\\Immich Folder Watch\\logs'\n''').replace('\n','\r\n').encode('utf-8')


def ps(action, target=None):
    command=[Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe','-NoProfile','-NonInteractive','-File',HERE/'service_migration.ps1',action]
    if target is not None:
        command.append(target)
    proc=subprocess.run(command,capture_output=True,timeout=45)
    if proc.returncode:
        raise RuntimeError(f'{action} observer failed: {proc.stderr.decode(errors="replace")[-1400:]}')
    return json.loads(proc.stdout.decode('utf-8-sig'))


def file_state(path):
    if not path.exists():
        return None
    info=path.stat()
    return dict(sha256=digest(path),bytes=info.st_size,fileId=info.st_ino)


def profile():
    result=ps('profile')
    result.update(configFile=file_state(Path(result['config'])),linkFile=file_state(Path(result['startup'])),
                  dbFile=file_state(Path(result['config']).with_name('sync-state.db')))
    return result


def stage(root, seed, old, new):
    if digest(old)!=LEGACY or digest(new)!=SHIPPING:
        raise ValueError('The service test requires the two original Windows x64 release MSIs.')
    directory=seed/'prototype-msi'
    directory.mkdir()
    for name in ('prototype_msi_system.py','prototype_msi_launch.ps1','service_migration.py','service_migration.ps1'):
        shutil.copyfile(HERE/name,directory/name)
    shutil.copyfile(old,directory/'legacy-service.msi')
    shutil.copyfile(new,directory/'wpf-release.msi')
    runpy.run_path(str(HERE/'prototype_msi_disc.py'))['create_evidence_disk'](root,directory)
    return {f.name:digest(f) for f in directory.iterdir()}


def system_trial(system, volume):
    state, windows=system['STATE'],system['SYSTEM']
    publish=lambda name,fields: system['protected_result'](name,dict(stage=name,actorSid='S-1-5-18',**fields),volume)
    assert ps('identity')['sid']=='S-1-5-18'
    donor=Path(os.environ['ProgramData'])/'Immich Folder Watch/config.yaml'
    old,new=HERE/'legacy-service.msi',HERE/'wpf-release.msi'
    assert digest(old)==LEGACY and digest(new)==SHIPPING and not donor.exists() and ps('service') is None
    wpf=Path(os.environ['ProgramFiles'])/'Immich Folder Watch/bin/ImmichFolderWatch.exe'
    assert not wpf.exists()
    def install(op,msi,stage):
        dest=state/(stage+'.log')
        proc=subprocess.run([windows/'msiexec.exe',op,msi,'/qn','/norestart','/l*v',dest],timeout=260)
        shutil.copyfile(dest,volume/dest.name)
        if proc.returncode: raise RuntimeError(f'{stage} msiexec exit {proc.returncode}')
        return dict(exit=0,sha256=digest(msi),logSha256=digest(dest))
    system_before=profile()
    old_install=install('/i',old,'legacy-install')
    default=file_state(donor)
    service_before=ps('service')
    assert default['sha256']==DEFAULT and service_before['name']=='ImmichFolderWatch' and service_before['mode']=='Manual'
    assert str(donor).lower() in service_before['image'].lower()
    donor.write_bytes(yaml_bytes('FromService'))
    Path('C:/IFW Service Photos/FromService').mkdir(parents=True)
    start=subprocess.run([windows/'sc.exe','start','ImmichFolderWatch'],capture_output=True,timeout=25)
    service_started=ps('service')
    until=time.monotonic()+15
    while service_started['state'] in ('Start Pending','StartPending') and time.monotonic()<until:
        time.sleep(.5);service_started=ps('service')
    source=file_state(donor)
    publish('service',dict(legacy=old_install,defaultConfig=default,source=source,service=service_before,startExit=start.returncode,afterStart=service_started,
                            systemBefore=system_before,oldSignature=ps('signature',old),wpfMsiSignature=ps('signature',new)))
    system['wait_file'](WORK/'msi-upgraded.request',400)
    updated=install('/i',new,'wpf-upgrade')
    assert wpf.is_file() and digest(wpf)==WPF
    publish('upgraded',dict(upgrade=updated,serviceAfter=ps('service'),programDataAfter=file_state(donor),systemAfter=profile(),wpf=str(wpf),
                            wpfSha256=digest(wpf),wpfSignature=ps('signature',wpf)))
    system['wait_file'](WORK/'msi-prepared.request',400)
    after=file_state(donor)
    if not after:
        donor.parent.mkdir(exist_ok=True)
        donor.write_bytes(yaml_bytes('FromService'))
    assert digest(donor)==source['sha256']
    publish('prepared',dict(source=file_state(donor),restoredAfterActualUpgrade=after is None))
    system['wait_file'](WORK/'msi-finished.request',450)
    final=install('/x',new,'wpf-uninstall')
    publish('finished',dict(uninstall=final,sourceAfterUninstall=file_state(donor),systemAfter=profile(),serviceAfter=ps('service'),installedWpfPresent=wpf.exists()))


def user_trial(user, work, spec):
    identity=ps('identity')
    assert not identity['admin'] and identity['name'].lower().endswith('\\ifw-ui') and identity['explorer']>0
    before=profile()
    assert not before['configFile'] and not before['linkFile'] and before['sid']==identity['sid']
    def receive(name):
        if name!='service': (work/('msi-'+name+'.request')).touch(exist_ok=False)
        until=time.monotonic()+420
        while time.monotonic()<until:
            for path in (STATE/'error.txt',STATE.parent/'msi-task-error.txt'):
                if path.exists(): raise RuntimeError(path.read_text(encoding='utf-8-sig')[-1450:])
            target=STATE/(name+'.json')
            if target.is_file(): return json.loads(target.read_bytes())
            time.sleep(.3)
        raise TimeoutError('No protected service-migration stage: '+name)
    phases={}
    for stage_name in ('service','upgraded'):
        phases[stage_name]=receive(stage_name)
    native=profile()
    phases['prepared']=receive('prepared')
    wpf=Path(phases['upgraded']['wpf'])
    assert digest(wpf)==WPF
    cfg,link=Path(native['config']),Path(native['startup'])
    if native['configFile']:
        assert cfg.read_bytes()==yaml_bytes('FromService')
        cfg.unlink()
    if native['linkFile']:
        assert Path(native['target'])==wpf and native['arguments']=='--autostart'
        link.unlink()
    def migrate():
        proc=subprocess.run([wpf,'--migrate-legacy-user'],cwd=wpf.parent,timeout=40)
        assert proc.returncode==0
        result=profile(); result['exitCode']=proc.returncode
        return result
    first=migrate()
    assert cfg.read_bytes()==yaml_bytes('FromService') and Path(first['target'])==wpf and first['arguments']=='--autostart'
    cfg.write_bytes(yaml_bytes('ExistingUser'))
    existing=file_state(cfg)
    link.unlink()
    second=migrate()
    assert second['configFile']==existing and Path(second['target'])==wpf and second['arguments']=='--autostart'
    phases['finished']=receive('finished')
    return dict(identity=identity,userBefore=before,userAfterMsi=native,explicitEmpty=first,existingBefore=existing,explicitExisting=second,stages=phases,
                sourceRevision=spec['sourceRevision'],sha256=spec['packageExecutables'],standardUser=True,architecture=platform.machine(),
                testedRuntime='original WPF 3.0.4; Rust candidate staged only')


def verify(inputs,desktop,result):
    p=result['stages']; user=result['identity']; assert set(p)==set(STAGES) and user['sid']==desktop['sid'] and user['session']==desktop['session'] and user['explorer']==desktop['explorer'] and not user['admin']
    assert all(v['actorSid']=='S-1-5-18' for v in p.values()) and p['service']['legacy']['sha256']==LEGACY and p['upgraded']['upgrade']['sha256']==SHIPPING
    assert p['service']['defaultConfig']['sha256']==DEFAULT and p['service']['source']['sha256']==hashlib.sha256(yaml_bytes('FromService')).hexdigest()
    assert p['upgraded']['wpfSha256']==WPF and p['upgraded']['serviceAfter'] is None
    assert p['finished']['serviceAfter'] is None and not p['finished']['installedWpfPresent']
    assert result['explicitEmpty']['configFile']['sha256']==p['prepared']['source']['sha256']
    assert result['existingBefore']==result['explicitExisting']['configFile'] and result['existingBefore']['sha256']==hashlib.sha256(yaml_bytes('ExistingUser')).hexdigest()
    for name in ('explicitEmpty','explicitExisting'):
        d=result[name];assert d['exitCode']==0 and d['arguments']=='--autostart' and d['target'].lower()==p['upgraded']['wpf'].lower() and d['sid']==user['sid']


def retrieve(root,output,required):
    dest=output/'installer'; dest.mkdir()
    names=['started.json','preflight.json',*(s+'.json' for s in STAGES),'legacy-install.log','wpf-upgrade.log','wpf-uninstall.log']
    for name in ['error.txt',*names]:
        r=subprocess.run(['mcopy','-i',root/'msi-results.fat','::'+name,dest/name],capture_output=True)
        if required and name in names and r.returncode: raise RuntimeError('Missing service-migration result '+name)


def verify_native_outputs(directory, inputs):
    user=json.loads((directory.parent/'native-com1-result.json').read_bytes())
    binding=json.loads((directory/'started.json').read_bytes())
    assert binding['userSid']=='S-1-5-18' and binding['builderSha256']==inputs['msiBuildInputs']['service_migration.py']
    assert binding['scriptSha256']==inputs['msiBuildInputs']['prototype_msi_system.py']
    stages={n:json.loads((directory/(n+'.json')).read_bytes()) for n in STAGES}; assert user['stages']==stages
    for stage,key,name in [('service','legacy','legacy-install.log'),('upgraded','upgrade','wpf-upgrade.log'),('finished','uninstall','wpf-uninstall.log')]:
        assert stages[stage][key]['exit']==0 and stages[stage][key]['logSha256']==digest(directory/name)
    return dict(legacyMsiSha256=LEGACY,wpfMsiSha256=SHIPPING,wpfExeSha256=WPF,sourceSha256=stages['service']['source']['sha256'],
                standardSid=user['identity']['sid'],directReferenceBothDestinations=True,originalsAndActivity=True)
