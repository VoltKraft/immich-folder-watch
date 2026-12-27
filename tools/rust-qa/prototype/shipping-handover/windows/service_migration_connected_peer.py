"""Verify the old and new watchers against one isolated Immich album."""
import hashlib
from pathlib import Path
import runpy

from real_immich import inventory


MODULE = Path(__file__).resolve().parents[3] / 'windows-local/desktop-connection/service_migration_connected.py'


class ServiceAlbum:
    def __init__(self, sample):
        guest = runpy.run_path(str(MODULE))
        self.old = guest['NAME']
        self.originals = {self.old: guest['original'](sample), 'windows-camera.png': sample}

    def verify(self, api, key, checks, phase, snapshot, uploads):
        assert phase == ('service-old', 'upload', 'restart')[len(checks)]
        expected = [self.old] if phase == 'service-old' else list(self.originals)
        assets = inventory(api, key)
        ids = {a['originalFileName']: a['id'] for a in assets}
        assert len(assets) == len(expected) and set(ids) == set(expected)
        assert len(uploads) == len(expected)
        assert [u['id'] for u in uploads] == [ids[n] for n in expected]
        assert all(u['status'] in (200, 201) for u in uploads)
        headers = {'x-api-key': key}
        album, = api.call('GET', '/albums', headers=headers)
        assert album['albumName'] == 'Legacy Album FromService'
        page = api.call('POST', '/search/metadata', {'albumIds': [album['id']], 'page': 1}, headers)['assets']
        assert not page.get('nextPage') and sorted(a['id'] for a in page['items']) == sorted(ids.values())
        digests = {}
        for name in expected:
            data = api.call('GET', '/assets/' + ids[name] + '/original', headers=headers, raw=True)
            assert data == self.originals[name]
            digests[name] = hashlib.sha256(data).hexdigest()
        name = expected[-1]
        assert snapshot['filename'] == name and snapshot['assetId'] == ids[name] and snapshot['fileId']
        assert snapshot['sha256'] == digests[name]
        if phase != 'service-old':
            old = checks['service-old']
            assert old['remote']['assetIds'][self.old] == ids[self.old] and old['remote']['albumId'] == album['id']
            assert snapshot['clock'] and snapshot['configRevision'] and snapshot['serviceFileId'] == old['local']['fileId']
        remote = dict(assetIds=ids, albumId=album['id'], albumName=album['albumName'], sha256=digests)
        if phase == 'restart':
            assert checks['upload']['local'] == snapshot and checks['upload']['remote'] == remote
        return remote
