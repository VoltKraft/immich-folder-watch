"""Regression cases for independent downloads and historical source availability."""
from pathlib import Path
import runpy
import tempfile
import unittest

review = runpy.run_path(str(Path(__file__).with_name('recipient_access.py')))['review']
HEAD = 'e' * 40


def artifact(key, name, start=10, end=50, head=HEAD):
    return (f"{key}\t{name}-{head}\t1\tsha256:{'a' * 64}\t2026-12-20T00:00:{start:02}Z\t"
            f"2027-01-03T00:00:{end:02}Z\tfalse\t{head}\n")


class DownloadTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / 'windows.tsv').write_text(f'1\t123\t1\t{HEAD}\tfailure\n2\t456\t2\t{HEAD}\tsuccess\n')
        self.first = self.root / '123.tsv'
        self.second = self.root / '456.tsv'
        self.first.write_text(artifact(1, 'private-rust-msi-x64'))
        self.second.write_text(artifact(2, 'windows-x64-sources'))

    def report(self):
        return review(self.root, {'windows': 2})

    def test_same_revision_failed_run_cannot_borrow_sources(self):
        data = self.report()
        self.assertEqual(len(data['runs']), 2)
        self.assertEqual(data['windows']['private-rust-msi-x64']['missing'], 1)

    def test_independent_windows_and_tied_timestamps(self):
        self.second.write_text(artifact(2, 'windows-x64-sources') +
                               artifact(3, 'private-rust-msi-x64', 7, 57) +
                               artifact(4, 'desktop-consumer-windows-x64'))
        data = self.report()
        msi, notebook = data['runs'][1]['comparisons']
        self.assertEqual((msi['beforeSeconds'], msi['afterSeconds']), (3, 7))
        self.assertEqual((notebook['beforeSeconds'], notebook['afterSeconds']), (0, 0))

    def test_x64_kit_does_not_count_as_dedicated_arm64_kit(self):
        self.second.write_text(artifact(2, 'windows-x64-sources') + artifact(3, 'private-rust-msi-arm64-experimental'))
        self.assertTrue(self.report()['runs'][1]['comparisons'][0]['missing'])

    def test_artifact_ids_are_positive_canonical_ascii(self):
        for key in ('0', '01', '١'):
            self.second.write_text(artifact(key, 'windows-x64-sources'))
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'artifact'):
                self.report()

    def test_run_ids_are_positive_canonical_ascii(self):
        for run in ('0', '0123', '١٢٣'):
            (self.root / 'windows.tsv').write_text(f'1\t123\t1\t{HEAD}\tfailure\n2\t{run}\t1\t{HEAD}\tsuccess\n')
            (self.root / f'{run}.tsv').write_text(artifact(2, 'windows-x64-sources'))
            with self.subTest(run=run), self.assertRaisesRegex(ValueError, 'run identity'):
                self.report()

    def test_known_programs_and_sources_require_their_own_workflow(self):
        for system, binary, source in (
                ('windows', 'desktop-consumer-linux-x64', 'rust-linux-inputs-x86_64'),
                ('linux', 'private-rust-msi-x64', 'windows-x64-sources')):
            (self.root / f'{system}.tsv').write_text(f'1\t123\t1\t{HEAD}\tfailure\n')
            for names in ((binary,), (source,), (binary, source)):
                self.first.write_text(''.join(artifact(i, name) for i, name in enumerate(names, 1)))
                with self.subTest(system=system, names=names), self.assertRaisesRegex(ValueError, 'workflow'):
                    review(self.root, {system: 1})

    def test_partial_runs_and_uncompared_artifacts_are_retained(self):
        self.first.write_text('')
        self.second.write_text(artifact(2, 'windows-support-arm64') + artifact(3, 'windows-x64-sources'))
        data = self.report()
        self.assertEqual(data['runs'][0]['artifacts'], [])
        self.assertEqual(data['counts'], {'windows-support-arm64': 1, 'windows-x64-sources': 1})
        self.assertEqual(data['runs'][1]['comparisons'], [])

    def test_incomplete_or_duplicate_history_is_rejected(self):
        for row in (artifact(1, 'windows-x64-sources'), artifact(3, 'windows-x64-sources', head='f' * 40),
                    artifact(2, 'private-rust-msi-x64') + artifact(3, 'private-rust-msi-x64')):
            self.second.write_text(row)
            with self.assertRaises(ValueError):
                self.report()
        self.second.write_text('')
        (self.root / 'windows.tsv').write_text(f'2\t456\t1\t{HEAD}\tsuccess\n')
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            self.report()


if __name__ == '__main__':
    unittest.main()
