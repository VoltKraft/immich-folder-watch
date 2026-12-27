"""Portable controls for optimized tables, callback identity and notice delivery."""
import struct
import unittest
from unittest.mock import Mock

import worker_literals as w


class DecoderTables(unittest.TestCase):
    def test_padding_uses_entry_zero(self):
        self.assertEqual(w.padded([b'a', b'b'], 2, 4), b'abaa')
        for count, size in [(1, 4), (2, 1)]:
            with self.assertRaises(ValueError):
                w.padded([b'a', b'b'], count, size)

    def test_command_offsets_precede_signed_distance(self):
        row = [9, 2, -1, 3, 0x1234, 0x5678]
        self.assertEqual(w.command(row), bytes.fromhex('341278560902ff03'))
        row[2] = 255
        with self.assertRaises(struct.error):
            w.command(row)

    def test_both_padded_tables_require_the_exact_fields_and_sizes(self):
        headers = b'[kBlockLengthPrefixCodeRaw[0]; 32] [kCmdLutRaw[0]; 1024]'
        blocks = b'PrefixCodeRange { offset: 1, nbits: 2, }' * 26
        commands = (b'CmdLutElement {insert_len_extra_bits: 0, copy_len_extra_bits: 1, distance_code: -1,'
                    b' context: 0, insert_len_offset: 2, copy_len_offset: 3,}') * 704
        source = headers + blocks + commands
        tables = w.prefix_tables(source)
        self.assertEqual(tables['commands'], bytes.fromhex('020003000001ff00') * 1024)
        self.assertEqual(tables['blockLengths'], bytes.fromhex('01000200') * 32)
        for marker in (b'32]', b'nbits', b'context'):
            with self.assertRaises(ValueError):
                w.prefix_tables(source.replace(marker, b'other', 1))


class WorkerSpecializations(unittest.TestCase):
    def test_split_message_must_reference_the_actual_value(self):
        source = b'const CAPERROR: &str = "fail"; write!(f, "msg{}", CAPERROR)'
        record = struct.pack('<QQ', 8193, 4) + b'\x03msg\xc0\0'
        data = b'#fail' + record
        self.assertEqual(w.format_record(source, data, 8192, 30)['recordOffset'], 35)
        for damaged in (data + b'msgfail', data + record, data[:-1], data.replace(b'fail', b'fAll')):
            with self.assertRaises(ValueError):
                w.format_record(source, damaged, 8192, 30)
        with self.assertRaises(ValueError):
            w.format_record(source, data, 8193, 30)

    def test_callbacks_bind_source_order_to_unique_executable_addresses(self):
        source = (b'RawWakerVTable::new(clone_arc_raw::<W>, wake_arc_raw::<W>,'
                  b' wake_by_ref_arc_raw::<W>, drop_arc_raw::<W>,)')
        addresses = dict(zip(w.WAKER, (10, 20, 30, 40)))
        table = struct.pack('<4Q', 10, 20, 30, 40)
        self.assertEqual(w.callback_table(source, addresses, b'xx' + table, 31)['fileOffset'], 33)
        for damaged in (table * 2, table[:-1], struct.pack('<4Q', 10, 30, 20, 40)):
            with self.assertRaises(ValueError):
                w.callback_table(source, addresses, damaged, 31)
        with self.assertRaisesRegex(ValueError, 'Aliased'):
            w.callback_table(source, dict(addresses, drop_arc_raw=10), table, 31)
        with self.assertRaisesRegex(ValueError, 'order'):
            w.callback_table(source.replace(b'clone_', b'other,'), addresses, table, 31)

    def test_grants_require_assignment_exact_bytes_and_manifest_digest(self):
        archive = Mock()
        archive.read.return_value = b'grant'
        index = {'terms': w.digest(b'grant')}
        sources = {'terms': b'grant'}
        self.assertEqual(w.check_members(archive, index, ['terms'], sources), index)
        for assigned in ([], ['other'], ['terms', 'terms']):
            with self.assertRaisesRegex(ValueError, 'assignments'):
                w.check_members(archive, index, assigned, sources)
        with self.assertRaisesRegex(ValueError, 'grant'):
            w.check_members(archive, {'terms': 'wrong'}, ['terms'], sources)
        archive.read.return_value = b'grant!'
        with self.assertRaisesRegex(ValueError, 'grant'):
            w.check_members(archive, index, ['terms'], sources)
