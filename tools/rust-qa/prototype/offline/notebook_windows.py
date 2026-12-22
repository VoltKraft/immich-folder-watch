"""Reproduce the Windows x64 MSVC GUI notices without the product build or a network."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from notebook_recipient import check
import kit_fixtures
import notebook_receipt

ROOT = 'job-notebook v0.0.0'
TARGET = 'x86_64-pc-windows-msvc'
LOCK = notebook_receipt.WINDOWS_LOCK
PRE_FIXTURES_REGISTRY = '5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02'
REGISTRY = kit_fixtures.RECEIPT
PACKAGES = '38364d9875df5194236c05196e9bc2f9c904652ec850181dc20f662faa735d86'
# Fixed independently of revision, run, archive order in Cargo caches and host OS.
PRE_FIXTURES_BUNDLE = 'a4a0746d17516982219c1ba866a795c4516acf0e1f932c0696c94461535b6ec6'
BUNDLE = '31de0a258d7fe6d8628e0206ddfb6759aadb38791bd7523aaa0a39b070de0fb9'
ARCHIVE = 'third-party-notices.zip'
SUPPLEMENTS = [
    'rust/audit/notices/' + name for name in (
        'portable-source-credits.md', 'data-supplement.md', 'native-supplement.md', 'ports-supplement.md',
        'reconstructed-supplement.md', 'data-followup.md', 'dictionary-followup.md', 'native-followup.md',
        'ports-followup.md', 'data-resolution.md', 'libc-resolution.md', 'math-resolution.md',
        'ports-resolution.md', 'data-17.md', 'ports-17.md', 'rust-runtime-credits.txt')
] + ['docs/rust/windows-division-notice.txt', 'tools/rust-qa/storage-faults/windows-image/COPYING.dosfstools',
     'rust/assets/fonts/OFL-1.1.txt']


def dependencies(compiler, *, historical=False):
    notebook_receipt.compiled(compiler, 'windows')
    packages = {unit['package'] for unit in compiler['compilerUnits']['units']}
    expected = PRE_FIXTURES_REGISTRY if historical else REGISTRY
    check(compiler['target'] == TARGET and compiler['lockSha256'] == LOCK
          and compiler['registryReceiptSha256'] == expected, 'Review changed Windows Notebook source coverage')
    return reviewed(packages)


def reviewed(packages):
    digest = sha256(json.dumps(sorted(packages), separators=(',', ':')).encode()).hexdigest()
    check(digest == PACKAGES, 'Review changed Windows Notebook package coverage')
    return packages - {ROOT}


def fixture_exclusions(mapping):
    """Of the two filtered crates, only libloading occurs in the MSVC graphs."""
    if 'libloading v0.8.9' not in mapping:
        return {}
    name = 'libloading-0.8.9'
    return {'libloading v0.8.9': dict(modified='2026-12-22',
                                     archiveSha256=kit_fixtures.REDUCED[name + '.crate'],
                                     removedTestFiles=kit_fixtures.REMOVALS[name])}


def encode(mapping, members, supplements):
    paths = {path for names in mapping.values() for path in names}
    check(paths == members.keys() and paths.isdisjoint(supplements), 'Conflicting Windows Notebook notices')
    files = members | supplements
    manifest = dict(target=TARGET, lockSha256=LOCK, registryReceiptSha256=REGISTRY,
                    fixtureExclusions=fixture_exclusions(mapping),
                    packages={**mapping, ROOT: ['repository/LICENSE']}, supplements=sorted(supplements),
                    notices={name: sha256(data).hexdigest() for name, data in files.items()})
    files['manifest.json'] = (json.dumps(manifest, sort_keys=True, indent=2) + '\n').encode()
    output = BytesIO()
    with ZipFile(output, 'w') as archive:
        for name, data in sorted(files.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    return output.getvalue()


def supplements(compiler, bundle, *, historical=False):
    # The receipt checker requires no producer cache and trusts no paths inside the ZIP.
    dependencies(compiler, historical=historical)
    expected = PRE_FIXTURES_BUNDLE if historical else BUNDLE
    check(sha256(bundle).hexdigest() == expected, 'Different Windows Notebook notice archive')
    text = f"""Job Notebook for Windows x64, MSVC
Revision {compiler['revision']}

Keep SOURCE.txt, the licenses and third-party-notices.zip with this copy.
See compiler.json for the compiled units, manifest.json in the archive for
the package index and repository/rust/audit/notices/ for additional credits,
including reduced-sources.md and ports-supplement.md. Some texts cover
other platforms, build tools and unused source files.

The windows-rs import library uses the Microsoft Corporation MIT option.
See crates/windows_x86_64_msvc-0.52.6/license-mit and license-apache-2.0.
For shared Rust 1.100.0 sources see rust-runtime-credits.txt and
repository/docs/rust/windows-division-notice.txt. The GNU LLVM target
inventory in the credits describes the separate editor and worker.
Check the actual MSVC startup objects, Windows SDK and runtime rights
separately. No Visual C++ runtime DLL is supplied.
"""
    return {ARCHIVE: bundle, 'NOTEBOOK-NOTICE.txt': text.encode()}


def assemble(packages, cache, revision, blob):
    import notebook_inputs

    mapping, members = notebook_inputs.collect(packages, sorted(p for p in cache.iterdir() if p.is_dir()))
    extra = {'repository/' + path: blob(revision, path) for path in SUPPLEMENTS}
    return encode(mapping, members, extra)


def build(compiler, cache, blob):
    bundle = assemble(dependencies(compiler), cache, compiler['revision'], blob)
    return supplements(compiler, bundle)


def rebuild(profile, output, *, desktop=False):
    """Use a recipient's own frozen Cargo graph without a producer compiler record or executable."""
    from notebook_inputs import vendor
    from notebook_sources import blob

    directory = profile.resolve() / 'registry/src/reviewed'
    receipt = (profile / 'registry-sources.json').read_bytes()
    check(sha256(receipt).hexdigest() == REGISTRY, 'Different GUI registry')
    vendor.verify_sources(directory, vendor.locked(vendor.QA / 'gui'), json.loads(receipt))
    manifest = 'rust/desktop/Cargo.toml' if desktop else 'tools/rust-qa/desktop-consumer/Cargo.toml'
    tree = subprocess.check_output([
        'cargo', 'tree', '--frozen', '--target', TARGET, '--manifest-path', manifest,
        '--edges', 'normal,build', '--prefix', 'none', '--format', '{p}',
        '--config', 'source.crates-io.replace-with="reviewed"',
        '--config', 'source.reviewed.directory=' + json.dumps(str(directory))], cwd=vendor.ROOT)
    packages = {' '.join(line.split()[:2]) for line in tree.decode().splitlines()}
    cache = profile / 'registry/cache'
    if desktop:
        import desktop_gui
        expected = desktop_gui.BUNDLE
        bundle = desktop_gui.notices('HEAD', desktop_gui.reviewed(packages), None, cache)
    else:
        expected = BUNDLE
        bundle = assemble(reviewed(packages), cache, 'HEAD', blob)
    check(sha256(bundle).hexdigest() == expected, 'Different rebuilt Windows notice archive')
    with output.open('xb') as stream:
        stream.write(bundle)
    print(expected, output, sep='  ')


def from_downloads(project, downloads, output, *, desktop=False):
    """Prepare a fresh disposable recipient checkout using the authenticated acquisition plan."""
    import candidate_project
    from notebook_inputs import vendor
    from notebook_inputs import source_profile

    records = candidate_project.inspect(project)
    check(not source_profile.CACHE.exists() and not source_profile.BUILD_INPUTS.exists(),
          'Start with an empty GUI cache and a fresh checkout')
    with tempfile.TemporaryDirectory() as tmp:
        registry = Path(tmp) / 'registry'
        cache = registry / 'cache/inputs'
        cache.mkdir(parents=True)
        source_profile.CACHE.mkdir(parents=True)
        destinations = {candidate_project.inputs.REGISTRY: cache, candidate_project.input_set.GUI: source_profile.CACHE}
        for name, (_, expected) in records.items():
            dest = destinations.get(Path(name).parent)
            if dest is not None:
                path = downloads / Path(name).name
                check(not path.is_symlink() and path.is_file(), 'Missing original ' + name)
                with (dest / path.name).open('xb') as stream:
                    stream.write(candidate_project.checked(path.read_bytes(), expected, name))
        source_profile.prepare(fetch=False, registry=registry)
        profile = Path(tmp) / 'profile'
        vendor.prepare(profile, [registry], False, selected=vendor.locked(vendor.QA / 'gui'), receipt_sha=REGISTRY)
        rebuild(profile, output, desktop=desktop)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', type=Path, help='Prepared GUI directory or original downloads with --project')
    parser.add_argument('output', type=Path, help='New notice ZIP')
    parser.add_argument('--project', type=Path, help='Verified early Windows project in a disposable recipient trial')
    parser.add_argument('--desktop', action='store_true', help='Check the separate MSVC desktop instead of Notebook')
    args = parser.parse_args()
    if args.project:
        from_downloads(args.project, args.inputs, args.output, desktop=args.desktop)
    else:
        rebuild(args.inputs, args.output, desktop=args.desktop)
