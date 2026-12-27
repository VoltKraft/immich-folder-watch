"""Check the combined Linux ARM64 ZIP from candidate run 1 offline. Never extract or run artifacts."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import runpy
import subprocess
import tarfile
from zipfile import ZipFile


donors = runpy.run_path(str(Path(__file__).with_name('candidate_donors.py')))
git, sha = donors['git'], donors['sha']
REVISION = '4137b47b97a04eaf24254fc44ae43c8b206c3e7e'
PRODUCT = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
ZIP = '01d4432a0a850a7a013b6e8121293f6371ff56b8b9e37e978419bdd7b09b50cd'
PORTABLE = 'portable/immich-folder-watch-linux-arm64.tar.gz'
BUNDLE = 'flatpak/immich-folder-watch.flatpak'
INPUTS = ('project.pack', 'originals.tar', 'native-packages.txt', PORTABLE, 'flatpak/build.json', BUNDLE)
REVIEWED = 'artifacts/rust/assessment-cache/registry/cache/reviewed/'
CARGO = 'artifacts/rust/cargo-home/registry/cache/ifw-originals/'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def project(pack):
    """Repeat the original single-commit git_objects recipe using only local objects."""
    objects = set(git('ls-tree', '-r', '-t', '--format=%(objectname)', REVISION).splitlines())
    objects.update((REVISION.encode(), git('rev-parse', REVISION + '^{tree}').strip()))
    rebuilt = subprocess.check_output(
        ['git', '--no-lazy-fetch', '--no-replace-objects', 'pack-objects', '--stdout', '--threads=1',
         '--window=10', '--depth=50', '--compression=6', '--no-reuse-delta', '--no-reuse-object'],
        input=b'\n'.join(sorted(objects)) + b'\n')
    require(rebuilt == pack, 'Git pack differs from the original upload')
    return len(objects)


def shared_crates(paths, pins, product):
    """Only carry over file findings for byte-identical inputs, never the later rights decision."""
    copies = {}
    for name in sorted(paths):
        crate = PurePosixPath(name).name
        if not crate.startswith(('windows_', 'base64-', 'libloading-', 'vcpkg-', 'wit-bindgen-')):
            continue
        key = REVIEWED + crate
        require(pins[key] == product.get(key), 'Different product input ' + crate)
        copies[crate] = copies.get(crate, 0) + 1
    return copies


def cached(source, pins, product=None):
    """The workflow kept both caches, including identical archives in separate locations."""
    paths, matched = set(), set()
    with tarfile.open(fileobj=source, mode='r|') as archive:
        for item in archive:
            name = item.name
            if item.isdir() and name == 'artifacts/rust/gui-source-inputs':
                continue
            key = REVIEWED + name[len(CARGO):] if name.startswith(CARGO) else name
            require(item.isfile() and name not in paths and key in pins, 'Unexpected cache entry ' + name)
            digest = hashlib.file_digest(archive.extractfile(item), 'sha256').hexdigest()
            require(pins[key] == digest, 'Different cache entry ' + name)
            paths.add(name)
            matched.add(key)
    require(matched == pins.keys(), 'Missing pinned inputs')
    result = dict(files=len(paths), inputs=len(matched), duplicated=len(paths) - len(matched),
                  cargoOnly=len(matched - paths))
    if product is not None:
        result['sharedCrateCopies'] = shared_crates(paths, pins, product)
    return result


def portable(source, build):
    files = {}
    prefix = 'immich-folder-watch-linux-arm64/'
    with tarfile.open(fileobj=source, mode='r|gz') as archive:
        for item in archive:
            if item.isdir() and item.name == prefix[:-1]:
                continue
            key = item.name.removeprefix(prefix)
            require(item.isfile() and item.name == prefix + key and key not in files and '/' not in key,
                    'Unexpected portable member')
            files[key] = archive.extractfile(item).read()
    sums = files.pop('SHA256SUMS')
    hashes = {k: sha(v) for k, v in sorted(files.items())}
    require(sums == ''.join(f'{v}  {k}\n' for k, v in hashes.items()).encode(), 'Different portable checksums')
    receipt = json.loads(files['compiler.json'])
    require(len(files) == 7 and files['REVISION.txt'] == (REVISION + '\n').encode()
            and receipt['revision'] == REVISION and receipt['target'] == 'aarch64-unknown-linux-gnu'
            and receipt['gitArchiveSha256'] == sha(git('archive', '--format=tar', REVISION)),
            'Unexpected portable build')
    shared = {PurePosixPath(k).name: v for k, v in build['files'].items()}
    require(len(build['files']) == len(shared) == 9
            and all(shared.get(k) == v for k, v in hashes.items() if k != 'README.md')
            and all(receipt['executables'][k]['sha256'] == hashes[k]
                    for k in ('immich-folder-watch', 'immich-folder-watch-worker')),
            'Different Flatpak or compiler file record')
    return receipt['gitArchiveSha256']


def verify(bundle):
    with bundle.open('rb') as stream:
        require(hashlib.file_digest(stream, 'sha256').hexdigest() == ZIP, 'Unexpected run 1 ZIP')
        with ZipFile(stream) as z:
            require(len(z.namelist()) == len(set(z.namelist())) == 23 and z.testzip() is None, 'Invalid ZIP members')
            hashes = {k: sha(z.read('candidate/' + k)) for k in INPUTS}
            require(z.read('candidate/SHA256SUMS') == ''.join(f'{v}  {k}\n' for k, v in hashes.items()).encode(),
                    'Different candidate checksums')
            count = project(z.read('candidate/project.pack'))
            _, pins = donors['pins'](REVISION)
            _, product = donors['pins'](PRODUCT)
            cache = cached(z.open('candidate/originals.tar'), pins, product)
            inventory = json.loads(z.read('combined-profile/runs/candidate/inventory.json'))
            digest = sha(json.dumps(inventory, sort_keys=True, separators=(',', ':')).encode())
            expected = json.loads(git('show', REVISION + ':tools/rust-qa/combined-profile/review.json'))
            require(digest == expected['inventorySha256'], 'Different notice inventory')
            build = json.loads(z.read('candidate/flatpak/build.json'))
            require(build['revision'] == REVISION and build['experimental'] is True
                    and build['ref'] == 'app/io.github.voltkraft.immich-folder-watch/aarch64/master'
                    and build['bundleSha256'] == hashes[BUNDLE] and build['portableSha256'] == hashes[PORTABLE]
                    and build['bundleBytes'] == z.getinfo('candidate/' + BUNDLE).file_size
                    and build['builderSha256'] == sha(git('show', REVISION + ':tools/rust-qa/prototype/flatpak/build.py')),
                    'Different ARM64 Flatpak record')
            archived = portable(z.open('candidate/' + PORTABLE), build)
    return dict(revision=REVISION, run=48986273811, artifact=16621976946, archiveSha256=ZIP, members=23,
                files=hashes, gitObjects=count, gitArchiveSha256=archived, cache=cache, inventorySha256=digest,
                flatpakCommit=build['commit'], reimported=False, programExecuted=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    print(json.dumps(verify(parser.parse_args().bundle), sort_keys=True, indent=2))
