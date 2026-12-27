"""Portable controls for the private MSI reconciliation."""
from copy import deepcopy
import unittest

import msi_disposition as check


class DecisionTests(unittest.TestCase):
    def test_require_complete_unambiguous_groups(self):
        path = 'source-notices/deadbeef01.txt'
        self.assertEqual(check.groups([path], {'note': 'deadbeef'}), {path: 'note'})
        for keys in ('', 'bad00000', 'deadbeef deadbeef'):
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                check.groups([path], {'note': keys})
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            check.groups([path, path.replace('01', '02')], {'note': 'deadbeef'})

    def test_disjoint_exhaustive_sources(self):
        check.coverage('abc', 'a', 'b', 'c')
        for new in ('', 'bc', 'd', 'cd'):
            with self.subTest(new=new), self.assertRaises(ValueError):
                check.coverage('abc', 'a', 'b', new)

    def test_fold_quote_only_and_preserve_full_permission(self):
        quote = b'Z' * 90 + b' ' + b'A' * 89
        text = b'noted that "' + quote.replace(b' ', b'\n  ') + b'"'
        readme = b'.' * 929 + quote
        grant = b'a\nb'
        installed = b'.' * 17019 + grant
        result = check.quotation(text, readme, grant, installed)
        self.assertEqual(result['quoteSha256'], check.digest(quote))
        for args in [(text[:-1], readme, installed), (text, readme[1:], installed),
                     (text, readme, installed.replace(b'\n', b' ')), (text, readme, installed[:-1])]:
            with self.assertRaises(ValueError):
                check.quotation(args[0], args[1], grant, args[2])

    def setUp(self):
        self.hashes = {check.EDITOR: 'e', check.WORKER: 'w', check.NOTICES: 'n'}
        self.target = {
            'review': dict(openFiles=self.hashes.copy(), msiSha256='m', licenseDeclared=check.PROJECT,
                           licenseConcluded=check.UNKNOWN),
            'editor-lut': dict(links=dict(original=dict(imageSha256='e'))),
            'editor-portions': dict(imageSha256='e', noticesSha256='n', licenseConcluded=check.UNKNOWN),
            'worker-portions': dict(workerSha256='w', noticesSha256='n', licenseConcluded=check.UNKNOWN),
            'archive-portions': dict(msiSha256='m', noticesSha256='n', licenseConcluded=check.UNKNOWN),
            'wix-output': dict(msiSha256='m'),
        }

    def test_reject_crossed_inputs_and_changed_conclusions(self):
        check.reconcile(self.target, self.hashes)
        for key, fields in self.target.items():
            for field in fields:
                changed = deepcopy(self.target)
                if field == 'links':
                    changed[key][field]['original']['imageSha256'] = 'other'
                else:
                    changed[key][field] = 'other'
                with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                    check.reconcile(changed, self.hashes)

    def test_reject_an_extra_open_file_even_if_lists_match(self):
        self.hashes['extra'] = 'z'
        self.target['review']['openFiles'] = self.hashes.copy()
        with self.assertRaises(ValueError):
            check.reconcile(self.target, self.hashes)
