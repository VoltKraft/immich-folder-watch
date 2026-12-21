"""Check the two WiX projections and private x64 rehearsal using inert inputs."""
from contextlib import contextmanager
from pathlib import Path
import os
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import recipient_notices as trial
import wix_sdk_notices as sdk_trial


class RecipientNotices(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.recipe = dict(architecture='x64', upgradeCode='00000000-0000-0000-0000-000000000001',
                           sdkSha256='old', sourceBinder=dict(compilerSha256='old', host='x64'), revision='original')
        old = trial.code(self.recipe)
        self.original = b'prefix' + old.encode() + b'suffix'
        digest = trial.digest(self.original)
        self.facts = dict(self.recipe, packageCode=old, sha256=digest, repeatedSha256=digest)
        self.expected = trial.prediction(self.facts)
        self.rebuilt = b'prefix' + self.expected['expectedPackageCode'].encode() + b'suffix'
        self.expected['expectedSha256'] = trial.digest(self.rebuilt)

    def test_five_helpers_match_pins(self):
        for name, digest in trial.HELPERS.items():
            self.assertEqual(trial.digest(Path(__file__).with_name(name + '.py').read_bytes()), digest)

    def test_two_inputs_change_before_new_package_identity(self):
        self.assertEqual(self.facts['sourceBinder']['compilerSha256'], 'old')
        self.assertEqual(self.expected['expectedRecipe'], dict(self.recipe, sdkSha256=trial.SDK,
                         sourceBinder=dict(compilerSha256=trial.CLI, host='x64')))
        self.assertNotEqual(self.expected['expectedPackageCode'], self.facts['packageCode'])
        self.assertEqual(trial.compare_bytes(self.original, self.expected, rebuilt=False), 6)
        self.assertEqual(trial.compare_bytes(self.rebuilt, self.expected, rebuilt=True), 6)

    def test_damaged_historical_recipe_stops_projection(self):
        for changes in (dict(packageCode='other'), dict(repeatedSha256='other'), dict(revision='other')):
            with self.assertRaises(ValueError):
                trial.prediction(dict(self.facts, **changes))

    def test_reject_extra_change_even_when_presented_digest_matches(self):
        changed = self.rebuilt + b'extra'
        record = dict(self.expected, expectedSha256=trial.digest(changed))
        with self.assertRaisesRegex(ValueError, 'outside'):
            trial.compare_bytes(changed, record, rebuilt=True)

    def test_missing_repeated_or_both_codes_are_rejected(self):
        for data in [b'', self.rebuilt * 2, self.rebuilt + self.original]:
            with self.assertRaisesRegex(ValueError, 'ambiguous'):
                trial.compare_bytes(data, dict(self.expected, expectedSha256=trial.digest(data)), rebuilt=True)

    def test_no_binding_report_for_a_prediction_or_archived_image(self):
        (self.root / 'build.json').write_bytes(b'{}')
        (self.root / 'prototype.msi').write_bytes(self.original)
        with self.assertRaisesRegex(ValueError, 'build.json bytes'):
            trial.compare_result(self.root, self.expected)
        with self.assertRaisesRegex(ValueError, 'Different MSI'):
            trial.compare_bytes(self.original, self.expected, rebuilt=True)

    def test_refuse_unverified_original_or_wrong_architecture(self):
        path = self.root / 'original.zip'
        path.write_bytes(b'not a package')
        for arch in trial.ORIGINAL:
            with self.assertRaisesRegex(ValueError, 'historical ZIP'):
                trial.project(arch, path)

    def test_historical_pins_survive_failure(self):
        binder = sdk_trial.binding
        candidate = binder.candidate
        historical = candidate.PRIVATE_SDK, binder.BINDER
        with self.assertRaisesRegex(ValueError, 'stop'):
            with trial.use_corrected_tools(candidate, binder, sdk_trial):
                self.assertEqual((candidate.PRIVATE_SDK, binder.BINDER), (trial.SDK, trial.CLI))
                raise ValueError('stop')
        self.assertEqual((candidate.PRIVATE_SDK, binder.BINDER), historical)
        with patch.object(sdk_trial, 'COMPILER', 'other'), self.assertRaisesRegex(ValueError, 'Different corrected'):
            with trial.use_corrected_tools(candidate, binder, sdk_trial):
                self.fail('Reached unpinned tools')

    def test_ci_stops_before_checkout(self):
        with patch.dict(os.environ, CI='true'), self.assertRaisesRegex(ValueError, 'Local Windows'):
            trial.replay(None, None, None, ['unsupported'])

    def test_disconnected_guest_checked_before_inputs_or_compilation(self):
        driver = Mock()
        driver.check_guest.side_effect = ValueError('online')
        with self.assertRaisesRegex(ValueError, 'online'):
            trial.bind(self.root, driver, None, None, [])
        driver.candidate.compile_msi.assert_not_called()

    def test_local_sdk_scope_requires_complete_input_replay_and_rechecks_guest(self):
        for count in (7, 8):
            root = self.root / str(count)
            rust = self.root / ('rust' + str(count))
            rust.mkdir()
            candidate = SimpleNamespace(ROOT=root, PRIVATE_SDK='old', compile_msi=Mock())
            binder = SimpleNamespace(candidate=candidate, BINDER='old')
            inputs = SimpleNamespace(reads=set(range(count)), cache=dict.fromkeys(range(8)), open=Mock(), hashes={})
            sdk = SimpleNamespace(urlopen='old')
            driver = Mock(candidate=candidate)

            @contextmanager
            def qualified(source, dotnet, vs, reduced):
                self.assertIs(sdk.urlopen, inputs.open)
                self.assertTrue(reduced)
                yield {}, root / 'private.nupkg'

            fake = SimpleNamespace(PACKAGES={True: trial.SDK}, COMPILER=trial.CLI, binding=binder,
                                   qualified=qualified, sdk=sdk, offline=Mock(Inputs=Mock(return_value=inputs)))
            with patch.dict(os.environ), patch.object(trial, 'compare_result', return_value={}):
                if count == 7:
                    with self.assertRaisesRegex(ValueError, 'Incomplete'):
                        trial.bind(root, driver, fake, self.expected, [rust] * 4)
                    candidate.compile_msi.assert_not_called()
                else:
                    trial.bind(root, driver, fake, self.expected, [rust] * 4)
                    self.assertEqual(driver.check_guest.call_count, 2)
                    self.assertEqual(driver.offline.check.call_count, 2)
                    candidate.compile_msi.assert_called_once_with(root / 'payload', root / 'private.nupkg',
                                                             root / 'out', 'x64', 'original', private=True)
            self.assertEqual((candidate.PRIVATE_SDK, binder.BINDER, sdk.urlopen), ('old', 'old', 'old'))


if __name__ == '__main__':
    unittest.main()
