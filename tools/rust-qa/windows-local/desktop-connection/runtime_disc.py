"""Stage the portable archives and include the Microsoft installer only for legacy trials."""
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import zipfile


OLD_REVISION = '232be0d66636c77c5d8ce756a8c21a63bbc0bd8b'
OLD_ZIP = 'c938d7a057c181399c029331218758768685f7d3cb42443260909367a35d2c42'
UPDATE_CONTROLS = {
    '0caf81653c615fa148419f7e68d19b46aa8a39ba': '018fc3ae3b3668e01b55553a065157d7dc416f565f2c3716f7a932fe328a1348',
    '170eb55a178f121aa570d42730b572cfc4bf9093': 'b8fa6dcfc16b6400d06d31f4da1ab8de7a82872d492c2953077ff629b9643db8',
    '589014bd62d2fed1c67958b826e7429aeced0bf1': '2aae8a7b1de30c0b4a03389c8b4e2bb9022b8045b4a3af4c66dec699aae08bab',
    '6db0f777fa643773e802dbdd75d512fbf24802b5': '53fa0808f207b2d5c1ebc031c69f288641c7d3649094e9e0b2f504eb1de4b9be',
    '40f2829ac38cef1b35eb46cca7973a012f95220a': '1262c2e8233775062990484911a445f8e08e64e0a35d1fcaaf314c8a07949bde',
    'b37c2c1d9579771da50ba30476f1a2cae6598408': '655657102e81d27d7754afea131e8f0c1ac974511ec108c4913cba5d136acd16',
    '233e824254b506162ed8104c8b435bd8a5450500': '97a879fbb413086e4b256a432116c16b4948fb49632d7a106032dd384bcc547f',
    'd5d06cb0d73394c8fa0723933b7a75bb0358d61c': '4b6c2ee1e0c6c39a52749092dedba1ccccca024737ac5efa81b4be4ae4113d88',
    '1869f8e10c8632ac4511886a4018585c5378b51c': '696abbaca2d10cb875bfe5c0f98c180651f591e5aed3f52d503bb3797358805c',
    '6dc70469977e364a35faf196b97430897ff9f048': '3ae545dd2ea8533ea7365c0a47857fb12cb3d5c9ed310f299c261720123056f0',
    '661a100e28d81a19845ef54c2a4da242773486d7': '60bb6ed37f883dd36459f88867fc32ea0a8d72e75495e488523cad8be091e762',
    '624609e7bccf3dd809a137cc5f90f3e501a5fbba': 'c707f367c63732e9c030c25ff9ecdd1551229e81aeab8135f64d93fbd333472e',
    '1e88621dbe4f34af4f66a3edf59ae85e4b6780aa': 'c0ed58806a05c6f39f3ff557e1f9465ae2c9a86ee57fb9974996355f02f062c8',
    'e2b012b05c21100b903a8967507e39e25e52693f': '33f40aa361550cbd6aab6dea37ca5be15f599c4055ff22ac695cb9f2e673b558',
    '5fae0a1c166b32e5d5323eb722416df61aaa6eeb': 'd1220049632578c7892ae838c2d376a0ff9e77eef27bf5b4b3c746a1ebebcc43',
    '8c1996c23e1127bf22f6e94b9f0e0e60c5503477': '748edbfd4f5f783ddd4c1b2dae63bf7d41f92864fbe07c22fc6b377cc29b51b2',
    '6a25a83f9afa36127fb3617b2d3a152b0f38ed8a': '18f7ad016d02e13ff88fff5bde1c79b683ee5991fa530a4a3e16be6040316dbd',
}
UPDATE_RECEIPTS = {
    '0caf81653c615fa148419f7e68d19b46aa8a39ba': 'af1fa446c99d2934f54801645f4b52442b0ccf45f729f0adcb827ab708d6b588',
    '170eb55a178f121aa570d42730b572cfc4bf9093': '4f3164164d952f8c597d7bdb4e6c13c4adc195fe4d463f1989144a515a59e18d',
    '589014bd62d2fed1c67958b826e7429aeced0bf1': '844f61cf10935643b015247f5f705a44665268c18537da030edfa76270eb7008',
    '6db0f777fa643773e802dbdd75d512fbf24802b5': 'f550e9460f2e8dc3db64a8821a858c282c63ff0efa4131b73cdbb1004a90cc1b',
}
REDIST = '9c02c9ed120f671b900e6b9471d890e3b2414117a7e53f4ae2e855466fa2b7c9'
START = 'Start-Immich-Folder-Watch.exe'
PAIR = ('immich-folder-watch.exe', 'immich-folder-watch-worker.exe')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def stage_seed(seed, redist):
    if sha(redist) != REDIST:
        raise ValueError('Expected the verified Microsoft x64 v14 Redistributable.')
    shutil.copyfile(redist, seed/'VC_redist.x64.exe')
    shutil.copyfile(Path(__file__).with_name('install_vc_runtime.ps1'), seed/'install_vc_runtime.ps1')


def unpack(package, receipt, dest, files, *, launcher):
    members = {'README.md', 'LICENSE', 'REVISION.txt', 'third-party-notices.zip', *PAIR,
               'immich-folder-watch-compiler.json', 'immich-folder-watch-worker-compiler.json'}
    if launcher:
        members.update((START, Path(START).stem + '-compiler.json'))
    prefix = 'immich-folder-watch-windows-x64/'
    if set(receipt['entries']) != members:
        raise ValueError('Unexpected portable Windows package contents.')
    dest.mkdir(exist_ok=True)
    with zipfile.ZipFile(package) as archive:
        names = {prefix + name for name in members | {'SHA256SUMS'}}
        if set(archive.namelist()) != names or len(archive.namelist()) != len(names):
            raise ValueError('Unexpected portable Windows archive entries.')
        sums = archive.read(prefix+'SHA256SUMS').decode('ascii').splitlines()
        if {name: digest for digest,name in (s.split('  ', 1) for s in sums)} != receipt['entries']:
            raise ValueError('Portable Windows archive checksum list differs from the package receipt.')
        for name in sorted(members | {'SHA256SUMS'}):
            path = dest/name
            with archive.open(prefix+name) as source, path.open('wb') as out:
                shutil.copyfileobj(source, out)
            digest = sha(path)
            if name in members and digest != receipt['entries'][name]:
                raise ValueError(f'Portable archive digest differs for {name}.')
            files[dest.name + '/' + name] = digest


def uses_system_ucrt(app, receipt, imports):
    metadata = {name: json.loads((app/(Path(name).stem + '-compiler.json')).read_bytes())
                for name in (*PAIR, START)}
    targets = {metadata[name]['target'] for name in PAIR}
    if targets == {'x86_64-pc-windows-msvc'}:
        return False
    if (targets != {'x86_64-pc-windows-gnullvm'} or metadata[START]['target'] != 'x86_64-pc-windows-msvc'
            or set(metadata[START]['imports']) != {'kernel32.dll', 'user32.dll'}):
        raise ValueError('Expected the LLVM-MinGW pair and a starter without the VC download prompt.')
    for name, info in metadata.items():
        field = 'executableSha256' if name == PAIR[0] else 'sha256'
        if info['revision'] != receipt['revision'] or info[field] != receipt['entries'][name]:
            raise ValueError(f'Compiler receipt does not identify this package member: {name}')
    probe = runpy.run_path(str(Path(__file__).resolve().parents[2]/'prototype/gnullvm.py'))['probe']
    allowed = {dll + '.dll' for dll in probe.SYSTEM}
    for name in PAIR:
        dlls = {dll.lower() for dll in imports[name]}
        if 'api-ms-win-crt-runtime-l1-1-0.dll' not in dlls or not dlls <= allowed:
            raise ValueError(f'Unexpected runtime imports for {name}.')
    return True


def stage_ucrt(job, package, receipt, files, imports):
    unpack(package, receipt, job/'app', files, launcher=True)
    if not uses_system_ucrt(job/'app', receipt, imports):
        raise ValueError('Use --runtime-control for an archived MSVC candidate.')
    return dict(systemUcrt=True, launcherSha256=receipt['entries'][START])


def stage_packages(job, control, package, receipt, files, imports, *, update=False):
    previous, receipt_file, _ = control
    old = json.loads(receipt_file.read_bytes())
    revision = old['revision']
    allowed = UPDATE_CONTROLS if update else {OLD_REVISION: OLD_ZIP}
    digest = allowed.get(revision)
    if revision in UPDATE_RECEIPTS and sha(receipt_file) != UPDATE_RECEIPTS[revision]:
        raise ValueError('The portable control package uses a different build receipt.')
    if (digest is None or not sha(previous) == old['packageSha256'] == old['repeatSha256'] == digest
            or receipt['revision'] == revision):
        raise ValueError('Expected a pinned control archive with its double-build receipt and a newer candidate.')
    unpack(previous, old, job/'runtime-control', files, launcher=update)
    unpack(package, receipt, job/'app', files, launcher=True)
    system_ucrt = uses_system_ucrt(job/'app', receipt, imports)
    if system_ucrt and not update:
        raise ValueError('Use --system-ucrt for an LLVM-MinGW candidate on a fresh desktop.')
    result = dict(controlRevision=revision, controlPackageSha256=digest,
                  controlExecutables={n: old['entries'][n] for n in PAIR},
                  launcherSha256=receipt['entries'][START], redistributableSha256=REDIST)
    if system_ucrt:
        result['systemUcrt'] = True
    return result
