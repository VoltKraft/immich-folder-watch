"""Exercise the native staging and separate Linux compiler receipts with synthetic inputs."""
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import build_linux as linux
from build_linux import staging_directory


class StagingDirectory(unittest.TestCase):
    name = 'ifw-prototype-build-abc012_3'

    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch('tempfile.gettempdir', return_value=str(self.base)))

    def test_exact_name_private_and_cleaned_after_failure(self):
        with self.assertRaisesRegex(RuntimeError, 'interrupted'):
            with staging_directory(self.name) as stage:
                self.assertEqual(stage, self.base / self.name)
                self.assertEqual(stage.stat().st_mode & 0o777, 0o700)
                (stage / 'output').write_bytes(b'test')
                raise RuntimeError('interrupted')
        self.assertFalse(stage.exists())

    def test_refuse_existing_and_linked_directories(self):
        with staging_directory(self.name) as stage:
            marker = stage / 'existing'
            marker.write_bytes(b'untouched')
            link = 'ifw-prototype-build-00000000'
            (self.base / link).symlink_to(stage, target_is_directory=True)
            for name in [self.name, link]:
                with self.assertRaises(FileExistsError), staging_directory(name):
                    self.fail('unexpected reuse')
                self.assertEqual(marker.read_bytes(), b'untouched')
                self.assertTrue((self.base / link).is_symlink())

    def test_require_exact_basename(self):
        for name in ['../' + self.name, '/' + self.name, self.name + '/child',
                     self.name + '\n', self.name[:-1], 'ifw-prototype-build-........']:
            with self.subTest(name=name), self.assertRaises(ValueError), staging_directory(name):
                self.fail('accepted invalid path')


class NotebookReceipt(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = self.work / 'source'
        self.qa = self.source / 'tools/rust-qa'
        self.target = self.work / 'target'
        self.target.mkdir()
        for path in ('rust/Cargo.lock', 'rust/desktop/Cargo.lock', 'tools/rust-qa/desktop-consumer/Cargo.lock',
                     'tools/rust-qa/prototype/portable_units.py'):
            file = self.source / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.touch()
        (self.qa / 'desktop-consumer/graph.py').write_text("def verify(*args): return {'root': 'job-notebook'}")
        self.marker = self.qa / 'prototype/offline/notebook_sources.py'
        self.marker.parent.mkdir()
        self.enterContext(patch.object(linux, 'stage_source', return_value='archive'))
        self.enterContext(patch.object(linux, 'checked_sources', return_value=(self.work / 'registry',
                                                                             {'workerRegistry': 'vendor'})))
        self.enterContext(patch.object(linux.subprocess, 'check_output', return_value='GLIBC_2.34'))
        self.calls = []
        self.enterContext(patch.object(linux.subprocess, 'run', side_effect=self.run_command))

    def run_command(self, command, **options):
        if command[0] == 'strip':
            Path(command[3]).write_bytes(b'synthetic ELF')
        if any('desktop-consumer/Cargo.toml' in part for part in command):
            self.calls.append(command)

    def record(self, command, target, binary, **options):
        if binary == 'job-notebook':
            self.assertTrue(any('desktop-consumer/Cargo.toml' in part for part in command))
            self.assertNotIn('IFW_BUILD_REVISION', options.get('env', {}))
            self.assertNotIn('IFW_BUILD_REVISION=revision', command)
            self.calls.append(command)
        return dict(binary=binary, target=target, units=[{'package': binary + ' v0.0.0'}])

    def receipts(self, ubuntu=False):
        args = SimpleNamespace(arch='x86_64', consumer=True, jobs=1, ubuntu=ubuntu, target_dir=self.target,
                               host_only=False, flatpak_upgrade=False)
        with patch.object(linux.portable_units, 'build', side_effect=self.record):
            package = linux.build(args, self.source, self.work, 'revision', {})
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(set(package['compilerUnits']), {'immich-folder-watch', 'immich-folder-watch-worker'})
        receipt = json.loads((self.work / 'consumer-compiler.json').read_bytes())
        self.assertEqual(receipt['dependencies'], {'root': 'job-notebook'})
        return receipt

    def test_native_consumer_has_its_own_units(self):
        self.marker.touch()
        self.assertEqual(self.receipts()['compilerUnits']['binary'], 'job-notebook')

    def test_historical_consumer_preserves_old_receipt(self):
        self.assertNotIn('compilerUnits', self.receipts())

    def test_ubuntu_reports_the_guest_consumer_compilation(self):
        self.marker.touch()
        cache = self.work / 'cache'
        origin = cache / 'gui-noble-native'
        packages = origin / 'root/var/cache/apt/compiler'
        packages.mkdir(parents=True)
        (origin / 'ubuntu-base-24.04.5-amd64.tar.gz').touch()
        hashes = {}
        for index in range(108):
            name = f'{index}.deb'
            (packages / name).touch()
            hashes[name] = hashlib.sha256(b'').hexdigest()
        digest = hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        with patch.object(linux, 'CACHE', cache), patch.object(linux.ubuntu_build, 'PACKAGES', digest), \
                patch.object(linux.ubuntu_build, 'BASE', hashlib.sha256(b'').hexdigest()), \
                patch.object(linux.ubuntu_build.os, 'symlink'):
            self.assertEqual(self.receipts(ubuntu=True)['compilerUnits']['binary'], 'job-notebook')
        self.assertEqual(self.calls[0][0], 'bwrap')


if __name__ == '__main__':
    unittest.main()
