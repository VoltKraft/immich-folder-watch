"""Check a second source bound to a previous Linux album directory in a private mount namespace."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import album_separator as trial


def select_sources(worker, profile, peer, mirror, alias=None, alias_first=False):
    argv = [worker, '--profile', profile]
    described = subprocess.run([*argv, 'describe'], capture_output=True, check=True, timeout=30)
    draft = trial.albums.settings(json.loads(described.stdout), mirror, peer)
    if alias:
        other = dict(draft['sources'][0], path=str(alias), albumName='Inbox')
        # A request for this album's original now uniquely identifies the bound source.
        draft['sources'][0]['excludeDirectories'] = ['Inbox']
        draft['sources'].insert(0 if alias_first else 1, other)
    subprocess.run([*argv, 'save'], input=json.dumps(draft).encode(), capture_output=True, check=True, timeout=30)


def verify(previous, worker, area, alias_first):
    with trial.setup(previous, area) as (profile, mirror, peer, scan):
        assert scan()['downloaded'] == 1
        donor = trial.verify_rows(profile, mirror, peer, {trial.FLAT_PHOTO: 'first'})
        old = mirror / trial.FLAT
        folder_id = trial.native_id(old)
        alias = area / 'Independent source'
        alias.mkdir()
        original_alias = trial.native_id(alias)
        assert original_alias != folder_id
        # Both pathnames were disjoint when the two-source configuration was saved.
        select_sources(previous, profile, peer, mirror, alias, alias_first)
        peer.albums.update(underscore=trial.FLAT, inbox='Inbox')
        peer.assets.update(second=trial.albums.photo('underscore', 'photo.jpg', 'second'),
                           incoming=trial.albums.photo('inbox', 'incoming.jpg', 'incoming'))
        # Reject and record every unexpected upload, including its filename and byte digest.
        peer.allowed_uploads = {'no-such-file.jpg': (b'test sentinel', 'inbox')}
        subprocess.run(['mount', '--bind', old, alias], check=True, timeout=10)
        try:
            assert os.path.samefile(alias, old) and trial.native_id(alias) == folder_id
            mount_rows = [line.split() for line in Path('/proc/self/mountinfo').read_bytes().splitlines()]
            escaped = os.fsencode(alias).replace(b' ', b'\\040')
            bound, = [f for f in mount_rows if f[4] == escaped]
            assert bound[3].endswith(b'/' + os.fsencode(trial.FLAT)), bound
            (alias / 'local.jpg').write_bytes(b'independent local photo while the second source was bound')
            before = trial.local_files(mirror)
            scans = []
            for _ in range(2):
                report = scan(worker)
                scans.append(report)
                assert not peer.mutations and peer.originals == ['first'], (alias_first, report, peer.mutations, peer.originals)
                assert report['failed'] and not any(report[k] for k in ('downloaded', 'uploaded', 'pending')), report
                assert trial.albums.state(profile) == (donor['rows'], donor['clock'])
                assert trial.local_files(mirror) == before and not (mirror / trial.LITERAL).exists()
                assert trial.native_id(alias) == trial.native_id(old) == folder_id
                assert {p.name for p in alias.glob('*.jpg')} == {'photo.jpg', 'local.jpg'}
                assert not any(a['trashed'] for a in peer.assets.values())
        finally:
            subprocess.run(['umount', alias], check=True, timeout=10)
        assert trial.native_id(alias) == original_alias and not list(alias.iterdir())
        held = area / 'preserved local.jpg'
        (old / 'local.jpg').rename(held)
        assert [trial.native_id(held), trial.digest(held)] == before[trial.FLAT + '/local.jpg']
        select_sources(worker, profile, peer, mirror)
        recovery = scan(worker)
        assert recovery['downloaded'] == 2 and not any(recovery[k] for k in ('uploaded', 'pending', 'failed')), recovery
        expected = {trial.LITERAL_PHOTO: 'first', trial.FLAT_PHOTO: 'second', 'Inbox/incoming.jpg': 'incoming'}
        restored = trial.verify_rows(profile, mirror, peer, expected)
        assert restored['files'][trial.LITERAL_PHOTO] == before[trial.FLAT_PHOTO]
        assert restored['rows'][trial.LITERAL_PHOTO] == donor['rows'][trial.FLAT_PHOTO]
        assert trial.native_id(mirror / trial.LITERAL) == folder_id != trial.native_id(old)
        again = scan(worker)
        assert not any(again[k] for k in ('downloaded', 'uploaded', 'pending', 'failed'))
        assert trial.verify_rows(profile, mirror, peer, expected) == restored
        assert Counter(peer.originals) == Counter(['first', 'first', 'second', 'incoming']) and not peer.mutations
        return {'oldDirectoryId': folder_id, 'bindMountId': int(bound[0]), 'coveredDirectoryId': original_alias,
                'scansWithAlias': scans, 'preservedLocalFile': before[trial.FLAT + '/local.jpg'], 'restored': restored,
                'recovery': recovery, 'restart': again, 'remoteMutations': peer.mutations, 'originalRequests': peer.originals}


def run(previous, worker):
    namespace = os.readlink('/proc/self/ns/mnt')
    proc = subprocess.run(['unshare', '--user', '--map-root-user', '--mount', '--propagation', 'private',
                           sys.executable, '-IB', __file__, str(worker), str(previous), '--outside-mount', namespace],
                          capture_output=True, timeout=130)
    assert proc.returncode == 0, proc.stderr.decode(errors='replace')
    return {'workerSha256': trial.digest(worker), 'previousWorkerSha256': trial.digest(previous), **json.loads(proc.stdout)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('previous', type=Path)
    parser.add_argument('--outside-mount', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.outside_mount:
        assert os.readlink('/proc/self/ns/mnt') != args.outside_mount and os.geteuid() == 0
        with tempfile.TemporaryDirectory(prefix='ifw-separator-bind-', dir='/tmp') as tmp:
            result = {name: verify(args.previous.resolve(), args.worker.resolve(), Path(tmp) / name, alias_first)
                      for name, alias_first in [('mirrorFirst', False), ('aliasFirst', True)]}
    else:
        result = run(args.previous.resolve(), args.worker.resolve())
    print(json.dumps(result, indent=2))
