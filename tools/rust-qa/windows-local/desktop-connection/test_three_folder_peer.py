import hashlib
import json
import unittest
from unittest.mock import Mock

from three_folder_peer import ALBUMS, LOGIN_PHOTO, original, verify_login


class LoginPeerTests(unittest.TestCase):
    def setUp(self):
        names = ('all-initial.png', 'all-paused.png', 'mirror-initial.png', 'mirror-paused.png', 'new-live.png')
        self.library = {name: str(index) for index, name in enumerate(names, 1)}
        self.members = {album: {n: i for n, i in self.library.items() if n.startswith(role+'-')}
                        for role, album in ALBUMS.items()}
        self.bytes = {asset: original(n) for n, asset in self.library.items()}
        self.server = Mock()
        self.server.albums = dict(ALBUMS)
        self.server.inventory.side_effect = lambda album=None: self.library if album is None else self.members[album]

        def get(method, path, **kwargs):
            self.assertEqual(method, 'GET')
            if path == '/albums':
                return [dict(albumName=name, id=name) for name in ALBUMS.values()]
            return self.bytes[path.split('/')[2]]

        self.server.api.call.side_effect = get
        self.clock = '2026-12-07T08:01:02.1234567+00:00'
        self.restart = dict(remote=dict(library=self.library.copy(), albums={k: v.copy() for k,v in self.members.items()}),
                            local=dict(clock=self.clock, files={n: dict(fileId=i) for i,n in enumerate(names, 10)}),
                            uploadCount=3, downloadCount=2)
        self.uploads, self.downloads = [{}, {}, {}], [{}, {}]
        self.requests = [['GET', '/api/albums', 200], ['POST', '/api/search/metadata', 201]]
        self.online = dict(check='login-online', history=dict(ids=self.library.copy(), clock=self.clock))

    def verify(self, message):
        return verify_login(self.server, self.restart, message, self.uploads, self.downloads,
                            self.requests, 1, message['check'] == 'login-upload')

    def new_photo(self):
        data = original(LOGIN_PHOTO)
        self.library[LOGIN_PHOTO] = '6'
        self.members[ALBUMS['all']][LOGIN_PHOTO] = '6'
        self.bytes['6'] = data
        sha = hashlib.sha256(data).hexdigest()
        self.uploads.append(dict(name=LOGIN_PHOTO, id='6', sha256=sha))
        return dict(check='login-upload', history=dict(ids=self.library.copy(), clock='2026-12-07T08:01:02.1234568+00:00'),
                    photo=dict(name=LOGIN_PHOTO, fileId=99, sha256=sha))

    def test_existing_five_and_a_sixth_original(self):
        before = self.verify(self.online)
        self.assertEqual(before['uploadCount'], 3)
        self.assertNotIn('photo', before)
        message = self.new_photo()
        message['photo']['fileId'] = 2**53 + 1
        after = json.loads(json.dumps(self.verify(message)))
        self.assertEqual(after['uploadCount'], 4)
        self.assertEqual(after['photo'], message['photo'])

    def test_requires_an_inventory_in_the_new_session(self):
        self.requests[-1] = ['POST', '/api/search/metadata', 403]
        with self.assertRaises(AssertionError):
            self.verify(self.online)

    def test_requires_original_bytes_and_all_memberships(self):
        message = self.new_photo()
        self.members[ALBUMS['all']].pop(LOGIN_PHOTO)
        with self.assertRaises(AssertionError):
            self.verify(message)
        self.members[ALBUMS['all']][LOGIN_PHOTO] = '6'
        self.bytes['1'] = b'changed original'
        with self.assertRaises(AssertionError):
            self.verify(message)

    def test_rejects_an_old_clock_reused_id_or_repeat_upload(self):
        message = self.new_photo()
        newer = message['history']['clock']
        message['history']['clock'] = self.clock
        with self.assertRaises(AssertionError):
            self.verify(message)
        message['history']['clock'] = newer
        self.uploads[-1]['id'] = '2'
        with self.assertRaises(AssertionError):
            self.verify(message)
        self.uploads[-1]['id'] = '6'
        self.uploads.append(self.uploads[-1])
        with self.assertRaises(AssertionError):
            self.verify(message)


if __name__ == '__main__':
    unittest.main()
