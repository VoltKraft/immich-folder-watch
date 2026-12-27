"""Install the private message resource and observe actual worker events on one disposable Windows x64 desktop."""
import ctypes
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


if not __debug__:
    raise RuntimeError('MSI observer assertions require Python without optimization.')


HERE = Path(__file__).resolve().parent
DLL = 'ImmichFolderWatchMessages.dll'
SOURCE = 'Immich Folder Watch Rust'
CHANNEL = 'Immich Folder Watch'
COMPONENT = '{6F1882D0-CAD8-5D56-A7DD-FD0641674E2F}'
WPF_COMPONENT = '{A2F6C5E1-3DB0-4F8A-9C7B-2D8B1C1F4E40}'
PRODUCT = '{9015D383-314B-5531-824A-48CD9A7CDEEC}'
WPF_PRODUCT = '{50554B02-DB63-4388-A959-8F0B25856F5A}'
WPF_SHA = '419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187'
STAGES = ('install', 'repair', 'wpf-install', 'rust-uninstall', 'rust-return', 'wpf-uninstall', 'uninstall')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def stage(root, seed, package, sdk, extension, messages, compiler, shipping_msi):
    builder = HERE.parents[1]/'prototype/msi'
    config = runpy.run_path(str(builder/'build.py'))
    package_hash = sha(package)
    approved = config['EVENT_PACKAGES'].get(package_hash)
    if not approved:
        raise ValueError('The event-source trial requires the exact new portable archive.')
    expected = {'wix.nupkg':config['WIX'], 'util.nupkg':config['UTIL'], 'shipping.msi':WPF_SHA,
                DLL:approved['dllSha256'], 'message-compiler.json':approved['compilerSha256'], 'new.zip':package_hash}
    files = {'new.zip':package, 'wix.nupkg':sdk, 'util.nupkg':extension, 'shipping.msi':shipping_msi,
             DLL:messages, 'message-compiler.json':compiler}
    for name in ('Prototype.wxs','NativeEventLog.wxs','build.py'):
        files[name] = builder/name
    for name in ('prototype_msi_events.py','prototype_msi_event_read.ps1','prototype_msi_system.py','prototype_msi_launch.ps1'):
        files[name] = HERE/name
    directory = seed/'prototype-msi'
    directory.mkdir()
    for name, source in files.items():
        dest = directory/name
        shutil.copyfile(source, dest)
        if name in expected and sha(dest) != expected[name]:
            raise ValueError('Unexpected event-source input: ' + name)
    config['check_event_resource']((directory/DLL, directory/'message-compiler.json'), approved)
    runpy.run_path(str(HERE/'prototype_msi_disc.py'))['create_evidence_disk'](root, directory)
    return {entry.name:sha(entry) for entry in directory.iterdir()}


def powershell(action, after=0):
    command = [Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe',
               '-NoLogo', '-NoProfile', '-NonInteractive', '-File', HERE/'prototype_msi_event_read.ps1', action, str(after)]
    status = subprocess.run(command, capture_output=True, timeout=145 if action == 'viewer' else 30)
    if status.returncode:
        raise RuntimeError(f'{action} observer: {status.stderr.decode(errors="replace")[-1700:]}')
    return json.loads(status.stdout.decode('utf-8-sig'))


def clients(component):
    out = []
    msi = ctypes.WinDLL('msi')
    for index in range(32):
        buf = ctypes.create_unicode_buffer(39)
        code = msi.MsiEnumClientsW(component, index, buf)
        if code in (259,1607):
            return sorted(out)
        if code:
            raise OSError(code, 'MsiEnumClientsW')
        out.append(buf.value.upper())
    raise RuntimeError('Unexpected component client count in the fresh guest.')


def format_from_installed_resource(path):
    """Ask Win32 to format event 1 using only the installed data module."""
    api = ctypes.WinDLL('kernel32', use_last_error=True)
    pointer = ctypes.c_void_p
    api.LoadLibraryExW.argtypes = [ctypes.c_wchar_p, pointer, ctypes.c_uint32]
    api.LoadLibraryExW.restype = pointer
    api.FormatMessageW.argtypes = [ctypes.c_uint32, pointer, ctypes.c_uint32, ctypes.c_uint32,
                                   ctypes.c_wchar_p, ctypes.c_uint32, pointer]
    api.FreeLibrary.argtypes = [pointer]
    module = api.LoadLibraryExW(str(path), None, 0x02 | 0x20)
    if not module:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        phrase = ctypes.create_unicode_buffer('Native event resource: Grüße 二')
        parts = (pointer * 1)(ctypes.cast(phrase, pointer).value)
        output = ctypes.create_unicode_buffer(512)
        length = api.FormatMessageW(0x0800 | 0x2000, module, 1, 0x0409, output, len(output), parts)
        if not length:
            raise ctypes.WinError(ctypes.get_last_error())
        assert output.value.rstrip('\r\n') == phrase.value
        return dict(module=path.name,sha256=sha(path),eventId=1,locale=0x0409,text=output.value.rstrip('\r\n'))
    finally:
        api.FreeLibrary(module)


def system_trial(system, volume):
    state, runtime = system['STATE'], system['RUNTIME']
    wait = system['wait_file']
    wait(runtime/'vc-runtime.json')
    vc = read(runtime/'vc-runtime.json')
    assert vc['signature'] == 'Valid' and vc['exitCode'] == 0
    shutil.copyfile(runtime/'vc-runtime.json', volume/'runtime.json')
    assert sha(HERE/'shipping.msi') == WPF_SHA
    dest = state/'new'
    with (state/'compiler.log').open('wb') as log:
        proc = subprocess.run([sys.executable,'-X','utf8','-IB',HERE/'build.py',HERE/'new.zip',HERE/'wix.nupkg',
                               HERE/'util.nupkg',dest,'--event-resource',HERE/DLL,HERE/'message-compiler.json'],
                              cwd=state, stdout=log, stderr=subprocess.STDOUT, timeout=780)
    export = volume/'new'
    export.mkdir()
    shutil.copyfile(state/'compiler.log', export/'compiler.log')
    for file in ('prototype.msi','build.json','wix-1.log','wix-2.log'):
        if (dest/file).is_file():
            shutil.copyfile(dest/file, export/file)
    if proc.returncode:
        raise RuntimeError('Local reproducible event-source MSI build failed; see returned compiler.log.')
    build = read(dest/'build.json')
    assert sha(dest/'prototype.msi') == build['sha256'] == build['repeatedSha256']
    resource = Path(os.environ['CommonProgramFiles'])/'Immich Folder Watch'/DLL
    first = powershell('registration')
    assert first['rust'] is None and first['wpf'] is None and not resource.exists()
    assert not clients(COMPONENT) and not clients(WPF_COMPONENT)
    original_wpf = None
    log_path = None
    log_id = None
    for phase in STAGES:
        if phase != 'install':
            wait(Path('C:/ifw-ui')/('msi-'+phase+'.request'), 300)
        if phase == 'repair':
            assert sha(resource) == sha(HERE/DLL)
            resource.unlink()
            assert not resource.exists()
        is_wpf = phase in ('wpf-install','wpf-uninstall')
        msi = HERE/'shipping.msi' if is_wpf else dest/'prototype.msi'
        action = '/famus' if phase == 'repair' else '/x' if phase in ('rust-uninstall','wpf-uninstall','uninstall') else '/i'
        report = state/(phase+'.log')
        result = subprocess.run([system['SYSTEM']/'msiexec.exe',action,msi,'/qn','/norestart','/l*v',report],
                                cwd=state,timeout=240)
        shutil.copyfile(report,volume/report.name)
        if result.returncode:
            raise RuntimeError(f'{phase} returned {result.returncode}.')
        rust_present = phase not in ('rust-uninstall','uninstall')
        wpf_present = phase in ('wpf-install','rust-uninstall','rust-return')
        current = powershell('registration')
        dll_hash = sha(resource) if resource.exists() else None
        assert dll_hash == (build['eventMessages']['sha256'] if rust_present else None), (phase,dll_hash)
        rust_clients, wpf_clients = clients(COMPONENT), clients(WPF_COMPONENT)
        assert rust_clients == ([PRODUCT] if rust_present else []) and wpf_clients == ([WPF_PRODUCT] if wpf_present else [])
        if rust_present:
            assert current['rust']['values'] == {'EventMessageFile':['String',str(resource)],'TypesSupported':['DWord',7]}, current
        else:
            assert not (current['rust'] or {}).get('values')
        if phase == 'repair':
            log_path = Path(current['logFile'])
            assert log_path.is_absolute() and log_path.exists()
            log_id = log_path.stat().st_ino
            assert log_id != 0
        if log_path is not None:
            assert log_path.stat().st_ino == log_id, (phase,log_path)
        if phase == 'wpf-install':
            original_wpf = current
            assert current['wpf']['values']['EventMessageFile'] == [
                'ExpandString',r'%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\EventLogMessages.dll']
            assert current['wpf']['values']['TypesSupported'] == ['DWord',7]
        if wpf_present:
            assert current['wpf'] == original_wpf['wpf'] and current['channel'] == original_wpf['channel']
        if not wpf_present:
            assert not (current['wpf'] or {}).get('values')
        detail = dict(stage=phase, actorSid='S-1-5-18', exitCode=result.returncode, msiSha256=sha(msi),
                      registration=current, rustClients=rust_clients, wpfClients=wpf_clients, resourceSha256=dll_hash,
                      eventFile=str(log_path) if log_path is not None else None, eventFileId=log_id)
        if phase == 'install':
            detail['beforeRegistration'] = first
            detail['osFrameworkMessageFilePresent'] = (Path(os.environ['SystemRoot'])
                    / 'Microsoft.NET/Framework64/v4.0.30319/EventLogMessages.dll').is_file()
        system['protected_result'](phase, detail, volume)


def render_pair(rows):
    selected = []
    for event_id, verb in ((3,'started'),(4,'stopped')):
        content = f'Category: Worker\r\nEventId: {event_id}\r\n\r\nFolder monitoring {verb}.'
        found = [row for row in rows if row['provider'] == SOURCE and row['id'] == 1
                 and row['level'] == 4 and row['insertions'] == [content+'\r\n']
                 and (row['formatted'] or '').rstrip('\r\n') == content]
        if len(found) != 1:
            return []
        selected.append(found[0])
    assert selected[1]['record'] > selected[0]['record'] > 0
    return selected


def exercise_worker(worker, profile, work, peer, key, sid, prior):
    args = [worker,'--profile',profile]
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'

    def call(command, draft=None):
        proc = subprocess.run([*args,command], input=json.dumps(draft) if draft is not None else '',
                              capture_output=True, text=True, encoding='utf-8', timeout=35, check=True, env=env)
        return json.loads(proc.stdout)

    if not profile.exists():
        media = work/'Event log test photos'
        media.mkdir()
        draft = call('describe')
        draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api',allowInsecureHttp=True,apiKey=key,
                     logging=dict(draft['logging'],target='eventLog',level='information'),
                     sources=[dict(path=str(media),mode='uploadAll',extensions=['.jpg'])])
        assert call('save',draft)['logging']['target'] == 'eventLog'
    with subprocess.Popen([*args,'watch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, encoding='utf-8', env=env) as proc:
        try:
            stdout, stderr = proc.communicate('stop\n',timeout=40)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            raise
        if proc.returncode:
            raise RuntimeError(f'Installed monitoring worker exited {proc.returncode}.')
    report = call('logs')
    assert report['viewer']['target'] == 'eventLog', report['viewer']
    until = time.monotonic() + 30
    while True:
        evidence = powershell('read',prior)
        assert evidence['sid'] == sid
        rows = render_pair(evidence['rows'])
        if rows:
            return dict(pid=proc.pid,workerSha256=sha(worker),exitCode=proc.returncode,
                        viewer=report['viewer']['target'],events=rows)
        if time.monotonic() >= until:
            raise RuntimeError('Missing two formatted worker events: '+repr(evidence['rows'])[-1900:])
        time.sleep(0.35)


def user_trial(user, editor, work, spec):
    from http.server import ThreadingHTTPServer
    import threading
    state = Path('C:/ifw-runtime/msi-state')
    profile = work/'MSI native event profile'
    identity = user['powershell']('identity', editor, profile)
    (work/'install-vc-runtime.request').touch(exist_ok=False)
    stages, periods = {}, {}
    historical = {}
    first_rust, first_wpf, boundary = None, None, 0
    fixture = runpy.run_path(str(HERE/'worker_flow.py'))
    with ThreadingHTTPServer(('127.0.0.1',0),fixture['Peer']) as peer:
        peer.uploads = []
        server_thread = threading.Thread(target=peer.serve_forever)
        server_thread.start()
        try:
            for phase in STAGES:
                receipt = user['admin_stage'](phase, work, state)
                stages[phase] = receipt
                if phase == 'uninstall':
                    break
                if phase == 'wpf-install':
                    event = powershell('write-wpf',boundary)
                    deadline = time.monotonic() + 30
                    while True:
                        wpf = [row for row in event['rows'] if row['provider'] == CHANNEL and row['id'] == 1
                               and row['insertions'] == ['Private WPF installation control']]
                        if wpf or time.monotonic() >= deadline:
                            break
                        time.sleep(0.35)
                        event = powershell('read',boundary)
                    assert len(wpf) == 1 and (wpf[0]['formatted'] or '').strip() == wpf[0]['insertions'][0], wpf
                    first_wpf = wpf[0]
                if phase in ('rust-uninstall','rust-return','wpf-uninstall'):
                    history = powershell('read')
                    assert history['sid'] == identity['userSid']
                    by_id = {row['record']:row for row in history['rows']}
                    old = by_id[first_rust['record']]
                    assert old['insertions'] == first_rust['insertions'] and old['provider'] == SOURCE
                    wpf = by_id[first_wpf['record']]
                    assert wpf['insertions'] == first_wpf['insertions'] and wpf['provider'] == CHANNEL
                    if phase != 'wpf-uninstall':
                        assert wpf['formatted'] == first_wpf['formatted']
                    if phase != 'rust-uninstall':
                        assert old['formatted'] == first_rust['formatted']
                    historical[phase] = dict(rustRecord=old['record'], wpfRecord=wpf['record'],
                                             rustFormatRestored=old['formatted'] == first_rust['formatted'],
                                             wpfFormatted=wpf['formatted'] == first_wpf['formatted'])
                if phase == 'rust-uninstall':
                    assert not editor.exists()
                    continue
                worker = editor.with_name('immich-folder-watch-worker.exe')
                assert sha(worker) == spec['packageExecutables'][worker.name]
                assert editor.with_name('REVISION.txt').read_text('ascii').strip() == spec['sourceRevision']
                check = exercise_worker(worker,profile,work,peer,fixture['KEY'],identity['userSid'],boundary)
                periods[phase] = check
                if phase == 'install':
                    dll = Path(receipt['registration']['rust']['values']['EventMessageFile'][1])
                    check['directResource'] = format_from_installed_resource(dll)
                if phase == 'wpf-uninstall':
                    try:
                        check['eventViewer'] = powershell('viewer')
                    except (RuntimeError, subprocess.TimeoutExpired) as error:
                        check['eventViewer'] = {'observed':False, 'error':str(error)[-1000:]}
                if first_rust is None:
                    first_rust = check['events'][0]
                boundary = check['events'][-1]['record']
        finally:
            peer.shutdown()
            server_thread.join()
    assert not editor.exists()
    return dict(**identity,sourceRevision=spec['sourceRevision'],sha256=spec['packageExecutables'],
                architecture=platform.machine(),standardUser=True,stages=stages,periods=periods,
                retained=historical,wpfEvent=first_wpf,profile=str(profile))


def verify(inputs, desktop, result):
    assert result['standardUser'] and result['sourceRevision'] == inputs['revision']
    assert (result['session'],result['explorerPid'],result['userSid']) == (desktop['session'],desktop['explorer'],desktop['sid'])
    assert set(result['stages']) == set(STAGES)
    worker = inputs['files']['app/immich-folder-watch-worker.exe']
    periods = result['periods']
    assert set(periods) == set(STAGES)-{'rust-uninstall','uninstall'}
    registration = result['stages']['install']['beforeRegistration']
    assert registration['wpf'] is None and registration['rust'] is None
    direct = periods['install']['directResource']
    assert direct == dict(module=DLL,sha256=inputs['msiBuildInputs'][DLL],eventId=1,locale=1033,
                          text='Native event resource: Grüße 二')
    first_id = periods['install']['events'][0]['record']
    prior = 0
    for phase in STAGES:
        receipt = result['stages'][phase]
        assert receipt['stage'] == phase and receipt['exitCode'] == 0 and receipt['actorSid'] == 'S-1-5-18'
        if phase in periods:
            p = periods[phase]
            assert p['pid'] > 0 and p['workerSha256'] == worker and p['exitCode'] == 0 and p['viewer'] == 'eventLog'
            assert render_pair(p['events']) == p['events'] and p['events'][0]['record'] > prior
            prior = p['events'][-1]['record']
    wpf = result['wpfEvent']
    assert wpf['provider'] == CHANNEL and wpf['formatted'].strip() == 'Private WPF installation control'
    for phase in ('rust-uninstall','rust-return','wpf-uninstall'):
        row = result['retained'][phase]
        assert row['rustRecord'] == first_id and row['wpfRecord'] == wpf['record']
        assert phase == 'rust-uninstall' or row['rustFormatRestored']
        assert phase == 'wpf-uninstall' or row['wpfFormatted']


def retrieve(root, output, required):
    disk = root/'msi-results.fat'
    dest = output/'installer'
    (dest/'new').mkdir(parents=True)
    names = ['started.json','preflight.json','runtime.json','new/compiler.log','new/build.json',
             'new/prototype.msi','new/wix-1.log','new/wix-2.log',
             *(phase+ext for phase in STAGES for ext in ('.json','.log'))]
    missing = []
    for name in ['error.txt', *names]:
        proc = subprocess.run(['mcopy','-i',disk,'::'+name,dest/name], capture_output=True)
        if proc.returncode and name != 'error.txt':
            missing.append(name)
    if required and missing:
        raise RuntimeError(f'Missing event-source installation results: {missing}')


def verify_native_outputs(directory, inputs):
    files = inputs['msiBuildInputs']
    binding = read(directory/'started.json')
    assert binding['userSid'] == 'S-1-5-18' and binding['builderSha256'] == files['build.py']
    assert binding['scriptSha256'] == files['prototype_msi_system.py']
    build = read(directory/'new/build.json')
    assert build['archiveSha256'] == inputs['packageSha256'] == files['new.zip']
    assert build['sha256'] == build['repeatedSha256'] == sha(directory/'new/prototype.msi')
    assert build['builderSha256'] == files['build.py'] and build['productCode'] == PRODUCT
    assert build['eventMessages']['sha256'] == files[DLL]
    assert build['eventMessages']['compilerSha256'] == files['message-compiler.json']
    assert build['eventMessages']['templateSha256'] == files['NativeEventLog.wxs']
    cabinet = runpy.run_path(str(HERE/'prototype_msi_disc.py'))['read_cabinet'](
        directory/'new/prototype.msi', dict(build['files'], **{DLL:files[DLL]}))
    rows = {phase:read(directory/(phase+'.json')) for phase in STAGES}
    assert rows['repair']['eventFileId'] > 0
    assert {row['eventFileId'] for phase,row in rows.items() if phase != 'install'} == {rows['repair']['eventFileId']}
    user = read(directory.parent/'native-com1-result.json')
    assert user['stages'] == rows
    for phase, row in rows.items():
        wpf_package = phase in ('wpf-install','wpf-uninstall')
        assert row['msiSha256'] == (WPF_SHA if wpf_package else build['sha256'])
        rust_present = phase not in ('rust-uninstall','uninstall')
        wpf_present = phase in ('wpf-install','rust-uninstall','rust-return')
        assert row['rustClients'] == ([PRODUCT] if rust_present else [])
        assert row['wpfClients'] == ([WPF_PRODUCT] if wpf_present else [])
        assert row['resourceSha256'] == (files[DLL] if rust_present else None)
        if wpf_present:
            assert row['registration']['wpf'] == rows['wpf-install']['registration']['wpf']
            assert row['registration']['channel'] == rows['wpf-install']['registration']['channel']
    return dict(revision=inputs['revision'],msiSha256=build['sha256'],resourceSha256=files[DLL],
                packageSha256=build['archiveSha256'],cabinetFileDigests=cabinet,
                retained=user['retained'],stages=STAGES,originalResultsSha256=sha(directory.parent/'native-com1-result.json'))


def verify_trial(output):
    import fcntl
    inputs, installation = (read(output/f) for f in ('inputs.json','installation.json'))
    result = read(output/'native-com1-result.json')
    assert installation['completed'] and installation['uiResultAccepted'] and installation['shutdownAcknowledged']
    assert installation['scratchRemoved'] and installation['encryptedDisk']['keyDestroyed'] and installation['encryptedDisk']['removed']
    assert any(e.get('guest') and e.get('reason') == 'guest-shutdown' for e in installation['shutdownEvents'])
    assert installation['ramMiB'] in (2048,3072,4096)
    assert installation['nativeDesktopSha256'] == sha(output/'native-com1-result.json')
    verify(inputs,installation['desktop'],result)
    receipt = verify_native_outputs(output/'installer',inputs)
    with (Path.home()/'.local/share/ifw-qa/server2025-x64/guest-slot.lock').open('rb') as slot:
        fcntl.flock(slot,fcntl.LOCK_EX|fcntl.LOCK_NB)
    receipt.update(guestShutdown=True,guestSlotAvailable=True,ramMiB=installation['ramMiB'],standardUser=result['userSid'],
                   firstWorkerMessages=result['periods']['install']['events'],window=result['periods']['wpf-uninstall']['eventViewer'],
                   directResource=result['periods']['install']['directResource'],
                   osFrameworkMessageFilePresent=result['stages']['install']['osFrameworkMessageFilePresent'],
                   wpfMessage=result['wpfEvent'])
    (output/'verified.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    return receipt
