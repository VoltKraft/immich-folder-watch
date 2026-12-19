"""Portable SDK controls. No compilers, downloads or installed SDK needed."""
import json
from pathlib import Path
import struct
import tempfile
import unittest
from zipfile import ZipFile

import wix_sdk_build as sdk


class SdkTests(unittest.TestCase):
    def test_require_the_original_archive_before_staging(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            source = folder / 'source.tar.gz'
            source.write_bytes(b'changed source')
            with self.assertRaisesRegex(ValueError, 'archive SHA-256'):
                sdk.stage(source, folder, folder / 'layout')
            self.assertEqual(list(folder.iterdir()), [source])

    def test_all_five_sdk_versions_are_required_exactly_once(self):
        raw = b'<x>' + b' '.join(b'$$WixToolset' + key + b'Version$$' for key in
                                (b'Major', b'Minor', b'Patch', b'MajorMinor', b'')) + b'</x>'
        self.assertEqual(sdk.expand(raw), b'<x>6 0 2 6.0 6.0.2</x>')
        for changed in (raw.replace(b'Patch', b'Major'), raw * 2):
            with self.assertRaisesRegex(ValueError, 'placeholders'):
                sdk.expand(changed)

    def test_helpers_have_distinct_rid_locations(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / 'wix.dll').touch()
            (root / 'WixToolset.BuildTasks.dll').touch()
            targets = json.loads(sdk.deps(root))['targets']['.NETCoreApp,Version=v6.0']
            entry, = targets.values()
            self.assertEqual(entry['runtime'], {'wix.dll': {}})
            self.assertEqual(len(entry['runtimeTargets']), 6)
            for arch in ('x86', 'x64', 'arm64'):
                for name in ('wixnative.exe', 'mergemod.dll'):
                    key = f'runtimes/win-{arch}/native/{name}'
                    self.assertEqual(entry['runtimeTargets'][key], dict(rid='win-' + arch, assetType='native'))

    def test_reject_modified_archives_and_vendor_identity(self):
        with tempfile.TemporaryDirectory() as work:
            archive = Path(work) / 'test.nupkg'
            expected = {'Sdk/Sdk.targets': sdk.sha(b'original')}
            for name, payload, extra in [(sdk.ID, b'original', False), ('WixToolset.Sdk', b'original', False),
                                         (sdk.ID, b'changed', False), (sdk.ID, b'original', True)]:
                with ZipFile(archive, 'w') as package:
                    package.writestr(sdk.ID + '.nuspec', f'''<package><metadata>
                        <id>{name}</id><version>{sdk.VERSION}</version>
                        <packageTypes><packageType name="MSBuildSdk"/></packageTypes></metadata></package>''')
                    package.writestr('Sdk/Sdk.targets', payload)
                    if extra:
                        package.writestr('tools/extra.dll', b'extra')
                if name == sdk.ID and payload == b'original' and not extra:
                    self.assertEqual(sdk.check_package(archive, expected)['files'], expected)
                else:
                    with self.assertRaises(ValueError):
                        sdk.check_package(archive, expected)

    def test_native_x86_checks_pe32_clr_offset(self):
        image = bytearray(512)
        image[:2] = b'MZ'
        struct.pack_into('<I', image, 60, 128)
        struct.pack_into('<4sHH', image, 128, b'PE\0\0', 0x14c, 3)
        struct.pack_into('<H', image, 152, 0x10b)
        struct.pack_into('<H', image, 220, 3)
        image.extend('smartcab extractcab enumcab certhashes'.encode('utf-16le'))
        self.assertEqual(sdk.native.inspect(image, 'x86')['machine'], '0x14c')
        struct.pack_into('<II', image, 360, 4096, 72)
        with self.assertRaisesRegex(ValueError, 'native PE'):
            sdk.native.inspect(image, 'x86')
