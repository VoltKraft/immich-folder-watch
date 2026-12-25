"""Reconstruct the historical x64 packaging records and payload, without binding an MSI."""
import json
from pathlib import Path, PureWindowsPath
import runpy
import subprocess
import sys
import uuid
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recipient_package as package
from recipient_package import PROTO, REVISION, ROOT, require, sha

TARGET = 'x86_64-pc-windows-msvc'
MSI = 'ea46cf2f49b6ba6db53ab561aaaa81f4d3d0571d4f0177fcb2d274a463755eff'
PORTABLE = '5e8649671de9553024eddd94b863b32f36c6787746be18af805ac26f9544cd72'
# Original zip -j inputs include the hosted file times. These two values are
# historical metadata in windows-package.json, never digests of our fresh ZIPs.
HOSTED_INPUTS = {
    'desktop': '2e4d84001a96a7555c6150ee19ffda2eda9138ab766c9e1a9dda7a7a417c261c',
    'worker': 'c1fb1326ab8406354eea06dbe8a20b2b91fd906118afd1a5a118bf0f05238f18',
}
RECORDS = {
    'desktop': 'c402402e8829c0de50dbf32ab8fc9251ace57de62a2a381bf3129893b3f07e48',
    'worker': 'fec9f8db5917f8717f11c3b47450af41dddc1ace6599e7644372ad42da3cc38b',
    'starter': '76d8c30db3aa1b179a12bee73749552b15903d913353686e911368f81bd41ca2',
    'guard': '07be57f085e7d5640ae4d2d7d26f0137462a0a8cae6b0c2cffdd305ac05d7afc',
    'message': package.PINS['x64/message.json'],
    'portable': '1a7f7ccd91f6db5a857211f58a842f7aced24b1de9f9ce2e4be75d0f994f64c7',
    'msi': package.PINS['x64/msi.json'],
}


def encode(role, record):
    data = json.dumps(record, sort_keys=role not in ('starter', 'message'), indent=2) + '\n'
    if role in ('starter', 'message', 'msi'):
        data = data.replace('\n', '\r\n')
    require(sha(data.encode()) == RECORDS[role], 'Different historical record for ' + role)
    return data.encode()


def support(folder):
    """Recreate the Windows metadata separately from the current Linux support builds."""
    import candidate
    import process_guard
    import windows_codegen as code
    import named_imports as named
    import build_windows_launcher as launcher

    pin = json.loads((ROOT / 'rust/toolchain-inputs.json').read_bytes())
    version = [f"rustc {pin['version']} ({pin['commit'][:9]} 2026-11-09)", 'binary: rustc',
               'commit-hash: ' + pin['commit'], 'commit-date: 2026-11-09', 'host: ' + TARGET,
               'release: ' + pin['version'], 'LLVM version: 23.1.5']
    distribution = pin['targets'][TARGET]['rust']['sha256']
    linker = code.LINKERS[TARGET]
    generation = dict(rustc=version, rustDistributionSha256=distribution, linker='rust-lld.exe',
                      linkerSha256=linker, linkerFlavor='lld-link', linkFlags=code.LINK_FLAGS,
                      debugInfo=0, remappedSourceRoots=['/ifw/source'], coffTimestamp=0, debugDirectoryBytes=0)
    guard = process_guard.named_receipt('x64', REVISION, named.IMAGES[named.GUARD]['x64'], generation)
    encode('guard', guard)
    first = folder.parent / 'support'
    first.mkdir()
    # The first link supplies the DLL for the historical description. The
    # temporary empty receipt is never read or included in the package.
    package.support(first, 'x64', b'', guard)
    msg = candidate.MESSAGE
    binary = (first / 'message-resource' / msg['DLL']).read_bytes()
    windows = PureWindowsPath(r'D:\a\immich-folder-watch\immich-folder-watch\artifacts\rust\toolchain')
    tool = windows / 'lib/rustlib' / TARGET / 'bin/rust-lld.exe'
    event = dict(revision=REVISION, target=TARGET,
                 source=dict(path=msg['SOURCE'], **msg['describe']((ROOT / msg['SOURCE']).read_bytes())),
                 resource=msg['RESOURCE'], tools={'rust-lld.exe': dict(path=str(tool), size=122674176, sha256=linker)},
                 commands=[msg['command'](TARGET)], rustc=version, rustDistributionSha256=distribution,
                 dll=dict(name=msg['DLL'], **msg['describe'](binary), **msg['inspect'](binary, TARGET)))
    package.support(folder, 'x64', encode('message', event), guard)
    for name in (named.STARTER, named.GUARD, 'message-resource/' + msg['DLL']):
        require((folder / name).read_bytes() == (first / name).read_bytes(), 'Support link changed')
    image = folder / named.STARTER
    starter = dict(revision=REVISION, target=TARGET, sha256=launcher.sha(image),
                   sourceSha256=launcher.sha(ROOT / launcher.SOURCE), entryPoint='ifw_start',
                   imports=launcher.inspect_image(image, TARGET), rustc=version, linkerSha256=linker,
                   codegen=generation, generatedImportSha256=named.hashes(launcher.IMPORTS),
                   importBuilderSha256=launcher.sha(Path(named.__file__)))
    return guard, encode('starter', starter)


def historical_application(role, raw):
    """Restore only the registry field. All other serialized fields must already match."""
    if role == 'desktop':
        reduced = package.REDUCED_VENDOR.encode()
        require(raw.count(reduced) == 1 and json.loads(raw)['registryReceiptSha256'] == package.REDUCED_VENDOR,
                'Expected the reduced registry')
        historical = raw.replace(reduced, package.ORIGINAL_VENDOR.encode())
        require(sha(historical) == RECORDS[role], 'Different editor link record')
        return historical
    require(role == 'worker' and sha(raw) == RECORDS['worker'], 'Different worker link record')
    return raw


def applications(folder, starter):
    normalize = runpy.run_path(str(PROTO / 'offline/windows/replay.py'))['comparable_receipt']
    reports = {}
    for role, name, receipt, field in (
            ('desktop', 'immich-folder-watch.exe', 'compiler.json', 'executableSha256'),
            ('worker', 'immich-folder-watch-worker.exe', 'build.json', 'sha256')):
        pair = Path('/pair') / ('prototype-' + role)
        image = (pair / name).read_bytes()
        raw = (pair / receipt).read_bytes()
        fresh = json.loads(raw)
        historical = historical_application(role, raw)
        reports[role] = package.compare_program(image, fresh, json.loads(historical), normalize, field, reduced=True)
        reports[role].update(freshReceiptSha256=sha(raw), historicalReceiptSha256=sha(historical))
        with ZipFile(folder / (role + '.zip'), 'x') as archive:
            archive.writestr(name, image)
            archive.writestr(receipt, historical)
            if role == 'worker':
                archive.write(folder / 'Start-Immich-Folder-Watch.exe', 'Start-Immich-Folder-Watch.exe')
                archive.writestr('launcher-compiler.json', starter)
    return reports


def portable(folder):
    """Run both assemblies and the product's VM unpacker before recreating the outer ZIP."""
    review = ROOT / 'artifacts/rust/combined-profile/runs/candidate/inventory.json'
    repeat = folder / 'repeat'
    for output in (folder, repeat):
        subprocess.run([sys.executable, '-B', PROTO / 'package.py', 'windows-x64',
                        '--desktop', folder / 'desktop.zip', '--worker', folder / 'worker.zip',
                        '--notices', review, '--output', output], check=True, stdout=sys.stderr)
    archive = folder / 'immich-folder-watch-windows-x64.zip'
    reference = package.KIT / 'reference'
    reference.mkdir(parents=True)
    with ZipFile(archive) as bundle:
        notices = bundle.read(archive.stem + '/third-party-notices.zip')
    (reference / 'third-party-notices.zip').write_bytes(notices)
    kit = runpy.run_path(str(PROTO / 'offline/windows/kit.py'))
    record = kit['candidate_receipt'](archive, repeat / archive.name, REVISION,
                                      dict(HOSTED_INPUTS, package=PORTABLE), reference)
    (reference / 'portable-package.json').write_bytes(encode('portable', record))
    return archive


def main():
    require(Path.cwd() == ROOT and sys.flags.isolated and sys.dont_write_bytecode, 'Use public_pair.sh --payload')
    sys.path.insert(0, str(PROTO / 'msi'))
    import candidate
    import inventory

    folder = Path('/scratch/x64')
    folder.mkdir()
    guard, starter = support(folder)
    programs = applications(folder, starter)
    archive = portable(folder)
    # Keep the product builder intact. Supply the known first-parent count
    # separately because the source pack deliberately has only one commit.
    def identity(arch, rev):
        require((arch, rev) == ('x64', REVISION), 'Unexpected product identity')
        return dict(revision=rev, architecture=arch, target=TARGET, experimental=False,
                    upgradeCode=str(candidate.FAMILIES[arch]), version='0.2.2526',
                    productCode='{' + str(uuid.uuid5(candidate.FAMILIES[arch], 'product ' + rev)).upper() + '}')

    candidate.identity = identity
    recipe = inventory.windows_recipe(folder, 'x64', REVISION, guard, private=True)
    record = encode('msi', dict(recipe, sha256=MSI, repeatedSha256=MSI))
    payload = package.payload('x64', folder, archive, guard)
    out = Path('/out')
    (out / 'historical-build.json').write_bytes(record)
    report = dict(revision=REVISION, programs=programs, portableSha256=sha(archive.read_bytes()),
                  payloadSha256=payload, historicalBuildSha256=sha(record), expectedMsiSha256=MSI,
                  templateSha256=recipe['templateSha256'], packageCode=recipe['packageCode'],
                  historicalRecordsReconstructed=True, msiRebuilt=False, distributionApproved=False)
    (out / 'comparison.json').write_bytes((json.dumps(report, indent=2, sort_keys=True) + '\n').encode())
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    main()
