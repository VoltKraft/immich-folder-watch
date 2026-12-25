"""Check the native Notebook path with synthetic PE images and a simulated Cargo build."""
import json
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import ANY, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prototype_build as build


class WindowsSourceSelection(unittest.TestCase):
    def test_current_locks_supply_both_programs_without_historical_replay(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        qa = root / 'tools/rust-qa'
        for folder in ('tools/rust-qa/gui', 'tools/rust-qa/desktop-consumer', 'rust/desktop'):
            (root / folder).mkdir(parents=True)
            (root / folder / 'Cargo.lock').write_bytes((build.ROOT / folder / 'Cargo.lock').read_bytes())
        selected = build.vendor.locked(qa / 'gui')
        registry = root / 'artifacts/rust/assessment-cache/registry'

        def prepare(output, registries, fetch, *, selected, receipt_sha):
            output.mkdir()
            (output / 'registry-sources.json').write_bytes(b'synthetic receipt')
            return output / 'registry/src/reviewed'

        both = ['immich-folder-watch.exe', 'job-notebook.exe']
        for args, binaries in (([], both), (['--consumer-only'], both[1:]), (['--product-only'], both[:1])):
            with (self.subTest(args=args), patch.object(sys, 'argv', ['prototype_build.py', *args]),
                  patch.object(build, 'ROOT', root), patch.object(build.vendor, 'QA', qa),
                  patch.object(build, 'os', SimpleNamespace(name='nt', environ={})),
                  patch.object(build.subprocess, 'run') as command,
                  patch.object(build.subprocess, 'check_output', return_value='a' * 40) as git,
                  patch.object(build.source_profile, 'prepare') as text, patch.object(build.source_profile, 'validate'),
                  patch.object(build.source_profile, 'fetch_replay_registry', side_effect=AssertionError('replay')),
                  patch.object(build.vendor, 'ensure_archive') as acquire,
                  patch.object(build.vendor, 'prepare', side_effect=prepare) as directory,
                  patch.object(build, 'compile_desktop') as compile_app):
                build.main()
                command.assert_called_once()
                git.assert_called_once_with(['git', 'rev-parse', 'HEAD'], cwd=root, text=True)
                text.assert_called_once_with(fetch=True, registry=registry)
                self.assertEqual([c.args[:3] for c in acquire.call_args_list],
                                 [(name, version, digest) for (name, version), digest in selected.items()])
                directory.assert_called_once_with(ANY, [registry], False, selected=selected,
                                                  receipt_sha=build.vendor.CORRECTED_RECEIPT_SHA256)
                self.assertEqual([c.args[1] for c in compile_app.call_args_list], binaries)
                for call in compile_app.call_args_list:
                    self.assertEqual(call.args[3]['CARGO_NET_OFFLINE'], 'true')


class NotebookBuild(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.vendor = root / 'ifwp-random/r/registry/src/reviewed'
        self.target = root / 'ifwp-random/t'
        self.package = root / 'desktop-consumer'
        self.package.mkdir()
        (self.package / 'Cargo.lock').write_bytes(b'lock')
        (self.package / 'graph.py').write_text("def verify(target, env): return {'root': 'job-notebook'}")
        (root / 'config.toml').write_text('[source.combined-review]\ndirectory = ' + json.dumps(str(self.vendor)))
        self.output = root / 'output'
        self.env = {'CARGO_HOME': str(root), 'CARGO_TARGET_DIR': str(self.target)}
        self.arch = build.windows_codegen.TARGET
        self.binary = 'job-notebook.exe'
        self.image = self.target / self.arch / 'release' / self.binary
        self.image.parent.mkdir(parents=True)
        self.data = bytearray(512)
        self.data[:2] = b'MZ'
        struct.pack_into('<I', self.data, 60, 128)
        struct.pack_into('<4sHHI', self.data, 128, b'PE\0\0', 0x8664, 1, 0)
        struct.pack_into('<H', self.data, 152, 0x20b)

    def compile(self, data, emitted='job-notebook.exe'):
        self.image.write_bytes(data)
        prepared = dict(self.env, CARGO_ENCODED_RUSTFLAGS='-Cdebuginfo=0')
        release = (prepared, {'linker': 'rust-lld.exe'}, [str(self.vendor), str(self.target)], None)
        with patch.object(build.windows_codegen, 'release', return_value=release) as select, \
                patch.object(build.subprocess, 'run') as cargo:
            path = str(self.image.with_name(emitted))
            artifact = dict(reason='compiler-artifact', package_id='path+file:///fixture#job-notebook@0.0.0',
                            target=dict(name='job-notebook', kind=['bin']), profile=dict(test=False),
                            features=[], filenames=[path], executable=path)
            cargo.return_value.stdout = (json.dumps(artifact) + '\n{"reason":"build-finished","success":true}\n').encode()
            build.compile_desktop(self.package, self.binary, self.arch, self.env, self.output, 'registry', 'commit')
            select.assert_called_once_with(self.env, target=self.arch, target_dir=self.target, gui_vendor=self.vendor)
            self.assertEqual(cargo.call_args.kwargs['env'], prepared)
            self.assertIn('--message-format=json-render-diagnostics', cargo.call_args.args[0])

    def test_notebook_uses_verified_release_environment_and_records_codegen(self):
        self.compile(self.data)
        self.assertEqual((self.output / self.binary).read_bytes(), self.data)
        receipt = json.loads((self.output / 'compiler.json').read_bytes())
        self.assertEqual(receipt['dependencies']['root'], 'job-notebook')
        self.assertEqual(receipt['codegen'], dict(linker='rust-lld.exe', coffTimestamp=0, debugDirectoryBytes=0))
        units = receipt['compilerUnits']
        self.assertEqual(units['rootPackage'], 'job-notebook v0.0.0')
        self.assertEqual(units['binary'], self.binary)
        self.assertEqual(units['units'][0]['compiledFor'], [self.arch])

    def test_refuse_another_compiler_output_before_staging(self):
        with self.assertRaisesRegex(ValueError, 'unexpected executable'):
            self.compile(self.data, emitted='other.exe')
        self.assertFalse(self.output.exists())

    def test_editor_receipt_preserves_field_order(self):
        image = self.image.with_name('immich-folder-watch.exe')
        image.write_bytes(self.data)
        release = (self.env, {}, [], None)
        with patch.object(build.windows_codegen, 'release', return_value=release), \
                patch.object(build.portable_units, 'build', return_value=[]):
            build.compile_desktop(self.package, image.name, self.arch, self.env, self.output, 'registry', 'commit')
        receipt = json.loads((self.output / 'compiler.json').read_bytes())
        self.assertEqual(list(receipt), ['revision', 'target', 'lockSha256', 'sourceSha256', 'registryReceiptSha256',
                                         'executableSha256', 'compilerUnits', 'codegen', 'sharedTraySha256'])

    def test_reject_unstable_image_before_staging(self):
        for offset, pattern in [(136, 'timestamp'), (152 + 112 + 6*8, 'debug directory'), (None, 'private source')]:
            with self.subTest(pattern=pattern):
                image = self.data.copy()
                if offset:
                    struct.pack_into('<I', image, offset, 1)
                else:
                    image.extend(str(self.vendor).encode())
                with self.assertRaisesRegex(ValueError, pattern):
                    self.compile(image)
                self.assertFalse(self.output.exists())


if __name__ == '__main__':
    unittest.main()
