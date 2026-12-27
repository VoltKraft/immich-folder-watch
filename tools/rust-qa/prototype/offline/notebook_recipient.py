"""Replay and relink the e2845a6c Linux Job Notebook in a filtered recipient checkout."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tarfile
import zipfile

REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
ARCHIVE = '6c5f347fbb36bdc94c6479ded922a8ca8468a0e338108018a0eb79311196b19e'
TARGET = 'x86_64-unknown-linux-gnu'
BINARY = 'job-notebook'
PORTABLE = 'c48c54e500f908c4f8ffa9de8d2e2460db40b72f3990c926357871216c7ed453'
UNITS = 'c6abf7444f9d9bed301595f80cd2926e451806f03ee44803aafafff53b75fad1'
PLASMA = 'wayland-protocols-plasma v0.3.12'
PROTOCOL = 'crates/wayland-protocols-plasma-0.3.12/plasma-wayland-protocols/'
BLUR = PROTOCOL + 'src/protocols/blur.xml'
LGPL = PROTOCOL + 'LICENSES/LGPL-2.1-or-later.txt'
GPL = 'repository/tools/rust-qa/storage-faults/windows-image/COPYING.dosfstools'
CREDIT = '''Job Notebook for Linux x64, revision ''' + REVISION + '''

Job Notebook project code uses GNU AGPL version 3 only. See LICENSE.
It comes without warranty. The program uses Wayland bindings generated
from KDE Plasma protocols including KWin blur, © 2015 Martin Gräßlin
and Marco Martin. The protocol and its use here are covered by the GNU
Lesser General Public License version 2.1 or later. See LGPL-2.1-or-later.txt
and blur.xml. You may modify the library and application for your own use,
relink them and reverse engineer the program to debug such modifications.

Keep third-party-notices.zip, a superset for the corresponding Linux
desktop and worker, including the additional source and adaptation credits.
See GPL-3.0.txt for GPL terms on the indicated adaptations.
'''
XML = 'a8a8aaf9f9284d55960b0ca628469cd7c06646a5d69c5362a03a525f0ea773b7'


def check(condition, message):
    if not condition:
        raise ValueError(message)


def pinned(path, sha):
    raw = path.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == sha, f'Different input {path.name}')
    return io.BytesIO(raw)


def original(path, marker):
    with zipfile.ZipFile(pinned(path, ARCHIVE)) as archive:
        receipt = json.loads(archive.read('consumer-compiler.json'))
        image = archive.read(BINARY)
    check(receipt['revision'] == REVISION and receipt['target'] == TARGET
          and receipt['executableSha256'] == hashlib.sha256(image).hexdigest()
          and b'org_kde_kwin_blur' in image and marker not in image, 'Unexpected Notebook or receipt')
    return receipt


def compare(units, portable_units, notices):
    root = BINARY + ' v0.0.0'
    check(units['target'] == TARGET and units['rootPackage'] == root and units['binary'] == BINARY,
          'Different Notebook compiler record')
    packages = set()
    for unit in units['units']:
        package = unit['package']
        if package == root:
            continue
        check(any(all(peer[k] == unit[k] for k in ('package', 'compiledFor', 'kinds', 'targetName'))
                  and set(unit['features']) <= set(peer['features']) for peer in portable_units),
              f'Unit outside Linux portable profile {package}')
        packages.add(package)
    check(any(u['package'] == PLASMA and 'client' in u['features'] and u['compiledFor'] == [TARGET]
              for u in units['units']), 'Missing Plasma client')
    manifest = json.loads(notices.read('manifest.json'))
    rows = manifest['packages']
    paths = set()
    for package in packages:
        check(rows[package]['notices'], f'Missing notices for {package}')
        paths.update(rows[package]['notices'])
    check({LGPL, BLUR} <= set(rows[PLASMA]['notices']), 'Missing Plasma terms')
    for path in sorted(paths):
        check(hashlib.sha256(notices.read(path)).hexdigest() == manifest['notices'][path],
              f'Notice differs {path}')
    check(hashlib.sha256(notices.read(BLUR)).hexdigest() == XML, 'Different protocol')
    return dict(matchedPackages=len(packages), matchedNotices=len(paths))


def prepare(archive, portable, units, output):
    """Prepare a separate private notice draft. Leave the historical archives intact."""
    receipt = original(archive, b'ifw_local_relink')
    with zipfile.ZipFile(pinned(portable, PORTABLE)) as outer:
        data = outer.read('immich-folder-watch-linux-x64.tar.gz')
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as package:
        folder = 'immich-folder-watch-linux-x64/'
        compiler = json.loads(package.extractfile(folder + 'compiler.json').read())
        bundle = package.extractfile(folder + 'third-party-notices.zip').read()
    # The worker shares desktop-platform-log with the Notebook. The editor omits that crate.
    peers = [unit for program in compiler['compilerUnits'].values() for unit in program['units']]
    with zipfile.ZipFile(io.BytesIO(bundle)) as notices:
        report = compare(json.load(pinned(units, UNITS)), peers, notices)
        files = {'NOTEBOOK-NOTICE.txt': CREDIT.encode(), 'third-party-notices.zip': bundle,
                 'LICENSE': notices.read('repository/LICENSE'), 'GPL-3.0.txt': notices.read(GPL),
                 'LGPL-2.1-or-later.txt': notices.read(LGPL), 'blur.xml': notices.read(BLUR)}
    output.mkdir(parents=True, exist_ok=False)
    for name, raw in files.items():
        (output / name).write_bytes(raw)
    report.update(executable=receipt['executableSha256'], distributionApproved=False,
                  files={name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()})
    print(json.dumps(report, indent=2))


def replay(archive, output, jobs):
    qa = Path.cwd() / 'tools/rust-qa'
    sys.path[:0] = [str(qa / 'prototype/offline'), str(qa / 'prototype'), str(qa)]
    import build_linux
    import portable_units
    import relink
    from rebuild import digest
    from package import linux_image

    marker = relink.MARKER.encode()
    receipt = original(archive, marker)
    output.mkdir(parents=True, exist_ok=False)
    targets = build_linux.CACHE / 'prototype-release-target'
    targets.mkdir(exist_ok=False)
    with build_linux.staging_directory('ifw-prototype-build-' + REVISION[:8]) as work:
        source = work / 'source'
        check(build_linux.stage_source(REVISION, source, work) == receipt['gitArchiveSha256'], 'Git archive differs')
        consumer = source / 'tools/rust-qa/desktop-consumer'
        lock = consumer / 'Cargo.lock'
        check(digest(lock) == receipt['lockSha256'], 'Notebook lock differs')
        env = dict(os.environ, CARGO_HOME=str(work / 'cargo'), CARGO_NET_OFFLINE='true',
                   CARGO_INCREMENTAL='0', CC='/usr/bin/cc', CXX='/usr/bin/c++',
                   CARGO_TARGET_DIR=str(targets / 'desktop'))
        cargo = str(build_linux.CACHE / 'toolchain/bin/cargo')
        check(subprocess.check_output(['rustc', '-vV'], text=True, env=env).strip() == receipt['compiler'],
              'Rust compiler differs')
        registry, inputs = build_linux.checked_sources(source, work, env, TARGET)
        check(inputs == receipt['sources'], 'Different source inputs')
        graph = runpy.run_path(str(consumer / 'graph.py'))['verify'](TARGET, env, cargo, registry)
        check(graph == receipt['dependencies'], 'Original dependency graph differs')
        roots = zip((source, registry, targets), receipt['userspace']['remappedPaths'], strict=True)
        env['CARGO_ENCODED_RUSTFLAGS'] = '\x1f'.join(f'--remap-path-prefix={p}={alias}' for p, alias in roots)
        args = ['--manifest-path', str(consumer / 'Cargo.toml'),
                '--config', 'source.crates-io.replace-with="reviewed-gui"',
                '--config', 'source.reviewed-gui.directory=' + json.dumps(str(registry))]

        def build(image):
            command = [cargo, 'build', '--frozen', '--release', '--target', TARGET, '--jobs', str(jobs), *args]
            units = portable_units.build(command, TARGET, BINARY, cwd=source, env=env)
            subprocess.run(['strip', '--strip-all', '-o', image,
                            targets / 'desktop' / TARGET / 'release' / BINARY], check=True)
            check(linux_image(image.read_bytes(), 'linux-x64'), 'Unexpected ELF')
            return units

        baseline = output / BINARY
        units = build(baseline)
        before = digest(baseline)
        check(marker not in baseline.read_bytes() and b'org_kde_kwin_blur' in baseline.read_bytes(),
              'Unexpected baseline protocol')
        expected = relink.lock(lock)
        key, = [k for k in expected if k[0] == relink.PACKAGE]
        crate = registry / '-'.join(key)
        local = shutil.copytree(crate, source / 'local-dependency')
        xml = local / relink.XML
        check(digest(xml) == XML, 'Different blur source')
        anchor = b'  </interface>'
        request = b'      <request name="' + marker + b'"/>\n'
        xml.write_bytes(xml.read_bytes().replace(anchor, request + anchor, 1))
        tree = relink.source_tree(local)
        expected[key].pop('checksum')
        expected[key].pop('source')
        args.extend(['--config', f'patch.crates-io.{key[0]}.path=' + json.dumps(str(local))])
        subprocess.run([cargo, 'metadata', '--offline', '--format-version', '1', *args],
                       cwd=source, env=env, stdout=subprocess.DEVNULL, check=True)
        check(relink.lock(lock) == expected, 'Unexpected replacement lock')
        modified = output / (BINARY + '-modified')
        check(build(modified) == units, 'Compiler units changed')
        check(marker in modified.read_bytes() and digest(modified) != before, 'Missing protocol change')
        check(relink.source_tree(local) == tree and digest(crate / relink.XML) == XML and digest(baseline) == before,
              'Source or baseline drift')
        report = dict(revision=REVISION, target=TARGET, archiveSha256=ARCHIVE, original=receipt['executableSha256'],
                      baseline=before, exactBaseline=before == receipt['executableSha256'], modified=digest(modified),
                      replacement=key, modifiedXml=digest(xml), marker=relink.MARKER,
                      modifiedTree=tree, matchedUnits=len(units['units']), resolvedPackages=graph['packages'])
        (output / 'units.json').write_text(json.dumps(units, indent=2) + '\n')
        (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--portable', type=Path, help='Linux x64 portable ZIP for the separate notice check')
    parser.add_argument('--units', type=Path, help='units.json from the completed Notebook replay')
    args = parser.parse_args()
    if args.portable and args.units:
        prepare(args.archive, args.portable, args.units, args.output)
    elif args.portable or args.units:
        parser.error('Supply --portable and --units together')
    else:
        replay(args.archive, args.output, args.jobs)
