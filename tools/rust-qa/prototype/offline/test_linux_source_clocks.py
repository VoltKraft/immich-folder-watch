"""Small private worksheet fixtures for Linux listing comparisons."""
from pathlib import Path
import tempfile
import unittest

import linux_source_clocks as audit


def row(uid, name, start, end, run='2', workflow='linux', revision='a', source='', gap=''):
    return dict(artifact_id=uid, name=name, revision=revision, run_number=run, run_id=workflow + run,
                workflow=workflow, created_utc=f'2026-12-01T10:00:{start:02}Z',
                expires_utc=f'2026-12-01T10:00:{end:02}Z', reference_id=source, later_seconds=gap)


class LinuxClocks(unittest.TestCase):
    def setUp(self):
        self.program = row('7', 'desktop-consumer-linux-x64', 10, 40, source='1', gap='5')
        self.original = row('1', 'rust-linux-inputs-x86_64', 5, 35)

    def test_scopes_exclude_reports_different_commits_and_windows_programs(self):
        rows = [self.program, self.original,
                row('2', 'rust-linux-inputs-aarch64-experimental', 20, 38),
                row('3', 'windows-x64-sources', 30, 45, workflow='windows'),
                row('4', 'windows-compiler-x64', 1, 50, workflow='windows'),
                row('5', 'rust-gnome-flatpak', 1, 50),
                row('6', self.original['name'], 1, 50, run='3', revision='b')]
        (_, groups), = audit.comparisons(rows)
        self.assertEqual(groups, [['1', 'later', 0, 5], ['1,2', 'later', 0, 2], ['1,2,3', 'combined', 0, 0]])

    def test_later_run_same_revision_preserves_original_reference(self):
        for start, label in [(11, 'combined'), (10, 'single')]:
            repeated = row('2', self.original['name'], start, 41, run='3')
            (entry, groups), = audit.comparisons([self.program, repeated, self.original])
            self.assertEqual(entry['reference_id'], '1')
            self.assertEqual(entry['later_seconds'], '5')
            self.assertEqual(groups[0], ['1,2', label, 0, 0])

    def test_first_mixed_zip_is_both_program_and_own_input(self):
        mixed = row(audit.MIXED, 'rust-flatpak-aarch64-experimental', 1, 30, run='1')
        (_, groups), = audit.comparisons([mixed])
        self.assertEqual(groups, [[audit.MIXED, 'bundled', 0, 0]] * 3)
        with self.assertRaisesRegex(ValueError, 'mixed'):
            list(audit.comparisons([dict(mixed, reference_id='5')]))

    def test_wrong_reference_run_target_offset_and_duplicate_id(self):
        for change in (dict(run_id='other'), dict(name='rust-linux-inputs-aarch64-experimental'),
                       dict(artifact_id='2'), dict(expires_utc='2026-12-01T10:00:34Z')):
            with self.subTest(change=change), self.assertRaises(ValueError):
                list(audit.comparisons([self.program, dict(self.original, **change)]))
        with self.assertRaisesRegex(ValueError, 'Repeated'):
            list(audit.comparisons([self.original, self.original]))

    def test_modified_worksheet_is_rejected_before_parsing(self):
        with tempfile.TemporaryDirectory() as work:
            worksheet = Path(work) / 'candidate.tsv'
            worksheet.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'frozen worksheet'):
                audit.review(worksheet)


if __name__ == '__main__':
    unittest.main()
