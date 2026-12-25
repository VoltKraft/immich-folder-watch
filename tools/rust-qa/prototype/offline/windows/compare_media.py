"""Recheck two read-back compiler DVDs against the guest pins and offline source replay."""
import argparse
import json
from pathlib import Path
import stat
import subprocess
import tarfile

from guest_media import CANDIDATES, TARGET
from replay import digest, read


def independent(left, right):
    if (not stat.S_ISREG(left.lstat().st_mode) or not stat.S_ISREG(right.lstat().st_mode)
            or left.samefile(right)):
        raise ValueError('The two DVD stages need distinct regular files: ' + left.name)


def check_replay(replay, source_tar, revision):
    with tarfile.open(source_tar, 'r:') as archive:
        kit = json.load(archive.extractfile('kit.json'))
    sources = read(replay / 'sources.json')
    worker = digest(replay / 'worker-sources.json')
    projected = kit['inputs'].get('projectedArchives', {})
    if (sources['revision'] != revision or kit['revision'] != revision
            or sources['target'] != TARGET or kit['target'] != TARGET or sources['compiled'] is not False
            or sources.get('projectedArchives', {}) != projected
            or sources['originals'] + len(projected) != kit['inputs']['registryArchives']
            or worker != kit['files']['reference/worker-sources.json'] or worker != sources['workerSourcesSha256']):
        raise ValueError('Source replay differs from the measured DVD kit')
    return dict(sourceCheck=digest(replay / 'sources.json'), originals=sources['originals'], workerSourcesSha256=worker)


def compare(base, build):
    pins = CANDIDATES[build.revision]
    archive_path = base / 'archive-checks.json'
    archives = read(archive_path)
    if (archives['revision'] != build.revision or archives['pins'] != pins
            or archives['nativeBuilt'] is not False):
        raise ValueError('Archive comparison belongs to a different candidate')
    first, repeat = base / 'candidate-media', base / 'candidate-repeat'
    identical = ['compiler.iso', 'files/inputs.json']
    for path in identical:
        independent(first / path, repeat / path)
        subprocess.run(['cmp', '-s', '--', first / path, repeat / path], check=True)
    media = {}
    for root in (first, repeat):
        disc, files = root / 'compiler.iso', root / 'files'
        if digest(files / 'inputs.json') != build.manifest or digest(disc) != build.dvd:
            raise ValueError('DVD or manifest differs from the guest pins')
        inputs = read(files / 'inputs.json')
        if (inputs['revision'] != build.revision or inputs['nativeBuilt'] is not False
                or inputs['candidate'] != dict(revision=build.revision, **pins)
                or inputs['files']['sources.tar'] != pins['sources']):
            raise ValueError('The compiler DVD does not select the authenticated candidate')
        if {path.name for path in files.iterdir()} != {'inputs.json', *inputs['files']}:
            raise ValueError('DVD stage file list differs from the manifest')
        for name, expected in inputs['files'].items():
            if root == first:
                independent(files / name, repeat / 'files' / name)
            if digest(files / name) != expected:
                raise ValueError('DVD stage differs from the manifest: ' + name)
        media[root.name] = dict(isoSha256=build.dvd, manifestSha256=build.manifest, bytes=disc.stat().st_size)

    replay = check_replay(base / 'isolated/replay', first / 'files/sources.tar', build.revision)
    return dict(revision=build.revision, archiveChecksSha256=digest(archive_path),
                **replay, media=media, identical=identical,
                checkedFiles=inputs['files'], nativeBuilt=False)


if __name__ == '__main__':
    from guest_vm import BUILDS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', choices=sorted(CANDIDATES.keys() & BUILDS.keys()), required=True)
    parser.add_argument('--base', type=Path, required=True)
    args = parser.parse_args()
    result = compare(args.base, BUILDS[args.revision])
    with (args.base / 'media-comparison.json').open('x') as stream:
        stream.write(json.dumps(result, indent=2) + '\n')
