"""Mutation checks for verbatim notice comparisons."""
import unittest
from unittest.mock import patch

import notice_scope as scope


class VerbatimScope(unittest.TestCase):
    def test_only_historical_link_typo_changes(self):
        old = b'title\n' * 3 + b'text\n'
        after = b'(ttps://llvm.org/docs/DeveloperPolicy.html#legacy)\n' + b'\n' * 237 + b'text\n'
        new = after.replace(b'(ttps', b'(https')
        self.assertEqual(scope.historical(old, after, new, 'libunwind')['legacyBytes'], 5)
        with self.assertRaisesRegex(ValueError, 'legacy'):
            scope.historical(old, after, new.rstrip(), 'libunwind')
        with self.assertRaisesRegex(ValueError, 'transition'):
            scope.historical(old, after, new.replace(b'legacy', b'other'), 'libunwind')

    def test_two_compiler_sources_and_unchanged_inherited_index(self):
        base = b'index\n' * 70
        row = b'miniz               llvm/lib/Miniz/miniz.c llvm/include/miniz/miniz.h llvm/lib/Miniz/LICENSE.txt\n'
        data = base + row
        donors = dict.fromkeys(scope.DXC, data)
        donors.update({'llvmorg-3.7.0': base, 'llvmorg-3.8.0': base})
        self.assertEqual(scope.compiler_notice(data, donors)['commonBytes'], len(base))
        with self.assertRaisesRegex(ValueError, 'compiler'):
            scope.compiler_notice(data, {**donors, scope.DXC[1]: base})
        with self.assertRaisesRegex(ValueError, 'inherited'):
            scope.compiler_notice(data, {**donors, 'llvmorg-3.8.0': data})

    def test_reject_incomplete_index_even_if_both_compilers_agree(self):
        base = b'index\n' * 70
        changed = base + b'miniz\n'
        donors = dict.fromkeys(scope.DXC, changed)
        donors.update({'llvmorg-3.7.0': base, 'llvmorg-3.8.0': base})
        with self.assertRaisesRegex(ValueError, 'inherited'):
            scope.compiler_notice(changed, donors)

    def test_publisher_manifest_retains_both_terms_and_the_additional_license(self):
        context = dict(package='ring v0.17.14', selection='Apache-2.0 AND ISC')
        with patch.object(scope, 'indexes', return_value=dict(ring=context)):
            for license_id, names in [('ISC', scope.RING_FILES), ('Apache-2.0 AND ISC', scope.RING_FILES[:-1])]:
                source = f'[package]\nname="ring"\nversion="0.17.14"\nlicense="{license_id}"\ninclude={names}'
                with self.assertRaisesRegex(ValueError, 'publisher'):
                    scope.ring({}, {}, {'Cargo.toml': source.encode()})
