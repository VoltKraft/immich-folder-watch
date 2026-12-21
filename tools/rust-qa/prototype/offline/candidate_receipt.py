"""Recreate verified.json offline from two authenticated Actions listings and the original ZIPs."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[4]
REPOSITORY = 1152889808  # VoltKraft/immich-folder-watch


SUPPORT = {'windows-support-x64', 'windows-support-arm64'}


PROJECT = 'windows-project-sources'
WINDOWS = {PROJECT, 'windows-x64-sources', 'desktop-consumer-windows-x64',
           'private-rust-msi-x64', 'private-rust-msi-arm64-experimental'} | {
    f'windows-{kind}-{arch}' for kind in ('support', 'compiler', 'payload', 'linked') for arch in ('x64', 'arm64')}
LINUX = {'desktop-consumer-linux-x64', 'rust-immich-linux-x64', 'rust-gnome-flatpak', 'rust-gnome-portable'} | {
    f'rust-{kind}-{arch}' for kind in ('linux-inputs', 'portable', 'flatpak')
    for arch in ('x86_64', 'aarch64-experimental')}


def interval(entry):
    values = []
    for key in ('created_at', 'expires_at'):
        value = entry.get(key)
        if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z', value):
            raise ValueError('Missing or invalid Actions timestamp')
        values.append(datetime.fromisoformat(value))
    if values[0] >= values[1]:
        raise ValueError('Empty artifact interval')
    return values


def check_windows(entries, revision):
    times = {row['name'].removesuffix('-' + revision): interval(row) for row in entries}
    if set(times) != WINDOWS:
        raise ValueError('Expected the project and all Windows artifacts')
    start, end = times.pop(PROJECT)
    if any(created < start or expires >= end for created, expires in times.values()):
        raise ValueError('Windows program outside the project retention window')


def complete(records):
    if len(records) == 23 or PROJECT in records:
        return set(records) == WINDOWS | LINUX and len(records) == 23
    native = {k for k in records if k.startswith('windows-support-')}
    return (len(records) == 20 and not native) or (len(records) == 22 and native == SUPPORT)


def verify(revision, manifest, directory, listings):
    if not re.fullmatch('[a-f0-9]{40}', revision):
        raise ValueError('Use the full candidate commit')
    expected = manifest.read_text(encoding='ascii').splitlines()
    if len(expected) not in (20, 22, 23) or len(listings) != 2:
        raise ValueError('Expected the complete four-target candidate')
    records = {}
    seen = set()
    runs = set()
    families = set()
    for listing in listings:
        entries = listing['artifacts']
        if listing['total_count'] != len(entries) or len(entries) not in (10, 12, 13):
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
        if count == 13:
            check_windows(entries, revision)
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
