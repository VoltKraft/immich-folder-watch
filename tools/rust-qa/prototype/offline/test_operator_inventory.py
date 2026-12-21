"""Test the private worksheet with synthetic listings only."""
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import unittest

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import operator_inventory as inventory


class OperatorInventory(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.item = (('10', 'a' * 40, 'report', 1, 'sha256:' + 'b' * 64, 'created'), 'expiry', False)
        self.inputs = (('11', 'c' * 40, 'sources', 4, 'sha256:' + 'd' * 64, 'created'), 'expiry', False)
        self.row = dict(report_id='7', source_id='8', run='10', driver='a' * 40, report_sha256='b' * 64,
                        source_run='11', revision='c' * 40, source_sha256='d' * 64, package_id='9',
                        package_bytes='10', package_sha256='e' * 64, package_logged='logged', role='control')
        self.items = {'7': self.item, '8': self.inputs}

    def test_snapshot_covers_all_run_names_and_bytes(self):
        page = self.root / '10.tsv'
        page.write_bytes(b'0\t0\n')
        pin = sha256(b'10.tsv\n0\t0\n').hexdigest()
        self.assertEqual(inventory.numbered(self.root, pin), [page])
        (self.root / '11.tsv').write_bytes(page.read_bytes())
        with self.assertRaisesRegex(ValueError, 'snapshot'):
            inventory.numbered(self.root, pin)

    def test_wrong_run_or_partial_response(self):
        page = self.root / '10.tsv'
        data = '7\treport\t1\tsha256:' + 'a' * 64 + '\t2026-12-20T00:00:00Z\t2026-12-21T00:00:00Z\tfalse\t'
        data += 'c' * 40 + '\t11\trewrite/rust\t1152889808\t1152889808\n'
        for counts in ('2\t1', '1\t1'):
            page.write_text(counts + '\n' + data)
            with self.assertRaises(ValueError):
                inventory.single_runs([page], {})

    def test_repeated_id_retains_original_source(self):
        origin = {'7': 'baseline', '8': 'by-run'}
        inventory.merge(self.items, {'7': self.item, '9': self.inputs}, origin, 'other')
        self.assertEqual(origin, {'7': 'baseline', '8': 'by-run', '9': 'other'})
        for change in [self.inputs, (self.item[0], 'later', False), (self.item[0], 'expiry', True)]:
            with self.assertRaisesRegex(ValueError, 'Conflicting'):
                inventory.merge(self.items, {'7': change}, origin, 'other')

    def test_log_only_does_not_invent_api_dates_or_use_driver_as_source(self):
        row = inventory.logged(self.row, self.items)
        fields = inventory.render({'9': row}).decode().splitlines()[1].split('\t')
        self.assertEqual(len(fields), len(inventory.COLUMNS))
        self.assertEqual(fields[2], 'a' * 40)
        self.assertEqual(fields[7:15], ['', '', '', 'logged', 'c' * 40, '7', 'control', '8'])
        self.assertEqual(fields[-7:], [''] * 7)

    def test_log_must_reference_right_listing_source_and_report(self):
        for key in ('run', 'driver', 'report_sha256', 'source_run', 'revision', 'source_sha256', 'source_id', 'report_id'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'reference'):
                inventory.logged(self.row | {key: 'unrelated'}, self.items)
        with self.assertRaisesRegex(ValueError, 'already listed'):
            inventory.logged(self.row | {'package_id': '7'}, self.items)

    def test_ambiguous_columns_rejected(self):
        row = inventory.logged(self.row, self.items)
        for name in ('two\tfields', 'other\nline', '=formula'):
            row[7] = name
            with self.assertRaisesRegex(ValueError, 'worksheet'):
                inventory.render({'9': row})


if __name__ == '__main__':
    unittest.main()
