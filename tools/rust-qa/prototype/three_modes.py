"""Compare the three folder modes in one native desktop profile against disposable Immich."""
import hashlib

from gnome_named_mirror import publish
from immich_server import png


ALBUMS = {'all': 'QA All', 'new': 'QA New', 'mirror': 'QA Mirror'}
PHOTOS = ('all-initial.png', 'all-paused.png', 'new-initial.png', 'new-paused.png',
          'new-live.png', 'mirror-initial.png', 'mirror-paused.png')
LOGIN_PHOTO = 'all-after-login.png'
PHASES = ('initial', 'stopped', 'paused', 'resumed', 'live', 'restart')


def original(name):
    if name not in (*PHOTOS, LOGIN_PHOTO):
        raise ValueError(name)
    return png(hashlib.shake_256(name.encode('ascii')).digest(300))


class Scenario:
    def __init__(self, api, token, key, work):
        self.api = api
        self.token = token
        self.access = {'x-api-key': key}
        self.work = work
        self.albums = {}
        self.ids = {}

    def prepare(self):
        for role, name in ALBUMS.items():
            album = self.api.call('POST', '/albums', {'albumName': name},
                                  {'Authorization': 'Bearer ' + self.token})
            self.albums[role] = album['id']
        self._publish('mirror-initial.png')

    def _publish(self, name):
        path = self.work / name
        with path.open('xb') as stream:
            stream.write(original(name))
        self.ids[name] = publish(self.api, self.token, self.albums['mirror'], path)
        return self.ids[name]

    def publish_paused(self):
        return self._publish('mirror-paused.png')

    def inventory(self, album=None):
        query = {'page': 1, 'size': 100}
        if album:
            query['albumIds'] = [album]
        result = self.api.call('POST', '/search/metadata', query, self.access)['assets']
        assert result.get('nextPage') is None, result.get('nextPage')
        items = {a['originalFileName']: a['id'] for a in result['items']}
        assert len(items) == len(result['items']), 'Duplicate filenames in the isolated account.'
        return items

    def verify(self, phase, snapshot):
        stage = PHASES.index(phase)
        mapped = {'all-initial.png', 'mirror-initial.png'}
        local = mapped | {'new-initial.png'}
        remote = set(mapped)
        if stage >= PHASES.index('paused'):
            local.update(('all-paused.png', 'new-paused.png'))
            remote.add('mirror-paused.png')
        if stage >= PHASES.index('resumed'):
            mapped.update(('all-paused.png', 'mirror-paused.png'))
            remote.add('all-paused.png')
            local.add('mirror-paused.png')
        if stage >= PHASES.index('live'):
            mapped.add('new-live.png')
            remote.add('new-live.png')
            local.add('new-live.png')

        assert set(snapshot['rows']) == mapped, (phase, mapped, snapshot['rows'])
        assert set(snapshot['files']) == local, (phase, local, snapshot['files'])
        for name, file in snapshot['files'].items():
            assert file['sha256'] == hashlib.sha256(original(name)).hexdigest(), (phase, name)
        library = self.inventory()
        assert set(library) == remote and len(set(library.values())) == len(remote), (phase, library)
        for name, asset in library.items():
            assert self.ids.setdefault(name, asset) == asset, (phase, name, asset)
            body = self.api.call('GET', '/assets/' + asset + '/original', headers=self.access, raw=True)
            assert body == original(name), (phase, name, asset)
            if name in mapped:
                row = snapshot['rows'][name]
                assert row['assetId'] == asset and row['sha256'] == snapshot['files'][name]['sha256'], (phase, name, row)
        listed = self.api.call('GET', '/albums', headers=self.access)
        albums = {album['albumName']: album['id'] for album in listed}
        assert len(listed) == len(ALBUMS), (phase, listed)
        assert albums == {ALBUMS[role]: album for role, album in self.albums.items()}, (phase, albums)
        memberships = {}
        for role, album in self.albums.items():
            members = self.inventory(album)
            assert members == {n: a for n, a in library.items() if n.startswith(role + '-')}, (phase, role, members)
            memberships[ALBUMS[role]] = members
        return dict(phase=phase, library=library, albums=memberships,
                    originals={n: hashlib.sha256(original(n)).hexdigest() for n in library})
