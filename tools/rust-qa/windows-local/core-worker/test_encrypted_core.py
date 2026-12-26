"""Portable controls for the encrypted Core adapter. All guest actions are simulated."""
from contextlib import contextmanager, nullcontext
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import encrypted_core as core
import install


GIB = core.GIB
SPACE = SimpleNamespace(free=60*GIB)
ROW = dict(allocatedBytes=2*GIB, fileLength=3*GIB, freeDiskBytes=10*GIB)


class EncryptedCoreTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        install.record_installation(self.root, install.ISO_SHA, install.PYTHON_SHA, local=True)
        (self.root/'uefi.qcow2').write_bytes(b'firmware')

    def test_explicit_mode_keeps_the_same_core_guest(self):
        original = install.arguments('install.iso')
        self.assertIn('if=none,id=core,format=qcow2,discard=unmap,detect-zeroes=unmap,file=core.qcow2', original)
        args = install.arguments('install.iso', SimpleNamespace(qemu_args=['-object', 'secret,id=test'], drive='test'))
        core.SLOT['validate'](args)
        for option, value in [('-name', 'ifw-core-worker'), ('-machine', 'q35,accel=kvm'),
                              ('-m', '2048M'), ('-nic', 'none'), ('-smp', '2'), ('-pidfile', 'qemu.pid')]:
            self.assertEqual(args[args.index(option)+1], value)
        self.assertNotIn('-daemonize', args)
        self.assertIn('if=none,id=core,discard=unmap,detect-zeroes=unmap,test', args)
        self.assertEqual(json.loads((self.root/'installation.json').read_bytes())['storage'], 'encrypted-local')

    def test_reserves(self):
        limit = dict(availableHostBytes=int(8.05*GIB), freeTmpfsBytes=int(3.95*GIB), freeDiskBytes=51*GIB)
        core.check_headroom(limit)
        for key in limit:
            with self.subTest(key), self.assertRaises(RuntimeError):
                core.check_headroom({**limit, key:limit[key]-1})
        core.check_sample(dict(allocatedBytes=int(9.5*GIB), fileLength=11*GIB, freeDiskBytes=8*GIB))
        for key, n in [('allocatedBytes', int(9.5*GIB)+1), ('fileLength', 11*GIB+1), ('freeDiskBytes', 8*GIB-1)]:
            with self.subTest(key), self.assertRaises(RuntimeError):
                core.check_sample({**ROW, key:n})

    def test_runtime_checks_keep_host_reserves(self):
        (self.root/'qemu.pid').touch()
        disk = Mock()
        disk.sample.return_value = ROW
        for ram, space in [(int(4.25*GIB)-1, 5*GIB), (6*GIB, 3*GIB-1)]:
            with patch('install.available', return_value=ram), patch('install.shutil.disk_usage', return_value=SimpleNamespace(free=space)), \
                    self.assertRaisesRegex(RuntimeError, 'resource reserve'):
                install.supervise(self.root, Mock(), lambda: False, disk=disk)

    def test_setup_reserves_before_qmp(self):
        disk = Mock()
        disk.sample.return_value = ROW
        with patch('encrypted_core.exited', return_value=False), self.assertRaisesRegex(RuntimeError, 'resource reserve'):
            core.observe(self.root, 99, disk, Mock(), Mock(), lambda: 4*GIB, lambda: False)

    def test_only_opt_in_routes_to_the_encrypted_supervisor(self):
        runner = Mock()
        with patch('sys.argv', ['install.py', str(self.root), __file__, __file__, '--storage', 'encrypted-local']), \
                patch('install.prepare') as prepare, patch('signal.signal'), patch('install.guest_slot_path'), \
                patch('install.start') as legacy, patch('install.os.umask'), patch('install.encrypted', return_value={'run':runner}):
            install.main()
        prepare.assert_called_once_with(self.root, Path(__file__).resolve(), Path(__file__).resolve(), local=True)
        legacy.assert_not_called()
        runner.assert_called_once()

    def test_qmp_failure_stops_only_the_fork_child(self):
        disk = Mock()
        with tempfile.TemporaryFile(dir=self.root) as image:
            disk.image = image
            with patch('encrypted_core.os.fork', return_value=99), patch('encrypted_core.exited', return_value=False), \
                    patch('encrypted_core.wait', side_effect=[False, True]), patch('encrypted_core.os.kill') as kill, \
                    patch('encrypted_core.os.waitpid') as reap, self.assertRaisesRegex(RuntimeError, 'QMP'):
                with core.guest(self.root, disk, ['fake']) as pid:
                    self.assertEqual(pid, 99)
                    raise RuntimeError('QMP')
            self.assertEqual([x.args[0] for x in kill.call_args_list], [99, 99])
            reap.assert_called_once_with(99, 0)
            self.assertFalse((self.root/'encrypted-live.json').exists())

    def test_active_command_and_anonymous_disk_are_both_required(self):
        # Use our own temporary anonymous file and simulated QEMU arguments only.
        proc = Path('/proc')/str(os.getpid())
        (self.root/'qemu.pid').write_text(proc.name)
        with tempfile.TemporaryFile(dir=self.root) as image:
            image.write(b'guest')
            image.flush()
            identity = os.fstat(image.fileno())
            args = ['fake', f'if=none,id=core,file={proc}/fd/{image.fileno()},cache=none']
            guard = dict(supervisor=os.getpid(), pid=os.getpid(), imageFd=image.fileno(), device=identity.st_dev,
                         inode=identity.st_ino, commandSha256=core.command_sha(args),
                         installationSha256=core.sha(self.root/'installation.json'))
            original_read = Path.read_bytes
            original_resolve = Path.resolve
            cmdline = '\0'.join([*args, '-add-fd', 'fd=12,set=0,opaque=ifw-guest-slot']).encode()
            with patch.object(Path, 'read_bytes', lambda p: cmdline if p == proc/'cmdline' else original_read(p)), \
                    patch.object(Path, 'resolve', lambda p: self.root if p == proc/'cwd' else original_resolve(p)), \
                    patch('shutil.which', return_value=sys.executable), patch('shutil.disk_usage', return_value=SPACE):
                for change in [{}, {'inode':0}, {'commandSha256':'0'*64}]:
                    (self.root/'encrypted-live.json').write_text(json.dumps({**guard, **change}))
                    with self.subTest(change), self.assertRaises(RuntimeError) if change else nullcontext():
                        core.verify_live(self.root, proc)

    def simulate(self, *, changed=False, failure=False):
        root = self.root
        event = dict(event='SHUTDOWN', data=dict(guest=True, reason='guest-shutdown'))
        (root/'qmp.jsonl').write_text(json.dumps(event)+'\n')
        core.write(root/'shutdown-request.json', dict(windowsReceived=True))
        order = []

        @contextmanager
        def ephemeral(path, stats):
            disk = Mock()
            disk.sample.return_value = ROW.copy()
            stats.update(virtualBytes=42*GIB, reserveBytes=8*GIB, keyStorage='sealed anonymous memfd',
                         encryption='luks', initial=ROW.copy(), lastSample=ROW.copy(), image='private-path')
            try:
                yield disk
            finally:
                order.append('release')
                stats.update(keyDestroyed=True, removed=True)

        def inspect(disk, counters):
            order.append('inspect')
            return dict(encryptedSha256='a'*64, firmwareSha256=core.sha(root/'uefi.qcow2'),
                        bytes=ROW['fileLength'], inode=2, backing=False, healthy=True)

        fake = dict(encrypted_disk=ephemeral, _inspect=inspect, storage_counters=Mock(side_effect=[{}, {'changed':1} if changed else {}]))
        output = SimpleNamespace(returncode=0, stdout='No errors were found on the image.\n', stderr='')
        with patch.dict(core.STORAGE, fake), patch('shutil.disk_usage', return_value=SPACE), \
                patch('encrypted_core.guest', return_value=nullcontext(99)), patch('subprocess.run', return_value=output), \
                patch('encrypted_core.observe', side_effect=RuntimeError('QMP') if failure else None):
            core.run(root, 'test', Mock(), Mock(), Mock(), lambda: 10*GIB, lambda: False)
        self.assertEqual(order, ['inspect', 'release'])
        return core.verify_closed(root)

    def test_storage_and_readback(self):
        data = self.simulate()
        self.assertNotIn('private-path', json.dumps(data))
        for change in [dict(keyDestroyed=False), dict(removed=False), dict(countersBefore='f'*64),
                       dict(integrity={**data['integrity'], 'backing':True}), dict(virtualBytes=1),
                       dict(imageCheck=dict(code=1, output='No errors')), dict(encryption='none')]:
            with self.subTest(change), self.assertRaises(ValueError):
                core.verify_receipt({**data, **change})
        (self.root/'uefi.qcow2').write_bytes(b'changed')
        with self.assertRaisesRegex(RuntimeError, 'firmware'):
            core.verify_closed(self.root)

    def test_failed_install_keeps_separate_release_evidence(self):
        with self.assertRaisesRegex(RuntimeError, 'QMP'):
            self.simulate(failure=True)
        self.assertFalse(core.verify_closed(self.root, allow_failed=True)['completed'])
        with self.assertRaises(ValueError):
            core.verify_closed(self.root)

    def test_changed_device_counters_block_completion(self):
        with self.assertRaisesRegex(RuntimeError, 'consistency'):
            self.simulate(changed=True)
        with self.assertRaises(ValueError):
            core.verify_closed(self.root)


if __name__ == '__main__':
    unittest.main()
