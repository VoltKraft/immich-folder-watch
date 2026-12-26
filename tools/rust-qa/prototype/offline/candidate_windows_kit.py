"""Check the mixed x64 source TAR against the other downloads without running the kit."""
import hashlib
import json
from pathlib import PurePosixPath
import tarfile

from candidate_msi_source import digest, git, require
from candidate_packs import archive
from candidate_project import encoded, input_set
import kit_fixtures

KIT = 'windows-x64-sources'
TARGET = 'x86_64-pc-windows-gnullvm'
STARTER = 'x86_64-pc-windows-msvc'
PROGRAMS = {'desktop': 'immich-folder-watch', 'worker': 'immich-folder-watch-worker',
            'starter': 'Start-Immich-Folder-Watch'}
# Independent of the assembler and the downloaded manifests.
VENDORS = {
    'desktop-vendor.tar': kit_fixtures.VENDOR,
    'reference/desktop-vendor.json': kit_fixtures.RECEIPT,
    'worker-vendor.tar': 'e7f21ed6164a0a1d59cfa78f251ce838ed14a858a36bfbb92726ba850c270c43',
    'reference/worker-vendor.json': '8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937',
}


def input_record(revision, files):
    registry, locks = input_set.registry_pins(revision)
    gui = git('cat-file', 'blob', revision + ':rust/audit/gui-text-inputs.json')
    hyper, = (name for name in files if PurePosixPath(name).parent.as_posix() == input_set.REALTIME.as_posix())
    return dict(revision=revision, locks=locks, registry=input_set.REGISTRY.as_posix(),
                cargoHome=input_set.CARGO_HOME.as_posix(), registryArchives=len(registry),
                projectedArchives=input_set.projected_archives(revision, registry),
                guiOriginals=input_set.GUI.as_posix(), guiReviewSha256=digest(gui),
                guiInputCount=len(input_set.gui_pins(revision, json.loads(gui))),
                hyperUtilArchive=hyper, noticeInventory=None, notices={}, files=files)


def read_tar(stream, expected_sha):
    """Stream regular files once. Rebuild the assembler's headers and padding to detect hidden data."""
    files, inputs = {}, {}
    canonical = hashlib.sha256()
    size = 0
    with tarfile.open(fileobj=stream, mode='r|') as source:
        for item in source:
            name = item.name
            require(item.type == tarfile.REGTYPE and name not in files and len(files) < 500,
                    'Repeated, irregular or extra Windows kit entry')
            header = tarfile.TarInfo(name)
            header.size = item.size
            header.mode = 0o644
            raw = header.tobuf()
            canonical.update(raw)
            file = hashlib.sha256()
            with source.extractfile(item) as data:
                while block := data.read(1024 * 1024):
                    canonical.update(block)
                    file.update(block)
            padding = -item.size % tarfile.BLOCKSIZE
            canonical.update(bytes(padding))
            size += len(raw) + item.size + padding
            files[name] = file.hexdigest()
            if name.startswith('inputs/'):
                inputs[name[7:]] = dict(bytes=item.size, sha256=files[name])
    end = 2 * tarfile.BLOCKSIZE
    canonical.update(bytes(end + (-(size + end) % tarfile.RECORDSIZE)))
    require(canonical.hexdigest() == expected_sha, 'Different Windows kit headers, padding or trailing data')
    return files, inputs


def references(revision, compiler, payload, archives, binaries):
    entries = dict(binaries['files'])
    del entries['SHA256SUMS']
    programs = {name + '.exe': entries[name + '.exe'] for name in PROGRAMS.values()}
    package = dict(revision=revision, packageSha256=archives['package'], repeatSha256=archives['package'],
                   comparison='two portable assemblies from one compiler pair', entries=entries,
                   compilerInputs={key: dict(digest='sha256:' + archives[key]) for key in ('desktop', 'worker')},
                   inventory=dict(sha256=binaries['portableSpdxSha256'], boundPrograms=programs))
    require(payload.read('windows-package.json') == encoded(package), 'Different x64 portable receipt')
    rows = {'portable-package.json': digest(encoded(package)), 'third-party-notices.zip': entries['third-party-notices.zip']}
    sources = compiler.read('prototype-worker/sources.json')
    worker = json.loads(sources)
    require(worker['target'] == input_set.TARGET
            and worker['filteredSourceManifestSha256'] == VENDORS['reference/worker-vendor.json'],
            'Different worker source tree')
    rows['worker-sources.json'] = digest(sources)
    for role, name in PROGRAMS.items():
        path = {'desktop': 'desktop/compiler.json', 'worker': 'worker/build.json',
                'starter': 'worker/launcher-compiler.json'}[role]
        raw = compiler.read('prototype-' + path)
        row = json.loads(raw)
        require(row['revision'] == revision and row['target'] == (STARTER if role == 'starter' else TARGET)
                and digest(raw) == entries[name + '-compiler.json'], 'Different kit compiler for ' + role)
        if role == 'desktop':
            require(row['registryReceiptSha256'] == kit_fixtures.RECEIPT, 'Different desktop source tree')
        rows[role + '.json'] = digest(raw)
    return {'reference/' + name: value for name, value in rows.items()}


def check(directory, records, report):
    """Run after the four packs, shared dependency plan, installed payloads and compiler ZIPs agree."""
    revision = report['revision']
    hashes = report['windowsKit']
    require('x64' in report.get('installers', {}), 'Verify both Windows installer downloads before the source kit')
    archives = dict(package=report['installers']['x64']['portableSha256'],
                    desktop=hashes['desktop.zip'], worker=hashes['worker.zip'])
    expected = dict(VENDORS)
    expected['project.pack'] = report['sources'][KIT]['sha256']['project.pack']
    for name in ('README.md', 'replay.py'):
        path = 'tools/rust-qa/prototype/offline/windows/' + name
        expected[name] = digest(git('cat-file', 'blob', revision + ':' + path))
    with archive(directory, records['windows-compiler-x64']) as compiler, \
            archive(directory, records['windows-payload-x64']) as payload:
        expected.update(references(revision, compiler, payload, archives, report['windowsBinaries']['x64']))
    with archive(directory, records[KIT]) as source, source.open(KIT + '.tar') as stream:
        files, inputs = read_tar(stream, hashes[KIT + '.tar'])
    paths = {'inputs/' + name: row['sha256'] for name, row in inputs.items()}
    require(digest(encoded(paths)) == report['dependencies'][KIT]['pathsSha256'], 'Different Windows kit inputs')
    expected.update(paths)
    manifest = dict(revision=revision, target=TARGET, starterTarget=STARTER, compilerArchives=archives,
                    files=expected, inputs=input_record(revision, inputs))
    require(files == {**expected, 'kit.json': digest(encoded(manifest))}, 'Different Windows kit contents or manifest')
    return dict(files=len(files), manifestSha256=files['kit.json'], vendors=VENDORS,
                packageReceiptSha256=files['reference/portable-package.json'])
