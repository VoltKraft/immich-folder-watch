"""Compare remote dates on NTFS with FolderWatchWorker from the released Windows MSI."""
import argparse
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import zipfile


HERE = Path(__file__).resolve().parent
MSI = '419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187'
INSTALL_RECORD = 'bbfad5fa83233654b17329f2f98bcfba3b16f42918423b6af58cd73b49159d2d'
RUNTIME = 'da3947e6acbb5228e4e987c7585aa40ce2d7000856e3da0804e6ee3771e806dc'
ZONE = 'W. Europe Standard Time'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def prepare(msi, evidence, runtime, sdk, output):
    """Compile only the observer. Load the worker and its dependencies unchanged from the MSI."""
    import olefile

    assert digest(msi) == MSI and digest(evidence) == INSTALL_RECORD and digest(runtime) == RUNTIME
    output.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(evidence) as stamp:
        index = json.loads(stamp.read('evidence-hashes.json'))
        installed = []
        for leaf in ('native/payload-installed.json','native/payload-repaired.json'):
            data = stamp.read(leaf)
            assert hashlib.sha256(data).hexdigest() == index[leaf]
            installed.append(json.loads(data)['entries'])
        assert installed[0] == installed[1]
    with tempfile.TemporaryDirectory(dir=output) as temp:
        area = Path(temp).resolve()
        cab = area/'original.cab'
        with olefile.OleFileIO(msi) as ole:
            stream, = [name for name in ole.listdir() if ole.get_size(name)>1_000_000 and ole.openstream(name).read(4)==b'MSCF']
            cab.write_bytes(ole.openstream(stream).read())
        # The release is self-contained. In particular the .NET dependencies manifest
        # names the native SQLite library and the Windows-specific managed assemblies.
        members = {member: row for member, row in installed[0].items()
                   if Path(row['path']).name == row['path'] and '\\' not in row['path']
                   and (row['path'].endswith('.dll') or row['path'] in
                        ('ImmichFolderWatch.deps.json', 'ImmichFolderWatch.runtimeconfig.json'))}
        hashes = {}
        binaries = area/'members'
        binaries.mkdir()
        subprocess.run(['7z','x','-y','-bso0','-bsp0','-o'+str(binaries),cab,*members],check=True)
        for member,row in members.items():
            name = row['path']
            assert digest(binaries/member)==row['sha256'] and name not in hashes
            (binaries/member).rename(area/name)
            hashes[name] = row['sha256']
        assert {'ImmichFolderWatch.Core.dll','ImmichFolderWatch.Immich.dll','e_sqlite3.dll','SQLitePCLRaw.provider.e_sqlite3.dll'} <= hashes.keys()
        with zipfile.ZipFile(runtime) as net:
            original = {v['path']:v['sha256'] for v in installed[0].values()}
            for name in ('coreclr.dll','System.Private.CoreLib.dll','System.Text.RegularExpressions.dll'):
                leaf, = [entry for entry in net.namelist() if entry.endswith('/'+name)]
                assert hashlib.sha256(net.read(leaf)).hexdigest()==original[name]
        refs = sorted((sdk/'packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0').glob('*.dll'))
        refs += [area/n for n in ('ImmichFolderWatch.Core.dll','ImmichFolderWatch.Immich.dll',
                                  'Microsoft.Extensions.Logging.Abstractions.dll','Microsoft.Extensions.Hosting.Abstractions.dll')]
        source = HERE.parents[1]/'dotnet/OverlapReference.cs'
        observer = area/'OverlapReference.dll'
        subprocess.run([sdk/'dotnet',sdk/'sdk/10.0.401/Roslyn/bincore/csc.dll','-nologo','-deterministic','-nostdlib',
                        '-target:exe','-out:'+str(observer),*['-reference:'+str(path) for path in refs],source],check=True)
        config = area/'OverlapReference.runtimeconfig.json'
        config.write_text(json.dumps({'runtimeOptions':{'tfm':'net10.0','framework':{'name':'Microsoft.NETCore.App','version':'10.0.12'},'rollForward':'Disable'}}))
        with zipfile.ZipFile(output/'msi-worker.zip','w',zipfile.ZIP_DEFLATED) as package:
            for leaf in sorted([*hashes,observer.name,config.name]):
                package.write(area/leaf,leaf)
        evidence = {'msiSha256':MSI, 'installRecordSha256':INSTALL_RECORD, 'runtimeSha256':RUNTIME,
                    'workerArchiveSha256':digest(output/'msi-worker.zip'), 'msiFiles':hashes,
                    'observerSha256':digest(observer),'observerSourceSha256':digest(source)}
        (output/'shipping-worker.json').write_text(json.dumps(evidence,indent=2)+'\n')
    shutil.copyfile(runtime,output/'runtime.zip')


def mapped(database):
    if not database.exists():
        return set()
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro',uri=True)) as cx:
        available = cx.execute("SELECT 1 FROM sqlite_schema WHERE name='sync_entries'").fetchone()
        return {r[0] for r in cx.execute('SELECT asset_id FROM sync_entries')} if available else set()


def shipping_runner(command, peer, sessions):
    def run(config, database, env, expected_ids):
        searches = lambda: sum(kind=='list' for kind,_ in peer.events)
        before = searches()
        with subprocess.Popen([*command,config,database],env=env,encoding='utf-8',stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE) as process:
            try:
                deadline = time.monotonic()+40
                while process.poll() is None and time.monotonic()<deadline:
                    if searches()>before and mapped(database)==expected_ids:
                        break
                    time.sleep(.1)
                if process.poll() is not None:
                    raise RuntimeError(f'Shipping worker stopped at startup: {process.stderr.read()[-1200:]}')
                complete = searches() > before and mapped(database) == expected_ids
                _,errors = process.communicate('stop\n',timeout=25)
                assert process.returncode==0 and complete, (process.returncode,errors[-1400:],
                    database.is_file(),searches(),before,mapped(database))
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=10)
        sessions.append(dict(pid=process.pid,metadataRequests=searches()-before,mappedIds=sorted(mapped(database))))
    return run


@contextmanager
def historical_zone():
    tzutil = Path(os.environ['SystemRoot'])/'System32/tzutil.exe'
    previous = subprocess.check_output([tzutil,'/g'],text=True).strip()
    try:
        if previous != ZONE:
            subprocess.run([tzutil,'/s',ZONE],check=True)
        assert subprocess.check_output([tzutil,'/g'],text=True).strip()==ZONE
        yield previous
    finally:
        if previous != ZONE:
            subprocess.run([tzutil,'/s',previous],check=True)
        assert subprocess.check_output([tzutil,'/g'],text=True).strip()==previous


def native_file_times(path):
    import ctypes
    from ctypes import wintypes
    import msvcrt
    get_times = ctypes.WinDLL('kernel32',use_last_error=True).GetFileTime
    get_times.argtypes = [wintypes.HANDLE,*([ctypes.POINTER(wintypes.FILETIME)]*3)]
    created, accessed, modified = [wintypes.FILETIME() for _ in range(3)]
    with path.open('rb') as file:
        if not get_times(msvcrt.get_osfhandle(file.fileno()),*[ctypes.byref(t) for t in (created,accessed,modified)]):
            raise ctypes.WinError(ctypes.get_last_error())
    ticks = lambda t: (t.dwHighDateTime<<32)|t.dwLowDateTime
    stat = path.stat()
    result = {'creationFileTime':ticks(created),'modifiedFileTime':ticks(modified)}
    assert (ticks(created)-116444736000000000)*100==stat.st_birthtime_ns
    assert (ticks(modified)-116444736000000000)*100==stat.st_mtime_ns
    return result


def guest_trial(worker, shipping, old, previous_worker=None):
    sys.path.insert(0,str(HERE if (HERE/'remote_timestamps.py').is_file() else HERE.parents[1]))
    from remote_timestamps import observe, receiver
    import windows_guest
    pre = windows_guest.preflight()
    assert pre['filesystem']=='NTFS' and not pre['hasNetworkAdapter']
    claim = json.loads((shipping/'shipping-worker.json').read_bytes())
    assert claim['msiSha256']==MSI and claim['installRecordSha256']==INSTALL_RECORD and digest(shipping/'runtime.zip')==claim['runtimeSha256']==RUNTIME
    assert digest(shipping/'msi-worker.zip')==claim['workerArchiveSha256']
    with tempfile.TemporaryDirectory() as temp, historical_zone() as previous_zone:
        root = Path(temp)
        with zipfile.ZipFile(shipping/'runtime.zip') as archive:
            archive.extractall(root/'dotnet')
        with zipfile.ZipFile(shipping/'msi-worker.zip') as archive:
            archive.extractall(root/'msi')
        assert all(digest(root/'msi'/n)==v for n,v in claim['msiFiles'].items())
        stub = root/'msi/OverlapReference.dll'
        assert digest(stub)==claim['observerSha256']
        command = [root/'dotnet/dotnet.exe', 'exec', '--depsfile', root/'msi/ImmichFolderWatch.deps.json',
                   '--runtimeconfig', root/'msi/ImmichFolderWatch.runtimeconfig.json', stub]
        result = dict(previousZone=previous_zone,zone=ZONE,workerSha256=digest(worker),msi=claim,preflight=pre,shippingSessions=[])
        for name in ('shipping','rust'):
            folder = root/name
            with receiver() as peer:
                run = shipping_runner(command,peer,result['shippingSessions']) if name=='shipping' else None
                observed = observe(worker,folder,peer,run_shipping=run,old=old and name=='rust')
                observed['fileTimes'] = {key:native_file_times(folder/'album'/(key+'.jpg')) for key in observed['files']}
                result[name] = observed
        assert len(result['shippingSessions'])==2 and all(r['metadataRequests'] for r in result['shippingSessions'])
        assert all(result['rust']['files'][key]['sha256']==row['sha256'] for key,row in result['shipping']['files'].items())
        if not old:
            assert result['shipping']['originalRequests']==result['rust']['originalRequests'] and result['shipping']['fileTimes']==result['rust']['fileTimes']
        if previous_worker is not None:
            from remote_timestamps import observe_upgrade
            assert not old
            result['upgrade'] = observe_upgrade(previous_worker, worker, root/'upgrade', result['shipping'],
                                                read_file_times=native_file_times)
    result['zoneRestored'] = True
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='operation',required=True)
    build=sub.add_parser('prepare')
    for flag in ('msi','evidence','runtime','sdk','output'):
        build.add_argument('--'+flag,type=Path,required=True)
    trial=sub.add_parser('run')
    trial.add_argument('worker',type=Path)
    trial.add_argument('--shipping',type=Path,required=True)
    inputs=trial.add_mutually_exclusive_group()
    inputs.add_argument('--old',action='store_true')
    inputs.add_argument('--upgrade-from',type=Path)
    args=parser.parse_args()
    if args.operation=='prepare':
        prepare(args.msi.resolve(),args.evidence.resolve(),args.runtime.resolve(),args.sdk.resolve(),args.output.resolve())
    else:
        print(json.dumps(guest_trial(args.worker.resolve(strict=True),args.shipping.resolve(strict=True),args.old,
                                     args.upgrade_from.resolve(strict=True) if args.upgrade_from else None)))
