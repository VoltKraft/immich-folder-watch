"""Synthetic archive tests. Keep reconstructed records distinct from fresh observations."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import public_payload as trial


def report(record):
    return (json.dumps(record, indent=2, sort_keys=True) + '\n').encode()


class PublicPayloadTests(unittest.TestCase):
    def test_record_order_and_line_endings(self):
        record = {'z': 1, 'a': 2}
        win = b'{\r\n  "z": 1,\r\n  "a": 2\r\n}\r\n'
        for role in trial.RECORDS:
            with self.subTest(role=role):
                if role in ('starter', 'message'):
                    raw = win
                elif role == 'msi':
                    raw = report(record).replace(b'\n', b'\r\n')
                else:
                    raw = report(record)
                with patch.dict(trial.RECORDS, {role: trial.sha(raw)}):
                    self.assertEqual(trial.encode(role, record), raw)
                    with self.assertRaisesRegex(ValueError, 'historical'):
                        trial.encode(role, dict(record, extra=True))

    def test_registry_is_the_only_allowed_editor_change(self):
        original = dict(registryReceiptSha256=trial.package.ORIGINAL_VENDOR, revision=trial.REVISION)
        reduced = dict(original, registryReceiptSha256=trial.package.REDUCED_VENDOR)
        with patch.dict(trial.RECORDS, desktop=trial.sha(report(original))):
            self.assertEqual(trial.historical_application('desktop', report(reduced)), report(original))
            for raw in (report(reduced) + b' ', report(reduced).replace(b'{', b'{"revision":"bad",')):
                with self.assertRaisesRegex(ValueError, 'editor link'):
                    trial.historical_application('desktop', raw)
            for bad in (original, dict(reduced, revision='x'), dict(reduced, registryReceiptSha256='x')):
                with self.assertRaises(ValueError):
                    trial.historical_application('desktop', report(bad))

    def test_worker_cannot_substitute_different_link_data(self):
        raw = report(dict(revision=trial.REVISION, gnullvm={'imports': {}}))
        with patch.dict(trial.RECORDS, worker=trial.sha(raw)):
            self.assertEqual(trial.historical_application('worker', raw), raw)
            with self.assertRaises(ValueError):
                trial.historical_application('worker', raw.replace(b'imports', b'inputs'))

    def test_binding_pins_match_the_independent_replay(self):
        import runpy
        observer = Path(__file__).parents[2] / 'msi/recipient_msi.py'
        pins = runpy.run_path(str(observer))
        self.assertEqual(trial.REVISION, pins['REVISION'])
        self.assertEqual(trial.MSI, pins['MSI'])
        self.assertEqual(trial.RECORDS['msi'], pins['RECEIPT'])
        self.assertEqual(trial.package.PAYLOADS['x64'], pins['PAYLOAD'])
