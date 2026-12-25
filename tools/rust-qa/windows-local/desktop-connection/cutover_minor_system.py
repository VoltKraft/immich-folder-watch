"""Install the exact minor update with Windows Installer on the protected disposable guest."""
import ctypes
from ctypes import wintypes
import json
import runpy
from pathlib import Path
import shutil
import subprocess
import sys


PRODUCT = '{49CDD0D7-6CB8-57BF-9755-A302B1363355}'
WORKER = '{F052FE0B-7DAC-59E6-994A-150688FA69DE}'


def build_target(here, state, volume):
    target = state/'minor'
    args = [sys.executable,'-X','utf8','-IB',here/'build.py',here/'minor.zip',here/'wix.nupkg',
            here/'util.nupkg',target,'--minor-update']
    log = volume/'minor-compile.log'
    with log.open('wb') as stream:
        subprocess.run(args,cwd=state,stdout=stream,stderr=subprocess.STDOUT,timeout=650,check=True)
    (volume/'minor').mkdir()
    for name in ('prototype.msi','build.json','wix-1.log','wix-2.log'):
        shutil.copyfile(target/name, volume/'minor'/name)
    if (here/'minor-immich-folder-watch-upgrade.exe').is_file():
        runpy.run_path(str(here/'cutover_bound_minor.py'))['seal'](target, volume)



def registration(directory):
    msi = ctypes.WinDLL('msi')
    string = wintypes.LPCWSTR
    length = ctypes.POINTER(wintypes.DWORD)
    msi.MsiGetProductInfoExW.argtypes = [string,string,wintypes.DWORD,string,wintypes.LPWSTR,length]
    msi.MsiGetComponentPathExW.argtypes = [string,string,string,wintypes.DWORD,wintypes.LPWSTR,length]
    def property_value(name):
        buf = ctypes.create_unicode_buffer(1024)
        chars = wintypes.DWORD(len(buf))
        assert msi.MsiGetProductInfoExW(PRODUCT,None,4,name,buf,ctypes.byref(chars)) == 0
        return buf.value
    path = ctypes.create_unicode_buffer(32768)
    chars = wintypes.DWORD(len(path))
    assert msi.MsiGetComponentPathExW(PRODUCT,WORKER,None,4,path,ctypes.byref(chars)) == 3
    assert Path(path.value) == directory/'immich-folder-watch-worker.exe'
    return dict(productCode=PRODUCT,version=property_value('VersionString'),packageCode=property_value('PackageCode'),
                workerComponent=WORKER,workerPath=path.value)


def update(here, state, volume, directory, source, support):
    target = state/'minor'
    package = json.loads((target/'build.json').read_bytes())
    assert source['productCode'] == PRODUCT == package['productCode'] and source['packageCode'] != package['packageCode']
    assert support['sha'](target/'prototype.msi') == package['sha256'] == package['repeatedSha256']
    for name, expected in [('minor-active',1603),('minor-rollback',1603),('minor-update',0)]:
        support['wait_file'](Path('C:/ifw-ui')/(f'msi-{name}.request'))
        before = registration(directory)
        assert before['version'] == '3.0.5' and before['packageCode'] == source['packageCode']
        log = state/(name+'.log')
        cmd = [Path('C:/Windows/System32/msiexec.exe'),'/i',target/'prototype.msi','REINSTALL=ALL','REINSTALLMODE=vamus',
               '/qn','/norestart','/l*v',log]
        if name == 'minor-rollback':
            cmd.append('IFW_ROLLBACK=1')
        probe = here/'cutover_directory_probe.py'
        bound = here/'cutover_bound_minor.py'
        if bound.is_file():
            client = runpy.run_path(str(bound))
            code = client['invoke'](name, directory, target/'prototype.msi', volume)
            if name == 'minor-rollback' and not (here/'observe-shortcut').is_file():
                assert code == 1603 and registration(directory) == before
                assert {f.name:support['sha'](f) for f in directory.iterdir() if f.is_file()} == source['files']
                client['overlap'](directory,target/'prototype.msi',volume,support['wait_file'])
                assert registration(directory) == before
                assert {f.name:support['sha'](f) for f in directory.iterdir() if f.is_file()} == source['files']
            if name == 'minor-active':
                assert code == 1
                code = subprocess.run(cmd, cwd=state, timeout=360).returncode
        elif probe.is_file():
            observed = runpy.run_path(str(probe))['exercise'](name, directory, target/'prototype.msi', log, volume)
            if name == 'minor-active':
                assert observed['directoryOpenError'] == 32
                code = subprocess.run(cmd, cwd=state, timeout=360).returncode
            else:
                code = observed['installerExit']
        else:
            code = subprocess.run(cmd,cwd=state,timeout=360).returncode
        if log.is_file():
            shutil.copyfile(log,volume/log.name)
        assert code == expected, (name, code)
        after = registration(directory)
        wanted = package if code == 0 else source
        files = {f.name:support['sha'](f) for f in directory.iterdir() if f.is_file()}
        assert after['version'] == wanted['version'] and after['packageCode'] == wanted['packageCode'], after
        assert files == wanted['files'], (name, [n for n in files if files[n]!=wanted['files'].get(n)])
        support['protected_result'](name,dict(actorSid='S-1-5-18',stage=name,exitCode=code,before=before,
                                             after=after,files=files),volume)
