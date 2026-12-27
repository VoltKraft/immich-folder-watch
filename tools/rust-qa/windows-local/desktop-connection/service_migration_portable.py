"""Exercise the ordinary portable editor after uninstalling the original 1.6.3 service."""
import json
import os
from pathlib import Path
import platform
import runpy
import shutil
import subprocess
import time

HERE = Path(__file__).resolve().parent
COMMON = runpy.run_path(str(HERE/'service_migration_candidate.py'))
FIX = COMMON['FIXTURE']
STAGES = ('installed','untrusted','retired','finished')


def stage(root, seed, old, package, receipt_file):
    if FIX['digest'](old) != FIX['LEGACY']:
        raise ValueError('Expected the original Windows x64 service MSI 1.6.3.')
    receipt=json.loads(receipt_file.read_bytes())
    assert FIX['digest'](package)==receipt['packageSha256']==receipt['repeatSha256']
    directory = seed/'prototype-msi'
    directory.mkdir()
    for name in ('prototype_msi_system.py','prototype_msi_launch.ps1','service_migration.py',
                 'service_migration.ps1','service_migration_candidate.py','service_migration_portable.py','runtime_disc.py'):
        shutil.copyfile(HERE/name,directory/name)
    if (seed/'service_rdp.ps1').is_file():
        shutil.copyfile(HERE/'service_rdp_workers.py', directory/'service_rdp_workers.py')
    shutil.copyfile(old,directory/'legacy-service.msi')
    shutil.copyfile(package,directory/'portable.zip')
    shutil.copyfile(receipt_file,directory/'portable-package.json')
    (directory/'service-portable.json').write_text(json.dumps({'serviceMsiSha256':FIX['LEGACY']}))
    runpy.run_path(str(HERE/'prototype_msi_disc.py'))['create_evidence_disk'](root,directory)
    return {f.name:FIX['digest'](f) for f in directory.iterdir()}


def system_trial(system, volume):
    state, windows = system['STATE'], system['SYSTEM']
    donor = Path(os.environ['ProgramData'])/'Immich Folder Watch/config.yaml'
    original = HERE/'legacy-service.msi'
    assert not donor.exists() and FIX['ps']('service') is None and COMMON['machine_record']() is None
    assert FIX['ps']('identity')['sid']=='S-1-5-18' and FIX['digest'](original)==FIX['LEGACY']
    def publish(name, **details):
        assert COMMON['machine_record']() is None
        system['protected_result'](name,dict(stage=name,actorSid='S-1-5-18',machineRecord=None,**details),volume)
    def request(name):
        system['wait_file'](COMMON['WORK']/('msi-'+name+'.request'),550)
    def msi(action,name):
        log=state/(name+'.log')
        result=subprocess.run([windows/'msiexec.exe',action,original,'/qn','/norestart','/l*v',log],timeout=260)
        shutil.copyfile(log,volume/log.name)
        assert result.returncode==0
        return dict(exit=result.returncode,msiSha256=FIX['digest'](original),logSha256=FIX['digest'](log))
    system['wait_file'](state.parent/'vc-runtime.json')
    runtime = json.loads((state.parent/'vc-runtime.json').read_bytes())
    assert runtime['signature']=='Valid' and runtime['exitCode']==0
    shutil.copyfile(state.parent/'vc-runtime.json',volume/'runtime.json')
    installed=msi('/i','service-install')
    default=FIX['file_state'](donor)
    assert default['sha256']==FIX['DEFAULT']
    old_acl=FIX['ps']('source-acl')
    donor.write_bytes(FIX['yaml_bytes']('FromService'))
    photos=Path('C:/IFW Service Photos/FromService')
    photos.mkdir(parents=True)
    account=os.environ['COMPUTERNAME']+r'\ifw-ui'
    subprocess.run([windows/'icacls.exe', photos, '/grant', account+':(OI)(CI)M'],check=True,capture_output=True,timeout=20)
    origin=FIX['file_state'](donor)
    service=FIX['ps']('service')
    assert service['name']=='ImmichFolderWatch' and service['mode']=='Manual' and service['state']=='Stopped'
    publish('installed',msi=installed,source=origin,default=default,sourceAcl=old_acl,service=service)
    request('retire')
    removed=msi('/x','service-uninstall')
    assert FIX['ps']('service') is None and FIX['file_state'](donor)==origin and FIX['ps']('source-acl')==old_acl
    # Give only this disposable standard user a file-write ACE for the refusal control.
    # The original DACL is saved on the protected system volume and restored even on timeout.
    aclfile=state/'original-file.acl'
    subprocess.run([windows/'icacls.exe',donor.name,'/save',aclfile],cwd=donor.parent,check=True,capture_output=True,timeout=25)
    try:
        subprocess.run([windows/'icacls.exe',donor,'/grant',account+':W'],check=True,capture_output=True,timeout=20)
        writable_acl=FIX['ps']('source-acl')
        assert writable_acl[:-1]==old_acl[:-1] and writable_acl[-1]['sddl']!=old_acl[-1]['sddl']
        publish('untrusted',msi=removed,source=origin,sourceAcl=writable_acl,service=None)
        request('restore')
    finally:
        subprocess.run([windows/'icacls.exe',donor.parent,'/restore',aclfile],check=True,capture_output=True,timeout=20)
    assert FIX['ps']('source-acl')==old_acl and FIX['file_state'](donor)==origin
    publish('retired',source=origin,sourceAcl=old_acl,service=None)
    request('finished')
    assert FIX['file_state'](donor)==origin and FIX['ps']('source-acl')==old_acl
    publish('finished',source=origin,sourceAcl=old_acl,service=FIX['ps']('service'))


def user_trial(work,spec):
    (work/'install-vc-runtime.request').touch(exist_ok=False)
    state=COMMON['STATE']
    stages={}
    def stage_result(name,request=None):
        if request: (work/('msi-'+request+'.request')).touch(exist_ok=False)
        end=time.monotonic()+500
        while time.monotonic()<end:
            for path in (state/'error.txt',state.parent/'msi-task-error.txt',state.parent/'vc-runtime-error.txt'):
                if path.exists(): raise RuntimeError(path.read_text(encoding='utf-8-sig')[-1800:])
            if (state/(name+'.json')).exists():
                stages[name]=json.loads((state/(name+'.json')).read_bytes())
                return
            time.sleep(.35)
        raise TimeoutError(name)
    stage_result('installed')
    local=Path(os.environ['LOCALAPPDATA'])
    recovery=local/'IFW Service 1.6.3 Recovery'
    wpf=local/'Immich Folder Watch/config.yaml'
    selection=local/'immich-folder-watch-imports/installed-profile-v1.json'
    destination=local/'immich-folder-watch-imported'
    observers=runpy.run_path(str(HERE/'service_migration_desktop.py'))
    bundle=work/'Portable Rust Service'
    protected=COMMON['PROTECTED']
    receipt=json.loads((protected/'portable-package.json').read_bytes())
    assert receipt['revision']==spec['sourceRevision'] and FIX['digest'](protected/'portable.zip')==receipt['packageSha256']==spec['packageSha256']
    unpack=runpy.run_path(str(protected/'runtime_disc.py'))['unpack']
    unpack(protected/'portable.zip',receipt,bundle,{},launcher=True)
    editor=bundle/'immich-folder-watch.exe'
    assert (bundle/'REVISION.txt').read_text().strip()==spec['sourceRevision']
    for name,expected in spec['packageExecutables'].items(): assert FIX['digest'](bundle/name)==expected
    links=observers['shell']('shortcuts',editor,destination)['links']
    def refuse():
        assert not any(p.exists() for p in (recovery,wpf,selection,destination))
        denied=observers['invoke'](editor)
        assert denied['exit']!=0 and not any(p.exists() for p in (recovery,wpf,selection,destination))
        assert observers['shell']('shortcuts',editor,destination)['links']==links
        return denied
    active_service=refuse()
    stage_result('untrusted','retire')
    unsafe_source=refuse()
    stage_result('retired','restore')
    try:
        observations=COMMON['desktop_observations'](editor,spec)
    finally:
        stage_result('finished','finished')
    return dict(stages=stages,sourceRevision=spec['sourceRevision'],packageSha256=spec['packageSha256'],
                sha256=spec['packageExecutables'],standardUser=True,architecture=platform.machine(),
                registeredServiceRefusal=active_service,sourcePermissionRefusal=unsafe_source,**observations)


def verify(inputs,desktop,result):
    COMMON['verify_profile_guards'](inputs, result)
    if inputs.get('serviceRdpGuard'):
        runpy.run_path(str(HERE/'service_rdp.py'))['verify'](inputs, desktop, result)
    user=result['desktop']
    assert result['sourceRevision']==inputs['revision'] and result['packageSha256']==inputs['packageSha256']
    assert result['registeredServiceRefusal']['exit']!=0 and result['sourcePermissionRefusal']['exit']!=0
    assert user['identity']['sid']==desktop['sid'] and not desktop['administrator'] and user['identity']['explorer']==desktop['explorer']
    assert user['migrated']['exit']==user['repeat']['exit']==0 and user['recovery'] is None
    assert set(user['conflicts'])=={'sameBytesWithoutState','separateWpf'}
    assert all(c['result']['exit']!=0 and c['before']==c['after'] for c in user['conflicts'].values())
    assert user['settings']['mode']=='uploadNew' and user['serviceMigration'] and len(user['normalLaunches'])==2
    assert user['transfer']['upload']==user['transfer']['restart'] and user['finalCounts']['sync_entries']==1


def retrieve(root,output,required):
    dest=output/'installer'
    dest.mkdir()
    names=['started.json','preflight.json','runtime.json','service-install.log','service-uninstall.log',*(s+'.json' for s in STAGES)]
    for name in ['error.txt',*names]:
        r=subprocess.run(['mcopy','-i',root/'msi-results.fat','::'+name,dest/name],capture_output=True)
        if required and name in names and r.returncode: raise RuntimeError('Missing portable service evidence '+name)


def verify_native_outputs(directory, inputs):
    user=json.loads((directory.parent/'native-com1-result.json').read_bytes())
    if inputs.get('serviceRdpGuard'):
        adapter = json.loads((directory/'runtime.json').read_bytes())['rdpAdapter']
        assert adapter['mac'].upper() == '52-54-00-49-46-57'
        assert adapter['pnp'].upper().startswith(r'PCI\VEN_8086&DEV_10D3&')
    bootstrap=json.loads((directory/'started.json').read_bytes())
    assert bootstrap['userSid']=='S-1-5-18' and bootstrap['builderSha256']==inputs['msiBuildInputs']['service_migration_portable.py']
    assert bootstrap['scriptSha256']==inputs['msiBuildInputs']['prototype_msi_system.py']
    stages={name:json.loads((directory/(name+'.json')).read_bytes()) for name in STAGES}
    assert stages==user['stages'] and all(s['actorSid']=='S-1-5-18' and s['machineRecord'] is None for s in stages.values())
    for name,log in [('installed','service-install.log'),('untrusted','service-uninstall.log')]:
        assert stages[name]['msi']==dict(exit=0,msiSha256=FIX['LEGACY'],logSha256=FIX['digest'](directory/log))
    assert stages['installed']['source']==stages['untrusted']['source']==stages['retired']['source']==stages['finished']['source']
    assert stages['installed']['sourceAcl']==stages['retired']['sourceAcl']==stages['finished']['sourceAcl']
    assert stages['untrusted']['sourceAcl']!=stages['retired']['sourceAcl'] and stages['finished']['service'] is None
    return dict(legacyMsiSha256=FIX['LEGACY'],packageSha256=inputs['packageSha256'],source=stages['finished']['source'],
                originalAcl=stages['finished']['sourceAcl'],noMachineReceipt=True,noInstalledSuccessor=True,
                standardSid=user['desktop']['identity']['sid'],sourcePermissionRefusal=user['sourcePermissionRefusal']['exit'])
