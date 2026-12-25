"""Exercise the private budget media and receipt boundary without starting a guest."""
import base64
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

import install


class ProductBudget(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        pair = {name: str(i)*64 for i, name in enumerate(install.PACKAGE_FILES) if name.endswith('.exe')}
        self.inputs = dict(trial='product-budget', revision='a'*40, shipping=dict(msiSha256=install.MSI_SHA),
                           files={'app/'+name: digest for name, digest in pair.items()})
        self.desktop = dict(session=2, explorer=11, fs='NTFS', label='IFWDesktop', user='ifw-ui',
                            administrator=False, preparationMediumAbsent=True, logonCleanup=True)
        self.result = dict(sourceRevision=self.inputs['revision'], sha256=pair,
                           standardUser=True, architecture='AMD64', status='within-limits')
        self.install = dict(stage='install', msiSha256=install.MSI_SHA, exitCode=0, productState=5,
                            imagePresent=True, productCode='{50554B02-DB63-4388-A959-8F0B25856F5A}',
                            wpfSha256='b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675',
                            actorSid='S-1-5-21-1-2-3-500', logSha256='2'*64, authenticode='NotSigned')
        self.stats = dict(desktop=self.desktop, shippingReceipts={'install': self.install},
                          budgetInstalledBeforeLogin=True, budgetAttempt='1')
        self.verify = Mock()
        self.module = self.enterContext(patch.object(install.runpy, 'run_path',
                                                     return_value=dict(verify=self.verify, stage=self.stage)))

    @staticmethod
    def stage(job):
        observer = job/'product_budget/observer.py'
        observer.parent.mkdir()
        observer.write_bytes(b'synthetic observer')
        return {'product_budget/observer.py': install.bootstrap.digest(observer)}

    def prepare(self, trial, *, tamper=False):
        root = self.root
        assets = root/'tools/RustCompatibilityOracle/installed'
        assets.mkdir(parents=True)
        installer = root/'reference.msi'
        installer.write_bytes(b'synthetic MSI')
        digest = install.bootstrap.digest(installer)
        release = {'windows-x64': dict(bytes=installer.stat().st_size, sha256=digest, id=1)}
        install.write_json(assets/'release.json', dict(assets=release))
        if tamper:
            installer.write_bytes(b'synthetic MSX')
        package = root/'pair.zip'
        entries = {}
        with zipfile.ZipFile(package, 'w') as archive:
            for name in install.PACKAGE_FILES:
                body = (self.inputs['revision'] if name == 'REVISION.txt' else name).encode()
                archive.writestr('immich-folder-watch-windows-x64/'+name, body)
                entries[name] = hashlib.sha256(body).hexdigest()
        checksum = install.bootstrap.digest(package)
        receipt = root/'pair.json'
        install.write_json(receipt, dict(packageSha256=checksum, repeatSha256=checksum,
                                         revision=self.inputs['revision'], entries=entries))
        medium = root/'synthetic.bin'
        medium.write_bytes(b'synthetic fixture')
        (root/'OVMF_VARS_4M.qcow2').touch()
        media = {}

        def capture(path, label, directory):
            media[label] = {p.relative_to(directory).as_posix(): p.read_bytes() for p in directory.rglob('*') if p.is_file()}
            path.write_bytes(label.encode())

        pin = install.bootstrap.digest(medium)
        with (patch.multiple(install, REPO=root, MSI_SHA=digest, PWSH_SHA=pin, make_dvd=capture),
              patch.multiple(install.bootstrap, ISO_SHA=pin, PYTHON_SHA=pin, FIRMWARE=root),
              patch.object(install.subprocess, 'check_output', return_value='')):
            inputs = install.prepare(root, medium, medium, package, receipt, 'encrypted-local', trial, root,
                                     msi=installer, powershell=medium if trial in install.GUIDED_STAGES else None)
        return inputs, media

    def test_only_shipping_msi_and_regular_pair_are_staged_for_the_first_login(self):
        inputs, media = self.prepare('product-budget')
        self.assertEqual(media['IFWMSI304'], {'shipping.msi': b'synthetic MSI'})
        self.assertIn('install-only', media['IFWGUISEED'])
        self.assertIn('shipping_msi.ps1', media['IFWGUISEED'])
        controller = media['IFWGUISEED']['etw_controller.py']
        self.assertEqual(controller, (install.HERE/'product_budget/etw_controller.py').read_bytes())
        self.assertEqual(hashlib.sha256(controller).hexdigest(), inputs['etwControllerSha256'])
        self.assertNotIn('powershellSha256', inputs['shipping'])
        self.assertNotIn('IFWGUIWAIT', media)
        job = media['IFWGUIJOB']
        self.assertEqual(set(job), {'manifest.json', 'product_budget/observer.py',
                                    *('app/'+name for name in install.PACKAGE_FILES)})
        manifest = json.loads(job['manifest.json'])
        self.assertEqual(manifest['mode'], 'product-budget')
        self.assertEqual(manifest['etwControllerSha256'], inputs['etwControllerSha256'])
        self.assertEqual(manifest['files'], {name: hashlib.sha256(data).hexdigest()
                                            for name, data in job.items() if name != 'manifest.json'})
        self.module.assert_called_once_with(str(install.HERE/'product_budget/observer.py'))

    def test_changed_msi_is_refused_before_any_guest(self):
        with self.assertRaisesRegex(ValueError, 'Different archived release MSI'):
            self.prepare('product-budget', tamper=True)
        self.module.assert_not_called()

    def test_budget_requires_the_reference_memory_and_only_the_shipping_installer(self):
        argv = ['install.py', 'iso', 'python', 'pair', 'receipt', 'output', '--trial', 'product-budget']
        for extra, message in [([], '--msi'), (['--msi', 'reference'], '--guest-ram-mib 3072'),
                               (['--msi', 'reference', '--powershell', 'archive'], 'without --powershell')]:
            with (self.subTest(args=extra), patch.object(install.sys, 'argv', argv + extra),
                  patch.object(install.sys, 'stderr', io.StringIO()) as errors,
                  patch.object(install.subprocess, 'check_output', side_effect=AssertionError('unexpected host check'))):
                with self.assertRaises(SystemExit):
                    install.main()
                self.assertIn(message, errors.getvalue())

    def test_guided_handover_keeps_its_listener_and_deferred_observer(self):
        inputs, media = self.prepare('guided-handover')
        self.assertNotIn('install-only', media['IFWGUISEED'])
        self.assertNotIn('etw_controller.py', media['IFWGUISEED'])
        self.assertNotIn('etwControllerSha256', inputs)
        self.assertIn('powershellSha256', inputs['shipping'])
        self.assertIn('powershell.zip', inputs['files'])
        self.assertIn('IFWGUIWAIT', media)
        self.module.assert_not_called()

    def test_single_standard_user_result_is_verified(self):
        raw = json.dumps(self.result).encode()
        install.save_result(self.root, self.inputs, self.stats, base64.b64encode(raw))
        self.verify.assert_called_once_with(self.inputs, self.desktop, self.result)
        self.assertIs(self.stats['uiResultAccepted'], True)
        install.require_combined_checks(self.inputs, self.stats)

    def test_wrong_installation_or_retried_profile_cannot_pass(self):
        for change in (dict(budgetInstalledBeforeLogin=False), dict(budgetAttempt='2'), dict(retryInputs={'2': {}}),
                       dict(shippingReceipts={}), dict(shippingReceipts=dict(install=self.install, remove={})),
                       *(dict(shippingReceipts=dict(install=dict(self.install, **fields))) for fields in
                         [dict(msiSha256='0'*64), dict(wpfSha256='0'*64), dict(exitCode=1), dict(productState=-1),
                          dict(actorSid='S-1-5-18'), dict(productCode='other'), dict(authenticode='Valid')])):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                install.check_budget_install(self.inputs, dict(self.stats, **change))
        with self.assertRaisesRegex(RuntimeError, 'Missing the native'):
            install.require_combined_checks(self.inputs, {})

    def test_rejected_reports_survive_until_normal_shutdown(self):
        for status in ('partial', 'over-budget'):
            with self.subTest(status=status):
                self.verify.side_effect = ValueError(status)
                raw = json.dumps(dict(self.result, status=status), indent=2).encode()
                stats = dict(self.stats)
                install.save_result(self.root, self.inputs, stats, base64.b64encode(raw))
                self.assertEqual((self.root/'native-com1-result.json').read_bytes(), raw)
                self.assertEqual(stats['nativeDesktopSha256'], hashlib.sha256(raw).hexdigest())
                self.assertIs(stats['uiResultAccepted'], False)
                with self.assertRaisesRegex(RuntimeError, status):
                    install.require_combined_checks(self.inputs, stats)

    def test_only_the_budget_result_can_exceed_the_ordinary_serial_limit(self):
        serial = self.root/'serial.log'
        serial.write_bytes(b' ' * install.MIB)
        self.assertEqual(list(install.serial_records(self.root)), [])
        serial.write_bytes(b' ' * (install.MIB + 1))
        for mode in ('product-budget', 'guided-repeat'):
            with self.assertRaisesRegex(RuntimeError, 'serial output length'):
                list(install.serial_records(self.root, mode))
        prefix = b'IFW-DESKTOP RESULT '
        serial.write_bytes(prefix + b'A' * (3 * install.MIB - len(prefix)))
        # A partial line remains unread until the terminating newline arrives.
        self.assertEqual(list(install.serial_records(self.root, 'product-budget')), [])
        with self.assertRaisesRegex(RuntimeError, 'serial output length'):
            list(install.serial_records(self.root, 'guided-repeat'))
        with serial.open('ab') as stream:
            stream.write(b'\n')
        with self.assertRaisesRegex(RuntimeError, 'serial output length'):
            list(install.serial_records(self.root, 'product-budget'))

    def test_native_report_boundary_still_runs_host_verification(self):
        raw = json.dumps(self.result).encode().ljust(2 * install.MIB)
        serial = self.root/'serial.log'
        serial.write_bytes(b'IFW-DESKTOP RESULT ' + base64.b64encode(raw) + b'\r\n')
        (phase, details), = install.serial_records(self.root, 'product-budget')
        self.assertEqual(phase, b'RESULT')
        install.save_result(self.root, self.inputs, self.stats, details)
        self.verify.assert_called_once_with(self.inputs, self.desktop, self.result)
        self.assertEqual((self.root/'native-com1-result.json').read_bytes(), raw)
        with self.assertRaisesRegex(ValueError, 'result length'):
            install.save_result(self.root, self.inputs, self.stats, base64.b64encode(raw + b' '))
        self.verify.assert_called_once()


if __name__ == '__main__':
    unittest.main()
