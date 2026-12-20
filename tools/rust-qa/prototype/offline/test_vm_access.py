"""Offline Windows VM inventory tests using synthetic run and artifact metadata."""
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest

vm = runpy.run_path(str(Path(__file__).with_name('vm_access.py')))
HEAD = 'e' * 40
BRANCH = 'rewrite/rust'
PATH = '.github/workflows/rust-windows-x64-build.yaml'
START = '2026-12-20T00:00:00Z'


def artifact(uid='5', expired='false', owner='123'):
    return (f"{uid}\ttool-{HEAD}\t42\tsha256:{'a' * 64}\t2026-12-20T00:00:10Z\t"
            f"2027-01-03T00:00:20Z\t{expired}\t{HEAD}\t{owner}\t{BRANCH}\t{vm['REPOSITORY']}\n")


class VmInventoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / 'repository.tsv').write_text(f"{vm['REPOSITORY']}\tVoltKraft/immich-folder-watch\tpublic\tfalse\n")
        self.runs = self.root / 'x64-build.tsv'
        self.runs.write_text(f"1\t123\t2\t{HEAD}\tfailure\t{BRANCH}\t{PATH}\t{START}\n"
                             f"2\t456\t1\t{vm['GUARD']}\tskipped\t{BRANCH}\t{PATH}\t{START}\n")
        self.downloads = self.root / '123.tsv'
        self.downloads.write_text('1\n' + artifact())
        (self.root / '456.tsv').write_text('0\n')
        self.candidate = dict(id='789', workflow='windows', revision=HEAD,
                              artifacts=[dict(id='6', name='windows-x64-sources',
                                              created='2026-12-20T00:00:27Z', expires='2027-01-03T00:00:18Z')])

    def report(self, digest=None):
        data = json.dumps(dict(runs=[self.candidate])).encode()
        (self.root / 'candidate-access.json').write_bytes(data)
        return vm['review'](self.root, {'x64-build': 2}, digest or hashlib.sha256(data).hexdigest())

    def test_partial_run_is_counted_once_even_with_retries(self):
        report = self.report()
        self.assertEqual((report['artifacts'], report['before'], report['after']), (1, 1, 1))
        item, = report['runs'][0]['artifacts']
        self.assertEqual((item['kit'], item['beforeSeconds'], item['afterSeconds']), ('6', 17, 2))

    def test_other_revision_and_other_workflow_do_not_supply_comparisons(self):
        self.candidate['revision'] = 'f' * 40
        self.assertEqual(self.report()['comparisons'], {'noCandidateRun': 1})
        self.candidate.update(revision=HEAD, workflow='linux')
        self.assertEqual(self.report()['comparisons'], {'noCandidateRun': 1})
        self.candidate.update(workflow='windows', artifacts=[])
        self.assertEqual(self.report()['comparisons'], {'noListedKit': 1})

    def test_same_name_and_revision_do_not_merge_distinct_downloads(self):
        self.candidate['artifacts'] = [dict(id='7', name='tool', digest='sha256:' + 'b' * 64)]
        report = self.report()
        self.assertEqual((report['sameName'], report['sameDigest']), (1, 0))
        self.assertEqual(report['runs'][0]['artifacts'][0]['sameName'], '7')
        self.candidate['artifacts'][0]['digest'] = 'sha256:' + 'a' * 64
        self.assertEqual(self.report()['sameDigest'], 1)

    def test_expired_item_remains_listed(self):
        self.downloads.write_text('1\n' + artifact(expired='true'))
        report = self.report()
        self.assertEqual(report['artifacts'], 1)
        self.assertIsNone(report['earliestUnexpired'])

    def test_wrong_workflow_branch_and_incomplete_index_are_rejected(self):
        data = self.runs.read_text()
        for row in (data.replace(PATH, 'another.yaml'), data.replace(BRANCH, 'wrong'),
                    data.splitlines()[1], data + data):
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.runs.write_text(row)
                self.report()

    def test_wrong_owner_and_duplicate_artifact_are_rejected(self):
        for row in (artifact(owner='456'), artifact(uid='6'), artifact().replace(HEAD, '0' * 40),
                    artifact().replace(BRANCH, 'wrong'), artifact().replace(vm['REPOSITORY'], '999')):
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.downloads.write_text('1\n' + row)
                self.report()

    def test_guard_upload_and_missing_page_are_rejected(self):
        self.downloads.write_text('2\n' + artifact())
        with self.assertRaisesRegex(ValueError, 'Incomplete artifact page'):
            self.report()
        self.downloads.write_text('0\n')
        (self.root / '456.tsv').write_text('1\n' + artifact(owner='456').replace(HEAD, vm['GUARD']))
        with self.assertRaisesRegex(ValueError, 'upload guard'):
            self.report()

    def test_altered_baseline_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'candidate snapshot'):
            self.report('0' * 64)


if __name__ == '__main__':
    unittest.main()
