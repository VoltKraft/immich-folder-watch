"""Trace the four Windows Cargo inputs with ShareAlike material to rustc dependency files."""
import argparse
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from license_review import EDITOR, WORKER, archive, digest, encode, require
from rebuild_imports import ROOT

GUI = 'artifacts/rust/gui-registry/5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02/registry/src/reviewed'
VENDOR = 'artifacts/rust/workspace-sources/8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937/vendor'
CRATES = {'arboard': '3.7.0', 'eframe': '0.37.0', 'winit': '0.30.13', 'icu_provider': '2.4.0'}
EXPECTED = {
    'arboard': ('src/platform/windows.rs', 'src/platform/linux/x11.rs'),
    'winit': ('src/platform/windows.rs', 'docs/res/'),
    'eframe': ('src/native/app_icon.rs', None),
    'icu_provider': ('src/lib.rs', 'src/hello_world.rs'),
}


def inputs(raw, name):
    """Parse only the first target rule from the fixed-path, space-free Linux build."""
    crate = name + '-' + CRATES[name] + '/'
    rule = raw.decode().splitlines()[0].split(': ', 1)[1]
    require('\\' not in rule and all('/' + crate in path for path in rule.split()),
            'Unexpected build input for ' + name)
    paths = sorted(path.split('/' + crate, 1)[1] for path in rule.split())
    needed, excluded = EXPECTED[name]
    require(needed in paths and 'src/lib.rs' in paths and not any(
        p.startswith(excluded) for p in paths if excluded), 'Review ShareAlike input ' + name)
    return dict(depInfoSha256=digest(raw), paths=paths)


def observe(work, binary, label):
    role = 'worker' if binary == WORKER else 'desktop'
    target = {'x64': 'x86_64', 'arm64': 'aarch64'}[label] + '-pc-windows-gnullvm'
    build = work / 'target' / target / 'release/build'
    expected = {'icu_provider'} if role == 'worker' else CRATES.keys() - {'icu_provider'}
    result = {}
    for name in sorted(expected):
        path, = (build / name).glob('*/out/' + name + '-*.d')
        result[name + ' v' + CRATES[name]] = inputs(path.read_bytes(), name)
    return result


def compare(work, rebuilt, original, label):
    with archive(original) as hosted:
        results = {}
        for role, exe, record in [('desktop', EDITOR, 'compiler.json'), ('worker', WORKER, 'build.json')]:
            prefix = 'prototype-' + role + '/'
            image, receipt = (hosted.read(prefix + n) for n in (exe, record))
            for name, data in ((exe, image), (record, receipt)):
                require((rebuilt / prefix / name).read_bytes() == data, 'Different compiler output ' + name)
            units = json.loads(receipt)['compilerUnits']['units']
            rows = observe(work, exe, label)
            affected = [u for u in units if u['package'].split()[0] in (*CRATES, 'fastrand') and 'lib' in u['kinds']]
            require({u['package'] for u in affected} == rows.keys() and len(affected) == len(rows),
                    'Different Windows Cargo inputs')
            if role == 'worker':
                require(affected[0]['features'] == ['baked'], 'Review ICU feature selection')
            results[exe] = dict(sha256=digest(image), receiptSha256=digest(receipt), crates=rows)
    return results


def check_sources():
    paths = {}
    for path, sha, guard in (
        (GUI + '/eframe-0.37.0/src/native/app_icon.rs',
         '564497fe78a187e7c01e0b3a00648df5667f5798a38f054714dd2cd6fc7daa76',
         b'#[cfg(target_os = "macos")]\n#[expect(unsafe_code)]\nfn set_title_and_icon_mac('),
        (VENDOR + '/icu_provider-2.4.0/src/lib.rs',
         '5254196453edf9c553b6586dff295c74d09fda391556b686def470455a4dbe40',
         b'#[cfg(feature = "alloc")]\npub mod hello_world;')):
        data = (ROOT / path).read_bytes()
        require(digest(data) == sha and guard in data, 'Changed source guard ' + path)
        paths[path] = sha
    return paths


def review(revision, archives, **dirs):
    pins = (ROOT / 'docs/rust' / ('candidate-' + revision[:8] + '.sha256')).read_text().splitlines()
    result = dict(revision=revision, guardedSources=check_sources(), targets={}, distributionApproved=False)
    for label in ('x64', 'arm64'):
        name = 'windows-compiler-' + label + '-' + revision + '.zip'
        raw = (archives / name).read_bytes()
        require(digest(raw) + '  ' + name in pins, 'Different build archive')
        result['targets'][label] = compare(dirs[label], dirs['output_' + label], raw, label)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    for name in ('archives', 'x64', 'output_x64', 'arm64', 'output_arm64'):
        parser.add_argument(name, type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
