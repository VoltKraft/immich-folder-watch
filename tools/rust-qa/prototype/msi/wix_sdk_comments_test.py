"""Isolated compiler observations. No Windows programs or external sources."""
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import wix_sdk_comments as trial


def obj(arch, data=b'code'):
    header = struct.pack('<HH16x', trial.sdk.native.MACHINES[arch], 1)
    section = struct.pack('<8s8xII12xI', b'.text', len(data), 60, 0x20)
    return header + section + data


class CommentTrial(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.runner = trial.Compilers()
        self.original = b'int value; // example\r\n'
        self.edited = b'int value;\r\n'
        spec = ('example.h', 1, 1, 1, trial.sha(self.original), trial.sha(self.edited))
        self.enterContext(patch.dict(trial.headers.RANGES, dict.fromkeys(trial.headers.RANGES, spec)))
        self.calls = []
        self.enterContext(patch.object(trial.subprocess, 'run', self.compile))
        self.native = ['cl.exe', '/c', '/Brepro', 'other.cpp', trial.CPP]
        self.assembly = self.root / trial.ASSEMBLY
        self.managed = ['dotnet.exe', 'csc.dll', '@build.rsp']
        self.rsp = self.root / 'build.rsp'
        self.rsp.write_text(f'"-out:{self.assembly}"\n"{trial.CS}"\n', encoding='utf-8')
        trial.sdk.put(self.root / trial.CS, self.original)
        self.expected = {'assemblies': {trial.ASSEMBLY: {'sha256': trial.sha(b'assembly')}}}

    def compile(self, args, cwd, check):
        self.assertTrue(check)
        if args == self.managed:
            self.assertEqual((cwd / trial.CS).read_bytes(), self.edited)
            trial.sdk.put(self.assembly, b'assembly')
        elif args == self.native:
            self.assertFalse((cwd / 'locutil.obj').exists())
            self.calls.append((cwd / trial.CPP).read_bytes())
            trial.sdk.put(cwd / 'locutil.obj', obj(cwd.parent.name.removeprefix('native-')))
        else:
            raise AssertionError('unexpected compiler')

    def folder(self, arch):
        path = self.root / ('native-' + arch) / 'dutil'
        trial.sdk.put(path / trial.CPP, self.original)
        return path

    def test_fresh_compilations_and_complete_receipt(self):
        def fake(*args):
            trial.sdk.subprocess.run(self.managed, cwd=self.root, check=True)
            for arch in trial.sdk.ARCHES:
                trial.sdk.native.subprocess.run(self.native, cwd=self.folder(arch), check=True)
            return {'managed': self.expected}

        with patch.object(trial.notices, 'build', fake), patch.object(trial.notices, 'verify', return_value={}) as verify:
            report = trial.build(None, None, None, True)
            verify.assert_called_once_with(report, True)
            self.assertEqual(self.calls, [self.original, self.edited] * 3)
            self.assertIs(trial.sdk.subprocess, trial.subprocess)
            self.assertIs(trial.sdk.native.subprocess, trial.subprocess)
            edits = report['commentTrial']
            self.assertFalse(edits['editedArchiveUsed'])
            for key, value in [('editedArchiveUsed', True), ('assemblySha256', trial.sha(b'other')), ('changes', {})]:
                with self.subTest(key=key), patch.dict(edits, {key: value}), self.assertRaises(ValueError):
                    trial.verify(report, True)
            pairs = edits['localeObjects']
            with patch.dict(pairs, {'arm64': pairs['x64']}), self.assertRaisesRegex(ValueError, 'Repeated'):
                trial.verify(report, True)
            pairs['arm64']['edited'] = trial.sha(b'other')
            with self.assertRaisesRegex(ValueError, 'Different DUtil'):
                trial.verify(report, True)
            del pairs['arm64']
            with self.assertRaisesRegex(ValueError, 'targets'):
                trial.verify(report, True)

    def test_missing_source_and_stale_assembly(self):
        for stale in [True, False]:
            if stale:
                trial.sdk.put(self.assembly, b'old')
            else:
                self.assembly.unlink()
                self.rsp.write_text(f'"-out:{self.assembly}"\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'managed input'):
                self.runner.run(self.managed, cwd=self.root, check=True)

    def test_stale_object_and_missing_compiler_operand(self):
        folder = self.folder('x64')
        with self.assertRaisesRegex(ValueError, 'invocation'):
            self.runner.run(self.native[:-1], cwd=folder, check=True)
        trial.sdk.put(folder / 'locutil.obj', obj('x64'))
        with self.assertRaisesRegex(ValueError, 'Previous'):
            self.runner.run(self.native, cwd=folder, check=True)

    def test_changed_or_wrong_target_object(self):
        for arch, second in [('x86', obj('x64')), ('arm64', obj('arm64', b'other'))]:
            folder = self.folder(arch)
            outputs = iter([obj(arch), second])
            with patch.object(trial.subprocess, 'run', lambda *a, **kw: (folder / 'locutil.obj').write_bytes(next(outputs))):
                with self.assertRaisesRegex(ValueError, 'COFF|Different locutil'):
                    self.runner.run(self.native, cwd=folder, check=True)
            self.assertFalse(self.runner.objects)

    def test_skip_fails_and_restores_modules(self):
        with patch.object(trial.notices, 'build', return_value={'managed': self.expected}), patch.object(
                trial.notices, 'verify', return_value={}), self.assertRaisesRegex(ValueError, 'targets'):
            trial.build(None, None, None, False)
        self.assertIs(trial.sdk.subprocess, trial.subprocess)
        self.assertIs(trial.sdk.native.subprocess, trial.subprocess)
