"""Stage the private Windows e2845a6c source kit without bundled DLL and Wasm fixtures."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
base = runpy.run_path(str(HERE / 'filtered_sources.py'))
require, sha, write_member = base['require'], base['sha'], base['write_member']
PATCH = '02104fd6c7c377111972a0f5d6a73b2e492a83b0e8f622b3ec26953b13765e40'
OLD = '5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02'
NEW = 'adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7'
OUT = 'd4cd07858d5a425c27dfa4950544e6f4ab282f308b7cf476e2e8ca8be721a4b9'
TREES = {
    'libloading-0.8.9': (23, '6c13fa02604e1b5f908a9aedef22bc0a67e9764266c5ff23f150f54f286c96f6'),
    'wit-bindgen-0.57.1': (38, '760c9ed30f5d46c6d3f92d0e4b1ec86669e6f8bd568ca8b073c3a85b2666e144'),
}


def encoded(data):
    return (json.dumps(data, indent=2, sort_keys=True) + '\n').encode()


def vendor_receipt(data):
    require(sha(data) == OLD, 'Different upstream desktop vendor receipt')
    tree = json.loads(data)
    for name, (count, digest) in TREES.items():
        tree[name].update(files=count, compilerTreeSha256=digest)
    result = encoded(tree)
    require(sha(result) == NEW, 'Different reduced desktop vendor receipt')
    return result


def recipe(raw):
    # Keep the original GUI path because rustc includes it in several generated artifacts.
    # Record the actual replacement tree in the compiler receipt and retain both catalogs.
    apply = "    subprocess.run(['git', 'apply', patch], cwd=repo, check=True)"
    verify = "            or desktop['registryReceiptSha256'] != vendor.GUI_LOCK_RECEIPTS[digest(qa / 'gui/Cargo.lock')]):"
    delta = "    sources['originals'] -= 1"
    compare = '        if comparable_receipt(fresh) != comparable_receipt(reference):'
    changes = [
        (apply, apply + "\n    subprocess.run(['git', 'apply', kit / 'fixture-recipient.patch'], cwd=repo, check=True)"),
        (verify, f"""            or desktop['registryReceiptSha256'] != '{OLD}'):
        raise ValueError('Different original desktop catalog')
    receipt = kit / 'recipient-vendor.json'
    if digest(receipt) != vendor.GUI_LOCK_RECEIPTS[digest(qa / 'gui/Cargo.lock')]:"""),
        ('39eafa9ff05a4508bfe3bd7ce103b8c7dbe563e24e98b0629c28f52652942733',
         '216b4a807c42cd3a56698baa9e0071e3612dc2c3666d2a4a3b87ecd28ec0d1f2'),
        (delta, delta + """
    sources['projectedArchives'].update(manifest['fixtureProjections'])
    sources['originals'] -= len(manifest['fixtureProjections'])"""),
        (compare, f"""        expected = reference
        if program == 'desktop':
            if reference['registryReceiptSha256'] != '{OLD}':
                raise ValueError('Different original registry')
            expected = dict(reference, registryReceiptSha256='{NEW}')
        if comparable_receipt(fresh) != comparable_receipt(expected):"""),
    ]
    text = raw.decode()
    for before, after in changes:
        require(text.count(before) == 1, 'Different Windows replay script')
        text = text.replace(before, after)
    return text.encode()


def rewrite(src, dst):
    archives = runpy.run_path(str(HERE / 'fixture_archives.py'))
    reduce_archive = archives['reduce_archive']
    patch = (HERE / 'fixture-recipient.patch').read_bytes()
    require(sha(patch) == PATCH, 'Different fixture recipient patch')
    manifest = json.load(src.extractfile('kit.json'))
    files = manifest['files']
    registry = manifest['inputs']['registry']
    targets = {f'inputs/{registry}/{name}.crate' for name in TREES}
    originals = {files[name] for name in targets | {'desktop-vendor.tar'}}
    manifest['fixtureProjections'] = {}
    manifest['fixtureRemoval'] = dict(date='2026-12-21', excluded=archives['REMOVALS'],
                                      originalArchives=archives['ORIGINALS'], reducedArchives=archives['REDUCED'],
                                      scope='Windows only. No ordinal DLL tests, Wasm targets or WASI docs examples.')
    seen = set()
    for member in src:
        path = member.name
        require(member.isfile() and path not in seen, 'Invalid source member')
        seen.add(path)
        if path == 'kit.json':
            continue
        if path not in targets and path not in ('desktop-vendor.tar', 'replay.py'):
            require(files[path] not in originals, 'Retained original fixture archive')
            dst.addfile(member, src.extractfile(member))
            continue
        raw = src.extractfile(member).read()
        require(sha(raw) == files[path], 'Different source archive')
        name = Path(path).name
        data = recipe(raw) if path == 'replay.py' else reduce_archive(name, raw)
        files[path] = sha(data)
        if path in targets:
            manifest['inputs']['files'][registry + '/' + name] = dict(bytes=len(data), sha256=sha(data))
            manifest['fixtureProjections'][name] = sha(data)
        write_member(dst, path, data)
    require(seen == set(files) | {'kit.json'} and originals.isdisjoint(files.values()), 'Invalid source projection')
    receipt = vendor_receipt(src.extractfile('reference/desktop-vendor.json').read())
    for name, data in [('recipient-vendor.json', receipt), ('fixture-recipient.patch', patch)]:
        files[name] = sha(data)
        write_member(dst, name, data)
    write_member(dst, 'kit.json', encoded(manifest))


def stage(filtered, destination):
    with filtered.open('rb') as stream, tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        require(hashlib.file_digest(stream, 'sha256').hexdigest() == base['OUT'], 'Wrong filtered Windows kit')
        stream.seek(0)
        staged = Path(tmp) / 'recipient.tar'
        with tarfile.open(fileobj=stream, mode='r:') as src, tarfile.open(staged, 'x:') as dst:
            rewrite(src, dst)
        with staged.open('rb') as result:
            digest = hashlib.file_digest(result, 'sha256').hexdigest()
        require(digest == OUT, 'Unexpected reduced Windows TAR ' + digest)
        staged.chmod(0o600)
        os.link(staged, destination)
    return dict(filteredSha256=base['OUT'], recipientSha256=OUT, vendorSha256=NEW, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('filtered', type=Path)
    parser.add_argument('destination', type=Path)
    print(json.dumps(stage(**vars(parser.parse_args())), indent=2))
