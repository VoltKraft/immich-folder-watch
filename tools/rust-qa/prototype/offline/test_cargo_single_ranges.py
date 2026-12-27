"""Synthetic controls for the remaining single-range Cargo comparison."""
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import cargo_single_ranges as audit
from test_cargo_readme import EXPRESSION, KEY, TARGET, sample


def refresh_tree(files, review):
    hashes = {path: audit.sha(data) for path, data in files.items()}
    tree = review['compilerTree']
    tree.update(files=len(files), compilerTreeSha256=audit.sha(audit.canonical(hashes) + b'\n'))


class SingleRanges(unittest.TestCase):
    def test_require_the_control_pin_and_a_fresh_candidate_worksheet(self):
        with patch.object(audit.ledger, 'collect') as collect:
            with self.assertRaisesRegex(ValueError, 'Unreviewed revision'):
                audit.verify(None, None, '0' * 40, audit.WORKSHEET)
            with self.assertRaisesRegex(ValueError, 'control worksheet'):
                audit.verify(None, None, audit.CONTROL, '0' * 64)
            with patch.object(Path, 'read_bytes', return_value=b'{}'), self.assertRaisesRegex(ValueError, 'SHA-256'):
                audit.verify(None, Path('candidate'), audit.CANDIDATE, audit.WORKSHEET)
            collect.assert_not_called()

    def test_subtract_earlier_groups_and_keep_all_compiler_roles(self):
        keys = [f'trial-{i:02} v1.0' for i in range(94)]
        variants = [dict(cargo=k, ranges=1 if i >= 7 else 2, manifestRowSha256='f' * 64,
                         units={TARGET: {'worker': ['unit']}}) for i, k in enumerate(keys)]
        selected = {v['cargo']: v for v in variants[77:]}
        key_hash = audit.sha(''.join(k + '\n' for k in selected).encode())
        pair_hash = audit.sha(''.join(f"{k}  {TARGET}  {v['manifestRowSha256']}\n"
                                      for k, v in selected.items()).encode())
        history = audit.reader.cargo_history
        with (patch.object(Path, 'read_text', return_value=''),
              patch.object(history, 'source_decisions', return_value=dict.fromkeys(keys[:18])),
              patch.object(audit.reader, 'selection', return_value=dict.fromkeys(keys[18:34])),
              patch.object(audit.special, 'KEYS', set(keys[34:41])),
              patch.object(audit.ranges, 'selection',
                           return_value=dict.fromkeys(set(keys[41:77]) | audit.ranges.CONTROLS)),
              patch.multiple(audit, KEYS=key_hash, PAIRS=pair_hash, ROWS=audit.sha(audit.canonical(selected)))):
            self.assertEqual(audit.selection(variants, {}, {}), selected)
            duplicate = variants[:-1] + [variants[-2]]
            with self.assertRaisesRegex(ValueError, 'selection'):
                audit.selection(duplicate, {}, {})
            variants[-1]['units'][TARGET]['desktop'] = ['unit']
            with self.assertRaisesRegex(ValueError, 'compiler roles'):
                audit.selection(variants, {}, {})

    def test_inheritance_is_specific_to_original_manifest_and_field(self):
        for key in ('egui-wgpu v0.37.0', 'wgpu v30.0.0', 'winnow v1.0.5'):
            name, version = key.split(' v')
            prefix = f'[package]\nname="{name}"\n'
            literal = f'version="{version}"\n'
            inherited = 'version.workspace=true\n'
            original = literal if name == 'winnow' else inherited
            files = {'Cargo.toml': (prefix + literal + f'license="{EXPRESSION}"\n').encode(),
                     'Cargo.toml.orig': (prefix + original + 'license.workspace=true\n').encode()}
            with self.subTest(key=key):
                audit.declarations(key, files, EXPRESSION)
                swapped = inherited if original == literal else literal
                wrong = (prefix + swapped + 'license.workspace=true\n').encode()
                with self.assertRaisesRegex(ValueError, 'workspace declaration'):
                    audit.declarations(key, {**files, 'Cargo.toml.orig': wrong}, EXPRESSION)
                with self.assertRaisesRegex(ValueError, 'declaration'):
                    audit.declarations(key, {**files, 'Cargo.toml': files['Cargo.toml.orig']}, EXPRESSION)

    def test_arraydeque_legacy_spelling_keeps_the_normalized_declaration(self):
        raw = b'[package]\nname="arraydeque"\nversion="0.5.1"\nlicense="MIT/Apache-2.0"\n'
        files = {'Cargo.toml': raw, 'Cargo.toml.orig': raw}
        audit.declarations('arraydeque v0.5.1', files, EXPRESSION)
        with self.assertRaisesRegex(ValueError, 'normalized'):
            audit.declarations('arraydeque v0.5.1', files, 'MIT')

    def test_original_offsets_and_noassertion_are_required(self):
        files, row, review, _ = sample()
        audit.inspect(KEY, files, row, review, audit.CONTROL)
        with self.assertRaisesRegex(ValueError, 'source review'):
            audit.inspect(KEY, files, dict(row, conclusion='MIT'), review, audit.CONTROL)
        review['files']['README.md']['ranges'][0]['start'] += 1
        with self.assertRaisesRegex(ValueError, 'attribution range'):
            audit.inspect(KEY, files, row, review, audit.CONTROL)

    def test_search_unindexed_source_files_for_an_extra_marker(self):
        files, row, review, _ = sample()
        files['src/shader.wgsl'] = b'// Copyright example\n'
        refresh_tree(files, review)
        with self.assertRaisesRegex(ValueError, 'attribution range'):
            audit.inspect(KEY, files, row, review, audit.CONTROL)

    def test_nested_notice_and_dep5_must_keep_their_own_paths(self):
        files, row, review, _ = sample()
        for path in ('src/spin/LICENSE', '.reuse/dep5'):
            files[path] = b'identical'
            review['notices']['crates/trial-1.2.3/' + path] = audit.sha(files[path])
        refresh_tree(files, review)
        audit.inspect(KEY, files, row, review, audit.CONTROL)
        for path in ('src/spin/LICENSE', '.reuse/dep5'):
            wrong = deepcopy(review)
            wrong['notices']['crates/other-1.2.3/' + path] = wrong['notices'].pop('crates/trial-1.2.3/' + path)
            with self.assertRaisesRegex(ValueError, 'notice set'):
                audit.inspect(KEY, files, row, wrong, audit.CONTROL)

    def test_supplement_must_match_revision_blob(self):
        files, row, review, _ = sample()
        path = 'rust/audit/notices/trial-MIT'
        review['notices']['repository/' + path] = audit.sha(b'original')
        with (patch.object(audit, 'SUPPLEMENTS', {KEY: ('trial-MIT',)}),
              patch.object(audit.native, 'git', return_value=b'original') as git):
            audit.inspect(KEY, files, row, review, audit.CANDIDATE)
            git.assert_called_once_with('cat-file', 'blob', audit.CANDIDATE + ':' + path)
            git.return_value = b'changed'
            with self.assertRaisesRegex(ValueError, 'notice set'):
                audit.inspect(KEY, files, row, review, audit.CANDIDATE)

    def test_compare_target_ownership_manifest_and_complete_bytes(self):
        files, row, review, _ = sample()
        _, texts = audit.inspect(KEY, files, row, review, audit.CONTROL)
        package = dict(notices=sorted(texts))
        row['manifestRowSha256'] = audit.ledger.notices.manifest_row_sha256(package)

        def compare(packages, data):
            manifest = dict(platform=TARGET, revision=audit.CONTROL, packages=packages)
            payload = {**data, 'manifest.json': json.dumps(manifest).encode()}
            return audit.compare(TARGET, payload, {KEY: row}, {KEY: texts}, audit.CONTROL)

        self.assertEqual(compare({KEY: package}, texts)['noticeOccurrences'], 3)
        with self.assertRaisesRegex(ValueError, 'owner set'):
            compare({}, texts)
        with self.assertRaisesRegex(ValueError, 'manifest row'):
            compare({KEY: dict(package, notices=package['notices'][:-1])}, texts)
        for path in texts:
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'packaged bytes'):
                compare({KEY: package}, {**texts, path: texts[path] + b'\n'})
