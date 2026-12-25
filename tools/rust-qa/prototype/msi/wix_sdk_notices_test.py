"""Portable controls for the corrected private SDK. No SDK, network or installer required."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import wix_sdk_notices as notices


class SdkNotices(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.header = b'<?xml version="1.0"?>\n<!-- Copyright. Microsoft Reciprocal License. -->\n'
        self.body = b'<configuration><runtime/></configuration>'
        self.source = self.header + self.body
        self.old = b'<?xml version="1.0"?>\r\n<configuration><runtime><keep/></runtime></configuration>'
        self.expected = self.header + self.old.split(b'\r\n', 1)[1]
        self.paths = [self.root / n for n in notices.CONFIGS]
        for path in self.paths:
            notices.sdk.put(path, self.old)

    def setup_config(self):
        self.enterContext(patch.multiple(notices, UPSTREAM=notices.sha(self.source), OLD=notices.sha(self.old)))
        self.enterContext(patch.object(notices.cli, 'CONFIG', notices.sha(self.expected)))

    def test_restore_prefix_for_every_host_without_reserializing_redirects(self):
        self.setup_config()
        notices.restore(self.root, self.source)
        for path in self.paths:
            self.assertEqual(path.read_bytes(), self.expected)
        with self.assertRaisesRegex(ValueError, 'generated configuration'):
            notices.restore(self.root, self.source)

    def test_reject_untrusted_prolog_or_unexpected_result_before_writing(self):
        self.setup_config()
        with self.assertRaisesRegex(ValueError, 'upstream'):
            notices.restore(self.root, self.body)
        with patch.object(notices.cli, 'CONFIG', notices.sha(self.source)):
            with self.assertRaisesRegex(ValueError, 'credit or settings'):
                notices.restore(self.root, self.source)
        self.assertEqual([p.read_bytes() for p in self.paths], [self.old] * 3)

    def test_check_all_hosts_before_writing_any(self):
        self.setup_config()
        self.paths[-1].write_bytes(self.body)
        with self.assertRaisesRegex(ValueError, 'generated configuration'):
            notices.restore(self.root, self.source)
        self.assertEqual(self.paths[0].read_bytes(), self.old)

    def test_compiler_changes_only_the_config(self):
        host = json.loads(Path(__file__).with_name('wix-cli-reference.json').read_bytes())['originalHost']
        self.assertEqual(notices.canonical(host), notices.binding.BINDER)
        self.assertEqual(host['wix.exe.config'], notices.OLD)
        host['wix.exe.config'] = notices.cli.CONFIG
        self.assertEqual(notices.canonical(host), notices.COMPILER)

    def test_both_layouts_require_all_three_configurations(self):
        for reduced in (False, True):
            files = dict.fromkeys(notices.CONFIGS, notices.cli.CONFIG)
            with self.assertRaisesRegex(ValueError, 'file set'):
                notices.check_files(files, reduced)
            for path in notices.CONFIGS:
                with patch.dict(files, {path: notices.OLD}), self.assertRaisesRegex(ValueError, 'credit'):
                    notices.check_files(files, reduced)

    def test_full_layout_cannot_execute_or_report_binding(self):
        sdk = notices.sdk
        report = dict(sourceRevision=sdk.WIX_REVISION, sourceSha256=sdk.WIX_SOURCE,
                      generatorSha256=sdk.text.MODIFIED, configSha256=notices.cli.CONFIG,
                      managed={}, native={}, package=dict(files={}),
                      sdkExecuted=False, msiBuilt=False, signed=False)
        with (patch.object(notices, 'NATIVE', notices.canonical({})),
              patch.object(notices.offline, 'MANAGED', notices.canonical({})),
              patch.object(notices, 'check_package')):
            self.assertEqual(notices.verify(report, False), {})
            for change in (dict(signed=True), dict(sdkExecuted=True), dict(msiBuilt=True), dict(binding={}),
                           dict(configSha256=notices.OLD), dict(native={'changed': True})):
                with self.assertRaises(ValueError):
                    notices.verify(dict(report, **change), False)

    def test_wrong_packer_or_changed_repeat_stops_before_compiler(self):
        package = dict(id=notices.sdk.ID, version=notices.sdk.VERSION, nugetSha256=notices.offline.PACKER,
                       sha256='a' * 64, repeatedSha256='a' * 64, rawPackSha256=['b' * 64, 'c' * 64])
        for change in (dict(nugetSha256='bad'), dict(repeatedSha256='0' * 64),
                       dict(rawPackSha256=[]), dict(id='other')):
            with self.assertRaises(ValueError):
                notices.check_package(dict(package, **change), True)

    def test_raw_hashes_must_be_a_json_array_of_two_strings(self):
        digest = notices.PACKAGES[False]
        package = dict(id=notices.sdk.ID, version=notices.sdk.VERSION, nugetSha256=notices.offline.PACKER,
                       sha256=digest, repeatedSha256=digest, files={})
        with patch.object(notices, 'check_files'):
            notices.check_package(dict(package, rawPackSha256=['1' * 64, '2' * 64]), False)
            for raw in ({'1' * 64: None, '2' * 64: None}, None, 'ab', ['1' * 64, None], [False, 1]):
                with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, 'Inconsistent normalized SDK'):
                    notices.check_package(dict(package, rawPackSha256=raw), False)

    def test_different_but_repeatable_sdk_is_rejected(self):
        package = dict(id=notices.sdk.ID, version=notices.sdk.VERSION, nugetSha256=notices.offline.PACKER,
                       sha256=notices.PACKAGES[False], repeatedSha256=notices.PACKAGES[False],
                       rawPackSha256=['1' * 64, '2' * 64])
        with self.assertRaisesRegex(ValueError, 'normalized SDK'):
            notices.check_package(package, True)

    def test_matching_repeat_alone_cannot_replace_original_synthetic_output(self):
        result = dict(synthetic=True, installed=False, compilerFiles=34,
                      compilerSha256=notices.COMPILER, targets={'changed': {}})
        report = dict(sourceRevision=notices.sdk.WIX_REVISION, sourceSha256=notices.sdk.WIX_SOURCE,
                      generatorSha256=notices.sdk.text.MODIFIED, configSha256=notices.cli.CONFIG,
                      managed={}, native={}, package=dict(files={}), binding=result,
                      sdkExecuted=True, msiBuilt=True, signed=False)
        with (patch.object(notices, 'NATIVE', notices.canonical({})),
              patch.object(notices.offline, 'MANAGED', notices.canonical({})),
              patch.object(notices, 'check_package'), patch.object(notices, 'check_targets'),
              self.assertRaisesRegex(ValueError, 'corrected binding')):
            notices.verify(report, True)

    def test_wrong_extracted_compiler_never_runs(self):
        with (patch.object(notices.binding, 'extract', return_value={}),
              patch.object(notices.binding, 'compile_one') as run,
              self.assertRaisesRegex(ValueError, 'extracted compiler')):
            notices.qualify(self.root, {})
        run.assert_not_called()

    def test_change_between_attempts_stops_binding(self):
        files = {'wix.exe.config': notices.sha(b'original')}
        folder = self.root / 'binder'
        notices.sdk.put(folder / 'wix.exe.config', b'original')

        def change(*args):
            (folder / 'wix.exe.config').write_bytes(b'changed')

        with (patch.object(notices, 'COMPILER', notices.canonical(files)),
              patch.object(notices.binding, 'extract', return_value=files),
              patch.object(notices.binding, 'compile_one', side_effect=change) as run,
              self.assertRaisesRegex(ValueError, 'Changed compiler')):
            notices.qualify(self.root, {})
        run.assert_called_once()

    def test_fixture_identity_and_readback_are_separate_from_repeat_digests(self):
        entries, retained = {}, {}
        for arch in ('x64', 'arm64'):
            facts, _ = notices.binding.fixture(self.root / arch, arch, notices.COMPILER)
            code = facts.pop('package')
            retained[arch] = dict(facts, tables={'descriptions': 0})
            entries[arch] = dict(retained[arch], package=code, sha256='a' * 64, repeatedSha256='a' * 64)
        with patch.object(notices, 'FIXTURES', notices.canonical(retained)):
            notices.check_targets(entries)
            for key, value in [('package', 'old'), ('repeatedSha256', 'b' * 64), ('tables', {'descriptions': 1})]:
                with patch.dict(entries['arm64'], {key: value}), self.assertRaises(ValueError):
                    notices.check_targets(entries)
            with self.assertRaisesRegex(ValueError, 'Both inert targets'):
                notices.check_targets({'x64': entries['x64']})


if __name__ == '__main__':
    unittest.main()
