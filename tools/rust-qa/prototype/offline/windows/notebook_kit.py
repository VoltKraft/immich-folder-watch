"""Stage the private LLVM-MinGW Job Notebook with independent source, feature and notice records."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import tomllib
from zipfile import ZipFile, ZipInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import notebook_gnullvm as book
finally:
    sys.path.pop(0)

UNITS = '51236f79bde0f6e10ed9db4fd14a0340a43ac15c0fb348ed2ea16e551958c9c0'
GRAPH = 'e7be5c6cd4300358711a30972279851b7a40acac566e5f88fb8bce54ddf89446'
LINK = 'b3abf4d0c026fd0226a1a38d519b8bc07440089da9b3da03b7d8faba50d0df08'
SOURCES = 'd0efedc6a35d7a83a1bed3f2c8af908e699875de4c197dd8573056a6c6fa7c81'
LOCK = '26d4acb81231a39fbe6036571dcaf0f58a4e178b1f152c9c00c74efff6b1a9d3'
BUNDLE = 'd695f01315a6e3aab41c3256d860d901a7aa68fda9bf0e6fef818b38c6dede05'
PROJECT = Path('/scratch/rebuild/project')
CONSUMER = 'tools/rust-qa/desktop-consumer'
FONT = 'NotoSans-Regular.ttf'
ROOT = 'job-notebook v0.0.0'
CREDITS = {
    'LICENSE': 'repository/LICENSE',
    'GPL-3.0.txt': 'repository/tools/rust-qa/storage-faults/windows-image/COPYING.dosfstools',
    'OFL-1.1.txt': 'repository/rust/assets/fonts/OFL-1.1.txt',
    'windows-division-notice.txt': 'repository/docs/rust/windows-division-notice.txt',
    'rust-runtime-credits.txt': 'repository/rust/audit/notices/rust-runtime-credits.txt',
    'mingw-w64-credits.txt': 'repository/rust/audit/notices/mingw-w64-credits.txt',
}
NOTICE = f'''Job Notebook for Windows x64, private LLVM-MinGW test
Revision {book.REVISION}

Job Notebook project code uses GNU AGPL version 3 only. See LICENSE.
The program comes without warranty. See OFL-1.1.txt for Noto Sans,
Copyright 2015-2021 Google LLC. All Rights Reserved.
Noto is a trademark of Google LLC.

Keep the accompanying Rust, division and MinGW credits. Preserve
third-party-notices.zip with the full terms, attributions, disclaimers
and change records. The archive covers the matching desktop and worker.
compiler.json identifies the Notebook subset. See ports-supplement.md
in the archive and GPL-3.0.txt for terms on the indicated adaptations.
'''
check = book.check


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(record):
    return (json.dumps(record, sort_keys=True, indent=2) + '\n').encode()


def tree(path, record):
    """Match both GUI registry and patched text source hash conventions."""
    check(path.is_dir() and not path.is_symlink(), 'Missing or linked compiler directory')
    files = {}
    registry = 'compilerTreeSha256' in record
    for entry in path.rglob('*'):
        check(not entry.is_symlink() and (entry.is_dir() or entry.is_file()), 'Unexpected compiler entry')
        if entry.is_file() and not (registry and entry == path / '.cargo-checksum.json'):
            files[entry.relative_to(path).as_posix()] = book.probe.sha(entry)
    check(files and len(files) == record['files'], 'Different source count')
    if registry:
        cargo = json.loads((path / '.cargo-checksum.json').read_bytes())
        raw = (json.dumps(files, sort_keys=True, separators=(',', ':')) + '\n').encode()
        check(cargo == dict(files=files, package=record['originalSha256'])
              and sha(raw) == record['compilerTreeSha256'], 'Different registry source')
    else:
        raw = b''.join(k.encode() + b'\0' + bytes.fromhex(files[k]) for k in sorted(files))
        check(sha(raw) == record['sha256'], 'Different text source')
    return sha(raw)


def selected_sources(project, graph, units, manifest, vendor, stream, *, compiler_root=PROJECT):
    lock = project / CONSUMER / 'Cargo.lock'
    check(book.probe.sha(lock) == LOCK, 'Different Notebook lock')
    rows = {r['name'] + ' v' + r['version']: r for r in tomllib.loads(lock.read_text())['package']}
    actual = {r['manifest_path'] for r in map(json.loads, stream.splitlines())
              if r['reason'] == 'compiler-artifact'}
    expected = set()
    result = {}
    for package in sorted({u['package'] for u in units['units']}):
        item = rows[package]
        name = item['name']
        if name in graph['firstParty']:
            files = graph['firstParty'][name]
            cargo, = [k for k in files if k.endswith('/Cargo.toml')]
            for filename, digest in files.items():
                check(book.probe.sha(project / filename) == digest, 'Different project file ' + filename)
            folder = Path(cargo).parent
            record = dict(projectFiles=files)
        else:
            profile = manifest['packages'][package]
            source = profile['compilerTree']
            if 'checksum' in item:
                check(item['checksum'] == profile['archiveSha256'] == source['originalSha256'],
                      'Different registry archive ' + package)
                folder = Path('artifacts/rust/gui-registry') / vendor / 'registry/src/reviewed' / (
                    name + '-' + item['version'])
            else:
                check(name in ('egui', 'epaint', 'unicode-bidi'), 'Unexpected patched dependency')
                folder = Path('tools/rust-qa/gui/artifacts/text') / name
            record = dict(tree=tree(project / folder, source), archive=profile['archiveSha256'])
        expected.add(str(compiler_root / folder / 'Cargo.toml'))
        paths = ['repository/LICENSE'] if package == ROOT else manifest['packages'][package]['notices']
        result[package] = dict(record, source=folder.as_posix(), notices=paths)
    check(actual == expected and ROOT in result, 'Unexpected compiled manifest set')
    return result


def import_packages(project, selected, archive, profile):
    """Distinguish the Windows import crates from the independently licensed toolchain."""
    key = 'windows_x86_64_gnullvm v0.52.6'
    old = 'windows_x86_64_msvc v0.52.6'
    check(key in selected and old not in selected and profile['licenseConcluded'] == 'MIT',
          'Different Windows import selection')
    current = project / selected[key]['source']
    previous = current.with_name('windows_x86_64_msvc-0.52.6')
    current_lib = 'lib/libwindows.0.52.0.a'
    previous_lib = 'lib/windows.0.52.0.lib'
    libraries = {key: book.probe.sha(current / current_lib), old: book.probe.sha(previous / previous_lib)}
    check(libraries[key] == profile['retainedNativeInputs'][current_lib]
          and libraries[old] == '24d8cbc445955b0d48041948a3c71ce2cddb948c089b25ec7106fadd9f3efde0',
          'Different Windows import library')
    for folder in (current, previous):
        package = tomllib.loads((folder / 'Cargo.toml').read_text())['package']
        check(package['license'] == 'MIT OR Apache-2.0', 'Different Windows import terms')
    terms = {}
    for name in ('license-mit', 'license-apache-2.0'):
        path = 'crates/' + current.name + '/' + name
        raw = archive.read(path)
        check(path in selected[key]['notices'] and raw == (current / name).read_bytes() ==
              (previous / name).read_bytes(), 'Different import package notice')
        terms[name] = sha(raw)
    return dict(selected=key, historical=old, libraries=libraries, sharedTerms=terms)


def notices(archive, image, font):
    manifest = json.loads(archive.read('manifest.json'))
    rows = manifest['notices']
    check(sorted(archive.namelist()) == sorted([*rows, 'manifest.json', 'NOTICE.txt', 'portable.spdx.json']),
          'Unexpected notice archive members')
    for path, digest in rows.items():
        check(sha(archive.read(path)) == digest, 'Changed notice ' + path)
    for row in manifest['nativeComponents'].values():
        check(row['notices'] and set(row['notices']) <= rows.keys(), 'Missing native terms')
    face = manifest['fonts'][FONT]
    check(face['assetSha256'] == sha(font) and face['notice'] == CREDITS['OFL-1.1.txt']
          and face['license'] == 'OFL-1.1' and font in image, 'Different embedded font or terms')
    check(set(CREDITS.values()) <= rows.keys(), 'Missing credit')
    return manifest


def payload(kit, work):
    project = kit.parent / 'rebuild/project'
    source = book.checked_json(project.parent / 'sources.json', SOURCES)
    graph = book.checked_json(work / 'graph.json', GRAPH)
    link = book.checked_json(work / 'check.json', LINK)
    image = (work / 'target' / book.TARGET / 'release' / book.BINARY).read_bytes()
    check(sha(image) == book.IMAGE, 'Different LLVM-MinGW image')
    reference = kit / 'reference'
    peers = []
    for name, digest in [('desktop', book.EDITOR), ('worker', book.WORKER)]:
        peers.extend(book.checked_json(reference / (name + '.json'), digest)['compilerUnits']['units'])
    stream = (work / 'cargo.jsonl').read_bytes()
    units = book.portable_units.from_messages(stream, book.TARGET, book.BINARY)
    check(sha(encode(units)) == UNITS, 'Unexpected Notebook compiler units')
    bundle = (reference / 'third-party-notices.zip').read_bytes()
    check(sha(bundle) == BUNDLE, 'Different Windows notice archive')
    with ZipFile(io.BytesIO(bundle)) as archive:
        check(book.check_units(units, peers, archive) == link['coverage'], 'Different compiled coverage')
        manifest = notices(archive, image, (project / 'rust/assets/fonts' / FONT).read_bytes())
        selected = selected_sources(project, graph, units, manifest, source['desktopVendorSha256'], stream)
        imports = import_packages(project, selected, archive, manifest['packages']['windows_x86_64_gnullvm v0.52.6'])
        files = {name: archive.read(path) for name, path in CREDITS.items()}
    files.update({book.BINARY: image, 'third-party-notices.zip': bundle, 'NOTEBOOK-NOTICE.txt': NOTICE.encode()})
    receipt = dict(revision=book.REVISION, target=book.TARGET, sourceSha256=SOURCES, lockSha256=LOCK,
                   graph=graph, compilerUnits=units, selectedSources=selected, link=link,
                   native=manifest['nativeComponents'], font=manifest['fonts'][FONT], windowsImports=imports,
                   files={k: sha(v) for k, v in files.items()}, distributionApproved=False)
    return dict(files, **{'compiler.json': encode(receipt)})


def write(files, output):
    with output.open('xb') as stream, ZipFile(stream, 'w') as archive:
        for name in sorted(files):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100600 << 16
            archive.writestr(info, files[name])
    return dict(archiveSha256=book.probe.sha(output), compilerSha256=sha(files['compiler.json']),
                files=len(files), distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kit', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    print(encode(write(payload(args.kit, args.work), args.output)).decode(), end='')
