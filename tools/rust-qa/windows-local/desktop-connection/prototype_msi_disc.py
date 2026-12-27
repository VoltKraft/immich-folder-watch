"""Supply the offline MSI build inputs and retrieve approved files after the guest stops."""
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import runpy
import secrets
import shutil
import subprocess
import tempfile


if not __debug__:
    raise RuntimeError('MSI observer assertions require Python without optimization.')


HERE = Path(__file__).resolve().parent
BUILDER = HERE.parents[1] / 'prototype' / 'msi'
EXPECTED = {
    'old.zip': '8cb9d94242de355f62a84a8083ec690cc258a48342e8a7c4e347cc723e37d098',
    'new.zip': 'eea68b9c88c3569aaf3f74bc6bb28e711547eee867cd047c4a14e7deadadbeb2',
    'wix.nupkg': 'bbb8627d4914333b6b4b91e6d1fc94eea96e28349968550248d8da95cfe80ca0',
    'util.nupkg': '19166934d5bcb47857869e943bc55822955d95a0cac17c9dd9956a4705335b3b',
}
BUILD_RESULTS = ('prototype.msi', 'build.json', 'wix-1.log', 'wix-2.log',
                 'compiler.log', 'differing-build-1.msi', 'differing-build-2.msi')
STAGES = ('install', 'repair', 'blocked', 'upgrade', 'uninstall')
UPDATE_STAGES = (*STAGES[:-1], 'repair-update', 'uninstall')
GUARDED_STAGES = ('install', 'repair', 'blocked', 'blocked-worker', 'upgrade', 'repair-update', 'uninstall')
EVENT_DLL = 'ImmichFolderWatchMessages.dll'
INSTALLED_CHECK = 'prototype_msi_installed.ps1'
NAMED_REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
RUST_DATABASES = {
    '55eead6822509b025979cf925052a50540d51928': '14e589576b1123b9556829d5640951a38d7d262c731fa546c826f37a3088132f',
    '239ac522b75e520faef213caf4c8eb60f67006d4': '14e589576b1123b9556829d5640951a38d7d262c731fa546c826f37a3088132f',
    '9d5307ff30c069ddf5ecfc61812fec6d7e9ad2ba': '393e3b8fc2670d9d6b1438732930ec2f1aad1266d57b07616da042d9fb3b2665',
    'ac0667543ffecd3ceb5971f502a05d8485c44f62': '07bbcd41a1ef0d3e0c561da4bc4d5eabd33f5764d62178b33723909ba3dd2960',
}
NAMED_GUARD = '89c249c0f7ae67db9c6d8d1ad84c306a115d2d69895a46e29a4b82e0f3483657'
IMPORT_BUILDER = '793e2a744bf8b89dfdb07452c9f5915554cfd346835d4951b2b3ec138badac8d'
NAMED_IMPORTS = {'kernel32.dll': 'c1d8938bd0d25552b90fc6658fa7f62ee4526ceb868617828b3f46ef9555011b',
                 'msi.dll': '0604b3c73a69239a1e69189653edf28c4d3b3ccbf6af850587b0ddb415a7917f'}
TEXT_REVISION = '6860e9607a6d1a4e52ca5ead4f8699ad35b927c0'
DIVISION_REVISION = '35097ab0763ca096a4f72f31693caed26507bf6c'
CREDITS_REVISION = 'c77a5a00379ad3899d7860458a85ad81f07f77d2'
MINGW_REVISION = 'af03720db80a6bea63d3183c8def3a8851b4f468'
SOURCE_REVISION = '0caf81653c615fa148419f7e68d19b46aa8a39ba'
SOURCE_SDK = 'e34cf0f5c7b5d8f9e48558d4e7145a3faf42698dc822e4dc392685cc82448938'
SOURCE_BINDER = dict(host='x64', creator='WiX Dev Build (6.0.2.0)',
                     compilerSha256='bd135c4886493bde562374afea559c5d19fbe5fd5d7dcfccb1d9622926bfa903',
                     sourceSha256='9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30')
TEXT_TEMPLATE = '9d7e9556451fb2d85b1f70559f46e5a073a7f0eea12332a46d62dc80903e8a53'
TEXT_SDK = '2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0'
TEXT_BINDER = dict(SOURCE_BINDER,
                   compilerSha256='a4f739ab7144cf1c420dcf3d2c377ea992fedfb72f0abb6b535bd537c5bb6b94',
                   generatorSha256='53d3398cb0d43bb597f7cdb1630f43ae87f15d2263e743ba36c4642ac9a21e01')
INSTALLATION_CHECKS = {
    '55eead6822509b025979cf925052a50540d51928': 'prototype_msi_installed_2930.ps1',
    '239ac522b75e520faef213caf4c8eb60f67006d4': 'prototype_msi_installed_2862.ps1',
    'd0e8d92e854256ad7416fcade700aa41049c9293': 'prototype_msi_installed_2370.ps1',
    'bcb582c189ec9a4f81e98ce75241614e716cdd5d': 'prototype_msi_installed_2395.ps1',
    '6db1b8ece884a478711654c55f791936b1730699': 'prototype_msi_installed_2407.ps1',
    '56a250079d0ebbe4f2751c9714648ad801ea706e': 'prototype_msi_installed_2420.ps1',
    '07e3a7efc245916cccf2236985b6cb91d56fd93c': 'prototype_msi_installed_2436.ps1',
    SOURCE_REVISION: 'prototype_msi_installed_2495.ps1',
    MINGW_REVISION: 'prototype_msi_installed_2505.ps1',
    CREDITS_REVISION: 'prototype_msi_installed_2508.ps1',
    DIVISION_REVISION: 'prototype_msi_installed_2511.ps1',
    TEXT_REVISION: 'prototype_msi_installed_2518.ps1',
    NAMED_REVISION: INSTALLED_CHECK,
    'ac0667543ffecd3ceb5971f502a05d8485c44f62': 'prototype_msi_installed_2858.ps1',
}
OLD_EVENT_INPUTS = {
    'old.msi': '09ec368137a3e4b04446d457c506ac0cab8acd03b89a49db05e2a3d088d2a88c',
    'old-build.json': '3a784f4dd57b39a54bb8d8e512ce0670a93602706b2a5e358fcbba13043fdbec',
}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def stage(root, seed, package, old, sdk, extension):
    directory = seed/'prototype-msi'
    directory.mkdir()
    for name, source in [('old.zip', old), ('new.zip', package), ('wix.nupkg', sdk), ('util.nupkg', extension),
                         ('build.py', BUILDER/'build.py'), ('Prototype.wxs', BUILDER/'Prototype.wxs'),
                         ('prototype_msi_system.py', HERE/'prototype_msi_system.py'),
                         ('prototype_msi_launch.ps1', HERE/'prototype_msi_launch.ps1')]:
        target = directory/name
        shutil.copyfile(source, target)
        if name in EXPECTED and sha(target) != EXPECTED[name]:
            raise ValueError(f'Unexpected MSI input {name}.')
    create_evidence_disk(root, directory)
    return {entry.name: sha(entry) for entry in directory.iterdir()}


def windows_event_template(base, area):
    # ElementTree writes the platform newline in the guest. The combined WiX
    # template must still match the original Windows event MSI byte for byte.
    template = base.package_source(area, base.WXS, event_resource=True).read_bytes()
    windows_template = template.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    return hashlib.sha256(windows_template).hexdigest()


def stage_event_update(root, seed, package, old, old_receipt, sdk, extension, messages, compiler):
    directory = seed/'prototype-msi'
    directory.mkdir()
    recipe = runpy.run_path(str(BUILDER/'build_event_update.py'))
    sources = {'old.msi': old, 'old-build.json': old_receipt, 'new.zip': package,
               'wix.nupkg': sdk, 'util.nupkg': extension, EVENT_DLL: messages, 'message-compiler.json': compiler}
    sources.update({name: BUILDER/name for name in (*recipe['BASE_FILES'], 'build_event_update.py')})
    sources.update({name: HERE/name for name in ('prototype_msi_system.py', 'prototype_msi_launch.ps1',
                                                'prototype_msi_events.py', 'prototype_msi_event_read.ps1')})
    pins = {**OLD_EVENT_INPUTS, **recipe['BASE_FILES'],
        'new.zip': recipe['ARCHIVE'], 'wix.nupkg': EXPECTED['wix.nupkg'], 'util.nupkg': EXPECTED['util.nupkg'],
        EVENT_DLL: recipe['RESOURCE']['dllSha256'], 'message-compiler.json': recipe['RESOURCE']['compilerSha256']}
    for name, source in sources.items():
        target = directory/name
        shutil.copyfile(source, target)
        if name in pins and sha(target) != pins[name]:
            raise ValueError(f'Unexpected event update input {name}.')
    with tempfile.TemporaryDirectory(dir=root) as work:
        area = Path(work)
        facts = recipe['prepare'](directory/'new.zip', area/'files', [directory/EVENT_DLL, directory/'message-compiler.json'])
        base = recipe['_base_recipe']()
        template_hash = windows_event_template(base, area)
        if template_hash != json.loads((directory/'old-build.json').read_bytes())['templateSha256']:
            raise ValueError('The combined event template differs from the native Windows build.')
        facts.update(templateSha256=template_hash, sdkSha256=pins['wix.nupkg'], utilSha256=pins['util.nupkg'])
        parts = (facts['archiveSha256'], facts['templateSha256'], facts['baseBuilderSha256'], facts['builderSha256'],
                 facts['sdkSha256'], facts['utilSha256'], pins[EVENT_DLL], pins['message-compiler.json'])
        facts['packageCode'] = base.guid(' '.join(parts))
    create_evidence_disk(root, directory)
    return {entry.name: sha(entry) for entry in directory.iterdir()}, facts


def verify_runtime_selection(builds, system_ucrt):
    ucrt_only = all(builds[k].get('applicationTarget') == 'x86_64-pc-windows-gnullvm' for k in ('old', 'new'))
    if system_ucrt is not ucrt_only:
        selector = '--prototype-ucrt-inputs' if ucrt_only else '--prototype-candidate-inputs'
        raise ValueError(f'Use {selector} for this MSI pair.')


def verify_system_ucrt(directory):
    runtime = json.loads((directory/'runtime.json').read_bytes())
    assert PureWindowsPath(runtime['systemDll']) == PureWindowsPath(r'C:\Windows\System32\ucrtbase.dll')
    assert runtime['vcInstalled'] is False and runtime['registry'] == {'32': None, '64': None}
    assert re.fullmatch('[a-f0-9]{64}', runtime['dllSha256'])
    for stage in GUARDED_STAGES:
        receipt = json.loads((directory/(stage+'.json')).read_bytes())
        assert receipt['systemUcrtSha256'] == runtime['dllSha256']


def stage_candidate(root, seed, receipt, old, old_build, new, new_build, *, system_ucrt=False, reboot=False,
                    clean=False):
    if clean and (not system_ucrt or reboot):
        raise ValueError('The clean installation requires the ordinary system UCRT trial.')
    directory = seed/'prototype-msi'
    directory.mkdir()
    for name, source in [('old.msi', old), ('old-build.json', old_build),
                         ('new.msi', new), ('new-build.json', new_build)]:
        shutil.copyfile(source, directory/name)
    pair = runpy.run_path(str(HERE/'candidate_msi_pair.py'))
    builds = pair['verify_pair'](directory)
    verify_runtime_selection(builds, system_ucrt)
    pair['verify_payload'](builds['new'], receipt)
    for build in builds.values():
        verify_sdk(build)
    if clean:
        script = HERE/'prototype_msi_clean.py'
        runpy.run_path(str(script))['require_pair'](builds)
        shutil.copyfile(script, directory/script.name)
    if reboot:
        runpy.run_path(str(HERE/'prototype_msi_reboot.py'))['require_pair'](builds)
        for name in ('prototype_msi_reboot.py', 'cutover_events.py'):
            shutil.copyfile(HERE/name, directory/name)
    if script := INSTALLATION_CHECKS.get(builds['new'].get('revision')):
        shutil.copyfile(HERE/script, directory/INSTALLED_CHECK)
    if 'processGuard' in builds['new']:
        # The standard user runs the existing watch/stop observer from this
        # protected copy. SYSTEM never imports or runs the observer.
        for name in ('upload_new_stop.py', 'worker_flow.py'):
            shutil.copyfile(BUILDER.parent/name, directory/name)
    for name in ('candidate_msi_pair.py', 'prototype_msi_system.py', 'prototype_msi_launch.ps1',
                 'prototype_msi_events.py', 'prototype_msi_event_read.ps1'):
        shutil.copyfile(HERE/name, directory/name)
    create_evidence_disk(root, directory)
    return {entry.name: sha(entry) for entry in directory.iterdir()}


def trial_stages(media):
    if 'prototype_msi_reboot.py' in media:
        return ('install', 'upgrade', 'uninstall')
    if 'candidate_msi_pair.py' in media and 'upload_new_stop.py' in media:
        return GUARDED_STAGES
    return UPDATE_STAGES if 'old.msi' in media else STAGES


def create_evidence_disk(root, directory):
    disk = root/'msi-results.fat'
    with disk.open('xb') as stream:
        stream.truncate(160*1024**2)
    marker = directory/'BOUND.ID'
    marker.write_text(secrets.token_hex(24), encoding='ascii')
    subprocess.run(['mkfs.fat', '-F', '16', '-n', 'IFWMSIBUILD', disk], check=True, capture_output=True)
    subprocess.run(['mcopy', '-i', disk, marker, '::BOUND.ID'], check=True, capture_output=True)



def retrieve(root, output, required):
    disk = root/'msi-results.fat'
    destination = output/'installer'
    destination.mkdir()
    # Read a closed local copy so lingering VM disk locks cannot hide diagnostic files.
    local_disk = output/'installer-results.fat'
    subprocess.run(['cp', '--sparse=always', '--', disk, local_disk], check=True)
    missing = {}
    trial = json.loads((output/'inputs.json').read_bytes())
    inputs = trial['msiBuildInputs']
    candidate = 'candidate_msi_pair.py' in inputs
    update = 'old.msi' in inputs
    old_results = ('prototype.msi', 'build.json') if update else BUILD_RESULTS
    new_results = old_results if candidate else BUILD_RESULTS
    additional = ['resume-started.json', 'resume-preflight.json', 'resume.json'] if trial.get('msiReboot') else []
    if trial.get('msiClean') or 'prototype_msi_clean.py' in inputs:
        clean = runpy.run_path(str(HERE/'prototype_msi_clean.py'))
        additional.extend(clean['outputs']())
    for name in [*(f'old/{item}' for item in old_results), *(f'new/{item}' for item in new_results),
                 *(stage+suffix for stage in trial_stages(inputs) for suffix in ('.log', '.json')),
                 'error.txt', 'runtime.json', 'started.json', 'preflight.json', *additional, *(['BOUND.ID'] if update else [])]:
        target = destination/name
        target.parent.mkdir(exist_ok=True)
        result = subprocess.run(['mcopy', '-i', local_disk, '::'+name, target], capture_output=True)
        if result.returncode and name != 'error.txt' and 'differing-build-' not in name:
            missing[name] = result.stderr.decode(errors='replace')[-600:]
    if missing:
        (destination/'missing.json').write_text(json.dumps(missing, indent=2)+'\n', encoding='utf-8')
    if required:
        if missing:
            raise RuntimeError(f'Missing guest MSI output: {list(missing)}')
        if update:
            assert sha(destination/'BOUND.ID') == inputs['BOUND.ID']
            if candidate:
                runpy.run_path(str(HERE/'candidate_msi_pair.py'))['verify_pair'](destination, exported=True, inputs=trial)
                local_disk.unlink()
                return
            verify_old_event_inputs(destination/'old', inputs)
        for variant in (('new',) if update else ('old', 'new')):
            built = destination/variant
            facts = json.loads((built/'build.json').read_bytes())
            assert sha(built/'prototype.msi') == facts['sha256'] == facts['repeatedSha256']
            assert facts['archiveSha256'] == (inputs['new.zip'] if update else EXPECTED[variant+'.zip'])
        local_disk.unlink()


def verify_old_event_inputs(directory, media):
    for source, name in [('old.msi', 'prototype.msi'), ('old-build.json', 'build.json')]:
        assert sha(directory/name) == media[source] == OLD_EVENT_INPUTS[source]


def verify_event_provider(observed, build):
    if build is None:
        assert observed == dict(clients=[], values={}, formatted=None)
        return
    resource = build['eventMessages']
    assert resource['name'] == EVENT_DLL
    path = r'C:\Program Files\Common Files\Immich Folder Watch' + '\\' + EVENT_DLL
    assert observed == dict(clients=[build['productCode']],
                            values={'EventMessageFile': ['String', path], 'TypesSupported': ['DWord', 7]},
                            formatted=dict(module=EVENT_DLL, sha256=resource['sha256'], eventId=1,
                                           locale=1033, text='Native event resource: Grüße 二'))


def verify_rust_writer(build):
    """The pair pins authenticate the two MSI files and their complete original receipts."""
    revision = build['revision']
    if (revision not in RUST_DATABASES or build.get('architecture') != 'x64'
            or build.get('experimental') is not False or build.get('target') != 'x86_64-pc-windows-msvc'
            or build.get('applicationTarget') != 'x86_64-pc-windows-gnullvm'
            or build.get('nativeTested') is not False or build.get('distributionApproved') is not False
            or {'sdkSha256', 'sourceBinder', 'utilSha256', 'templateSha256'} & build.keys()):
        raise ValueError('Expected an x64 Linux Rust MSI build')
    guard, event = build['processGuard'], build['eventMessages']
    if (guard['revision'] != revision or guard['target'] != build['target']
            or guard['sha256'] != NAMED_GUARD or guard['repeatedSha256'] != NAMED_GUARD
            or guard['importBuilderSha256'] != IMPORT_BUILDER or guard['generatedImportSha256'] != NAMED_IMPORTS
            or guard['imports']['msi.dll'] != ['MsiSetPropertyW'] or 'sdkImportLibrarySha256' in guard
            or event['name'] != EVENT_DLL):
        raise ValueError('Expected named Rust guard imports and the event resource')
    proof, files = build['linuxSupport'], build['files']
    links = ('linuxStarterLinks', 'linuxGuardLinks', 'linuxMessageLinks')
    members = proof['compilerFiles']
    if (proof['revision'] != revision or proof['target'] != build['target']
            or proof['nativeBuilt'] is not False or proof['reconstructedNativeReceipts'] is not True
            or any(proof[name] != 2 for name in links) or len(members) != 6
            or members['process-guard/process-guard.dll'] != NAMED_GUARD
            or members['message-resource/' + EVENT_DLL] != event['sha256']
            or members['message-resource/compiler.json'] != event['compilerSha256']
            or members['prototype-worker/Start-Immich-Folder-Watch.exe'] != files['Start-Immich-Folder-Watch.exe']
            or members['prototype-worker/launcher-compiler.json'] != files['Start-Immich-Folder-Watch-compiler.json']):
        raise ValueError('Different Linux support link evidence')
    sources = build['writerSources']
    if (build['builderSha256'] != sources['tools/rust-qa/prototype/msi/linux.py']
            or sources['tools/rust-msi/Cargo.lock'] != 'c99b2d110921ba0d25fb20e1a442d90e8a5b0a1d12c7db7c6f0ea7c8a1c50d30'
            or not re.fullmatch('[a-f0-9]{64}', build['writerSha256'])
            or build['command'] != ['ifw-msi', 'x64', build['version'], build['productCode'],
                                    build['packageCode'], 'STAGE', 'prototype.msi']):
        raise ValueError('Different Rust writer recipe')
    readback = build['readback']
    if (readback['databaseSha256'] != RUST_DATABASES[revision] or readback['guardSha256'] != NAMED_GUARD
            or len(files) != 11 or readback['installed'] != {**files, EVENT_DLL: event['sha256']}
            or (readback['tables'], readback['columns'], readback['streams']) != (20, 104, 27)):
        raise ValueError('Different independent Rust MSI readback')


def verify_sdk(build):
    """Match the SDK independently for each generation across the binder change."""
    revision = build['revision']
    if revision in RUST_DATABASES:
        return verify_rust_writer(build)
    text = (TEXT_REVISION, NAMED_REVISION)
    mingw = (MINGW_REVISION, CREDITS_REVISION, DIVISION_REVISION, *text)
    if revision in mingw:
        if build.get('applicationTarget') != 'x86_64-pc-windows-gnullvm':
            raise ValueError('Expected the x64 LLVM-MinGW editor and worker')
    elif 'applicationTarget' in build:
        raise ValueError('Unexpected LLVM-MinGW target in a historical MSI')
    if revision in text and build.get('templateSha256') != TEXT_TEMPLATE:
        raise ValueError('Expected the x64 template with the project summary comment')
    if revision == SOURCE_REVISION or revision in mingw:
        sdk, binder = (TEXT_SDK, TEXT_BINDER) if revision in text else (SOURCE_SDK, SOURCE_BINDER)
        guard = build.get('processGuard')
        if (build['sdkSha256'] != sdk or build.get('sourceBinder') != binder or 'utilSha256' in build
                or not isinstance(guard, dict) or guard.get('revision') != revision):
            raise ValueError('Expected the source-built x64 binder and native process guard')
        if revision == NAMED_REVISION:
            imports = guard.get('imports')
            if (guard.get('sha256') != NAMED_GUARD or guard.get('repeatedSha256') != NAMED_GUARD
                    or guard.get('importBuilderSha256') != IMPORT_BUILDER or 'sdkImportLibrarySha256' in guard
                    or guard.get('generatedImportSha256') != NAMED_IMPORTS or not isinstance(imports, dict)
                    or imports.get('msi.dll') != ['MsiSetPropertyW']):
                raise ValueError('Expected the named x64 guard imports')
    elif build['sdkSha256'] != EXPECTED['wix.nupkg'] or 'sourceBinder' in build:
        raise ValueError('Unexpected SDK for a historical MSI')


def verify_installed_check(row, build, media):
    script = INSTALLATION_CHECKS.get(build['revision'])
    if not script or row['stage'] not in ('upgrade', 'repair-update'):
        return
    verify_installed_proof(row['installedCheck'], build, media)


def verify_installed_proof(proof, build, media):
    script = INSTALLATION_CHECKS[build['revision']]
    assert media[INSTALLED_CHECK] == sha(HERE/script)
    expected = dict(scriptSha256=media[INSTALLED_CHECK], productCode=build['productCode'],
                    versionString=build['version'], message='All twelve installed files match the verified build receipt.')
    if build['revision'] == NAMED_REVISION or build['revision'] in RUST_DATABASES:
        assert proof.get('msiExportMatched') is True
        expected['msiExportMatched'] = True
    assert proof == expected


def clean_selected(inputs):
    media = inputs['msiBuildInputs']
    staged = 'prototype_msi_clean.py' in media
    if inputs.get('msiClean', False) is not staged or (staged and (
            inputs['trial'] != 'prototype-msi' or inputs.get('msiSystemUcrt') is not True
            or 'candidate_msi_pair.py' not in media or inputs.get('msiReboot') or 'prototype_msi_reboot.py' in media)):
        raise ValueError('Inconsistent clean installation selection.')
    return staged


def verify_advertisement(record, build):
    major, minor, patch = (int(value) for value in build['version'].split('.'))
    if (record['productCode'] != build['productCode'] or record['language'] != 1033
            or record['version'] != (major << 24 | minor << 16 | patch)
            or record['productName'] != 'Immich Folder Watch Rust Prototype (x64)'
            or PureWindowsPath(record['package']).name.lower() != 'prototype.msi'
            or record['scriptBytes'] <= 0 or not re.fullmatch('[a-f0-9]{64}', record['scriptSha256'])
            or record['msiSha256'] != build['sha256']):
        raise ValueError('Different advertisement script')


def verify_native_outputs(directory, inputs):
    """Match the returned media with the exact source inputs and Installed Product records."""
    clean = clean_selected(inputs)
    if inputs.get('msiReboot') or 'prototype_msi_reboot.py' in inputs['msiBuildInputs']:
        return runpy.run_path(str(HERE/'prototype_msi_reboot_verify.py'))['verify_native_outputs'](
            directory, inputs, globals())
    start = json.loads((directory/'started.json').read_bytes())
    assert start['userSid'] == 'S-1-5-18'
    assert start['scriptSha256'] == inputs['msiBuildInputs']['prototype_msi_system.py']
    media = inputs['msiBuildInputs']
    update = 'old.msi' in media
    candidate = 'candidate_msi_pair.py' in media
    builder = 'candidate_msi_pair.py' if candidate else ('build_event_update.py' if update else 'build.py')
    assert start['builderSha256'] == media[builder]
    preflight = json.loads((directory/'preflight.json').read_bytes())
    assert preflight['actorSid'] == 'S-1-5-18' and preflight['utf8Mode'] == 1
    builds = {}
    registrations = {}
    versions = (
        ('old', '0.1.1', '37e3c37c34615a39285dd168b948ee133ca76ac7', '{05D4DFF1-D616-5CD2-880E-760E0CEC3676}'),
        ('new', '0.1.2', inputs['revision'], '{0E974178-92D9-51C6-A606-DB548D43B689}'),
    )
    if candidate:
        assert sha(directory/'BOUND.ID') == media['BOUND.ID']
        pair = runpy.run_path(str(HERE/'candidate_msi_pair.py'))
        originals = pair['verify_pair'](directory, exported=True, inputs=inputs)
        verify_runtime_selection(originals, inputs.get('msiSystemUcrt', False))
        if inputs.get('msiSystemUcrt'):
            verify_system_ucrt(directory)
        versions = tuple((name, facts['version'], facts['revision'], facts['productCode'])
                         for name, facts in originals.items())
    elif update:
        verify_old_event_inputs(directory/'old', media)
        assert sha(directory/'BOUND.ID') == media['BOUND.ID']
        expected = inputs['msiEventUpdateBuild']
        assert expected['archiveSha256'] == inputs['packageSha256'] == media['new.zip']
        assert expected['builderSha256'] == media['build_event_update.py']
        assert expected['baseBuilderSha256'] == media['build.py']
        assert expected['fileManifestSha256'] == media['Prototype.wxs']
        assert expected['eventMessages'] == dict(name=EVENT_DLL, sha256=media[EVENT_DLL],
                    compilerSha256=media['message-compiler.json'], templateSha256=media['NativeEventLog.wxs'])
        versions = (('old', '0.1.3', 'cb1668f976fc7ac9593d7769a20c7487e1959be0', '{9015D383-314B-5531-824A-48CD9A7CDEEC}'),
                    ('new', '0.1.4', '170eb55a178f121aa570d42730b572cfc4bf9093', '{AE770D0F-3583-512C-9B5A-12A7ED6CE2AE}'))
        assert inputs['revision'] == versions[1][2]
    for variant, version, revision, code in versions:
        build = builds[variant] = json.loads((directory/variant/'build.json').read_bytes())
        if update and not candidate and variant == 'new':
            assert {k: v for k, v in build.items() if k not in ('sha256', 'repeatedSha256')} == expected
            assert build['templateSha256'] == builds['old']['templateSha256']
            assert build['eventMessages']['sha256'] == builds['old']['eventMessages']['sha256']
            assert build['eventMessages']['compilerSha256'] != builds['old']['eventMessages']['compilerSha256']
        elif not update:
            assert build['archiveSha256'] == EXPECTED[variant+'.zip']
            assert build['builderSha256'] == media['build.py']
            assert build['templateSha256'] == media['Prototype.wxs']
        verify_sdk(build)
        if candidate and 'processGuard' in build:
            # verify_pair has authenticated the complete MSI and its exact original build receipt.
            guard = build['processGuard']
            assert 'utilSha256' not in build and guard['revision'] == revision
            assert guard['architecture'] == 'x64' and guard['target'] == 'x86_64-pc-windows-msvc'
            assert guard['sha256'] == guard['repeatedSha256']
        else:
            assert build['utilSha256'] == EXPECTED['util.nupkg']
        assert build['version'] == version and build['revision'] == revision and build['productCode'] == code
        assert build['upgradeCode'] == '5cc2816a-e16b-505c-9063-12526abf607f'
        package = directory/variant/'prototype.msi'
        with package.open('rb') as binary:
            assert binary.read(8) == bytes.fromhex('d0cf11e0a1b11ae1')
        assert sha(package) == build['sha256'] == build['repeatedSha256']
        registrations[variant] = dict(productCode=code, name='Immich Folder Watch Rust Prototype (x64)', version=version)
    assert builds['old']['packageCode'] != builds['new']['packageCode']
    assert builds['old']['sha256'] != builds['new']['sha256']
    stages = {}
    before = {}
    phases = trial_stages(media)
    assert (phases == GUARDED_STAGES) == ('processGuard' in builds['new'])
    if phases == GUARDED_STAGES:
        assert 'worker_flow.py' in media
    for stage in phases:
        package = 'old' if stage in ('install', 'repair') else 'new'
        refused = stage in ('blocked', 'blocked-worker')
        active = None if stage == 'uninstall' else ('old' if refused else package)
        row = stages[stage] = json.loads((directory/(stage+'.json')).read_bytes())
        if stage == 'install' and builds['new']['revision'] in (
                '239ac522b75e520faef213caf4c8eb60f67006d4', '55eead6822509b025979cf925052a50540d51928'):
            verify_advertisement(row['advertisement'], builds['new'])
        after = {active: registrations[active]} if active else {}
        assert row['stage'] == stage and row['msiSha256'] == builds[package]['sha256'] and row['actorSid'] == 'S-1-5-18'
        assert (row['before'], row['after']) == (before, after)
        assert row['files'] == (builds[active]['files'] if active else {})
        assert row['exitCode'] == (1603 if refused else 0)
        if refused:
            log = (directory/(stage+'.log')).read_bytes()
            assert row['refusal'] == 'Quit the Rust prototype in every session before changing this installation.'
            assert any(row['refusal'].encode(encoding) in log for encoding in ['ascii','utf-16le'])
        if stage in ('repair', 'repair-update'):
            assert row['removedForRepair'] == 'immich-folder-watch-worker.exe'
            if update:
                assert row['removedResourceForRepair'] == EVENT_DLL
        if update:
            verify_event_provider(row['eventProvider'], builds.get(active))
        if candidate:
            verify_installed_check(row, builds['new'], media)
        before = after
    extra = {}
    if clean:
        check = runpy.run_path(str(HERE/'prototype_msi_clean.py'))
        extra['clean'] = check['verify'](directory, builds, media, stages['install'], globals())
    elif 'cleanSha256' in stages['install'] or any(directory.glob('clean-*')):
        raise ValueError('Unexpected clean installation evidence.')
    return dict(**extra, builds={key: row['sha256'] for key,row in builds.items()},
                productCodes={key: row['productCode'] for key,row in builds.items()},
                returnCodes={stage: row['exitCode'] for stage,row in stages.items()},
                files={str(file.relative_to(directory)): sha(file) for file in sorted(directory.rglob('*')) if file.is_file()})


def read_cabinet(msi, expected):
    import re
    from collections import Counter
    with tempfile.TemporaryDirectory() as work:
        area = Path(work)
        cabinet = area/'prototype.cab'
        with cabinet.open('xb') as stream:
            subprocess.run(['7z','x','-so','-tCompound',msi,'prototype.cab'], stdout=stream, check=True)
        listing = subprocess.check_output(['7z','l','-ba','-slt','-tCab',cabinet], text=True)
        ids = [line.removeprefix('Path = ') for line in listing.splitlines() if line.startswith('Path = ')]
        if len(set(ids)) != len(expected) or len(ids) != len(expected) or any(
                not re.fullmatch(r'[A-Za-z0-9._]{1,72}', ident) or ident in ('.','..') for ident in ids):
            raise ValueError('Unexpected MSI cabinet file identifiers.')
        payload = area/'payload'
        payload.mkdir()
        subprocess.run(['7z','x','-tCab',f'-o{payload}',cabinet], capture_output=True, check=True)
        hashes = {ident: sha(payload/ident) for ident in ids}
        if Counter(hashes.values()) != Counter(expected.values()):
            raise ValueError('The desktop MSI cabinet differs from the original verified archive.')
        return hashes


def verify_shortcut_installation(generation, build):
    """Bind the standard user's shortcut and all three images to the returned MSI."""
    assert generation['productCode'] == generation['entry']['productCode'] == build['productCode']
    assert generation['revision'] == build['revision']
    assert generation['images'] == {name: digest for name, digest in build['files'].items()
                                    if name.endswith('.exe')}


def verify_trial(output):
    import fcntl
    inputs = json.loads((output/'inputs.json').read_bytes())
    clean_selected(inputs)
    if inputs.get('msiReboot') or 'prototype_msi_reboot.py' in inputs['msiBuildInputs']:
        return runpy.run_path(str(HERE/'prototype_msi_reboot_verify.py'))['verify_trial'](output, globals())
    installation = json.loads((output/'installation.json').read_bytes())
    native = output/'native-com1-result.json'
    result = json.loads(native.read_bytes())
    assert inputs['trial'] == installation['trial'] == 'prototype-msi'
    assert installation['completed'] and installation['uiResultAccepted'] and installation['shutdownAcknowledged']
    ram_mib = installation['ramMiB']
    assert ram_mib in (2048, 3072, 4096) and installation['scratchRemoved']
    assert installation['qemuMemory']['base-memory'] == ram_mib*1024**2
    assert installation['qemuMemory'].get('plugged-memory', 0) == 0
    assert installation['encryptedDisk']['keyDestroyed'] and installation['encryptedDisk']['removed']
    assert any(event.get('guest') is True and event.get('reason') == 'guest-shutdown'
               for event in installation['shutdownEvents'])
    assert installation['nativeDesktopSha256'] == sha(native)
    runpy.run_path(str(HERE/'prototype_msi_user.py'))['verify'](inputs, installation['desktop'], result)
    verified = verify_native_outputs(output/'installer', inputs)
    cabinets = {}
    for version in ('old', 'new'):
        directory = output/'installer'/version
        build = json.loads((directory/'build.json').read_bytes())
        verify_shortcut_installation(result['generations'][version], build)
        files = build['files'].copy()
        if 'old.msi' in inputs['msiBuildInputs']:
            files[EVENT_DLL] = build['eventMessages']['sha256']
        cabinets[version] = read_cabinet(directory/'prototype.msi', files)
        if EVENT_DLL in files:
            assert cabinets[version]['EventMessages'] == files[EVENT_DLL]
    verified['cabinetFileDigests'] = cabinets
    for stage in trial_stages(inputs['msiBuildInputs']):
        assert json.loads((output/'installer'/(stage+'.json')).read_bytes()) == result['stages'][stage]
    with (Path.home()/'.local/share/ifw-qa/server2025-x64/guest-slot.lock').open('rb') as slot:
        fcntl.flock(slot, fcntl.LOCK_EX | fcntl.LOCK_NB)
    verified.update(revision=inputs['revision'], nativeSha256=sha(native), inputsSha256=sha(output/'inputs.json'),
                    installationSha256=sha(output/'installation.json'), actor=result['userSid'], profile=result['profile'],
                    uploads=result['uploadedSha256'], guestSlotAvailable=True, guestRamMiB=ram_mib)
    (output/'verified.json').write_text(json.dumps(verified, indent=2, sort_keys=True)+'\n', encoding='utf-8')
    return verified


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Verify the native installer files and both independent result channels.')
    parser.add_argument('evidence', type=Path)
    evidence = parser.parse_args().evidence
    if 'shipping.msi' in json.loads((evidence/'inputs.json').read_bytes())['msiBuildInputs']:
        runpy.run_path(str(HERE/'prototype_msi_events.py'))['verify_trial'](evidence)
    else:
        verify_trial(evidence)
