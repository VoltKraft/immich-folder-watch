"""Recheck the original guest returns when the private x64 evidence is available."""
import json
from pathlib import Path
import tempfile
import unittest

import compare_native
import guest_checkout
import guest_vm


class ComparisonTests(unittest.TestCase):
    def evidence(self, build, directory):
        guest = build.base/build.isolated.parent/'guest-build'/directory
        archive = build.base/'windows-x64/immich-folder-watch-windows-x64.zip'
        reference = build.base/'checks/windows-package.json'
        if not (guest/'native-comparison.json').is_file():
            self.skipTest(f'Private {build.revision[:8]} guest evidence is unavailable')
        return guest, archive, reference

    def test_existing_guest_comparisons_and_diagnostic_refusal(self):
        for build, name in [(guest_vm.HISTORICAL, 'native-02'), (guest_vm.BUILDS[guest_vm.CURRENT_REV], 'native-01')]:
            with self.subTest(revision=build.revision):
                guest, archive, reference = self.evidence(build, name)
                self.assertEqual(compare_native.compare(guest, archive, reference),
                                 guest_vm.read(guest/'native-comparison.json'))
                with self.assertRaisesRegex(ValueError, 'original package receipt|offline guest for this portable package'):
                    compare_native.compare(guest, archive, reference, hosted_checkout=True)

    def test_relabeling_the_host_inputs_cannot_turn_an_old_guest_into_a_checkout_measurement(self):
        build = guest_vm.HOSTED_DIAGNOSTIC
        guest, archive, reference = self.evidence(build, 'native-01')
        with tempfile.TemporaryDirectory() as name:
            trial = Path(name)
            for entry in ('returned', 'standard-account.json', 'serial.log'):
                (trial/entry).symlink_to(guest/entry)
            inputs = guest_vm.read(guest/'inputs.json')
            inputs.update(dvd=build.dvd, mediaReceipt=build.manifest, hostedCheckout=str(guest_checkout.HOSTED))
            (trial/'inputs.json').write_text(json.dumps(inputs))
            with self.assertRaisesRegex(ValueError, 'offline guest for this portable package'):
                compare_native.compare(trial, archive, reference)
            with self.assertRaisesRegex(ValueError, 'Standard user, serial report or output volume differs'):
                compare_native.compare(trial, archive, reference, hosted_checkout=True)


if __name__ == '__main__':
    unittest.main()
