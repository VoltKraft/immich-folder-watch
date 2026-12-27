"""Regression cases for the separate one-commit installer version provider."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recipient_msi as replay


class RecipientVersionTests(unittest.TestCase):
    def setUp(self):
        self.facts = dict(revision=replay.REVISION, architecture='x64', version='0.2.2526',
                          sha256=replay.MSI, repeatedSha256=replay.MSI)
        self.family = uuid.UUID('12345678-abcd-4321-8888-001122334455')

    def version(self, arch='x64', revision=replay.REVISION, **changes):
        return replay.identity(arch, revision, self.family, 'x86_64-pc-windows-msvc', self.facts | changes)

    def test_only_version_comes_from_receipt(self):
        value = self.version(productCode='bad', target='bad', upgradeCode='bad', experimental=True)
        self.assertEqual(value['productCode'], '{' + str(uuid.uuid5(
            self.family, 'product ' + replay.REVISION)).upper() + '}')
        self.assertEqual(value['version'], '0.2.2526')
        self.assertEqual(value['target'], 'x86_64-pc-windows-msvc')
        self.assertEqual(value['upgradeCode'], str(self.family))
        self.assertFalse(value['experimental'])

    def test_refuse_newer_and_earlier_versions_other_commits_other_targets_and_unmatched_builds(self):
        for changes in (dict(version='0.2.2525'), dict(version='0.2.2527'), dict(arch='arm64'),
                        dict(architecture='arm64'), dict(revision='a'*40), dict(sha256='b'*64),
                        dict(repeatedSha256='b'*64)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.version(**changes)
        self.facts['revision'] = 'f'*40
        with self.assertRaises(ValueError):
            self.version()

    def test_all_three_inputs_are_checked_before_git(self):
        with tempfile.TemporaryDirectory() as work, patch.object(replay.subprocess, 'run') as command:
            base = Path(work)
            data = [base / item for item in ('pack', 'payload', 'receipt')]
            for path in data:
                path.write_bytes(b'{}')
            valid = hashlib.sha256(b'{}').hexdigest()
            for damaged in ('PACK', 'PAYLOAD', 'RECEIPT'):
                overrides = {name: valid for name in ('PACK', 'PAYLOAD', 'RECEIPT') if name != damaged}
                with self.subTest(damaged=damaged), patch.multiple(replay, **overrides):
                    with self.assertRaisesRegex(ValueError, 'SHA-256'):
                        replay.compare(*data, base / 'checkout', None)
                    self.assertFalse((base / 'checkout').exists())
            command.assert_not_called()

    def test_existing_checkout_is_never_reused(self):
        with tempfile.TemporaryDirectory() as work, patch.object(replay, 'read', return_value=b''):
            with self.assertRaises(FileExistsError):
                replay.restore(Path('unused'), Path(work))
