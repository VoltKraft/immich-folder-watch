"""Private e2845a6c Linux trial. Reduce two crates in the previously projected source TAR."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import runpy
import tarfile
import tempfile

fixtures = runpy.run_path(str(Path(__file__).parent / 'windows/fixture_archives.py'))
require = fixtures['require']
PROJECTED = 'ea33fe3cb60640bcd7306bb6c80e68868c318432c08007b9696402f51d90513e'
REDUCED = 'bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a'
PREFIX = 'artifacts/rust/cargo-home/registry/cache/reviewed/'
MEMBERS = {PREFIX + name: name for name in ('libloading-0.8.9.crate', 'wit-bindgen-0.57.1.crate')}
COUNT = 486


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _write(source, staged):
    names, changed = set(), {}
    with tarfile.open(fileobj=source, mode='r:') as src, tarfile.open(staged, mode='x:') as out:
        for member in src:
            path = PurePosixPath(member.name)
            require(member.isfile() and path.as_posix() == member.name and not path.is_absolute()
                    and '..' not in path.parts and member.name not in names, 'Unexpected or duplicate TAR member')
            names.add(member.name)
            stream = src.extractfile(member)
            entry = tarfile.TarInfo(member.name)
            entry.size = member.size
            if path.name in MEMBERS.values():
                require(MEMBERS.get(member.name) == path.name, 'Misplaced fixture crate')
                data = fixtures['reduce_archive'](path.name, stream.read())
                changed[member.name] = fixtures['sha'](data)
                stream = io.BytesIO(data)
                entry.size = len(data)
            out.addfile(entry, stream)
    require(len(names) == COUNT and changed.keys() == MEMBERS.keys(), 'Missing or unexpected TAR members')
    return changed


def stage(projected, destination):
    """Check the input and link a complete, verified TAR to a fresh destination on the same filesystem."""
    with projected.open('rb') as source, tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        require(hashlib.file_digest(source, 'sha256').hexdigest() == PROJECTED, 'Unexpected projected TAR')
        source.seek(0)
        staged = Path(tmp) / 'reduced.tar'
        changed = _write(source, staged)
        require(digest(staged) == REDUCED, 'Different reduced TAR')
        staged.chmod(0o600)
        os.link(staged, destination)
    return dict(projectedTarSha256=PROJECTED, reducedTarSha256=REDUCED, changedMembers=changed,
                unchangedMembers=COUNT - len(changed), distributionApproved=False, rebuilt=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('projected', type=Path, help='verified projected.tar from base64_projection.py')
    parser.add_argument('destination', type=Path, help='new reduced.tar in private scratch space')
    print(json.dumps(stage(**vars(parser.parse_args())), indent=2, sort_keys=True))
