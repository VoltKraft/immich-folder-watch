"""Private ring source, attribution, isolation and COFF comparison controls."""
import io
import os
import struct
import tarfile
import unittest
from unittest.mock import patch

import ring_recipient as check


def synthetic_object(src, dst, stamp):
    debug = src + b'unit.asm\0' + dst + b'unit.o\0' + b'other debug'
    header = struct.pack('<HHIIIHH', 0x8664, 1, stamp, 60 + len(debug), 2, 0, 0)
    section = struct.pack('<8s8xII16x', b'.debug$S', len(debug), 60)
    return header + section + debug + b'.file' + bytes(12) + b'\x01' + src[:18] + b'unrelated'


class RecipientTests(unittest.TestCase):
    def setUp(self):
        prefix = b'x' * (len(check.SOURCE) - 14) + b'\\pregenerated\\'
        self.old = synthetic_object(prefix, prefix, 1)
        self.new = synthetic_object(check.SOURCE.encode(), check.DEST.encode(), 2)

    def test_only_timestamp_and_three_path_fields_can_change(self):
        check.compare_object('unit.o', self.old, self.new)
        for marker in (0, self.new.index(b'unit.o'), self.new.index(b'other debug'),
                       self.new.index(b'.file') + 18, len(self.new) - 1):
            with self.subTest(offset=marker), self.assertRaises(ValueError):
                altered = bytearray(self.new)
                altered[marker] ^= 1
                check.compare_object('unit.o', self.old, altered)

    def test_cannot_redirect_normalization_outside_debug(self):
        modified = bytearray(self.old)
        struct.pack_into('<I', modified, 40, 100)
        with self.assertRaisesRegex(ValueError, 'CodeView'):
            check.compare_object('unit.o', modified, self.new)

    def test_archive_must_contain_one_authentic_copy(self):
        with patch.object(check.assembly, 'CRATE', check.sha(b'original')):
            for rows in ([], [b'original'], [b'other'], [b'original'] * 2):
                stream = io.BytesIO()
                with tarfile.open(fileobj=stream, mode='w') as archive:
                    for raw in rows:
                        item = tarfile.TarInfo(check.WINDOWS)
                        item.size = len(raw)
                        archive.addfile(item, io.BytesIO(raw))
                stream.seek(0)
                if rows == [b'original']:
                    self.assertEqual(check.crate(stream, check.WINDOWS), b'original')
                else:
                    with self.assertRaises(ValueError):
                        check.crate(stream, check.WINDOWS)

    def test_wrong_assembler_or_input_path_cannot_launch(self):
        with patch.object(check.subprocess, 'run') as launch:
            with self.assertRaisesRegex(ValueError, 'assembler'):
                check.isolated({'unit.asm': b''}, 'unit.asm', 'unit.o', nasm=b'unknown')
            with self.assertRaisesRegex(ValueError, 'input path'):
                check.isolated({'../unit.pl': b''}, '../unit.pl', 'unit.asm')
            launch.assert_not_called()

    def test_receipt_rejects_an_extra_program_and_changed_object(self):
        editor = dict(inputs={}, nativeMembers={})
        files = {'pregenerated/unit.o': b'original'}
        row = dict(candidate='pregenerated/unit.o', candidateSha256=check.sha(b'original'),
                   exactObject=True, memberSha256=check.sha(b'changed'), generator='unit.pl')
        worker = dict(inputs={'ring v0.17.14': {}}, nativeMembers={'unit.o': row},
                      nativeTerms={'ring': {'objects': {'unit.o': {'creditSource': 'unit.pl'}}}})
        programs = {'immich-folder-watch.exe': editor, 'immich-folder-watch-worker.exe': worker}
        review = dict(revision=check.stage.REVISION, targets={'x64': dict(programs=programs)})
        selections = {'x86_64-pc-windows-msvc': dict(generatedFrom={'pregenerated/unit.o': 'unit.pl'})}
        with self.assertRaisesRegex(ValueError, 'object identity'):
            check.windows_inputs(review, files, selections)
        editor['inputs'] = worker['inputs']
        with self.assertRaisesRegex(ValueError, 'program scope'):
            check.windows_inputs(review, files, selections)

    @unittest.skipUnless(os.environ.get('IFW_ASSEMBLY_GUARD') == '1', 'requires unprivileged user namespaces')
    def test_isolated_generator_sees_only_specified_files(self):
        script = b'''use strict;
die if -e "/usr/bin/nasm" or -e "/proc" or -e "/etc";
open(my $file, ">", $ARGV[0]) or die;
print $file "ok";
'''
        self.assertEqual(check.isolated({'test.pl': script}, 'test.pl', 'test.S', '/usr/bin/perl',
                                        check.SOURCE + 'test.pl', check.DEST + 'test.S'), b'ok')


if __name__ == '__main__':
    unittest.main()
