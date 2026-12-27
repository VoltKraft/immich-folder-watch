"""Small Linux probe controls independent of private MSI and WiX archives."""
import json
from pathlib import Path
from subprocess import CompletedProcess
import tempfile
import unittest

import wix_source_probe as probe


class ManagedProbe(unittest.TestCase):
    def test_unreviewed_archive_is_refused_before_staging(self):
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / 'wix.tar.gz'
            source.write_bytes(b'changed source')
            with self.assertRaisesRegex(ValueError, 'archive SHA-256'):
                probe.stage(source, Path(work))
            self.assertEqual(list(Path(work).iterdir()), [source])

    def test_architecture_is_read_from_generated_symbols(self):
        symbol = dict(type='Property', id=dict(id='IFWTEST'), fields=[dict(data='x64')])
        raw = json.dumps(dict(level='compiled;combined', sections=[dict(type='fragment', symbols=[symbol])]))
        probe.check_sample(raw, 'x64')
        with self.assertRaisesRegex(ValueError, 'architecture'):
            probe.check_sample(raw, 'arm64')

    def test_expansion_must_preserve_all_fields(self):
        template = '<Package Version="$(var.Version)"><Binary Id="Guard" /></Package>'
        expanded = '<Package Version="0.2.2436">\n  <Binary Id="Guard"/>\n</Package>'
        variables = {'Version': '0.2.2436'}
        probe.check_expansion(template, variables, expanded)
        for altered in (template, expanded.replace('Guard', 'Other'), expanded.replace('2436', '2420')):
            with self.subTest(altered=altered), self.assertRaisesRegex(ValueError, 'Expanded installer'):
                probe.check_expansion(template, variables, altered)

    def test_unrelated_failure_or_unexpected_acceptance_needs_review(self):
        output = 'error WIX0389: directory\n' * 2 + 'error WIX0027: file\n' * 11
        expected = CompletedProcess([], 133, output)
        self.assertEqual(probe.check_linux_boundary(expected), {'WIX0389': 2, 'WIX0027': 11})
        for result in (CompletedProcess([], 0, output), CompletedProcess([], 1, 'failed to start'),
                       CompletedProcess([], 133, output + 'error WIX0118: argument')):
            with self.subTest(result=result), self.assertRaisesRegex(ValueError, 'Linux path handling'):
                probe.check_linux_boundary(result)
