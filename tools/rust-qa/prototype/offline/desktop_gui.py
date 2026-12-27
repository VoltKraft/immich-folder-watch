"""Stage the standalone Windows x64 MSVC desktop with its project and notices."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import tempfile
import tomllib
from zipfile import ZipFile, ZipInfo

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate_project as project
from candidate_project import digest, require
import notebook_inputs as inputs
from notebook_sources import blob, COMMON
import notebook_windows as win

BINARY = 'immich-folder-watch.exe'
ROOT = 'immich-folder-watch-desktop v0.0.0'
LOCK = 'a64064e5eab61ad723b6e8c3cbca368b66778bf16bd898b1179a0e039030398f'
# Independently checked against the 0caf8165 native desktop receipt and frozen MSVC graph.
PACKAGES = 'a67da4ed50e2fbc978afc7ac457bb1e2e235921160ddf743725076a7f545d648'
BUNDLE = 'fee1f9e0357b362a0dbe67dd8245eb0f000352f162b9216d2a32edfb69c7f68a'
CJK = 'rust/assets/fonts/OFL-CJK-1.1.txt'
GUIDE = 'tools/rust-qa/prototype/offline/desktop-gui.md'


def dependencies(compiler, image, revision):
    graph = compiler['compilerUnits']
    require(compiler['revision'] == revision and compiler['executableSha256'] == digest(image)
            and compiler['target'] == graph['target'] == win.TARGET and graph['binary'] == BINARY
            and compiler['lockSha256'] == LOCK and compiler['registryReceiptSha256'] == win.REGISTRY,
            'Different MSVC desktop build')
    codegen = compiler['codegen']
    require(codegen['linker'] == 'rust-lld.exe' and codegen['windowsSdk'] and codegen['vcToolsVersion'],
            'Missing MSVC desktop toolchain evidence')
    units = graph['units']
    require(graph['rootPackage'] == ROOT and any(
        u['package'] == ROOT and u['targetName'] == Path(BINARY).stem
        and u['kinds'] == ['bin'] and u['compiledFor'] == [win.TARGET] for u in units),
        'Expected the MSVC desktop executable')
    return reviewed({u['package'] for u in units})


def reviewed(packages):
    require(digest(json.dumps(sorted(packages), separators=(',', ':')).encode()) == PACKAGES,
            'Review changed MSVC desktop packages')
    return packages - {ROOT}


def fonts(revision, image, text):
    """Always verify source fonts. The producer must additionally match all bytes in its executable."""
    details = {}
    for entry in json.loads(blob(revision, 'rust/audit/gui-inputs.json'))['files']:
        if entry['path'].endswith('.ttf'):
            name = Path(entry['path']).name
            details[name] = dict(sha256=entry['sha256'], notice='OFL-1.1.txt',
                                 copyright=['Copyright 2015-2021 Google LLC. All Rights Reserved.'],
                                 trademark=['Noto is a trademark of Google LLC.'])
            data = blob(revision, 'rust/' + entry['path'])
            require(digest(data) == entry['sha256'] and (image is None or data in image), 'Different desktop font ' + name)
    for name, entry in text['fonts'].items():
        details[name] = {k: entry[k] for k in ('sha256', 'notice', 'copyright', 'trademark')}
        data = (inputs.source_profile.FONTS / name).read_bytes()
        require(digest(data) == entry['sha256'] and (image is None or data in image), 'Different desktop font ' + name)
    require(len(details) == 5, 'Review changed desktop fonts')
    return details


def notices(revision, packages, image, cache):
    lock = blob(revision, 'rust/desktop/Cargo.lock')
    require(digest(lock) == LOCK, 'Different desktop lockfile')
    locked = {p['name'] + ' v' + p['version']: p for p in tomllib.loads(lock.decode())['package']}
    inputs.source_profile.validate()
    caches = sorted(p for p in cache.iterdir() if p.is_dir())
    credits = json.loads((inputs.PROFILE / 'source-credits.json').read_bytes())
    text = json.loads(blob(revision, 'rust/audit/gui-text-inputs.json'))
    mapping, files = {ROOT: ['repository/LICENSE']}, {}
    for key in sorted(packages):
        members = inputs._package(locked[key], caches, text, credits.get(key))
        mapping[key] = sorted(members)
        for name, data in members.items():
            require(files.setdefault(name, data) == data, 'Conflicting desktop notice ' + name)
    supplements = {'repository/' + path: blob(revision, path) for path in [*win.SUPPLEMENTS, CJK]}
    require('repository/LICENSE' in files and files.keys().isdisjoint(supplements), 'Invalid desktop notices')
    files.update(supplements)
    manifest = dict(target=win.TARGET, lockSha256=LOCK, registryReceiptSha256=win.REGISTRY,
                    fixtureExclusions=win.fixture_exclusions(mapping),
                    packages=mapping, supplements=sorted(supplements), fonts=fonts(revision, image, text),
                    notices={name: digest(data) for name, data in files.items()})
    files['manifest.json'] = (json.dumps(manifest, sort_keys=True, indent=2) + '\n').encode()
    output = BytesIO()
    with ZipFile(output, 'w') as archive:
        for name, data in sorted(files.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    return output.getvalue()


def stage(source, destination, cache):
    require(not destination.exists() and not destination.is_symlink(), 'Use a fresh desktop destination')
    revision = project.head()
    require(os.environ.get('GITHUB_SHA', revision) == revision, 'Unexpected workflow checkout')
    receipt = (source / 'compiler.json').read_bytes()
    image = (source / BINARY).read_bytes()
    packages = dependencies(json.loads(receipt), image, revision)
    bundle = notices(revision, packages, image, cache)
    require(digest(bundle) == BUNDLE, 'Review changed MSVC desktop notices')
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        result = Path(tmp) / 'desktop'
        result.mkdir()
        project.prepare(revision, result / 'project')
        sums = digest((result / 'project/SHA256SUMS').read_bytes())
        directions = f"""Immich Folder Watch desktop for Windows x64, MSVC
Revision {revision}
SHA-256 of project/SHA256SUMS
{sums}

Keep the project and notices with this copy. See BUILD.md for restoration,
external sources and separately licensed Microsoft prerequisites.
The project uses GNU AGPL version 3 only. See LICENSE. No warranty.
"""
        (result / 'SOURCE.txt').write_bytes(directions.encode())
        (result / 'compiler.json').write_bytes(receipt)
        (result / BINARY).write_bytes(image)
        (result / win.ARCHIVE).write_bytes(bundle)
        for name, path in {**COMMON, 'BUILD.md': GUIDE, Path(CJK).name: CJK}.items():
            (result / name).write_bytes(blob(revision, path))
        result.rename(destination)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--windows-cache', required=True, type=Path)
    args = parser.parse_args()
    stage(args.source, args.destination, args.windows_cache)
