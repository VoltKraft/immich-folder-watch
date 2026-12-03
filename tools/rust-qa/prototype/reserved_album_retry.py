"""Protect a live album rename until its title and original directory can both be proved."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reserved_album import FIRST_PATH, RESERVED, albums, settings
from upload_new_stop import monitoring, stop, wait_report


@contextmanager
def watching(worker, area, handler=albums.Peer):
    area.mkdir()
    media, profile = area / 'mirror', area / 'profile'
    media.mkdir()
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    with albums.running_peer(handler) as peer:
        settings(worker, profile, media, peer, env)
        with monitoring([str(worker), '--profile', str(profile)], env) as (proc, reports):
            def rounds():
                start = peer.album_reads
                report = wait_report(reports, lambda r: peer.album_reads >= start + 5, timeout=40)
                return dict(queries=peer.album_reads - start, failed=report['failed'],
                            downloaded=report['downloaded'], pending=report['pending'])

            rounds()
            rows, _ = albums.state(profile)
            albums.verify_files(media, peer, rows, albums.BEFORE)
            assert peer.originals == [albums.FIRST] and not peer.mutations
            yield media, profile, peer, rows, rounds
            stop(proc)


def identity(path):
    stat = path.stat()
    assert stat.st_ino
    return [stat.st_dev, stat.st_ino]


def pending_rename(worker, area, control):
    with watching(worker, area) as (media, profile, peer, baseline, rounds):
        prior, eventual = media / 'Holiday', media / 'Recovered'
        directory_id, photo_id = identity(prior), identity(prior / 'first.jpg')
        peer.albums = {albums.LEFT: RESERVED, 'other-left':'Other', 'other-right':'Other'}
        rounds()
        assert albums.state(profile)[0] == baseline
        # The second conflict survives the title correction. Both ends of the suspended
        # rename must stay out of reconciliation until the original binding can be used.
        new_old, new_target = prior / 'from-former.jpg', eventual / 'from-target.jpg'
        eventual.mkdir()
        new_old.write_bytes(b'local former')
        new_target.write_bytes(b'local target')
        peer.assets[albums.SECOND] = albums.photo(albums.LEFT, 'second.jpg', albums.SECOND)
        peer.albums = {**peer.albums, albums.LEFT:'Recovered'}
        scans = [rounds(), rounds()]
        rows, _ = albums.state(profile)
        observations = dict(rounds=scans, rows=rows, originals=list(peer.originals),
                            mutations=list(peer.mutations), firstId=identity(prior / 'first.jpg'),
                            candidateFiles=sorted(p.name for p in eventual.iterdir()))
        assert new_old.read_bytes() == b'local former' and new_target.read_bytes() == b'local target'
        if control:
            assert rows != baseline or peer.originals != [albums.FIRST] or peer.mutations, observations
            return observations
        assert rows == baseline and peer.originals == [albums.FIRST] and not peer.mutations, observations
        assert identity(prior) == directory_id and observations['firstId'] == photo_id
        assert observations['candidateFiles'] == [new_target.name]
        # The user clears the conflicting local destination and removes the remaining
        # remote title collision. Files parked outside the mirror keep their identities.
        old_parked, target_parked = area / new_old.name, area / new_target.name
        new_old.rename(old_parked)
        new_target.rename(target_parked)
        eventual.rmdir()
        peer.albums = {**peer.albums, 'other-right':'Independent'}
        rounds()
        restored, _ = albums.state(profile)
        albums.verify_files(media, peer, restored, {'Recovered/first.jpg':albums.FIRST, 'Recovered/second.jpg':albums.SECOND})
        assert not prior.exists() and identity(eventual) == directory_id and identity(eventual / 'first.jpg') == photo_id
        assert sorted(peer.originals) == sorted([albums.FIRST, albums.SECOND]) and not peer.mutations
        # Resume the previously withheld local file at the now-confirmed destination.
        content = target_parked.read_bytes()
        peer.allowed_uploads = {new_target.name:(content, albums.LEFT)}
        target_parked.rename(new_target)
        rounds()
        uploaded = 'uploaded-' + new_target.name
        mutations = [['POST',new_target.name,albums.duplicate_names.digest(content)],
                     ['PUT',f'/api/albums/{albums.LEFT}/assets',{'ids':[uploaded]}]]
        final, _ = albums.state(profile)
        assert peer.mutations == mutations and peer.assets[uploaded]['album'] == albums.LEFT, (peer.mutations, final, peer.originals)
        assert final['Recovered/' + new_target.name][1:3] == [uploaded,'Recovered']
        assert old_parked.read_bytes() == b'local former' and new_target.read_bytes() == content
        return dict(whileBlocked=observations, afterCorrection=final, directoryId=directory_id, photoId=photo_id,
                    originalRequests=peer.originals, confirmedMutations=mutations)


def substitute(media, outside, peer):
    source = media / 'Holiday'
    # Make the complete substitution between two inventories, including on NTFS where
    # a directory rename may need an already observed child to be moved out first.
    entered, resume = threading.Event(), threading.Event()

    def hold(album):
        if album is None and not entered.is_set():
            entered.set()
            assert resume.wait(20)

    peer.after_listing = hold
    try:
        assert entered.wait(12), 'The unassigned inventory was not requested'
        try:
            source.rename(outside)
            method = 'renamed directory with its original'
        except PermissionError as error:
            if os.name != 'nt' or error.winerror not in (5, 32, 33):
                raise
            parking = outside.with_name('temporary-first.jpg')
            (source / 'first.jpg').rename(parking)
            source.rename(outside)
            parking.rename(outside / 'first.jpg')
            method = f'parked original before directory rename (Windows error {error.winerror})'
        source.mkdir()
        return method
    finally:
        peer.after_listing = None
        resume.set()


def replaced_directory(worker, area, control):
    with watching(worker, area) as (media, profile, peer, baseline, rounds):
        original = media / 'Holiday'
        outside = area / 'original-directory'
        target = media / 'Recovered'
        directory_id, photo_id = identity(original), identity(original / 'first.jpg')
        peer.albums = {albums.LEFT:RESERVED}
        rounds()
        method = substitute(media, outside, peer)
        replacement_id = identity(original)
        assert replacement_id != directory_id and identity(outside) == directory_id and list(original.iterdir()) == []
        rounds()
        assert albums.state(profile)[0] == baseline and not peer.mutations
        peer.albums = {albums.LEFT:'Recovered'}
        observations = []
        for attempt in range(2):
            scan = rounds()
            rows, _ = albums.state(profile)
            observations.append(dict(round=attempt+1, scan=scan, rows=rows,
                                     previousName=identity(original) if original.exists() else None,
                                     newName=identity(target) if target.exists() else None,
                                     originals=list(peer.originals), mutations=list(peer.mutations)))
        assert identity(outside) == directory_id and identity(outside / 'first.jpg') == photo_id
        assert (outside / 'first.jpg').read_bytes() == peer.assets[albums.FIRST]['bytes']
        assert not peer.assets[albums.FIRST]['trashed']
        receipt = dict(substitution=method, originalDirectoryId=directory_id, originalFileId=photo_id,
                       replacementDirectoryId=replacement_id, observations=observations)
        if control:
            assert any(r['newName'] == replacement_id or r['rows'] != baseline for r in observations), receipt
        else:
            assert all(r['previousName'] == replacement_id and r['newName'] != replacement_id and r['rows'] == baseline
                       and r['originals'] == [albums.FIRST] and not r['mutations'] for r in observations), receipt
            assert list(original.iterdir()) == []
        return receipt


def verify(worker, home):
    return dict(otherCollision=pending_rename(worker, home / 'other-collision', False),
                independentReplacement=replaced_directory(worker, home / 'independent-replacement', False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--control', choices=('collision', 'replacement'), help='observe the intermediate development build')
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory() as name:
        area = Path(name)
        if args.control:
            observe = pending_rename if args.control == 'collision' else replaced_directory
            result = observe(worker, area / args.control, True)
        else:
            result = verify(worker, area)
        print(json.dumps(result, indent=2))
