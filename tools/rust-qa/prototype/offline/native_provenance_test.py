"""Small offline negative controls for native_provenance.py."""
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import native_provenance as audit


class AttributionTests(unittest.TestCase):
    def setUp(self):
        self.path = 'crypto/source.c'
        self.data = b'/* Copyright Example */\nint x;\n/* SPDX-License-Identifier: MIT */\n'
        self.files = {self.path: self.data}
        spans = audit.source_notices.ranges(self.data)
        self.assertEqual(len(spans), 2)
        self.row = dict(sha256=audit.sha(self.data), ranges=spans)
        self.notices = audit.source_notices.excerpt_members(self.row, self.data)
        self.record = dict(sourceAttributions={self.path: self.row}, notices=list(self.notices))

    def verify(self):
        return audit.attribution(self.path, self.files, self.record, self.notices)

    def test_require_the_extra_generator_credit_only_for_the_reviewed_build(self):
        comment = b'# Assembler by Author A\n'
        raw = self.data + comment
        self.files[self.path] = raw
        self.row['sha256'] = audit.sha(raw)
        credit = dict(sha256=audit.sha(raw), ranges=audit.source_notices.blocks(raw, [(len(self.data), len(raw))]))
        self.verify()
        with self.assertRaisesRegex(ValueError, 'attribution'):
            audit.attribution(self.path, self.files, self.record, self.notices, credit)
        self.row['ranges'].extend(credit['ranges'])
        self.notices.update(audit.source_notices.excerpt_members(credit, raw))
        self.record['notices'] = list(self.notices)
        result = audit.attribution(self.path, self.files, self.record, self.notices, credit)
        self.assertEqual(result['ranges'], 3)
        with self.assertRaisesRegex(ValueError, 'attribution'):
            self.verify()

    def test_exact_ranges_and_source(self):
        self.assertEqual(self.verify()['notices'], sorted(self.notices))
        self.files[self.path] += b'int y;'
        with self.assertRaisesRegex(ValueError, 'attribution'):
            self.verify()

    def test_cannot_drop_range_even_if_notice_map_agrees(self):
        self.row['ranges'].pop()
        self.record['notices'].pop()
        with self.assertRaisesRegex(ValueError, 'attribution'):
            self.verify()

    def test_text_must_be_present_and_assigned_to_the_right_crate(self):
        path = self.record['notices'].pop()
        with self.assertRaisesRegex(ValueError, 'excerpt'):
            self.verify()
        self.record['notices'].append(path)
        self.notices[path] += b'changed'
        with self.assertRaisesRegex(ValueError, 'excerpt'):
            self.verify()

    def test_shared_generator_and_reviewed_translator_only(self):
        script = 'crypto/fipsmodule/sha/asm/sha512-x86_64.pl'
        sources = {f'pregenerated/sha{bits}-x86_64-elf.S': script for bits in (256, 512)}
        files = {script: b'"${dir}../../../perlasm/x86_64-xlate.pl"', audit.XLATE: b'translator'}
        for path in sources:
            self.assertEqual(audit.generator_inputs(path, sources, files), [script, audit.XLATE])
        for bad in ({script: b'"${dir}../../perlasm/x86_64-xlate.pl"'},
                    {'crypto/fipsmodule/sha/asm/x86_64-xlate.pl': b'local'}):
            with self.assertRaisesRegex(ValueError, 'translator'):
                audit.generator_inputs(path, sources, files | bad)


class MemberTests(unittest.TestCase):
    def setUp(self):
        self.path = 'crypto/source.c'
        self.member = dict(sha256='a'*64, source=dict(path=self.path), retainedSections=2, extracted=True,
                           text=dict(textBytes=8, textSections=1, identicalBytes=3, relocationBytes=4,
                                     REX_GOTPCRELX=1, movToLea=1))
        self.library = dict(members={'0123456789abcdef-source.o': self.member},
                            totals=dict(objects=1, extracted=1, withText=1, **self.member['text']))

    def check(self, count=1):
        return audit.contributions(self.library, {self.path}, count)

    def test_distinguishes_extracted_retained_and_unreferenced(self):
        self.assertEqual(self.check()['withText'], 1)
        self.member['text'] = {}
        self.library['totals'] = dict(objects=1, extracted=1, withText=0)
        self.assertEqual(self.check()['withText'], 0)
        self.member.update(retainedSections=0, extracted=False)
        self.library['totals'].pop('extracted')
        self.assertNotIn('extracted', self.check(0))

    def test_wrong_target_source_or_counts(self):
        with self.assertRaisesRegex(ValueError, 'counts'):
            self.check(0)
        self.member['source']['path'] = 'another/source.c'
        with self.assertRaisesRegex(ValueError, 'object set'):
            self.check()

    def test_unextracted_member_cannot_contribute(self):
        self.member['extracted'] = False
        with self.assertRaisesRegex(ValueError, 'contribution'):
            self.check()

    def test_no_invented_text_or_relocation_bytes(self):
        self.member['text']['identicalBytes'] += 1
        self.library['totals']['identicalBytes'] += 1
        with self.assertRaisesRegex(ValueError, 'contribution'):
            self.check()
        self.member['text']['relocationBytes'] -= 1
        self.library['totals']['relocationBytes'] -= 1
        with self.assertRaisesRegex(ValueError, 'contribution'):
            self.check()


class ArchiveTests(unittest.TestCase):
    def test_independent_action_digest_and_limit(self):
        with tempfile.TemporaryDirectory() as area:
            path = Path(area)/'archive.zip'
            path.write_bytes(b'capture')
            self.assertEqual(audit.authenticated(path, audit.sha(b'capture'), 7), b'capture')
            for digest, limit in [(audit.sha(b'capture'), 6), (audit.sha(b'other'), 7)]:
                with self.assertRaisesRegex(ValueError, 'archive'):
                    audit.authenticated(path, digest, limit)

    def test_cross_revision_capture_with_recomputed_internal_sums(self):
        archive = io.BytesIO()
        rows = {'result.json': {'revision': 'other'}, 'object-index.json': {}, 'linked-objects.json': {}}
        with zipfile.ZipFile(archive, 'w') as z:
            sums = ''
            for path, obj in rows.items():
                data = json.dumps(obj).encode()
                sums += f'{audit.sha(data)}  {path}\n'
                z.writestr('link/' + path, data)
            z.writestr('SHA256SUMS', '')
            z.writestr('link/SHA256SUMS', sums)
        with self.assertRaisesRegex(ValueError, 'Different package'):
            audit.replay(archive.getvalue(), 'selected', 'archive', {'compiler.json': b'{}'})


if __name__ == '__main__':
    unittest.main()
