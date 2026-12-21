"""Exercise the two compilations with synthetic files and an in-memory compiler substitute."""
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

import wix_locale_trial as locale


def coff(data=b'example', *, machine=0x8664, name=b'.text$mn', flags=0x60000020, offset=60):
    header = struct.pack('<HH16x', machine, 1)
    section = struct.pack('<8s8xII12xI', name, len(data), offset, flags)
    return header + section + data


class LocaleTrial(unittest.TestCase):
    def setUp(self):
        self.files = {'locutil.cpp': b'// from Example.h\nint i; // annotation\n', 'inc/test.h': b'header'}
        edited = b'// from Example.h\nint i;\n'
        spec = ('Example.h', 2, 2, 1, locale.trial.digest(self.files['locutil.cpp']), locale.trial.digest(edited))
        self.enterContext(patch.dict(locale.trial.RANGES, {locale.trial.LOCALE: spec}))

    def test_recompile_at_same_path_without_old_object(self):
        visits = []

        def compile_one(root):
            self.assertEqual({p.name for p in root.iterdir()}, {'locutil.cpp', 'inc'})
            self.assertEqual((root / 'inc/test.h').read_bytes(), b'header')
            self.assertEqual(b'annotation' in (root / 'locutil.cpp').read_bytes(), not visits)
            visits.append(root)
            (root / 'locutil.obj').write_bytes(coff())

        result = locale.compare(self.files, compile_one)
        self.assertEqual(visits, [visits[0]] * 2)
        self.assertEqual(result['objectSha256'], locale.trial.digest(coff()))
        self.assertFalse(visits[0].exists())
        self.assertFalse(result['distributionApproved'] or result['sdkBuilt'] or result['productMsiBuilt'])

    def test_no_silent_reuse_or_mismatch(self):
        for second in (b'', None, coff(b'different')):
            outputs = iter([coff(), second])

            def compile_one(root):
                data = next(outputs)
                if data is not None:
                    (root / 'locutil.obj').write_bytes(data)

            with self.subTest(second=second), self.assertRaisesRegex(ValueError, 'object'):
                locale.compare(self.files, compile_one)

    def test_identical_invalid_objects_do_not_match(self):
        for data in (b'compiled', coff(machine=0x14c), coff()[:42], coff()[:-1], coff(offset=20),
                     coff(b''), coff(bytes(4)), coff(name=b'.data'), coff(flags=0x40)):
            with self.subTest(data=data), self.assertRaisesRegex(ValueError, 'COFF'):
                locale.compare(self.files, lambda root: (root / 'locutil.obj').write_bytes(data))

    def test_short_and_long_code_section_names(self):
        obj = bytearray(coff(name=b'/4'))
        struct.pack_into('<I', obj, 8, len(obj))
        obj.extend(struct.pack('<I', 16) + b'.text$mn$21\0')
        for data in (coff(name=b'.text'), obj):
            result = locale.compare(self.files, lambda root: (root / 'locutil.obj').write_bytes(data))
            self.assertEqual(result['objectSha256'], locale.trial.digest(data))
        with self.assertRaisesRegex(ValueError, 'COFF'):
            locale.compare(self.files, lambda root: (root / 'locutil.obj').write_bytes(obj[:-1]))

    def test_other_hosts_cannot_compile(self):
        with patch.object(locale.sys, 'platform', 'linux'), self.assertRaisesRegex(ValueError, 'Windows'):
            locale.build(Path('unused'), Path('unused'))
