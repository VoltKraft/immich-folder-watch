"""Stage a private base64 source replacement for the e2845a6c Linux input TAR."""
import argparse
import io
import json
import os
from pathlib import Path
import runpy
import tarfile
import tempfile

QA = Path(__file__).resolve().parents[2]
kit = runpy.run_path(str(QA / 'kit_sources.py'))
yaml = runpy.run_path(str(QA / 'yaml/prepare.py'))
require, sha = kit['require'], kit['sha']
NAME = 'base64-0.23.1'
MEMBER = 'artifacts/rust/cargo-home/registry/cache/reviewed/' + NAME + '.crate'
ORIGINALS = 'c5e800dadb27feb61e48badde65ef1d8441dc6504a060b18b9bcea1324728a8b'
INVENTORY = 'f98e315e204ba42c76f2cec6d4e75c76f8c10fdb506bcf678549ff72263464d2'
CRATE = '2f882cd974de201e9015dfef84513ac3eb3c240c377b983fb08dee23352d9a2b'
STAGED = 'ea33fe3cb60640bcd7306bb6c80e68868c318432c08007b9696402f51d90513e'


def _project(raw, record, scratch):
    # Reuse the compiler's exact filter and the kit's reproducible archive format.
    archive = scratch / 'upstream.crate'
    archive.write_bytes(raw)
    files, changes = yaml['source_files'](archive, NAME, record['archiveSha256'])
    replacement = kit['_pack'](NAME, files)
    require(sha(replacement) == CRATE, 'Unexpected base64 projection')
    restored = kit['_read'](NAME, replacement)
    require(restored == files, 'Projected source readback differs')
    original = kit['_read'](NAME, raw)
    del original['icon_CLion.svg']
    original['README.md'] = original['README.md'].replace(yaml['PROMOTION'], b'')
    require(original == restored, 'Unexpected change outside the base64 promotion')
    require(all(b'icon_CLion.svg' not in data and b'Made with CLion.' not in data
                for data in restored.values()), 'Retained base64 promotion')
    hashes = {key: sha(data) for key, data in restored.items()}
    tree = dict(originalSha256=sha(raw), files=len(restored), transformations=changes,
                compilerTreeSha256=sha(yaml['canonical'](hashes)))
    require(tree == record['compilerTree'], 'Projected files differ from the original compiler receipt')
    return replacement


def stage(originals, inventory, destination):
    """Check both original files and create one new owner-only TAR without overwriting existing paths."""
    raw, receipt = originals.read_bytes(), inventory.read_bytes()
    require(sha(raw) == ORIGINALS and sha(receipt) == INVENTORY, 'Unexpected private inputs')
    record, = (p for p in json.loads(receipt)['packages'] if p['name'] + '-' + p['version'] == NAME)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        scratch = Path(tmp)
        staged = scratch / 'projected.tar'
        with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as src, tarfile.open(staged, 'x:') as dst:
            names = set()
            for item in src:
                require(item.isfile() and item.name not in names, 'Unexpected or duplicate TAR member')
                names.add(item.name)
                data = src.extractfile(item).read()
                require((sha(data) == record['archiveSha256']) == (item.name == MEMBER),
                        'Missing or misplaced upstream base64')
                if item.name == MEMBER:
                    data = _project(data, record, scratch)
                entry = tarfile.TarInfo(item.name)
                entry.size = len(data)
                dst.addfile(entry, io.BytesIO(data))
        require(MEMBER in names and sha(staged.read_bytes()) == STAGED, 'Unexpected staged TAR')
        staged.chmod(0o600)
        os.link(staged, destination)
    return dict(originalTarSha256=ORIGINALS, inventorySha256=INVENTORY, stagedTarSha256=STAGED,
                member=MEMBER, projectedArchiveSha256=CRATE, compilerTree=record['compilerTree'],
                unchangedMembers=len(names) - 1, distributionApproved=False, rebuilt=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('originals', type=Path, help='candidate/originals.tar')
    parser.add_argument('inventory', type=Path, help='combined-profile/runs/candidate/inventory.json')
    parser.add_argument('destination', type=Path, help='new TAR path in a private directory')
    print(json.dumps(stage(**vars(parser.parse_args())), indent=2, sort_keys=True))
