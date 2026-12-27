"""Small offline controls for the single-README and extra source line comparisons."""
from pathlib import Path
import unittest
from unittest.mock import patch

import cargo_readme_ranges as audit
from test_cargo_readme import EXPRESSION, KEY, TARGET, sample


class ReadmeRanges(unittest.TestCase):
    def test_refuse_unbound_worksheet_before_opening_archives(self):
        with (patch.object(Path, 'read_bytes', return_value=b'{}'),
              patch.object(audit.ledger.notices, 'digest', return_value=audit.MANIFEST),
              self.assertRaisesRegex(ValueError, 'worksheet')):
            audit.verify(Path('unused'), Path('sample'))

    def test_original_workspace_field_does_not_replace_normalized_declaration(self):
        base = b'[package]\nname="anstyle"\nversion="1.0.14"\n'
        files = {'Cargo.toml.orig': base + b'license.workspace=true\n',
                 'Cargo.toml': base + b'license="MIT OR Apache-2.0"\n'}
        key = 'anstyle v1.0.14'
        result = audit.declarations(key, files, EXPRESSION)
        self.assertEqual(result['Cargo.toml.orig']['license'], {'workspace': True})
        files['Cargo.toml'] = files['Cargo.toml.orig']
        with self.assertRaisesRegex(ValueError, 'declaration'):
            audit.declarations(key, files, EXPRESSION)

    def test_legacy_expression_is_limited_to_the_observed_keys(self):
        def manifests(name):
            raw = f'[package]\nname="{name}"\nversion="1.0.0"\nlicense="MIT/Apache-2.0"\n'.encode()
            return {'Cargo.toml': raw, 'Cargo.toml.orig': raw}
        audit.declarations('core_detect v1.0.0', manifests('core_detect'), EXPRESSION)
        with self.assertRaisesRegex(ValueError, 'declaration'):
            audit.declarations('trial v1.0.0', manifests('trial'), EXPRESSION)

    def test_preserve_owner_paths_and_range_offsets(self):
        files, row, review, _ = sample()
        audit.inspect(KEY, files, row, review, {}, {})
        path = 'crates/trial-1.2.3/LICENSE-MIT'
        review['notices']['crates/other-1.2.3/LICENSE-MIT'] = review['notices'].pop(path)
        with self.assertRaisesRegex(ValueError, 'direct notices'):
            audit.inspect(KEY, files, row, review, {}, {})
        review['files']['README.md']['ranges'][0]['start'] += 1
        with self.assertRaisesRegex(ValueError, 'ranges'):
            audit.inspect(KEY, files, row, review, {}, {})

    def test_control_cannot_pass_as_a_single_readme_case(self):
        files, row, review, _ = sample()
        with patch.object(audit, 'CONTROLS', {KEY}), self.assertRaisesRegex(ValueError, 'excerpts'):
            audit.inspect(KEY, files, row, review, {}, {})

    def test_only_complete_unindexed_lines_including_lf(self):
        with patch.object(audit, 'OFFSETS', {KEY: [('src', 2)]}):
            blocks = {}
            rows = audit.lines(KEY, {'src': b'x\ny\n'}, {}, blocks)
            self.assertEqual(blocks[rows[0]['sha256']], b'y\n')
            for raw, markers in [(b'x\ny', {}), (b'xxy\n', {}),
                                 (b'x\ny\n', {'src': dict(ranges=[dict(start=3, bytes=1)])})]:
                with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, 'unindexed'):
                    audit.lines(KEY, {'src': raw}, markers, {})

    def test_template_matches_and_extra_lines_have_different_expectations(self):
        record = dict(units={TARGET: {}}, markers={'README.md': dict(ranges=[dict(sha256='readme')])},
                      templateRanges=[dict(sha256='template')])
        blocks = {'template': b'credit\n', 'line': b'outside\n'}
        payload = {'source-notices/readme.txt': b'# License\ncredit\n'}
        args = ({audit.TEMPLATE: record}, {audit.TEMPLATE: payload}, blocks)
        result = audit.compare(TARGET, payload, *args)
        self.assertEqual(result['otherSourceMatches'], {'line': []})
        audit.compare('windows-x64', {}, *args)
        with self.assertRaisesRegex(ValueError, 'template matches'):
            audit.compare('windows-x64', payload, *args)
        with self.assertRaisesRegex(ValueError, 'additional line'):
            audit.compare(TARGET, dict(payload, other=b'prefix\noutside\n'), *args)
