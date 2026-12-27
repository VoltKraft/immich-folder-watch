"""Guard the separate unauthenticated Linux rebuild and its offline comparison."""
from pathlib import Path
import re
import shutil
import subprocess
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = (ROOT / '.github/workflows/rust-linux-public-replay.yaml').read_text()
HELPER = (ROOT / 'tools/rust-qa/prototype/offline/public_inputs.py').read_text()


class PublicReplayTests(unittest.TestCase):
    def test_only_public_inputs_no_transfers(self):
        self.assertIn('permissions: {}', WORKFLOW)
        self.assertIn("github.event.repository.visibility == 'public'", WORKFLOW)
        self.assertIn("github.ref == 'refs/heads/rewrite/rust'", WORKFLOW)
        self.assertIn('branches: [rewrite/rust]', WORKFLOW)
        self.assertNotRegex(WORKFLOW, r'uses:|: write|github\.token|secrets\.|GH_TOKEN|gh api|upload-artifact|/actions/artifacts')
        self.assertIn('GIT_TERMINAL_PROMPT=0', WORKFLOW)
        self.assertIn('git -c credential.helper= -c http.extraHeader= -c http.followRedirects=false fetch', WORKFLOW)
        self.assertIn('test "$(git rev-parse FETCH_HEAD)" = "$revision"', WORKFLOW)

    def test_verify_kit_before_offline_build(self):
        revision, = re.findall("^REVISION = '([a-f0-9]{40})'", HELPER, re.M)
        manifest, = re.findall("^MANIFEST = '([a-f0-9]{64})'", HELPER, re.M)
        self.assertIn('REVISION: ' + revision, WORKFLOW)
        self.assertLess(WORKFLOW.index('--fetch'), WORKFLOW.index('--stage'))
        self.assertLess(WORKFLOW.index('--stage'), WORKFLOW.index(manifest + '  SHA256SUMS'))
        self.assertLess(WORKFLOW.index(manifest), WORKFLOW.index('sha256sum --strict -c SHA256SUMS'))
        self.assertLess(WORKFLOW.index('sha256sum --strict -c SHA256SUMS'), WORKFLOW.index('rebuild_public.sh'))
        self.assertIn('test -z "$(ls -A)"', WORKFLOW)
        self.assertIn('bash "$RUNNER_TEMP/kit/rebuild_public.sh" "$RUNNER_TEMP/kit" "$RUNNER_TEMP/rust.tar.xz"', WORKFLOW)
        self.assertIn('hosted-linux-namespace.sh prepare', WORKFLOW)
        self.assertIn('hosted-linux-namespace.sh" cleanup', WORKFLOW)

    @unittest.skipUnless(shutil.which('bash'), 'requires Bash')
    def test_bash_steps(self):
        blocks = re.findall(r'^        run: \|\n((?:          .*\n|\n)+)', WORKFLOW, re.M)
        self.assertEqual(len(blocks), 4)
        for block in blocks:
            subprocess.run(['bash', '-n'], input=textwrap.dedent(block), text=True, check=True)


if __name__ == '__main__':
    unittest.main()
