"""Synthetic x64 evidence for the read-only WiX UCRT comparison."""
from collections import Counter
from pathlib import Path
import struct
import unittest

import ucrt_inputs as ucrt


def object_file(relocation=4):
    # Two equal functions except for their relocation fields. The third section is data.
    obj = bytearray(struct.pack('<HH4xII4x', 0x8664, 3, 175, 2))
    for name, pos, reloc, flags in [(b'/4', 140, 155, 0x20), (b'.text', 145, 165, 0x20),
                                    (b'.data', 150, 0, 0x40)]:
        obj.extend(struct.pack('<8s8xIII4xH2xI', name, 5, pos, reloc, int(bool(reloc)), flags))
    obj.extend(b'a1111a2222b3333')
    obj.extend(struct.pack('<IIHIIH', 1, 0, relocation, 1, 1, 4))
    for section, name in enumerate((b'First', b'Second'), start=1):
        obj.extend(struct.pack('<8sIhHBB', name, 0, section, 0x20, 2, 0))
    obj.extend(struct.pack('<I', 16)+b'.text$mn$21\0')
    return bytes(obj)


class UcrtComparison(unittest.TestCase):
    def test_digest_precedes_parsing(self):
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            ucrt.inspect(Path(__file__), None, None)

    def test_archive_requires_exact_member_path_and_uniqueness(self):
        def member(name, data):
            return name.ljust(16)+bytes(32)+str(len(data)).encode().ljust(10)+b'`\n'+data+b'\n'*(len(data)%2)

        obj = member(b'/0', b'object')
        archive = b'!<arch>\n'+member(b'//', b'path/example.obj\0')+obj
        wanted = {'path/example.obj': []}
        self.assertEqual(ucrt.objects(archive, wanted), {'path/example.obj': b'object'})
        with self.assertRaisesRegex(ValueError, 'Missing'):
            ucrt.objects(archive, {'example.obj': []})
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            ucrt.objects(archive+obj, wanted)

    def test_bytes_symbols_and_unresolved_candidates(self):
        counts, unresolved = Counter(), []
        code = [(b'a0000', 10, {'First'}), (b'a0000', 20, set()), (b'b3333', 30, {'Second'})]
        ucrt.compare_member('test.obj', object_file(), code, counts, unresolved)
        self.assertEqual(counts, dict(contributions=3, textBytes=15, bySymbol=1, matchedBytes=5,
                                     comparedBytes=1, ambiguous=1, missing=1))
        self.assertEqual(unresolved[0]['candidates'], [1, 2])
        self.assertEqual(unresolved[1]['candidates'], [])
        self.assertEqual(unresolved[1]['sameSymbolSections'], [dict(section=2, size=5)])

    def test_byte_match_cannot_be_used_twice(self):
        obj = bytearray(object_file())
        obj[145] = ord('x')
        counts = Counter()
        with self.assertRaisesRegex(ValueError, 'twice'):
            ucrt.compare_member('test.obj', obj, [(b'a0000', 1, set()), (b'a1234', 7, set())], counts, [])
        self.assertEqual(counts['byBytes'], 1)

    def test_unexpected_relocation_is_never_masked(self):
        with self.assertRaisesRegex(ValueError, 'relocation'):
            list(ucrt.text_sections(object_file(1)))

    def test_data_spanning_file_and_zero_fill(self):
        rows = b''.join(struct.pack('<H2xIIIH2xII', 2, off, size, 0, 0, 0, 0)
                        for off, size in [(0, 8), (8, 8), (16, 4)])
        dbi = bytearray(64)+struct.pack('<I', 0xf12eba2d)+rows+struct.pack('<10xH', 4)
        struct.pack_into('<I', dbi, 28, len(rows)+4)
        sections = bytes(40)+struct.pack('<8sI4xI20x', b'.data', 20, 10)
        data = ucrt.outstanding_data({3: dbi, 4: sections}, [('a.obj', 'DUtil.lib')])
        self.assertEqual(data['dutil.lib']['.data'],
                         dict(contributions=3, size=20, fileBytes=10, zeroFillBytes=10))
