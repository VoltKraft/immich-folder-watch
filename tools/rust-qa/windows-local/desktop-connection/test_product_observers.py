"""Verify the guest handoff for optional product desktop observers without booting Windows."""
import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import install


class ProductObservers(unittest.TestCase):
    def test_require_standalone_encrypted_install(self):
        for trial in install.PRODUCT_UI:
            for mode, flags in [('qcow2', {}), ('ram-zstd', {}), ('encrypted-local', dict(connected_service=True)),
                                ('encrypted-local', dict(service_rdp_guard=True))]:
                with self.subTest(trial=trial, mode=mode, flags=flags):
                    with self.assertRaisesRegex(ValueError, 'standalone encrypted-local'):
                        install.prepare(None, None, None, None, None, mode, trial, None, **flags)

    def test_verified_cab_is_the_only_feature_input(self):
        expected = hashlib.sha256(b'cab').hexdigest()
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(install, 'IME_BYTES', 3), \
                mock.patch.object(install, 'IME_DIGEST', expected):
            root = Path(tmp)
            job = root/'job'
            job.mkdir()
            name = 'LanguagesAndOptionalFeatures/' + install.IME_CAB
            source = root/name
            source.parent.mkdir()
            source.write_bytes(b'bad')
            files = {}
            with self.assertRaises(ValueError):
                install.add_ime_cab(job, files, root)
            source.write_bytes(b'cab')
            source.with_name('other.cab').write_bytes(b'cab')
            install.add_ime_cab(job, files, root)
            self.assertEqual(files, {name: expected})
            self.assertEqual(list((job/name).parent.iterdir()), [job/name])
            self.assertEqual((job/name).read_bytes(), b'cab')

    def test_failure_retains_the_original_report_through_shutdown(self):
        for trial in install.PRODUCT_UI:
            with self.subTest(trial=trial), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                payload = json.dumps({'status': 'error'}).encode()
                inputs = dict(trial=trial)
                stats = dict(desktop={})
                with mock.patch.object(install, 'validate_result', side_effect=ValueError('bad evidence')):
                    install.save_result(root, inputs, stats, base64.b64encode(payload))
                self.assertEqual((root/'native-com1-result.json').read_bytes(), payload)
                self.assertEqual(stats['nativeDesktopSha256'], hashlib.sha256(payload).hexdigest())
                with self.assertRaisesRegex(RuntimeError, 'bad evidence'):
                    install.require_combined_checks(inputs, stats)

    def test_positive_check_needs_a_verified_result(self):
        for trial in install.PRODUCT_UI:
            inputs = dict(trial=trial)
            with self.assertRaisesRegex(RuntimeError, 'Missing the native desktop observation'):
                install.require_combined_checks(inputs, {})
            install.require_combined_checks(inputs, dict(productObserverAccepted=True))
