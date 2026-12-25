"""Portable controls for the indirect worker comparison."""
import unittest

import worker_indirect as w


class IndirectWorker(unittest.TestCase):
    def test_partition_excludes_unlinked_and_direct_inputs(self):
        units = {'lib': dict(archive='library', linkedSha256='a'),
                 'linked': dict(archive='other', linkedSha256='b'), 'host': {}}
        self.assertEqual(w.partition(units, {'lib': dict(input='library')}), ['linked'])
        for key in ('lib', 'missing', 'host'):
            with self.assertRaises(ValueError):
                w.partition(units, {key: dict(input='other')})

    def test_windows_count_distinct_single_byte_collisions_once(self):
        blocks = {'a': b'a' + bytes(33), 'b': bytes(35)}
        result = w.windows(blocks, bytes(33) + b'a' + bytes(35))
        self.assertEqual((result['distinctWindows'], result['zeroWindows'], result['singleNonzeroWindows']),
                         (2, 1, 1))

    def test_windows_find_unaligned_match_at_both_ends(self):
        raw = bytes(range(32))
        for blob in (raw, b'prefix' + raw, raw + b'after'):
            with self.assertRaisesRegex(ValueError, 'fragment'):
                w.windows({'sample': blob}, b'x' + raw)
        self.assertEqual(w.windows({'sample': raw}, raw[:-1])['singleNonzeroWindows'], 0)

    def test_crate_marker_checks_name_length_and_separator(self):
        entries = [('_RNCsAb0_3a_b8example', 10), ('CsAB_4a_b', 90), ('_R_3a_b', 1)]
        self.assertEqual(w.names(entries, 'a-b v4'), [entries[0][0]])

    def test_named_utf8_flags_are_ored_and_length_checked(self):
        head = b'const FLAG: u8 = 1 << 2; const CARRY: u8 = FLAG | FLAG;'
        tables = b''.join(b'let byte_' + name + b' = a.lookup_16(' + b'CARRY | FLAG,' * 16 + b');'
                          for name in (b'1_high', b'1_low', b'2_high'))
        values = w.utf8_tables(head + tables, bytes([4] * 16))
        self.assertEqual([x['occurrences'] for x in values.values()], [1, 1, 1])
        with self.assertRaisesRegex(ValueError, 'lookup'):
            w.utf8_tables(head + tables.replace(b'CARRY | FLAG,', b'', 1), b'')
