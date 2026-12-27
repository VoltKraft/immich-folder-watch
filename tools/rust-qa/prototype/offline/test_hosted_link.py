"""Exercise the hosted wrapper with the candidate Cargo parser and disposable synthetic outputs."""
from contextlib import redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import hosted_link
import native_link

with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1]), *sys.path]):
    import portable_units


class HostedReplay(unittest.TestCase):
    revision = 'ab012345' * 5

    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.select_work(self.base)

    def select_work(self, root):
        self.root = root
        self.evidence = self.root / 'proofs'
        self.package = self.root / 'portable'
        self.targets = self.root / 'prototype-release-target'
        self.args = [self.revision, '--arch', 'x86_64', '--consumer', '--replay-stage',
                     'ifw-prototype-build-ab012345', '--notices', 'inventory.json', '--output', str(self.package)]
        self.calls = []
        self.change = None

    def test_limit_to_native_x64_consumer_reconstruction(self):
        prefix = ['--evidence', str(self.evidence), '--']
        self.assertEqual(hosted_link.arguments(prefix + self.args), (self.evidence, self.package, self.args))
        for args in [self.args + ['--ubuntu'], self.args + ['--target-dir', 'other'], self.args[1:],
                     [arg for arg in self.args if arg != '--consumer'], ['1' * 40, *self.args[1:]]]:
            with self.subTest(args=args), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                hosted_link.arguments(prefix + args)

    def test_require_offline_and_disjoint_unused_roots(self):
        self.enterContext(patch.dict(os.environ, {'CARGO_NET_OFFLINE': 'true'}, clear=True))
        names = self.enterContext(patch('socket.if_nameindex', return_value=[(1, 'lo')]))
        args = self.evidence, self.package, self.targets
        hosted_link.preflight(*args)
        with patch.dict(os.environ, {'LLD_REPRODUCE': 'global'}), self.assertRaises(ValueError):
            hosted_link.preflight(*args)
        names.return_value.append((2, 'eth0'))
        with self.assertRaises(ValueError):
            hosted_link.preflight(*args)
        names.return_value.pop()
        for path in [self.package / 'extra', self.package, self.targets]:
            with self.assertRaises(ValueError):
                hosted_link.preflight(path, self.package, self.targets)
        self.targets.mkdir()
        with self.assertRaises(ValueError):
            hosted_link.preflight(*args)

    def cargo(self, argv, *, env, cwd, check, stdout):
        role = argv[1]
        package, name = native_link.PROGRAMS[role]
        self.assertEqual(argv, ['fake', role, '--message-format=json-render-diagnostics'])
        self.assertEqual(cwd, self.root / role)
        log = env.get('LLD_REPRODUCE')
        self.calls.append((role, bool(log)))
        release = self.targets / role / native_link.TARGET / 'release'
        artifact = release / 'build' / package / '1234' / 'out' / name.replace('-', '_')
        image = release / name
        self.assertFalse(image.exists() or artifact.exists())
        artifact.parent.mkdir(parents=True, exist_ok=True)
        if log:
            self.assertEqual(Path(log), self.evidence / name / 'final-link.tar')
            Path(log).write_bytes(b'LLD archive')
        mode = self.change if log else None
        artifact.write_bytes(b'changed' if mode == 'elf' else name.encode())
        image.hardlink_to(artifact)
        published = str(image)
        root = dict(reason='compiler-artifact', package_id=f'path+file:///synthetic#{package}@0.0.0',
                    fresh=mode == 'fresh', executable=published, filenames=[published],
                    target=dict(name=name, kind=['bin']), profile=dict(test=False),
                    features=['changed'] if mode == 'units' else [])
        dependency = dict(root, fresh=mode != 'dependency', executable=None, target=dict(name='dep', kind=['lib']),
                          filenames=[str(release / 'dep.rlib')])
        script = dict(reason='build-script-executed', package_id=root['package_id'], linked_libs=['static=dep'],
                      linked_paths=['native=/tmp/out'], out_dir='/tmp/out', env=[['OMIT', 'private-value']])
        rows = [dependency, script, dict(reason='compiler-message', message='private-value'), root,
                dict(reason='build-finished', success=mode != 'failed')]
        return subprocess.CompletedProcess(argv, 0, stdout='\n'.join(map(json.dumps, rows)).encode())

    def build(self):
        reports, executables = {}, {}
        for role, (_, name) in native_link.PROGRAMS.items():
            env = dict(CARGO_TARGET_DIR=str(self.targets / role))
            reports[name] = portable_units.build(['fake', role], native_link.TARGET, name, cwd=self.root / role, env=env)
            self.assertNotIn('LLD_REPRODUCE', env)
            executables[name] = dict(sha256='stripped-' + role)
        return dict(revision=self.revision, compilerUnits=reports, executables=executables, target=native_link.TARGET,
                    profile='release', strip='--strip-all', userspace=dict(name='native host'))

    def capture(self):
        def main():
            self.package.mkdir()
            receipt = builder.build()
            native_link.write_json(self.package / 'compiler.json', {} if self.change == 'receipt' else receipt)
            (self.package / native_link.ARCHIVE).write_bytes(b'test archive')

        builder = SimpleNamespace(portable_units=portable_units, build=self.build, CACHE=self.root,
                                  main=main, __file__='build_linux.py')
        self.evidence.mkdir()
        with patch.object(subprocess, 'run', self.cargo), patch.object(native_link, 'replay') as replay:
            result = hosted_link.capture(builder, native_link, self.evidence, self.package, self.args)
        self.assertEqual(replay.call_count, 2)
        self.assertEqual(set(result['programs']), {name for _, name in native_link.PROGRAMS.values()})
        self.assertEqual(result['compilerReceiptSha256'], native_link.digest(self.package / 'compiler.json'))
        return replay.call_args_list

    def test_both_ordinary_units_before_either_relink_and_no_build_environment(self):
        original = portable_units.build
        replay = self.capture()
        self.assertIs(portable_units.build, original)
        self.assertEqual(self.calls, [('desktop', False), ('worker', False), ('desktop', True), ('worker', True)])
        for call, (role, (_, name)) in zip(replay, native_link.PROGRAMS.items(), strict=True):
            image = self.targets / role / native_link.TARGET / 'release' / name
            self.assertEqual(call.args[3:], (name, native_link.digest(image), 'stripped-' + role))
            text = (self.evidence / name / 'cargo.jsonl').read_text()
            self.assertNotIn('private-value', text)
            rows = list(map(json.loads, text.splitlines()))
            self.assertEqual(rows[1]['out_dir'], '/tmp/out')
            self.assertEqual(rows[-1], dict(reason='build-finished', success=True))

    def test_reject_changed_receipt_or_elf_empty_or_multi_unit_relinks_and_failed_cargo(self):
        for mode, error in [('units', 'compiler units'), ('elf', 'pre-strip'), ('fresh', 'exactly one'),
                            ('dependency', 'exactly one'), ('failed', 'did not finish'), ('receipt', 'changed portable')]:
            self.select_work(self.base / mode)
            self.change = mode
            self.root.mkdir()
            with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, error):
                self.capture()


if __name__ == '__main__':
    unittest.main()
