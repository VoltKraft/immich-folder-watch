"""Compare the early project, windows-rs imports and WiX source terms offline."""
import argparse
from hashlib import sha256
import io
import json
import lzma
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import recipient_imports as imports
sys.path.insert(0, str(HERE.parents[1] / 'msi'))
import wix_license as wix
sys.path.insert(0, str(HERE.parent))
import candidate_project as project
from candidate_project import require


def microsoft(records, cache, upstream, sources=None):
    require(imports.inputs.sha(upstream) == imports.UPSTREAM, 'Different windows-rs archive')
    reference = imports.references(upstream)
    libraries = {}
    for target in imports.TARGETS:
        crate = f'windows_{target}-0.52.6'
        filename = crate + '.crate'
        expected, = (value[1] for key, value in records.items() if Path(key).name == filename)
        package = cache / filename
        require(not package.is_symlink() and package.is_file(), 'Expected regular crate')
        raw = project.checked(package.read_bytes(), expected, filename)
        files = {}
        with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as archive:
            for item in archive:
                if item.isdir():
                    continue
                path = item.name.removeprefix(crate + '/')
                require(item.isfile() and item.name != path and path not in files, 'Unexpected import member')
                files[path] = archive.extractfile(item).read()
        libraries[target] = imports.compare(target, files, reference)
    report = dict(libraries=libraries, notices={name: imports.sha(reference[name])
                  for name in ('license-mit', 'license-apache-2.0')})
    if sources is not None:
        report['sourceTarSha256'] = select_sources(libraries, upstream, reference, sources)
    return report


def worker_imports(archive, reference):
    """The worker keeps eight notice pairs but only one of these target libraries."""
    expected = {}
    for target in imports.TARGETS:
        prefix = f'windows_{target}-0.52.6/'
        for name in ('license-mit', 'license-apache-2.0'):
            expected[prefix + name] = reference[name]
        if target == 'aarch64_msvc':
            name = imports.library(target)
            expected[prefix + name] = reference['crates/targets/' + target + '/' + name]
    found = {}
    crates = {f'windows_{target}-0.52.6' for target in imports.TARGETS}
    for item in archive:
        crate, _, path = item.name.partition('/')
        if crate in crates and (path.startswith('lib/') or path.startswith('license-')):
            require(item.isfile() and item.name in expected and item.name not in found
                    and archive.extractfile(item).read() == expected[item.name], 'Different worker import or notice')
            found[item.name] = imports.sha(expected[item.name])
    require(found.keys() == expected.keys(), 'Incomplete worker imports or notices')
    return found


def kit_imports(revision, kit, projects, expected, upstream, libraries):
    """Use the separately authenticated import report, never a checksum from the TAR itself."""
    import recipient_outputs
    report = json.loads(recipient_outputs.checked(projects, expected), object_pairs_hook=recipient_outputs.unique)
    require(report['revision'] == revision and report['windowsKitContents']['files'] == 500,
            'Different Windows kit report')
    checksum = report['windowsKit']['windows-x64-sources.tar']
    require(kit.is_file() and not kit.is_symlink() and imports.inputs.sha(kit) == checksum,
            'Different Windows kit')
    reference = imports.references(upstream)
    require(imports.registry(kit, reference) == libraries, 'Different kit and standalone imports')
    with tarfile.open(kit, 'r:') as source, source.extractfile('worker-vendor.tar') as data, \
            tarfile.open(fileobj=data, mode='r|') as worker:
        found = worker_imports(worker, reference)
    require(imports.inputs.sha(kit) == checksum, 'Changed Windows kit')
    return dict(projectsSha256=expected, kitSha256=checksum, registryAndDesktopTargets=sorted(libraries),
                workerFiles=found)


def select_sources(libraries, upstream, reference, output):
    """Reuse the reviewed GNU LLVM rebuild without requiring a historical Windows kit."""
    require(set(libraries) == set(imports.TARGETS) and
            all(libraries[target] == value for target, value in imports.EXPECTED.items()),
            'Different candidate import libraries')
    with tempfile.TemporaryDirectory() as work:
        bundle = imports.selection(upstream.resolve(), reference, Path(work))
        data = bundle.read_bytes()
        require(imports.sha(data) == imports.SELECTION, 'Changed import source selection')
        with output.open('xb') as stream:
            stream.write(data)
    return imports.SELECTION


def tree(revision):
    paths = {}
    for row in project.kit.git('ls-tree', '-rz', revision).split(b'\0')[:-1]:
        fields, path = row.split(b'\t', 1)
        mode, kind, oid = fields.split()
        require(kind == b'blob' and mode in (b'100644', b'100755'), 'Unexpected project entry')
        paths[path.decode()] = oid
    data = subprocess.check_output(['git', 'cat-file', '--batch'], cwd=project.kit.ROOT,
                                   input=b'\n'.join(paths.values()) + b'\n')
    stream = io.BytesIO(data)
    for path, oid in paths.items():
        name, kind, size = stream.readline().split()
        require(name == oid and kind == b'blob', 'Different project blob')
        content = stream.read(int(size))
        require(stream.read(1) == b'\n', 'Incomplete project blob')
        yield path, content
    require(not stream.read(), 'Unexpected extra blobs')


def wix_inputs(path):
    original = wix.source_inputs(path)
    # The full source also carries two architectures outside the two candidate targets.
    with tarfile.open(fileobj=wix.original(path, wix.WIX_SOURCE), mode='r:gz') as archive:
        for folder in ('Win32', 'ARM'):
            name = f'src/wix/wixnative/{folder}/mergemod.dll'
            original[name] = archive.extractfile(f'wix-{wix.WIX_REVISION}/{name}').read()
    return original


def expanded(name, data, limit=16 * 1024 * 1024):
    """Inspect one stream from each project fixture without mounting images or extracting files."""
    try:
        if name.endswith('.xz'):
            reader = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=128 * 1024 * 1024)
        elif name.endswith(('.gz', '.zlib')):
            reader = zlib.decompressobj(31 if name.endswith('.gz') else 15)
        else:
            return None
        raw = reader.decompress(data, max_length=limit + 1)
    except (lzma.LZMAError, zlib.error) as error:
        raise ValueError('Invalid compressed input ' + name) from error
    require(len(raw) <= limit and reader.eof and not reader.unused_data,
            'Incomplete, oversized or trailing compressed input ' + name)
    return raw


def compare(files, original):
    seen = set()
    nontext = {}
    streams = {}
    copied = {raw for name, raw in original.items() if name.endswith(('.dll', '.cub'))}

    def check(name, data):
        require(not data.startswith(b'MZ') and not any(raw in data for raw in copied), 'Review binary ' + name)

    terms = 'tools/rust-qa/prototype/msi/WiX-6.0.2-LICENSE.txt'
    workflow = '.github/workflows/rust-candidate-windows.yaml'
    for name, data in files:
        require(name not in seen, 'Duplicate path')
        seen.add(name)
        check(name, data)
        raw = expanded(name, data)
        if raw is not None:
            check(name, raw)
            streams[name] = dict(bytes=len(raw), sha256=sha256(raw).hexdigest())
        if b'\0' in data:
            nontext[name] = sha256(data).hexdigest()
        if name == terms:
            require(data == original['LICENSE.TXT'], 'Changed MS-RL')
        if name == workflow:
            require(wix.WIX_SOURCE.encode() in data and wix.WIX_REVISION.encode() in data,
                    'Review WiX source acquisition')
    require({terms, workflow} <= seen, 'Incomplete project')
    return dict(paths=len(seen), nulContainingFiles=nontext, expandedStreams=streams, msRl=wix.MS_RL,
                wixSource=wix.WIX_SOURCE, checkedMergeAndValidationFiles=len(copied))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    for name in ('early', 'downloads', 'windows_rs', 'wix'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--import-sources', type=Path, help='New private source TAR for recipient_imports.py rebuild')
    parser.add_argument('--windows-kit', type=Path, help='Also compare the archived Microsoft imports and notices')
    parser.add_argument('--projects', type=Path, help='Verified projects.json from the same complete import')
    parser.add_argument('--projects-sha256', help='Independently authenticated projects.json SHA-256')
    args = parser.parse_args()
    checks = (args.windows_kit, args.projects, args.projects_sha256)
    if any(v is not None for v in checks) and not all(checks):
        parser.error('Supply the Windows TAR, project report and authenticated digest together')
    revision = args.revision
    records = project.inspect(args.early, revision)
    with tempfile.TemporaryDirectory() as tmp:
        project.check_pack(args.early / 'project.pack', revision, Path(tmp) / 'restored')
    report = dict(revision=revision, project=compare(tree(revision), wix_inputs(args.wix)),
                  windowsRs=microsoft(records, args.downloads, args.windows_rs, args.import_sources),
                  distributionApproved=False)
    if args.windows_kit:
        report['kitImports'] = kit_imports(revision, *checks, args.windows_rs, report['windowsRs']['libraries'])
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
