from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import worker_terms as w


class WorkerTerms(unittest.TestCase):
    def test_feature_changes_require_another_binding_review(self):
        target = 'x86_64-pc-windows-gnullvm'
        for flags in (['bundled', 'buildtime_bindgen'], ['bundled', 'loadable_extension']):
            lib = dict(package='libsqlite3-sys v0.40.0', compiledFor=[target], kinds=['lib'], features=flags)
            units = dict(target=target, binary=w.WORKER, units=[lib])
            with self.assertRaisesRegex(ValueError, 'libsqlite3-sys'):
                w.features({'compilerUnits': units}, 'x64')
            with self.assertRaisesRegex(ValueError, 'target'):
                w.features({'compilerUnits': units}, 'arm64')

    def test_relocations_are_excluded_even_at_section_boundaries(self):
        self.assertEqual(w.longest(b'abcdNONRELOCATEDefgh', [16, 0]), (4, b'NONRELOCATED'))
        self.assertEqual(w.longest(b'original', []), (0, b'original'))
        for sites in ([0, 3], [5], [-1], [1, 1]):
            with self.assertRaisesRegex(ValueError, 'COFF relocation'):
                w.longest(b'original', sites)

    def test_known_span_must_be_unique_and_at_the_reviewed_location(self):
        spans = [('test', 2, 1, 5, w.digest(b'block'))]
        self.assertEqual(w.in_image(b'00block', spans)['test']['fileOffset'], 2)
        for data in (b'00blockblock', b'0block', b'00bloc', b'00clock'):
            with self.assertRaisesRegex(ValueError, 'SQLite attribution'):
                w.in_image(data, spans)

    def test_no_rbu_claim_without_matching_positive_control(self):
        normal = b'sqlite3AtoF sqlite3Fp10Convert2'
        both = normal + b' ' + ' '.join(w.RBU).encode()
        self.assertEqual(w.controls(normal, both)['withRbuSha256'], w.digest(both))
        for name in w.RBU:
            with self.assertRaisesRegex(ValueError, name):
                w.controls(normal, both.replace(name.encode(), b''))
            with self.assertRaisesRegex(ValueError, name):
                w.controls(normal + name.encode(), both)
        with self.assertRaisesRegex(ValueError, 'decimal'):
            w.controls(b'', both)

    def test_header_does_not_replace_separate_byline(self):
        first = b'Licensed under the Apache License, Version 2.0'
        second = b'Written by Example'
        original = first + b'\n' + second
        spans = [dict(start=off, bytes=len(data), sha256=w.digest(data)) for off, data
                 in [(0, first), (len(first) + 1, second)]]
        record = dict(sha256=w.digest(original), ranges=spans)
        texts = Mock()
        texts.read.side_effect = [first, second]
        self.assertEqual(w.header(original, record, texts), 'Apache-2.0')
        texts.read.side_effect = [first, b'Written by Another']
        with self.assertRaisesRegex(ValueError, 'installed ring credit'):
            w.header(original, record, texts)
        texts.read.side_effect = [first, second]
        spans[1]['start'] -= 1
        with self.assertRaisesRegex(ValueError, 'installed ring credit'):
            w.header(original, record, texts)

    def test_changed_coff_cannot_inherit_source_findings(self):
        with self.assertRaisesRegex(ValueError, 'COFF'):
            w.verify_object('x64', b'other object')
        with self.assertRaisesRegex(ValueError, 'compiler inputs'):
            w.sqlite('x64', b'', {w.AMALGAMATION: b'C'},
                     dict(candidateSha256=w.digest(b'C'), memberSha256=w.OBJECTS['arm64']))

    def test_only_one_shared_displacement_is_allowed(self):
        sections = [('one', 1, 0, 5, w.digest(b'alpha')), ('two', 9, 0, 5, w.digest(b'bravo'))]
        self.assertEqual(w.in_image(b'11111alpha___bravo', sections)['two']['fileOffset'], 13)
        with self.assertRaisesRegex(ValueError, 'SQLite attribution for two'):
            w.in_image(b'11111alpha____bravo', sections)

    def test_large_displacement_requires_the_exact_reviewed_image(self):
        sections = [('one', 0, 0, 5, w.digest(b'alpha')), ('two', 8, 0, 5, w.digest(b'bravo'))]
        shift = 65540
        image = bytes(shift) + b'alpha___bravo'
        with patch.dict(w.REVIEWED_SHIFTS, {w.digest(image): shift}):
            self.assertEqual(w.in_image(image, sections)['two']['fileOffset'], shift + 8)
            with self.assertRaisesRegex(ValueError, 'SQLite attribution'):
                w.in_image(b'x' + image[1:], sections)

    def test_reviewed_shift_still_checks_every_span_and_its_uniqueness(self):
        sections = [('one', 0, 0, 5, w.digest(b'alpha')), ('two', 8, 0, 5, w.digest(b'bravo'))]
        for data in (b'alpha___wrong', b'alpha____bravo', b'alpha___bravobravo', b'alpha___bravoalpha'):
            with self.subTest(data=data), patch.dict(w.REVIEWED_SHIFTS, {w.digest(data): 0}):
                with self.assertRaisesRegex(ValueError, 'SQLite attribution'):
                    w.in_image(data, sections)

    def test_header_control_requires_all_compiled_members_and_omits_nasm_inputs(self):
        compiled = {str(n) + '.o': w.digest(str(n).encode()) for n in range(13)}
        members = [dict(object=name, library='lib.rlib', objectSha256=sha)
                   for name, sha in compiled.items()]
        members.append(dict(object='direct-nasm.o', library='lib.rlib'))
        self.assertEqual(w.header_control('x64', members, compiled), 13)
        with self.assertRaisesRegex(ValueError, 'header control'):
            w.header_control('x64', members + [members[0]], compiled)
        with self.assertRaisesRegex(ValueError, 'header control'):
            w.header_control('arm64', members, compiled)
        compiled['0.o'] = w.digest(b'changed')
        with self.assertRaisesRegex(ValueError, 'header control'):
            w.header_control('x64', members, compiled)
        del compiled['0.o']
        with self.assertRaisesRegex(ValueError, 'header control'):
            w.header_control('x64', members, compiled)

    def test_changed_generated_module_is_rejected(self):
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            stage = work / 'stage'
            manifest = stage / 'rust/crates/example/Cargo.toml'
            target = 'x86_64-pc-windows-gnullvm'
            path = Path('target') / target / 'release/build/serde/id/out/private.rs'
            (work / path).parent.mkdir(parents=True)
            (work / path).write_bytes(b'different')
            dep = work / 'serde.d'
            dep.write_text('target: ' + str(w.FIXED / path) + '\n')
            with self.assertRaisesRegex(ValueError, 'Different generated source serde/private.rs'):
                w.dependency_files(work, stage, target, manifest, dep)

    def test_empty_notice_assignment_cannot_pass_on_package_names_alone(self):
        texts = Mock()
        texts.read.return_value = b'{"packages":{"example":{"notices":[]}}}'
        compiler = dict(compilerUnits=dict(units=[dict(package='example')]))
        with self.assertRaisesRegex(ValueError, 'notice assignments'):
            w.worker_notices('x64', compiler, b'', texts)

    def test_header_and_compiler_reports_are_revision_specific(self):
        old = w.evidence(w.REVISION)
        new = w.evidence(w.MINIMAL_WIX)
        named = w.evidence(w.NAMED_REVISION)
        for key in ('x64', 'arm64', 'headers'):
            self.assertEqual(len({old[key], new[key], named[key]}), 3)
            for pins in (old, new, named):
                self.assertRegex(pins[key], r'^[a-f0-9]{64}$')
        with self.assertRaisesRegex(ValueError, 'Unreviewed'):
            w.evidence('c8d37c87')
