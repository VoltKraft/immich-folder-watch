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

    def test_equivalent_candidates_require_every_byte_and_relocation_target(self):
        obj = bytearray(object_file())

        def proof():
            data = bytes(obj)
            return ucrt.equivalent_sections(data, list(ucrt.text_sections(data)), {1: 1, 2: 1})

        self.assertIsNone(proof())
        obj[145:150] = obj[140:145]
        self.assertIsNone(proof())  # different relocation symbol
        obj[165:175] = obj[155:165]
        self.assertEqual(proof()['comparedBytes'], 1)
        obj[149] ^= 1  # even a field masked for the image comparison must agree
        self.assertIsNone(proof())

    def test_data_spanning_file_and_zero_fill(self):
        rows = b''.join(struct.pack('<H2xIIIH2xII', 2, off, size, 0, 0, 0, 0)
                        for off, size in [(0, 8), (8, 8), (16, 4)])
        dbi = bytearray(64)+struct.pack('<I', 0xf12eba2d)+rows+struct.pack('<10xH', 4)
        struct.pack_into('<I', dbi, 28, len(rows)+4)
        sections = bytes(40)+struct.pack('<8sI4xI20x', b'.data', 20, 10)
        data = ucrt.outstanding_data({3: dbi, 4: sections}, [('a.obj', 'DUtil.lib')])
        self.assertEqual(data['dutil.lib']['.data'],
                         dict(contributions=3, size=20, fileBytes=10, zeroFillBytes=10))


def procedure(kind, name, offset=0, size=5):
    record = bytearray(39)+name.encode('ascii')+b'\0'
    struct.pack_into('<HH', record, 0, len(record)-2, kind)
    struct.pack_into('<I', record, 16, size)
    struct.pack_into('<IH', record, 32, offset, int(bool(offset)))
    return bytes(record)


def with_debug(second_symbol=1):
    obj = bytearray(object_file())
    first = procedure(0x1146, 'narrow')
    symbols = first+procedure(0x1146, 'wide')
    debug = struct.pack('<III', 4, 0xf1, len(symbols))+symbols
    obj[100:108] = b'.debug$S'
    struct.pack_into('<III4xH', obj, 116, len(debug), len(obj), len(obj)+len(debug), 4)
    obj.extend(debug)
    for offset, index in ((44, 0), (44+len(first), 1)):
        obj.extend(struct.pack('<IIHIIH', offset, index, 11, offset+4, second_symbol if index else 0, 10))
    return bytes(obj)


class CodeViewComparison(unittest.TestCase):
    def compare(self, symbols):
        counts, unresolved, resolved = Counter(), [], []
        ucrt.compare_member('test.obj', with_debug(), [(b'a0000', 40, set())], counts, unresolved,
                            (symbols, b'', b''), resolved)
        return counts, unresolved, resolved

    def test_exact_scoped_procedure_selects_one_byte_match(self):
        counts, unresolved, resolved = self.compare(procedure(0x110f, 'wide', 40))
        self.assertEqual((counts['byCodeView'], counts['comparedBytes']), (1, 1))
        self.assertEqual(resolved[0]['codeViewSections'], {2: ['wide']})
        self.assertFalse(unresolved)

    def test_aliases_wrong_scope_offset_and_size_stay_ambiguous(self):
        aliases = procedure(0x110f, 'wide', 40)+procedure(0x110f, 'narrow', 40)
        for symbols in (aliases, procedure(0x1110, 'wide', 40), procedure(0x110f, 'wide', 41),
                        procedure(0x110f, 'wide', 40, 4)):
            counts, unresolved, resolved = self.compare(symbols)
            self.assertEqual(counts['ambiguous'], 1)
            self.assertFalse(resolved)
            if symbols == aliases:
                self.assertEqual(unresolved[0]['codeViewSections'], {1: ['narrow'], 2: ['wide']})

    def test_disagreeing_debug_relocations_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Unpaired'):
            ucrt.cv.read((b'', b'', b''), with_debug(second_symbol=0))

    def test_matching_line_blocks_preserve_multiplicity_and_separate_file_hashes(self):
        pdb, coff = ucrt.cv.read((procedure(0x110f, 'wide', 40)+procedure(0x110f, 'narrow', 40),
                                  b'', b'\0internal.h\0'), with_debug())
        coff.names.append(pdb.names[0])
        for i, evidence in enumerate((pdb, coff)):
            evidence.compilers.append('19.38.1.0')
            evidence.checksums.append(struct.pack('<IBB', 1, 32, 3)+bytes([i])*32)
        line = struct.pack('<IHHIIIIII', 40, 1, 0, 5, 0, 1, 20, 0, 203)
        pdb.lines[40, 5].extend([line, line])
        for index in (1, 2):
            coff.lines[index, 5].append(bytes(6)+line[6:])
        compare = lambda: ucrt.cv.alias_lines(pdb, coff, 40, 5, [1, 2])
        proof = compare()
        self.assertEqual(proof['blocks'], 2)
        self.assertNotEqual(proof['pdbFiles'], proof['coffFiles'])
        pdb.lines[40, 5][1] = line[:-4]+struct.pack('<I', 204)
        self.assertIsNone(compare())
        pdb.lines[40, 5].pop()
        self.assertIsNone(compare())

    def test_single_file_line_table_requires_the_recorded_sha256(self):
        evidence = ucrt.cv.Evidence()
        evidence.lines[9, 24].append(struct.pack('<IHHIIIIII', 9, 1, 0, 24, 0, 1, 20, 0, 203))
        evidence.names.append(b'\0internal.h\0')
        evidence.compilers.append('19.38.1.0')
        evidence.checksums.append(struct.pack('<IBB', 1, 32, 3)+bytes(range(32)))
        self.assertEqual(evidence.location(9, 24), dict(path='internal.h', backend='19.38.1.0',
                                                      lineEntries=1, sha256=bytes(range(32)).hex()))
        evidence.checksums[0] = evidence.checksums[0][:-1]
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            evidence.location(9, 24)


class WholeDataSections(unittest.TestCase):
    def setUp(self):
        # A PE32+ header, one relocation block with one DIR64 and one pad.
        self.image = bytearray(512)
        struct.pack_into('<I', self.image, 60, 64)
        struct.pack_into('<HH12xH', self.image, 68, 0x8664, 1, 240)
        struct.pack_into('<H', self.image, 88, 0x20b)
        struct.pack_into('<I', self.image, 196, 16)
        struct.pack_into('<II', self.image, 240, 0x3000, 12)
        struct.pack_into('<8s4xIII', self.image, 328, b'.reloc', 0x3000, 12, 400)
        struct.pack_into('<IIHH', self.image, 400, 0x1000, 12, 0xa000, 0)
        self.image[468:473] = b'b3333'
        self.obj = bytearray(object_file())
        self.header = struct.pack('<8sIIII16x', b'.data', 20, 0x1000, 20, 460)

    def comparison(self):
        return ucrt.ucrt_data.Comparison(bytes(self.image), {'example.obj': bytes(self.obj)})

    def match(self, comparison, offset=8, name='.data', flags=0x2040):
        return comparison.match('example.obj', self.header, 0, name, offset, 5, flags)

    def test_unmodified_data_is_counted_once(self):
        comparison = self.comparison()
        self.assertTrue(self.match(comparison))
        record, = comparison.matches['.data']
        self.assertEqual((record['section'], record['size']), (3, 5))
        with self.assertRaisesRegex(ValueError, 'twice'):
            self.match(comparison)

    def test_different_name_flags_duplicates_or_relocations_excluded(self):
        self.assertFalse(self.match(self.comparison(), name='.rdata'))
        self.assertFalse(self.match(self.comparison(), flags=0x2041))
        struct.pack_into('<H', self.obj, 132, 1)
        self.assertFalse(self.match(self.comparison()))
        struct.pack_into('<H', self.obj, 132, 0)
        self.obj[140:145] = b'b3333'
        struct.pack_into('<I', self.obj, 56, 0x40)
        self.assertFalse(self.match(self.comparison()))

    def test_overlap_with_last_fixup_byte_and_unrecognized_kind(self):
        self.image[467:472] = b'b3333'
        self.assertFalse(self.match(self.comparison(), offset=7))
        struct.pack_into('<H', self.image, 408, 0x3000)
        with self.assertRaisesRegex(ValueError, 'relocation type'):
            self.comparison()
