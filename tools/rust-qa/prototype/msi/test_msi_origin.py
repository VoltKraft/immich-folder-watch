"""Portable controls for the functional MSI values and sequence comparisons."""
from pathlib import Path
import tempfile
import unittest

import msi_origin as review


def row(action, number, condition=''):
    return dict(Action=action, Sequence=str(number), Condition=condition)


class OriginTests(unittest.TestCase):
    def test_hash_field_correction_requires_definition(self):
        with tempfile.TemporaryDirectory() as work:
            page = Path(work) / 'fields.html'
            grid = [['Hashpart4']]
            page.write_text('<p>HashPart4</p>')
            with self.assertRaises(ValueError):
                review.column_names('MsiFileHash', page, grid)
            page.write_text('<h2 id="HashPart4">HashPart4</h2>')
            self.assertEqual(review.column_names('MsiFileHash', page, grid), ['HashPart4'])
            self.assertEqual(review.column_names('Other', page, grid), ['Hashpart4'])

    def test_property_reference_uses_multiple_tables(self):
        with tempfile.TemporaryDirectory() as work:
            line = '<table><tr><td><a>field{}</a></td></tr></table>'
            for page in ('property-reference', 'binary-table'):
                (Path(work) / (page + '.html')).write_text(line.format(1) + line.format(2))
            self.assertEqual(review.names(Path(work), 'property-reference'), {'field1', 'field2'})
            self.assertEqual(review.names(Path(work), 'binary-table'), {'field1'})

    def test_standard_row_requires_both_references(self):
        name = 'AdminExecuteSequence'
        action = 'CostInitialize'
        def check(rows, value=800):
            return review.sequence(name, rows, {action}, [[action, '', '800']], {(name, action): value}, {})
        item = row(action, 800)
        self.assertEqual(check([item])[action]['basis'], 'Microsoft example')
        for rows, value in [([item, item], 800), ([item], 801), ([row(action, 801)], 801),
                            ([row(action, 800, 'condition')], 800), ([row('Other', 800)], 800)]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                check(rows, value)

    def test_project_actions_must_keep_anchor_and_conditions(self):
        name = 'InstallExecuteSequence'
        standard = {'InstallValidate': 1400, 'InstallInitialize': 1500,
                    'FindRelatedProducts': 25, 'MigrateFeatureStates': 1200}
        conditions = {'ObservePrototype': 'A', 'RefuseActivePrototype': 'B'}
        rows = [row(k, v) for k, v in standard.items()] + [
            row('ObservePrototype', 1398, 'A'), row('RefuseActivePrototype', 1399, 'B'),
            row('RemoveExistingProducts', 1501)]
        def check(items):
            return review.sequence(name, items, set(standard) | {'RemoveExistingProducts'},
                                   [[k, '', str(v)] for k, v in standard.items() if v >= 1400],
                                   {(name, k): v for k, v in standard.items()}, conditions)
        result = check(rows)
        self.assertEqual(result['ObservePrototype']['basis'], 'project')
        self.assertEqual(result['FindRelatedProducts']['basis'], 'WiX default')
        self.assertEqual(result['RemoveExistingProducts']['basis'], 'project scheduling')
        for altered in [rows[:-1], rows[:-1] + [row('RemoveExistingProducts', 1502)],
                        rows[:-2] + [row('RefuseActivePrototype', 1399, 'C'), rows[-1]], rows[1:]]:
            with self.assertRaises(ValueError):
                check(altered)

    def test_short_name_does_not_authorize_unrecognized_long_name(self):
        refs = {'File.FileName': 1}
        def group(value, use=refs):
            return review.basis(value, use, set(), set(), {'Project.exe'})
        self.assertEqual(group('a0b_dc23.exe|Project.exe'), 'short name and project name')
        for value in ('a0b_dc23.exe|Other.exe', 'Unrecognized prose', 'a.exe|Project.exe'):
            with self.assertRaises(ValueError):
                group(value)
        with self.assertRaises(ValueError):
            group('Project.exe', {})
