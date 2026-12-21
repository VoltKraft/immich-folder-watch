"""Exercise the two compilations with synthetic files and an in-memory compiler substitute."""
from pathlib import Path
import unittest
from unittest.mock import patch

import wix_locale_trial as locale


class LocaleTrial(unittest.TestCase):
    def setUp(self):
        self.files = {'locutil.cpp': b'// from Example.h\nint i; // annotation\n', 'inc/test.h': b'header'}
        edited = b'// from Example.h\nint i;\n'
        spec = ('Example.h', 2, 2, 1, locale.trial.digest(self.files['locutil.cpp']), locale.trial.digest(edited))
        self.enterContext(patch.dict(locale.trial.RANGES, {locale.trial.LOCALE: spec}))

    def test_recompile_at_same_path_without_old_object(self):
        visits = []

        def compile_one(root):
            self.assertFalse((root / 'locutil.obj').exists())
            self.assertEqual((root / 'inc/test.h').read_bytes(), b'header')
            self.assertEqual(b'annotation' in (root / 'locutil.cpp').read_bytes(), not visits)
            visits.append(root)
            (root / 'locutil.obj').write_bytes(b'compiled')

        result = locale.compare(self.files, compile_one)
        self.assertEqual(visits, [visits[0]] * 2)
        self.assertFalse(visits[0].exists())
        self.assertFalse(result['distributionApproved'] or result['sdkBuilt'] or result['productMsiBuilt'])

    def test_no_silent_reuse_or_mismatch(self):
        for second in (b'', None, b'different'):
            outputs = iter([b'original', second])

            def compile_one(root):
                data = next(outputs)
                if data is not None:
                    (root / 'locutil.obj').write_bytes(data)

            with self.subTest(second=second), self.assertRaisesRegex(ValueError, 'object'):
                locale.compare(self.files, compile_one)

    def test_other_hosts_cannot_compile(self):
        with patch.object(locale.sys, 'platform', 'linux'), self.assertRaisesRegex(ValueError, 'Windows'):
            locale.build(Path('unused'), Path('unused'))
