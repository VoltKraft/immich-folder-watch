"""Synthetic link responses, maps and PE metadata. These tests run no linker."""
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import gnullvm_probe as probe


class GnuTrial(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.options = ['-machine:x64', '-lldmap:/build/link.map', '-out:immich_folder_watch.exe', 'kit/crt2.o']
        self.files = {'kit/crt2.o'}

    def response(self, *extra):
        return probe.response_args(self.options + list(extra), self.files, 'x86_64', 'desktop')

    def test_map_redirected_library_search_removed_and_file_required(self):
        args, binary = self.response('/libpath:/old/host')
        self.assertEqual(binary, 'immich_folder_watch.exe')
        self.assertEqual(args, ['-machine:x64', '-out:immich_folder_watch.exe', 'kit/crt2.o', '-lldmap:replay.map'])
        self.files.add('kit/new.a')
        with self.assertRaises(ValueError):
            self.response()

    def test_unreviewed_flags_mixed_inputs_and_machines(self):
        for arg in ('-machine:arm64', '-out:other.exe', '@nested', '-lldmap:second.map',
                    '-defaultlib:msvcrt', 'msvcrt.lib', 'extra.o'):
            with self.subTest(arg=arg), self.assertRaises(ValueError):
                self.response(arg)
        self.files.add('vcruntime.lib')
        with self.assertRaises(ValueError):
            self.response('vcruntime.lib')

    def test_nonempty_native_sections_only(self):
        result = probe.mapped_objects(['0001 000000ff 16 kit/crt2.o:(.text)',
                                       '0010 00000004 4 kit/crt2.o:(.data)',
                                       '0020 00000000 1 empty.obj:(.text)',
                                       '0020 000000ff 4 a.rcgu.o:(.text)',
                                       '0030 0000000a 4 unw.obj:(.rdata)'])
        self.assertEqual(result, {'kit/crt2.o': 259, 'unw.obj': 10})
        with self.assertRaises(ValueError):
            probe.mapped_objects([])

    def test_archive_collision_and_missing_object(self):
        for sources in ({}, {('a.a', 'same.o'): 1, ('b.a', 'same.o'): 1}):
            with self.assertRaisesRegex(ValueError, 'ambiguous'):
                probe.native(self.root, set(), sources, {'same.o': 1})
        with patch.object(probe, 'archive_members', return_value=[dict(name='same.o', sha256='abc')]*2):
            with self.assertRaisesRegex(ValueError, 'one archive'):
                probe.native(self.root, set(), {('libmingw32.a', 'same.o'): 1}, {'same.o': 1})

    def test_unreviewed_native_archive(self):
        with self.assertRaisesRegex(ValueError, 'Unreviewed native'):
            probe.native(self.root, set(), {('libnew.a', 'other.o'): 1}, {'other.o': 12})

    def test_original_object_detected_in_renamed_archive_member(self):
        reference = {'abc': 'softmemtag.obj'}
        with self.assertRaisesRegex(ValueError, 'directly'):
            probe.check_members(Path('any.o'), 'abc', reference)
        with patch.object(probe, 'archive_members', return_value=[dict(name='new.o', sha256='abc')]):
            with self.assertRaisesRegex(ValueError, 'softmemtag'):
                probe.check_members(Path('other.rlib'), 'different', reference)

    def test_runtime_imports_delay_directory_and_subsystem(self):
        image = self.root/'image'
        data = bytearray(512)
        struct.pack_into('<I', data, 60, 128)
        struct.pack_into('<HH', data, 128+24+68, 3, 0x8160)
        image.write_bytes(data)
        for dll in ('VCRUNTIME140.dll', 'msvcrt.dll', 'libunwind.dll', 'libwinpthread-1.dll'):
            with self.subTest(dll=dll), patch.object(probe, 'pe_imports', return_value={dll: ['f']}):
                with self.assertRaisesRegex(ValueError, 'direct imports'):
                    probe.inspect_image(image, 0x8664, 'worker')
        with patch.object(probe, 'pe_imports', return_value={'KERNEL32.dll': ['f']}):
            self.assertEqual(probe.inspect_image(image, 0x8664, 'worker')['subsystem'], 3)
            with self.assertRaisesRegex(ValueError, 'subsystem'):
                probe.inspect_image(image, 0x8664, 'desktop')
            data[128+24+112+13*8] = 1
            image.write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'delayed'):
                probe.inspect_image(image, 0x8664, 'worker')
