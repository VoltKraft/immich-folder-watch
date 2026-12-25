"""Exercise saved recovery evidence without a Windows installation or a writable archive."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import verify_guided_recovery as replay


REVISION = 'f6ca516cc64acf0c6591f03946548c9c3cc12851'
BASE = replay.ARTIFACTS / 'prototype' / REVISION / 'local-1215'
MSI = replay.ARTIFACTS / 'legacy-installer-inputs/v3.0.4/immich-folder-watch-3.0.4-win-x64.msi'


class ControlTests(unittest.TestCase):
    def test_require_the_four_folder_actions_and_distinct_default_files(self):
        sessions = [dict(foldersAction=action) for action in ('Invoke', 'Toggle', 'Invoke', 'Toggle')]
        names = ('prototype-v1', 'active/config.yaml', 'active/sync-state.db')
        files = {key:dict(identity=[1, i+1]) for i,key in enumerate(names)}
        earlier = {key:dict(identity=[1, i+4]) for i,key in enumerate(names)}
        default = dict(files=files, editors=sessions[:2])
        proof = dict(ordinaryDefault=default, current=dict(editors=sessions[2:]))
        self.assertEqual(replay.check_first_ui(proof), {})
        default['retained'] = earlier
        self.assertTrue(replay.check_first_ui(proof)['retainedDefault'])
        earlier[names[-1]] = files[names[-1]]
        with self.assertRaisesRegex(ValueError, 'distinct'):
            replay.check_first_ui(proof)
        default['retained'] = None
        self.assertFalse(replay.check_first_ui(proof)['retainedDefault'])
        del sessions[-1]['foldersAction']
        with self.assertRaisesRegex(ValueError, 'Folders'):
            replay.check_first_ui(proof)

    def test_control_cannot_replace_the_candidate(self):
        name = 'first-start-control'
        pin = dict(revision=replay.install.CONTROL_REVISIONS[name],
                   packageSha256=replay.install.CONTROL_PACKAGES[name])
        hashes = {replay.WORKER: '1'*64, 'REVISION.txt': '2'*64}
        record = dict(pin, workerSha256=hashes[replay.WORKER])
        files = {name+'/'+k: v for k, v in hashes.items()}
        worker = 'app/' + replay.WORKER
        files[worker] = '3'*64
        inputs = dict(revision='a'*40, packageSha256='b'*64, files=files)
        with patch.object(replay, 'package', return_value=(pin, hashes)):
            replay.check_control(Path('.'), inputs, record, name)
            for change in (pin, {'revision': pin['revision']}, {'packageSha256': pin['packageSha256']},
                           {'files': {**files, worker: record['workerSha256']}}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    replay.check_control(Path('.'), dict(inputs, **change), record, name)
            with self.assertRaises(ValueError):
                replay.check_control(Path('.'), inputs, dict(record, workerSha256=files[worker]), name)

    def test_archive_and_staged_journal_must_match(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            journal = root / 'state.db-journal'
            journal.write_bytes(b'original')
            expected = {journal.name: replay.digest(journal)}
            inputs = {'files': {'family/'+journal.name: expected[journal.name]}}
            replay.check_capture(inputs, root, 'family/', expected, expected)
            journal.write_bytes(b'modified')
            with self.assertRaises(ValueError):
                replay.check_capture(inputs, root, 'family/', expected, expected)


@unittest.skipUnless((BASE/'checks/win-membership-01/native-com1-membership.json').is_file()
                     and MSI.is_file(), 'Requires the local f6ca516c guided recovery receipts and archives.')
class ArchivedRecoveryTests(unittest.TestCase):
    def verify(self, folder, case, revision=REVISION):
        return replay.verify(folder, MSI, BASE/'windows-payload-x64', revision, [case])['recovery'][case]

    def test_three_separate_handover_runs(self):
        for trial, case in [('hot', 'hot-space'), ('first', 'first-start'), ('membership', 'membership-rollback')]:
            with self.subTest(case=case):
                proof = self.verify(BASE/'checks'/f'win-{trial}-01', case)
                self.assertEqual(proof['uploads'], [0, 0, 1, 0] if trial == 'membership' else [1, 0])

    def test_wrong_candidate_or_recovery_case(self):
        first = BASE/'checks/win-first-01'
        with self.assertRaisesRegex(ValueError, 'revision'):
            self.verify(first, 'first-start', 'a'*40)
        with self.assertRaisesRegex(ValueError, 'controls'):
            self.verify(first, 'hot-space')

    def altered(self, trial, change):
        """Change a private copy and refresh its digest so the observation itself must fail."""
        temp = self.enterContext(tempfile.TemporaryDirectory())
        run = shutil.copytree(BASE/'checks'/f'win-{trial}-01', Path(temp)/'run')
        membership = trial == 'membership'
        native = run/('native-com1-membership.json' if membership else 'native-com1-result.json')
        report = replay.read(native)
        change(report)
        native.write_text(json.dumps(report))
        if not membership:
            shutil.copyfile(native, run/'result.json')
        stats = replay.read(run/'installation.json')
        stats['nativeMembershipSha256' if membership else 'nativeDesktopSha256'] = replay.digest(native)
        (run/'installation.json').write_text(json.dumps(stats))
        return run

    def test_repeated_first_transfer(self):
        def change(report):
            report['firstProfile']['current']['transfer']['repeatUploads'] = 1
        with self.assertRaises(AssertionError):
            self.verify(self.altered('first', change), 'first-start')

    def test_different_worker_during_space_recovery(self):
        def change(report):
            cases = report['boundedRecoverySpace']
            cases['current']['worker']['workerSha256'] = cases['previous']['worker']['workerSha256']
        with self.assertRaisesRegex(ValueError, 'Wrong recovery worker'):
            self.verify(self.altered('hot', change), 'hot-space')

    def test_rollback_repeated_upload(self):
        def change(report):
            report['rollbackReplay']['report']['recovery']['scans'][-1]['uploaded'] = 1
        with self.assertRaisesRegex(ValueError, 'four cold starts'):
            self.verify(self.altered('membership', change), 'membership-rollback')

    def test_membership_packet_from_another_handover(self):
        run = self.altered('membership', lambda report: None)
        stats = replay.read(run/'installation.json')
        stats['membershipGuidedSha256'] = '0'*64
        (run/'installation.json').write_text(json.dumps(stats))
        with self.assertRaisesRegex(ValueError, 'does not belong'):
            self.verify(run, 'membership-rollback')


if __name__ == '__main__':
    unittest.main()
