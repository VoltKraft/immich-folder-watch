"""Exercise two real Immich albums which share their destination on NTFS."""
import hashlib
from pathlib import Path

LITERAL = r'Family\2026'
FLAT = 'Family_2026'
OTHER = 'Independent'
RESTORED = 'Second family'
FIRST = FLAT + '/photo.png'
ROOT = 'root.png'
HEALTHY = OTHER + '/other.png'
SECOND = RESTORED + '/photo.png'
TITLES = {FIRST: LITERAL, ROOT: '', HEALTHY: OTHER, SECOND: RESTORED}

# Phase, new transfers, files eligible for a full scan, errors, expected local rows.
PHASES = (
    ('seed', 1, 1, 0, (FIRST,)),
    ('oldConflict', 0, 0, 1, (FIRST,)),
    ('collision', 2, 2, 1, (FIRST, ROOT, HEALTHY)),
    ('collisionRestart', 0, 2, 1, (FIRST, ROOT, HEALTHY)),
    ('restored', 1, 4, 0, (FIRST, ROOT, HEALTHY, SECOND)),
    ('restart', 0, 4, 0, (FIRST, ROOT, HEALTHY, SECOND)),
)


class SeparatorAlbums:
    phases = tuple(p[0] for p in PHASES)

    def __init__(self, api, key, out, publish):
        self.api, self.key, self.out, self.publish = api, key, out, publish
        self.headers = {'x-api-key': key}
        self.titles = {}
        self.seeds = {}
        self.add(FIRST, LITERAL)

    def add(self, local, title):
        album = self.api.call('POST', '/albums', {'albumName': title}, self.headers)['id'] if title else None
        if album:
            self.titles[album] = title
        # Give both colliding albums an original named photo.png with independent bytes.
        directory = self.out / ('seed-' + str(len(self.seeds)))
        directory.mkdir()
        path = directory / Path(local).name
        asset = self.publish(self.api, self.key, path, album)
        self.seeds[local] = (asset, album, path)

    def check(self, phase, snap, uploads, requests):
        expected = PHASES[self.phases.index(phase)][4]
        assert set(snap['files']) == set(expected)
        assert not uploads and not [(m, p) for m, p, _ in requests
                                    if m != 'GET' and (m, p) != ('POST', '/api/search/metadata')]
        originals = sorted(p for m, p, status in requests if m == 'GET' and status == 200 and p.endswith('/original'))
        assert originals == sorted('/api/assets/' + self.seeds[n][0] + '/original' for n in expected), (phase, originals)
        albums = {a['id']: a['albumName'] for a in self.api.call('GET', '/albums', headers=self.headers)}
        assert albums == self.titles, (phase, albums)
        hashes, assets = {}, {}
        for local, (asset, album, path) in self.seeds.items():
            selection = {'albumIds': [album]} if album else {'isNotInAlbum': True}
            page = self.api.call('POST', '/search/metadata', {'page': 1, **selection}, self.headers)['assets']
            row, = page['items']
            assert not page.get('nextPage') and (row['id'], row['originalFileName']) == (asset, path.name)
            body = self.api.call('GET', '/assets/' + asset + '/original', headers=self.headers, raw=True)
            assert body == path.read_bytes()
            hashes[local], assets[local] = hashlib.sha256(body).hexdigest(), asset
            if local in expected:
                assert (snap['files'][local]['assetId'], snap['files'][local]['sha256']) == (asset, hashes[local])
        assert len(set(hashes.values())) == len(set(assets.values())) == len(assets)
        if phase == 'seed':
            self.add(SECOND, FLAT)
        elif phase == 'oldConflict':
            self.add(ROOT, None)
            self.add(HEALTHY, OTHER)
        elif phase == 'collisionRestart':
            other_id = self.seeds[SECOND][1]
            self.api.call('PATCH', '/albums/' + other_id, {'albumName': RESTORED}, self.headers)
            self.titles[other_id] = RESTORED
        return dict(albumTitles=albums, originalIds=assets, originalHashes=hashes, downloaded=originals)
