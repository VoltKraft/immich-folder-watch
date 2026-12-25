"""Reject mixed WiX evidence, copied binaries and substituted installer actions."""
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import wix_license as check


class WixEvidence(unittest.TestCase):
    def setUp(self):
        image = check.sha(b'installer')
        guard = check.sha(b'guard')
        source = check.sha(b'Rust')
        files = {str(n): check.sha(bytes([n])) for n in range(11)}
        resource = check.sha(b'messages')
        self.receipt = dict(architecture='x64', revision=check.REVISION, sdkSha256=check.build.WIX,
                            sha256=image, repeatedSha256=image, files=files,
                            eventMessages=dict(name='Messages.dll', sha256=resource),
                            processGuard=dict(architecture='x64', revision=check.REVISION,
                                              sha256=guard, repeatedSha256=guard, sourceSha256=source))
        installed = {name: dict(sha256=digest) for name, digest in files.items()}
        installed['Messages.dll'] = dict(sha256=resource)
        self.manifest = dict(revision=check.REVISION, installed=installed, msiSha256=image,
                             installerAction=dict(sha256=guard, sourceSha256=source,
                                                  stream=check.GUARD_STREAM, sourceCommit=check.REVISION))

    def verify(self, digests=None):
        return check.check_installation('x64', self.receipt, self.manifest, check.sha(b'installer'), digests)

    def test_receipt_check_without_sdk_and_with_disjoint_sdk(self):
        self.assertEqual(self.verify()['installedFiles'], 12)
        self.assertEqual(self.verify({check.sha(b'compiler')}), self.verify())

    def test_identity_before_parsing(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'different.zip'
            path.write_bytes(b'unknown')
            with self.assertRaisesRegex(ValueError, 'archive SHA-256'):
                check.original(path, check.build.WIX)

    def test_mixed_receipts(self):
        for key in ('architecture', 'revision', 'sdkSha256', 'repeatedSha256'):
            with self.subTest(key=key), patch.dict(self.receipt, {key: 'different'}):
                with self.assertRaisesRegex(ValueError, 'Different build|Different MSI'):
                    self.verify()

    def test_sdk_bytes_in_renamed_file_or_action(self):
        for row in (self.manifest['installed']['1'], self.manifest['installerAction']):
            with self.assertRaisesRegex(ValueError, 'SDK file'):
                self.verify({row['sha256']})

    def test_different_action_or_payload(self):
        with patch.dict(self.manifest['installerAction'], stream='Binary.Wix4UtilCA_X64'):
            with self.assertRaisesRegex(ValueError, 'installer action'):
                self.verify()
        self.manifest['installed']['0']['sha256'] = 'other'
        with self.assertRaisesRegex(ValueError, 'installed file'):
            self.verify()

    def test_derived_terms_and_copied_files(self):
        metadata = f"""<package><metadata>
          <id>WixToolset.Sdk</id><version>6.0.2</version>
          <requireLicenseAcceptance>true</requireLicenseAcceptance>
          <license type="file">OSMFEULA.txt</license>
          <repository url="{check.WIX_REPO}" commit="{check.WIX_REVISION}" />
        </metadata></package>""".encode()
        contents = BytesIO()
        inputs = {'OSMFEULA.txt': b'terms\n'}
        with ZipFile(contents, 'w') as package:
            package.writestr('WixToolset.Sdk.nuspec', metadata)
            package.writestr('OSMFEULA.txt', b'terms\r\n')
            for arch in check.ARCHES:
                prefix = f'tools/net472/{arch}/'
                package.writestr(prefix + 'wix.exe', arch.encode())
                for name, path in check.copied_inputs(arch).items():
                    inputs[path] = path.encode()
                    package.writestr(prefix + name, inputs[path])
        with ZipFile(contents) as package, patch.multiple(check, NUSPEC=check.sha(metadata),
                                                         AGREEMENT=check.sha(b'terms\r\n')):
            tools, _ = check.verify_package(package, inputs)
            self.assertEqual(tools['arm64']['wixExeSha256'], check.sha(b'arm64'))
            with patch.dict(inputs, {'OSMFEULA.txt': b'different'}):
                with self.assertRaisesRegex(ValueError, 'agreement'):
                    check.verify_package(package, inputs)
            inputs['src/wix/wixnative/ARM64/mergemod.dll'] = b'different'
            with self.assertRaisesRegex(ValueError, 'Different SDK copy'):
                check.verify_package(package, inputs)
