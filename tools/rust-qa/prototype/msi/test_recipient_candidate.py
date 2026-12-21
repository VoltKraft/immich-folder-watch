"""Inert tests for current private installer receipt and shallow checkout validation."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recipient_candidate as reader


class RecipientCandidate(unittest.TestCase):
    def setUp(self):
        area = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.report = area / 'projects.json'
        self.payload = area / 'payload.zip'
        self.payload.write_bytes(b'payload')
        self.receipt = area / 'build.json'
        self.revision = 'a' * 40
        self.facts = dict(version='0.2.2707', architecture='x64', revision=self.revision, experimental=False,
                          sha256='b' * 64, repeatedSha256='b' * 64)
        self.row = dict(revision=self.revision, version=self.facts['version'], sourceId=10,
                        payloadSha256=reader.digest(self.payload), msiSha256=self.facts['sha256'])
        self.write()

    def write(self, **changes):
        self.receipt.write_bytes(json.dumps(self.facts | changes).encode())
        self.row['buildSha256'] = reader.digest(self.receipt)
        report = dict(revision=self.revision, tree='c'*40, sources={'windows-project-sources': dict(id=10)},
                      installers=dict(x64=self.row))
        self.report.write_bytes(json.dumps(report).encode())
        self.expected = reader.digest(self.report)

    def verify(self):
        return reader.authenticate(self.report, self.expected, self.revision, self.receipt, self.payload)

    def test_build_number_from_full_history_and_fresh_identifiers_from_builder(self):
        tree, row, facts = self.verify()
        self.assertEqual((tree, row, facts), ('c'*40, self.row, self.facts))
        family = uuid.UUID('12345678-abcd-4321-8888-001122334455')
        candidate = SimpleNamespace(FAMILIES={'x64': family}, TARGETS={'x64': 'x86_64-pc-windows-msvc'})
        data = reader.identity(candidate, row, 'x64', self.revision)
        self.assertEqual(data['version'], '0.2.2707')
        self.assertEqual(data['productCode'], '{' + str(uuid.uuid5(family, 'product ' + self.revision)).upper() + '}')
        for arch, rev in [('arm64', self.revision), ('x64', 'e'*40)]:
            with self.assertRaises(ValueError):
                reader.identity(candidate, row, arch, rev)

    def test_reject_wrong_input_before_git(self):
        for path in (self.report, self.receipt, self.payload):
            before = path.read_bytes()
            path.write_bytes(before + b' ')
            with self.subTest(path=path), patch.object(reader, 'checkout') as checkout, self.assertRaises(ValueError):
                reader.compare(self.revision, self.report, self.expected, self.payload, self.receipt)
            checkout.assert_not_called()
            path.write_bytes(before)

    def test_reject_wrong_source_even_with_matching_digests(self):
        for change in (dict(revision='c'*40), dict(sourceId=11)):
            with patch.dict(self.row, change), self.assertRaisesRegex(ValueError, 'project download'):
                self.write()
                self.verify()

    def test_reject_wrong_build_or_architecture(self):
        for change in (dict(version='0.2.1'), dict(architecture='arm64'), dict(experimental=True),
                       dict(sha256='c'*64), dict(repeatedSha256='c'*64), dict(revision='d'*40)):
            self.write(**change)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'identity'):
                self.verify()
        for version in ('0.2.0', '0.2.65536', '0.2.0001', '1.0.1'):
            self.row['version'] = version
            self.write(version=version)
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, 'identity'):
                self.verify()

    def test_checkout_requires_clean_single_commit_and_expected_tree(self):
        git = [self.revision, 'c'*40, '1', 'true', '']
        with patch.object(subprocess, 'check_output', side_effect=git):
            reader.checkout(self.revision, 'c'*40)
        for index, value in enumerate(('e'*40, 'd'*40, '2', 'false', '!! ignored')):
            altered = git.copy()
            altered[index] = value
            with self.subTest(index=index), patch.object(subprocess, 'check_output', side_effect=altered), \
                    self.assertRaisesRegex(ValueError, 'clean'):
                reader.checkout(self.revision, 'c'*40)


if __name__ == '__main__':
    unittest.main()
