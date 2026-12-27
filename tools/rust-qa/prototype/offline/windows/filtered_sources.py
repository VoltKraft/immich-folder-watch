"""Recreate the private e2845a6c Windows x64 source trial from the verified original TAR."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import tarfile
import tempfile

OFFLINE = Path(__file__).resolve().parents[1]
trial = runpy.run_path(str(OFFLINE / 'base64_projection.py'))
require, sha = trial['require'], trial['sha']
TAR = '8e6120b355f0146c4c0f88efec3e4436e51b265efd8455ff254f91beafb98c39'
PATCH = 'f94e459327b1ad9375db34792a3a1cdeb6578f651a668cd2db325d1f9aab142b'
OUT = 'da03ac19aaedfb1b821fef970c82ca291cce92cf0ee58268be81ef6ff894573a'
CRATE = 'artifacts/rust/assessment-cache/registry/cache/reviewed/base64-0.23.1.crate'


def filtered(original, scratch):
    """Match the Linux projection against the locked Windows input and shared YAML review."""
    review = (OFFLINE.parents[1] / 'yaml/inputs.json').read_bytes()
    require(sha(review) == '6b72c432d9c9330d4c72d1c46bb26c764374423fca24a30a57ee3bd69769de7f',
            'Changed YAML review')
    row, = (p for p in json.loads(review)['packages'] if p['name'] == 'base64')
    tree = dict(originalSha256=row['archive_sha256'], files=38, transformations=row['source_filter'],
                compilerTreeSha256=row['filtered_tree_sha256'])
    return trial['_project'](original, dict(archiveSha256=row['archive_sha256'], compilerTree=tree), scratch)


def update_recipe(raw):
    """Patch the restored checkout before its first Python import and report the extra projection."""
    before = b'    repo, cache = restore(kit, work, manifest)\n'
    after = b'    return repo, env, gui_env, sources\n'
    comparison = b"    if actual.read_bytes() != (records / 'worker-sources.json').read_bytes():"
    require(raw.count(before) == raw.count(after) == raw.count(comparison) == 1, 'Unexpected Windows replay')
    apply = b"""    patch = kit / 'base64-recipient.patch'
    subprocess.run(['git', 'apply', patch], cwd=repo, check=True)
"""
    record = b"""    sources['projectedArchives']['base64-0.23.1.crate'] = manifest['base64Projection']
    sources['originals'] -= 1
"""
    # The worker receipt covers the YAML reader itself. Only that hash may differ.
    compare = b"""    reference = (records / 'worker-sources.json').read_bytes()
    old = b'aba4b8c3fddacddd901518877a419e403be8a5b1718be5ecc4f79f3a088eb263'
    new = b'39eafa9ff05a4508bfe3bd7ce103b8c7dbe563e24e98b0629c28f52652942733'
    if reference.count(old) != 1 or actual.read_bytes() != reference.replace(old, new):"""
    return raw.replace(before, before + apply).replace(after, record + after).replace(comparison, compare)


def write_member(archive, name, data):
    member = tarfile.TarInfo(name)
    member.size = len(data)
    archive.addfile(member, io.BytesIO(data))


def rewrite(src, dst, scratch):
    patch = (OFFLINE / 'base64-recipient.patch').read_bytes()
    require(sha(patch) == PATCH, 'Unexpected recipient patch')
    manifest = json.load(src.extractfile('kit.json'))
    files = manifest['files']
    original = files['inputs/' + CRATE]
    seen = set()
    for member in src:
        name = member.name
        require(member.isfile() and name not in seen, 'Invalid source member')
        seen.add(name)
        if name == 'kit.json':
            continue
        if name not in ('inputs/' + CRATE, 'replay.py'):
            require(files[name] not in {original, trial['CRATE']}, 'Misplaced base64 archive')
            entry = tarfile.TarInfo(name)
            entry.size = member.size
            dst.addfile(entry, src.extractfile(member))
            continue
        data = src.extractfile(member).read()
        require(files[name] == sha(data), 'Unexpected source input')
        if name == 'replay.py':
            data = update_recipe(data)
        else:
            data = filtered(data, scratch)
            manifest['inputs']['files'][CRATE] = dict(bytes=len(data), sha256=sha(data))
            manifest['base64Projection'] = sha(data)
        files[name] = sha(data)
        write_member(dst, name, data)
    require(seen == set(files) | {'kit.json'}, 'Missing source member')
    files['base64-recipient.patch'] = PATCH
    write_member(dst, 'base64-recipient.patch', patch)
    write_member(dst, 'kit.json', (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode())


def stage(original, destination):
    """Authenticate both TARs and create only a new private local path."""
    with original.open('rb') as stream, tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        require(hashlib.file_digest(stream, 'sha256').hexdigest() == TAR, 'Unexpected Windows source TAR')
        stream.seek(0)
        staged = Path(tmp) / 'filtered.tar'
        with tarfile.open(fileobj=stream, mode='r:') as src, tarfile.open(staged, 'x:') as dst:
            rewrite(src, dst, Path(tmp))
        with staged.open('rb') as result:
            observed = hashlib.file_digest(result, 'sha256').hexdigest()
            require(observed == OUT, 'Unexpected staged Windows source TAR ' + observed)
        staged.chmod(0o600)
        os.link(staged, destination)
    return dict(originalTarSha256=TAR, stagedTarSha256=OUT, patchSha256=PATCH,
                projectedArchiveSha256=trial['CRATE'], distributionApproved=False, rebuilt=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path, help='original windows-x64-sources.tar')
    parser.add_argument('destination', type=Path, help='new TAR path in a private directory')
    print(json.dumps(stage(**vars(parser.parse_args())), indent=2))
