"""Portable controls for the distinction between source decisions and shipped notices."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import cargo_license_decisions as audit
finally:
    sys.path.pop(0)


class Decisions(unittest.TestCase):
    def test_decisions_are_pinned_to_the_reviewed_archives(self):
        table = audit.TABLE.read_text(encoding='utf-8')
        records = audit.decisions(table)
        self.assertEqual(len(records), 114)
        self.assertEqual(records['self_cell v1.3.0']['sourceLicense'], 'Apache-2.0')
        self.assertEqual(records['cfg_aliases v0.2.2']['sourceLicense'], 'MIT')
        self.assertEqual(records['bytemuck v1.25.2']['sourceLicense'], 'MIT')
        self.assertNotIn('zbus-lockstep v0.5.2', records)
        for changed in (table.replace('Apache | Apache-2.0', 'Apache | GPL-2.0-only'),
                        table.replace('anstyle v1.0.14', 'anstyle v1.0.15')):
            with self.assertRaisesRegex(ValueError, 'Changed source decision'):
                audit.decisions(changed)

    def test_credit_is_retained_and_complete_terms_are_required(self):
        terms = (audit.ROOT/'rust/audit/notices/accesskit-MIT').read_bytes()
        files = {'LICENSE-MIT': b'Copyright 2026 Example\n'+terms}
        decision = dict(sourceLicense='MIT', grant='LICENSE-MIT')
        audit.verify_grant('sample', decision, files)
        self.assertTrue(files['LICENSE-MIT'].startswith(b'Copyright'))
        for changed in (terms.replace(b'shall be included', b'may be included'), terms[:-30]):
            with self.assertRaisesRegex(ValueError, 'Different MIT terms'):
                audit.verify_grant('sample', decision, {'LICENSE-MIT': changed})

    def test_optional_phrase_is_limited_to_the_reviewed_variant(self):
        terms = b' '.join((audit.ROOT/'rust/audit/notices/accesskit-MIT').read_bytes().split())
        changed = terms.replace(b'permission notice shall',
                                b'permission notice (including the next paragraph) shall')
        decision = dict(sourceLicense='MIT', grant='LICENSE-MIT')
        audit.verify_grant('bytemuck v1.25.2', decision, {'LICENSE-MIT': changed})
        with self.assertRaisesRegex(ValueError, 'Different MIT terms'):
            audit.verify_grant('sample', decision, {'LICENSE-MIT': changed})

    def test_candidate_rejects_changed_coverage_and_source_evidence(self):
        key = 'sample v1.2.3'
        manifest = b'[package]\nname="sample"\nversion="1.2.3"\nlicense="MIT OR Apache-2.0"'
        files = {'Cargo.toml': manifest, 'Cargo.toml.orig': manifest, 'src/lib.rs': b'// Copyright 2026 Example\n',
                 'LICENSE-MIT': (audit.ROOT/'rust/audit/notices/accesskit-MIT').read_bytes()}
        decision = dict(sourceLicense='MIT', grant='LICENSE-MIT', archiveSha256='a'*64)
        row = audit.inspect(key, decision, files, None)
        target = 'linux-x64'
        review = dict(row, selected='MIT', grants={}, targets={target: None})
        report = dict(fileReview={key: review}, openCargo={key: dict(declared=row['declared'])}, revision='b'*40)
        with patch.object(audit, 'OPEN_KEYS_SHA', audit.sha(audit.canonical([key]))), \
                patch.object(audit, 'TARGETS_SHA', audit.sha(audit.canonical({key: [target]}))):
            self.assertEqual(audit.compare({key: row}, report)['matched'], {target: 1})
            for field, value in (('targets', {'windows-x64': None}), ('grants', {'foreign': {}}),
                                 ('notices', {}), ('files', {}), ('archiveSha256', 'b'*64),
                                 ('compilerTree', dict(row['compilerTree'], transformations=['patch'])),
                                 ('selected', 'Apache-2.0')):
                changed = deepcopy(report)
                changed['fileReview'][key][field] = value
                with self.subTest(field=field), self.assertRaises(ValueError):
                    audit.compare({key: row}, changed)


if __name__ == '__main__':
    unittest.main()
