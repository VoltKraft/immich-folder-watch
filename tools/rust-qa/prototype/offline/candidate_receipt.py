"""Recreate verified.json offline from two authenticated Actions listings and the original ZIPs."""
import argparse
import hashlib
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[4]
REPOSITORY = 1152889808  # VoltKraft/immich-folder-watch


SUPPORT = {'windows-support-x64', 'windows-support-arm64'}


def complete(records):
    native = {k for k in records if k.startswith('windows-support-')}
    return (len(records) == 20 and not native) or (len(records) == 22 and native == SUPPORT)


def verify(revision, manifest, directory, listings):
    if not re.fullmatch('[a-f0-9]{40}', revision):
        raise ValueError('Use the full candidate commit')
    expected = manifest.read_text(encoding='ascii').splitlines()
    if len(expected) not in (20, 22) or len(listings) != 2:
        raise ValueError('Expected the complete four-target candidate')
    records = {}
    seen = set()
    runs = set()
    families = set()
    for listing in listings:
        entries = listing['artifacts']
        if listing['total_count'] != len(entries) or len(entries) not in (10, 12):
            raise ValueError('Incomplete candidate workflow listing')
        run = entries[0]['workflow_run']['id']
        if type(run) is not int or run <= 0 or run in runs:
            raise ValueError('Expected two distinct Actions runs')
        runs.add(run)
        platforms = set()
        for entry in entries:
            workflow = entry['workflow_run']
            name = entry['name']
            index = entry['id']
            if (workflow['head_sha'] != revision or workflow['head_branch'] != 'rewrite/rust'
                    or workflow['repository_id'] != REPOSITORY or workflow['head_repository_id'] != REPOSITORY
                    or workflow['id'] != run or type(index) is not int or index <= 0 or index in seen
                    or not re.fullmatch('[a-z0-9_-]+-' + revision, name)):
                raise ValueError('Different source or repeated Actions artifact')
            seen.add(index)
            kind = name.removesuffix('-' + revision)
            linux = kind.startswith('rust-') or kind == 'desktop-consumer-linux-x64'
            platforms.add('linux' if linux else 'windows')
            archive = name + '.zip'
            with (directory / archive).open('rb') as stream:
                size = stream.seek(0, 2)
                stream.seek(0)
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            if (kind in records or type(entry['size_in_bytes']) is not int or size != entry['size_in_bytes']
                    or entry['digest'] != 'sha256:' + digest or digest + '  ' + archive not in expected):
                raise ValueError('Unexpected archive, byte count or digest for ' + archive)
            records[kind] = dict(id=index, run=run, archive=archive, sha256=digest, bytes=size)
        if len(platforms) != 1 or platforms & families:
            raise ValueError('Linux and Windows archives must come from separate runs')
        count = len(expected) - 10 if platforms == {'windows'} else 10
        if len(entries) != count:
            raise ValueError('Unexpected number of platform artifacts')
        families.update(platforms)
    if not complete(records):
        raise ValueError('Expected both native Windows support archives or a historical set')
    return {key: records[key] for key in sorted(records)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('archives', type=Path)
    parser.add_argument('listings', nargs=2, type=Path)
    args = parser.parse_args()
    manifest = ROOT / 'docs/rust' / f'candidate-{args.revision[:8]}.sha256'
    records = verify(args.revision, manifest, args.archives, [json.loads(p.read_bytes()) for p in args.listings])
    print(json.dumps(records, indent=2))


if __name__ == '__main__':
    main()
