"""Exercise both native Linux x64 GUI links in a disposable, offline recipient build."""
import argparse
import fcntl
import io
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import zipfile


def patch_protocol(path, marker, original):
    data = path.read_bytes()
    anchor = b'  </interface>'
    if (data != original or data.count(anchor) != 2 or marker in data
            or b'SPDX-License-Identifier: LGPL-2.1-or-later' not in data):
        raise ValueError('Different blur protocol or license')
    request = b'      <request name="' + marker + b'"/>\n'
    path.write_bytes(data.replace(anchor, request + anchor, 1))


def replacement(lock, package):
    key, = [k for k in lock if k[0] == package]
    row = dict(lock[key])
    if row.pop('source') != 'registry+https://github.com/rust-lang/crates.io-index':
        raise ValueError('Expected the original registry dependency')
    return key, row.pop('checksum'), {**lock, key: row}


def trial(revision, base, jobs):
    # Use the restored commit's build helpers even when this observer came separately.
    qa = Path.cwd() / 'tools/rust-qa'
    sys.path[:0] = [str(qa / 'prototype/offline'), str(qa / 'prototype'), str(qa)]
    import build_linux
    import notebook_sources
    import portable_units
    import relink
    from gui.startup import vendor
    from notebook_recipient import BINARY, check, compare
    from package import NAMES, linux_image
    from rebuild import ARCHIVE, TARGET, digest

    check(re.fullmatch('[a-f0-9]{40}', revision) and jobs > 0, 'Use a full revision and positive job count')
    check({n for _, n in socket.if_nameindex()} == {'lo'}, 'Run in a private offline network namespace')
    check(subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() == revision,
          'Restore the matching project')
    editor, worker = NAMES
    marker = relink.MARKER.encode()
    archive = base / ARCHIVE
    receipt = json.loads((base / 'compiler.json').read_bytes())
    notebook = json.loads((base / 'consumer-compiler.json').read_bytes())
    files = (*NAMES, BINARY, ARCHIVE, 'compiler.json', 'consumer-compiler.json')
    baseline = {n: digest(base / n) for n in files}
    with tarfile.open(archive, 'r:gz') as package:
        for name in (*NAMES, 'compiler.json', 'REVISION.txt'):
            item, = (i for i in package if i.name == notebook_sources.PORTABLE + '/' + name)
            expected = (revision + '\n').encode() if name == 'REVISION.txt' else (base / name).read_bytes()
            check(item.isfile() and package.extractfile(item).read() == expected, 'Different portable ' + name)
    for field in ('revision', 'target', 'gitArchiveSha256', 'compiler', 'sources', 'userspace'):
        check(receipt[field] == notebook[field], 'Notebook mismatch for ' + field)
    check(receipt['userspace'] == {'name': 'native host', 'remappedPaths': ['/project', '/registry', '/build']}
          and receipt['profile'] == 'release' and receipt['strip'] == '--strip-all'
          and receipt['compiler'] == subprocess.check_output(['rustc', '-vV'], text=True).strip(),
          'Use the same native release environment')
    check(all(receipt['executables'][n]['sha256'] == baseline[n] for n in NAMES)
          and notebook['executableSha256'] == baseline[BINARY], 'Different original executable')
    for name in (*NAMES, BINARY):
        raw = (base / name).read_bytes()
        check(linux_image(raw, 'linux-x64') and marker not in raw
              and (name == worker or b'org_kde_kwin_blur' in raw), 'Unexpected original ' + name)
    with archive.open('rb') as stream:
        terms = notebook_sources.linux_notices(stream, revision, notebook)
    peers = [unit for program in receipt['compilerUnits'].values() for unit in program['units']]
    with zipfile.ZipFile(io.BytesIO(terms['third-party-notices.zip'])) as notices:
        coverage = compare(notebook['compilerUnits'], peers, notices)

    cache = build_linux.CACHE
    targets = cache / 'prototype-release-target'
    registry = vendor.compiler_directory(cache / 'assessment-cache/registry').resolve()
    cargo = str(cache / 'toolchain/bin/cargo')
    results = {}
    with (targets / '.prototype-build.lock').open('a') as guard, \
            build_linux.staging_directory('ifw-prototype-build-' + revision[:8]) as work:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        source = work / 'source'
        check(build_linux.stage_source(revision, source, work) == receipt['gitArchiveSha256'],
              'Different Git archive')
        roots = zip((source, registry, targets), receipt['userspace']['remappedPaths'], strict=True)
        env = dict(os.environ, CARGO_HOME=str(work / 'cargo'), CARGO_NET_OFFLINE='true', CARGO_INCREMENTAL='0',
                   CC='/usr/bin/cc', CXX='/usr/bin/c++', CARGO_TARGET_DIR=str(targets / 'desktop'),
                   CARGO_ENCODED_RUSTFLAGS='\x1f'.join(f'--remap-path-prefix={p}={alias}' for p, alias in roots))
        env.pop('IFW_BUILD_REVISION', None)
        programs = [(BINARY, 'tools/rust-qa/desktop-consumer', notebook['lockSha256'], notebook['compilerUnits']),
                    (editor, 'rust/desktop', receipt['locks']['desktop/Cargo.lock'], receipt['compilerUnits'][editor])]
        for name, directory, pin, original in programs:
            manifest = source / directory / 'Cargo.toml'
            lock = manifest.with_name('Cargo.lock')
            check(digest(lock) == pin, 'Different original lock')
            key, checksum, expected = replacement(relink.lock(lock), relink.PACKAGE)
            if name == BINARY:
                identity = key, checksum
                crate = registry / '-'.join(key)
                changed = shutil.copytree(crate, source / 'local-dependency', symlinks=True)
                initial = relink.source_tree(crate)
                check(initial == relink.source_tree(changed), 'Different registry copy')
                xml = changed / relink.XML
                before = digest(xml)
                patch_protocol(xml, marker, terms['blur.xml'])
                after = digest(xml)
                tree = relink.source_tree(changed)
            else:
                check(identity == (key, checksum), 'Different GUI dependency')
                env['IFW_BUILD_REVISION'] = revision
            args = ['--manifest-path', str(manifest), '--config', 'source.crates-io.replace-with="reviewed-gui"',
                    '--config', 'source.reviewed-gui.directory=' + json.dumps(str(registry)),
                    '--config', f'patch.crates-io.{key[0]}.path=' + json.dumps(str(changed))]
            subprocess.run([cargo, 'metadata', '--offline', '--format-version', '1', *args],
                           cwd=source, env=env, stdout=subprocess.DEVNULL, check=True)
            check(relink.lock(lock) == expected, 'Unexpected lock changes')
            command = [cargo, 'build', '--frozen', '--release', '--target', TARGET, '--jobs', str(jobs), *args]
            units = portable_units.build(command, TARGET, name, cwd=source, env=env)
            check(units == original and relink.source_tree(changed) == tree, 'Different compiler units or sources')
            plasma, = [u for u in units['units'] if u['package'] == ' v'.join(key)]
            check(plasma['compiledFor'] == [TARGET] and 'client' in plasma['features'], 'Missing Plasma client')
            image = work / name
            subprocess.run(['strip', '--strip-all', '-o', image, targets / 'desktop' / TARGET / 'release' / name],
                           check=True)
            raw = image.read_bytes()
            check(linux_image(raw, 'linux-x64') and marker in raw and digest(image) != baseline[name],
                  'Missing protocol edit in ' + name)
            results[name] = dict(relinkedSha256=digest(image), markerOffset=raw.index(marker),
                                 matchedCompilerUnits=len(units['units']), lockSha256=digest(lock), unit=plasma)
        check(relink.source_tree(crate) == initial and all(digest(base / n) == baseline[n] for n in files),
              'Original registry crate or build products changed')
    return dict(revision=revision, target=TARGET, originals=baseline, notebookCoverage=coverage,
                replacement=key, crateSha256=checksum, replacementSourceTree=tree, originalXml=before,
                modifiedXml=after, marker=relink.MARKER, programs=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('portable', type=Path, help='Output from build_linux.py --consumer')
    parser.add_argument('--jobs', type=int, default=2)
    args = parser.parse_args()
    print(json.dumps(trial(args.revision, args.portable, args.jobs), indent=2))
