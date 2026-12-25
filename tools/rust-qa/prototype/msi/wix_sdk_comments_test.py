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
        self.root = Path(self.enterContext(TemporaryDirectory())) / 'tmp12345678'
        self.root.mkdir()
        self.original = b'int value; // example\r\n'
        self.edited = b'int value;\r\n'
        spec = ('example.h', 1, 1, 1, trial.sha(self.original), trial.sha(self.edited))
        self.enterContext(patch.dict(trial.headers.RANGES, dict.fromkeys(trial.headers.RANGES, spec)))
        self.sources = ('locutil.cpp', 'inc/dpiutil.h', 'path2utl.cpp', 'thmutil.cpp')
        keys = [trial.headers.PATCH, trial.bindings.SYMBOL, *(trial.mask.DUTIL + path for path in self.sources)]
        self.enterContext(patch.dict(trial.bindings.ORIGINAL, dict.fromkeys(keys, trial.sha(self.original))))
        self.enterContext(patch.dict(trial.bindings.EDITED, dict.fromkeys(keys, trial.sha(self.edited))))
        self.baseline = dict.fromkeys(trial.native_inputs(), self.original)
        self.runner = trial.Compilers(self.baseline)
        self.enterContext(patch.object(trial.mask, 'EDITED', trial.sha(self.edited)))
        self.subset = self.root / 'subset.tar.gz'
        self.subset.write_bytes(b'inputs')
        self.pin = trial.sha(b'inputs')
        self.calls = []
        self.enterContext(patch.object(trial.subprocess, 'run', self.compile))
        self.native = ['cl.exe', '/c', '/Brepro', '/Iinc', '/D_WIN32_WINNT=0x0600',
                       'other.cpp', 'dpiutil.cpp', 'path2utl.cpp', 'thmutil.cpp', 'locutil.cpp']
        self.assembly = self.root / trial.ASSEMBLY
        self.managed = ['dotnet.exe', 'csc.dll', '@build.rsp']
        self.rsp = self.root / 'build.rsp'
        self.rsp.write_text(f'"-out:{self.assembly}"\n"{trial.CS}"\n', encoding='utf-8')
        for source in {p for files in trial.managed_inputs().values() for p in files}:
            trial.sdk.put(self.root / source, self.edited)
        self.expected = {'assemblies': {n: {'sha256': trial.sha(b'assembly')} for n in trial.managed_inputs()}}

    def compile(self, args, cwd, check):
        self.assertTrue(check)
        if args == self.managed:
            self.assertEqual((cwd / trial.CS).read_bytes(), self.edited)
            trial.sdk.put(self.assembly, b'assembly')
        elif args == self.native:
            control = cwd.parents[1].name == trial.path_trial.CONTROL
            expected = self.edited if control or len(self.calls) % 2 else self.original
            for source in self.sources:
                self.assertEqual((cwd / source).read_bytes(), expected)
            if not control:
                self.calls.append(expected)
            for name in trial.OBJECTS:
                self.assertFalse((cwd / name).exists())
                trial.sdk.put(cwd / name, obj(cwd.parent.name.removeprefix('native-'), name.encode()))
        else:
            raise AssertionError('unexpected compiler')

    def folder(self, arch):
        path = self.root / ('native-' + arch) / 'dutil'
        for name in self.sources:
            trial.sdk.put(path / name, self.edited)
        return path

    def test_fresh_compilations_and_complete_receipt(self):
        def fake(*args):
            self.assertEqual(trial.sdk.WIX_SOURCE, self.pin)
            for name, sources in trial.managed_inputs().items():
                self.assembly = self.root / name
                self.write_response(self.assembly, sources)
                trial.sdk.subprocess.run(self.managed, cwd=self.root, check=True)
            for arch in trial.sdk.ARCHES:
                trial.sdk.native.subprocess.run(self.native, cwd=self.folder(arch), check=True)
            return {'managed': self.expected, 'sourceSha256': self.pin}

        with patch.object(trial.notices, 'build', fake), patch.object(trial.notices, 'verify', return_value={}) as verify:
            report = trial.build_prepared(self.subset, self.pin, self.baseline, None, None, True)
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
            self.assertEqual(edits['windowsSys']['constants'], 40)
            self.assertEqual(edits['windowsSys']['editedSha256'], trial.bindings.EDITED)
            for key in ('mitSha256', 'crateSha256', 'editedSha256', 'constants'):
                with patch.dict(edits['windowsSys'], {key: None}), self.assertRaises(ValueError):
                    trial.verify(report, True)
            control = edits.pop('pathControl')
            with self.assertRaisesRegex(ValueError, 'path targets'):
                trial.verify(report, True)
            edits['pathControl'] = control
            group = control['arm64']['path2utl.obj']
            with patch.dict(group, {}, clear=True), self.assertRaisesRegex(ValueError, 'path control'):
                trial.verify(report, True)
            with patch.dict(group['fixed'], {'bytes': True}), self.assertRaisesRegex(ValueError, 'observation'):
                trial.verify(report, True)
            with patch.dict(group['fixed']['parts'], {'code': trial.sha(b'other')}), self.assertRaisesRegex(
                    ValueError, 'Inconsistent'):
                trial.verify(report, True)
            objects = edits.pop('nativeObjects')
            with self.assertRaisesRegex(ValueError, 'targets'):
                trial.verify(report, True)
            edits['nativeObjects'] = objects
            self.assertEqual(set(objects), set(trial.sdk.ARCHES))
            arm = objects['arm64']
            self.assertEqual(set(arm), {'dpiutil.obj', 'path2utl.obj', 'thmutil.obj'})
            with patch.dict(arm, {'dpiutil.obj': arm['thmutil.obj']}), self.assertRaisesRegex(ValueError, 'Repeated'):
                trial.verify(report, True)
            with patch.dict(arm, {}, clear=True), self.assertRaisesRegex(ValueError, 'object names'):
                trial.verify(report, True)
            with patch.dict(arm['path2utl.obj'], {'edited': trial.sha(b'other')}), self.assertRaises(ValueError):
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
        for name in trial.OBJECTS:
            path = folder / name
            trial.sdk.put(path, obj('x64'))
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Previous'):
                self.runner.run(self.native, cwd=folder, check=True)
            path.unlink()

    def test_changed_or_wrong_target_object(self):
        for arch, name, second in [('x86', 'locutil.obj', obj('x64')), ('arm64', 'thmutil.obj', obj('arm64', b'other'))]:
            folder = self.folder(arch)

            def changed(args, **options):
                self.compile(args, **options)
                if len(self.calls) % 2 == 0:
                    (folder / name).write_bytes(second)

            with patch.object(trial.subprocess, 'run', changed):
                with self.assertRaisesRegex(ValueError, 'COFF|Different thmutil'):
                    self.runner.run(self.native, cwd=folder, check=True)
            self.assertFalse(self.runner.objects)

    def test_skip_fails_and_restores_modules(self):
        with patch.object(trial.notices, 'build', return_value={'managed': self.expected, 'sourceSha256': self.pin}), patch.object(
                trial.notices, 'verify', return_value={}), self.assertRaisesRegex(ValueError, 'targets'):
            trial.build_prepared(self.subset, self.pin, self.baseline, None, None, False)
        self.assertIs(trial.sdk.subprocess, trial.subprocess)
        self.assertIs(trial.sdk.native.subprocess, trial.subprocess)

    def test_wrong_archive_or_baseline_stops_before_build(self):
        for name in self.baseline:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'baseline'):
                trial.Compilers(self.baseline | {name: b'other'})
        with self.assertRaisesRegex(ValueError, 'baseline'):
            trial.Compilers({})
        with self.assertRaisesRegex(ValueError, 'subset'):
            trial.build_prepared(self.subset, trial.sha(b'other'), self.baseline, None, None, False)

    def write_response(self, output, sources):
        self.rsp.write_text(f'"-out:{output}"\n' + ''.join(f'"{p}"\n' for p in sources), encoding='utf-8')

    def test_check_edited_input_for_each_framework(self):
        for name, sources in trial.managed_inputs().items():
            for source in sources:
                self.write_response(self.root / name, sources)
                (self.root / source).write_bytes(self.original)
                with self.subTest(name=name, path=source), self.assertRaisesRegex(ValueError, 'Unexpected'):
                    self.runner.run(self.managed, cwd=self.root, check=True)
                (self.root / source).write_bytes(self.edited)
                self.write_response(self.root / name, sources.keys() - {source})
                with self.assertRaisesRegex(ValueError, 'Unexpected'):
                    self.runner.run(self.managed, cwd=self.root, check=True)

    def test_failed_baseline_restores_edited_input(self):
        folder = self.folder('x64')
        with patch.object(trial.subprocess, 'run', side_effect=OSError), self.assertRaises(OSError):
            self.runner.run(self.native, cwd=folder, check=True)
        for source in self.sources:
            self.assertEqual((folder / source).read_bytes(), self.edited)

    def test_wrong_edited_header_stops_before_compilation(self):
        folder = self.folder('x64')
        (folder / 'inc/dpiutil.h').write_bytes(self.original)
        with self.assertRaisesRegex(ValueError, 'Unexpected'):
            self.runner.run(self.native, cwd=folder, check=True)
        self.assertEqual(self.calls, [])

    def test_reject_previous_patch_source_before_assembly(self):
        # The earlier input had the comment edit alone.
        with patch.dict(trial.bindings.EDITED, {trial.headers.PATCH: trial.sha(b'new initializer')}):
            with self.assertRaisesRegex(ValueError, 'Unexpected'):
                self.runner.run(self.managed, cwd=self.root, check=True)
        self.assertFalse(self.assembly.exists())

    def test_refuse_occupied_control_directory(self):
        path = self.root.parent / trial.path_trial.CONTROL
        path.mkdir()
        (path / 'keep').write_bytes(b'local')
        with self.assertRaises(FileExistsError):
            self.runner.run(self.native, cwd=self.folder('x64'), check=True)
        self.assertEqual((path / 'keep').read_bytes(), b'local')
        self.assertFalse(self.runner.objects)

    def test_path_change_is_distinct_from_stamp_and_code(self):
        first, second = self.root, self.root.with_name(trial.path_trial.CONTROL)
        for enc in ('utf-8', 'utf-16le'):
            def sample(folder, stamp):
                raw = obj('x64') + str(folder).encode(enc)
                return trial.path_trial.describe(raw[:4] + stamp + raw[8:], 'x64', folder)
            a, b = sample(first, b'aaaa'), sample(second, b'bbbb')
            self.assertNotEqual(a['maskedSha256'], b['maskedSha256'])
            self.assertEqual(a['maskedWithoutStampSha256'], b['maskedWithoutStampSha256'])
            self.assertEqual(a['parts']['code'], b['parts']['code'])
            self.assertNotEqual(a['parts']['body'], b['parts']['body'])

    def test_failed_control_cleans_only_its_copy(self):
        folder = self.folder('x64')

        def fail(args, **options):
            if options['cwd'] != folder:
                raise OSError('control failed')
            self.compile(args, **options)

        with patch.object(trial.subprocess, 'run', fail), self.assertRaisesRegex(OSError, 'control failed'):
            self.runner.run(self.native, cwd=folder, check=True)
        self.assertFalse((self.root.parent / trial.path_trial.CONTROL).exists())
        self.assertTrue((folder / 'locutil.obj').is_file())
