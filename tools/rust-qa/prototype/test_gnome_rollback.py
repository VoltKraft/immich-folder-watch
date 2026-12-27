"""Profile and transfer invariants across a pair of disposable Flatpak deployments."""
from contextlib import ExitStack
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from flatpak import gnome_trial as trial


class FlatpakSwitchTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.photo = self.root/'camera.png'
        self.photo.write_bytes(b'original')
        self.report = dict(first=dict(commit='old'), second=dict(commit='new'), sessions=[])
        self.expected = dict(databaseInode=71, yaml='saved', rowsAndClocks=[[(1, 'camera.png', 'asset', 8)], []])
        self.transfers = ['initial']
        self.command = stack.enter_context(patch.object(trial, 'command'))
        self.deployment = stack.enter_context(patch.object(trial, 'deployment', return_value=self.report['first']))
        self.profile = stack.enter_context(patch.object(trial, 'files_at', return_value=self.expected))
        self.desktop = stack.enter_context(patch.object(trial, 'desktop'))

    def switch(self, index=0):
        trial.check_switch(self.report, index, self.root, self.expected, [self.photo], lambda: True, self.transfers)

    def test_only_the_downgrade_chooses_a_commit(self):
        self.switch()
        self.deployment.assert_called_once_with(0, 'new')
        self.assertIn('--commit=old', self.command.call_args.args[0])
        self.deployment.return_value = self.report['second']
        self.switch(1)
        self.deployment.assert_called_with(1, 'old')
        self.assertFalse(any(arg.startswith('--commit') for arg in self.command.call_args.args[0]))
        self.assertEqual(self.report['rollback']['originals'], self.report['reapply']['originals'])
        self.assertEqual([call.args[0] for call in self.desktop.call_args_list], ['rollback-restart', 'reapply-restart'])

    def test_wrong_deployment_or_changed_profile_prevents_launch(self):
        self.deployment.return_value = self.report['second']
        with self.assertRaises(AssertionError):
            self.switch()
        self.deployment.return_value = self.report['first']
        self.profile.return_value = dict(self.expected, databaseInode=72)
        with self.assertRaises(AssertionError):
            self.switch()
        self.desktop.assert_not_called()

    def test_refuse_an_extra_transfer_a_lost_mapping_or_a_replaced_original(self):
        self.desktop.side_effect = lambda *args: self.transfers.append('extra upload')
        with self.assertRaisesRegex(AssertionError, 'Repeated transfer'):
            self.switch()
        self.desktop.side_effect = None
        self.profile.side_effect = [self.expected, dict(self.expected, rowsAndClocks=[[], []])]
        with self.assertRaises(AssertionError):
            self.switch()
        self.profile.side_effect = None
        replacement = self.root/'copy.png'
        replacement.write_bytes(self.photo.read_bytes())
        self.desktop.side_effect = lambda *args: replacement.replace(self.photo)
        with self.assertRaises(AssertionError):
            self.switch()
        self.assertNotIn('rollback', self.report)


class LiveDeletionTests(unittest.TestCase):
    def test_require_the_exact_target_with_its_original_identity_and_expiry(self):
        before = [(1, 'kept.png', 'kept', 0, None), (2, 'selected.png', 'selected', 0, None)]
        removed = (2, 'selected.png', 'selected', 1, 'expiry')
        valid = [before[0], removed]
        self.assertEqual(trial.check_tombstone(before, valid, 'selected'), removed)
        for rejected in (before, valid[:1], [before[0], (*removed[:4], None)],
                         [before[0], (3, *removed[1:])], [before[0], (*removed[:2], 'other', 1, 'expiry')],
                         [(1, 'kept.png', 'kept', 1, 'expiry'), removed]):
            with self.subTest(rows=rejected), self.assertRaises(AssertionError):
                trial.check_tombstone(before, rejected, 'selected')
        with self.assertRaises(AssertionError):
            trial.check_tombstone(before, valid, 'kept')

    def test_require_one_witness_read_and_exactly_one_more_for_a_same_size_peer(self):
        read = dict(method='GET', id='selected', sha256='digest', status=200)
        for size, count in [(379, 1), (378, 2)]:
            requests = [read] * count
            result = trial.verify_trash_reads(requests, 'selected', 'digest', 378, size)
            self.assertEqual(result['reads'], requests)
            for wrong in (requests[:-1], requests + [read], dict(read, id='other'),
                          dict(read, sha256='changed'), dict(read, status=404), dict(read, method='POST')):
                invalid = wrong if isinstance(wrong, list) else [*requests[:-1], wrong]
                with self.subTest(camera_size=size, requests=invalid), self.assertRaises(AssertionError):
                    trial.verify_trash_reads(invalid, 'selected', 'digest', 378, size)
