"""Small controls for the excerpt index, independent of the retained package archives."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import unittest

import notice_excerpt_index as worksheet


class ExcerptIndexTests(unittest.TestCase):
    def setUp(self):
        self.revision = '1' * 40
        self.text = hashlib.sha256(b'example').hexdigest()
        self.path = 'source-notices/' + self.text + '.txt'
        self.span = dict(sha256=self.text, start=10, bytes=7)
        self.targets = {t: dict(manifestSha256=str(n) * 64, modifiedSources={}, openPackages=dict(Cargo=3))
                        for n, t in enumerate(worksheet.TARGETS)}
        self.rows, self.opened = {}, {}
        for key in ('one', 'twice', 'xml'):
            grants = {'protocol.xml': {}} if key == 'xml' else {}
            files = {} if grants else {'src/example.rs': dict(sha256='f' * 64, ranges=[deepcopy(self.span)])}
            if key == 'twice':
                files['src/example.rs']['ranges'].append(dict(self.span, start=40))
            notices = {'protocol.xml': 'e' * 64} if grants else {self.path: self.text}
            self.rows[key] = dict(files=files, grants=grants, notices=notices, selected='MIT',
                                  compilerTree=dict(files=2), archiveSha256='a' * 64,
                                  targets=dict.fromkeys(self.targets), conclusion='NOASSERTION')
            self.opened[key] = dict(selected='MIT', archiveSha256='a' * 64, notices=1,
                                    attributedSources=len(files), protocolGrants=len(grants),
                                    manifestRowSha256={t: str(n+4) * 64 for n, t in enumerate(self.targets)})
        self.report = dict(targets=self.targets, openCargo=self.opened, fileReview=self.rows,
                           revision=self.revision, distinctOpenCargo=3)

    def build(self):
        raw = json.dumps(self.report).encode()
        return worksheet.index(raw, self.revision, hashlib.sha256(raw).hexdigest())

    def add_shader(self):
        root = Path(__file__).resolve().parents[4]
        kit = 'tools/rust-qa/kit-sources.json'
        sources = json.loads((root / kit).read_bytes())
        key, crate = 'egui-wgpu v0.37.0', 'egui-wgpu-0.37.0'
        paths = [kit] + ['rust/audit/notices/' + name for name in
                         ('egui-Apache-2.0', 'egui-MIT', 'reduced-sources.md', 'samples-8.md')]
        notices = {'repository/' + path: hashlib.sha256((root / path).read_bytes()).hexdigest() for path in paths}
        projection = dict(archiveSha256=sources['archives'][crate], reviewSha256=notices['repository/' + kit])
        tree = dict(originalSha256=sources['upstream'][crate], files=12, transformations=sources['changes'][crate],
                    compilerTreeSha256='f23fa1b8edb5cd37c0c2637e4b7b750786c5fddd3371e5f694b5e271eace1178')
        pin = '4d5002157c07e2b9508ed696f1a93887569e2e5f1b77c6598406b0b8e0ef5902'
        self.rows[key] = dict(files={}, grants={}, notices=notices, selected='MIT', compilerTree=tree,
                              archiveSha256=tree['originalSha256'], targets=dict.fromkeys(self.targets),
                              sourceProjection=projection, conclusion='NOASSERTION')
        self.opened[key] = dict(selected='MIT', declared='MIT OR Apache-2.0', archiveSha256=tree['originalSha256'],
                                attributedSources=0, protocolGrants=0, notices=len(notices),
                                manifestRowSha256=dict.fromkeys(self.targets, pin))
        for target in self.targets.values():
            target['modifiedSources'][key] = dict(manifestRowSha256=pin, archiveSha256=tree['originalSha256'],
                compilerTree=deepcopy(tree), licenseConcluded='NOASSERTION', verifiedReconstruction=projection.copy())
            target['openPackages']['Cargo'] += 1
        self.report['distinctOpenCargo'] += 1
        return key

    def test_shader_replacement_has_its_own_evidence_without_an_excerpt(self):
        key = self.add_shader()
        result = self.build()
        self.assertEqual(result['projectionOnly'], [key])
        self.assertEqual(result['counts']['projectionOnlyCargo'], 1)
        self.assertEqual(result['protocolOnly'], ['xml'])
        self.assertEqual(result['counts']['ranges'], 3)
        self.assertEqual(result['cargo'][key]['sourceProjection'], self.rows[key]['sourceProjection'])

    def test_shader_needs_the_reviewed_sources_and_each_target_receipt(self):
        key = self.add_shader()
        row = self.rows[key]
        changed = self.targets['linux-arm64']['modifiedSources']
        for obj, field, bad in [
                (row, 'sourceProjection', {}), (row['compilerTree'], 'files', 11),
                (row['compilerTree']['transformations'][0], 'filtered_sha256', 'a'*64),
                (row['notices'], 'repository/rust/audit/notices/egui-MIT', 'b'*64),
                (self.opened[key], 'declared', 'MIT'), (changed, key, None),
                (changed[key]['verifiedReconstruction'], 'reviewSha256', 'd'*64)]:
            with self.subTest(field=field):
                original, obj[field] = obj[field], bad
                with self.assertRaises(ValueError):
                    self.build()
                obj[field] = original
        del self.targets['windows-x64']['modifiedSources'][key]
        with self.assertRaises(ValueError):
            self.build()

    def test_other_empty_rows_cannot_borrow_the_shader_evidence(self):
        key = self.add_shader()
        for records in [self.rows, self.opened, *(target['modifiedSources'] for target in self.targets.values())]:
            records['unrelated'] = records.pop(key)
        with self.assertRaises(ValueError):
            self.build()

    def test_removed_projection_cannot_turn_into_a_protocol_or_historical_excerpt(self):
        key = self.add_shader()
        del self.rows[key]['sourceProjection']
        self.rows[key]['grants'] = {'unrelated.xml': {}}
        self.opened[key]['protocolGrants'] = 1
        with self.assertRaises(ValueError):
            self.build()
        for target in self.targets.values():
            del target['modifiedSources'][key]
        self.rows[key].update(files=self.rows['one']['files'], grants={}, notices=self.rows['one']['notices'])
        self.opened[key].update(attributedSources=1, protocolGrants=0, notices=1)
        with self.assertRaises(ValueError):
            self.build()

    def test_grouping_keeps_every_reference_and_distinct_target_hashes(self):
        result = self.build()
        group = result['excerpts'][self.text]
        self.assertEqual(group['notice'], self.path)
        self.assertEqual([(r['cargo'], r['file'], r['start']) for r in group['references']],
                         [(k, 'src/example.rs', start) for k, start in [('one', 10), ('twice', 10), ('twice', 40)]])
        self.assertEqual(result['counts'], dict(cargoSharingExcerpts=2, excerpts=1, files=2, openCargo=3,
                                                protocolOnlyCargo=1, ranges=3, sharedExcerpts=1,
                                                singleRangeCargo=1, targetRows=12))
        self.assertEqual(result['singleRange'], [dict(cargo='one', excerptSha256=self.text)])
        self.assertEqual(result['protocolOnly'], ['xml'])
        self.assertEqual(result['cargo']['one']['manifestRowSha256'], self.opened['one']['manifestRowSha256'])
        for name, target in self.targets.items():
            self.assertEqual(result['targets'][name]['manifestSha256'], target['manifestSha256'])

    def test_repeated_text_in_one_crate_is_neither_shared_nor_single_range(self):
        self.rows.pop('one')
        self.opened.pop('one')
        self.report['distinctOpenCargo'] = 2
        for target in self.targets.values():
            target['openPackages']['Cargo'] = 2
        result = self.build()
        self.assertEqual(result['counts']['sharedExcerpts'], 0)
        self.assertEqual(result['singleRange'], [])

    def test_rejects_wrong_pins_duplicate_keys_and_partial_worksheet(self):
        raw = json.dumps(self.report).encode()
        for value, revision, digest in [(raw, self.revision, '0' * 64),
                                        (raw, '2' * 40, hashlib.sha256(raw).hexdigest()),
                                        (b'{"x":1,"x":2}', self.revision, hashlib.sha256(b'{"x":1,"x":2}').hexdigest())]:
            with self.assertRaises(ValueError):
                worksheet.index(value, revision, digest)
        del self.report['fileReview']
        with self.assertRaisesRegex(ValueError, 'file review'):
            self.build()

    def test_rejects_conflicting_files_or_ambiguous_spans(self):
        row = self.rows['twice']
        first = row['files']['src/example.rs']['ranges'][0]
        for obj, field, bad in [(first, 'start', -1), (first, 'start', 40), (first, 'bytes', 9),
                                (first, 'bytes', True), (first, 'sha256', 'other'),
                                (row['notices'], self.path, 'e' * 64), (row, 'conclusion', 'MIT')]:
            before = obj[field]
            obj[field] = bad
            with self.subTest(field=field, value=bad), self.assertRaises(ValueError):
                self.build()
            obj[field] = before

    def test_rejects_different_target_or_modified_tree(self):
        target = self.targets['linux-x64']
        target['modifiedSources']['one'] = dict(manifestRowSha256='c' * 64, archiveSha256='a' * 64,
                                                compilerTree=dict(files=2), licenseConcluded='NOASSERTION')
        with self.assertRaisesRegex(ValueError, 'modified source'):
            self.build()
        target['modifiedSources'].clear()
        target['openPackages']['Cargo'] -= 1
        with self.assertRaisesRegex(ValueError, 'target count'):
            self.build()
        del self.opened['one']['manifestRowSha256']['linux-x64']
        with self.assertRaisesRegex(ValueError, 'target selection'):
            self.build()


if __name__ == '__main__':
    unittest.main()
