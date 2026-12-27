"""Verify the separate restart experiment from its installer, COM1 and QMP records."""
import fcntl
import json
from pathlib import Path, PureWindowsPath
import re
import runpy

if not __debug__:
    raise RuntimeError('The reboot observer requires assertions.')

HERE = Path(__file__).resolve().parent
SYSTEM = runpy.run_path(str(HERE/'prototype_msi_reboot.py'))
HOST = runpy.run_path(str(HERE/'msi_resume_host.py'))
EXITS = dict(install=0, upgrade=3010, uninstall=0)


def read(path):
    return json.loads(path.read_bytes())


def verify_observers(inputs, api):
    """Match both DVDs to the exact observer checkout used to run this experiment."""
    assert inputs['trial'] == 'prototype-msi' and inputs.get('msiReboot') is inputs.get('msiSystemUcrt') is True
    assert inputs['msiRebootSessionSha256'] == HOST['session_sha256']()
    media, files, qa = inputs['msiBuildInputs'], inputs['files'], api['BUILDER'].parent
    core = ('prototype_msi_events.py', 'prototype_msi_event_read.ps1')
    protected = {n: HERE/n for n in ('prototype_msi_reboot.py', 'cutover_events.py',
                 'candidate_msi_pair.py', 'prototype_msi_system.py', 'prototype_msi_launch.ps1', *core)}
    assert inputs['revision'] in SYSTEM['PREDECESSORS']
    protected['prototype_msi_installed.ps1'] = HERE/api['INSTALLATION_CHECKS'][inputs['revision']]
    protected.update({n: qa/n for n in ('worker_flow.py', 'upload_new_stop.py')})
    observer = {n: HERE/n for n in ('prototype_msi_user.py', 'prototype_msi_user.ps1',
                'prototype_msi_reboot_user.py', 'msi_resume_console.ps1', *core)}
    observer['worker_flow.py'] = qa/'worker_flow.py'
    observer['launch_controls.ps1'] = qa/'shipping-handover/windows/launch_controls.ps1'
    assert set(media) == set(protected) | {'BOUND.ID', 'old.msi', 'old-build.json', 'new.msi', 'new-build.json'}
    for mapping, sources in [(media, protected), (files, observer)]:
        for name, path in sources.items():
            assert mapping[name] == api['sha'](path), name


def verify_exit(log, code):
    """Check the client exit independently of any nested MSI server transaction."""
    raw = log.read_bytes()
    text = raw.decode('utf-16le' if b'M\x00S\x00I\x00' in raw else 'latin1')
    assert re.findall(r'(?m)^MSI \(c\) .*?: MainEngineThread is returning (\d+)\r?$', text) == [str(code)]


def verify_stages(directory, builds, inputs, api):
    runtime = read(directory/'runtime.json')
    assert PureWindowsPath(runtime['systemDll']) == PureWindowsPath(r'C:\Windows\System32\ucrtbase.dll')
    assert runtime['vcInstalled'] is False and runtime['registry'] == {'32': None, '64': None}
    assert re.fullmatch('[a-f0-9]{64}', runtime['dllSha256'])
    rows = {name: read(directory/(name+'.json')) for name in (*EXITS, 'resume')}
    old, new = builds['old'], builds['new']
    for name, row in rows.items():
        assert row['actorSid'] == SYSTEM['SYSTEM'] and row['stage'] == name
        assert type(row['boot']) is int and row['boot'] > 0
        assert row['systemUcrtSha256'] == runtime['dllSha256']
        active = 'old' if name == 'install' else 'new'
        build = builds[active]
        if name != 'resume':
            assert row['msiSha256'] == build['sha256']
            log = directory/(name+'.log')
            assert row['logSha256'] == api['sha'](log) and row['exitCode'] == EXITS[name]
            verify_exit(log, EXITS[name])
        registration = dict(name='Immich Folder Watch Rust Prototype (x64)',
                            productCode=build['productCode'], version=build['version'])
        removed = name == 'uninstall'
        assert row['after'] == ({} if removed else {active: registration})
        if name != 'upgrade':
            assert row['files'] == ({} if removed else build['files'])
            api['verify_event_provider'](row['eventProvider'], None if removed else build)
    install, upgrade, resume, uninstall = (rows[n] for n in ('install', 'upgrade', 'resume', 'uninstall'))
    assert install['boot'] == upgrade['boot'] < resume['boot'] == uninstall['boot']
    assert install['after'] == upgrade['before'] and upgrade['after'] == resume['after']
    api['verify_advertisement'](install['advertisement'], new)
    SYSTEM['require_restart'](upgrade)
    revision = SYSTEM['REVISION']
    assert upgrade['held'] == dict(name=revision, sha256=old['files'][revision], access='read', share='read')
    assert upgrade['revisionAfter'] in (None, old['files'][revision], new['files'][revision])
    assert isinstance(upgrade['pendingAfter'], list) and resume['pending'] == uninstall['pending'] == []
    # The complete installed-file check is deliberately deferred until after Windows has restarted.
    api['verify_installed_check'](dict(resume, stage='upgrade'), new, inputs['msiBuildInputs'])


def verify_native_outputs(directory, inputs, api):
    """Read the bound FAT results before the installation summary is written."""
    verify_observers(inputs, api)
    media, sha = inputs['msiBuildInputs'], api['sha']
    assert sha(directory/'BOUND.ID') == media['BOUND.ID']
    assert not (directory/'error.txt').exists() and not (directory/'missing.json').exists()
    starts = []
    for prefix in ('', 'resume-'):
        start = read(directory/(prefix+'started.json'))
        assert start['userSid'] == SYSTEM['SYSTEM'] and start['scriptSha256'] == media['prototype_msi_system.py']
        assert start['builderSha256'] == media['candidate_msi_pair.py']
        starts.append(start['started'])
        preflight = read(directory/(prefix+'preflight.json'))
        assert preflight['actorSid'] == SYSTEM['SYSTEM'] and preflight['utf8Mode'] == 1
        assert PureWindowsPath(preflight['nativeProgramFiles']) == PureWindowsPath(r'C:\Program Files')
    assert starts[0] < starts[1]
    pair = runpy.run_path(str(HERE/'candidate_msi_pair.py'))
    builds = pair['verify_pair'](directory, exported=True, inputs=inputs)
    SYSTEM['require_pair'](builds)
    api['verify_runtime_selection'](builds, True)
    for name, build in builds.items():
        api['verify_sdk'](build)
        assert inputs['candidateImages'][name] == {n: h for n, h in build['files'].items() if n.endswith('.exe')}
    for name in ('REVISION.txt', 'immich-folder-watch.exe', 'immich-folder-watch-worker.exe'):
        assert inputs['files']['app/'+name] == builds['new']['files'][name]
    verify_stages(directory, builds, inputs, api)
    return dict(builds={name: row['sha256'] for name, row in builds.items()},
                productCodes={name: row['productCode'] for name, row in builds.items()},
                returnCodes=EXITS.copy(),
                files={str(f.relative_to(directory)): sha(f) for f in sorted(directory.rglob('*')) if f.is_file()})


def verify_boot(output, stats):
    proof = stats['msiReboot']
    assert proof['loginSent'] is True and proof['guestReset'] == HOST['RESET']
    offset = proof['resetsBefore']
    assert type(offset) is int and offset >= 0
    assert HOST['resets'](output)[offset:] == [HOST['RESET']]
    first, second = [HOST['desktop'](json.dumps(d)) for d in (proof['firstDesktop'], stats['desktop'])]
    assert read(output/'desktop-ready.json')['desktop'] == first
    expected = {key: first[key] for key in ('user', 'sid', 'explorer')}
    assert read(output/'relogin-requested.json') == stats['reloginRequested'] == expected
    assert first['boot'] < second['boot']
    for field in ('sid', 'ntBuild', 'edition', 'runtimeSha256'):
        assert first[field] == second[field]
    return first, second


def verify_trial(output, api):
    """Reconcile both COM1 reports, protected logs and QMP after guest shutdown."""
    inputs, stats = read(output/'inputs.json'), read(output/'installation.json')
    assert stats['trial'] == 'prototype-msi' and stats['storage'] == 'encrypted-local' and stats['network'] == 'none'
    assert stats['reserveWatcherExit'] == 0 and stats['seedEjected'] is True
    for field in ('completed', 'uiResultAccepted', 'shutdownAcknowledged', 'scratchRemoved'):
        assert stats[field] is True
    ram = stats['ramMiB']
    assert ram in (2048, 3072, 4096) and stats['qemuMemory']['base-memory'] == ram*1024**2
    assert stats['qemuMemory'].get('plugged-memory', 0) == 0
    assert stats['encryptedDisk']['keyDestroyed'] is True and stats['encryptedDisk']['removed'] is True
    assert any(e.get('guest') is True and e.get('reason') == 'guest-shutdown' for e in stats['shutdownEvents'])
    first, second = verify_boot(output, stats)
    sha = api['sha']
    previous, native = output/'native-com1-before.json', output/'native-com1-result.json'
    assert stats['nativeDesktopSha256'] == sha(native) and stats['msiReboot']['firstResultSha256'] == sha(previous)
    before, after = read(previous), read(native)
    assert after['before'] == before
    user = runpy.run_path(str(HERE/'prototype_msi_reboot_user.py'))
    user['verify_before'](inputs, first, before)
    user['verify'](inputs, second, after)
    verified = verify_native_outputs(output/'installer', inputs, api)
    assert stats['msiResults'] == verified
    cabinets = {}
    for version, report in [('old', before), ('new', after)]:
        directory = output/'installer'/version
        build = read(directory/'build.json')
        api['verify_shortcut_installation'](report['generation'], build)
        files = {**build['files'], api['EVENT_DLL']: build['eventMessages']['sha256']}
        cabinets[version] = api['read_cabinet'](directory/'prototype.msi', files)
        assert cabinets[version]['EventMessages'] == files[api['EVENT_DLL']]
        for stage, record in report['stages'].items():
            assert read(output/'installer'/(stage+'.json')) == record
    with (Path.home()/'.local/share/ifw-qa/server2025-x64/guest-slot.lock').open('rb') as slot:
        fcntl.flock(slot, fcntl.LOCK_EX | fcntl.LOCK_NB)
    verified.update(revision=inputs['revision'], nativeSha256=sha(native), inputsSha256=sha(output/'inputs.json'),
                    installationSha256=sha(output/'installation.json'), actor=after['userSid'], profile=after['profile'],
                    uploads=before['uploads']+after['uploads'], guestSlotAvailable=True, guestRamMiB=ram,
                    cabinetFileDigests=cabinets, firstResultSha256=sha(previous), msiReboot=True,
                    firstBoot=first['boot'], secondBoot=second['boot'], guestReset=HOST['RESET'])
    (output/'verified.json').write_text(json.dumps(verified, indent=2, sort_keys=True)+'\n', encoding='utf-8')
    return verified
