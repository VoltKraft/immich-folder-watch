"""Host tests for the GNOME product IME observer. No desktop or input service is started."""
from types import SimpleNamespace
import unittest

import gnome_ime as trial


class Composition(unittest.TestCase):
    def setUp(self):
        obj = 'zwp_text_input_v3#36'
        self.preedit = obj+'.preedit_string("あ", 3, 3)'
        self.commit = obj+'.commit_string("あ")'
        self.stages = self.preedit+'\n'+self.commit
        self.trace = f'{obj}.enter(wl_surface#15)\n{obj}.enable()\n{obj}.set_cursor_rectangle(10, 4, 1, 13)\n'+self.stages

    def test_requires_matching_product_input_events(self):
        observed = trial.composition(self.trace, self.stages, self.stages, '15', ['7'])
        self.assertEqual(observed['commit'], self.commit)
        for surface, keys, client, server in (
                ('15', [], self.stages, self.stages),
                ('14', ['7'], self.stages, self.stages),
                ('15', ['7'], self.stages.replace('36.commit', '37.commit'), self.stages),
                ('15', ['7'], self.stages, self.preedit),
                ('15', ['7'], self.stages, self.commit+'\n'+self.preedit)):
            with self.subTest(surface=surface, client=client, server=server), self.assertRaises(ValueError):
                trial.composition(self.trace, client, server, surface, keys)

    def test_requires_exact_original_assignment_and_mapping(self):
        peer = SimpleNamespace(uploads=[b'photo'], albums=[dict(id='test-album-1', albumName='あ')],
                               assignments=['synthetic-photo-id'])
        mapping = dict(rowId=1, file='composition.jpg', asset='synthetic-photo-id', album='あ', size=5, direction=0,
                       status=0, time='2026-01-01', accountTime='2026-01-01')
        trial.verify_transfer(peer, b'photo', mapping)
        for key, value in (('album', 'a'), ('album', 'ああ'), ('size', 4), ('accountTime', 'other')):
            with self.subTest(key=key), self.assertRaises(ValueError):
                trial.verify_transfer(peer, b'photo', dict(mapping, **{key: value}))
        peer.uploads.append(b'photo')
        with self.assertRaises(ValueError):
            trial.verify_transfer(peer, b'photo', mapping)


if __name__ == '__main__':
    unittest.main()
