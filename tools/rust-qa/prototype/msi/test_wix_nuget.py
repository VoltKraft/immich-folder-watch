"""Check NuGet support selection and the boundary to the historical CLI with inert data."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import wix_mingw_cli as combined
import wix_nuget as nuget


def package(license_id='Apache-2.0', version='7.9.0', target='lib/net472'):
    stream = BytesIO()
    with ZipFile(stream, 'w') as z:
        z.writestr('NuGet.Common.nuspec', f"""<package><metadata>
          <id>NuGet.Common</id><version>{version}</version>
          <repository url="https://example.invalid" commit="test"/>
          <license type="expression">{license_id}</license>
          <requireLicenseAcceptance>true</requireLicenseAcceptance>
          </metadata></package>""")
        z.writestr(f'{target}/NuGet.Common.dll', b'fixture')
        z.writestr('THIRD-PARTY-NOTICES.TXT', b'copyright')
    return ZipFile(stream)


class NuGetSupport(unittest.TestCase):
    def test_inputs(self):
        rows = list(nuget.inputs())
        self.assertEqual(len({k for k, _, _ in rows}), 26)
        self.assertEqual(sum(k.endswith('.nupkg') for k, _, _ in rows), 19)
        for filename, url, digest in rows:
            self.assertNotIn('rc.', filename)
            self.assertEqual(Path(filename).name, filename)
            self.assertTrue(url.startswith('https://'))
            self.assertRegex(digest, '^[0-9a-f]{64}$')

    def test_implementation_and_notices(self):
        with package() as z:
            data, texts, report = nuget.library(z, 'NuGet.Common', '7.9.0', 'net472')
            self.assertEqual(data, b'fixture')
            self.assertEqual(texts['THIRD-PARTY-NOTICES.TXT'], b'copyright')
            self.assertTrue(report['requireLicenseAcceptance'])
            self.assertEqual(report['license'], 'Apache-2.0')

    def test_refuse_other_inputs(self):
        for args, message in [({'license_id': 'MIT'}, 'license'), ({'target': 'ref/net472'}, 'implementation'),
                              ({'version': '7.9.0-rc.42413'}, 'identity')]:
            with self.subTest(args=args), package(**args) as z, self.assertRaisesRegex(ValueError, message):
                nuget.library(z, 'NuGet.Common', '7.9.0', 'net472')

    def test_missing_or_changed_terms_stop_before_build(self):
        with TemporaryDirectory() as work:
            root = Path(work)
            with self.assertRaises(FileNotFoundError):
                nuget.review(root, root, {})
            (root / 'Apache-2.0.txt').write_bytes(b'incomplete')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                nuget.review(root, root, {})

    def test_reject_mixed_sources(self):
        for old, new in [(None, None), (Path('sdk'), Path('packages'))]:
            with self.assertRaisesRegex(ValueError, 'exactly one'):
                combined.trial(None, None, None, None, old, nuget_support=new)

    def test_reject_stale_extension_or_mixed_binder(self):
        original = {'WixToolset.Core.ExtensionCache.dll': 'old', 'wix.exe.config': 'config',
                    'wixnative.exe': 'win', 'NuGet.Common.dll': 'sdk'}
        expected = {**original, 'NuGet.Common.dll': 'package'}
        trial = {**expected, 'WixToolset.Core.ExtensionCache.dll': nuget.EXTENSION,
                 'wix.exe.config': nuget.cli.CONFIG, 'wixnative.exe': 'helper'}
        binding = combined.binding
        with patch.object(binding, 'BINDER', binding.canonical(original)), \
                patch.object(nuget, 'COMPILER', binding.canonical(trial)):
            self.assertEqual(nuget.check(trial, expected, original, 'helper'), sorted(trial))
            for key in trial:
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'NuGet compiler'):
                    nuget.check({**trial, key: original[key]}, expected, original, 'helper')
            with self.assertRaisesRegex(ValueError, 'alternative compiler'):
                combined.check(trial, original)

    def test_repeat_check_refuses_changed_tool(self):
        before = {'wix.exe': 'first'}
        with patch.object(combined, 'os', name='os') as system, \
                patch.object(combined.platform, 'machine', return_value='AMD64'), \
                patch.object(combined, 'inventory', side_effect=[before, {}]), \
                patch.object(nuget, 'COMPILER', combined.binding.canonical(before)), \
                patch.object(combined.binding, 'compile_one', return_value={'sha256': 'a'}) as build:
            system.name = 'nt'
            with self.assertRaisesRegex(ValueError, 'NuGet compiler'):
                combined.fixtures(Path(), None, {}, nuget.COMPILER)
            self.assertEqual(build.call_count, 1)
            self.assertEqual(build.call_args.args[-1], nuget.COMPILER)

    def test_only_framework_packs_and_package_implementations(self):
        framework = nuget.cli.sdk.framework
        with TemporaryDirectory() as work:
            root = Path(work)
            pins = {'system.collections.immutable.6.0.1': 'absent', 'system.reflection.metadata.6.0.2': 'absent'}
            for package_id, entry in [('microsoft.netframework.fixture', 'build/.NETFramework/v4.7.2/Test.dll'),
                                      ('netstandard.fixture', 'build/netstandard2.0/ref/netstandard.dll')]:
                archive = root / (package_id + '.nupkg')
                with ZipFile(archive, 'w') as z:
                    z.writestr(entry, b'reference')
                pins[package_id] = nuget.sha(archive.read_bytes())
            libraries = {name + '.dll': name.encode() for name in [*nuget.PACKAGES, *nuget.DIRECT]}
            with patch.dict(framework.PACKAGES, pins, clear=True), patch.object(framework, 'FRAMEWORK', ['Test']):
                paths = nuget.references(root, root, root / 'cli', libraries)
            self.assertEqual(paths[0], root / 'ref/Test.dll')
            self.assertEqual(paths[-1].name, 'System.IO.Pipelines.dll')
            self.assertEqual((root / 'standard/netstandard.dll').read_bytes(), b'reference')
            self.assertEqual({p.name: p.read_bytes() for p in paths[1:]}, libraries)

    def test_notices_do_not_copy_programs_or_overwrite(self):
        with TemporaryDirectory() as work:
            root = Path(work)
            selection = root / 'selection.zip'
            with ZipFile(selection, 'w') as z:
                z.writestr('direct.json', '{"originalHost":{}}')
            dest = root / 'terms'
            evidence = ({'tool.dll': b'program'}, {'terms.txt': b'license'}, b'{}')
            with patch.object(nuget.cli, 'SELECTION', nuget.sha(selection.read_bytes())), \
                    patch.object(nuget, 'review', return_value=evidence):
                self.assertEqual(nuget.notices(selection, root, root, dest), nuget.sha(b'{}'))
                self.assertEqual(sorted(p.name for p in dest.iterdir()), ['review.json', 'terms.txt'])
                with self.assertRaises(FileExistsError):
                    nuget.notices(selection, root, root, dest)
