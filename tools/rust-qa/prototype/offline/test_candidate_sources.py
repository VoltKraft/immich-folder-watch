"""Synthetic source clocks, mixed downloads and missing inputs."""
from pathlib import Path
import runpy
import tempfile
import unittest

audit = runpy.run_path(str(Path(__file__).with_name('candidate_sources.py')))
clocks = audit['clocks']


def row(start, end):
    return dict(revision='a', created=f'2026-12-01T10:00:{start:02}Z', expires=f'2026-12-01T10:00:{end:02}Z')


class ProjectSources(unittest.TestCase):
    def test_timing_union_does_not_invent_one_covering_listing(self):
        item = row(10, 40)
        self.assertEqual(clocks(item, [row(20, 45), row(2, 20)]), ('within', 0, 0, 0))
        self.assertEqual(clocks(item, [row(1, 25), item]), ('within', 0, 0, 1))
        self.assertEqual(clocks(item, [row(13, 37)]), ('both', 3, 3, 0))
        self.assertEqual(clocks(item, [row(15, 42)]), ('earlier', 5, 0, 0))
        self.assertEqual(clocks(item, [row(2, 35)]), ('later', 0, 5, 0))
        self.assertEqual(clocks(item, []), ('missing', '', '', ''))

    def test_reject_gaps_reversed_clocks_and_revision_substitution(self):
        for inputs in ([row(10, 20), row(21, 40)], [row(35, 29)], [dict(row(1, 50), revision='b')]):
            with self.assertRaises(ValueError):
                clocks(row(10, 40), inputs)

    def test_count_first_mixed_zip_and_keep_duplicate_revision_runs(self):
        def run(number, name, system='linux'):
            return dict(number=number, workflow=system, revision='a', artifacts=[dict(name=name)])
        programs, refs = audit['selection']([
            run(1, 'rust-flatpak-aarch64-experimental'), run(2, 'rust-flatpak-aarch64-experimental'),
            run(2, 'rust-linux-inputs-x86_64'), run(3, 'rust-linux-inputs-x86_64'),
            run(1, 'windows-compiler-x64', 'windows'), run(1, 'windows-x64-sources', 'windows')])
        self.assertEqual([r['number'] for r in refs['a']], [1, 2, 3, 1])
        self.assertEqual([r['name'] for r in programs], ['windows-compiler-x64'])

    def test_review_checks_snapshot_before_opening_any_archives(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'snapshot'
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'inventory'):
                audit['review'](path, path, path)


if __name__ == '__main__':
    unittest.main()
