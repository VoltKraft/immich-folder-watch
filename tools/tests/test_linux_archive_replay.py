"""Constrain the private offline build to the original archive and measured outputs."""
from pathlib import Path
import re
import shutil
import subprocess
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[2]
FILE = '.github/workflows/rust-linux-archive-replay.yaml'
SOURCE = (ROOT/FILE).read_text()
REVISION = '182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d'


class ArchivedLinuxBuildTests(unittest.TestCase):
    def test_only_the_pinned_private_input_is_downloaded(self):
        trigger, jobs = SOURCE.split('\njobs:\n')
        self.assertIn('branches: [rewrite/rust]', trigger)
        self.assertEqual(re.findall(r"^      - '([^']+)'$", trigger, re.M), [FILE])
        self.assertIn("if: github.ref == 'refs/heads/rewrite/rust'", jobs)
        self.assertIn('permissions:\n  actions: read\n', trigger)
        self.assertNotRegex(SOURCE, r': write|actions/(checkout|cache)|gh (release|workflow)|--fetch')
        self.assertEqual(jobs.count('github.token'), 1)
        self.assertEqual(jobs.count('gh api '), 1)
        self.assertIn('REVISION: '+REVISION, jobs)
        manifest = (ROOT/'docs/rust/candidate-archives.sha256').read_text()
        name = f'rust-linux-inputs-x86_64-{REVISION}.zip'
        digest, = [line.split()[0] for line in manifest.splitlines() if line.endswith('  '+name)]
        self.assertIn('actions/artifacts/16629250490/zip', jobs)
        self.assertIn(f"echo '{digest}  inputs.zip' | sha256sum --strict --check", jobs)
        self.assertLess(jobs.index(digest), jobs.index('unzip '))
        self.assertLess(jobs.index('git index-pack'), jobs.index('bash tools/rust-qa/install-toolchain.sh'))

    def test_rebuild_uses_the_archived_sources_and_independent_output_pins(self):
        block = SOURCE.split("<<'OFFLINE'\n", 1)[1].split('\n          OFFLINE', 1)[0]
        self.assertIn('bwrap --unshare-all --clearenv', SOURCE)
        self.assertIn('CARGO_NET_OFFLINE true', SOURCE)
        for token in ('socket.if_nameindex()', 'workspace_sources.py', '"prepare_gui"](False)',
                      'native-notice-input.py cache', 'combined-profile/run.py', 'build_linux.py', 'flatpak/build.py'):
            self.assertIn(token, block)
        other = (ROOT/'.github/workflows/rust-linux-candidate-replay.yaml').read_text()
        checks = re.findall(r'^          ([a-f0-9]{64}  \S+)$', SOURCE, re.M)
        self.assertEqual(len(checks), 3)
        for check in checks:
            self.assertIn(check, other.split('Require byte identity with the original x64 candidate')[1])
        self.assertIn('sha256sum --strict --check SHA256SUMS', SOURCE)
        self.assertIn('retention-days: 14', SOURCE)

    @unittest.skipUnless(shutil.which('bash'), 'requires Bash')
    def test_shell_blocks_parse(self):
        steps = re.findall(r'^        run: \|\n((?:          .*\n|\n)+)', SOURCE, re.M)
        self.assertEqual(len(steps), 5)
        for step in steps:
            subprocess.run(['bash', '-n'], text=True, input=textwrap.dedent(step), check=True)
