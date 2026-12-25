"""Portable controls for the distinction between source decisions and shipped notices."""
from copy import deepcopy
import io
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import cargo_license_decisions as audit
finally:
    sys.path.pop(0)


class Decisions(unittest.TestCase):
    def test_historical_locks_belong_to_candidate_even_after_source_removal(self):
        revision = 'a' * 40
        with patch.object(audit.native, 'git', return_value=b'[[package]]\nname = "old"') as git:
            locks = audit.historical_locks(revision)
        self.assertEqual(locks, {role: [{'name': 'old'}] for role in audit.LOCKS})
        self.assertEqual([c.args for c in git.call_args_list],
                         [('cat-file', 'blob', revision + ':' + p) for p in audit.LOCKS.values()])

    def test_replay_reads_retired_source_from_verified_archive_and_checks_pin(self):
        raw = b'historical'
        key = 'zbus-lockstep-macros v0.5.2'
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode='w') as archive:
            for name in ('zbus-lockstep-macros-0.5.2', *audit.kit_sources.PINS):
                item = tarfile.TarInfo('inputs/' + name + '.crate')
                item.size = len(raw)
                archive.addfile(item, io.BytesIO(raw))
        with tempfile.TemporaryDirectory() as work:
            kit = Path(work)/'kit.tar'
            kit.write_bytes(buf.getvalue())
            with patch.object(audit.notice_inventory, 'originals', return_value=(lambda kind: kind, {})), \
                    patch.object(audit.notice_inventory, 'source_tar', return_value=kit):
                for prefix in audit.kit_sources.PINS:
                    crate = ' v'.join(prefix.rsplit('-', 1))
                    self.assertEqual(audit.original([], crate, audit.sha(raw), Path('verified'), 'a'*40), raw)
                self.assertEqual(audit.original([], key, audit.sha(raw), Path('verified'), 'a'*40), raw)
                with self.assertRaisesRegex(ValueError, 'Different historical original'):
                    audit.original([], key, '0'*64, Path('verified'), 'a'*40)

    def test_decisions_are_pinned_to_the_reviewed_archives(self):
        table = audit.TABLE.read_text(encoding='utf-8')
        records = audit.decisions(table)
        self.assertEqual(len(records), 177)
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

    def test_unicode_data_keeps_both_required_licenses(self):
        manifest = b'[package]\nname="sample"\nversion="1.0.0"\nlicense="(MIT OR Apache-2.0) AND Unicode-3.0"'
        files = {'Cargo.toml': manifest, 'Cargo.toml.orig': manifest, 'src/lib.rs': b'// Copyright 2026 Example\n',
                 'LICENSE-MIT': (audit.ROOT/'rust/audit/notices/accesskit-MIT').read_bytes(),
                 'LICENSE-UNICODE': (audit.ROOT/'tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt').read_bytes()}
        decision = dict(sourceLicense='MIT AND Unicode-3.0', grant='LICENSE-MIT', archiveSha256='a'*64)
        key = 'sample v1.0.0'
        self.assertEqual(audit.top_level(audit.inspect(key, decision, files, None)), 'MIT AND Unicode-3.0')
        with self.assertRaisesRegex(ValueError, 'Unavailable license choice'):
            audit.inspect(key, dict(decision, sourceLicense='MIT'), files, None)
        files['LICENSE-UNICODE'] = files['LICENSE-UNICODE'][:-50]
        with self.assertRaisesRegex(ValueError, 'Different Unicode terms'):
            audit.inspect(key, decision, files, None)

    def test_dpi_requires_both_the_apache_grant_and_libm_terms(self):
        terms = (audit.ROOT/'rust/audit/notices/accesskit-MIT').read_bytes()
        apache = (audit.ROOT/'rust/audit/notices/egui-Apache-2.0').read_bytes()
        files = {'LICENSE': apache.replace(b'[', b'{').replace(b']', b'}'), 'LICENSE-LIBM-MIT': terms,
                 'src/libm.rs': b'// SPDX-License-Identifier: MIT'}
        decision = dict(sourceLicense='Apache-2.0 AND MIT', grant='LICENSE')
        audit.verify_grant('dpi v0.1.2', decision, files)
        for path in files:
            with self.subTest(path=path), self.assertRaises(ValueError):
                audit.verify_grant('dpi v0.1.2', decision, {**files, path: b''})

    def test_third_party_credit_cannot_be_replaced_by_another_mit_copy(self):
        terms = (audit.ROOT/'rust/audit/notices/accesskit-MIT').read_bytes()
        files = {'LICENSE-MIT': terms, 'LICENSE-THIRD-PARTY': terms}
        for key in ('atomic-waker v1.1.2', 'futures-lite v2.6.1'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'Changed third-party terms'):
                audit.verify_grant(key, dict(sourceLicense='MIT', grant='LICENSE-MIT'), files)

    def test_archive_credits_are_independent_from_the_manifest_selection(self):
        decisions = audit.decisions(audit.TABLE.read_text(encoding='utf-8'))
        for key, choice in (('idna v1.1.0', 'MIT'), ('unicode-properties v0.1.5', 'MIT AND Unicode-3.0'),
                            ('thiserror v1.0.69', 'MIT'), ('tinystr v0.8.5', 'Unicode-3.0'),
                            ('dpi v0.1.2', 'Apache-2.0 AND MIT')):
            with self.subTest(key=key):
                self.assertEqual(audit.top_level(decisions[key]), choice)

    def test_adapted_code_of_conduct_needs_a_separate_credit(self):
        path = '.github/CODE_OF_CONDUCT.md'
        item = dict(group='Covenant', sourceLicense='MIT AND CC-BY-4.0')
        files = {path: b'Adapted from Contributor Covenant version 1.4'}
        audit.verify_credits('sample', item, files, {path: {}}, {})
        for changed in ({}, {'README.md': {}}):
            with self.assertRaisesRegex(ValueError, 'Missing policy attribution'):
                audit.verify_credits('sample', item, files, changed, {})

    def test_vcpkg_named_libraries_must_remain_empty_fixtures(self):
        decision = dict(group='Fixture', sourceLicense='MIT')
        paths = {f'test-data/{i}{ext}': b'' for ext, count in (('.lib', 211), ('.dll', 120), ('.a', 10))
                 for i in range(count)}
        audit.verify_credits('vcpkg', decision, paths, {}, {})
        for mutation in ({'test-data/0.dll': b'changed'}, {'payload.lib': b''}):
            with self.assertRaisesRegex(ValueError, 'Changed vcpkg native fixtures'):
                audit.verify_credits('vcpkg', decision, {**paths, **mutation}, {}, {})

    def test_large_binding_reader_checks_the_exact_manifest_and_paths(self):
        def archive(path):
            stream = io.BytesIO()
            with tarfile.open(fileobj=stream, mode='w:gz') as package:
                for name, data in (('Cargo.toml', b'[package]\nname="windows"\nversion="0.62.2"'),
                                   (path, b'pub const EXAMPLE: u8 = 0;')):
                    item = tarfile.TarInfo('windows-0.62.2/'+name)
                    item.size = len(data)
                    package.addfile(item, fileobj=io.BytesIO(data))
            return stream.getvalue()

        key = 'windows v0.62.2'
        self.assertIn('src/lib.rs', audit.unpack(key, archive('src/lib.rs')))
        for path in ('../outside.rs', 'Cargo.toml', './src/lib.rs'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                audit.unpack(key, archive(path))

    def test_microsoft_mit_text_requires_the_exact_publisher_credits(self):
        text = (audit.ROOT/'rust/audit/notices/accesskit-MIT').read_bytes().rstrip()
        files = {'license-mit': b'Copyright Another Party\n'+text[:-1], 'license-apache-2.0': b''}
        decision = dict(group='Bindings', sourceLicense='MIT', grant='license-mit')
        with self.assertRaisesRegex(ValueError, 'Changed Microsoft terms'):
            audit.verify_grant('windows v0.62.2', decision, files)
        with self.assertRaisesRegex(ValueError, 'Different MIT terms'):
            audit.verify_grant('sample', dict(decision, group='README'), files)

    def test_preserve_both_policy_credits_and_queue_views_clause(self):
        records = audit.decisions(audit.TABLE.read_text(encoding='utf-8'))
        policy = records['rustc-hash v1.1.0']
        self.assertEqual(audit.top_level(policy), 'MIT')
        with self.assertRaisesRegex(ValueError, 'Missing Rust policy sources'):
            audit.verify_credits('rustc-hash', policy, {'CODE_OF_CONDUCT.md': b'Node.js Policy on Trolling'}, {}, {})
        path = 'src/mpsc/queue.rs'
        with self.assertRaisesRegex(ValueError, 'Missing queue terms'):
            audit.verify_credits('futures-channel', records['futures-channel v0.3.34'],
                                 {path: b'2010-2011 Dmitry Vyukov'}, {path: {}}, {})

    def test_combined_whatwg_selection_needs_the_actual_data_grant(self):
        decisions = audit.decisions(audit.TABLE.read_text(encoding='utf-8'))
        key = 'encoding_rs v0.8.44'
        item = decisions[key]
        self.assertEqual(audit.top_level(item), 'MIT AND BSD-3-Clause')
        self.assertEqual(item['sourceLicense'], 'MIT AND BSD-3-Clause AND CC0-1.0')
        files = {'LICENSE-MIT': (audit.ROOT/'rust/audit/notices/accesskit-MIT').read_bytes(),
                 'LICENSE-WHATWG': b'Another BSD owner'}
        with self.assertRaisesRegex(ValueError, 'Different WHATWG terms'):
            audit.verify_grant(key, item, files)
        with self.assertRaisesRegex(ValueError, 'Missing encoding test dedications'):
            audit.verify_credits('encoding_rs', item, files, {}, {})

    def test_plural_isc_and_short_notice_are_separate_from_declared_choices(self):
        decisions = audit.decisions(audit.TABLE.read_text(encoding='utf-8'))
        key = 'untrusted v0.9.0'
        self.assertEqual(audit.top_level(decisions[key]), 'ISC')
        with self.assertRaisesRegex(ValueError, 'Different untrusted grant'):
            audit.verify_grant(key, decisions[key], {'LICENSE.txt': b'THE AUTHOR DISCLAIMS'})
        cursor = decisions['cursor-icon v1.2.0']
        self.assertEqual(audit.top_level(cursor), 'MIT')
        with self.assertRaisesRegex(ValueError, 'Missing W3C'):
            audit.verify_credits('cursor-icon', cursor, {}, {'src/lib.rs': {'ranges': []}}, {})

    def test_port_requires_the_exact_donor_text(self):
        decisions = audit.decisions(audit.TABLE.read_text(encoding='utf-8'))
        files = {'README.md': b'vitaut/zmij/tree/b32688a1849d1b8f092c1740c61a6b05ea4679ae'}
        with self.assertRaisesRegex(ValueError, 'Missing upstream port'):
            audit.verify_credits('zmij', decisions['zmij v1.0.23'], files, {}, {})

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
