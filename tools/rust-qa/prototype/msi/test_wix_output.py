"""Portable controls for the WiX output comparison. No SDK, real MSI or build needed."""
import unittest

import wix_output as output


class OutputTests(unittest.TestCase):
    def setUp(self):
        self.row = 'File\tSize\tN\t0\t99\t\t\tInteger\t\tFile size'
        self.actual = output.rows(self.row)

    def test_description_can_be_absent_only_in_control(self):
        control = output.rows(self.row.removesuffix('File size') + '\r\n')
        output.compare(self.actual, control, True)
        with self.assertRaisesRegex(ValueError, 'column definition'):
            output.compare(self.actual, control, False)
        with self.assertRaisesRegex(ValueError, 'column definition'):
            output.compare(self.actual, self.actual, True)

    def test_all_other_fields_must_match(self):
        for index in range(9):
            fields = self.row.split('\t')
            fields[index] += '1'
            fields[9] = ''
            with self.subTest(index=index), self.assertRaises(ValueError):
                output.compare(self.actual, output.rows('\t'.join(fields)), True)

    def test_missing_extra_or_duplicate_key(self):
        other = self.row.replace('Size', 'Name')
        both = output.rows(self.row + '\n' + other)
        with self.assertRaisesRegex(ValueError, 'inventory'):
            output.compare(both, self.actual, False)
        with self.assertRaisesRegex(ValueError, 'inventory'):
            output.compare(self.actual, both, False)
        with self.assertRaisesRegex(ValueError, 'validation row'):
            output.rows(self.row + '\n' + self.row.removesuffix('File size'))

    def test_reject_malformed_input(self):
        for text in ('', self.row + '\t', self.row.replace('Size', ''), self.row.replace('\t', ' ', 1)):
            with self.subTest(text=text), self.assertRaises(ValueError):
                output.rows(text)

    def test_only_one_known_assignment_changes(self):
        source = b'// header\nrow[9] = columnDef.Description;\n'
        self.assertEqual(output.variant(source), b'// header\nrow[9] = null;\n')
        for data in (source + source, source.replace(b'9', b'8')):
            with self.assertRaisesRegex(ValueError, 'generator'):
                output.variant(data)
