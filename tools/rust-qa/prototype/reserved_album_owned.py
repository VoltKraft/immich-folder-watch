"""Verify that replacing a directory after a partial album refresh revokes its ownership."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duplicate_album_titles as albums
from album_title_ownership import leases
from reserved_album import RESERVED
from reserved_album_retry import identity, watching

OWNED = 'owned-id'
MEMBER = 'photo-in-owned'


class OwnedPeer(albums.Peer):
    def do_POST(self):
        if self.path != '/api/albums':
            return super().do_POST()
        body = json.loads(self.body())
        self.server.mutations.append(['POST', self.path, body])
        if self.headers.get('x-api-key') != albums.download_order.KEY or body != {'albumName': 'Owned'}:
            return self.reply(409, {})
        self.server.albums = {**self.server.albums, OWNED: 'Owned'}
        self.server.after_create = []
        return self.reply(201, {'id': OWNED, 'albumName': 'Owned'})

    def do_GET(self):
        peer = self.server
        if self.path == '/api/albums':
            listings = getattr(peer, 'after_create', None)
            if listings is not None and len(listings) < 2:
                # The first GET verifies the ID returned by POST. Change the
                # independent album only on the following post-mutation refresh.
                if listings:
                    peer.albums = {**peer.albums, albums.LEFT: RESERVED}
                listings.append(peer.albums.copy())
            gate = getattr(peer, 'inventory_gate', None)
            if gate:
                entered, release = gate
                entered.set()
                if not release.wait(25):
                    return self.reply(503, {})
        return super().do_GET()

    def do_DELETE(self):
        if self.path != '/api/albums/' + OWNED:
            return super().do_DELETE()
        self.body()
        self.server.mutations.append(['DELETE', self.path])
        if self.headers.get('x-api-key') != albums.download_order.KEY:
            return self.reply(401, {})
        self.server.albums.pop(OWNED, None)
        for asset in self.server.assets.values():
            if asset['album'] == OWNED:
                asset['album'] = None
        return self.reply(204, b'')


@contextmanager
def inventory_held(peer):
    entered, release = threading.Event(), threading.Event()
    peer.inventory_gate = entered, release
    try:
        assert entered.wait(15), 'The Windows or Linux worker did not request the next album listing'
        yield
    finally:
        peer.inventory_gate = None
        release.set()


def verify(worker, area, control=False):
    home = area / 'owned-replacement'
    with watching(worker, home, OwnedPeer) as (media, profile, peer, baseline, rounds):
        owned, parked = media / 'Owned', home / 'original-owned'
        owned.mkdir()
        original = identity(owned)
        rounds()
        before_swap = rounds()
        assert before_swap['failed'] and [listing[albums.LEFT] for listing in peer.after_create] == ['Holiday', RESERVED]
        assert all(listing[OWNED] == 'Owned' for listing in peer.after_create)
        granted = leases(profile)
        assert list(granted.values()) == [OWNED] and albums.state(profile)[0] == baseline

        with inventory_held(peer):
            owned.rename(parked)
            owned.mkdir()
            replacement = identity(owned)
            assert identity(parked) == original and replacement != original
        incomplete = [rounds(), rounds()]
        assert all(r['failed'] for r in incomplete) and not list(owned.iterdir())
        assert leases(profile) == granted
        peer.albums = {**peer.albums, albums.LEFT: 'Holiday'}
        rounds()
        rounds()
        after_repair = leases(profile)
        assert identity(owned) == replacement and identity(parked) == original
        with inventory_held(peer):
            owned.rmdir()
            # The next listing sees a missing local directory and an album
            # member. The original owner remains parked outside the mirror.
            peer.assets = {**peer.assets, MEMBER: albums.photo(OWNED, 'survivor.jpg', MEMBER)}
        rounds()
        rounds()
        rows, _ = albums.state(profile)
        attempted_delete = ['DELETE', '/api/albums/' + OWNED] in peer.mutations
        observation = dict(firstTwoListings=peer.after_create, partialScans=incomplete,
                           originalDirectory=original, replacementDirectory=replacement, granted=granted,
                           leaseAfterTitleRepair=after_repair, finalLeases=leases(profile),
                           mutations=peer.mutations, albumStillPresent=peer.albums.get(OWNED) == 'Owned',
                           remainingMembership=peer.assets[MEMBER]['album'], rows=rows)
        assert identity(parked) == original and not list(parked.iterdir())
        if control:
            assert after_repair == granted and attempted_delete and peer.assets[MEMBER]['album'] is None, observation
        else:
            assert not after_repair and not leases(profile), observation
            assert peer.mutations == [['POST', '/api/albums', {'albumName': 'Owned'}]], observation
            assert peer.albums[OWNED] == 'Owned' and peer.assets[MEMBER]['album'] == OWNED, observation
            albums.verify_files(media, peer, rows, {**albums.BEFORE, 'Owned/survivor.jpg': MEMBER})
            assert rows['Holiday/first.jpg'] == baseline['Holiday/first.jpg']
        return observation


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--control', action='store_true', help='observe the stale ownership in the development build')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as name:
        print(json.dumps(verify(args.worker.resolve(strict=True), Path(name), args.control), indent=2))
