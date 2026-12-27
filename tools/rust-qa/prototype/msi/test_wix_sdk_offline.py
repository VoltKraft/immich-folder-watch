"""Synthetic controls for the offline input provider. Never download, bind or install."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.request import Request

import wix_sdk_build as sdk
import wix_sdk_offline as trial


class OfflineInputs(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)

        def fixture(name):
            path = self.root / name
            path.write_bytes(name.encode())
            return trial.digest(path)

        packages = {name: fixture(name + '.nupkg') for name in sdk.framework.PACKAGES}
        texts = {v: (*row[:5], fixture(v + '.range'), row[6]) for v, row in sdk.SDK_TEXTS.items()}
        self.fake = SimpleNamespace(WIX_SOURCE=fixture('wix.tar.gz'), SDK_TEXTS=texts,
                                    framework=SimpleNamespace(PACKAGES=packages))

    def test_reads_exact_requests_without_fallback(self):
        inputs = trial.Inputs(self.fake, self.root)
        for name in self.fake.framework.PACKAGES:
            package, *version = name.rsplit('.', 3)
            url = f'https://api.nuget.org/v3-flatcontainer/{package}/{".".join(version)}/{name}.nupkg'
            with inputs.open(url, timeout=90) as response:
                self.assertEqual(response.read(), (name + '.nupkg').encode())
        for v, (start, _, _, end, size, _, _) in self.fake.SDK_TEXTS.items():
            url = f'https://builds.dotnet.microsoft.com/dotnet/Sdk/{v}/dotnet-sdk-{v}-win-x64.zip'
            with inputs.open(Request(url, headers={'Range': f'bytes={start}-{end}'}), timeout=90) as response:
                self.assertEqual(response.read(), (v + '.range').encode())
                self.assertEqual(response.status, 206)
                self.assertEqual(response.headers['Content-Range'], f'bytes {start}-{end}/{size}')
            for changed in (url, url + '?query', Request(url, headers={'Range': f'bytes=0-{end}'})):
                with self.assertRaisesRegex(ValueError, 'Unrecognized'):
                    inputs.open(changed, timeout=90)
        self.assertEqual(len(inputs.reads), 8)

    def test_unexpected_and_missing_inputs(self):
        extra = self.root / 'vendor.nupkg'
        extra.touch()
        with self.assertRaisesRegex(ValueError, 'exactly nine'):
            trial.Inputs(self.fake, self.root)
        extra.unlink()
        (self.root / '6.0.428.range').unlink()
        with self.assertRaisesRegex(ValueError, 'exactly nine'):
            trial.Inputs(self.fake, self.root)

    def test_every_input_is_authenticated(self):
        for path in self.root.iterdir():
            with self.subTest(name=path.name):
                raw = path.read_bytes()
                path.write_bytes(raw + b'x')
                with self.assertRaisesRegex(ValueError, 'Different SDK input'):
                    trial.Inputs(self.fake, self.root)
                path.write_bytes(raw)

    def test_build_uses_recipe_from_pack_and_original_redirects(self):
        base = Path(__file__).parent
        self.assertEqual(trial.digest(base / 'wix_sdk_build.py'), trial.BUILDER)
        self.assertEqual(trial.digest(base / 'recipient_msi.py'), trial.PROVIDER)
        self.assertEqual(trial.digest(base / 'wix_sdk_linux.patch'), trial.PATCH)
        reference = json.loads((base / 'wix-cli-reference.json').read_bytes())
        self.assertEqual(trial.REDIRECTS, reference['bindings']['newerLocalVersions'])

    def test_mismatched_build_environment_is_rejected(self):
        tools = dict(x64=dict(tools={'cl': 'compiler'}, versions={'WINDOWSSDKVERSION': 'version'}))
        record = dict(native=tools, managed=dict(assemblies={}), package=dict(nugetSha256='packer'))
        checks = SimpleNamespace(sdk=sdk, verify=lambda r, reduced: {'checked': reduced})
        with patch.multiple(trial, MANAGED=sdk.binding.canonical(record['managed']),
                            NATIVE=sdk.binding.canonical(tools), PACKER='packer'):
            self.assertEqual(trial.verify_build(checks, record), {'checked': True})
            for group, key in ((tools['x64']['tools'], 'cl'), (record['package'], 'nugetSha256'),
                               (record['managed'], 'assemblies')):
                with patch.dict(group, {key: 'changed'}), self.assertRaisesRegex(ValueError, 'Different'):
                    trial.verify_build(checks, record)

    def test_managed_trial_checks_all_three_maps_and_the_layout(self):
        canonical = sdk.binding.canonical
        report = dict(assemblies={'a': 1}, bindings={'b': 2}, references={'c': 3})
        files = {str(n): str(n) for n in range(161)}
        with patch.multiple(trial, ASSEMBLIES=canonical(report['assemblies']), BINDINGS=canonical(report['bindings']),
                            CROSS_REFERENCES=canonical(report['references']), LAYOUT=canonical(files)):
            trial.compare_managed(canonical, report, files)
            for key in report:
                with self.subTest(key=key), self.assertRaises(ValueError):
                    trial.compare_managed(canonical, {**report, key: {}}, files)
            for bad in (dict(files, other='extra'), {**files, '0': 'changed'}):
                with self.assertRaisesRegex(ValueError, 'layout'):
                    trial.compare_managed(canonical, report, bad)

    def test_only_the_checked_windows_default_manifest_is_used(self):
        path = self.root / 'sdk/10.0.401/Roslyn/bincore/Microsoft.CodeAnalysis.dll'
        path.parent.mkdir(parents=True)
        path.write_bytes(b'other')
        with self.assertRaisesRegex(ValueError, 'Roslyn'):
            trial.default_manifest(self.root)
