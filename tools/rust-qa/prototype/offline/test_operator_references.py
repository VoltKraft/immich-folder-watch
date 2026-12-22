"""Private reference counts from inert, synthetic text only."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import operator_references as reader


class References(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.original = self.root / 'original'
        self.working = self.root / 'copy'
        data = reader.operator_followup.inventory.render({
            uid: [uid, '11', 'a' * 40, 123, 'sha256:' + 'b' * 64, 'linux-replay',
                  'upload-log', '', '', '', 'date', 'c' * 40, '19', 'comparison', '21']
            for uid in ('7', '8')
        })
        self.original.write_bytes(data)
        self.sheet = self.original, sha256(data).hexdigest(), self.working
        self.rows = list(csv.reader(data.decode().splitlines(), delimiter='\t'))

    def check(self, rows):
        with self.working.open('w', encoding='utf-8-sig', newline='') as stream:
            csv.writer(stream, delimiter='\t').writerows(rows)
        return reader.compare([self.sheet])

    def test_reordering_and_partial_references_keep_unknowns(self):
        header, first, last = self.rows
        first[-2] = 'private-trial'
        report = self.check([header, last, first])
        self.assertEqual(report['listings'], 2)
        self.assertEqual(report['withoutReferences'], 1)
        self.assertEqual(report['blankFields'], dict(dict.fromkeys(reader.FIELDS, 2), recipient_trial_record=1))
        self.assertNotIn('private-trial', json.dumps(report))

    def test_every_column_filled_establishes_no_rights_or_trial(self):
        for row in self.rows[1:]:
            row[-7:] = ['private-index'] * 7
        report = self.check(self.rows)
        self.assertFalse(any(report['blankFields'].values()))
        for key in ('accessVerified', 'distributionApproved', 'independentRecipient'):
            self.assertIs(report[key], False)

    def test_each_listing_field_is_immutable(self):
        header, first, last = self.rows
        for index, key in enumerate(header[:-7]):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'listing'):
                changed = first.copy()
                changed[index] += '1'
                self.check([header, changed, last])

    def test_no_missing_duplicate_or_shifted_rows(self):
        header, first, last = self.rows
        for rows in ([header, first], [header, first, first], [header[::-1], first, last],
                     [header, first[:-1], last], [header, first + [''], last]):
            with self.assertRaises(ValueError):
                self.check(rows)

    def test_reject_unsafe_references_without_echoing_them(self):
        for value in ('   ', ' =1', '@private', '+private', '-private', '=private', 'private\t1', 'private\n1'):
            self.rows[1][-1] = value
            with self.assertRaisesRegex(ValueError, 'invalid remedy_record$') as caught:
                self.check(self.rows)
            self.assertNotIn('private', str(caught.exception))

    def test_originals_must_be_pinned_and_disjoint(self):
        self.check(self.rows)
        with self.assertRaisesRegex(ValueError, 'Overlapping'):
            reader.compare([self.sheet, self.sheet])
        self.original.write_bytes(self.original.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'frozen'):
            reader.compare([self.sheet])

    def test_all_five_pairs_are_required(self):
        result = subprocess.run([sys.executable, '-IB', reader.__file__, *(['example'] * 8)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('fifth', result.stderr)
        self.assertEqual(result.stdout, '')
