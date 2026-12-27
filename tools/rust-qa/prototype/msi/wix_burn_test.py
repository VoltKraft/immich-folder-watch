"""Portable controls for the compile-only WiX Burn probe."""
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import wix_burn as burn


def image(arch):
    pe = bytearray(1536)
    size = 224 if arch == 'x86' else 240
    pe[:2] = b'MZ'
    struct.pack_into('<I', pe, 60, 128)
    struct.pack_into('<4sHH12xHH', pe, 128, b'PE\0\0', burn.MACHINES[arch], 1, size, 2)
    struct.pack_into('<H', pe, 152, 0x10b if arch == 'x86' else 0x20b)
    struct.pack_into('<H', pe, 220, 2)
    struct.pack_into('<8s8xII', pe, 152 + size, b'.wixburn', 512, 512)
    struct.pack_into('<II32xI', pe, 512, 0x00f14300, 2, 1)
    return pe + b'WixToolset.Burn' + burn.VERSION.encode('utf-16le')


def project(name, files):
    xml = ''.join(f'<ClCompile Include="{p}"/>' for p in files)
    return {f'{name}/{name}.vcxproj': f'<Project><ItemGroup>{xml}</ItemGroup></Project>'.encode(),
            **{f'{name}/{p}': b'' for p in files}}


class BurnTests(unittest.TestCase):
    def test_require_the_original_source_tar(self):
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / 'source.tar.gz'
            source.write_bytes(b'unknown')
            with self.assertRaisesRegex(ValueError, 'source archive'):
                burn.sources(source)

    def test_project_list_covers_all_translation_units(self):
        selected = project('stub', ['stub.cpp', 'precomp.cpp', 'StubSection.cpp'])
        self.assertIn('StubSection.cpp', burn.inputs(selected, 'stub'))
        del selected['stub/StubSection.cpp']
        with self.assertRaisesRegex(ValueError, 'compilation units'):
            burn.inputs(selected, 'stub')

    def test_verify_native_empty_stub_and_reject_wrong_target_or_resources(self):
        for arch in burn.MACHINES:
            with self.subTest(arch=arch):
                pe = image(arch)
                burn.inspect(pe, arch)
                for offset in (132, 220, 512, 516, 552, 556, 1536, -2):
                    damaged = pe.copy()
                    damaged[offset] ^= 1
                    with self.assertRaises(ValueError):
                        burn.inspect(damaged, arch)
                with self.assertRaisesRegex(ValueError, 'architecture'):
                    burn.inspect(pe, 'x64' if arch != 'x64' else 'x86')

    def test_compile_only_with_sdk_host_tools_and_private_dutil(self):
        selected = project('stub', ['stub.cpp', 'precomp.cpp', 'StubSection.cpp'])
        selected.update(project('engine', [f'f{i}.cpp' for i in range(42)]))
        for arch in burn.MACHINES:
            with self.subTest(arch=arch), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                sdk = root / 'bin/10.0/x64'
                sdk.mkdir(parents=True)
                paths = {tool: root / (tool + '.exe') for tool in ('cl', 'lib', 'link')}
                for path in [*paths.values(), sdk / 'mc.exe', sdk / 'rc.exe']:
                    path.touch()
                (root / 'dutil/inc').mkdir(parents=True)
                (root / 'dutil/dutil.lib').touch()
                env = dict(WINDOWSSDKDIR=work, WINDOWSSDKVERSION='10.0\\', VSCMD_ARG_HOST_ARCH='x64',
                           VSCMD_ARG_TGT_ARCH=arch, CL='/unexpected', _LINK_='/unexpected')
                commands = []

                def run(command, *, cwd, env, check, stdout, stderr, timeout):
                    self.assertTrue(check and timeout and stdout is stderr is burn.sys.stderr)
                    self.assertNotIn('CL', env)
                    self.assertNotIn('_LINK_', env)
                    commands.append(command)
                    if command[0] == paths['link']:
                        (cwd / 'burn.exe').write_bytes(image(arch))

                with patch.object(burn, 'sources', return_value=selected), patch.object(burn.subprocess, 'run', run):
                    path = burn.build(None, arch, paths, env, root)
                self.assertEqual(path.read_bytes(), image(arch))
                self.assertEqual([cmd[0].stem for cmd in commands], ['mc', 'rc', 'rc', 'cl', 'lib', 'cl', 'link'])
                self.assertEqual('/Gz' in commands[3], arch == 'x86')
                self.assertIn('/Gw-', commands[5])
                self.assertIn('StubSection.cpp', commands[5])
                self.assertIn('/MACHINE:' + arch, commands[-1])
                self.assertIn(r'..\..\dutil\dutil.lib', commands[-1])
                self.assertIn(r'..\engine\engine.res', commands[-1])
                self.assertIn('stub.res', commands[-1])
