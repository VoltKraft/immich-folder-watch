"""Portable controls for the editor license comparison."""
import unittest

import editor_obligations as editor


def row(terms, **other):
    return dict(source=dict(terms=terms, **other))


class EditorObligationsTests(unittest.TestCase):
    def test_wrapping_palette_lookup_uses_selected_salt(self):
        salts = bytes([2, 1, 5, 9, 15])
        indices = [editor.lookup(n, salts) for n in ('red', 'transparent', 'mediumvioletred')]
        self.assertEqual(indices, [3, 4, 3])

    def test_adjacent_editor_bytes_in_arbitrary_input_order(self):
        first = (0, 3, editor.digest(b'abc'))
        second = (3, 2, editor.digest(b'de'))
        editor.readback(b'abcde', [second, first])
        for bad in ((-1, 1, editor.digest(b'e')), (2, 2, editor.digest(b'cd')),
                    (3, 3, second[2]), (3, 0, editor.digest(b'')), (3, 2, first[2])):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'editor range'):
                editor.readback(b'abcde', [first, bad])

    def test_known_source_only_terms_are_scoped_to_exact_package(self):
        terms = 'MIT AND CC-BY-4.0'
        confirmed = {'MIT', 'AGPL-3.0-only'}
        name = 'bitflags v2.13.2'
        self.assertEqual(editor.bound({name: row(terms)}, confirmed), {'MIT': [name]})
        with self.assertRaisesRegex(ValueError, 'Additional editor grant'):
            editor.bound({'other': row(terms)}, confirmed)
        with self.assertRaisesRegex(ValueError, 'separate source'):
            editor.bound({name: row(terms + ' AND ISC')}, confirmed)

    def test_mapped_data_stays_separate_and_unexpected_terms_stop_review(self):
        known = {'AGPL-3.0-only', 'MIT', 'Apache-2.0'}
        catalog = {editor.PXFM: row('Zlib'), 'other': row('MIT AND Apache-2.0')}
        self.assertEqual(editor.bound(catalog, known), {'MIT AND Apache-2.0': ['other']})
        for new in (row('MIT OR Apache-2.0'), row('MIT AND Zlib'), row('MIT', projectAdditions='ISC')):
            with self.subTest(new=new), self.assertRaises(ValueError):
                editor.bound({'other': new}, known)
