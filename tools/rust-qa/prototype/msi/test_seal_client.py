"""Portable checks of the private client receipt and the two independent bindings."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from zipfile import ZipFile


SPEC = importlib.util.spec_from_file_location('seal_client', Path(__file__).with_name('seal_client.py'))
SEAL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SEAL)


class ClientBinding(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.source = Path(area.name)
        self.output = self.source/'candidate'
        self.client = self.source/SEAL.CLIENT
        self.client.write_bytes(b'unbound fixture')
        (self.source/'installed-profile').write_text(SEAL.TRIAL_REVISION+'\n')
        (self.source/'successor.msi').write_bytes(b'private fixture')
        installer = SEAL.sha(self.source/'successor.msi')
        worker = 'immich-folder-watch-worker.exe'
        files = {}
        with ZipFile(self.source/'new.zip', 'w') as archive:
            for name in (worker, *map(str, range(10))):
                archive.writestr('immich-folder-watch-windows-x64/'+name, name.encode())
                files[name] = hashlib.sha256(name.encode()).hexdigest()
        digest = SEAL.sha(self.source/'new.zip')
        self.enterContext(patch.object(SEAL, 'TRIAL_PACKAGE', digest))
        self.compiler = dict(revision=SEAL.TRIAL_REVISION, format='ifw-upgrade-gnullvm-v1',
                             name=SEAL.CLIENT, target='x86_64-pc-windows-gnullvm',
                             packageSha256=digest, sha256=SEAL.sha(self.client),
                             replaySha256=SEAL.sha(self.client), workerSha256=files[worker])
        self.receipt = self.source/'client-build.json'
        self.facts = dict(revision=SEAL.TRIAL_REVISION, files=files, archiveSha256=digest,
                          sha256=installer, repeatedSha256=installer, clientSha256=SEAL.sha(self.client))
        self.save_inputs()

    def save_inputs(self):
        self.receipt.write_text(json.dumps(self.compiler))
        self.facts['compilerReceiptSha256'] = SEAL.sha(self.receipt)
        (self.source/'linux.json').write_text(json.dumps(self.facts))

    def mock_windows(self, *, change_second=False):
        # Exercise the actual copy, receipt validation and readback order without loading any PE.
        api = MagicMock()
        api.BeginUpdateResourceW.side_effect = lambda name, discard: Path(name)
        def append(path, kind, key, language, data, size):
            self.assertEqual((kind, key, language, size), (10, 24001, 0, 32))
            self.assertEqual(bytes(data).hex(), self.facts['sha256'])
            with path.open('ab') as stream:
                stream.write(bytes(data))
                if change_second and api.UpdateResourceW.call_count == 2:
                    stream.write(b'changed')
            return True
        api.UpdateResourceW.side_effect = append
        self.enterContext(patch.object(SEAL, 'resource_api', return_value=api))
        self.enterContext(patch.object(SEAL, 'require_unsigned_x64'))
        self.enterContext(patch.object(SEAL, 'package_digest', side_effect=[
            None, bytes.fromhex(self.facts['sha256'])] * 2))
        return api

    def test_receipt_describes_both_copies_and_original(self):
        api = self.mock_windows()
        SEAL.bind_successor(self.source, self.output)
        self.assertEqual(api.UpdateResourceW.call_count, 2)
        self.assertEqual(self.client.read_bytes(), b'unbound fixture')
        self.assertEqual(SEAL.sha(self.output/'prototype.msi'), self.facts['sha256'])
        result = json.loads((self.output/'build.json').read_bytes())
        bound = result.pop('client')
        self.assertEqual(result, self.facts)
        self.assertEqual(bound['repeatedSha256'], SEAL.sha(self.output/SEAL.CLIENT))
        self.assertEqual(bound['sealedSha256'], bound['repeatedSha256'])
        self.assertEqual(bound['unsealedSha256'], self.facts['clientSha256'])
        self.assertEqual(bound['embeddedMsiSha256'], self.facts['sha256'])

    def test_changed_second_copy_has_no_receipt(self):
        self.mock_windows(change_second=True)
        with self.assertRaisesRegex(ValueError, 'different clients'):
            SEAL.bind_successor(self.source, self.output)
        self.assertFalse((self.output/'build.json').exists())

    def test_compiler_modes_and_replay_stay_separate(self):
        with patch.object(SEAL, 'resource_api', side_effect=AssertionError):
            for target, replay, linux in [('gnullvm', True, False), ('msvc', True, True),
                                          ('gnullvm', False, True)]:
                with self.subTest(target=target, replay=replay, linux=linux), self.assertRaises(ValueError):
                    self.compiler.update(target='x86_64-pc-windows-'+target,
                                         replaySha256=self.compiler['sha256'] if replay else '0'*64)
                    self.save_inputs()
                    SEAL.seal_client(self.client, self.receipt, self.output,
                                     self.facts['sha256'], linux_trial=linux)

    def test_mismatched_inputs_fail_before_binding(self):
        for name in ('installed-profile', 'client-build.json', 'new.zip', 'successor.msi', SEAL.CLIENT):
            with self.subTest(name=name), self.assertRaises(ValueError):
                path = self.source/name
                original = path.read_bytes()
                try:
                    path.write_bytes(original+b'X')
                    SEAL.bind_successor(self.source, self.output)
                finally:
                    path.write_bytes(original)
        self.facts['files']['0'] = '0'*64
        self.save_inputs()
        with self.assertRaisesRegex(ValueError, 'successor files'):
            SEAL.bind_successor(self.source, self.output)
        self.assertFalse(self.output.exists())


if __name__ == '__main__':
    unittest.main()
