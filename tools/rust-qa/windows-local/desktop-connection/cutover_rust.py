"""Host-only checks for the private GNU LLVM client and Rust MSI WPF trial."""
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import runpy
import shutil
import zipfile

HERE = Path(__file__).resolve().parent
BUILDER = HERE.parents[3]/'tools/rust-qa/prototype/msi'
SUPPORT = runpy.run_path(str(HERE/'prototype_msi_disc.py'))
SHA = SUPPORT['sha']
REVISION = '55eead6822509b025979cf925052a50540d51928'
ARCHIVE = '1a9085e61a6e612aa52be6d1f48f4cdef9da4b6a8556ad2ea36d47b00f60573f'
TRIAL = '844e14049fff390943a1180d3b7dc03a7585048d912888aedf0ee477a8d00ecc'
PRODUCT = '{49CDD0D7-6CB8-57BF-9755-A302B1363355}'
UPGRADE = 'immich-folder-watch-upgrade.exe'
CLIENT = '1455e8503cc2bbe0aba2371d7205290015bb8940898f26b559476e14009aad89'
RECEIPT = '0f8033a83b865081543424156cab63a41de55aedae15b02990d9508576cc9a36'
EVENT = dict(name='ImmichFolderWatchMessages.dll',
             sha256='1570b4fb61b2e627c206789240e999ca5ec71793af364b0447265e36aae0eb54')
PINS = {'new.zip': ARCHIVE, 'successor.msi': TRIAL, UPGRADE: CLIENT, 'client-build.json': RECEIPT,
        'release.msi': '419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187'}


def description(files):
    actual = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    if actual != 'c20c1e86da34f1b6a7b7fb83f479a90193641d2a8f4661615d7a8cd515883f87':
        raise ValueError('Different x64 portable files')
    return dict(revision=REVISION, archiveSha256=ARCHIVE, version='3.0.5', productCode=PRODUCT,
                packageCode='{63067D6A-6E2F-5C22-BF2B-B297BEF8A741}', sha256=TRIAL, repeatedSha256=TRIAL,
                clientSha256=CLIENT, compilerReceiptSha256=RECEIPT, files=files, eventMessages=EVENT,
                distributionApproved=False)


def encode(data):
    return (json.dumps(data, sort_keys=True, indent=2)+'\n').encode()


def stage(root, seed, package, client, receipt, trial, shipping):
    files = {'release.msi': shipping, 'new.zip': package, UPGRADE: client, 'client-build.json': receipt,
             'successor.msi': trial, 'prototype_msi_system.py': HERE/'cutover_system.py',
             'msi_support.py': HERE/'prototype_msi_system.py', 'seal_client.py': BUILDER/'seal_client.py'}
    for name in ('cutover_events.py', 'prototype_msi_events.py', 'prototype_msi_event_read.ps1', 'prototype_msi_launch.ps1'):
        files[name] = HERE/name
    directory = seed/'prototype-msi'
    directory.mkdir()
    for name, source in files.items():
        dest = directory/name
        shutil.copyfile(source, dest)
        if name in PINS and SHA(dest) != PINS[name]:
            raise ValueError('Different Rust cutover input ' + name)
    with zipfile.ZipFile(directory/'new.zip') as archive:
        hashes = {Path(n).name: hashlib.sha256(archive.read(n)).hexdigest() for n in archive.namelist()}
    info = json.loads((directory/'client-build.json').read_bytes())
    if (info['revision'] != REVISION or info['packageSha256'] != ARCHIVE or info['target'] != 'x86_64-pc-windows-gnullvm'
            or info['sha256'] != CLIENT or info['replaySha256'] != CLIENT or info['name'] != UPGRADE
            or info['workerSha256'] != hashes['immich-folder-watch-worker.exe'] or info['format'] != 'ifw-upgrade-gnullvm-v1'):
        raise ValueError('The client does not match the actual x64 ZIP')
    (directory/'installed-profile').write_text(REVISION+'\n', encoding='ascii')
    (directory/'linux.json').write_bytes(encode(description(hashes)))
    SUPPORT['create_evidence_disk'](root, directory)
    return dict(clientRevision=REVISION, compilerReceiptSha256=RECEIPT, files={x.name: SHA(x) for x in directory.iterdir()})


def verify(dest, inputs, build):
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    base = description(build['files'])
    assert build == dict(base, client=build['client'])
    assert inputs['installedProfile'] and inputs['revision'] == REVISION and inputs['packageSha256'] == ARCHIVE
    pins = inputs['cutoverInputs']
    assert pins['compilerReceiptSha256'] == RECEIPT and pins['clientRevision'] == REVISION
    media = pins['files']
    assert all(media[key] == value for key, value in PINS.items())
    assert media['linux.json'] == hashlib.sha256(encode(base)).hexdigest()
    assert media['installed-profile'] == hashlib.sha256((REVISION+'\n').encode()).hexdigest()
    assert set(media) == set(PINS) | {'linux.json', 'installed-profile', 'BOUND.ID', 'prototype_msi_system.py',
                                     'msi_support.py', 'seal_client.py', 'cutover_events.py', 'prototype_msi_events.py',
                                     'prototype_msi_event_read.ps1', 'prototype_msi_launch.ps1'}
    started = json.loads((dest/'started.json').read_text(encoding='utf-8-sig'))
    assert started['userSid'] == 'S-1-5-18' and started['scriptSha256'] == media['prototype_msi_system.py']
    assert started['builderSha256'] == media['seal_client.py']
    runtime = json.loads((dest/'runtime.json').read_bytes())
    assert PureWindowsPath(runtime['systemDll']) == PureWindowsPath(r'C:\Windows\System32\ucrtbase.dll')
    assert runtime['vcInstalled'] is False and runtime['registry'] == {'32': None, '64': None}
    assert re.fullmatch('[a-f0-9]{64}', runtime['dllSha256'])
    for stage in ('install', 'mismatch', 'active', 'rollback', 'commit', 'downgrade', 'return'):
        record = json.loads((dest/(stage+'.json')).read_bytes())
        assert record['systemUcrtSha256'] == runtime['dllSha256']
        present = stage in ('commit', 'downgrade')
        assert record['shortcutPresent'] is present
        SUPPORT['verify_event_provider'](record['eventProvider'], build if present else None)
        if present:
            assert PureWindowsPath(record['workerPath']) == PureWindowsPath(
                r'C:\Program Files\Immich Folder Watch Rust Successor\immich-folder-watch-worker.exe')
        else:
            assert record['workerPath'] is None
    SUPPORT['read_cabinet'](dest/'candidate/prototype.msi', {**build['files'], EVENT['name']: EVENT['sha256']})
