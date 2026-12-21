"""Private project scope controls on inert synthetic files."""
from pathlib import Path
import tempfile
import unittest

import candidate_terms as terms


class CandidateTerms(unittest.TestCase):
    def setUp(self):
        self.original = {'LICENSE.TXT': b'license', 'lib.dll': b'library', 'data.cub': b'database'}
        self.terms = 'tools/rust-qa/prototype/msi/WiX-6.0.2-LICENSE.txt'
        self.workflow = '.github/workflows/rust-candidate-windows.yaml'
        self.rows = [(self.terms, b'license'),
                     (self.workflow, (terms.wix.WIX_SOURCE + terms.wix.WIX_REVISION).encode())]

    def test_inventory_preserves_nontext_and_rejects_renamed_inputs(self):
        inventory = terms.compare(self.rows + [('image', b'\0')], self.original)
        self.assertEqual(inventory['checkedMergeAndValidationFiles'], 2)
        self.assertEqual(list(inventory['nulContainingFiles']), ['image'])
        for value in (b'MZexample', b'library', b'database'):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'binary'):
                terms.compare(self.rows + [('unrelated.txt', value)], self.original)

    def test_wrong_terms_missing_reference_and_duplicate_paths(self):
        for rows in [self.rows[:1], self.rows + self.rows, [(self.workflow, b'other'), self.rows[0]],
                     [(self.terms, b'changed'), self.rows[1]]]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                terms.compare(rows, self.original)

    def test_microsoft_archive_must_match_before_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / 'source.tar.gz'
            archive.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'windows-rs archive'):
                terms.microsoft({}, Path(tmp), archive)
