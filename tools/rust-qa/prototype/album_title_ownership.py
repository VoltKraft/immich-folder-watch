"""Exercise directory identities across two conflicting Immich album listings."""
import argparse
from contextlib import closing
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
import download_order
import duplicate_album_titles as titles
import duplicate_names
import upload_new_stop as watch


class AlbumPeer(download_order.OrderedPeer):
    def do_GET(self):
        if self.path != '/api/albums':
            return super().do_GET()
        if self.headers.get('x-api-key') != download_order.KEY:
            return self.reply(401, {})
        peer = self.server
        listing = peer.albums.copy()
        if peer.after_create is not None:
            peer.after_create += 1
            # create_owned_album verifies the returned ID on the first read.
            # The second read is the inventory retained for the next rename.
            if peer.after_create == 2:
                listing[titles.RIGHT] = 'Holiday'
                peer.albums[titles.RIGHT] = 'Holiday 2'
                peer.after_create = None
        peer.listings.append(listing)
        return self.reply(200, [dict(id=key, albumName=title) for key, title in listing.items()])

    def do_POST(self):
        if self.path == '/api/search/metadata':
            return super().do_POST()
        if self.headers.get('x-api-key') != download_order.KEY:
            return self.reply(401, {})
        body = json.loads(self.body()) if self.path == '/api/albums' else {}
        self.server.mutations.append([self.command, self.path, body])
        if self.path != '/api/albums' or body != {'albumName': 'Owned'}:
            return self.reply(409, {})
        self.server.albums['owned-id'] = 'Owned'
        self.server.after_create = 0
        return self.reply(201, dict(id='owned-id', albumName='Owned'))

    def reject_change(self):
        self.body()
        self.server.mutations.append([self.command, self.path])
        return self.reply(409, {})

    do_PATCH = do_PUT = do_DELETE = reject_change


def leases(profile):
    uri = (profile / 'active/sync-state.db').as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        return dict(db.execute('SELECT directory_key, album_id FROM owned_albums'))


def trial(worker, area, peer):
    media, profile = area / 'mirror', area / 'profile'
    session = download_order.Session(worker, area, peer, [media], selection=('',))
    titles.initialize(peer)
    peer.albums[titles.RIGHT] = 'Other'
    peer.after_create = None
    peer.listings = []
    folder = media / 'Holiday'
    photo = folder / 'first.jpg'
    owned = media / 'Owned'
    parked = area / 'original-owned'
    with watch.monitoring(session.argv, session.env) as (proc, reports):
        def passes(predicate, count=2):
            start = len(peer.events)
            return watch.wait_report(reports, lambda r: peer.events[start:].count(('list', None)) >= count
                                     and predicate(r), timeout=35)

        passes(lambda r: not r['failed'] and r['unchanged'] == 1, count=3)
        before = titles.state(profile)
        titles.verify_files(media, peer, before[0], titles.BEFORE)
        folder_id, photo_id = folder.stat(), photo.stat()
        mark = len(peer.listings)
        owned.mkdir()
        passes(lambda r: not r['failed'] and r['unchanged'] == 1 and
               peer.albums[titles.RIGHT] == 'Holiday 2', count=3)
        after = peer.listings[mark:]
        after_create = [listing for listing in after if 'owned-id' in listing]
        assert [listing[titles.RIGHT] for listing in after_create[:3]] == ['Other', 'Holiday', 'Holiday 2'], after
        assert all(listing[titles.LEFT] == 'Holiday' for listing in after)
        assert os.path.samestat(folder_id, folder.stat()) and os.path.samestat(photo_id, photo.stat())
        assert titles.state(profile) == before and not (media / 'Holiday 2').exists()
        owned_row = leases(profile)
        assert list(owned_row.values()) == ['owned-id'], owned_row

        peer.albums[titles.RIGHT] = 'Holiday'
        passes(lambda r: r['failed'] > 0 and any('same local directory' in e for e in r['errors']))
        original_dir = owned.stat()
        owned.rename(parked)
        owned.mkdir()
        replacement = owned.stat()
        assert not os.path.samestat(original_dir, replacement)
        passes(lambda r: r['failed'] > 0)
        assert leases(profile) == owned_row
        peer.albums[titles.RIGHT] = 'Holiday 2'
        passes(lambda r: not r['failed'] and r['unchanged'] == 1)
        assert not leases(profile) and os.path.samestat(original_dir, parked.stat())
        assert os.path.samestat(replacement, owned.stat())
        owned.rmdir()
        passes(lambda r: not r['failed'] and r['unchanged'] == 1)
        assert not owned.exists() and peer.albums['owned-id'] == 'Owned'
        assert watch.stop(proc) == 0
    assert peer.mutations == [['POST', '/api/albums', {'albumName': 'Owned'}]], peer.mutations
    assert peer.originals == [titles.FIRST] and titles.state(profile) == before
    titles.verify_files(media, peer, before[0], titles.BEFORE)
    return dict(workerSha256=duplicate_names.digest(worker.read_bytes()), mutations=peer.mutations,
                postCreateLists=after_create[:3], retainedHolidayDirectory=folder_id.st_ino,
                retainedPhoto=photo_id.st_ino, mappings=before[0], lastSuccessfulSync=before[1],
                ownedBeforeReplacement=owned_row, ownedAfterReplacement=leases(profile),
                originalOwnedDirectory=original_dir.st_ino, removedReplacementDirectory=replacement.st_ino,
                finalAlbums=peer.albums, requestedOriginals=peer.originals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1', 0), AlbumPeer) as peer:
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            print(json.dumps(trial(args.worker.resolve(strict=True), Path(tmp), peer), indent=2))
        finally:
            peer.shutdown()
            thread.join()
