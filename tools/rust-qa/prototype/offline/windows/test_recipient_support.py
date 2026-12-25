"""Inert controls for the two Linux links and reconstructed Windows metadata."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recipient_support as trial


class SupportTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(trial.sys, 'platform', 'linux'))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.folder = self.root / 'output'
        self.folder.mkdir()
        self.std = self.root / 'std.tar.xz'
        self.revision = 'b' * 40

    def simulate(self, arch='x64'):
        """Supply synthetic PE observations. Still check both records against the target's pins."""
        expected_target = {'x64': 'x86_64-pc-windows-msvc', 'arm64': 'aarch64-pc-windows-msvc'}[arch]
        self.assertEqual(trial.candidate.TARGETS[arch], expected_target)
        self.enterContext(patch.object(trial.rust, 'HOST', {}))
        checked = trial.rust.checked
        self.enterContext(patch.object(trial.rust, 'checked', lambda p, h: b'std' if p == self.std else checked(p, h)))
        self.metadata = self.enterContext(patch.object(trial.rust, 'metadata'))
        self.enterContext(patch.object(trial.code, 'verify_image', return_value=dict(coffTimestamp=0,
                                                                                    debugDirectoryBytes=0)))
        sha = trial.code.sha
        guard = trial.process_guard.BINARY
        self.enterContext(patch.object(trial.code, 'sha', lambda p: trial.named_imports.IMAGES[guard][arch]
                                       if p.name == guard else sha(p)))
        self.verify = self.enterContext(patch.object(trial.process_guard, 'verify_guard'))
        describe = trial.MESSAGE['describe']

        def image(data):
            return dict(size=1024, sha256=trial.MESSAGE['IMAGES'][arch]) if data == b'event' else describe(data)

        def inspect(data, target):
            self.assertEqual((data, target), (b'event', expected_target))
            return dict(machine='AMD64' if arch == 'x64' else 'ARM64', entryPoint=0, imports=[], timestamp=0,
                        languageId=1033, messageId=1, template='%1%0\r\n')

        self.enterContext(patch.dict(trial.MESSAGE, describe=image, inspect=inspect))

        def named(linker, label, obj, output, source, imports, env):
            self.assertEqual((label, source, imports), (arch, trial.process_guard.SOURCE, trial.process_guard.NAMED))
            self.assertEqual(linker, self.root / trial.rust.LLD)
            output.write_bytes(b'guard')
            return trial.named_imports.hashes(imports)

        self.enterContext(patch.object(trial.named_imports, 'link', named))

        def run(command, *, cwd, env, check):
            self.assertTrue(check)
            self.assertEqual(set(env), {'TMPDIR'})
            if command[0] == self.root / 'bin/rustc':
                self.assertIn('--emit=obj', command)
                self.assertEqual(command[command.index('--target') + 1], expected_target)
                self.assertEqual(command[-1], trial.process_guard.SOURCE)
            else:
                self.assertEqual(command, [self.root / trial.rust.LLD, *trial.MESSAGE['command'](expected_target)[1:]])
                self.assertEqual((cwd / 'Messages.res').stat().st_size, 100)
                (cwd / trial.MESSAGE['DLL']).write_bytes(b'event')

        self.run_tool = self.enterContext(patch.object(trial.subprocess, 'run', side_effect=run))

    def build(self):
        return trial.build(self.folder, self.root, self.std, self.revision)

    def test_exact_files_metadata_and_no_native_claim(self):
        self.simulate()
        self.check_output(self.build(), 'x64')

    def test_experimental_arm64_uses_separate_tool_and_image_records(self):
        self.simulate('arm64')
        report = trial.build(self.folder, self.root, self.std, self.revision, arch='arm64')
        self.check_output(report, 'arm64')

    def check_output(self, report, arch):
        target = trial.candidate.TARGETS[arch]
        pins = json.loads((trial.ROOT / 'rust/toolchain-inputs.json').read_bytes())
        self.assertEqual(self.metadata.call_args.args[1], target)
        self.assertEqual(report['rustStdSha256'], pins['targets'][target]['rust-std']['sha256'])
        self.assertEqual(report['target'], target)
        self.assertEqual(report['experimental'], arch == 'arm64')
        self.assertEqual(self.verify.call_count, 2)
        self.assertTrue(all(call.args[1] == arch for call in self.verify.call_args_list))
        self.assertEqual(self.run_tool.call_count, 4)
        expected = {'process-guard/process-guard.dll', 'process-guard/compiler.json',
                    'message-resource/ImmichFolderWatchMessages.dll', 'message-resource/compiler.json'}
        actual = {p.relative_to(self.folder).as_posix(): trial.rust.digest(p.read_bytes())
                  for p in self.folder.rglob('*') if p.is_file()}
        self.assertEqual(expected, set(actual))
        self.assertEqual(actual, report['compilerFiles'])
        self.assertTrue(report['reconstructedNativeReceipts'])
        for key in ('nativeBuilt', 'independentRecipient', 'distributionApproved'):
            self.assertFalse(report[key])
        self.assertEqual(report['referenceReceiptSha256'], trial.REFERENCE_RECEIPTS[arch])
        for role, pin in trial.REFERENCE_RECEIPTS[arch].items():
            raw = (self.folder / role / 'compiler.json').read_bytes()
            record = json.loads(raw)
            self.assertEqual((record['revision'], record['target']), (self.revision, target))
            self.assertEqual(b'\r\n' in raw, role == 'message-resource')
            self.assertEqual(trial.rust.digest(raw.replace(self.revision.encode(), trial.REFERENCE.encode())), pin)
            with self.assertRaisesRegex(ValueError, 'metadata'):
                trial.encode(role, dict(record, extra='other'), arch)
            with self.assertRaisesRegex(ValueError, 'metadata'):
                trial.encode(role, record, 'arm64' if arch == 'x64' else 'x64')

    def test_differing_second_link_leaves_nothing(self):
        self.simulate()
        with patch.object(trial, 'link', side_effect=[{'guard': b'first'}, {'guard': b'second'}]), \
                self.assertRaisesRegex(ValueError, 'repeated MSI support'):
            self.build()
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_no_overwrites_or_short_revisions(self):
        with self.assertRaisesRegex(ValueError, 'complete project revision'):
            trial.build(self.folder, self.root, self.std, self.revision[:8])
        old = self.folder / 'existing'
        old.write_bytes(b'keep')
        with self.assertRaisesRegex(ValueError, 'empty support folder'):
            self.build()
        self.assertEqual(old.read_bytes(), b'keep')

    def test_wrong_host_or_standard_library_stops_before_extraction(self):
        self.std.write_bytes(b'wrong')
        with patch.object(trial.rust, 'metadata') as metadata:
            with patch.object(trial.rust, 'HOST', {self.std.name: '0' * 64}), \
                    self.assertRaisesRegex(ValueError, 'tool'):
                self.build()
            with patch.object(trial.rust, 'HOST', {}), self.assertRaisesRegex(ValueError, 'SHA-256'):
                self.build()
            metadata.assert_not_called()


if __name__ == '__main__':
    unittest.main()
