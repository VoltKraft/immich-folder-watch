"""Check the host's acceptance of the optional inventory COM1 packet."""
import base64
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import install


class InventoryComparison(unittest.TestCase):
    def setUp(self):
        private = tempfile.TemporaryDirectory()
        self.addCleanup(private.cleanup)
        self.output = Path(private.name)
        control = dict(revision='previous', workerSha256='older-worker', nonce='one-job')
        self.inputs = dict(syncInventoryControl=control, revision='current',
                           files={'app/immich-folder-watch-worker.exe': 'new-worker'})
        boundary = dict(controlEntries=100000, initialEntries=100001, controlScan=dict(uploaded=1, failed=0),
                        tempRemoved=True)
        refused = dict(failed=1, errors=['directory enumeration limit reached'], uploaded=0)
        old = dict(boundary, previous=True, sourceRevision='previous', workerSha256='older-worker', firstScan=refused)
        current = dict(boundary, previous=False, sourceRevision='current', workerSha256='new-worker',
                       firstScan=dict(uploaded=1, failed=0), download=dict(downloaded=1, failed=0),
                       incomplete=dict(failed=1), deletes=[], originals=['remote-id'],
                       reopened=dict(uploaded=0, downloaded=0, failed=0, unchanged=2),
                       mappings=[['local.jpg','local-id',0,0],['remote.jpg','remote-id',1,0]],
                       localFileIds=[10,20], clock='sample clock',
                       localDeletion=dict(actualEntriesAtRefusal=100002, remainingEntries=99999,
                                          refused=refused, recovered=dict(failed=0), trash=['local-id']))
        self.packet = dict(nonce=control['nonce'], guidedSha256='a'*64, runs=dict(previous=old, current=current))

    def accept(self, packet):
        stats = {}
        raw = json.dumps(packet).encode()
        install.save_inventory_results(self.output, self.inputs, stats, base64.b64encode(raw))
        self.assertEqual((self.output/'native-com1-inventory.json').read_bytes(), raw)
        self.assertEqual(stats['inventoryGuidedSha256'], packet['guidedSha256'])

    def test_ordered_worker_controls(self):
        self.accept(self.packet)
        self.assertTrue((self.output/'large-sync-inventory-current.json').is_file())

    def test_requires_the_same_desktop_result(self):
        body = b'{"msi": {}}'
        inputs = dict(self.inputs, trial='guided-repeat')
        stats = dict(desktop={}, shippingReceipts={})
        with patch.object(install, 'validate_result'):
            with self.assertRaises(RuntimeError):
                install.save_result(self.output, inputs, stats, base64.b64encode(body))
            self.assertNotIn('uiResultAccepted', stats)
            stats['inventoryGuidedSha256'] = hashlib.sha256(body).hexdigest()
            install.save_result(self.output, inputs, stats, base64.b64encode(body))
        self.assertTrue(stats['inventoryComparisonAccepted'])

    def test_refuses_a_mismatched_comparison(self):
        for path, replacement in (
                (('nonce',), 'different-job'),
                (('runs',), dict(reversed(self.packet['runs'].items()))),
                (('runs','previous','workerSha256'), 'different-worker'),
                (('runs','previous','firstScan','failed'), 0),
                (('runs','current','tempRemoved'), False),
                (('runs','current','reopened','uploaded'), 1),
                (('runs','current','localDeletion','trash'), ['remote-id'])):
            with self.subTest(path=path):
                packet = copy.deepcopy(self.packet)
                item = packet
                for key in path[:-1]:
                    item = item[key]
                item[path[-1]] = replacement
                with self.assertRaises(ValueError):
                    self.accept(packet)
                self.assertFalse((self.output/'native-com1-inventory.json').exists())

    def test_paired_membership_requires_the_original_guided_report(self):
        body = b'{"msi": {}}'
        inputs = dict(trial='guided-handover',membershipControl={'nonce':'one-job'})
        stats = dict(desktop={},shippingReceipts={})
        with patch.object(install,'validate_result'):
            for other in (None,hashlib.sha256(body+b' ').hexdigest()):
                stats['membershipGuidedSha256'] = other
                with self.assertRaises(RuntimeError):
                    install.save_result(self.output,inputs,stats,base64.b64encode(body))
                self.assertNotIn('uiResultAccepted',stats)
            stats['membershipGuidedSha256'] = hashlib.sha256(body).hexdigest()
            install.save_result(self.output,inputs,stats,base64.b64encode(body))
        self.assertTrue(stats['uiResultAccepted'])
        self.assertEqual((self.output/'native-com1-result.json').read_bytes(),body)


if __name__ == '__main__':
    unittest.main()
