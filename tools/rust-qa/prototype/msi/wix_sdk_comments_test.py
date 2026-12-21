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
        self.original = b'int value; // example\r\n'
        self.edited = b'int value;\r\n'
        spec = ('example.h', 1, 1, 1, trial.sha(self.original), trial.sha(self.edited))
        self.enterContext(patch.dict(trial.headers.RANGES, dict.fromkeys(trial.headers.RANGES, spec)))
        self.runner = trial.Compilers(self.original)
        self.enterContext(patch.object(trial.mask, 'EDITED', trial.sha(self.edited)))
        self.subset = self.root / 'subset.tar.gz'
        self.subset.write_bytes(b'inputs')
        self.pin = trial.sha(b'inputs')
        self.calls = []
        self.enterContext(patch.object(trial.subprocess, 'run', self.compile))
        self.native = ['cl.exe', '/c', '/Brepro', 'other.cpp', trial.CPP]
        self.assembly = self.root / trial.ASSEMBLY
        self.managed = ['dotnet.exe', 'csc.dll', '@build.rsp']
        self.rsp = self.root / 'build.rsp'
        self.rsp.write_text(f'"-out:{self.assembly}"\n"{trial.CS}"\n', encoding='utf-8')
        for source, _ in set(trial.managed_inputs().values()):
            trial.sdk.put(self.root / source, self.edited)
        self.expected = {'assemblies': {n: {'sha256': trial.sha(b'assembly')} for n in trial.managed_inputs()}}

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
        trial.sdk.put(path / trial.CPP, self.edited)
        return path

    def test_fresh_compilations_and_complete_receipt(self):
        def fake(*args):
            self.assertEqual(trial.sdk.WIX_SOURCE, self.pin)
            for name, (source, _) in trial.managed_inputs().items():
                self.assembly = self.root / name
                self.rsp.write_text(f'"-out:{self.assembly}"\n"{source}"\n', encoding='utf-8')
                trial.sdk.subprocess.run(self.managed, cwd=self.root, check=True)
            for arch in trial.sdk.ARCHES:
                trial.sdk.native.subprocess.run(self.native, cwd=self.folder(arch), check=True)
            return {'managed': self.expected, 'sourceSha256': self.pin}

        with patch.object(trial.notices, 'build', fake), patch.object(trial.notices, 'verify', return_value={}) as verify:
            report = trial.build_prepared(self.subset, self.pin, self.original, None, None, True)
            verify.assert_called_once_with(report, True)
            self.assertEqual(self.calls, [self.original, self.edited] * 3)
            self.assertIs(trial.sdk.subprocess, trial.subprocess)
            self.assertIs(trial.sdk.native.subprocess, trial.subprocess)
            edits = report['commentTrial']
            self.assertTrue(edits['editedArchiveUsed'])
            self.assertEqual(set(edits['assemblies']), set(trial.managed_inputs()))
            self.assertEqual(trial.sdk.WIX_SOURCE, trial.selection_trial.selected.UPSTREAM)
            for key, value in [('editedArchiveUsed', False), ('assemblies', {}), ('changes', {}),
                               ('contentsSha256', trial.selection_trial.FULL), ('subsetSha256', trial.sha(b'other')),
                               ('editedTextsSha256', trial.sha(b'old')), ('sourceFiles', 1034)]:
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
        with patch.object(trial.notices, 'build', return_value={'managed': self.expected, 'sourceSha256': self.pin}), patch.object(
                trial.notices, 'verify', return_value={}), self.assertRaisesRegex(ValueError, 'targets'):
            trial.build_prepared(self.subset, self.pin, self.original, None, None, False)
        self.assertIs(trial.sdk.subprocess, trial.subprocess)
        self.assertIs(trial.sdk.native.subprocess, trial.subprocess)

    def test_wrong_archive_or_baseline_stops_before_build(self):
        with self.assertRaisesRegex(ValueError, 'baseline'):
            trial.Compilers(b'other')
        with self.assertRaisesRegex(ValueError, 'subset'):
            trial.build_prepared(self.subset, trial.sha(b'other'), self.original, None, None, False)

    def test_check_edited_input_for_each_framework(self):
        for name, (source, _) in trial.managed_inputs().items():
            (self.root / source).write_bytes(self.original)
            self.rsp.write_text(f'"-out:{self.root / name}"\n"{source}"\n', encoding='utf-8')
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Unexpected'):
                self.runner.run(self.managed, cwd=self.root, check=True)

    def test_failed_baseline_restores_edited_input(self):
        folder = self.folder('x64')
        with patch.object(trial.subprocess, 'run', side_effect=OSError), self.assertRaises(OSError):
            self.runner.run(self.native, cwd=folder, check=True)
        self.assertEqual((folder / trial.CPP).read_bytes(), self.edited)
