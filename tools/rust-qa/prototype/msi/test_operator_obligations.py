"""Mutation checks for named imports and the executable section comparison."""
import struct
import unittest

import operator_obligations as audit


class SupportLinks(unittest.TestCase):
    def test_only_source_names(self):
        for program, count in [(audit.GUARD, 6), (audit.STARTER, 9)]:
            source = (audit.ROOT / audit.SOURCES[program][0]).read_text(encoding='utf-8')
            specs = audit.declarations(source, program)
            self.assertEqual(sum(map(len, specs.values())), count)
            for dll, symbols in specs.items():
                self.assertNotIn('@', audit.definition(dll, symbols, False))
            if program == audit.GUARD:
                self.assertEqual(specs['msi.dll'], {'MsiSetPropertyW': 0})

    def test_reject_changed_imports(self):
        source = (audit.ROOT / audit.SOURCES[audit.GUARD][0]).read_text(encoding='utf-8')
        for change in (source.replace('MsiSetPropertyW', 'MsiSetPropertyA'), source.replace('kernel32', 'msi'),
                       source.replace('fn CloseHandle', 'fn Extra(); fn CloseHandle'), source + source):
            with self.assertRaisesRegex(ValueError, 'declarations'):
                audit.declarations(change, audit.GUARD)

    def test_exactly_one_complete_executable_section(self):
        data = bytearray(512)
        struct.pack_into('<I', data, 60, 64)
        struct.pack_into('<H', data, 64+6, 2)
        struct.pack_into('<H', data, 64+20, 240)
        start = 64 + 24 + 240
        struct.pack_into('<8s8xII12xI', data, start, b'.text', 2, 510, 0x60000000)
        data[-2:] = b'AB'
        self.assertEqual(audit.code(data), b'AB')
        with self.assertRaisesRegex(ValueError, 'span'):
            audit.code(data[:-1])
        struct.pack_into('<I', data, start+40+36, 0x60000000)
        with self.assertRaisesRegex(ValueError, 'one executable'):
            audit.code(data)
