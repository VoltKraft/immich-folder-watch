"""Loopback Immich peer for a named mirror whose album can appear, disappear or be created."""
import io
import json

import duplicate_album_titles as albums

TITLE = 'Camera'
REMOTE_ALBUM = 'published-camera'
CREATED_ALBUM = 'new-camera'
REMOTE_ID = 'remote-camera-photo'
REMOTE_NAME = 'downloaded.jpg'
LOCAL_NAME = 'arrival.jpg'
LOCAL_BYTES = b'private original from the named mirror'
LOCAL_ID = 'uploaded-' + LOCAL_NAME
ENGLISH = ("The configured Immich album 'Camera' does not exist. Choose an existing album to download its files, "
           "or clear the album name to synchronize all albums and unassigned assets. Uploading a local file will "
           "create the configured album.")
GERMAN = ("Das Immich-Album „Camera“ wurde nicht gefunden. Wähle ein vorhandenes Album, um dessen Dateien "
          "herunterzuladen. Leere den Albumnamen, um alle Alben und Dateien ohne Album zu synchronisieren. "
          "Wenn du eine lokale Datei hochlädst, wird das Album angelegt.")


class Peer(albums.Peer):
    def reject_mutation(self):
        body = self.body()
        if ('/not-a-valid-id' in self.path or
                self.path in ('/api/assets', '/api/albums/assets') and b'"not-a-valid-id"' in body):
            self.server.probes.append([self.command, self.path])
            return self.reply(400, {})
        self.server.mutations.append([self.command, self.path])
        return self.reply(409, {})

    def do_GET(self):
        if self.path in ('/api/server/ping', '/api/server-info/ping'):
            return self.reply(200, {'res': 'pong'})
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith('/api/albums/'):
            return self.reject_mutation()
        if self.path == '/api/albums':
            draft = json.loads(self.body())
            if self.headers.get('x-api-key') != albums.download_order.KEY:
                return self.reply(401, {})
            if draft.get('albumName') != TITLE:
                return self.reply(400, {})
            if TITLE in self.server.albums.values():
                return self.reply(409, {})
            self.server.created.append(CREATED_ALBUM)
            self.server.mutations.append(['CREATE', TITLE])
            self.server.albums = {**self.server.albums, CREATED_ALBUM: TITLE}
            return self.reply(201, {'id': CREATED_ALBUM, 'albumName': TITLE})
        if self.path in ('/api/assets', '/api/search/metadata'):
            data = self.body()
            if self.path == '/api/assets' and b'assetData' not in data:
                return self.reply(400, {})
            if self.path == '/api/search/metadata' and 'albumIds' not in json.loads(data):
                return self.reply(200, {'assets': {'items': [], 'nextPage': None}})
            original = self.rfile
            try:
                self.rfile = io.BytesIO(data)
                return super().do_POST()
            finally:
                self.rfile = original
        return super().do_POST()

    def do_PUT(self):
        if self.path in ('/api/albums/assets', '/api/albums/not-a-valid-id/assets'):
            return self.reject_mutation()
        return super().do_PUT()

    do_DELETE = do_PATCH = reject_mutation


def initialize(peer):
    albums.initialize(peer)
    peer.albums = {'existing': 'Already present'}
    peer.assets = {}
    peer.created = []
    peer.probes = []
    peer.allowed_uploads = {LOCAL_NAME: (LOCAL_BYTES, CREATED_ALBUM)}


def publish(peer):
    peer.assets = {**peer.assets, REMOTE_ID: albums.photo(REMOTE_ALBUM, REMOTE_NAME, REMOTE_ID)}
    peer.albums = {**peer.albums, REMOTE_ALBUM: TITLE}


def hide(peer):
    peer.albums = {key: title for key, title in peer.albums.items() if key != REMOTE_ALBUM}
