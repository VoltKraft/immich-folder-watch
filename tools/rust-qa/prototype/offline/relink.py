"""Rebuild the ordinary GNOME editor with a replacement Cargo source after a verified offline replay."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib

from rebuild import KIT, TARGET, checked_manifest, digest, run, sandbox

PACKAGE = 'wayland-protocols-plasma'
XML = Path('plasma-wayland-protocols/src/protocols/blur.xml')
MARKER = 'ifw_local_relink'


def lock(path):
    return {(r['name'], r['version']): r for r in tomllib.loads(path.read_text())['package']}


def source_tree(root):
    # Include executable bits and directory names, including empty directories.
    records = []
    for path in sorted(root.rglob('*'), key=lambda p: p.relative_to(root).as_posix()):
        name = path.relative_to(root).as_posix()
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError('The replacement must be an ordinary source directory')
        if path.is_dir():
            records.append([name, 'directory'])
        else:
            records.append([name, 'file', path.stat().st_mode & 0o111, digest(path)])
    data = json.dumps(records, ensure_ascii=True, separators=(',', ':')).encode('ascii')
    return {'sha256': hashlib.sha256(data).hexdigest(), 'entries': len(records)}


def prepare_output(output, build, replacement):
    protected = [KIT, build]
    if replacement is not None:
        protected.append(replacement.resolve(strict=True))
    destination = output.resolve()
    if any(destination.is_relative_to(path.resolve()) for path in protected):
        raise ValueError('Choose an output directory outside the original build, source kit and replacement source')
    destination.mkdir(parents=True, exist_ok=False)


def trial(jobs, example):
    manifest = checked_manifest()
    work = Path('/work')
    changes = Path('/changes')
    repo = work / 'project'
    revision = manifest['revision']
    original = work / 'linux-x64/immich-folder-watch'
    receipt_file = work / 'linux-x64/compiler.json'
    receipt = json.loads(receipt_file.read_bytes())
    worker = work / 'linux-x64/immich-folder-watch-worker'
    baseline = manifest['packageMembers']
    if (digest(original) != baseline[original.name] or digest(worker) != baseline[worker.name]
            or digest(receipt_file) != baseline[receipt_file.name] or receipt['revision'] != revision):
        raise ValueError('Select the verified offline build of this package')
    qa = repo / 'tools/rust-qa'
    sys.path[:0] = [str(qa / 'prototype'), str(qa)]
    import build_linux
    from gui.startup import vendor
    from gui import source_profile
    import ubuntu_build
    cache = repo / 'artifacts/rust'
    registry = vendor.compiler_directory(cache / 'assessment-cache/registry')
    source_profile.validate()
    desktop_lock = repo / 'rust/desktop/Cargo.lock'
    if example:
        version, = (v for n, v in lock(desktop_lock) if n == PACKAGE)
        replacement = registry / (PACKAGE + '-' + version)
    else:
        replacement = Path('/replacement')
    crate = tomllib.loads((replacement / 'Cargo.toml').read_text())['package']
    key = crate['name'], crate['version']
    baseline_lock = lock(desktop_lock)
    if baseline_lock.get(key, {}).get('source') != 'registry+https://github.com/rust-lang/crates.io-index':
        raise ValueError('The replacement must match a registry package name and version in the desktop lock')
    package_id = f'{key[0]} v{key[1]}'
    observed = receipt['compilerUnits'][original.name]['units']
    if not any(unit['package'] == package_id for unit in observed):
        raise ValueError('This package was not compiled for the original desktop build')
    os.environ.update(PATH=str(cache / 'toolchain/bin') + ':/usr/bin:/bin',
                      CARGO_NET_OFFLINE='true', CARGO_HOME='/changes/cargo')
    with tempfile.TemporaryDirectory(dir=changes) as tmp:
        temp = Path(tmp)
        source = temp / 'source'
        if build_linux.stage_source(revision, source, temp) != manifest['sourceArchiveSha256']:
            raise ValueError('The original project archive differs')
        shutil.copytree(cache / 'realtime-sources/hyper-util', source / 'artifacts/rust/realtime-sources/hyper-util')
        desktop = source / 'rust/desktop'
        custom = desktop / 'local-dependency'
        shutil.copytree(replacement, custom, symlinks=True)
        supplied_tree = source_tree(custom)
        if example:
            xml = custom / XML
            data = xml.read_bytes()
            anchor = b'  </interface>'
            if data.count(anchor) != 2 or b'SPDX-License-Identifier: LGPL-2.1-or-later' not in data:
                raise ValueError('The expected blur protocol source changed')
            new = b'      <request name="' + MARKER.encode() + b'"/>\n'
            xml.write_bytes(data.replace(anchor, new + anchor, 1))
        # Path substitution retains the untouched original registry and makes the replacement editable.
        with (desktop / 'Cargo.toml').open('a') as cargo:
            cargo.write('\n[patch.crates-io.' + json.dumps(key[0]) + ']\npath = "local-dependency"\n')
        directory = 'source.reviewed-gui.directory=' + json.dumps(str(registry))
        run(['cargo', 'metadata', '--offline', '--format-version', '1', '--manifest-path', desktop / 'Cargo.toml',
             '--config', 'source.crates-io.replace-with="reviewed-gui"', '--config', directory], cwd=source, stdout=subprocess.DEVNULL)
        expected = dict(baseline_lock)
        expected[key] = {k: v for k, v in baseline_lock[key].items() if k not in ('source', 'checksum')}
        if lock(desktop / 'Cargo.lock') != expected:
            raise ValueError('A package other than the selected dependency changed in the lock')
        compiled_tree = source_tree(custom)
        targets = temp / 'targets'
        targets.mkdir()
        run(['cp', '--reflink=auto', '-a', work / 'cargo-target/desktop', targets / 'desktop'])
        (temp / 'cargo').mkdir()
        units = {}
        ubuntu_build.compile(cache, temp, source, targets, registry, receipt['sources'],
                             ['--frozen', '--release', '--target', TARGET, '--jobs', str(jobs)], revision,
                             programs=[('desktop', original.name)], units=units)
        image = changes / original.name
        run(['strip', '--strip-all', '-o', image, targets / 'desktop' / TARGET / 'release' / original.name])
        shutil.copyfile(worker, changes / worker.name)
        image.chmod(0o755)
        (changes / worker.name).chmod(0o755)
        result = dict(revision=revision, replacement=key, originalArchiveSha256=baseline_lock[key]['checksum'],
                      replacementSourceTree=compiled_tree, originalDesktopSha256=digest(original),
                      relinkedDesktopSha256=digest(image),
                      workerSha256=digest(changes / worker.name),
                      lockSha256=digest(desktop / 'Cargo.lock'), compilerUnits=units)
        if example:
            marker = MARKER.encode()
            if marker in original.read_bytes() or marker not in image.read_bytes():
                raise ValueError('The edited Wayland request did not reach the relinked desktop')
            result['protocolEdit'] = dict(path=str(XML), marker=MARKER, originalSourceTree=supplied_tree,
                                          original=digest(replacement / XML),
                                          modified=digest(custom / XML))
        (changes / 'relink.json').write_text(json.dumps(result, indent=2) + '\n')
        print('Relinked', image.name, result['relinkedDesktopSha256'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, help='completed original offline build')
    parser.add_argument('--output', type=Path, help='new directory for the relinked editor and unchanged worker')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--example', action='store_true', help='add a local test request to the LGPL blur protocol')
    group.add_argument('--replacement', type=Path, help='replacement Cargo registry source directory')
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--inside', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('Choose a positive number of parallel compiler jobs')
    if args.inside:
        trial(args.jobs, args.example)
    else:
        if not (args.build_dir and args.output):
            parser.error('Provide --build-dir and --output')
        try:
            prepare_output(args.output, args.build_dir, args.replacement)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        command = [*sandbox(), '--ro-bind', KIT, '/kit', '--ro-bind', args.build_dir.resolve(), '/work',
                   '--bind', args.output.resolve(), '/changes', '--chdir', '/changes']
        if args.replacement:
            command.extend(['--ro-bind', args.replacement.resolve(strict=True), '/replacement'])
        run([*command, '--', '/usr/bin/python3', '-B', '/kit/relink.py', '--inside', '--jobs', str(args.jobs),
             *(['--example'] if args.example else ['--replacement', '/replacement'])])
