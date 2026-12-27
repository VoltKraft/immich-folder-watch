"""Small local source and configuration controls without a WiX or Microsoft download."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from recipient_wix_texts import editable, paths, pins, sdk, sha, verify_wix


class RecipientSources(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.license = self.root / 'LICENSE.TXT'
        self.license.write_bytes(b'separate permission')
        self.enterContext(patch.object(editable.upstream, 'MIT', sha(self.license.read_bytes())))
        self.serialized = b'<configuration>redirect</configuration>\n'
        credit = b'<!-- Microsoft Reciprocal License -->'
        errors = ''.join(f'{n}=message\n' for n in range(1000, 1396)).encode()
        original = {paths.ERRORS + '.txt': errors, paths.GENERATOR: b'original', paths.PROPS: b'versions',
                    paths.CONFIG: credit + b'<configuration></configuration>', 'LICENSE.TXT': editable.LICENSE.read_bytes(),
                    'OSMFEULA.txt': b'other terms'}
        self.enterContext(patch.dict(editable.selected.PROFILES, texts=(len(original), None, None)))
        self.enterContext(patch.object(pins, 'RESOURCE', sha(paths.error_table(errors)[1].replace(b'\n', b'\r\n'))))
        self.edits = {'adapted/' + paths.GENERATOR: b'changed', 'adapted/' + paths.PROPS: b'expanded',
                      'adapted/' + paths.CONFIG: credit + self.serialized.replace(b'\n', b'\r\n'),
                      'notices/SimpleJson.txt': b'notice'}
        self.enterContext(patch.object(sdk.text, 'MODIFIED', sha(b'changed')))
        self.binder = dict(sourceSha256=sdk.WIX_SOURCE, generatorSha256=sdk.text.MODIFIED)
        self.texts = original | self.edits | {'README.md': editable.README}
        for name, content in self.texts.items():
            path = self.root / 'texts' / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(content)
        sums = editable.manifest(self.texts)
        (self.root / 'texts/SHA256SUMS').write_bytes(sums)
        self.enterContext(patch.object(editable, 'MANIFEST', sha(sums)))

        def replay(files, mit, work):
            self.assertEqual(files, original)
            self.assertEqual(mit, self.license.read_bytes())
            (work / 'wix.exe.config').write_bytes(self.serialized)
            return self.edits

        self.enterContext(patch.object(editable, 'supplements', side_effect=replay))

    def test_compare_only_the_checked_texts_and_distinct_configurations(self):
        result = verify_wix(self.root, self.binder)
        self.assertEqual(result['textFiles'], len(self.texts))
        self.assertEqual(result['manifestSha256'], editable.MANIFEST)
        self.assertEqual(result['serializedConfigSha256'], sha(self.serialized.replace(b'\n', b'\r\n')))
        self.assertEqual(len({result[key] for key in result if key.endswith('ConfigSha256')}), 3)
        self.assertNotEqual(result['dotnetMitSha256'], result['msRlSha256'])
        for value in result.values():
            if type(value) is not int:
                self.assertRegex(value, '^[a-f0-9]{64}$')

    def test_reject_unrelated_installer_or_missing_permission(self):
        for key in self.binder:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'generator'):
                verify_wix(self.root, self.binder | {key: '0'*64})
        self.license.write_bytes(editable.LICENSE.read_bytes())
        with self.assertRaisesRegex(ValueError, 'Different LICENSE'):
            verify_wix(self.root, self.binder)
        self.license.unlink()
        with self.assertRaisesRegex(ValueError, 'regular MIT'):
            verify_wix(self.root, self.binder)

    def test_reject_different_replay_or_changed_selection(self):
        for key in self.edits:
            with self.subTest(key=key), patch.dict(self.edits, {key: b'other'}), self.assertRaisesRegex(
                    ValueError, 'adaptations'):
                verify_wix(self.root, self.binder)
        self.serialized = b'<configuration>other</configuration>'
        with self.assertRaisesRegex(ValueError, 'credit'):
            verify_wix(self.root, self.binder)
        (self.root / 'texts/OSMFEULA.txt').write_bytes(b'different')
        with self.assertRaisesRegex(ValueError, 'source'):
            verify_wix(self.root, self.binder)
