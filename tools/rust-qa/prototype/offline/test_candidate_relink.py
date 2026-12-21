"""Small controls for native host relinking, without a compiler or package downloads."""
from pathlib import Path
import tempfile
import unittest

import candidate_relink as candidate


class CandidateRelink(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.xml = Path(work.name) / 'blur.xml'
        self.data = b'SPDX-License-Identifier: LGPL-2.1-or-later\n' + b'  </interface>\n' * 2
        self.key = ('example', '1')
        self.original = {self.key: dict(name='example', version='1', checksum='abc', dependencies=['other'],
                                        source='registry+https://github.com/rust-lang/crates.io-index'),
                         ('other', '2'): dict(name='other', version='2')}

    def test_patch_only_first_interface(self):
        self.xml.write_bytes(self.data)
        candidate.patch_protocol(self.xml, b'trial', self.data)
        self.assertEqual(self.xml.read_bytes().splitlines()[1:],
                         [b'      <request name="trial"/>', b'  </interface>', b'  </interface>'])

    def test_refuse_different_or_already_changed_source(self):
        for data in [self.data + b'different', self.data.split(b'\n', 1)[1], self.data + b'trial',
                     self.data + b'  </interface>']:
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.xml.write_bytes(data)
                candidate.patch_protocol(self.xml, b'trial', self.data if b'different' in data else data)
            self.assertEqual(self.xml.read_bytes(), data)

    def test_only_selected_checksum_and_source_can_change(self):
        key, checksum, expected = candidate.replacement(self.original, 'example')
        self.assertEqual((key, checksum), (self.key, 'abc'))
        self.assertEqual(expected, {self.key: dict(name='example', version='1', dependencies=['other']),
                                    ('other', '2'): dict(name='other', version='2')})
        self.assertIn('source', self.original[key])
        self.assertIn('checksum', self.original[key])

    def test_refuse_unreviewed_origin_or_version_ambiguity(self):
        self.original[self.key]['source'] = 'another registry'
        with self.assertRaisesRegex(ValueError, 'registry dependency'):
            candidate.replacement(self.original, 'example')
        self.original['example', '2'] = {}
        with self.assertRaises(ValueError):
            candidate.replacement(self.original, 'example')


if __name__ == '__main__':
    unittest.main()
