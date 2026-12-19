"""Control the optional local C++ probe without requiring MSVC or shipping any tool."""
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import wix_native_probe as native


class NativeTests(unittest.TestCase):
    def test_require_the_pinned_archive_before_parsing(self):
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / 'source.tar.gz'
            source.write_bytes(b'changed source')
            with self.assertRaisesRegex(ValueError, 'source archive'):
                native.sources(source)

    def test_reject_incomplete_or_repeated_sources(self):
        names = [f'f{i}.cpp' for i in range(6)]
        files = {'wixnative/' + name: b'' for name in names}
        for values in (names, names[:-1], [*names[:-1], names[0]], [*names[:-1], 'missing.cpp']):
            xml = ''.join(f'<ClCompile Include="{name}" />' for name in values)
            files['wixnative/wixnative.vcxproj'] = f'<Project><ItemGroup>{xml}</ItemGroup></Project>'.encode()
            if values == names:
                self.assertEqual(native.inputs(files, 'wixnative'), names)
            else:
                with self.assertRaisesRegex(ValueError, 'Incomplete native'):
                    native.inputs(files, 'wixnative')

    def test_cross_compiler_and_arm_host(self):
        with tempfile.TemporaryDirectory() as work:
            for host in ('x64', 'arm64'):
                env = native.compiler_environment(dict(VCToolsInstallDir=work, VSCMD_ARG_HOST_ARCH=host,
                                                      VSCMD_ARG_TGT_ARCH='arm64'))
                directory = Path(work) / 'bin' / ('Host' + host) / 'arm64'
                directory.mkdir(parents=True)
                for tool in ('cl', 'lib', 'link'):
                    (directory / (tool + '.exe')).touch()
                self.assertEqual(native.tools(env, 'arm64')['cl'], directory / 'cl.exe')
                with self.assertRaisesRegex(ValueError, 'different architecture'):
                    native.tools(env, 'x64')

    def test_windows_version_keys_survive_copying_the_environment(self):
        for name in ('WindowsSDKVersion', 'WINDOWSSDKVERSION'):
            env = native.compiler_environment({name: '10.0.26100.0', 'VCTOOLSVERSION': '14.52'})
            self.assertEqual(env['WINDOWSSDKVERSION'], '10.0.26100.0')
            self.assertEqual(env['VCTOOLSVERSION'], '14.52')

    def test_require_native_cli_identity_and_target(self):
        image = bytearray(512)
        image[:2] = b'MZ'
        struct.pack_into('<I', image, 60, 128)
        struct.pack_into('<4sHH', image, 128, b'PE\0\0', 0x8664, 3)
        struct.pack_into('<H', image, 152, 0x20b)
        struct.pack_into('<H', image, 220, 3)
        image.extend('smartcab extractcab enumcab certhashes'.encode('utf-16le'))
        self.assertEqual(native.inspect(image, 'x64')['sha256'], native.sha(image))
        with self.assertRaisesRegex(ValueError, 'native PE'):
            native.inspect(image, 'arm64')
        with self.assertRaisesRegex(ValueError, 'native commands'):
            native.inspect(image[:512], 'x64')
        struct.pack_into('<II', image, 376, 4096, 72)
        with self.assertRaisesRegex(ValueError, 'native PE'):
            native.inspect(image, 'x64')

    def test_differing_builds_cannot_produce_a_receipt(self):
        with patch.object(native.sys, 'platform', 'win32'), patch.object(native, 'tools'), \
                patch.object(native, 'sources'), patch.object(native, 'build', side_effect=[{'sha256': 'a'}, {'sha256': 'b'}]):
            with self.assertRaisesRegex(ValueError, 'independent helper builds'):
                native.probe(None, 'x64')
