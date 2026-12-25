"""Synthetic checks for WiX test containers. No executable fixtures or vendor archives needed."""
from io import BytesIO
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import wix_fixture_actions as actions


def package(files):
    buf = BytesIO()
    with ZipFile(buf, 'w') as archive:
        for name, contents in files.items():
            archive.writestr(name, contents)
    return buf.getvalue()


def sources(names):
    buf = BytesIO()
    files = {'LICENSE.TXT': b'license',
             'ca/build': b'<Project><ClCompile Include="file.cpp" /></Project>'}
    with tarfile.open(fileobj=buf, mode='w:gz') as archive:
        for name, data in (files | {'ca/' + name: b'source' for name in names}).items():
            item = tarfile.TarInfo('root/' + name)
            item.size = len(data)
            archive.addfile(item, BytesIO(data))
    return buf.getvalue()


class FixtureTests(unittest.TestCase):
    def test_digest_before_archive_processing(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'wix6.tar.gz').write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError, 'Different archive'):
                actions.review(Path(tmp))

    def test_source_case_must_be_unambiguous_and_license_present(self):
        data = sources(['File.cpp'])
        with self.assertRaisesRegex(ValueError, 'MS-RL'):
            actions.project(data, 'root', 'ca/build')
        with patch.object(actions, 'MS_RL', actions.sha(b'license')):
            report = actions.project(data, 'root', 'ca/build')
            self.assertEqual(report['units']['file.cpp']['path'], 'File.cpp')
            for names in ([], ['File.cpp', 'file.cpp']):
                with self.assertRaisesRegex(ValueError, 'ambiguous'):
                    actions.project(sources(names), 'root', 'ca/build')

    def test_explicit_compound_reader_and_missing_image(self):
        with patch.object(actions.subprocess, 'check_output', return_value=b'not an image') as call:
            with self.assertRaisesRegex(ValueError, 'action image'):
                actions.member(b'input', 'Compound', 'stream')
            self.assertIn('-tCompound', call.call_args.args[0])
            self.assertEqual(call.call_args.args[0][-2:], ['--', 'stream'])

    def test_extension_rejects_short_and_wrong_cabinets(self):
        cab = b'MSCF' + bytes(4) + (12).to_bytes(4, 'little')
        with patch.object(actions, 'member', return_value=b'MZ') as read:
            self.assertEqual(actions.extension(b'x' + cab, 1, 12, '2'), b'MZ')
            for changed in (cab[:-1], b'Z' + cab[1:], cab[:-1] + b'x'):
                with self.assertRaisesRegex(ValueError, 'cabinet'):
                    actions.extension(changed, 0, 12, '2')
            read.assert_called_once_with(cab, 'Cab', '2')

    def test_firewall_version_source_and_terms(self):
        meta = ('<package><metadata><version>4</version><license>MS-RL</license>'
                '<repository commit="test" /></metadata></package>')
        def build(text):
            return package({'WixToolset.Firewall.wixext.nuspec': text,
                            'wixext4/WixToolset.Firewall.wixext.dll': package({'wix-ir/fwca.dll-2': b'image'})})
        self.assertEqual(actions.firewall(build(meta), '4', 'test'), b'image')
        for value in ('4', 'MS-RL', 'test'):
            with self.assertRaisesRegex(ValueError, 'attribution'):
                actions.firewall(build(meta.replace(value, 'other')), '4', 'test')

    def test_version_or_size_alone_cannot_establish_match(self):
        image = b'MZ4\0'
        changed = image + b'!'
        self.assertFalse(actions.compare(image, changed, '4', False)['matched'])
        for other, version, match in ((changed, '4', True), (image, '3', True), (image, '4', False)):
            with self.assertRaises(ValueError):
                actions.compare(image, other, version, match)


if __name__ == '__main__':
    unittest.main()
