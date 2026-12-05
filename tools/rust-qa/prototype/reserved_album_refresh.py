"""Verify an album relist after a local create and a retry after two remote renames."""
import argparse
import json
from pathlib import Path
import tempfile

import duplicate_album_titles as albums
from reserved_album import RESERVED
from reserved_album_retry import identity, substitute, watching


class RefreshPeer(albums.Peer):
    def do_POST(self):
        if self.path != '/api/albums':
            return super().do_POST()
        body = json.loads(self.body())
        self.server.mutations.append(['POST', self.path, body])
        if self.headers.get('x-api-key') != albums.download_order.KEY or body != {'albumName': 'Owned'}:
            return self.reply(409, {})
        self.server.albums['owned-id'] = 'Owned'
        self.server.post_create = []
        return self.reply(201, dict(id='owned-id', albumName='Owned'))

    def do_GET(self):
        peer = self.server
        if self.path == '/api/albums' and getattr(peer, 'post_create', None) is not None:
            count = len(peer.post_create)
            if count == 1:  # After create_owned_album verifies the acknowledged ID.
                peer.albums = {**peer.albums, albums.LEFT: RESERVED, albums.RIGHT: 'Holiday'}
                peer.assets[albums.SECOND] = albums.photo(albums.RIGHT, 'second.jpg', albums.SECOND)
                peer.pending.write_bytes(peer.pending_bytes)
            elif count == 2:
                peer.albums = {**peer.albums, albums.LEFT: 'Recovered'}
            if count < 3:
                peer.post_create.append(peer.albums.copy())
        return super().do_GET()


def refresh(worker, area, control):
    with watching(worker, area, RefreshPeer) as (media, profile, peer, baseline, rounds):
        prior, eventual = media / 'Holiday', media / 'Recovered'
        original_dir, original_file = identity(prior), identity(prior / 'first.jpg')
        peer.pending = prior / 'local.jpg'
        peer.pending_bytes = b'private original for the first album only'
        peer.allowed_uploads = {peer.pending.name: (peer.pending_bytes, albums.LEFT)}
        (media / 'Owned').mkdir()
        rounds()
        rounds()
        listings = peer.post_create
        assert [listing[albums.LEFT] for listing in listings] == ['Holiday', RESERVED, 'Recovered'], listings
        assert [listing.get(albums.RIGHT) for listing in listings] == [None, 'Holiday', 'Holiday'], listings
        creation = [['POST', '/api/albums', {'albumName': 'Owned'}]]
        observed = dict(listings=listings, rows=albums.state(profile)[0], originals=list(peer.originals),
                        mutations=list(peer.mutations))
        if control:
            wrong_album = ['PUT', f'/api/albums/{albums.RIGHT}/assets', {'ids':['uploaded-' + peer.pending.name]}]
            assert albums.SECOND in peer.originals and wrong_album in peer.mutations, observed
            return observed
        assert observed['rows'] == baseline and peer.originals == [albums.FIRST] and peer.mutations == creation, observed
        assert identity(prior) == original_dir and identity(prior / 'first.jpg') == original_file
        assert peer.pending.read_bytes() == peer.pending_bytes
        parked = area / 'parked.jpg'
        peer.pending.rename(parked)
        rounds()
        rows, _ = albums.state(profile)
        albums.verify_files(media, peer, rows, {'Recovered/first.jpg':albums.FIRST, 'Holiday/second.jpg':albums.SECOND})
        assert identity(eventual) == original_dir and identity(eventual / 'first.jpg') == original_file
        assert identity(prior) != original_dir and peer.mutations == creation
        parked.rename(eventual / peer.pending.name)
        rounds()
        uploaded = 'uploaded-' + peer.pending.name
        expected = [*creation, ['POST', peer.pending.name, albums.duplicate_names.digest(peer.pending_bytes)],
                    ['PUT', f'/api/albums/{albums.LEFT}/assets', {'ids':[uploaded]}]]
        rows, _ = albums.state(profile)
        assert peer.mutations == expected and peer.assets[uploaded]['album'] == albums.LEFT
        assert rows['Recovered/local.jpg'][1:3] == [uploaded, 'Recovered']
        assert peer.originals == [albums.FIRST, albums.SECOND]
        return dict(whileBlocked=observed, confirmedMutations=expected, directoryId=original_dir,
                    fileId=original_file, finalRows=rows)


def two_renames(worker, area, control):
    with watching(worker, area) as (media, profile, peer, baseline, rounds):
        paths = ('Holiday/first.jpg', 'Family/family.jpg')
        new_paths = ('AfterOne/first.jpg', 'AfterTwo/family.jpg')
        peer.assets[albums.CONTROL] = albums.photo(albums.FAMILY, 'family.jpg', albums.CONTROL)
        peer.albums = {albums.LEFT:'Holiday', albums.FAMILY:'Family'}
        rounds()
        before, _ = albums.state(profile)
        albums.verify_files(media, peer, before, dict(zip(paths, [albums.FIRST, albums.CONTROL])))
        files = [identity(media / path) for path in paths]
        directories = [identity((media / path).parent) for path in paths]
        peer.albums = {albums.LEFT:RESERVED, albums.FAMILY:RESERVED + '-two'}
        rounds()
        occupied = media / 'AfterTwo'
        occupied.mkdir()
        occupied_id = identity(occupied)
        peer.albums = {albums.LEFT:'AfterOne', albums.FAMILY:'AfterTwo'}
        blocked = rounds()
        assert blocked['failed'] and identity(occupied) == occupied_id and not list(occupied.iterdir())
        assert identity(media / paths[1]) == files[1]
        first = next(media / p for p in (paths[0], new_paths[0]) if (media / p).is_file())
        assert identity(first) == files[0] and identity(first.parent) == directories[0]
        occupied.rmdir()
        retries = [rounds(), rounds()]
        final, _ = albums.state(profile)
        observed = dict(whileOccupied=blocked, firstWhileOccupied=first.relative_to(media).as_posix(),
                        retries=retries, rows=final, originals=list(peer.originals), mutations=list(peer.mutations))
        assert not peer.mutations and peer.originals == [albums.FIRST, albums.CONTROL], observed
        if control:
            assert all(scan['failed'] for scan in retries) and paths[1] in final, observed
            return observed
        assert not retries[-1]['failed'], observed
        albums.verify_files(media, peer, final, dict(zip(new_paths, [albums.FIRST, albums.CONTROL])))
        assert [identity(media / p) for p in new_paths] == files
        assert [identity((media / p).parent) for p in new_paths] == directories
        assert not any((media / p).exists() for p in paths)
        return dict(**observed, directoryIds=directories, fileIds=files)


def claimed_destination(worker, area):
    with watching(worker, area) as (media, profile, peer, baseline, rounds):
        first, other = media / 'Holiday/first.jpg', media / 'Family/family.jpg'
        peer.assets[albums.CONTROL] = albums.photo(albums.FAMILY, other.name, albums.CONTROL)
        peer.albums = {albums.LEFT:'Holiday', albums.FAMILY:'Family'}
        rounds()
        before, _ = albums.state(profile)
        expected = {**albums.BEFORE, 'Family/family.jpg':albums.CONTROL}
        albums.verify_files(media, peer, before, expected)
        directories = [identity(p.parent) for p in (first, other)]
        files = [identity(p) for p in (first, other)]
        peer.albums = {albums.LEFT:RESERVED, albums.FAMILY:RESERVED + '-two'}
        rounds()
        parked = area / 'parked-holiday'
        method = substitute(media, parked, peer)
        first.parent.rmdir()  # Holiday now exists only in the worker's previous observations.
        rounds()
        peer.albums = {albums.FAMILY:'Holiday', albums.LEFT:'Recovered'}
        scans = [rounds(), rounds()]
        final, _ = albums.state(profile)
        assert all(r['failed'] for r in scans) and final == before, (scans, final)
        assert [identity(parked), identity(other.parent)] == directories
        assert [identity(parked / first.name), identity(other)] == files
        assert not first.parent.exists() and not (media / 'Recovered').exists()
        assert (parked / first.name).read_bytes() == peer.assets[albums.FIRST]['bytes']
        assert other.read_bytes() == peer.assets[albums.CONTROL]['bytes']
        assert peer.originals == [albums.FIRST, albums.CONTROL] and not peer.mutations
        return dict(rounds=scans, rows=final, directoryIds=directories, fileIds=files,
                    substitution=method, originals=peer.originals, mutations=peer.mutations)


def verify(worker, area):
    return dict(postCreation=refresh(worker, area / 'post-creation', False),
                twoRenames=two_renames(worker, area / 'two-renames', False),
                claimedDestination=claimed_destination(worker, area / 'claimed-destination'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--control', action='store_true', help='observe the intermediate 104e1c5 worker')
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory() as name:
        area = Path(name)
        observed = (dict(postCreation=refresh(worker, area / 'post-creation', True),
                         twoRenames=two_renames(worker, area / 'two-renames', True))
                    if args.control else verify(worker, area))
        print(json.dumps(observed, indent=2))
