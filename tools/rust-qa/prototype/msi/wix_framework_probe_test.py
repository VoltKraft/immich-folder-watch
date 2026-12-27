"""Archive-free regression controls for the 6.0.2 Framework probe."""
import json
from pathlib import Path
import struct
from subprocess import CompletedProcess
import tempfile
import unittest
from unittest.mock import patch

import wix_framework_probe as probe


class FrameworkTests(unittest.TestCase):
    def test_refuse_changed_reference_pack_before_using_any_members(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / (next(iter(probe.PACKAGES)) + '.nupkg')).write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'archive SHA-256'):
                probe.references(folder, folder, folder)

    def test_require_the_expected_managed_image_and_machine(self):
        marker = b'test manifest'
        image = bytearray(512)
        image[:2] = b'MZ'
        struct.pack_into('<I', image, 60, 128)
        struct.pack_into('<4sH', image, 128, b'PE\0\0', 0x8664)
        struct.pack_into('<H', image, 152, 0x20b)
        struct.pack_into('<II', image, 376, 8192, 72)
        image.extend(b'BSJB .NETFramework,Version=v4.7.2 ' + marker)
        probe.check_executable(image, 'x64', marker)
        with self.assertRaisesRegex(ValueError, 'architecture'):
            probe.check_executable(image, 'arm64', marker)
        struct.pack_into('<H', image, 132, 0xaa64)
        probe.check_executable(image, 'arm64', marker)
        for data in (image[:64], image[:154], image.replace(b'BSJB', b'xxxx'), image.replace(marker, b'changed')):
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                probe.check_executable(data, 'arm64', marker)

    def test_preserve_backslashes_and_all_other_names(self):
        template = (b'<Directory Id="INSTALLDIR" Name="App"/><Directory Id="EventResourceDirectory" Name="Log"/>'
                    + b'<File Source="$(var.Payload)\\example"/>' * 11 + b'<Shortcut Name="App"/>')
        self.assertEqual(probe.fixture(template), template.replace(b'Name="App"', b'Name="."', 1)
                         .replace(b'Name="Log"', b'Name="."'))
        for changed in (template.replace(b'INSTALLDIR', b'OTHER'), template.replace(b'\\', b'/')):
            with self.assertRaisesRegex(ValueError, 'template paths'):
                probe.fixture(changed)

    def test_mapped_paths_must_leave_only_the_two_directory_errors(self):
        message = 'error WIX0389: The Directory/@Name attribute is invalid\n' * 2
        probe.check_mapped(CompletedProcess([], 133, message))
        for result in (CompletedProcess([], 0, message), CompletedProcess([], 133, message + 'error WIX0027: bad file'),
                       CompletedProcess([], 133, message.replace('Directory/@Name', 'File/@Source'))):
            with self.assertRaisesRegex(ValueError, 'mapped path'):
                probe.check_mapped(result)

    def test_normalization_keeps_component_names_and_other_symbol_data(self):
        def sample(label, slash):
            fields = [dict(data=dict(path='files' + slash + str(i))) for i in range(11)]
            sections = [dict(type=label, symbols=[dict(type='File', fields=fields, id='editor')])]
            return sections + [dict(type='fragment', symbols=[]) for _ in range(8)]

        expected = probe.sha(json.dumps(sample('package', '/'), sort_keys=True).encode())
        raw = json.dumps(dict(level='compiled;combined', version='4.0.0.0', sections=sample('product', '\\')))
        with patch.dict(probe.SECTIONS, x64=expected):
            self.assertEqual(probe.check_fixture(raw, 'x64'), expected)
            for changed in (raw.replace('editor', 'other'), raw.replace('files', 'payload'), raw.replace('product', 'bundle')):
                with self.assertRaises(ValueError):
                    probe.check_fixture(changed, 'x64')
