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

    def report(self, expected=None):
        return audit['review'](self.root, {'probe': 1}, expected or {})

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

    def test_changed_run_index_is_rejected(self):
        original = self.index.read_text()
        for data in ('', original * 2, original.replace('probe.yaml', 'test.yaml')):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.index.write_text(data)
                self.report()

    def test_missing_earlier_ids_are_not_assumed_available(self):
        item = dict(id='6', digest='sha256:' + 'a' * 64, bytes=1, name='tool')
        run = dict(id='13', revision=HEAD, outcome='success', artifacts=[item])
        raw = json.dumps(dict(runs=[run])).encode()
        baseline = self.root / 'vm-access.json'
        baseline.write_bytes(raw)
        expected = {'vm': hashlib.sha256(raw).hexdigest()}
        self.assertEqual(self.report(expected)['groups']['vm']['listed'], 1)
        self.page.write_text('1\t1\n' + download())
        self.assertEqual(self.report(expected)['earlierMissing'], ['6'])
        self.page.write_text('1\t1\n' + download('6', '12'))
        with self.assertRaisesRegex(ValueError, 'overlapping'):
            self.report(expected)
        baseline.write_bytes(raw + b' ')
        with self.assertRaisesRegex(ValueError, 'baseline'):
            self.report(expected)


if __name__ == '__main__':
    unittest.main()
