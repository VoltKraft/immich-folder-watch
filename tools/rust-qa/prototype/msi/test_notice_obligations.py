"""Offline regression checks on the immutable mixed credits and nine companion files."""
import unittest
from unittest.mock import patch

from archive_rights import corpus
import notice_obligations as n


class ObligationTests(unittest.TestCase):
    def setUp(self):
        docs = corpus.checkout()
        self.previous, _ = n.classify(docs)
        self.files = {n.AUDIT + name: raw for name, raw in docs.items()}
        self.companions = {path: (n.ROOT / path.removeprefix('repository/')).read_bytes()
                           for path in n.COMPANIONS}

    def review(self):
        return n.assess(self.files, self.companions, self.previous)

    def test_scope_and_following_paragraphs(self):
        report = self.review()
        self.assertEqual(sum(report['counts'].values()), 213)
        self.assertEqual(report['counts']['associatedDocumentation'], 108)
        self.assertEqual(report['counts']['creditWithSeparateTerms'], 39)
        following = {(path.removeprefix(n.AUDIT), row['first'])
                     for path, doc in report['documents'].items() for row in doc['parts']
                     if row.get('includeNextParagraph')}
        self.assertEqual(following, {('data-followup.md', 622), ('native-followup.md', 215),
                                     ('ports-supplement.md', 366), ('ports-supplement.md', 391)})

    def test_freetype_editions(self):
        rows = self.review()['documents'][n.AUDIT + 'data-followup.md']['parts']
        links = {row['first']: row['fullText'] for row in rows if 'fullText' in row}
        self.assertEqual(links[1394]['path'], n.FTL)
        self.assertEqual(links[1407]['first'], 1438)
        self.assertNotEqual(links[1394]['sha256'], links[1407]['sha256'])

    def test_missing_acknowledgement(self):
        del self.companions[n.FINAGLE + 'NOTICE']
        with self.assertRaisesRegex(ValueError, 'companion'):
            self.review()

    def test_wrong_grant_and_circular_link(self):
        for line, reason in [(140, 'Unrelated'), (766, 'chained')]:
            with self.subTest(line=line), patch.dict(n.LINKS['portable-source-credits'], {766: line}):
                with self.assertRaisesRegex(ValueError, reason):
                    self.review()

    def test_changed_vendor_responsibility(self):
        name = n.AUDIT + 'data-followup.md'
        self.files[name] = self.files[name].replace(b'assumed by the product vendor', b'waived')
        with self.assertRaisesRegex(ValueError, 'documents'):
            self.review()

    def test_disagreeing_prior_report(self):
        self.previous[n.AUDIT + 'ports-17.md']['parts'][0]['retain'] = 'Apache-2.0'
        with self.assertRaisesRegex(ValueError, 'mixed review'):
            self.review()
