"""MinGW source permissions and matching control inputs. No compiler calls."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

import mingw_grants as grants


class MinGWGrants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = Path(__file__).resolve().parents[5] / 'rust/audit/notices'
        cls.members = {'repository/rust/audit/notices/' + p.name: p.read_bytes()
                       for p in directory.glob('mingw-w64-*')}

    def test_scoped_license_references_and_exact_text(self):
        for arch in ('x86_64', 'aarch64'):
            with self.subTest(arch=arch):
                expression, records = grants.selection(arch, self.members)
                refs = [row['licenseId'] for row in records]
                self.assertEqual(len(refs), 3 if arch == 'x86_64' else 2)
                self.assertEqual(set(expression.split(' AND ')), set(refs) |
                                 ({'ZPL-2.1', 'SMLNJ'} if arch == 'x86_64' else {'ZPL-2.1'}))
                for row in records:
                    self.assertTrue(any(row['extractedText'].encode() in raw for raw in self.members.values()))
                self.assertIn('Public Domain', records[0]['extractedText'])
                self.assertIn('use, modify or distribute it freely', records[1]['extractedText'])
                if arch == 'x86_64':
                    self.assertIn('without restriction of copyright', records[2]['extractedText'])
        with self.assertRaisesRegex(ValueError, 'target'):
            grants.selection('i686', self.members)

    def test_all_lucent_dates_and_both_grants_are_required(self):
        for name, old in [('credits.txt', date) for date in grants.DATES] + [
                (grants.RUNTIME, 'written prior'), ('COPYING', 'endorse or promote'),
                ('DISCLAIMER', 'the date of')]:
            with self.subTest(phrase=old):
                members = self.members.copy()
                key = grants.BASE + name
                members[key] = members[key].replace(old.encode(), b'changed')
                with self.assertRaises(ValueError):
                    grants.selection('x86_64', members)

    def test_mismatched_review_rejected(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / 'crt.json').write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'Different original evidence'):
                grants.reports(folder)

    def test_compares_dependencies_even_when_object_matches(self):
        before = dict(objectSha256='crt', inputs=['a.h', 'stdarg.h'], withoutGccHeader=['a.h'])
        original = dict(crt=dict(objects={'x': {'source.c': before}}),
                        unwind=dict(objects={'x': {'unwind': 'bytes'}}, headers={'x': {'b.h': 'text'}}))
        after = dict(objectSha256='crt', inputs=['a.h'])
        crt = SimpleNamespace(sources=lambda arch: {'source.c': 'group'}, rebuild=lambda *args: after)
        unwind = SimpleNamespace(audit=lambda *args: ({'unwind': 'bytes'}, {'b.h'}))
        grants.control(None, 'x', original, unwind, crt)
        after['inputs'].append('stdarg.h')
        with self.assertRaisesRegex(ValueError, 'CRT control'):
            grants.control(None, 'x', original, unwind, crt)
        after['inputs'].pop()
        unwind.audit = lambda *args: ({'unwind': 'bytes'}, {'unknown.h'})
        with self.assertRaisesRegex(ValueError, 'libunwind control'):
            grants.control(None, 'x', original, unwind, crt)


if __name__ == '__main__':
    unittest.main()
