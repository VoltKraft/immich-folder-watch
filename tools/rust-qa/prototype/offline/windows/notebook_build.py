"""Cross-compile the independent Notebook and match it to this private Windows x64 pair."""
import argparse
from contextlib import contextmanager
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
previous = sys.path.copy()
sys.path[:0] = [str(HERE.parent), str(HERE), str(HERE.parents[1])]
try:
    import candidate_project
    import gnullvm
    import notebook_kit as kit
    import notebook_sources
    from notebook_gnullvm import BINARY, TARGET, check, check_units, probe, replay
finally:
    sys.path[:] = previous

ROOT = gnullvm.ROOT
PORTABLE = 'immich-folder-watch-windows-x64/'


@contextmanager
def compile_notebook(revision, inputs, work):
    check(candidate_project.head() == revision, 'Use the exact checked-out product revision')
    work.mkdir(parents=True, mode=0o700, exist_ok=True)
    env = dict(PATH=f"{ROOT}/artifacts/rust/toolchain/bin:{os.environ['PATH']}", LC_ALL='C.UTF-8',
               HOME=str(work/'home'), IFW_BUILD_REVISION=revision)
    version = subprocess.check_output(['rustc', '-vV'], env=env, text=True).splitlines()
    pin = json.loads((ROOT/'rust/toolchain-inputs.json').read_bytes())['commit']
    check('host: x86_64-unknown-linux-gnu' in version and 'commit-hash: ' + pin in version,
          'Expected the pinned Linux x64 host compiler')
    with gnullvm.source_root('x64', revision) as root:
        # Keep the independent workspace outside the application build. Only read committed inputs.
        names = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', revision, '--',
                                         kit.CONSUMER + '/src'], cwd=ROOT, text=True).splitlines()
        for path in [*names, *(kit.CONSUMER + '/' + name for name in ('graph.py', 'Cargo.toml', 'Cargo.lock'))]:
            (root/path).parent.mkdir(parents=True, exist_ok=True)
            (root/path).write_bytes(notebook_sources.blob(revision, path))
        subprocess.run(['bash', HERE/'gnullvm_build.sh', inputs, work, 'x64', root, 'notebook'],
                       cwd=ROOT, env=env, check=True)
        yield root


def product(package, revision):
    """Match both actual programs to their original compiler receipts and portable notice bundle."""
    records = {}
    with ZipFile(package) as archive:
        check(len(archive.namelist()) == len(set(archive.namelist())), 'Duplicate portable member')
        check(archive.read(PORTABLE + 'REVISION.txt') == (revision + '\n').encode(), 'Different portable revision')
        bundle = archive.read(PORTABLE + 'third-party-notices.zip')
        with ZipFile(io.BytesIO(bundle)) as notices:
            manifest = json.loads(notices.read('manifest.json'))
        check(manifest['revision'] == revision and manifest['platform'] == 'windows-x64',
              'Different portable notice selection')
        for role, name in gnullvm.BINARY.items():
            filename = Path(name).stem + '-compiler.json'
            raw = archive.read(PORTABLE + filename)
            record = json.loads(raw)
            image = archive.read(PORTABLE + name)
            entry = manifest['programs'][name]
            check(record['revision'] == revision and record['compilerUnits']['binary'] == name
                  and entry['compilerReceipt'] == filename and entry['compilerReceiptSha256'] == kit.sha(raw)
                  and entry['sha256'] == kit.sha(image), 'Different product compiler record ' + name)
            gnullvm.validate(record, TARGET, image)
            records[role] = record
    return records, bundle


def evidence(root, revision, work, records, bundle, package_sha):
    graph = json.loads((work/'graph.json').read_bytes())
    check(graph['target'] == TARGET and graph['root'] == 'job-notebook', 'Different Notebook graph')
    for paths in graph['firstParty'].values():
        for path, digest in paths.items():
            check(kit.sha(notebook_sources.blob(revision, path)) == digest, 'Different committed source ' + path)
    binary = work/'target'/TARGET/'release'/BINARY
    info = probe.inspect_image(binary, 0x8664, 'desktop')
    stream = (work/'cargo.jsonl').read_bytes()
    units = gnullvm.portable_units.from_messages(stream, TARGET, BINARY)
    peers = [unit for record in records.values() for unit in record['compilerUnits']['units']]
    image = binary.read_bytes()
    with ZipFile(io.BytesIO(bundle)) as notices:
        coverage = check_units(units, peers, notices)
        manifest = kit.notices(notices, image, (root/'rust/assets/fonts'/kit.FONT).read_bytes())
        selected = kit.selected_sources(root, graph, units, manifest, gnullvm.GUI, stream, compiler_root=root)
        imports = kit.import_packages(root, selected, notices, manifest['packages']['windows_x86_64_gnullvm v0.52.6'])
        files = {name: notices.read(path) for name, path in kit.CREDITS.items()}
    files.update({BINARY: image, 'third-party-notices.zip': bundle,
                  'NOTEBOOK-NOTICE.txt': kit.NOTICE.replace(kit.book.REVISION, revision).encode()})
    link = replay(work, info, records['desktop']['gnullvm'])
    link.update(imports=info['imports'], toolchainSha256=gnullvm.PINS['llvm'],
                linkerSha256=probe.LLD, stdSha256=gnullvm.PINS['std']['x86_64'])
    receipt = dict(format='ifw-notebook-gnullvm-v1', revision=revision, target=TARGET,
                   executableSha256=info['sha256'], lockSha256=kit.LOCK, registryReceiptSha256=gnullvm.GUI,
                   packageSha256=package_sha, dependencies=graph, compilerUnits=units, selectedSources=selected,
                   gnullvm=link, coverage=coverage, native=manifest['nativeComponents'], font=manifest['fonts'][kit.FONT],
                   windowsImports=imports, distributionApproved=False)
    return receipt, files


def documents(revision, manifest):
    directions = f'''Keep project/ and the complete notice archive with this program.
Verify the download and revision before use. Check project/SHA256SUMS
against SHA-256 {manifest}
and verify its five files before restoring project.pack. Follow
"Restore one project tree" in project/README.md. Acquire the external
sources and compiler tools separately from the verified inputs.'''
    guide = '''On Linux x64 follow "Repeat the Windows compiler check" in BUILD.md.
Keep the matching Windows x64 portable archive for the independent
compiler, runtime and license comparisons. Only run the Windows image
on the local test VM.'''
    return notebook_sources.common(revision, 'windows', directions, guide)


def stage(revision, output, receipt, files):
    output.mkdir(parents=True, mode=0o700)
    project = output/'project'
    candidate_project.prepare(revision, project)
    docs = documents(revision, probe.sha(project/'SHA256SUMS'))
    check(all(files[k] == docs[k] for k in files.keys() & docs.keys()), 'Different project license texts')
    files.update(docs)
    receipt['files'] = {name: kit.sha(data) for name, data in files.items()}
    for name, data in files.items():
        (output/name).write_bytes(data)
    (output/'compiler.json').write_bytes(kit.encode(receipt))


def build(revision, inputs, work, package, output):
    check(not output.exists() and not output.is_symlink(), 'Use a fresh Notebook output')
    digest = probe.sha(package)
    records, bundle = product(package, revision)
    check(probe.sha(package) == digest, 'Changed product package')
    with compile_notebook(revision, inputs, work) as root:
        receipt, files = evidence(root, revision, work, records, bundle, digest)
    stage(revision, output, receipt, files)
    print(TARGET, BINARY, receipt['executableSha256'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    for name in ('inputs', 'work', 'package', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    build(args.revision, args.inputs.resolve(), args.work.resolve(), args.package, args.output)
