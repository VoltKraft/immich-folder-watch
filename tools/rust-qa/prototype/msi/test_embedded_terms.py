"""Synthetic controls for the 0caf8165 embedded text review."""
import struct
import unittest
from unittest.mock import patch

import embedded_terms as review


class EmbeddedTerms(unittest.TestCase):
    def test_windows_and_font_encodings_at_odd_offsets(self):
        for encoding in ('utf-8', 'utf-16-le', 'utf-16-be'):
            with self.subTest(encoding=encoding):
                image = b'!' + '© 2026 LiCeNsE'.encode(encoding) + b'!'
                hits = review.markers(image, {})
                self.assertEqual([(h['term'], h['offset']) for h in hits if h['encoding'] == encoding],
                                 [('© 2', 1), ('license', 1 + len('© 2026 '.encode(encoding)))])
                self.assertTrue(all(h['component'] is None for h in hits))

    def test_overlapping_patterns_are_observations(self):
        image = 'Copyright'.encode('utf-16-be') + b'\0'
        hits = review.markers(image, {'font': dict(offset=0, size=len(image) - 1)})
        self.assertEqual(hits, [
            dict(term='copyright', encoding='utf-16-be', offset=0, component='font'),
            dict(term='copyright', encoding='utf-16-le', offset=1, component=None),
        ])
        self.assertEqual(review.markers(b'no matches', {}), [])

    def test_reject_wrong_offset_size_hash_or_repeated_slice(self):
        sha = review.digest(b'abc')
        for image, offset, size, expected in (
                (b'abc', 1, 3, sha), (b'abc', 0, 4, sha), (b'abc', 0, 3, '0' * 64),
                (b'abcabc', 3, 3, sha), (b'ababa', 0, 3, review.digest(b'aba'))):
            with self.subTest(image=image, offset=offset, size=size), self.assertRaises(ValueError):
                review.component(image, offset, size, expected)

    def test_cff_and_name_hits_are_distinct(self):
        data = (struct.pack('>4xH6x', 2) + struct.pack('>4sIII', b'CFF ', 0, 44, 4)
                + struct.pack('>4sIII', b'name', 0, 48, 7) + b'agPlLicense')
        row = dict(offset=3, size=len(data), tables=review.font_tables(data, 3))
        hits = review.markers(b'!!!' + data, {'font': row})
        self.assertEqual([(h['offset'], h['table']) for h in hits], [(47, 'CFF '), (51, 'name')])
        with self.assertRaises(ValueError):
            review.font_tables(data[:-1], 3)

    def test_font_observation_needs_matching_name_records(self):
        data = b'font\0\0'
        package = dict(name='a.ttf', SPDXID='SPDXRef-Font-a', versionInfo='v1', copyrightText='Creator',
                       licenseDeclared='OFL-1.1', licenseConcluded='OFL-1.1',
                       checksums=[dict(algorithm='SHA256', checksumValue=review.digest(data))])
        names = {'0': ['Creator'], '5': ['v1'], '13': ['licensed under the SIL Open Font License, Version 1.1.'],
                 '14': ['http://scripts.sil.org/OFL']}
        with patch.object(review, 'FONTS', {'a.ttf': (len(data), {'x64': 1})}), \
                patch.object(review, 'font_names', return_value=names):
            result = review.fonts(b'!' + data, 'x64', [package])
            self.assertEqual(result['a.ttf']['observed'], ['OFL-1.1'])
            for key in names:
                with self.subTest(key=key), patch.dict(names, {key: ['changed']}), self.assertRaises(ValueError):
                    review.fonts(b'!' + data, 'x64', [package])

    def test_dictionary_word_does_not_decide_a_license(self):
        data = b'copyright' + bytes(122784 - 9)
        sha = review.digest(data)
        package = dict(name='brotli-decompressor', versionInfo='6.4.2', SPDXID='SPDXRef-test',
                       sourceInfo='RFC 7932 dictionary, SHA-256 ' + sha)
        with patch.object(review, 'DICTIONARY', sha), patch.object(review, 'OFFSETS', {'x64': 0}):
            regions = review.dictionary(data, 'x64', [package])
            self.assertNotIn('observed', regions['RFC 7932 dictionary'])
            self.assertEqual(review.markers(data, regions), [
                dict(term='copyright', encoding='utf-8', offset=0, component='RFC 7932 dictionary')])
            package['sourceInfo'] = 'another dictionary'
            with self.assertRaises(ValueError):
                review.dictionary(data, 'x64', [package])

    def test_installer_and_inventory_must_both_match(self):
        name = review.WORKER
        image = b'worker'
        sha = review.digest(image)
        item = dict(directory='app', size=len(image), sha256=sha)
        checksum = dict(algorithm='SHA256', checksumValue=sha)
        installer = dict(files=[dict(fileName='./app/' + name, SPDXID='SPDXRef-worker', checksums=[checksum])])
        inventory = dict(installed={name: item})
        with patch.object(review, 'dictionary', return_value={}):
            result = review.inspect_image(image, name, 'x64', inventory, installer, [])
            self.assertEqual(result, dict(installerId='SPDXRef-worker', sha256=sha, components={}, hits=[]))
            for row, key in ((item, 'size'), (item, 'sha256'), (checksum, 'checksumValue')):
                with self.subTest(key=key), patch.dict(row, {key: None}), self.assertRaises(ValueError):
                    review.inspect_image(image, name, 'x64', inventory, installer, [])


if __name__ == '__main__':
    unittest.main()
