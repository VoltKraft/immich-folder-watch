"""Use synthetic receipts and a private test lock, without QEMU or a system image."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cleanup
import install
import verify_cleanup

GIB = 1024**3
READY = 'IFW-CORE READY S-1-5-19 10.0.26100.0\n'
JOB = 'a'*64
RUN = f'IFW-CORE START {JOB}\nIFW-CORE EXIT {JOB} 0\n'


def save(path, data):
    path.write_text(json.dumps(data) + '\n')


class EncryptedCleanup(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        scratch = tempfile.TemporaryDirectory(prefix='ifw-core-fixture-', dir='/tmp')
        self.addCleanup(area.cleanup)
        self.addCleanup(scratch.cleanup)
        self.root, self.out = root, out = Path(scratch.name), Path(area.name)/'offline'
        self.slot = out.parent/'slot'
        install.record_installation(root, install.ISO_SHA, install.PYTHON_SHA, local=True)
        (root/'uefi.qcow2').write_bytes(b'test variables')
        (root/'seed.iso').write_bytes(b'disposable fixture')
        sample = dict(fileLength=GIB, freeDiskBytes=10*GIB, allocatedBytes=GIB)
        proof = dict(healthy=True, backing=False, bytes=GIB, inode=1, encryptedSha256='b'*64,
                     firmwareSha256=install.digest(root/'uefi.qcow2'))
        self.closed = dict(format='ifw-encrypted-core-v1', completed=True, removed=True, keyDestroyed=True,
                           installationSha256=install.digest(root/'installation.json'),
                           admission=dict(availableHostBytes=10*GIB, freeTmpfsBytes=5*GIB, freeDiskBytes=60*GIB),
                           keyStorage='sealed anonymous memfd', encryption='luks', initial=sample, lastSample=sample,
                           countersBefore='c'*64, countersAfter='c'*64, virtualBytes=42*GIB, reserveBytes=8*GIB,
                           integrity=proof, imageCheck=dict(code=0, output='No errors were found on the image.'))
        save(root/'encrypted-core.json', self.closed)
        save(root/'shutdown-request.json', dict(windowsReceived=True))
        (root/'serial.log').write_text(READY+RUN)
        self.sample = dict(seconds=0, availableHostBytes=5*GIB, freeTmpfsBytes=4*GIB,
                           fileLength=GIB, freeDiskBytes=10*GIB, allocatedDiskBytes=GIB)
        save(root/'resources.jsonl', self.sample)
        self.events = [dict(event='DEVICE_TRAY_MOVED', data={
            'device': 'tests', 'id': 'test-disc', 'tray-open': opened}) for opened in (True, False)]
        self.events.append(dict(event='SHUTDOWN', data=dict(guest=True, reason='guest-shutdown')))
        (root/'qmp.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in self.events))

    def collect(self):
        with (patch('cleanup.guest_slot_path', return_value=self.slot),
              patch('sys.argv', ['cleanup.py', str(self.root), str(self.out)]),
              patch('builtins.print'), patch('cleanup.owned_pidfds', side_effect=AssertionError),
              patch('cleanup.subprocess.check_output', side_effect=['tmpfs\n', '4096\n'])):
            cleanup.main()

    def test_receipts_survive_cleanup_without_media_or_private_files(self):
        original = (self.root/'encrypted-core.json').read_bytes()
        self.collect()
        self.assertFalse(self.root.exists())
        self.assertEqual({p.name for p in self.out.iterdir()}, {*cleanup.CORE_RECEIPTS, 'cleanup.json'})
        self.assertEqual((self.out/'encrypted-core.json').read_bytes(), original)
        with patch('cleanup.guest_slot_path', side_effect=AssertionError):
            report = verify_cleanup.verify(self.out)
        self.assertEqual(report['jobs'], [JOB])
        self.assertEqual(report['resources']['minFreeDiskBytes'], 10*GIB)
        self.assertEqual(report['cleanupSha256'], install.digest(self.out/'cleanup.json'))
        for name in cleanup.CORE_RECEIPTS:
            with self.subTest(name=name):
                path = self.out/name
                original = path.read_bytes()
                path.write_bytes(original+b' ')
                with self.assertRaisesRegex(ValueError, 'Changed Core'):
                    verify_cleanup.verify(self.out)
                path.write_bytes(original)

    def test_live_or_unverified_storage_keeps_scratch_intact(self):
        for name in ('encrypted-live.json', 'core.qcow2'):
            with self.subTest(name=name):
                (self.root/name).touch()
                with self.assertRaises(RuntimeError):
                    self.collect()
                (self.root/name).unlink()
        for change in (dict(removed=False), dict(keyDestroyed=False), dict(installationSha256='d'*64),
                       dict(countersAfter='d'*64), dict(integrity=dict(self.closed['integrity'], firmwareSha256='d'*64))):
            with self.subTest(change=change):
                save(self.root/'encrypted-core.json', {**self.closed, **change})
                with self.assertRaises((ValueError, RuntimeError)):
                    self.collect()
        self.assertTrue((self.root/'seed.iso').is_file())
        self.assertFalse(self.out.exists())

    def test_failed_release_diagnostic_is_never_an_accepted_run(self):
        save(self.root/'encrypted-core.json', dict(self.closed, completed=False, imageCheck=None))
        self.collect()
        self.assertFalse(self.root.exists())
        with self.assertRaises(ValueError):
            verify_cleanup.verify(self.out)

    def test_missing_storage_marker_does_not_fall_back_to_tmpfs_cleanup(self):
        installation = self.root/'installation.json'
        row = json.loads(installation.read_bytes())
        del row['storage']
        save(installation, row)
        with self.assertRaisesRegex(RuntimeError, 'storage mode'):
            self.collect()
        self.assertTrue(self.root.is_dir())

    def test_missing_disc_events_or_guest_errors_block_acceptance(self):
        self.collect()
        receipt = self.out/'cleanup.json'
        qmp = self.out/'qmp.jsonl'
        report = json.loads(receipt.read_bytes())
        for events, message in ((self.events[1:], 'disc'), ([*self.events, dict(event='GUEST_PANICKED')], 'shutdown'),
                                ([*self.events, dict(event='BLOCK_IO_ERROR')], 'shutdown')):
            with self.subTest(events=events):
                qmp.write_text(''.join(json.dumps(e)+'\n' for e in events))
                report['evidenceSha256'][qmp.name] = install.digest(qmp)
                save(receipt, report)
                with self.assertRaisesRegex(ValueError, message):
                    verify_cleanup.verify(self.out)

    def test_invalid_resources_job_sequences_or_shutdown_cannot_qualify(self):
        for key, value in (('freeDiskBytes', 8*GIB-1), ('fileLength', 11*GIB+1),
                           ('availableHostBytes', int(4.25*GIB)-1), ('freeTmpfsBytes', 3*GIB-1),
                           ('allocatedDiskBytes', int(9.5*GIB)+1), ('seconds', -1)):
            with self.subTest(key=key):
                save(self.root/'resources.jsonl', {**self.sample, key: value})
                with self.assertRaises(ValueError):
                    verify_cleanup.resources(self.root/'resources.jsonl')
        save(self.root/'resources.jsonl', self.sample)
        for bad in (READY, READY+RUN+RUN, RUN, READY+RUN[:-2], READY+RUN[:-2]+'1\n',
                    READY.replace('S-1-5-19', 'S-1-5-18')+RUN, READY+RUN+'IFW-CORE ERROR failed\n'):
            with self.subTest(serial=bad):
                (self.root/'serial.log').write_text(bad)
                with self.assertRaises(ValueError):
                    verify_cleanup.completed_jobs(self.root/'serial.log', [f'IFW-CORE EXIT {JOB} 0'])
        (self.root/'serial.log').write_text(READY+RUN)
        save(self.root/'shutdown-request.json', dict(windowsReceived=False))
        self.collect()
        with self.assertRaisesRegex(ValueError, 'shutdown'):
            verify_cleanup.verify(self.out)
