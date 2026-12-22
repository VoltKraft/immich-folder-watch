"""Reassemble the current Windows x64 portable ZIP in an offline Linux candidate_pair.sh guest."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

# The observer may be mounted separately. Always use the checked-out product's recipes.
ROOT = Path.cwd() if __name__ == '__main__' else Path(__file__).resolve().parents[5]
PROTO = ROOT / 'tools/rust-qa/prototype'
sys.path[:0] = [str(PROTO), str(PROTO / 'msi'), str(PROTO / 'offline'), str(PROTO / 'offline/windows')]
import application_licenses
import candidate_binaries
from inventory import LICENSE_SHA256
import build_windows_launcher as launcher
import gnullvm
import gnullvm_notices
import mingw_grants
import named_imports
import process_guard
import rebuild_imports as rust
import windows_codegen as code

ARCHIVE = 'immich-folder-watch-windows-x64.zip'
LAUNCH = 'launcher-compiler.json'
TARGET = 'x86_64-pc-windows-gnullvm'
# The Windows tool metadata and named starter are unchanged since this native compiler download.
REFERENCE = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
REFERENCE_RECEIPT = '76d8c30db3aa1b179a12bee73749552b15903d913353686e911368f81bd41ca2'
TOOLCHAIN = '942619e0b7dc58c2e5439d5dd5f8bf4d185a25f799ba3f9010e809de8243b51c'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def application(pair, role, revision):
    folder = pair / ('prototype-' + role)
    name = gnullvm.BINARY[role]
    record = 'compiler.json' if role == 'desktop' else 'build.json'
    require(not folder.is_symlink() and {p.name for p in folder.iterdir()} == {name, record}
            and all(p.is_file() and not p.is_symlink() for p in folder.iterdir()), 'Unexpected ' + role + ' inputs')
    files = {key: (folder / key).read_bytes() for key in (name, record)}
    data = json.loads(files[record])
    require(data['revision'] == revision and data['target'] == TARGET and data['compilerUnits']['binary'] == name,
            'Different application identity')
    gnullvm.validate(data, TARGET, files[name])
    return files


def native_metadata(pins, image):
    """Describe the pinned Windows producer separately from the Linux linker."""
    target = launcher.TARGET
    version = [f"rustc {pins['version']} ({pins['commit'][:9]} 2026-11-09)", 'binary: rustc',
               'commit-hash: ' + pins['commit'], 'commit-date: 2026-11-09', 'host: ' + target,
               'release: ' + pins['version'], 'LLVM version: 23.1.5']
    native = dict(rustc=version, rustDistributionSha256=pins['targets'][target]['rust']['sha256'],
                  linker='rust-lld.exe', linkerSha256=code.LINKERS[target], linkerFlavor='lld-link',
                  linkFlags=code.LINK_FLAGS, debugInfo=0, remappedSourceRoots=['/ifw/source'],
                  **code.verify_image(image, [str(ROOT), str(image.parent)], target))
    process_guard.verify_codegen(native, target, named=True)
    return native


def launcher_record(revision, pins, image, imports):
    """Reconstruct the native producer's CRLF record for packaging, separately from Linux link evidence."""
    target = launcher.TARGET
    native = native_metadata(pins, image)
    version = native['rustc']
    record = dict(revision=revision, target=target, sha256=code.sha(image),
                  sourceSha256=code.sha(ROOT / launcher.SOURCE), entryPoint='ifw_start',
                  imports=launcher.inspect_image(image), rustc=version, linkerSha256=native['linkerSha256'],
                  codegen=native, generatedImportSha256=imports,
                  importBuilderSha256=code.sha(Path(named_imports.__file__)))
    launcher.verify_named(record, 'x64')

    def encode(data):
        return (json.dumps(data, indent=2) + '\n').replace('\n', '\r\n').encode()

    require(rust.digest(encode(dict(record, revision=REFERENCE))) == REFERENCE_RECEIPT,
            'Review changed Windows starter metadata')
    return encode(record)


def link(root, host, revision, pins):
    source = ROOT / launcher.SOURCE
    obj = root / 'launcher.obj'
    image = root / launcher.BINARY
    env = {'TMPDIR': str(root)}
    subprocess.run([host / 'bin/rustc', '--sysroot', root.parent, '--edition=2024',
                    '--crate-name=ifw_windows_portable_start', '--crate-type=bin', '--target', launcher.TARGET,
                    '--emit=obj', '-Cpanic=abort', '-Copt-level=2', *code.arguments(ROOT)[0], '-o', obj, source],
                   cwd=ROOT, env=env, check=True)
    imports = named_imports.link(host / rust.LLD, 'x64', obj, image, source, launcher.IMPORTS, env)
    return {launcher.BINARY: image.read_bytes(), LAUNCH: launcher_record(revision, pins, image, imports)}


def starter(work, host, std, revision, receipt):
    for path, digest in rust.HOST.items():
        require(code.sha(host / path) == digest, 'Different Linux Rust tool ' + path)
    pins = json.loads(rust.checked(ROOT / 'rust/toolchain-inputs.json', TOOLCHAIN))
    target = launcher.TARGET
    rust.metadata(rust.checked(std, pins['targets'][target]['rust-std']['sha256']), target, work)
    outputs = []
    for name in ('first', 'second'):
        folder = work / name
        folder.mkdir()
        outputs.append(link(folder, host, revision, pins))
    require(outputs[0] == outputs[1], 'Different repeated starter builds')
    if receipt is not None:
        require(receipt.read_bytes() == outputs[0][LAUNCH], 'Different native launcher receipt')
    return outputs[0]


def assemble(work, inventory, folder):
    subprocess.run([sys.executable, '-B', PROTO / 'package.py', 'windows-x64',
                    '--desktop', work / 'desktop.zip', '--worker', work / 'worker.zip',
                    '--notices', inventory, '--output', folder], cwd=ROOT, stdout=sys.stderr, check=True)
    return folder / ARCHIVE


def link_evidence(role, link):
    """Report retained objects separately from import archives and runtime requirements."""
    windows = link['inputs'].get('libwindows.0.52.0.a')
    expected = gnullvm_notices.PINS[TARGET]['library'] if role == 'desktop' else None
    require(windows == expected, 'Different windows-rs input')
    libraries = Counter()
    for row in link['objects']:
        library = row['library'] or row['object']
        if library.endswith('.rlib'):
            library = library.rsplit('-', 1)[0] + '.rlib'
        libraries[library] += 1
    return dict(windowsRsLibrarySha256=windows, retainedObjects=dict(libraries),
                crtImports=sorted(name for name in link['imports'] if 'crt' in name.lower()))


def review(archive, revision, compiled):
    """Match the six input files and the nested notices before accepting the portable ZIP."""
    license_text = rust.checked(ROOT / 'LICENSE', LICENSE_SHA256)
    permission = license_text.decode().split('\n\n')[1].strip().split('\n', 1)[1]
    with ZipFile(archive) as package:
        notices, hashes, spdx = candidate_binaries.notices(
            package, revision, 'x64', lambda path: license_text if path == 'LICENSE' else compiled[path])
    files = {name: dict(sha256=digest) for name, digest in hashes.items()}
    evidence = application_licenses.inspect_portable(
        archive, revision, 'x64', TARGET, files, permission, launcher.IMAGE_SHA256)
    # runtimes() checked the original MinGW documents before extracting these terms.
    with application_licenses.archive(notices) as nested:
        terms = {name: nested.read(name) for name in nested.namelist() if name.startswith(mingw_grants.BASE)}
    expression, references = mingw_grants.selection('x86_64', terms)
    links = {role: link_evidence(role, json.loads(compiled['prototype-' + role + '/' + name])['gnullvm'])
             for role, name in (('desktop', 'compiler.json'), ('worker', 'build.json'))}
    return dict(portableSpdxSha256=spdx, applications=evidence, linkInputs=links,
                mingwNoticeTerms=expression, mingwReferences=references)


def rebuild(revision, pair, host, std, inventory, output, launcher_receipt=None):
    require(not output.exists() and not output.is_symlink(), 'Choose a new ZIP path')
    require(re.fullmatch('[a-f0-9]{40}', revision) and subprocess.check_output(
        ['git', '--no-replace-objects', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == revision,
        'Different checkout')
    require(not pair.is_symlink() and {p.name for p in pair.iterdir()} == {'prototype-desktop', 'prototype-worker'},
            'Use the two candidate_pair.sh output directories')
    inventory_hash = code.sha(inventory)
    compiled = {}
    with TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp).resolve()
        for role in ('desktop', 'worker'):
            files = application(pair, role, revision)
            if role == 'worker':
                files.update(starter(work, host.resolve(), std, revision, launcher_receipt))
            # Only these file bytes enter package.py. The original host ZIP timestamps are irrelevant.
            with ZipFile(work / (role + '.zip'), 'x') as archive:
                for name, data in files.items():
                    archive.writestr(name, data)
                    compiled['prototype-' + role + '/' + name] = data
        first = assemble(work, inventory, work / 'payload')
        second = assemble(work, inventory, work / 'repeat')
        digest = code.sha(first)
        require(code.sha(second) == digest, 'Different repeated portable ZIPs')
        evidence = review(first, revision, compiled)
        require(code.sha(inventory) == inventory_hash, 'Changed notice inventory')
        os.link(first, output)
    hashes = {name: rust.digest(data) for name, data in compiled.items()}
    return dict(revision=revision, portableSha256=digest, compilerFiles=hashes, repeated=True, licenseEvidence=evidence,
                linuxStarterLinks=2, reconstructedNativeReceipt=True, referenceReceiptSha256=REFERENCE_RECEIPT,
                toolchainManifestSha256=TOOLCHAIN, inventorySha256=inventory_hash,
                launcherReceiptMatched=launcher_receipt is not None, nativeBuilt=False,
                independentRecipient=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    for name in ('pair', 'host', 'std', 'inventory', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--launcher-receipt', type=Path, help='Also compare the original native launcher-compiler.json')
    if not sys.flags.isolated or not sys.dont_write_bytecode or sys.platform != 'linux':
        parser.error('Use python3.13 -IB on Linux')
    os.umask(0o077)
    print(json.dumps(rebuild(**vars(parser.parse_args())), indent=2, sort_keys=True))
