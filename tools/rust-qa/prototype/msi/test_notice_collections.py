"""Regression cases for mixed credit scopes and literal reproduction."""
import io
import re
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import notice_collections as credits


class CreditCollections(unittest.TestCase):
    def setUp(self):
        self.files = credits.checkout()

    def test_partial_text_and_donor_choice_stay_distinct(self):
        with patch.object(credits, 'check_ietf') as check:
            result = credits.inspect(self.files, b'fixture')
        self.assertEqual(set(check.call_args.args[1]), {298})
        self.assertEqual((result['quotations'], result['uniqueQuotations']), (192, 167))
        self.assertEqual(len(result['embeddedDigestMatches']), 13)
        docs = result['documents']
        by_line = {part['first']: part for part in docs['samples-8.md']['parts']}
        self.assertNotEqual(by_line[248]['sha256'], by_line[422]['sha256'])
        self.assertEqual(docs['libc-resolution.md']['parts'], [])
        for name in ('mingw-w64', 'pxfm', 'vello'):
            path = name + '-credits.txt'
            parts = docs[path]['parts']
            spans = [i for part in parts for i in range(part['first'], part['last']+1)]
            self.assertEqual(spans, list(range(1, len(self.files[path].splitlines()) + 1)))

    def test_runtime_source_blocks_must_match_their_own_digest(self):
        folder = Path(__file__).resolve().parents[4]
        raw = (folder/'rust/audit/notices/rust-runtime-credits.txt').read_bytes()
        result = credits.runtime(raw)
        self.assertEqual((len(result['sources']), result['uniqueTexts']), (96, 42))
        changed = raw.replace(b'The Rust Project is dual-licensed', b'changed')
        with patch.object(credits, 'RUNTIME', credits.digest(changed)), self.assertRaisesRegex(ValueError, 'block'):
            credits.runtime(changed)

    def test_historical_and_current_quote_boundaries_cannot_be_mixed(self):
        lines = self.files['native-supplement.md'].splitlines(keepends=True)
        with self.assertRaisesRegex(ValueError, 'Missing quotation'):
            list(credits.sections(lines, 'native-supplement', historical=True))
        historical = lines[:290] + [b'```text'] + [b'line'] * 38 + [b'```', b''] + lines[293:]
        spans = list(credits.sections(historical, 'native-supplement', historical=True))
        self.assertEqual([start for start, _, _ in spans[-2:]], [292, 336])
        with self.assertRaisesRegex(ValueError, 'Missing quotation'):
            list(credits.sections(historical, 'native-supplement'))

    def test_changes_outside_quotations_also_block_review(self):
        for name, old in [('data-17.md', b'craigster0'), ('pxfm-credits.txt', b'2026-12-19'),
                          ('mingw-w64-credits.txt', b'1998-2000'), ('ports-resolution.md', b'arboard')]:
            data = self.files[name].replace(old, b'')
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'credit collection'):
                credits.inspect({**self.files, name: data}, b'')

    def test_tlp_allows_page_break_and_template_year_only(self):
        original = (b'First 2 IETF Trust Legal Provisions Relating to IETF Documents Effective Date: '
                    b'December 28, 2009 clause Copyright (c) <insert year> IETF Trust')
        quotes = {292: b'First\nclause', 336: b'Copyright (c) 2014 IETF Trust'}
        with patch.object(credits, 'TLP', credits.digest(original)):
            credits.check_ietf(original, quotes)
            credits.check_ietf(original, {298: quotes[336]})
            with self.assertRaisesRegex(ValueError, 'transcript'):
                credits.check_ietf(original + b'!', quotes)
            for changed in [{292: b'First altered clause'}, {336: b'Copyright (c) 2015 IETF Trust'}]:
                with self.assertRaisesRegex(ValueError, 'IETF terms'):
                    credits.check_ietf(original, {**quotes, **changed})

    def test_cross_target_credits_do_not_cover_new_material(self):
        table = self.files['portable-source-credits.md'].decode()
        rows = re.findall(r'\| `([^`]+)` \| `([a-f0-9]{64})`', table)
        packages = {name: dict(archiveSha256=sha) for name, sha in rows[:31]}

        def review(extra=b''):
            with ZipFile(io.BytesIO(), 'w') as archive:
                for n in range(3):
                    archive.writestr('source-notices/' + str(n), b'// https://stackoverflow.com/questions/1\n' + extra)
                return credits.cross_references(self.files, packages, archive)

        self.assertEqual(len(review()['outsideTarget']), 9)
        with patch.dict(packages, {'fastrand v2.5.0': {}}), self.assertRaisesRegex(ValueError, 'fastrand'):
            review()
        with patch.dict(packages[rows[0][0]], archiveSha256='changed'), self.assertRaisesRegex(ValueError, 'crate'):
            review()
        with self.assertRaisesRegex(ValueError, 'fastrand'):
            review(b'// craigster0')
        with self.assertRaisesRegex(ValueError, 'Stack Overflow'):
            review(b'code')
