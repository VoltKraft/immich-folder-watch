import unittest

import linked_sources as review


class SourceTests(unittest.TestCase):
    def test_exact_libm_excludes_intel_comment_only_for_modified_tree(self):
        name = 'libm v0.2.16'
        terms, upstream, kit, tree = review.REPLACEMENTS[name]
        row = dict(archiveSha256=upstream, sourceProjection=dict(archiveSha256=kit),
                   verifiedReconstruction=dict(archiveSha256=kit), compilerTree=dict(compilerTreeSha256=tree))
        self.assertIn('SunPro', review.source(name, row, {}, {})['terms'])
        for key in ('sourceProjection', 'verifiedReconstruction', 'compilerTree'):
            changed = dict(row)
            changed[key] = dict.fromkeys(row[key], 'different')
            with self.assertRaisesRegex(ValueError, 'Different reduced'):
                review.source(name, changed, {}, {})
        del row['sourceProjection']
        with self.assertRaisesRegex(ValueError, 'Missing reduced'):
            review.source(name, row, {name: dict(sourceLicense='MIT')}, {})

    def test_top_level_choice_cannot_replace_the_worksheet(self):
        row = dict(archiveSha256='A', reviewedTopLevelLicense='MIT', licenseConcluded=review.UNKNOWN)
        with self.assertRaisesRegex(ValueError, 'Undecided'):
            review.source('crate', row, {}, {})
        prior = dict(crate=dict(archiveSha256='A', sourceLicense='MIT AND Unicode-3.0'))
        self.assertEqual(review.source('crate', row, prior, {})['terms'], 'MIT AND Unicode-3.0')
        row['archiveSha256'] = 'B'
        with self.assertRaisesRegex(ValueError, 'Different original'):
            review.source('crate', row, prior, {})

    def test_reject_stale_decisions(self):
        with self.assertRaisesRegex(ValueError, 'Different source decisions'):
            review.evidence(b'{}', b'{}')

    def test_generic_isc_does_not_replace_the_actual_webpki_variant(self):
        from unittest.mock import Mock
        texts = Mock()
        texts.read.return_value = b'ISC'
        with self.assertRaisesRegex(ValueError, 'Different permission for rustls-webpki'):
            review.variants(texts, {})
