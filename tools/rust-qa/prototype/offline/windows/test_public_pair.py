"""Offline controls for the Linux x64 observer. No target programs run."""
import hashlib
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('public_pair.sh')
INNER = SCRIPT.read_text(encoding='utf-8').split("<<'OFFLINE'\n")[1].removesuffix('OFFLINE\n')


@unittest.skipUnless(platform.system() == 'Linux' and platform.machine() == 'x86_64'
                     and shutil.which('bash'), 'Linux x64 Bash observer')
class PublicPair(unittest.TestCase):
    def test_both_shells_parse(self):
        subprocess.run(['bash', '-n', SCRIPT], check=True)
        subprocess.run(['bash', '-n'], input=INNER, text=True, check=True)

    def test_rejects_reused_destination_before_mounting(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(['bash', SCRIPT, tmp, tmp, tmp, tmp],
                                    env={'LC_ALL': 'C', 'PATH': '/usr/bin:/bin'},
                                    text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('File exists', result.stderr)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_payload_requires_all_four_regular_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / 'out'
            cmd = ['bash', SCRIPT, '--payload', root, root, root, root, target]
            for name in ('prototype-desktop/immich-folder-watch.exe', 'prototype-desktop/compiler.json',
                         'prototype-worker/immich-folder-watch-worker.exe'):
                path = root / name
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(b'inert')
            missing = root / 'prototype-worker/build.json'
            for linked in (False, True):
                if linked:
                    missing.symlink_to(path)
                self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
                self.assertFalse(target.exists())

    def test_wrong_argument_count(self):
        result = subprocess.run(['bash', SCRIPT], text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('NEW_OUTPUT', result.stderr)

    def test_corruption_stops_before_checkout(self):
        # Exercise the actual preflight with small stand-ins for pinned input bytes.
        preflight = INNER[INNER.index('sha256sum --strict'):INNER.index('revision=')]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'host/bin').mkdir(parents=True)
            (root / 'kit').mkdir()
            pack = root / 'kit/project.pack'
            pack.write_bytes(b'fixture')
            manifest = root / 'kit/SHA256SUMS'
            manifest.write_text(hashlib.sha256(pack.read_bytes()).hexdigest() + '  project.pack\n')
            for name in ('host/bin/rustc', 'host/bin/cargo'):
                (root / name).write_text(name)
            for line in preflight.splitlines():
                if '  /' in line:
                    pin, name = line.split('  /')
                    preflight = preflight.replace(pin, hashlib.sha256((root / name).read_bytes()).hexdigest())
            preflight = preflight.replace('/kit', './kit').replace('/host', './host')

            def check():
                return subprocess.run(['bash', '-eu'], input=preflight + 'echo accepted\n',
                                      cwd=root, text=True, capture_output=True)

            self.assertEqual(check().returncode, 0)
            for path in (pack, manifest, root / 'host/bin/rustc', root / 'host/bin/cargo'):
                with self.subTest(path=path):
                    original = path.read_bytes()
                    path.write_bytes(original + b'!')
                    result = check()
                    self.assertNotEqual(result.returncode, 0)
                    self.assertNotIn('accepted', result.stdout)
                    path.write_bytes(original)
