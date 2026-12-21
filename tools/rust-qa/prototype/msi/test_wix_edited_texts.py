"""Inert controls for preparing the edited WiX sources."""
import unittest

import wix_edited_texts as trial


class EditedTexts(unittest.TestCase):
    def setUp(self):
        self.raw = b'// copyright\n// from Example.h\nint x; // omit me\n'
        self.edited = b'// copyright\n// from Example.h\nint x;\n'
        self.specs = {'source.cs': ('Example.h', 3, 3, 1, trial.sha(self.raw), trial.sha(self.edited))}
        self.files = {'source.cs': self.raw, 'LICENSE.TXT': b'terms', 'notices/SimpleJson.txt': b'credit'}

    def test_preserves_unrelated_files_and_documents_omissions(self):
        files, record = trial.edit(self.files, self.specs)
        self.assertEqual(files, self.files | {'source.cs': self.edited})
        self.assertEqual(self.files['source.cs'], self.raw)
        self.assertEqual(record['source.cs']['removedCommentLines'], [3])
        self.assertEqual(record['source.cs']['originalSha256'], trial.sha(self.raw))
        self.assertEqual(record['source.cs']['editedSha256'], trial.sha(self.edited))

    def test_copy_in_adaptation_is_not_silently_ignored(self):
        with self.assertRaisesRegex(ValueError, 'Repeated omitted comment'):
            trial.edit(self.files | {'adapted/extra.cs': b'int y; //  omit me  \r\n'}, self.specs)

    def test_upstream_change_stops_edit(self):
        with self.assertRaisesRegex(ValueError, 'Different WiX source'):
            trial.edit(self.files | {'source.cs': self.raw + b'\n'}, self.specs)
