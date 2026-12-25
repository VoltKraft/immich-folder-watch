"""Small inert controls for the disconnected Windows recipient compiler."""
import hashlib
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('candidate_pair.sh')
BODY = SCRIPT.read_text(encoding='utf-8')


@unittest.skipUnless(platform.system() == 'Linux' and platform.machine() == 'x86_64'
                     and shutil.which('bash'), 'Linux x64 Bash observer')
class CandidatePair(unittest.TestCase):
    def test_guest_requires_three_arguments(self):
        subprocess.run(['bash', '-n', SCRIPT], check=True)
        result = subprocess.run(['bash', SCRIPT], text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('NEW_OUTPUT', result.stderr)

    def test_changes_to_the_supplied_tools_stop_the_build(self):
        commands = BODY[BODY.index('sha256sum --strict'):BODY.index('python3.13 -IB - "$qa"')]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = []
            for line in commands.splitlines():
                if '  /' in line:
                    pin, path = line.split('  /')
                    source = root / path
                    source.parent.mkdir(parents=True, exist_ok=True)
                    source.write_bytes(path.encode())
                    files.append(source)
                    commands = commands.replace(pin, hashlib.sha256(source.read_bytes()).hexdigest())
            self.assertEqual([p.name for p in files], ['cargo', 'rustc', 'llvm.tar.xz', 'aarch64.tar.xz', 'x86_64.tar.xz'])
            commands = commands.replace('  /', '  ./')

            def check(arch):
                return subprocess.run(['bash', '-eu'], cwd=root, input='arch=' + arch + '\n' + commands,
                                      capture_output=True, text=True)

            for arch, unused in [('x64', 'aarch64.tar.xz'), ('arm64', 'x86_64.tar.xz')]:
                self.assertEqual(check(arch).returncode, 0)
                for path in files:
                    with self.subTest(path=path, arch=arch):
                        previous = path.read_bytes()
                        path.write_bytes(b'changed')
                        self.assertEqual(check(arch).returncode == 0, path.name == unused)
                        path.write_bytes(previous)

    def test_patches_only_follow_verified_reconstruction(self):
        steps = ['socket.if_nameindex()', 'git status --porcelain --ignored', 'git rev-list --count HEAD',
                 'sha256sum --strict', 'project.inspect(root)', 'project.inputs.reconstruct(',
                 "tarfile.open(archive, 'r:')", 'candidate-fixtures.patch',
                 'fixture-recipient.patch', 'base64-recipient.patch', 'linux-fixtures.patch',
                 'native-notice-input.py cache', 'source-manifest.json', 'gnullvm.py build "$arch"']
        self.assertEqual(sorted(steps, key=BODY.index), steps)
        self.assertNotIn('recipient_inventory.patch', BODY)
        self.assertNotIn('curl ', BODY)
        self.assertIn('CARGO_NET_OFFLINE=true', BODY)

    def test_regular_tar_is_authenticated_before_extracting_and_uses_no_patch(self):
        block = BODY.split("<<'PY'\n", 1)[1].split('\nPY\n', 1)[0]
        self.assertIn('expected != pin', block)
        self.assertLess(block.index('hashlib.file_digest'), block.index('tar.extractall'))
        commands = BODY[BODY.index('gui=5beb'):BODY.index('mkdir tools/rust-qa/gui/artifacts')]
        check = "mode=regular\nqa=unused\n" + commands + 'echo "$gui"'
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(['bash', '-eu'], cwd=tmp, input=check, check=True,
                                    text=True, capture_output=True)
            self.assertEqual(result.stdout.strip(), '5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02')

    @unittest.skipUnless(hasattr(hashlib, 'file_digest'), 'requires Python with file_digest')
    def test_guest_rejects_repacked_tar_and_inconsistent_workflow_before_writing(self):
        import sys
        import tarfile
        block = BODY.split("<<'PY'\n", 1)[1].split('\nPY\n', 1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / 'out'
            out.mkdir()
            source = root / 'source'
            source.write_bytes(b'checked')
            archive = root / 'regular.tar'
            with tarfile.open(archive, 'w:') as tar:
                tar.add(source, arcname='payload')
            original = archive.read_bytes()
            pin = hashlib.sha256(original).hexdigest()
            (root / 'candidate_project.py').write_text(
                "from types import SimpleNamespace as NS\n"
                f"inputs = NS(base=NS(STAGED='{pin}'))\n"
                "def head(): return 'rev'\ndef inspect(path): return {}\n")

            def trial(workflow):
                (root / 'candidate_receipt.py').write_text(f"def linux_input_pin(rev): return '{workflow}'\n")
                return subprocess.run([sys.executable, '-IB', '-', root, root, archive, 'regular'],
                                      input=block, text=True, capture_output=True, cwd=out)

            for data, workflow in [(original, '0' * 64), (original + bytes(512), pin)]:
                archive.write_bytes(data)
                result = trial(workflow)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('Different regular dependency TAR', result.stderr)
                self.assertEqual(list(out.iterdir()), [])
            archive.write_bytes(original)
            result = trial(pin)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((out / 'payload').read_bytes(), b'checked')

    @unittest.skipUnless(shutil.which('git'), 'requires Git')
    def test_current_inputs_need_no_reader_patch_in_either_mode(self):
        import runpy
        root = SCRIPT.resolve().parents[5]
        qa = Path('tools/rust-qa/prototype/offline')
        commands = BODY[BODY.index('gui=5beb'):BODY.index('mkdir tools/rust-qa/gui/artifacts')]
        script = f'mode=regular\nqa={qa}\n' + commands + 'test "$cache_dir" = "$gui" && echo "$gui"'
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for path in ('yaml/prepare.py', 'audit-graph.py', 'combined-profile/sources.py',
                         'prototype/gnullvm.py', 'gui/startup/vendor.py', 'prototype/offline/kit_base64.py',
                         'prototype/offline/kit_fixtures.py', 'prototype/offline/windows/fixture_archives.py',
                         'prototype/offline/windows/fixture-recipient.patch', 'prototype/offline/linux-fixtures.patch'):
                relative = Path('tools/rust-qa') / path
                (work / relative).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(root / relative, work / relative)
            result = subprocess.run(['bash', '-eu'], cwd=work, input=script, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            expected = 'adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7'
            self.assertEqual(result.stdout.strip(), expected)
            second = subprocess.run(['bash', '-eu'], cwd=work, input=script.replace('mode=regular', 'mode=reduced'),
                                    text=True, capture_output=True, check=True)
            self.assertEqual(second.stdout.strip(), expected)
            build = SCRIPT.with_name('gnullvm_build.sh').read_text(encoding='utf-8')
            self.assertIn(f'/gui-registry/{expected}/registry/src/reviewed', build)
            for path in ('gui/startup/vendor.py', 'prototype/gnullvm.py'):
                self.assertIn(expected, (work / 'tools/rust-qa' / path).read_text())
            reader = runpy.run_path(str(work / 'tools/rust-qa/yaml/prepare.py'))
            fixtures = runpy.run_path(str(root / qa / 'windows/fixture_archives.py'))
            for crate in fixtures['REMOVALS']:
                name = crate + '.crate'
                source = fixtures['ORIGINALS'][name]
                projected = fixtures['REDUCED'][name]
                self.assertTrue(reader['matches_archive'](crate, source, projected))
                self.assertTrue(reader['matches_archive'](crate, source, source))
                self.assertFalse(reader['matches_archive'](crate, projected, projected))
