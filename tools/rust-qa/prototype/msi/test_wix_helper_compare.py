"""Synthetic helper transcripts only. Never invoke a Windows program."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import wix_helper_compare as w
from wix_helper_compare import require_guest


class HelperComparisonTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.files = [self.base / name for name in ('msvc', 'mingw', 'signed')]
        for p in self.files:
            p.write_bytes(b'MZ' + p.name.encode())
        self.enterContext(patch.object(w, 'PINS', {p.name: w.sha(p.read_bytes()) for p in self.files[:2]}))
        self.enterContext(patch.object(w, 'require_guest'))
        self.child = self.enterContext(patch.object(w.subprocess, 'run', side_effect=self.fake))
        self.thumb = 'a1' * 20
        self.fault = ''

    def fake(self, argv, *, input, cwd, check, capture_output, timeout):
        tool, command, *args = argv
        self.assertEqual(tool, cwd / 'wixnative.exe')
        self.assertEqual(tool.read_bytes(), b'MZ' + cwd.name.encode())
        self.assertTrue(check and capture_output and timeout == 60)
        fault = self.fault if cwd.name == 'mingw' else ''
        if command == 'smartcab':
            self.assertEqual(input, f':\r\n{cwd / "sample ü.txt"}\tSample\r\n\r\n'.encode())
            args[0].write_bytes(b'MSCF' + (b'2' if fault == 'cab' else b'1'))
            data = b'sample.cab\tsample.cab\tSample\r\n'
        elif command == 'enumcab':
            data = b'Sample\t8\t22561\t24576\r\n'
            if fault == 'listing':
                data += data
        elif command == 'extractcab':
            (args[1] / 'Sample').write_bytes(b'other' if fault == 'bytes' else b'isolated')
            data = b'Sample\r\n'
        else:
            self.assertEqual(command, 'certhashes')
            sample = cwd.parent / 'signed.exe'
            self.assertEqual(input, f':\r\n{sample}\r\n\r\n'.encode())
            key = b'B2' * 20 if fault == 'output' else b'b2' * 20
            thumb = b'00' * 20 if fault == 'thumb' else self.thumb.encode()
            data = str(sample).encode() + b'\t' + key + b'\t' + thumb + b'\t0x0\r\n'
            if fault == 'mutate':
                sample.write_bytes(b'changed')
        return subprocess.CompletedProcess(argv, 0, data, b'warning' if fault == 'diagnostic' else b'')

    def test_guest_guard_blocks_hosted_and_non_native(self):
        for arch, hosted in [('aarch64', ''), ('x86_64', 'true')]:
            with (patch.object(sys, 'platform', 'win32'), patch.dict(w.os.environ, GITHUB_ACTIONS=hosted),
                  patch.object(w.runpy, 'run_path', return_value={'native_architecture': lambda: arch}),
                  self.assertRaisesRegex(ValueError, 'local Windows')):
                require_guest()
        self.child.assert_not_called()

    def test_both_pins_checked_before_launch(self):
        for p in self.files[:2]:
            original = p.read_bytes()
            p.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'helper digest'):
                w.compare(*self.files, self.thumb)
            p.write_bytes(original)
        self.child.assert_not_called()

    def test_rejects_bad_signer_and_fixture_before_launch(self):
        with self.assertRaisesRegex(ValueError, 'thumbprint'):
            w.compare(*self.files, 'x' * 40)
        self.files[-1].write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError, 'fixture'):
            w.compare(*self.files, self.thumb)
        self.child.assert_not_called()

    def test_rejects_malformed_or_changed_output(self):
        for self.fault, message in [('cab', 'Different'), ('output', 'Different'), ('listing', 'listing'),
                                    ('bytes', 'extraction'), ('thumb', 'certificate'), ('mutate', 'Changed'),
                                    ('diagnostic', 'diagnostic')]:
            with self.subTest(self.fault), self.assertRaisesRegex(ValueError, message):
                w.compare(*self.files, self.thumb)

    def test_private_receipt_is_repeatable_and_never_overwritten(self):
        path = self.base / 'report.json'
        with patch.object(sys, 'argv', ['trial', *map(str, self.files), self.thumb, '--private-report', str(path)]):
            w.main()
            with self.assertRaisesRegex(ValueError, 'new report'):
                w.main()
        self.assertEqual(self.child.call_count, 8)
        report = json.loads(path.read_bytes())
        self.assertEqual(report, w.compare(*self.files, self.thumb))
        self.assertEqual(set(report['observationsSha256']), {'smartcab', 'enumcab', 'extractcab', 'certhashes'})
        self.assertFalse(report['installed'] or report['distributionApproved'])
        self.assertNotIn(str(self.base), path.read_text())
