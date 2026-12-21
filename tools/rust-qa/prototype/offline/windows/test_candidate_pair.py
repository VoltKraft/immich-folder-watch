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
            self.assertEqual([p.name for p in files], ['cargo', 'rustc', 'llvm.tar.xz', 'x86_64.tar.xz'])
            commands = commands.replace('  /', '  ./')

            def check():
                return subprocess.run(['bash', '-eu'], cwd=root, input=commands, capture_output=True, text=True)

            self.assertEqual(check().returncode, 0)
            for path in files:
                with self.subTest(path=path):
                    previous = path.read_bytes()
                    path.write_bytes(b'changed')
                    self.assertNotEqual(check().returncode, 0)
                    path.write_bytes(previous)

    def test_patches_only_follow_verified_reconstruction(self):
        steps = ['socket.if_nameindex()', 'git status --porcelain --ignored', 'git rev-list --count HEAD',
                 'sha256sum --strict', 'project.inspect(root)', 'project.inputs.reconstruct(',
                 "tar.extractall(filter='data')", 'git apply --exclude=tools/rust-qa/prototype/build_linux.py',
                 'fixture-recipient.patch', 'git apply --include=tools/rust-qa/gui/startup/vendor.py',
                 'native-notice-input.py cache', 'source-manifest.json', 'gnullvm.py build x64']
        self.assertEqual(sorted(steps, key=BODY.index), steps)
        self.assertNotIn('recipient_inventory.patch', BODY)
        self.assertNotIn('curl ', BODY)
        self.assertIn('CARGO_NET_OFFLINE=true', BODY)
