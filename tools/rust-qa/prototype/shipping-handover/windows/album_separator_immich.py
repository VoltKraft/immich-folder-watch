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
# The ordinary desktop probes permissions with invalid input. Immich 3.4.2
# rejects each probe without changing an asset, album or membership.
PROBES = {('POST', '/api/assets', 400), ('POST', '/api/albums', 400), ('DELETE', '/api/assets', 400),
          ('PATCH', '/api/albums/not-a-valid-id', 400), ('DELETE', '/api/albums/not-a-valid-id', 400),
          ('PUT', '/api/albums/not-a-valid-id/assets', 400), ('DELETE', '/api/albums/not-a-valid-id/assets', 400)}

# Phase, new transfers, files eligible for a full scan, errors, expected local rows.
PHASES = (
    ('fresh', 1, 1, 0, (FIRST,)),
    ('freshRestart', 0, 1, 0, (FIRST,)),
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
        self.old_alias = None
        self.add(FIRST, LITERAL)

    def add(self, local, title, album=None):
        if title and album is None:
            album = self.api.call('POST', '/albums', {'albumName': title}, self.headers)['id']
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
        writes = [r for r in requests if r[0] != 'GET' and tuple(r[:2]) != ('POST', '/api/search/metadata')
                  and tuple(r) not in PROBES]
        originals = sorted(p for m, p, status in requests if m == 'GET' and status == 200 and p.endswith('/original'))
        fresh = phase in ('fresh', 'freshRestart')
        downloaded = list(expected) if fresh else [FIRST, *expected]
        assert originals == sorted('/api/assets/' + self.seeds[n][0] + '/original' for n in downloaded), (phase, originals)
        albums = {a['id']: a['albumName'] for a in self.api.call('GET', '/albums', headers=self.headers)}
        if phase in ('seed', 'oldConflict') and writes and self.old_alias is None:
            alias, = set(albums).difference(self.titles)
            assert albums[alias] == FLAT
            page = self.api.call('POST', '/search/metadata', {'page': 1, 'albumIds': [alias]}, self.headers)['assets']
            assert not page.get('nextPage') and page['items'] == []
            self.old_alias = {'id': alias, 'title': FLAT, 'membersAtCreation': []}
            self.titles[alias] = FLAT
        assert not uploads and writes == ([['POST', '/api/albums', 201]] if self.old_alias else []), (phase, writes)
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
        if phase == 'oldConflict':
            assert self.old_alias, 'The previous Windows worker did not create its spurious underscore album'
            self.add(SECOND, FLAT, self.old_alias['id'])
            self.add(ROOT, None)
            self.add(HEALTHY, OTHER)
        elif phase == 'collisionRestart':
            other_id = self.seeds[SECOND][1]
            self.api.call('PATCH', '/albums/' + other_id, {'albumName': RESTORED}, self.headers)
            self.titles[other_id] = RESTORED
        return dict(albumTitles=albums, originalIds=assets, originalHashes=hashes, downloaded=originals,
                    successfulWrites=list(writes), aliasCreatedByPreviousWorker=self.old_alias)
