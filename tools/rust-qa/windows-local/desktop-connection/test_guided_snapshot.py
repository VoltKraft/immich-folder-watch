"""Check the WPF-only snapshot boundary with synthetic, host-only data."""
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import guided_snapshot as guided
import install
import snapshot_batch


def receipt():
    return dict(stage='install', exitCode=0, productState=5, imagePresent=True, msiSha256=install.MSI_SHA,
                wpfSha256=guided.HANDOVER['WPF'], productCode='{50554B02-DB63-4388-A959-8F0B25856F5A}',
                actorSid='S-1-5-21-1-2-3-500', logSha256='1'*64)


class GuidedTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.args = SimpleNamespace(output=self.root, trials=['albums', 'sync'])
        self.ship = {'discSha256': '3'*64}
        self.inputs = dict(trial='guided-repeat', albumControl={}, shipping=self.ship,
                           files={'powershell.zip': install.PWSH_SHA})
        self.stats = dict(desktop=dict(user='ifw-ui', fs='NTFS', administrator=False,
                                      preparationMediumAbsent=True, logonCleanup=True),
                          shippingReceipts={'install': receipt(), 'remove': {}, 'reinstall': {}, 'remove-again': {}})

    def test_group_before_creating_a_guest(self):
        self.assertFalse(guided.repeat_mode(['contrast', 'rollback', 'batch', 'return']))
        self.assertTrue(guided.repeat_mode(['albums', 'sync']))
        for cases in ([], ['albums', 'albums'], ['batch', 'sync'], ['first'], ['hot'], ['rdp'], ['prototype-msi']):
            with self.subTest(cases=cases), self.assertRaises(ValueError):
                guided.repeat_mode(cases)
        for mode in set(guided.MODES.values()):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                snapshot_batch.options(mode, self.root)

    def test_preflight_binds_the_selected_windows_pair(self):
        packages = guided.candidate_pair.PACKAGES
        self.args = SimpleNamespace(trials=['contrast'], checkpoint_iso=None, package=self.root/'app.zip',
                                    receipt=self.root/'windows-package.json')
        with patch.object(guided, 'release'), patch.object(guided.replay, 'package') as read:
            for revision, (archive, pair) in packages.items():
                pin = dict(revision=revision, packageSha256=archive)
                read.return_value = pin, pair
                self.assertEqual(guided.preflight(self.args), pin)
                for other, (different, _) in packages.items():
                    if other != revision:
                        read.return_value = dict(pin, packageSha256=different), pair
                        with self.subTest(revision=revision, mixed=other), self.assertRaises(ValueError):
                            guided.preflight(self.args)

    def test_fresh_msi_disc_is_never_an_observer_or_a_standard_snapshot(self):
        ordinary = ' '.join(install.optical_drives('Windows.iso', 'snapshot-base'))
        setup = ' '.join(install.optical_drives('Windows.iso', 'snapshot-base', wpf_setup=True))
        self.assertNotIn('shipping.iso', ordinary)
        self.assertIn('readonly=on,file=shipping.iso', setup)
        self.assertIn('seed.iso', setup)
        self.assertNotIn('job.iso', setup)
        for iso, mode in ((None, 'snapshot-base'), ('Windows.iso', 'guided-return')):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                install.optical_drives(iso, mode, wpf_setup=True)

    def test_native_installation_requires_the_shipping_product_and_provisioning_user(self):
        guided.check_install(receipt())
        for key, value in (('actorSid', 'S-1-5-18'), ('exitCode', 3010), ('msiSha256', '2'*64),
                           ('productState', -1), ('stage', 'reinstall'), ('wpfSha256', '4'*64), ('rdpAdapter', {})):
            with self.subTest(key=key), self.assertRaises(ValueError):
                guided.check_install(dict(receipt(), **{key: value}))

    def test_first_login_or_ambiguous_msi_before_shutdown_is_refused(self):
        setup = guided.ShippingSetup(self.args)
        for phases in ('PROVISION RELEASE-SEED SNAPSHOT', 'PROVISION MSI MSI RELEASE-SEED SNAPSHOT',
                       'PROVISION MSI RELEASE-SEED READY SNAPSHOT', 'PROVISION RELEASE-SEED MSI SNAPSHOT'):
            with self.subTest(phases=phases), self.assertRaises(ValueError):
                trace = ''.join('IFW-DESKTOP '+phase+'\n' for phase in phases.split())
                (self.root/'serial.log').write_text(trace)
                setup.confirm(self.root, {}, {})
        self.assertFalse((self.root/guided.INSTALL).exists())

    def test_wrong_seed_or_lost_receipt_is_refused(self):
        setup = guided.ShippingSetup(self.args)
        setup.dvd = self.root/'shipping.iso'
        setup.dvd.write_bytes(b'fake MSI DVD')
        self.ship['discSha256'] = guided.digest(setup.dvd)
        seed = {name: guided.digest(install.HERE/name)
                for name in ('provision.ps1', 'session.ps1', 'clear-logon.ps1', 'shipping_msi.ps1')}
        seed.update({'finish.ps1': guided.digest(install.CORE/'finish.ps1'), 'python.zip': install.bootstrap.PYTHON_SHA,
                     'repeat-import': guided.hashlib.sha256(b'').hexdigest()})
        base = dict(files=seed, wpfSetup=dict(repeat=True, shipping=self.ship))
        stats = dict(seedEjected=True, snapshotRequested=True)
        phases = ['PROVISION', 'MSI '+json.dumps(receipt()), 'RELEASE-SEED', 'SNAPSHOT']
        (self.root/'serial.log').write_text(''.join('IFW-DESKTOP '+p+'\n' for p in phases))
        with patch.object(guided, 'release', return_value={}):
            setup.confirm(self.root, base, stats)
            self.assertEqual(setup.row, receipt())
            empty = seed.pop('repeat-import')
            with self.assertRaises(ValueError):
                guided.check_setup(self.args, base, stats)
            seed['repeat-import'] = empty
            (self.root/guided.INSTALL).write_text('{}')
            with self.assertRaises(ValueError):
                guided.check_setup(self.args, base, stats)

    def test_child_must_repeat_original_msi_receipt_without_setup_media(self):
        guided.check_child('albums', self.inputs, self.stats, receipt(), self.ship)
        invalid = [dict(self.stats, seedEjected=True),
                   dict(self.stats, desktop=dict(self.stats['desktop'], administrator=True)),
                   dict(self.stats, shippingReceipts=dict(self.stats['shippingReceipts'],
                                                         install=dict(receipt(), logSha256='0'*64)))]
        for stats in invalid:
            with self.assertRaises(ValueError):
                guided.check_child('albums', self.inputs, stats, receipt(), self.ship)
        self.stats['shippingReceipts'].pop('remove-again')
        with self.assertRaises(ValueError):
            guided.check_child('albums', self.inputs, self.stats, receipt(), self.ship)

    def test_swapped_observer_or_control_is_refused(self):
        for other in (dict(self.inputs, trial='guided-return'), dict(self.inputs, contrast='fixed'),
                      dict(self.inputs, syncInventoryControl={}), dict(self.inputs, shipping={}),
                      dict(self.inputs, wpfRdpGuard=True)):
            with self.assertRaises(ValueError):
                guided.check_child('albums', other, self.stats, receipt(), self.ship)
