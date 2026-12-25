"""Reconstruct the reduced Linux x64 source inputs for e2845a6c without the QA transfer."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import input_set
import kit
import base64_projection as base
import fixture_projection as fixtures

REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
PATCH = 'tools/rust-qa/gui/upstream/pr-8828.diff'
MANIFEST = 'e6a0cca77776ff3fcb87d1687af25a3cfd4ead02773a4b6b38de9cda4137949d'
REGISTRY = Path(fixtures.PREFIX)
require = base.require


def digest(data):
    return sha256(data).hexdigest()


def encoded(data):
    return (json.dumps(data, sort_keys=True, indent=2) + '\n').encode()


def plan():
    registry, _ = input_set.registry_pins(REVISION)
    records = {}
    # Use the lock's name to preserve hyphens and build metadata in upstream URLs.
    for lock in input_set.LOCKS:
        for package in tomllib.loads(input_set.git_blob(REVISION, lock).decode())['package']:
            if 'source' in package:
                name = package['name']
                file = name + '-' + package['version'] + '.crate'
                records[file] = (REGISTRY, 'https://static.crates.io/crates/' + name + '/' + file, registry[file])
    gui = json.loads(input_set.git_blob(REVISION, 'rust/audit/gui-text-inputs.json'))
    urls = {k: v['url'] for group in ('originals', 'fonts') for k, v in gui[group].items()}
    urls['pr-8828.diff'] = PATCH
    for crate in gui['baseCrates']:
        name = crate + '-0.37.0.crate'
        urls[name] = f'https://static.crates.io/crates/{crate}/{name}'
    for name, expected in input_set.gui_pins(REVISION, gui).items():
        records[name] = (input_set.GUI, urls[name], expected)
    http = json.loads(input_set.git_blob(REVISION, 'tools/rust-qa/realtime/inputs.json'))
    hyper, = (row for row in http['packages'] if row['name'] == 'hyper-util')
    name = 'hyper-util-' + hyper['version'] + '.crate'
    records[name] = (input_set.REALTIME, 'https://static.crates.io/crates/hyper-util/' + name, hyper['archiveSha256'])
    require(len(records) == 486 and len(registry) == 472, 'Unexpected input catalog')
    inputs = {(dest / k).as_posix(): [url, expected] for k, (dest, url, expected) in sorted(records.items())}
    require(digest(encoded(inputs)) ==
            '168db92d7537aa04508c75c64dfe2247619aa9a99fcf1eb822d32b41c4eef80d', 'Unexpected source plan')
    return inputs


def checked(data, expected, name):
    require(digest(data) == expected, 'Different input ' + name)
    return data


def acquire(cache, name, url, expected):
    target = cache / Path(name).name
    if target.exists() or target.is_symlink():
        require(not target.is_symlink() and target.is_file(), 'Expected regular file ' + name)
        checked(target.read_bytes(), expected, name)
        return
    if url == PATCH:
        data = input_set.git_blob(REVISION, PATCH)
    else:
        data = subprocess.check_output(['curl', '-q', '-fsSL', '--proto', '=https', '--proto-redir', '=https',
                                        '--max-filesize', '33554432', '--max-time', '120', '--retry', '2', url])
    checked(data, expected, name)
    with target.open('xb') as stream:
        stream.write(data)


def fetch(cache, records):
    cache.mkdir(mode=0o700, exist_ok=True)
    require(cache.is_dir() and not cache.is_symlink(), 'Expected a private cache directory')
    failures = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        tasks = {name: pool.submit(acquire, cache, name, *item) for name, item in records.items()}
        for name, task in tasks.items():
            try:
                task.result()
            except (ValueError, OSError, subprocess.CalledProcessError) as error:
                failures.append(name)
                print(name, error, file=sys.stderr)
    require(not failures, f'{len(failures)} unavailable inputs')


def reduced(name, raw, expected, scratch):
    prefix = name.removesuffix('.crate')
    if prefix in input_set.kit_sources.PINS:
        return input_set.kit_sources.archive(prefix, raw)
    if prefix == base.NAME:
        # Apply the compiler's YAML filter and verify against the archived reduced member.
        path = scratch / name
        path.write_bytes(raw)
        files, _ = base.yaml['source_files'](path, prefix, expected)
        return checked(base.kit['_pack'](prefix, files), base.CRATE, name)
    if name in fixtures.MEMBERS.values():
        return fixtures.fixtures['reduce_archive'](name, raw)
    return raw


def reconstruct(cache, records, scratch, destination):
    tree = scratch / 'tree'
    changed = {}
    for member, (_, expected) in records.items():
        path = cache / Path(member).name
        require(not path.is_symlink() and path.is_file(), 'Missing regular input ' + path.name)
        data = checked(path.read_bytes(), expected, member)
        result = reduced(path.name, data, expected, scratch)
        if data != result:
            changed[member] = digest(result)
        output = tree / member
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('xb') as stream:
            stream.write(result)
    require(len(changed) == 14, 'Unexpected number of source changes')
    kit.archive(tree, destination)
    require(fixtures.digest(destination) == fixtures.REDUCED, 'Unexpected reduced archive')
    return changed


def public_recipe(data):
    # Only the historical host package listing is unavailable. Keep all build and result checks.
    checked(data, '68efa7796ee9fc54bc8448587a1dd99af9cda5d0fc33de1842c185ffd15c4f63', 'rebuild_filtered.sh')
    start = data.index(b'if cmp -s "$kit/native-x86_64.txt"')
    end = data.index(b'\nfi\n', start) + 4
    data = data[:start] + b'echo "Historical host package list unavailable. Saved native-observed.txt"\n' + data[end:]
    data = data.replace(b' native-x86_64.txt LICENSE', b' LICENSE')
    return b''.join(row for row in data.splitlines(keepends=True) if not row.endswith(b'  native-x86_64.txt\n'))


def stage(cache, records, destination):
    require(not destination.resolve().is_relative_to(cache.resolve()), 'Keep original downloads separate')
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        scratch = Path(tmp)
        result = scratch / 'result'
        result.mkdir()
        kit.git_objects(result, REVISION)
        changed = reconstruct(cache, records, scratch, result / 'projected.tar')
        (result / 'LICENSE').write_bytes(input_set.git_blob(REVISION, 'LICENSE'))
        for name in ('base64-recipient.patch', 'linux-fixtures.patch',
                     'windows/fixture-recipient.patch', 'windows/recipient_inventory.patch'):
            (result / Path(name).name).write_bytes((HERE / name).read_bytes())
        (result / 'rebuild_public.sh').write_bytes(public_recipe((HERE / 'rebuild_filtered.sh').read_bytes()))
        files = {path.name: fixtures.digest(path) for path in sorted(result.iterdir())}
        sums = ''.join(f'{value}  {name}\n' for name, value in files.items()).encode()
        checked(sums, MANIFEST, 'source manifest')
        destination.mkdir(mode=0o700)
        for name in files:
            os.link(result / name, destination / name)
        (destination / 'SHA256SUMS').write_bytes(sums)
    return dict(revision=REVISION, files=files, changed=changed, sources=len(records),
                historicalHostList=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--fetch', action='store_true', help='Use upstream HTTPS sources. Verify cached inputs first.')
    mode.add_argument('--stage', type=Path, help='Offline only, create a private source directory')
    parser.add_argument('cache', type=Path)
    args = parser.parse_args()
    records = plan()
    if args.fetch:
        fetch(args.cache, records)
        sys.stdout.buffer.write(encoded(records))
    else:
        sys.stdout.buffer.write(encoded(stage(args.cache, records, args.stage)))
