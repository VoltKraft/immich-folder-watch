"""Small PE and COFF fixtures for host-side checks. No executable code is run."""
from copy import deepcopy
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import process_guard as guard


def image(machine):
    data = bytearray(2048)

    def put(pos, fields, *values):
        struct.pack_into('<' + fields, data, pos, *values)

    data[:2] = b'MZ'
    put(60, 'I', 128)
    put(128, '4sHHI', b'PE\0\0', machine, 2, 0)
    put(148, 'HHH', 240, 0x2000, 0x20b)
    put(152 + 70, 'H', 0x160)
    put(152 + 108, 'IIIII', 16, 0x2000, 128, 0x2080, 60)
    put(392, '8sIIII12xI', b'.text', 512, 0x1000, 512, 512, 0x60000020)
    put(432, '8sIIII12xI', b'.rdata', 1024, 0x2000, 1024, 1024, 0x40000040)
    put(1024 + 12, '7I', 0x2040, 1, 1, 1, 0x2030, 0x2034, 0x2038)
    put(1024 + 48, 'IIH', 0x1000, 0x2060, 0)
    put(1024 + 64, '32s32s', b'process-guard.dll', b'IfwObserveProcesses')
    put(1024 + 128, '5I', 0x2100, 0, 0, 0x20c0, 0x2100)
    put(1024 + 148, '5I', 0x2130, 0, 0, 0x20e0, 0x2130)
    put(1024 + 192, '32s32s', b'KERNEL32.dll', b'msi.dll')
    for index, name in enumerate((b'CloseHandle', b'CreateToolhelp32Snapshot', b'GetLastError',
                                  b'Process32FirstW', b'Process32NextW')):
        put(1024 + 256 + 8 * index, 'Q', 0x2200 + 32 * index)
        put(1024 + 512 + 32 * index, 'H30s', index, name)
    put(1024 + 304, 'Q', (1 << 63) | 145)
    put(1024 + 768, '64s', 'IfwPrototypeOpen'.encode('utf-16le'))
    return data


def codegen(target):
    pin = json.loads((guard.ROOT / 'rust/toolchain-inputs.json').read_bytes())
    version = ['rustc 1.100.0 (0ef1bc386 2026-11-09)', 'binary: rustc', 'commit-hash: ' + pin['commit'],
               'commit-date: 2026-11-09', 'host: ' + target, 'release: ' + pin['version'], 'LLVM version: 23.1.5']
    return dict(rustc=version, rustDistributionSha256=pin['targets'][target]['rust']['sha256'],
                linker='rust-lld.exe', linkerSha256=guard.windows_codegen.LINKERS[target],
                linkerFlavor='lld-link', linkFlags=list(guard.windows_codegen.LINK_FLAGS), debugInfo=0,
                remappedSourceRoots=['/ifw/source'], windowsSdk=guard.SDK, vcToolsVersion='14.52.37025',
                coffTimestamp=0, debugDirectoryBytes=0)


class ProcessGuard(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.path = Path(area.name) / 'Binary.IfwProcessGuard'

    def receipt(self, arch='x64'):
        digest = guard.sha(self.path)
        hashes = guard.LIBRARIES[arch].copy()
        return guard.receipt_for(arch, 'a' * 40, digest, digest, codegen(guard.TARGETS[arch]), hashes)

    def test_extracted_streams_are_bound_to_the_corresponding_machine(self):
        for arch, target in guard.TARGETS.items():
            self.path.write_bytes(image(guard.windows_codegen.MACHINES[target]))
            receipt = json.loads(json.dumps(self.receipt(arch)))
            guard.verify_guard(self.path, arch, receipt)
            with self.assertRaises(ValueError):
                guard.verify_libraries(arch, {**guard.LIBRARIES[arch], 'msi.lib': 'e' * 64})
            other = 'x64' if arch == 'arm64' else 'arm64'
            with self.assertRaises(ValueError):
                guard.verify_guard(self.path, other, self.receipt(other))

    def test_rehashing_cannot_hide_entry_callbacks_other_exports_or_system_calls(self):
        for pos, byte in ((152 + 16, 1), (152 + 112 + 8 * 9, 1), (152 + 112 + 8 * 13, 1),
                          (1024 + 20, 2), (1024 + 49, 0x20), (1024 + 96, 65), (1024 + 304, 146),
                          (1024 + 514, 70), (1024 + 768, 65)):
            data = image(0x8664)
            data[pos] = byte
            self.path.write_bytes(data)
            with self.subTest(offset=pos), self.assertRaises(ValueError):
                guard.verify_guard(self.path, 'x64', self.receipt())

    def test_sources_rebuild_toolchain_and_import_receipts_are_bound(self):
        self.path.write_bytes(image(0x8664))
        for fields in [('builderSha256',), ('sourceSha256',), ('repeatedSha256',), ('sha256',),
                       ('codegen', 'linkerSha256'), ('codegen', 'rustc', 4), ('codegen', 'windowsSdk'),
                       ('sdkImportLibrarySha256', 'kernel32.lib'), ('sdkImportLibrarySha256', 'msi.lib')]:
            receipt = deepcopy(self.receipt())
            target = receipt
            for key in fields[:-1]:
                target = target[key]
            target[fields[-1]] = 'f' * 64
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                guard.verify_guard(self.path, 'x64', receipt)

    def test_named_receipt_rejects_replaced_definition_and_ordinal(self):
        for arch, target in guard.TARGETS.items():
            raw = image(guard.windows_codegen.MACHINES[target])
            struct.pack_into('<Q', raw, 1024 + 304, 0x22a0)
            struct.pack_into('<H30s', raw, 1024 + 672, 0, b'MsiSetPropertyW')
            self.path.write_bytes(raw)
            digest = guard.sha(self.path)
            compiler = codegen(target)
            del compiler['windowsSdk'], compiler['vcToolsVersion']
            receipt = guard.named_receipt(arch, 'a'*40, digest, compiler)
            with patch.dict(guard.named_imports.IMAGES[guard.BINARY], {arch: digest}):
                guard.verify_guard(self.path, arch, receipt)
                for key in ('generatedImportSha256', 'importBuilderSha256', 'sdkImportLibrarySha256', 'imports'):
                    with self.assertRaises(ValueError):
                        guard.verify_guard(self.path, arch, {**receipt, key: {}})
                self.path.write_bytes(image(guard.windows_codegen.MACHINES[target]))
                with self.assertRaisesRegex(ValueError, 'imports'):
                    guard.inspect_image(self.path, target, named=True)

    def test_only_one_correctly_typed_msi_ordinal_import_is_accepted(self):
        for machine in (0x8664, 0xaa64):
            header = b'msi.dll/'.ljust(48) + b'44        `\n'
            member = header + struct.pack('<HHHHIIHH', 0, 0xffff, 0, machine, 0, 24, 145, 0)
            member += b'MsiSetPropertyW\0msi.dll\0'
            self.path.write_bytes(b'!<arch>\n' + member)
            guard.verify_msi_library(self.path, machine)
            for bad in (member * 2, member[:-1], member.replace(b'\x91\x00', b'\x92\x00'),
                        member.replace(b'msi.dll\0', b'bad.dll\0')):
                self.path.write_bytes(b'!<arch>\n' + bad)
                with self.assertRaises(ValueError):
                    guard.verify_msi_library(self.path, machine)

    def test_differing_builds_do_not_publish_a_guard(self):
        destination = self.path.parent
        native = ({'WINDOWSSDKDIR': str(destination)}, codegen(guard.TARGETS['x64']), [], None)
        builds = []

        def build(work, *args):
            builds.append(work)
            path = work / guard.BINARY
            path.write_bytes(bytes([len(builds)]))
            return path, {}

        with patch.object(guard.windows_codegen, 'release', return_value=native), \
                patch.object(guard, 'sha', side_effect=lambda path: guard.LIBRARIES['x64'][path.name]), \
                patch.object(guard, 'verify_msi_library'), patch.object(guard, 'build_once', side_effect=build), \
                self.assertRaisesRegex(ValueError, 'Independent guard builds differ'):
            guard.compile_guard(destination, 'x64', 'a' * 40)
        self.assertEqual(len(set(builds)), 2)
        self.assertFalse((destination / guard.BINARY).exists())


if __name__ == '__main__':
    unittest.main()
