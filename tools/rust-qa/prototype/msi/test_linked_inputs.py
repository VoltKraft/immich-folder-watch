"""Symbol matching in the pinned WiX library comparison."""
import struct
import unittest

import linked_inputs as linked


def record(kind, body):
    return struct.pack('<HH', len(body)+2, kind) + body


class SectionEvidence(unittest.TestCase):
    def test_public_function_has_the_exact_section_and_offset(self):
        def public(flags, offset, section, name):
            return record(0x110e, struct.pack('<IIH', flags, offset, section) + name + b'\0')

        symbols = (public(2, 25, 1, b'First') + public(2, 25, 2, b'Data') +
                   public(0, 25, 1, b'Label') + public(2, 26, 1, b'Second'))
        self.assertEqual(linked.public_functions({3: bytes(20) + b'\x04\0', 4: symbols}),
                         {25: {'First'}, 26: {'Second'}})
        with self.assertRaisesRegex(ValueError, 'record size'):
            list(linked.codeview_records(symbols[:-1], 0, len(symbols)-1))

    def test_only_the_expected_local_initializer_spelling_maps(self):
        def proc(name):
            return record(0x110f, bytes(12) + struct.pack('<I12xIHB', 15, 44, 1, 0) + name + b'\0')

        data = (bytes(4) + proc(b"`dynamic initializer for 'vpfnRegOpenKeyExW''") +
                proc(b"`dynamic initializer for 'other''") + proc(b'vpfnRegOpenKeyExW'))
        self.assertEqual(list(linked.local_initializers(data, len(data))),
                         [(44, 15, '??__EvpfnRegOpenKeyExW@@YAXXZ')])

    def test_coff_ignores_auxiliary_records_and_interior_symbols(self):
        def function(name, offset, section, storage, aux):
            return struct.pack('<8sIhHBB', name, offset, section, 0x20, storage, aux)

        long_name = b'??__EvpfnRegOpenKeyExW@@YAXXZ\0'
        obj = (bytes(8) + struct.pack('<II4x', 20, 4) +
               function(b'Short', 0, 7, 2, 1) + function(b'Ignored', 0, 7, 2, 0) +
               function(b'Inside', 4, 7, 2, 0) + function(struct.pack('<II', 0, 4), 0, 8, 3, 0) +
               struct.pack('<I', len(long_name)+4) + long_name)
        self.assertEqual(linked.coff_functions(obj), {7: {'Short'}, 8: {long_name[:-1].decode()}})

    def test_symbol_must_resolve_one_of_the_byte_matches_exactly_once(self):
        matches = {2: 31, 3: 31}
        names = {2: {'First'}, 3: {'Second'}, 4: {'Third'}}
        used = set()
        for witness in (set(), {'Third'}, {'First', 'Second'}):
            with self.subTest(witness=witness), self.assertRaisesRegex(ValueError, 'one matching'):
                linked.select_section(matches, witness, names, used, 'example.obj')
        self.assertEqual(linked.select_section(matches, {'Second'}, names, used, 'example.obj'), 3)
        with self.assertRaisesRegex(ValueError, 'twice'):
            linked.select_section(matches, {'Second'}, names, used, 'example.obj')
        with self.assertRaisesRegex(ValueError, 'Unmatched'):
            linked.select_section({}, {'First'}, names, used, 'example.obj')
