"""Portable SDK controls. No compilers, downloads or installed SDK needed."""
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

import wix_sdk_build as sdk


class SdkTests(unittest.TestCase):
    def test_verified_downloads_are_followed_by_private_packaging(self):
        support = {'sample.1.0.0': sdk.sha(b'input')}
        dotnet = Path('dotnet')
        files = {f'notices/windows-sdk-{v}/{name}': value for v, notice in sdk.audit.NOTICES.items()
                 for name, value in [('LICENSE.txt', sdk.audit.TERMS), ('ThirdPartyNotices.txt', notice)]}
        with (patch.object(sdk.sys, 'platform', 'win32'),
              patch.object(sdk.framework, 'PACKAGES', support),
              patch.object(sdk, 'urlopen') as fetch,
              patch.object(sdk, 'stage'), patch.object(sdk, 'notices'),
              patch.object(sdk, 'compile_managed', return_value={'assemblies': list(range(26))}),
              patch.object(sdk, 'compile_native', return_value={}),
              patch.object(sdk, 'package', return_value={'id': sdk.ID, 'files': files}) as pack):
            fetch.return_value.__enter__.return_value.read.return_value = b'input'
            report = sdk.build(Path('archive'), dotnet, Path('vs'))
            self.assertEqual(report['package']['id'], sdk.ID)
            pack.assert_called_once()
            self.assertEqual(pack.call_args.args[0].name, 'layout')
            self.assertEqual(pack.call_args.args[1], dotnet)
            self.assertFalse(any(report[k] for k in ('sdkExecuted', 'msiBuilt', 'signed')))
            fetch.return_value.__enter__.return_value.read.return_value = b'changed'
            with self.assertRaisesRegex(ValueError, 'support package'):
                sdk.build(Path('archive'), dotnet, Path('vs'))
            pack.assert_called_once()
            fetch.return_value.__enter__.return_value.read.return_value = b'input'
            legacy = {'notices/dotnet/LICENSE.txt': sdk.audit.TERMS,
                      'notices/dotnet/ThirdPartyNotices.txt': sdk.audit.NOTICES['6.0.428']}
            with patch.dict(files, legacy, clear=True), self.assertRaisesRegex(ValueError, 'Both SDK notice sets'):
                sdk.build(Path('archive'), dotnet, Path('vs'))

    def test_full_build_is_compile_only_and_pins_every_member(self):
        files = {'sample': 'a' * 64}
        package = dict(files=files, sha256='x', repeatedSha256='x', rawPackSha256=['a', 'b'])
        report = dict(package=package, sdkExecuted=False, msiBuilt=False, signed=False)
        with patch.dict(sdk.LAYOUTS, {False: (1, sdk.binding.canonical(files))}):
            sdk.verify_layout(report, False)
            for change in (dict(binding={}), dict(msiBuilt=True), dict(sdkExecuted=True), dict(signed=True)):
                with self.assertRaisesRegex(ValueError, 'execution'):
                    sdk.verify_layout(dict(report, **change), False)
            package['repeatedSha256'] = 'y'
            with self.assertRaisesRegex(ValueError, 'normalized'):
                sdk.verify_layout(report, False)
            files['sample'] = 'b' * 64
            with self.assertRaisesRegex(ValueError, 'layout'):
                sdk.verify_layout(report, False)

    def test_full_sdk_cannot_be_exported(self):
        with self.assertRaisesRegex(ValueError, 'Cannot export'):
            sdk.build(None, None, None, save_private=Path('never.nupkg'))

    def test_measurement_never_exports_or_executes(self):
        with self.assertRaisesRegex(ValueError, 'Cannot export a measurement'):
            sdk.build(None, None, None, binder=True, measure=True, save_private=Path('never.nupkg'))

    def test_reject_other_generator_with_matching_assignment(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            path = folder / sdk.text.GENERATOR
            sdk.put(path, b'row[9] = columnDef.Description;')
            with self.assertRaisesRegex(ValueError, 'generator source'):
                sdk.text.prepare(folder)
            self.assertEqual(path.read_bytes(), b'row[9] = columnDef.Description;')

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

    def test_only_container_metadata_is_normalized(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            expected = {'Sdk/Sdk.targets': sdk.sha(b'original')}
            files = {sdk.ID + '.nuspec': f'<package><metadata><id>{sdk.ID}</id><version>{sdk.VERSION}</version>'
                     '<packageTypes><packageType name="MSBuildSdk"/></packageTypes></metadata></package>',
                     'Sdk/Sdk.targets': b'original', '_rels/.rels': b'metadata'}

            def produce(i):
                raw = folder / f'{i}.nupkg'
                with ZipFile(raw, 'x') as z:
                    for name in sorted(files, reverse=bool(i)):
                        z.writestr(ZipInfo(name, (2020 + i, 1, 1, 1, 1, 0)), files[name])
                return sdk.stable_package(raw, folder / f'{i}.stable', expected)

            first, a = produce(0)
            second, b = produce(1)
            self.assertNotEqual(a, b)
            self.assertEqual(first, second)
            files['_rels/.rels'] = b'changed'
            self.assertNotEqual(first['sha256'], produce(2)[0]['sha256'])
            files['Sdk/Sdk.targets'] = b'changed'
            with self.assertRaisesRegex(ValueError, 'Changed package payload'):
                produce(3)
            self.assertFalse((folder / '3.stable').exists())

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

    def test_require_the_matching_public_key_and_no_downgrades(self):
        token = 'ab' * 8
        app = dict(refs={'Library': '8.0.0.0', 'System': '4.0.0.0'}, refTokens={'Library': token})
        library = dict(version='9.0.0.0', token=token, refs={})
        metadata = {'app': app, 'Library': library}
        self.assertEqual(sdk.redirects(metadata, {'System'}), {'Library': '9.0.0.0'})
        with self.assertRaisesRegex(ValueError, 'Missing System'):
            sdk.redirects(metadata, set())
        with self.assertRaisesRegex(ValueError, 'public key'):
            sdk.redirects({**metadata, 'Library': dict(library, token='')}, {'System'})
        with self.assertRaisesRegex(ValueError, 'Older local assembly'):
            sdk.redirects({**metadata, 'Library': dict(library, version='6.0.0.1')}, {'System'})

    def test_framework_redirects_preserve_upstream_settings_and_notice(self):
        with tempfile.TemporaryDirectory() as work:
            config = Path(work) / 'wix.exe.config'
            config.write_text('<configuration><!--copyright--><runtime><keep/></runtime></configuration>')
            sdk.apply_bindings(config, {'Library': dict(token='ab' * 8)}, {'Library': '9.0.0.0'})
            self.assertIn('<!--copyright-->', config.read_text())
            tree = sdk.ET.parse(config)
            self.assertIsNotNone(tree.find('runtime/keep'))
            redirect = tree.find('runtime/{*}assemblyBinding/{*}dependentAssembly/{*}bindingRedirect')
            self.assertEqual(redirect.attrib, dict(oldVersion='0.0.0.0-9.0.0.0', newVersion='9.0.0.0'))
