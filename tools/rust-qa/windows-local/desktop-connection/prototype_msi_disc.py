"""Supply the offline MSI build inputs and retrieve approved files after the guest stops."""
import hashlib
import json
from pathlib import Path
import secrets
import shutil
import subprocess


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
    for name in [*(f'{variant}/{item}' for variant in ('old', 'new') for item in BUILD_RESULTS),
                 *(stage+suffix for stage in STAGES for suffix in ('.log', '.json')), 'error.txt', 'runtime.json', 'started.json', 'preflight.json']:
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
        for variant in ('old', 'new'):
            built = destination/variant
            facts = json.loads((built/'build.json').read_bytes())
            assert sha(built/'prototype.msi') == facts['sha256'] == facts['repeatedSha256']
            assert facts['archiveSha256'] == EXPECTED[variant+'.zip']
        local_disk.unlink()


def verify_native_outputs(directory, inputs):
    """Match the returned media with the exact source inputs and Installed Product records."""
    start = json.loads((directory/'started.json').read_bytes())
    assert start['userSid'] == 'S-1-5-18'
    assert start['scriptSha256'] == inputs['msiBuildInputs']['prototype_msi_system.py']
    assert start['builderSha256'] == inputs['msiBuildInputs']['build.py']
    preflight = json.loads((directory/'preflight.json').read_bytes())
    assert preflight['actorSid'] == 'S-1-5-18' and preflight['utf8Mode'] == 1
    builds = {}
    registrations = {}
    for variant, version, revision, code in (
        ('old', '0.1.1', '37e3c37c34615a39285dd168b948ee133ca76ac7', '{05D4DFF1-D616-5CD2-880E-760E0CEC3676}'),
        ('new', '0.1.2', inputs['revision'], '{0E974178-92D9-51C6-A606-DB548D43B689}'),
    ):
        build = builds[variant] = json.loads((directory/variant/'build.json').read_bytes())
        assert build['archiveSha256'] == EXPECTED[variant+'.zip']
        assert build['sdkSha256'] == EXPECTED['wix.nupkg'] and build['utilSha256'] == EXPECTED['util.nupkg']
        assert build['builderSha256'] == inputs['msiBuildInputs']['build.py']
        assert build['templateSha256'] == inputs['msiBuildInputs']['Prototype.wxs']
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
    for stage, package, active in [('install','old','old'), ('repair','old','old'), ('blocked','new','old'),
                                   ('upgrade','new','new'), ('uninstall','new',None)]:
        row = stages[stage] = json.loads((directory/(stage+'.json')).read_bytes())
        after = {active: registrations[active]} if active else {}
        assert row['stage'] == stage and row['msiSha256'] == builds[package]['sha256'] and row['actorSid'] == 'S-1-5-18'
        assert (row['before'], row['after']) == (before, after)
        assert row['files'] == (builds[active]['files'] if active else {})
        assert row['exitCode'] == (1603 if stage == 'blocked' else 0)
        if stage == 'blocked':
            log = (directory/'blocked.log').read_bytes()
            assert row['refusal'] == 'Quit the Rust prototype in every session before changing this installation.'
            assert any(row['refusal'].encode(encoding) in log for encoding in ['ascii','utf-16le'])
        if stage == 'repair':
            assert row['removedForRepair'] == 'immich-folder-watch-worker.exe'
        before = after
    return dict(builds={key: row['sha256'] for key,row in builds.items()},
                productCodes={key: row['productCode'] for key,row in builds.items()},
                returnCodes={stage: row['exitCode'] for stage,row in stages.items()},
                files={str(file.relative_to(directory)): sha(file) for file in sorted(directory.rglob('*')) if file.is_file()})


def read_cabinet(msi, expected):
    import re
    import tempfile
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


def verify_trial(output):
    import fcntl
    import runpy
    inputs = json.loads((output/'inputs.json').read_bytes())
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
        cabinets[version] = read_cabinet(directory/'prototype.msi', build['files'])
    verified['cabinetFileDigests'] = cabinets
    for stage in STAGES:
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
        import runpy
        runpy.run_path(str(HERE/'prototype_msi_events.py'))['verify_trial'](evidence)
    else:
        verify_trial(evidence)
