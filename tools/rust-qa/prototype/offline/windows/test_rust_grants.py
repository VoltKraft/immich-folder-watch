"""Offline checks for actual credits and the independent accompanying notice."""
from pathlib import Path
import runpy
import unittest

HERE = Path(__file__).resolve().parent
G = runpy.run_path(str(HERE / 'rust_grants.py'))
ROOT = G['STD']['ROOT']


class GrantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = (ROOT / G['CREDITS']).read_bytes()
        cls.native = (ROOT / G['NATIVE']).read_bytes()
        cls.division = (ROOT / G['DIVISION_NOTICE']).read_bytes()
        cls.expected = {}
        for block in cls.runtime.split(b'\n' + b'=' * 76 + b'\n')[1:]:
            header, data = block.split(b'\n' + b'-' * 76 + b'\n\n', 1)
            for path in header.decode().splitlines()[:-1]:
                if not path.startswith('llvm-'):
                    cls.expected[path] = G['sha'](data)

    def test_exact_credits_and_companion(self):
        verify = G['originals']
        self.assertEqual(len(verify(self.runtime, self.native, self.expected)), 96)
        for runtime, native, expected in [
            (self.runtime[:-1], self.native, self.expected),
            (self.runtime, self.native.replace(b'Abseil', b'Missing'), self.expected),
            (self.runtime, self.native, dict(self.expected, COPYRIGHT='0' * 64))]:
            with self.assertRaises(ValueError):
                verify(runtime, native, expected)

    def test_distinct_2004_and_developer_permissions(self):
        texts = G['originals'](self.runtime, self.native, self.expected)
        math, ref = G['math_grants'](texts)
        self.assertEqual({name: len(paths) for name, paths in math.items()},
                         {'SunPro': 47, 'LicenseRef-Sun-2004': 4, 'BSD-2-Clause': 2, 'MIT': 2})
        self.assertNotIn('Developed at', ref['extractedText'])
        self.assertEqual(ref['extractedText'].count('is preserved.'), 2)
        del texts[math['MIT'][0]]
        with self.assertRaisesRegex(ValueError, 'Different math'):
            G['math_grants'](texts)

    def test_only_exact_x64_delivery_counts_as_installed(self):
        def observe(label, data):
            return G['accompanying'](label, self.division, {'additions': {}}, installed=data)
        self.assertTrue(observe('x64', None)['separateFromInstaller'])
        self.assertFalse(observe('x64', self.division)['separateFromInstaller'])
        for label, data in [('x64', self.division[:-1]), ('arm64', self.division)]:
            with self.assertRaisesRegex(ValueError, 'installed division'):
                observe(label, data)

    def test_distinct_division_paths_require_complete_accompanying_material(self):
        for label in ('x64', 'arm64'):
            builtins = {'additions': {}}
            row = G['accompanying'](label, self.division, builtins)
            self.assertTrue(row['separateFromInstaller'])
            self.assertEqual('adaptation' in builtins, label == 'x64')
            self.assertEqual('BSD-2-Clause' in builtins['additions'].values(), label == 'x64')
            for owner in [b'Jacob Wells', b'Jacob F. W.', b'Aaron Kutch']:
                with self.assertRaisesRegex(ValueError, 'accompanying'):
                    G['accompanying'](label, self.division.replace(owner, b''), builtins)

    def test_literal_matches_in_other_documents_do_not_prove_delivery(self):
        matches = {path: ['repository/' + G['CREDITS']] for path in self.expected}
        coverage = dict(noLiteralMatch=[], literalMatches=matches)
        G['delivery'](coverage, self.expected)
        matches['COPYRIGHT'] = ['repository/' + G['NATIVE']]
        with self.assertRaisesRegex(ValueError, 'package'):
            G['delivery'](coverage, self.expected)

    def test_wrong_role_or_platform_fails_before_library_selection(self):
        inputs = G['STD']['link_inputs']
        target = G['TARGETS']['x64'][0]
        row = dict(target=target, compilerUnits=dict(target=target, binary=G['APPS']['worker']),
                   gnullvm=dict(stdSha256=G['STD']['PINS']['x86_64']))
        with self.assertRaisesRegex(ValueError, 'Different executable'):
            inputs(row, target, G['APPS']['desktop'], {})
        with self.assertRaisesRegex(ValueError, 'Wrong Rust target'):
            inputs(row, G['TARGETS']['arm64'][0], G['APPS']['worker'], {})
