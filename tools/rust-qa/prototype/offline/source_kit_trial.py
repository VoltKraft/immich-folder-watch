"""Private source alternatives for Linux desktop builds. Never update an existing Cargo source."""
import argparse
import json
from pathlib import Path
import sys


sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from cargo_license_decisions import unpack, require, sha, canonical
finally:
    sys.path.pop(0)

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from kit_sources import NAME, MATH, XML, PINS, MODULE, REPLACEMENT, substitute, files
finally:
    sys.path.pop(0)


def stage(raw, output, name=NAME):
    require(sha(raw) == PINS[name], 'Wrong archive for ' + name)
    package, version = name.rsplit('-', 1)
    original = unpack(package + ' v' + version, raw)
    projected = files(name, raw)
    return materialize(projected, output / name, PINS[name], original.keys() - projected.keys())


def materialize(files, root, archive_hash, excluded=()):
    hashes = {path: sha(data) for path, data in files.items()}
    # Only the private directory source carries the archive identity for Cargo.lock.
    # The independent tree digest identifies the actual bytes used for this trial.
    root.mkdir()
    for path, data in files.items():
        dest = root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    (root / '.cargo-checksum.json').write_bytes(canonical(dict(package=archive_hash, files=hashes)))
    return dict(archiveSha256=archive_hash,
                trialTreeSha256=sha(canonical(hashes)), omitted=sorted(excluded), files=len(files))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path, help='Directory with the three reviewed original crates')
    parser.add_argument('output', type=Path, help='New private directory for all three sources')
    args = parser.parse_args()
    args.output.mkdir(mode=0o700)
    result = {key: stage((args.archives / (key + '.crate')).read_bytes(), args.output, key) for key in PINS}
    print(json.dumps(result, indent=2, sort_keys=True))
