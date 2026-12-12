"""Retain only package identities and verified outcomes from the private round trip."""
from hashlib import sha256
import json
from pathlib import Path
import sys


def receipt(inputs, report):
    result = report['importProfile']
    gui = result['gnome']
    assert report['completed'] and len(report['desktopSessions']) == 2
    assert gui['guiSha256'] == inputs['desktopSha256'] and gui['workerSha256'] == inputs['workerSha256']
    assert len(gui['sessions']) == 2 and all(s['exit'] == 0 for s in gui['sessions'])
    before = result['before']['sync_entries']
    after = result['importedAfterRestart']
    assert len(before) == 1 and after['sync_entries'][:1] == before
    assert [row['asset_id'] for row in after['sync_entries']] == ['shipping-id', 'rust-id']
    assert result['returnedRows'] == after
    assert len(set(result['ordinaryUploadBodies'])) == len(result['ordinaryUploadBodies']) == 2
    checks = ('identicalRepeat', 'refusedSecondCopy', 'refusedScanAfterReinstall', 'refusedOtherRuntimeAfterUninstall',
              'interruptedRenameRecovered', 'occupiedDestinationPreserved', 'refusedAfterDonorChanged',
              'shippingReopenedPostTransferRows')
    assert all(result[key] is True for key in checks)
    refusals = ('running', 'installedAfterQuit', 'configuredWithoutDatabase', 'quarantinedDatabase', 'writableAncestor')
    assert all(result['rejections'][key] for key in refusals)
    flushes = result['directoryFlushes']
    assert len(flushes['rejectedFlushes']) == 6 and flushes['resumedSameDirectory'] and flushes['claimUnchanged']
    return dict(sha256={key: inputs[key] for key in ('desktopSha256', 'workerSha256', 'signature', 'ostree')},
                platform=inputs['platform']['commit'], gl=inputs['glCommit'], shippingApphost=report['apphost'],
                gnome=gui['gnome'], protocol=gui['protocol'], rustStarts=len(gui['sessions']),
                shippingStarts=len(report['desktopSessions']), mappings=[len(x['sync_entries']) for x in
                (result['before'], after, result['returnedRows'])], passed=checks, refused=refusals,
                uploads=len(result['ordinaryUploadBodies']), recoveredFlushFailures=len(flushes['rejectedFlushes']))


if __name__ == '__main__':
    area = Path(sys.argv[1])
    raw = (area / 'result.json').read_bytes()
    summary = receipt(json.loads((area / 'inputs.json').read_bytes()), json.loads(raw))
    print(json.dumps(dict(summary, reportSha256=sha256(raw).hexdigest()), indent=2))
