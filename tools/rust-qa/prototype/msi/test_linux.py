"""Portable controls for Linux support identities, input staging and repeated installer runs."""
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

import linux
import linux_payload as payload
import linux_support as support

REVISION = 'a' * 40


class LinuxInstaller(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_components_keep_upgrade_identity_and_match_signed_words(self):
        for arch, event, license_id in [
            ('x64', '{6F1882D0-CAD8-5D56-A7DD-FD0641674E2F}', '{7D26420F-273E-575D-864D-CD12513670B8}'),
            ('arm64', '{99DB5548-2322-51FE-A385-4378ADCD0CFE}', '{05E48251-D1E6-56AC-A02D-A079D9A88EA1}'),
        ]:
            stage = self.home / arch
            files = stage / 'files'
            files.mkdir(parents=True)
            (stage / linux.build.EVENT_DLL).write_bytes(b'event')
            for name in linux.build.FILES:
                (files / name).write_bytes((linux.ROOT / 'LICENSE').read_bytes() if name == 'LICENSE' else b'x')
            digest = payload.components(stage, arch)
            table = stage / 'files.tsv'
            self.assertEqual(digest, linux.build.digest(table))
            self.assertNotIn(b'\r', table.read_bytes())
            rows = [line.split('\t') for line in table.read_text().splitlines()]
            self.assertEqual([r[0] for r in rows], sorted(linux.build.FILES | {linux.build.EVENT_DLL}))
            self.assertEqual(len({r[1] for r in rows}), 12)
            self.assertEqual(rows[0][1], event)
            self.assertEqual(rows[1], ['LICENSE', license_id, '1167974474', '145409258', '-223013936', '-161014560'])

    def test_zip_extra_member_or_link_is_never_extracted(self):
        for name, mode in [('../input', 0o100644), ('input', 0o120777)]:
            data = BytesIO()
            info = ZipInfo(name)
            info.external_attr = mode << 16
            with ZipFile(data, 'w') as archive:
                archive.writestr(info, b'contents')
            with ZipFile(data) as archive, self.assertRaises(ValueError):
                payload.checked_zip(archive, ['input'])
        (self.home / 'link').symlink_to(self.home / 'missing')
        with self.assertRaisesRegex(ValueError, 'link'):
            payload.regular_files(self.home)

    def test_support_proof_requires_every_input_and_separates_linux_from_compatibility(self):
        files = {path: path.encode() for path in support.binaries.NATIVE}
        for arch in ['x64', 'arm64']:
            proof = support.report(arch, REVISION, files)
            self.assertFalse(proof['nativeBuilt'])
            self.assertTrue(proof['reconstructedNativeReceipts'])
            self.assertEqual(proof['experimental'], arch == 'arm64')
            self.assertEqual(proof['linuxTools'], support.rust.HOST)
            self.assertEqual(proof['compilerFiles'][support.binaries.STARTER],
                             support.rust.digest(files[support.binaries.STARTER]))
        del files[support.binaries.LAUNCH]
        with self.assertRaisesRegex(ValueError, 'helpers'):
            support.report('x64', REVISION, files)

    def test_missing_target_requires_explicit_fetch(self):
        with patch.object(support.subprocess, 'run') as command:
            with self.assertRaisesRegex(ValueError, 'fetch'):
                support.compile_helpers('arm64', REVISION, False, cache=self.home)
            command.assert_not_called()

    def test_source_reference_is_specific_to_the_private_project(self):
        facts = dict(architecture='arm64', revision=REVISION, sha256='9' * 64)
        source = dict(run=122, id=44, sha256='8' * 64)
        text = linux.directions(facts, source)
        self.assertIn(b'arm64-experimental', text)
        self.assertIn(b'/122/artifacts/44', text)
        self.assertIn(source['sha256'].encode(), text)
        self.assertNotIn(b'/actions/runs/', linux.directions(facts, None))

    def test_repeated_builds_bind_both_outputs_and_verify_without_running_the_writer(self):
        identity = dict(architecture='x64', revision=REVISION, version='0.2.7', productCode='product')
        helpers = {path: path.encode() for path in support.binaries.NATIVE}
        writer = self.home / 'ifw-msi'
        writer.write_bytes(b'writer')
        writer.chmod(0o700)
        self.enterContext(patch.object(support, 'compile_helpers', return_value=helpers))
        prepare = self.enterContext(patch.object(payload, 'prepare', return_value=({'files': {}}, helpers)))
        self.enterContext(patch.object(linux.binaries, 'git', return_value=b'license'))
        self.enterContext(patch.object(linux.linux_inventory, 'material', return_value={'doc': b'doc'}))
        reader = self.enterContext(patch('rust_readback.verify', return_value={'tables': 20}))
        outputs = iter([b'one', b'two', b'same', b'same'])
        command = self.enterContext(patch.object(linux.subprocess, 'run', side_effect=lambda args, **kw:
                                                args[-1].write_bytes(next(outputs))))
        dest = self.home / 'result'
        with self.assertRaisesRegex(ValueError, 'repeated MSI'):
            linux.build_product(identity, self.home, writer, dest, None, False)
        self.assertFalse(dest.exists())
        receipt = linux.build_product(identity, self.home, writer, dest, None, False)
        self.assertEqual(command.call_count, 4)
        self.assertEqual(reader.call_count, 4)
        self.assertEqual(prepare.call_count, 4)
        self.assertEqual(receipt['sha256'], receipt['repeatedSha256'])
        self.assertEqual(receipt['writerSha256'], support.rust.digest(b'writer'))
        self.assertEqual(receipt, linux.verify_product(identity, self.home, None, dest, None))
        self.assertEqual(command.call_count, 4)
        self.assertEqual(reader.call_count, 5)
        (dest / 'build.json').write_text(json.dumps(dict(receipt, repeatedSha256='0' * 64)))
        with self.assertRaisesRegex(ValueError, 'build.json'):
            linux.verify_product(identity, self.home, writer, dest, None)


if __name__ == '__main__':
    unittest.main()
