from pathlib import Path
import json
import struct
import tempfile
import unittest
from unittest.mock import patch

import windows_codegen


class ReleaseImageTests(unittest.TestCase):
    def setUp(self):
        image = bytearray(512)
        image[:2] = b'MZ'
        struct.pack_into('<I', image, 60, 128)
        struct.pack_into('<4sHHI', image, 128, b'PE\0\0', 0x8664, 1, 0)
        struct.pack_into('<H', image, 152, 0x20b)
        self.image = image

    def test_build_clock_and_debug_records_are_rejected(self):
        self.assertEqual(windows_codegen.inspect_pe(self.image), {'coffTimestamp': 0, 'debugDirectoryBytes': 0})
        struct.pack_into('<I', self.image, 136, 1796655009)
        with self.assertRaisesRegex(ValueError, 'timestamp'):
            windows_codegen.inspect_pe(self.image)
        struct.pack_into('<I', self.image, 136, 0)
        struct.pack_into('<II', self.image, 152 + 112 + 6*8, 4096, 28)
        with self.assertRaisesRegex(ValueError, 'debug directory'):
            windows_codegen.inspect_pe(self.image)

    def test_each_architecture_requires_its_own_pe_machine_and_linker(self):
        target = windows_codegen.ARM_TARGET
        with self.assertRaisesRegex(ValueError, 'arm64'):
            windows_codegen.inspect_pe(self.image, target)
        struct.pack_into('<H', self.image, 132, 0xaa64)
        windows_codegen.inspect_pe(self.image, target)
        with self.assertRaisesRegex(ValueError, 'x64'):
            windows_codegen.inspect_pe(self.image)
        pin = json.loads((windows_codegen.ROOT/'rust/toolchain-inputs.json').read_bytes())
        version = f'host: {target}\ncommit-hash: {pin["commit"]}\n'
        env = {'Path': '/compiler', 'WindowsSDKVersion': '10.0.26100.0', 'VCToolsVersion': '14.52'}
        for linker in (windows_codegen.LLD_SHA256, windows_codegen.LINKERS[target]):
            with patch('windows_codegen.shutil.which', return_value='/compiler/rustc.exe'), \
                    patch('windows_codegen.subprocess.check_output', side_effect=[version, '/toolchain']), \
                    patch('windows_codegen.sha', return_value=linker):
                if linker == windows_codegen.LLD_SHA256:
                    with self.assertRaisesRegex(ValueError, 'COFF linker'):
                        windows_codegen.release(env, target=target)
                else:
                    _, receipt, _, path = windows_codegen.release(env, target=target)
                    self.assertIn(target, path.parts)
                    self.assertEqual(receipt['rustDistributionSha256'], pin['targets'][target]['rust']['sha256'])

    def test_embedded_private_source_root_is_rejected(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/'fixture.exe'
            for encoding in ('utf-8', 'utf-16le'):
                path.write_bytes(self.image + r'C:\Users\builder\ifwp-random\winit.rs'.encode(encoding))
                with self.assertRaisesRegex(ValueError, 'private source'):
                    windows_codegen.verify_image(path, [r'c:\users\BUILDER\ifwp-random'])

    def test_gui_vendor_maps_to_the_same_source_name_in_a_different_checkout(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            for checkout, vendor in [('one', 'ifwp-123/r/registry/src/reviewed'), ('two', 'registry/src/reviewed')]:
                flags, roots, targets = windows_codegen.arguments(root/checkout, root/'target', root/vendor)
                self.assertIn('--remap-path-prefix=' + str(root/vendor) + '=/ifw/gui-vendor', flags)
                self.assertIn(str(root/vendor), roots)
                self.assertEqual(targets, ['/ifw/source', '/ifw/gui-vendor', '/ifw/cargo-target'])

    def test_windows_environment_copies_preserve_sdk_and_toolset_versions(self):
        pin = json.loads((windows_codegen.ROOT/'rust/toolchain-inputs.json').read_bytes())
        version = f'host: {windows_codegen.TARGET}\ncommit-hash: {pin["commit"]}\n'
        for sdk, vc in [('WINDOWSSDKVERSION', 'VCTOOLSVERSION'), ('WindowsSDKVersion', 'VCToolsVersion')]:
            env = {'Path': '/compiler', sdk: '10.0.26100.0\\', vc: '14.52'}
            with patch('windows_codegen.shutil.which', return_value='/compiler/rustc.exe'), \
                    patch('windows_codegen.subprocess.check_output', side_effect=[version, '/toolchain']), \
                    patch('windows_codegen.sha', return_value=windows_codegen.LLD_SHA256):
                child, receipt, _, _ = windows_codegen.release(env)
            self.assertEqual((receipt['windowsSdk'], receipt['vcToolsVersion']), ('10.0.26100.0', '14.52'))
            self.assertIn('CARGO_ENCODED_RUSTFLAGS', child)
