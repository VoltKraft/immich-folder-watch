"""Check isolated batch snapshots without installing or booting an operating system."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import encrypted_disk as disks


MIB = 1024**2


def io(disk, operation, pattern):
    subprocess.run(['qemu-io', '--object', disk.secret, '--nocache', '--image-opts',
                    '-c', f'{operation} -P {pattern} 1M 4096', disk.image_opts],
                   check=True, stdout=subprocess.DEVNULL, timeout=30)


class SnapshotTests(unittest.TestCase):
    def test_existing_firmware_and_alias_are_not_overwritten(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            template = root/'template'
            template.write_bytes(b'pristine')
            child = root/'uefi.qcow2'
            with patch.object(disks, 'FIRMWARE_TEMPLATE', template):
                child.write_bytes(b'existing')
                with self.assertRaisesRegex(ValueError, 'overwrite'):
                    disks._check_destination(root)
                self.assertEqual(child.read_bytes(), b'existing')
                child.unlink()
                child.symlink_to(template)
                with self.assertRaisesRegex(ValueError, 'private UEFI'):
                    disks._check_destination(root)

    def test_external_path_rejected(self):
        with self.assertRaises(ValueError), disks.verified_snapshot('.', Path('existing.qcow2'), {}):
            self.fail('External disk input accepted.')

    def test_new_storage_error_before_freeze(self):
        with tempfile.TemporaryDirectory() as name, patch.object(disks, 'storage_counters', return_value={'new': 1}):
            with tempfile.TemporaryFile(dir=name) as f:
                disk = disks._Disk(f, -1, MIB, -1, Path(name))
                with self.assertRaisesRegex(RuntimeError, 'counters changed'), \
                        disks.verified_snapshot(name, disk, {}, counters={'new': 0}):
                    self.fail('Storage errors during provisioning ignored.')


@unittest.skipUnless(os.environ.get('IFW_ENCRYPTED_SNAPSHOT_TEST') == '1',
                     'Use the QA host with local Btrfs, qemu-img and qemu-io.')
class NativeSnapshotTests(unittest.TestCase):
    def setUp(self):
        for binary in ('qemu-img', 'qemu-io', 'dd'):
            self.assertIsNotNone(shutil.which(binary))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir='/tmp')))
        self.base = self.root/'base'
        self.base.mkdir(mode=0o700)
        self.efi = self.base/'uefi.qcow2'
        subprocess.run(['qemu-img', 'create', '-q', '-f', 'qcow2', self.efi, '2M'], check=True, timeout=30)
        template = self.root/'template'
        template.write_bytes(b'fresh firmware template')
        self.enterContext(patch.object(disks, 'FIRMWARE_TEMPLATE', template))

    def test_independent_keys_disks_firmware_and_cleanup(self):
        counters = disks.storage_counters()
        parent, snapshot = {}, {}
        with disks.encrypted_disk(self.base, parent, size=32*MIB) as disk:
            io(disk, 'write', 23)
            with disks.verified_snapshot(self.base, disk, snapshot, counters=counters) as batch:
                with self.assertRaises(ValueError), batch.clone(self.base, {}):
                    self.fail('Overwrote parent firmware.')
                for n in range(2):
                    work = self.root/f'child-{n}'
                    work.mkdir(mode=0o700)
                    firmware = work/'uefi.qcow2'
                    if n:
                        firmware.write_bytes(b'fresh firmware template')
                    receipt = {}
                    with self.assertRaises(InterruptedError), batch.clone(work, receipt) as child:
                        self.assertNotEqual(child.key_path, disk.key_path)
                        self.assertNotEqual(child.image_path, disk.image_path)
                        self.assertEqual(firmware.read_bytes(), self.efi.read_bytes())
                        self.assertNotEqual(firmware.stat().st_ino, self.efi.stat().st_ino)
                        io(child, 'read', 23)
                        io(child, 'write', 99)
                        io(child, 'read', 99)
                        firmware.write_bytes(b'changed child firmware')
                        with self.assertRaises(ValueError), batch.clone(work, {}):
                            self.fail('Concurrent clone accepted.')
                        raise InterruptedError('Simulated guest interruption')
                    self.assertTrue(receipt['removed'] and receipt['keyDestroyed'])
                    self.assertTrue(receipt['snapshot']['compared'])
                    io(disk, 'read', 23)
            self.assertTrue(snapshot['verifiedAfterBatch'])
            with self.assertRaises(ValueError), batch.clone(work, {}):
                self.fail('Clone accepted after batch teardown.')
        self.assertTrue(parent['removed'] and parent['keyDestroyed'])

    def test_changed_parent_refused_before_reuse(self):
        parent, snapshot = {}, {}
        with disks.encrypted_disk(self.base, parent, size=32*MIB) as disk:
            with self.assertRaisesRegex(RuntimeError, 'baseline disk'), \
                    disks.verified_snapshot(self.base, disk, snapshot) as batch:
                io(disk, 'write', 71)
                with self.assertRaisesRegex(RuntimeError, 'baseline disk'), batch.clone(self.root, {}):
                    self.fail('A modified baseline reached the guest.')
        self.assertFalse(snapshot['verifiedAfterBatch'])
        self.assertTrue(parent['removed'] and parent['keyDestroyed'])


if __name__ == '__main__':
    unittest.main()
