"""Portable controls for template selection, installer identifiers and action scope."""
import unittest

import schema_scope as review


class SchemaTests(unittest.TestCase):
    def test_feature_join_rejects_repeated_and_reassigned_components(self):
        rows = [dict(Feature_='Main', Component_=name) for name in ['Editor', 'Worker']]
        expected = [('Main', 'Worker'), ('Main', 'Editor')]
        review.match(rows, 'Feature_ Component_', expected)
        for changed in [rows + rows[:1], rows[:1] + [dict(rows[1], Feature_='Other')]]:
            with self.assertRaises(ValueError):
                review.match(changed, 'Feature_ Component_', expected)

    def test_identifiers_depend_on_folder_and_case(self):
        name = 'Start-Immich-Folder-Watch.exe'
        key = review.row_key('INSTALLDIR', name)
        self.assertEqual(key, 'N_C.xbpOEKu_q6zsFJea54zP9v8')
        self.assertNotEqual(review.row_key('OTHER', name), key)
        self.assertNotEqual(review.row_key('INSTALLDIR', name.lower()), key)

    def test_short_name_rules_preserve_extensions_and_legal_names(self):
        self.assertEqual(review.field_name('REVISION.txt', 'File', 'INSTALLDIR'), 'REVISION.txt')
        self.assertEqual(review.field_name('Start-Immich-Folder-Watch-compiler.json', 'File', 'INSTALLDIR'),
                         'oaxy_4aq.jso|Start-Immich-Folder-Watch-compiler.json')
        self.assertEqual(review.field_name('Immich Folder Watch', 'Directory', 'CommonFiles64Folder'),
                         'liakrxk4|Immich Folder Watch')

    def test_path_based_component_depends_on_product_directory(self):
        name = 'Start-Immich-Folder-Watch.exe'
        folder = 'Immich Folder Watch Rust Prototype'
        guid = review.component_id(folder, name)
        self.assertEqual(guid, '{E892558A-5D30-5A55-9517-7ABEC9F7A96A}')
        self.assertEqual(guid, review.component_id(folder.upper(), name.lower()))
        self.assertNotEqual(guid, review.component_id(folder + ' (ARM64 experimental)', name))

    def test_signed_little_endian_hash_parts(self):
        self.assertEqual(review.file_hash(b'abc'), ('-1739587184', '-1336946116', '2101319382', '1920983336'))

    def test_only_selected_symbols_add_actions(self):
        def rules(n):
            return ''.join(f'set.Add("InstallExecuteSequence/Action{i}");' for i in range(n))

        template = 'GetRequiredActionIds()\nif (SectionType.Package == this.Section.Type)' + rules(37)
        template += '// Gather the required actions\n'
        for symbol in review.SYMBOLS:
            template += 'case SymbolDefinitionType.' + symbol + ':' + rules(3 if symbol == 'Shortcut' else 2)
            if symbol == 'File':
                template += 'var foundFont' + rules(5)
            if symbol == 'Upgrade':
                template += 'if (this.Section.Symbols' + rules(2)
            template += 'break;\n'
        self.assertEqual(len(review.actions(template, True)['Upgrade']), 4)
        self.assertEqual(len(review.actions(template, False)['Upgrade']), 2)
        with self.assertRaises(ValueError):
            review.actions(template.replace('var foundFont', 'other'), True)
