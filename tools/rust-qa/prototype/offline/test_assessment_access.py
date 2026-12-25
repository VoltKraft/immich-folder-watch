"""Synthetic assessment inventory checks without GitHub or prior downloads."""
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest

audit = runpy.run_path(str(Path(__file__).with_name('assessment_access.py')))
HEAD = 'e' * 40
REPO = audit['REPOSITORY']
START = '2026-12-20T00:01:00Z'
END = '2027-01-03T00:01:00Z'


def download(uid='5', run='12', head=HEAD, expired='false'):
    return (f"{uid}\ttool-{head}\t1\tsha256:{'a' * 64}\t{START}\t{END}\t{expired}\t"
            f"{head}\t{run}\trewrite/rust\t{REPO}\t{REPO}\n")


class AssessmentTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / 'repository.tsv').write_text(f'{REPO}\tVoltKraft/immich-folder-watch\tpublic\tfalse\n')
        self.index = self.root / 'probe.yaml.tsv'
        self.index.write_text(f'1\t12\t1\t{HEAD}\tfailure\trewrite/rust\t.github/workflows/probe.yaml\t{START}\n')
        self.page = self.root / '1.tsv'
        self.page.write_text('3\t2\n' + download() + download('6', '13'))

    def report(self, expected=None, **options):
        return audit['review'](self.root, {'probe': 1}, expected or {}, **options)

    def baseline(self):
        original = self.root / 'original'
        original.mkdir()
        for file in (self.root / 'repository.tsv', self.page):
            (original / file.name).write_bytes(file.read_bytes())
        return original

    def test_same_commit_is_not_the_same_run_and_shortfall_stays_visible(self):
        result = self.report()
        self.assertEqual((result['all']['listed'], result['unaccounted']), (2, 1))
        self.assertEqual(result['assessments']['outcomes'], {'failure': 1})
        self.assertEqual(result['groups']['other']['listed'], 1)

    def test_expired_listing_cannot_set_upcoming_expiry(self):
        self.page.write_text('1\t1\n' + download(expired='true'))
        self.assertIsNone(self.report()['all']['earliest'])

    def test_duplicate_and_mixed_records_are_rejected(self):
        for row in (download() + download(), download(head='f' * 40),
                    download().replace('rewrite/rust', 'another'), download().replace(REPO, '1')):
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.page.write_text('2\t2\n' + row)
                self.report()

    def test_partial_refresh_cannot_substitute_for_whole_snapshot(self):
        for header in ('101\t100', '1\t0', '1\t2'):
            with self.subTest(header=header), self.assertRaises(ValueError):
                self.page.write_text(header + '\n' + download())
                self.report()

    def test_page_numbers_cannot_be_aliased_or_skipped(self):
        for extra in ('01.tsv', '0.tsv', '3.tsv'):
            with self.subTest(extra=extra):
                page = self.root / extra
                page.write_bytes(self.page.read_bytes())
                with self.assertRaisesRegex(ValueError, 'pagination'):
                    self.report()
                page.unlink()

    def test_unindexed_run_must_have_one_revision(self):
        self.page.write_text('2\t2\n' + download('6', '13') + download('7', '13', 'f' * 40))
        with self.assertRaisesRegex(ValueError, 'revision'):
            self.report()

    def test_retained_ids_must_match_immutable_fields_even_for_unindexed_runs(self):
        original = self.baseline()
        row = download('6', '13')
        for changed in (row.replace('tool-', 'other-'), row.replace('\t1\t', '\t2\t'),
                        row.replace('a' * 64, 'b' * 64), row.replace(START, '2026-12-20T00:01:01Z'),
                        download('6', '14'), download('6', '13', 'f' * 40)):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                self.page.write_text('1\t1\n' + changed)
                self.report(baseline=original)

    def test_new_and_missing_ids_and_changed_expiry_are_valid(self):
        original = self.baseline()
        self.assertEqual(self.report(), self.report(baseline=original))
        expiry = '2027-01-04T00:01:00Z'
        self.page.write_text('2\t2\n' + download('7', '13') + download(expired='true').replace(END, expiry))
        report = self.report(baseline=original)
        self.assertEqual(set(report['entries']), {'5', '7'})
        self.assertTrue(report['entries']['5']['expired'])
        self.assertEqual(report['entries']['5']['expiry'], expiry)

    def test_existing_run_cannot_change_revision_with_all_new_ids(self):
        original = self.baseline()
        self.page.write_text('1\t1\n' + download('7', '13', 'f' * 40))
        with self.assertRaisesRegex(ValueError, 'revision'):
            self.report(baseline=original)

    def pending(self):
        self.index.write_text(self.index.read_text().replace('failure', ''))
        area = self.root / 'current'
        area.mkdir()
        (area / 'repository.tsv').write_bytes((self.root / 'repository.tsv').read_bytes())
        return area, lambda: audit['pending_runs'](area, self.root, {'probe': 1})

    def test_pending_empty_run_can_gain_a_listing(self):
        area, compare = self.pending()
        self.page.write_text('1\t1\n' + download('6', '13'))
        (area / '12.tsv').write_text('1\t1\n' + download())
        report = compare()
        self.assertEqual((report['earlier'], report['listed']), (0, 1))
        self.assertEqual(report['additional']['5']['run'], '12')
        self.assertEqual(report['additional']['5']['workflow'], 'probe')
        self.assertEqual(report['missing'], [])

    def test_missing_is_distinct_from_unobserved_run(self):
        area, compare = self.pending()
        with self.assertRaisesRegex(ValueError, 'previously pending'):
            compare()
        (area / '12.tsv').write_text('0\t0\n')
        self.assertEqual(compare()['missing'], ['5'])
        (area / '13.tsv').write_text('0\t0\n')
        with self.assertRaisesRegex(ValueError, 'previously pending'):
            compare()

    def test_pending_rejects_short_duplicate_moved_and_changed_rows(self):
        area, compare = self.pending()
        for data in ('2\t1\n' + download(), '1\t1\n', '2\t2\n' + download() * 2,
                     '1\t1\n' + download(run='13'), '1\t1\n' + download('6'),
                     '1\t1\n' + download().replace('tool-', 'different-')):
            with self.subTest(data=data), self.assertRaises(ValueError):
                (area / '12.tsv').write_text(data)
                compare()
        (area / '12.tsv').write_text('1\t1\n' + download(expired='true'))
        self.assertFalse(compare()['additional'])
        (area / 'repository.tsv').write_text('different')
        with self.assertRaisesRegex(ValueError, 'visibility'):
            compare()

    def test_changed_run_index_is_rejected(self):
        original = self.index.read_text()
        for data in ('', original * 2, original.replace('probe.yaml', 'test.yaml')):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.index.write_text(data)
                self.report()

    def test_missing_earlier_ids_are_not_assumed_available(self):
        item = dict(id='6', digest='sha256:' + 'a' * 64, bytes=1, name='tool', created=START)
        run = dict(id='13', revision=HEAD, outcome='success', artifacts=[item])
        raw = json.dumps(dict(runs=[run])).encode()
        baseline = self.root / 'vm-access.json'
        baseline.write_bytes(raw)
        expected = {'vm': hashlib.sha256(raw).hexdigest()}
        self.assertEqual(self.report(expected)['groups']['vm']['listed'], 1)
        self.page.write_text('1\t1\n' + download('6', '13').replace(START, '2026-12-20T00:02:00Z'))
        with self.assertRaisesRegex(ValueError, 'earlier listing'):
            self.report(expected)
        self.page.write_text('1\t1\n' + download())
        self.assertEqual(self.report(expected)['earlierMissing'], ['6'])
        self.page.write_text('1\t1\n' + download('7', '13', 'f' * 40))
        with self.assertRaisesRegex(ValueError, 'revision'):
            self.report(expected)
        self.page.write_text('1\t1\n' + download('6', '12'))
        with self.assertRaisesRegex(ValueError, 'overlapping'):
            self.report(expected)
        baseline.write_bytes(raw + b' ')
        with self.assertRaisesRegex(ValueError, 'baseline'):
            self.report(expected)


if __name__ == '__main__':
    unittest.main()
