"""Controls for the WiX SDK comparison without executing tools or reading private packages."""
import json
from pathlib import Path
import tempfile
import unittest

import wix_alternative as alt


class AlternativeTests(unittest.TestCase):
    def test_require_the_original_sdk_and_sources(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            changed = folder / 'changed.tar.gz'
            changed.write_bytes(b'changed source')
            with self.assertRaisesRegex(ValueError, 'archive SHA-256'):
                alt.stage_five(changed, folder / 'missing.nupkg', folder)
            self.assertEqual(list(folder.iterdir()), [changed])

    def test_sdk_declaration_requires_exact_terms_and_source_commit(self):
        metadata = f'''<package><metadata>
          <id>WixToolset.Sdk</id><version>5.0.2</version>
          <license type="expression">MS-RL</license>
          <requireLicenseAcceptance>false</requireLicenseAcceptance>
          <repository url="{alt.WIX_REPO}" commit="{alt.COMMIT}"/>
        </metadata></package>'''
        alt.check_declaration(metadata)
        for old, new in [('MS-RL', 'OSMFEULA.txt'), ('expression', 'file'), ('false', 'true'),
                         ('5.0.2', '6.0.2'), (alt.COMMIT, 'unknown')]:
            with self.subTest(old=old), self.assertRaisesRegex(ValueError, 'SDK declaration'):
                alt.check_declaration(metadata.replace(old, new))

    def test_fixture_only_alters_directory_names_and_payload_separators(self):
        directory = b'<Directory Id="D" Name="Example" />'
        file = b'<File Source="$(var.Payload)\\example" />'
        key = b'<RegistryKey Key="A\\B" />'
        fixture = alt.synthetic_paths(directory * 2 + file * 11 + key)
        self.assertEqual(fixture, directory.replace(b'Example', b'.') * 2 + file.replace(b'\\', b'/') * 11 + key)
        for changed in [directory + file * 11, directory * 2 + file * 12]:
            with self.assertRaisesRegex(ValueError, 'template paths'):
                alt.synthetic_paths(changed)

    def test_compare_every_symbol_and_require_scope_semantics(self):
        def pair():
            fields = [None] * 6 + [{'data': 1, 'prev': {'data': 1}}, None]
            symbols = [dict(type='WixPackage', fields=fields), dict(type='Binary', id='IfwProcessGuard')]
            for name, count in [('Component', 12), ('File', 12), ('CustomAction', 2), ('Property', 81)]:
                symbols.extend(dict(type=name) for _ in range(count))
            five = dict(level='compiled;combined', id='generated', sections=[dict(symbols=symbols)] +
                        [dict(symbols=[]) for _ in range(8)])
            six = json.loads(json.dumps(five))
            six['id'] = 'another'
            six['sections'][0]['symbols'][0]['fields'][6:] = [None, None, {'data': 0}, {'data': 1}]
            return five, six

        alt.compare_symbols(*pair())
        five, six = pair()
        six['sections'][0]['symbols'][0]['fields'][8]['data'] = 1
        with self.assertRaisesRegex(ValueError, 'package scope'):
            alt.compare_symbols(five, six)
        five, six = pair()
        six['sections'][0]['symbols'][1]['id'] = 'Other'
        with self.assertRaisesRegex(ValueError, 'compiler symbols'):
            alt.compare_symbols(five, six)

    def test_require_the_specific_7_0_1_consent_failure(self):
        from subprocess import CompletedProcess
        refusal = 'error WIX7015: OSMF'
        alt.check_eula_refusal(CompletedProcess([], 1, refusal))
        for result in [CompletedProcess([], 0, refusal), CompletedProcess([], 1, 'error WIX0027: path'),
                       CompletedProcess([], 1, refusal + '\nerror WIX0027: path')]:
            with self.assertRaisesRegex(ValueError, 'SDK 7'):
                alt.check_eula_refusal(result)
