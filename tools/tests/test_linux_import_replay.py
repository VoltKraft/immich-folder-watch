"""Check the package binding and the limited migration evidence sent to Actions."""
import json
from pathlib import Path
import re
import runpy
import subprocess
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = '.github/workflows/rust-linux-import-replay.yaml'
SOURCE = (ROOT / WORKFLOW).read_text()
receipt = runpy.run_path(str(ROOT / 'tools/rust-qa/prototype/shipping-handover/import_receipt.py'))['receipt']


class ProfileReplayTests(unittest.TestCase):
    def test_only_the_original_package_runs(self):
        trigger, jobs = SOURCE.split('\njobs:\n')
        self.assertIn('branches: [rewrite/rust]', trigger)
        self.assertIn(f"      - '{WORKFLOW}'", trigger)
        self.assertIn("if: github.ref == 'refs/heads/rewrite/rust'", jobs)
        self.assertNotIn(': write', SOURCE)
        self.assertIn('persist-credentials: false', jobs)
        revision = re.search(r'CANDIDATE: ([0-9a-f]{40})', jobs)[1]
        manifest = (ROOT / 'docs/rust/candidate-archives.sha256').read_text()
        name = f'rust-portable-x86_64-{revision}.zip'
        digest, = [line.split()[0] for line in manifest.splitlines() if line.endswith('  '+name)]
        self.assertIn('actions/artifacts/16629020869/zip', jobs)
        self.assertLess(jobs.index(digest), jobs.index('unzip '))
        self.assertLess(jobs.index('grep -Fx "$CANDIDATE" REVISION.txt'), jobs.index('--import-profile'))
        self.assertIn('--hosted-runtime "$PLATFORM"', jobs)
        self.assertIn('path: receipt.json', jobs)
        self.assertNotIn('path: results', jobs)
        blocks = re.findall(r'^        run: \|\n((?:          .*\n|\n)+)', jobs, re.M)
        self.assertEqual(len(blocks), 4)
        for block in blocks:
            subprocess.run(['bash', '-n'], text=True, input=textwrap.dedent(block), check=True)

    def test_round_trip_rejects_lost_state_and_excludes_private_data(self):
        inputs = dict(desktopSha256='a', workerSha256='b', signature='s', ostree='o',
                      platform={'commit': 'c'}, glCommit='g')
        first = dict(asset_id='shipping-id', path='private')
        second = dict(asset_id='rust-id')
        result = dict(before=dict(sync_entries=[first]), importedAfterRestart=dict(sync_entries=[first, second]),
                      returnedRows=dict(sync_entries=[first, second]), ordinaryUploadBodies=['a', 'b'],
                      identicalRepeat=True, refusedSecondCopy=True, refusedScanAfterReinstall=True,
                      refusedOtherRuntimeAfterUninstall=True, interruptedRenameRecovered=True,
                      occupiedDestinationPreserved=True, refusedAfterDonorChanged=True,
                      shippingReopenedPostTransferRows=True, rejections=dict(running='private', installedAfterQuit=True,
                      configuredWithoutDatabase=True, quarantinedDatabase=True, writableAncestor=True),
                      directoryFlushes=dict(rejectedFlushes=['private'] * 6, resumedSameDirectory=True, claimUnchanged=True),
                      gnome=dict(guiSha256='a', workerSha256='b', sessions=[dict(exit=0)] * 2,
                                 gnome='GNOME Shell 46.0', protocol='Wayland'))
        report = dict(completed=True, apphost='exe', desktopSessions=['private'] * 2, importProfile=result)
        self.assertNotIn('private', json.dumps(receipt(inputs, report)))
        for key, value in (('returnedRows', result['before']), ('refusedOtherRuntimeAfterUninstall', False),
                           ('ordinaryUploadBodies', ['a', 'a']), ('interruptedRenameRecovered', False)):
            with self.subTest(key=key), self.assertRaises(AssertionError):
                receipt(inputs, dict(report, importProfile=dict(result, **{key: value})))
