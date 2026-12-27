"""Check a private Linux-built LLVM-MinGW Job Notebook. Never launch either Windows image."""
import argparse
import hashlib
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
try:
    from gnullvm import PINS, portable_units, probe
finally:
    sys.path.pop(0)

REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
ORIGINAL = '5423cdd66b135aed05fdab17b71e83cfb2a38ae3e92855bee74541bd3cfa6862'
EDITOR = 'c402402e8829c0de50dbf32ab8fc9251ace57de62a2a381bf3129893b3f07e48'
WORKER = 'fec9f8db5917f8717f11c3b47450af41dddc1ace6599e7644372ad42da3cc38b'
TARGET = 'x86_64-pc-windows-gnullvm'
BINARY = 'job-notebook.exe'
IMAGE = '3b37b3429cf359380425830d85e24017df4e69cc7ee16c7e425bfa0e6700dd5c'
check = probe.require


def checked_json(path, digest):
    check(probe.sha(path) == digest, 'Unexpected reference ' + path.name)
    return json.loads(path.read_bytes())


def check_graph(original, current):
    """Only the target and its Windows import package change in the frozen graph."""
    expected = dict(original['reviewedExternalFeatures'])
    expected['windows_x86_64_gnullvm@0.52.6'] = expected.pop('windows_x86_64_msvc@0.52.6')
    check(original['target'] == 'x86_64-pc-windows-msvc' and current == dict(
        original, target=TARGET, reviewedExternalFeatures=expected), 'Different consumer graph or sources')


def check_units(units, peers, notices):
    """Match the actual non-root units and notice texts against the two product programs."""
    root = 'job-notebook v0.0.0'
    check(units['target'] == TARGET and units['binary'] == BINARY and units['rootPackage'] == root,
          'Different Notebook compiler record')
    packages, files = set(), set()
    manifest = json.loads(notices.read('manifest.json'))
    for unit in units['units']:
        package = unit['package']
        if package == root:
            continue
        check(any(all(peer[k] == unit[k] for k in ('package', 'compiledFor', 'kinds', 'targetName'))
                  and set(unit['features']) <= set(peer['features']) for peer in peers),
              'Unreviewed consumer unit ' + package)
        paths = manifest['packages'][package]['notices']
        check(paths, 'Missing package notices ' + package)
        packages.add(package)
        files.update(paths)
    for name in sorted(files):
        with notices.open(name) as stream:
            check(hashlib.file_digest(stream, 'sha256').hexdigest() == manifest['notices'][name],
                  'Changed notice ' + name)
    return dict(units=len(units['units']), matchedPackages=len(packages), matchedNotices=len(files))


def arguments(lines, files):
    """Use the product argument allowlist with exactly one Notebook output name."""
    output = '-out:job_notebook.exe'
    product = '-out:immich_folder_watch.exe'
    check(lines.count(output) == 1 and product not in lines, 'Expected one Notebook output')
    args, _ = probe.response_args([product if line == output else line for line in lines],
                                  files, 'x86_64', 'desktop')
    return [output if line == product else line for line in args], output[5:]


def check_objects(objects, reviewed):
    """Require every retained native object to match an original x64 desktop contribution."""
    def identity(row):
        return row['library'], row['object'], row['objectSha256']
    check(objects and Counter(map(identity, objects)) == Counter(map(identity, reviewed))
          and all(row['mappedBytes'] > 0 for row in objects),
          'Different retained native object')
    return dict(Counter(row['library'] or row['object'] for row in objects))


def replay(work, image, editor):
    """Relink our own capture on Linux and bind native objects to the same build's map."""
    linker = work / 'llvm/bin/lld'
    check(probe.sha(linker) == probe.LLD, 'Different linker')
    with tempfile.TemporaryDirectory(dir=work) as temporary:
        root = Path(temporary)
        files = set(probe.unpack(work / 'link.tar', root))
        args, binary = arguments((root / 'response.txt').read_text().splitlines(), files)
        inputs = {}
        checked = 0
        for path in sorted(files):
            name = Path(path).name
            check(name not in inputs, 'Duplicate input name ' + name)
            digest = probe.sha(root / path)
            if name.endswith('.a') or name in ('crt2.o', 'crtbegin.o', 'crtend.o'):
                check(editor['inputs'].get(name) == digest, 'Different import or CRT archive ' + name)
                if name != 'libwindows.0.52.0.a':
                    original = Path('/') / path
                    check(original.is_relative_to(work / 'llvm') and probe.sha(original) == digest,
                          'Different LLVM toolchain input ' + name)
            checked += probe.check_members(root / path, digest, PINS['excludedX64Objects'])
            inputs[name] = digest
        check(inputs['libmsvcrt.a'] == probe.UCRT['x86_64'] ==
              probe.sha(work / 'llvm/x86_64-w64-mingw32/lib/libucrt.a'), 'Different UCRT archive')
        with (root / 'verbose.log').open('xb') as log:
            subprocess.run([linker, '-flavor', 'link', *args], cwd=root, env={'LC_ALL': 'C'},
                           stdout=log, stderr=subprocess.STDOUT, check=True)
        check(probe.sha(root / binary) == image['sha256'], 'Different executable after relink')
        reads = probe.check_reads(root / 'verbose.log', root, files)
        with (root / 'replay.map').open() as stream:
            sizes = probe.mapped_objects(stream)
        with (work / 'link.map').open() as stream:
            expected = {key.lstrip('/'): value for key, value in probe.mapped_objects(stream).items()}
        check(sizes == expected, 'Native map contributions changed')
        objects = probe.native(root, files, reads, sizes)
        return dict(inputs=len(inputs), archiveEntriesChecked=checked, retained=len(objects),
                    native=check_objects(objects, editor['objects']), replaySha256=image['sha256'])


def imports(libraries):
    return dict(total=sum(map(len, libraries.values())),
                ucrt=sum(len(v) for k, v in libraries.items() if k.lower().startswith('api-ms-win-crt-')),
                vc=sum(len(v) for k, v in libraries.items() if k.lower().startswith('vcruntime')))


def check_sources(kit, reference):
    project = kit.parent / 'rebuild/project'
    notebook = project / 'tools/rust-qa/desktop-consumer'
    checked_json(project.parent / 'sources.json', 'd0efedc6a35d7a83a1bed3f2c8af908e699875de4c197dd8573056a6c6fa7c81')
    check(probe.sha(notebook / 'Cargo.lock') == reference['lockSha256'], 'Different Notebook lockfile')
    for paths in reference['dependencies']['firstParty'].values():
        for name, digest in paths.items():
            check(probe.sha(project / name) == digest, 'Different consumer source ' + name)


def verify(work, kit, original):
    """Keep the original MSVC receipt separate from the experimental LLVM-MinGW build."""
    check(probe.sha(original) == ORIGINAL, 'Different Notebook reference')
    with ZipFile(original) as archive, tempfile.TemporaryDirectory(dir=work) as tmp:
        reference = json.loads(archive.read('compiler.json'))
        old = Path(tmp) / BINARY
        old.write_bytes(archive.read(BINARY))
        check(reference['revision'] == REVISION and probe.sha(old) == reference['executableSha256'],
              'Different original program')
        before = imports(probe.pe_imports(old, 0x8664))
    check_sources(kit, reference)
    graph = json.loads((work / 'graph.json').read_bytes())
    check_graph(reference['dependencies'], graph)
    image = probe.inspect_image(work / 'target' / TARGET / 'release' / BINARY, 0x8664, 'desktop')
    check(image['sha256'] == IMAGE and not imports(image['imports'])['vc'], 'Different Notebook executable')
    units = portable_units.from_messages((work / 'cargo.jsonl').read_bytes(), TARGET, BINARY)
    editor = checked_json(kit / 'reference/desktop.json', EDITOR)
    worker = checked_json(kit / 'reference/worker.json', WORKER)
    peers = editor['compilerUnits']['units'] + worker['compilerUnits']['units']
    bundle = kit / 'reference/third-party-notices.zip'
    check(probe.sha(bundle) == 'd695f01315a6e3aab41c3256d860d901a7aa68fda9bf0e6fef818b38c6dede05',
          'Different Windows notices')
    with ZipFile(bundle) as notices:
        coverage = check_units(units, peers, notices)
    return dict(revision=REVISION, target=TARGET, sha256=image['sha256'], original=before,
                excludedObjectHashes=len(PINS['excludedX64Objects']),
                imports=imports(image['imports']), graphPackages=graph['packages'], coverage=coverage,
                link=replay(work, image, editor['gnullvm']), distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('kit', type=Path)
    parser.add_argument('original', type=Path)
    options = parser.parse_args()
    print(json.dumps(verify(options.work.resolve(), options.kit, options.original), sort_keys=True, indent=2))
