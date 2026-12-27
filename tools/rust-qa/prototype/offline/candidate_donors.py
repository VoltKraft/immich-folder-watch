"""Audit preserved source inputs for the six Windows runs without a listed x64 kit."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import subprocess
import tarfile
import tomllib
from zipfile import ZipFile


SNAPSHOT = '421a22c0b2f191851dc931967d01101b86851ba5c223b00ff1e1a5f5368eceb2'
LOCKS = ('rust/Cargo.lock', 'rust/desktop/Cargo.lock', 'tools/rust-qa/gui/Cargo.lock',
         'tools/rust-qa/yaml/Cargo.lock')
EXTRA = ('tools/rust-qa/desktop-consumer/Cargo.lock', 'tools/rust-qa/combined-profile/Cargo.lock',
         'rust/apps/windows-portable-start/Cargo.lock')
PIN_FILES = LOCKS + EXTRA + (
    'rust/toolchain-inputs.json', 'rust/rust-toolchain.toml', 'rust/audit/gui-text-inputs.json',
    'tools/rust-qa/kit-sources.json', 'tools/rust-qa/combined-profile/review.json',
    'tools/rust-qa/realtime/inputs.json', 'tools/rust-qa/prototype/gnullvm-inputs.json')
WIX = '9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30'
KIT = 'windows-x64-sources'


def git(*args):
    return subprocess.check_output(['git', '--no-lazy-fetch', '--no-replace-objects', *args])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pins(revision):
    """Derive the cache paths and hashes from each revision's locks and projection decisions."""
    tracked = git('ls-tree', '-r', '--name-only', revision, '--', *PIN_FILES).decode().splitlines()
    blobs = {name: git('cat-file', 'blob', revision + ':' + name) for name in tracked}
    locks = {path: tomllib.loads(blobs[path].decode())['package'] for path in LOCKS + EXTRA}
    registry = {}
    for path, packages in locks.items():
        for package in packages:
            if 'source' not in package:
                continue
            key = package['name'] + '-' + package['version']
            if (package['source'] != 'registry+https://github.com/rust-lang/crates.io-index'
                    or path in EXTRA and key not in registry
                    or registry.setdefault(key, package['checksum']) != package['checksum']):
                raise ValueError(f'Unexpected package in {path}: {key}')
    projections = json.loads(blobs.get('tools/rust-qa/kit-sources.json', b'{"upstream":{},"archives":{}}'))
    if (projections['upstream'].keys() != projections['archives'].keys()
            or any(registry.get(name) != digest for name, digest in projections['upstream'].items())):
        raise ValueError('Projected input without the expected upstream lock')
    registry.update(projections['archives'])
    inputs = {f'artifacts/rust/assessment-cache/registry/cache/reviewed/{key}.crate': digest
              for key, digest in registry.items()}
    text = json.loads(blobs['rust/audit/gui-text-inputs.json'])
    gui = {name: data['sha256'] for key in ('originals', 'fonts') for name, data in text[key].items()}
    for name, digest in text['baseCrates'].items():
        version, = (p['version'] for p in locks['rust/desktop/Cargo.lock'] if p['name'] == name and 'source' not in p)
        gui[f'{name}-{version}.crate'] = digest
    inputs.update({f'artifacts/rust/gui-source-inputs/{name}': digest for name, digest in gui.items()})
    http = json.loads(blobs['tools/rust-qa/realtime/inputs.json'])
    hyper, = (p for p in http['packages'] if p['name'] == 'hyper-util')
    inputs[f"artifacts/rust/realtime-sources/hyper-util-{hyper['version']}.crate"] = hyper['archiveSha256']
    return {path: sha(raw) for path, raw in blobs.items()}, inputs


def read_inputs(stream):
    """Hash regular input files in a streaming TAR without installing or extracting the kit."""
    inputs = {}
    with tarfile.open(fileobj=stream, mode='r|') as archive:
        for member in archive:
            if not member.name.startswith('inputs/') or member.isdir():
                continue
            name = member.name.removeprefix('inputs/')
            if not member.isfile() or name in inputs:
                raise ValueError('Unexpected or duplicate cache entry')
            digest = hashlib.sha256()
            with archive.extractfile(member) as source:
                while block := source.read(1024 * 1024):
                    digest.update(block)
            inputs[name] = digest.hexdigest()
    return inputs


def check_cache(transfer, revision, entry, expected):
    """Authenticate the original nested ZIP before inspecting any TAR entries."""
    name = f'archives/{KIT}-{revision}.zip'
    with ZipFile(transfer) as outer:
        info = outer.getinfo(name)
        if outer.namelist().count(name) != 1 or info.file_size != entry['bytes']:
            raise ValueError('Unexpected source ZIP identity')
        raw = outer.read(info)
    if 'sha256:' + sha(raw) != entry['digest']:
        raise ValueError('Different source ZIP digest')
    with ZipFile(BytesIO(raw)) as archive:
        tar = 'windows-x64-sources.tar'
        if archive.namelist().count(tar) != 1:
            raise ValueError('Expected one source TAR')
        with archive.open(tar) as stream:
            observed = read_inputs(stream)
    if observed != expected:
        raise ValueError('Different external input files or bytes')


def difference(reference, required):
    """Count only missing or changed cache inputs. Unused files remain separate."""
    return dict(missing=sorted(required.keys() - reference.keys()), unused=sorted(reference.keys() - required.keys()),
                changed=sorted(k for k in required.keys() & reference.keys() if required[k] != reference[k]))


def review(inventory, directory):
    """Compare both immediately adjacent listings for each run. Keep both revisions' identities."""
    raw = inventory.read_bytes()
    if sha(raw) != SNAPSHOT:
        raise ValueError('Expected the original candidate inventory')
    runs = {r['number']: r for r in json.loads(raw)['runs'] if r['workflow'] == 'windows'}
    kits = {number: item for number, run in runs.items() for item in run['artifacts'] if item['name'] == KIT}
    missing = runs.keys() - kits.keys()
    if missing != {82, 83, 85, 86, 90, 92} or sum(len(runs[n]['artifacts']) for n in missing) != 28:
        raise ValueError('Unexpected historical scope')
    checked = {}
    reports = []
    for number in sorted(missing):
        target = runs[number]['revision']
        before = max(n for n in kits if n < number)
        after = min(n for n in kits if n > number)
        pin_files, required = pins(target)
        workflow = git('cat-file', 'blob', target + ':.github/workflows/rust-candidate-windows.yaml')
        if WIX.encode() not in workflow:
            raise ValueError('Review the WiX source input')
        neighbors = []
        for donor in (before, after):
            rev = runs[donor]['revision']
            recorded, expected = pins(rev)
            if donor not in checked:
                check_cache(directory / f'IFW-{rev[:8]}-private-qa.zip', rev, kits[donor], expected)
                checked[donor] = dict(revision=rev, source=kits[donor]['id'], digest=kits[donor]['digest'],
                                      files=len(expected), cacheSha256=sha(json.dumps(expected, sort_keys=True).encode()))
            changed = git('diff', '--name-status', '--no-color', '--no-renames',
                          '--no-ext-diff', rev, target).decode().splitlines()
            neighbors.append(dict(donor=donor, changedPaths=changed, pinDelta=difference(recorded, pin_files),
                                  cacheDelta=difference(expected, required)))
        reports.append(dict(number=number, revision=target, archiveIds=[a['id'] for a in runs[number]['artifacts']],
                            pins=pin_files, profiles=neighbors))
    return dict(inventory=SNAPSHOT, wixSource=WIX, donors=checked, comparisons=reports)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inventory', type=Path, help='original candidate-access.json')
    parser.add_argument('directory', type=Path, help='directory with the six private QA transfers')
    parser.add_argument('output', type=Path, help='new private JSON report')
    args = parser.parse_args()
    result = review(args.inventory, args.directory)
    data = (json.dumps(result, indent=2, sort_keys=True) + '\n').encode()
    with args.output.open('xb') as stream:
        stream.write(data)
    print(sha(data), len(result['donors']), sum(len(r['archiveIds']) for r in result['comparisons']))
