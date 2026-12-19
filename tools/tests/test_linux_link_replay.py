"""Verify that the hosted link audit uses the archived package and isolated observers."""
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import textwrap
import unittest

if __package__:
    from .linux_replay_pins import ARCHIVED, INPUTS, checksum_block
else:
    from linux_replay_pins import ARCHIVED, INPUTS, checksum_block


ROOT = Path(__file__).resolve().parents[2]
FILE = '.github/workflows/rust-linux-link-replay.yaml'
SOURCE = (ROOT / FILE).read_text()
OBSERVERS = ('hosted_link.py', 'native_link_map.py', 'linked_objects.py')


class HostedLinkReplayTests(unittest.TestCase):
    def test_branch_bound_read_only_and_pinned(self):
        trigger, jobs = SOURCE.split('\njobs:\n')
        self.assertIn('branches: [rewrite/rust]', trigger)
        self.assertEqual(re.findall(r"^      - '([^']+)'$", trigger, re.M), [FILE])
        self.assertIn("if: github.ref == 'refs/heads/rewrite/rust'", jobs)
        self.assertEqual(trigger.split('permissions:\n')[1].splitlines(), ['  contents: read', '  actions: read'])
        self.assertNotRegex(SOURCE, r': write|actions/(checkout|cache)|gh (release|workflow)|secrets\.')
        self.assertEqual(jobs.count('github.token'), 2)
        self.assertEqual(jobs.count('gh api '), 2)
        pin = INPUTS[ARCHIVED]
        self.assertIn(f'REVISION: {ARCHIVED}\n', jobs)
        self.assertIn(f'/actions/artifacts/{pin.artifact}/zip" > inputs.zip\n', jobs)
        self.assertIn(f"echo '{pin.sha256}  inputs.zip' | sha256sum --strict --check", jobs)
        self.assertLess(jobs.index(pin.sha256), jobs.index('unzip '))
        self.assertIn(textwrap.indent(checksum_block(ARCHIVED), '          ')+'\n', jobs)
        self.assertIn('sha256sum --strict --check SHA256SUMS', jobs)

    def test_observers_are_mounted_separately_and_match_all_pins(self):
        self.assertIn('for file in '+' '.join(OBSERVERS)+'; do', SOURCE)
        self.assertIn('/contents/tools/rust-qa/prototype/offline/$file?ref=$GITHUB_SHA', SOURCE)
        block = SOURCE.split("sha256sum --strict --check - <<'OBSERVERS'\n")[1].split('          OBSERVERS\n')[0]
        folder = ROOT / 'tools/rust-qa/prototype/offline'
        expected = [hashlib.sha256((folder / f).read_bytes()).hexdigest()+'  '+f for f in OBSERVERS]
        self.assertEqual(textwrap.dedent(block).splitlines(), expected)
        self.assertIn('test -z "$(ls -A)"', SOURCE)
        self.assertIn('git checkout --quiet --detach "$REVISION"', SOURCE)
        self.assertIn('--ro-bind "$RUNNER_TEMP/audit" /audit', SOURCE)
        self.assertIn('bwrap --unshare-all --clearenv', SOURCE)
        offline = SOURCE.split("<<'OFFLINE'\n")[1].split('\n          OFFLINE')[0]
        self.assertIn('socket.if_nameindex()', offline)
        self.assertIn('evidence=/tmp/native-link', offline)
        self.assertIn('/audit/hosted_link.py --evidence "$evidence" -- "$revision" --arch x86_64 --consumer', offline)
        self.assertIn('cp "$evidence"/{result,object-index,linked-objects}.json "$out/link/"', offline)
        self.assertNotIn('GH_TOKEN', offline)

    def test_only_compact_receipts_are_exported(self):
        exports = SOURCE.split('          path: |\n')[1].split('          if-no-files-found: error')[0]
        self.assertEqual(textwrap.dedent(exports).splitlines(), ['artifacts/rust/candidate/'+name for name in (
            'SHA256SUMS', 'link/SHA256SUMS', 'link/result.json', 'link/object-index.json', 'link/linked-objects.json')])
        self.assertIn('sha256sum result.json object-index.json linked-objects.json | tee SHA256SUMS', SOURCE)
        self.assertIn('retention-days: 14', SOURCE)

    @unittest.skipUnless(shutil.which('bash'), 'requires Bash')
    def test_shell_blocks_parse(self):
        steps = re.findall(r'^        run: \|\n((?:          .*\n|\n)+)', SOURCE, re.M)
        self.assertEqual(len(steps), 6)
        for step in steps:
            subprocess.run(['bash', '-n'], text=True, input=textwrap.dedent(step), check=True)
