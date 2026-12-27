"""Synthetic timing and upload selection checks for the original candidate inventory."""
from pathlib import Path
import csv
import runpy
import tempfile
import unittest

audit = runpy.run_path(str(Path(__file__).with_name('candidate_coverage.py')))
coverage = audit['coverage']
paths = audit['upload_paths']


def item(name, start=12, end=45):
    return dict(id=name, name=name, created=f'2026-12-20T00:00:{start:02}Z', expires=f'2027-01-03T00:00:{end:02}Z')


def run(number, *artifacts, system='windows'):
    return dict(id=str(number), number=number, workflow=system, outcome='failure',
                revision='e' * 40, artifacts=artifacts)


def upload(name, selection):
    return ('      - uses: actions/upload-artifact@pin\n        with:\n          name: ' + name +
            '-${{ github.sha }}\n          path: ' + selection + '\n          if-no-files-found: error\n')


class CandidateCoverageTests(unittest.TestCase):
    def test_failed_run_keeps_both_extremes_even_without_a_final_installer(self):
        report = coverage([run(1, item('windows-compiler-x64', 1, 25), item('windows-linked-x64', 23, 58),
                               item('windows-x64-sources'), item('windows-payload-x64', 13, 51))])
        span = report['targetRuns']['windows-x64']
        self.assertEqual((span['total'], span['failed'], span['both']), (1, 1, 1))
        self.assertEqual((span['before']['maximum'], span['after']['maximum']), (11, 13))
        self.assertEqual(report['categories']['windowsKitTar'], 1)

    def test_repeated_revision_keeps_missing_kit_separate(self):
        report = coverage([run(82, item('windows-compiler-x64')),
                           run(84, item('windows-x64-sources'), item('windows-compiler-x64'))])
        listing = report['listings']['windows-compiler-x64']
        self.assertEqual(listing['missing'], [82])
        self.assertEqual(listing['before']['count'], 0)
        self.assertEqual(report['categories']['windowsKitWithProgramZips'], 1)

    def test_arm_payload_uses_cross_target_reference_only_once(self):
        report = coverage([run(10, item('windows-payload-arm64', 9, 47), item('windows-x64-sources'))])
        listing = report['listings']['windows-payload-arm64']
        self.assertEqual((listing['total'], listing['both']), (1, 1))
        self.assertNotIn('windows-x64', report['targetRuns'])

    def test_linux_report_does_not_extend_program_window_or_mix_targets(self):
        report = coverage([run(34, item('rust-gnome-flatpak', 1, 59), item('rust-linux-inputs-x86_64'),
                               item('rust-flatpak-aarch64-experimental'), item('rust-portable-x86_64', 20, 49),
                               system='linux')])
        self.assertEqual(report['categories']['linuxJsonReports'], 1)
        self.assertEqual(report['targetRuns']['linux-arm64']['missing'], [34])
        self.assertEqual(report['targetRuns']['linux-x64']['after']['maximum'], 4)

    def test_rejects_an_unclassified_download(self):
        with self.assertRaisesRegex(ValueError, 'Unrecognized'):
            coverage([run(1, item('windows-other'))])

    def test_windows_kit_with_embedded_programs_is_its_own_category(self):
        name = 'windows-x64-sources'
        tar = 'artifacts/windows-x64-sources.tar'
        files = tar + ' artifacts/desktop.zip artifacts/worker.zip'
        self.assertEqual(paths(run(2, item(name)), upload(name, files))[name], files.split())
        with self.assertRaisesRegex(ValueError, 'Windows source'):
            paths(run(2, item(name)), upload(name, tar))

    def test_linux_first_run_used_a_combined_selection(self):
        name = 'rust-flatpak-${{ matrix.label }}'
        files = ' '.join('artifacts/rust/candidate/' + part for part in
                         ('project.pack', 'originals.tar', 'portable/*.tar.gz', 'flatpak/*.flatpak'))
        first = run(1, item('rust-flatpak-aarch64-experimental'), system='linux')
        self.assertEqual(paths(first, upload(name, files))[name], files.split())
        with self.assertRaisesRegex(ValueError, 'Flatpak selection'):
            paths(first, upload(name, 'artifacts/rust/candidate/flatpak/*.flatpak'))
        with self.assertRaisesRegex(ValueError, 'report selection'):
            paths(first, upload(name, files) + upload('rust-immich-linux-x64', 'other.zip'))

    def test_worksheet_distinguishes_clocks_and_leaves_evidence_blank(self):
        runs = [run(84, item('windows-x64-sources'), item('windows-linked-arm64', 1, 49),
                    item('windows-compiler-x64', 2, 35))]
        for entry in runs[0]['artifacts']:
            entry['digest'] = 'sha256:example'
        rows = list(csv.DictReader(audit['worksheet'](runs, coverage(runs)).decode().splitlines(), delimiter='\t'))
        self.assertEqual([r['comparison'] for r in rows],
                         ['same-target-clock', 'kit-with-program-zips', 'x64-clock-only'])
        self.assertEqual([r['later_seconds'] for r in rows], ['0', '', '4'])
        self.assertTrue(all(r['source_record'] == r['delivery_record'] == '' for r in rows))

    def test_worksheet_missing_reference_is_not_a_zero_offset(self):
        entry = dict(item('windows-linked-arm64'), digest='sha256:example')
        runs = [run(83, entry)]
        report = coverage(runs)
        self.assertIn(b'no-separate-kit\t\t\t', audit['worksheet'](runs, report))
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            audit['worksheet'](runs * 2, report)

    def test_modified_snapshot_refused_before_reading_history(self):
        with tempfile.TemporaryDirectory() as root:
            data = Path(root) / 'candidate.json'
            data.write_text('{}')
            with self.assertRaisesRegex(ValueError, 'original candidate'):
                audit['review'](data)


if __name__ == '__main__':
    unittest.main()
