"""Remove the last album membership under a recursive upload-and-remove inbox.

Run in a private loopback-only Bubblewrap session on Linux. Use --control
to require the unintended upload and unlink seen with 11ed12c4. The normal
run requires the original or edit to survive two scans by fresh processes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from account_tombstones import ASSET, private_environment, stopped
from checkpoint import sha
from duplicate_album_titles import photo, running_peer, settings
from large_sync_inventory import LOCAL, REMOTE
from overlap_delete import source
from overlap_tombstone import CleanupPeer, Y, Y_DIGEST, Y_ID


def trial(home, worker, peer, *, inbox_first, edited, control):
    profile, inbox = home/'profile', home/'inbox'
    active, mirror = profile/'active', inbox/'mirror'
    x, y = mirror/'x.jpg', inbox/'y.jpg'
    env = private_environment(home)

    def call(verb, draft=None):
        run = subprocess.run([worker, '--profile', profile, verb], env=env, capture_output=True,
                             input=json.dumps(draft).encode() if draft else b'', timeout=40)
        assert run.returncode in (0, 1), (verb, run.returncode)
        result = json.loads(run.stdout)
        assert run.returncode == int(bool(result.get('failed'))), (verb, run.returncode)
        return result

    peer.albums = {'summer': 'Summer'}
    peer.assets = {ASSET: dict(photo('summer', x.name, ASSET), bytes=REMOTE)}
    sources = [source(mirror, 'sync', 'Summer'), source(inbox, 'uploadAll', remove=True)]
    if inbox_first:
        sources.reverse()
    draft = settings(call('describe'), mirror, peer)
    call('save', dict(draft, sources=sources))
    saved = call('describe')['sources']
    assert [s['path'] for s in saved] == [s['path'] for s in sources]
    parent, child = saved if inbox_first else reversed(saved)
    assert parent['mode'] == 'uploadAll' and parent['includeSubdirectories'] and parent['deleteAfterUpload']
    assert child['mode'] == 'sync' and child['albumName'] == 'Summer'
    initial = call('scan')
    assert initial['downloaded'] == 1 and not (initial['uploaded'] or initial['failed']), initial
    assert peer.originals == [ASSET] and x.read_bytes() == REMOTE and not peer.mutations
    (prior,), clock = stopped(active)
    assert prior['status'] == 0 and prior['asset_id'] == ASSET and prior['album_name'] == 'Summer'
    assert prior['source_path'] == str(mirror) and prior['relative_path'] == x.name

    # Keep the album accessible and fully listed. Only its last member leaves.
    peer.assets[ASSET]['album'] = None
    if edited:
        x.write_bytes(LOCAL)
    local = LOCAL if edited else REMOTE
    identity, digest = x.stat(), sha(x)
    assert digest == hashlib.sha256(local).hexdigest()
    y.write_bytes(Y)
    # A refused upload could conceal a subsequent unlink in the control.
    peer.allowed_uploads = {x.name: (local, None), y.name: (Y, None)}
    peer.inbox_file, peer.before_cleanup = y, []
    expected = [['POST', y.name, Y_DIGEST]]
    verified = [Y_ID]
    if control:
        expected.append(['POST', x.name, digest])
        verified.append('uploaded-x.jpg')
    observations = []
    for restart in range(1 if control else 2):
        peer.events.clear()
        peer.originals.clear()
        report = call('scan')
        rows, current = stopped(active)
        assert {k for kind, k in peer.events if kind == 'list'} == {'summer'}, peer.events
        assert report['downloaded'] == report['pending'] == 0, report
        assert report['failed'] == len(report['errors']) == 1, report
        assert str(x) in report['errors'][0] and 'local original retained' in report['errors'][0], report
        assert report['uploaded'] == (0 if restart else len(expected)), (report, peer.mutations)
        assert sorted(peer.mutations) == sorted(expected), peer.mutations
        assert sorted(peer.originals) == ([] if restart else sorted(verified)), peer.originals
        assert peer.before_cleanup == [True] and not y.exists() and peer.assets[Y_ID]['bytes'] == Y
        assert peer.assets[ASSET]['bytes'] == REMOTE and set(peer.assets) == {ASSET, *verified}
        assert all(not a['trashed'] and a['album'] is None for a in peer.assets.values())
        assert rows == [prior] and current == report['lastSuccessfulSync'] and current > clock
        if control:
            assert not x.exists() and peer.assets['uploaded-x.jpg']['bytes'] == local
        else:
            assert x.read_bytes() == local and x.stat().st_ino == identity.st_ino
            assert x.stat().st_mtime_ns == identity.st_mtime_ns
            assert not restart or current == observations[0]['clock']
        observations.append(dict(restart=bool(restart), retained=x.exists(), originalRequests=peer.originals.copy(),
                                 uploaded=report['uploaded'], errors=report['errors'], clock=current,
                                 priorMappingRetained=rows == [prior]))
    return dict(inboxFirst=inbox_first, edited=edited, localSha256=digest, previousClock=clock,
                remoteSha256=hashlib.sha256(REMOTE).hexdigest(), verifiedBeforeCleanup=Y_DIGEST,
                mutations=peer.mutations, observations=observations)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--control', action='store_true', help='Require the cleanup failure at 11ed12c4.')
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace with assertions enabled.')
    worker = args.worker.resolve(strict=True)
    cases = []
    for changed in (False, True):
        for first in (False, True):
            with tempfile.TemporaryDirectory() as tmp, running_peer(CleanupPeer) as server:
                cases.append(trial(Path(tmp), worker, server, inbox_first=first,
                                   edited=changed, control=args.control))
    print(json.dumps(dict(workerSha256=sha(worker), control=args.control, cases=cases), indent=2))
