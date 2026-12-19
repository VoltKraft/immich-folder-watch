"""Check both uploads when a replacement is edited during a two-folder deletion hold.

Run on Linux in a private loopback-only namespace. Two distinct album assets
retain the first upload and its edit. The original moves to the second album.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from email import policy
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from live_tombstone_replacement import (
    ALBUMS, ASSET, LOCAL, NAME, NEW, REMOTE, AlbumPeer, compile_oracle, donor_copy,
    mappings, now, photo, private_environment, running_peer, settings, sha, snapshot, stopped,
)
from download_order import KEY


# A separate JPEG comment gives the second upload independent bytes and size.
EDITED = LOCAL[:2] + b'\xff\xfe\x00\x06edit' + LOCAL[2:]
EDIT = 'edited-' + NAME


class EditPeer(AlbumPeer):
    """Retain both versions, assigning a new ID only to the edited bytes."""
    def do_POST(self):
        if self.path != '/api/assets':
            return super().do_POST()
        msg = BytesParser(policy=policy.default).parsebytes(
            b'Content-Type: ' + self.headers['Content-Type'].encode() + b'\r\n\r\n' + self.body())
        parts = {p.get_param('name', header='content-disposition'): p for p in msg.iter_parts()}
        item = parts['assetData']
        data = item.get_payload(decode=True)
        name = item.get_filename()
        peer = self.server
        peer.mutations.append(['POST', name, hashlib.sha256(data).hexdigest()])
        key = {LOCAL: NEW, EDITED: EDIT}.get(data)
        if (self.headers.get('x-api-key') != KEY or key is None or key in peer.assets
                or peer.allowed_uploads.get(name) != (data, 'summer')):
            return self.reply(409, {})
        peer.upload_times[key] = now()
        peer.assets[key] = dict(album=None, name=name, bytes=data, trashed=False,
                                created=parts['fileCreatedAt'].get_content().strip(),
                                modified=parts['fileModifiedAt'].get_content().strip())
        self.reply(201, {'id': key, 'status': 'created'})


def trial(home, worker, peer, order, shipping, late, control):
    env = private_environment(home)

    def call(*args, draft=None):
        p = subprocess.run([worker, *args], env=env, input=json.dumps(draft).encode() if draft else b'',
                           capture_output=True, timeout=30)
        assert not p.returncode, (args[0], p.returncode)
        return json.loads(p.stdout)

    seed = home/'seed'
    donor = home/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    roots = {title: home/title for title in order}
    for path in roots.values():
        path.mkdir()
    peer.albums = ALBUMS.copy()
    peer.requests = []
    peer.upload_times = {}
    peer.assets = {ASSET: dict(photo('summer', NAME, ASSET), bytes=REMOTE)}
    initial = ('--profile', seed)
    draft = settings(call(*initial, 'describe'), roots['Summer'], peer)
    draft['sources'] = [dict(mode='sync', path=str(roots[s]), albumName=s, extensions=['.jpg']) for s in order]
    call(*initial, 'save', draft=draft)
    assert call(*initial, 'scan')['downloaded'] == 1
    source, target = roots['Summer']/NAME, roots['Winter']/NAME
    assert source.read_bytes() == REMOTE and peer.originals == [ASSET] and not peer.mutations
    source.rename(home/'former.jpg')
    peer.assets[ASSET]['album'] = None if late else 'winter'
    peer.originals.clear()
    peer.requests.clear()
    peer.events.clear()
    expiry = now() + timedelta(seconds=60)
    old, mark = donor_copy(seed/'active', donor, expiry)
    original = snapshot(donor)
    if shipping:
        active = home/'reference'
        shutil.copytree(donor, active)
        command = [*shipping, active/'config.yaml', active/'sync-state.db']
    else:
        offer = call('select-profile', '--offer-import')['importOffer']
        profile = Path(offer['destination'])
        result = call('--profile', profile, 'import-legacy', donor, '--expect-offer', offer['token'])
        assert not result['alreadyImported']
        active = profile/'active'
        assert [s['albumName'] for s in call('describe')['sources']] == order
        command = [worker, 'watch']
    assert stopped(active) == ([old], mark)
    assert LOCAL != REMOTE
    source.write_bytes(LOCAL)
    inode = source.stat().st_ino
    peer.allowed_uploads = {NAME: (LOCAL, 'summer')}
    polls = []
    peer.after_listing = lambda key: polls.append((key, now()))
    label = 'shipping' if shipping else 'rust'

    def state():
        return mappings(active, roots, old['account_scope'])

    def committed(key):
        return any(r['asset_id'] == key and r['status'] == 0 for r in state()['rows'])

    def pulls(since):
        return {key: sum(album == key and stamp > since for album, stamp in polls) for key in ALBUMS}

    with subprocess.Popen(command, env=env, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, text=True) as child:
        try:
            def wait_for(predicate, seconds):
                end = time.monotonic() + seconds
                while not predicate():
                    assert child.poll() is None and time.monotonic() < end, (
                        label, order, child.poll(), state(), peer.mutations, peer.originals)
                    time.sleep(.1)

            wait_for(lambda: peer.assets.get(NEW, {}).get('album') == 'summer' and committed(NEW), 25)
            first = state()
            if late:
                assert not peer.requests and not target.exists()
                peer.assets[ASSET]['album'] = 'winter'
            visible = now()
            wait_for(lambda: min(pulls(visible).values()) >= 2, 32)
            before = state()
            print(label, order, 'originals before edit', peer.originals, file=sys.stderr, flush=True)
            peer.allowed_uploads = {NAME: (EDITED, 'summer')}
            edited = now()
            source.write_bytes(EDITED)
            if control:
                wait_for(lambda: (expiry - now()).total_seconds() <= 2, 70)
                assert now() < expiry and EDIT not in peer.upload_times
                assert state() == before and not peer.originals and not target.exists()
                assert min(pulls(edited).values()) >= 2
            wait_for(lambda: peer.assets.get(EDIT, {}).get('album') == 'summer' and committed(EDIT), 25)
            after = state()
            print(label, order, 'edited row committed', (expiry - peer.upload_times[EDIT]).total_seconds(),
                  'seconds before expiry', file=sys.stderr, flush=True)
            observed = now()
            assert (observed >= expiry) == control and child.poll() is None
            wait_for(lambda: min(pulls(expiry).values()) >= 2 and committed(ASSET), 90)
            checked = state()
            child.communicate('stop\n', timeout=18)
            assert child.returncode == 0, (label, child.returncode)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()

    assert snapshot(donor) == original and (home/'former.jpg').read_bytes() == REMOTE
    assert peer.assets[ASSET]['album'] == 'winter' and peer.assets[ASSET]['bytes'] == REMOTE
    assert source.read_bytes() == EDITED and source.stat().st_ino == inode
    assert not target.exists() or target.read_bytes() == REMOTE
    assert peer.upload_times[NEW] < edited < expiry and edited < peer.upload_times[EDIT]
    assert (peer.upload_times[EDIT] >= expiry) == control
    assert peer.originals == [ASSET] and peer.requests[0][1] >= expiry and target.read_bytes() == REMOTE
    assert [key for key, stamp in peer.requests] == peer.originals
    expected = []
    for key, data in ((NEW, LOCAL), (EDIT, EDITED)):
        assert peer.assets[key]['album'] == 'summer' and peer.assets[key]['bytes'] == data
        expected.extend([['POST', NAME, hashlib.sha256(data).hexdigest()],
                         ['PUT', '/api/albums/summer/assets', {'ids': [key]}]])
    assert peer.mutations == expected, peer.mutations
    assert state() == checked
    for report, key in ((first, NEW), (before, NEW), (after, EDIT), (checked, EDIT)):
        row, = [r for r in report['rows'] if r['album_name'] == 'Summer']
        assert row['asset_id'] == key and row['rowid'] == old['rowid']
        assert row['status'] == row['direction'] == 0
    winter, = [r for r in checked['rows'] if r['album_name'] == 'Winter']
    assert winter['asset_id'] == ASSET and winter['direction'] == 1 and winter['status'] == 0
    return dict(order=order, marked=mark, expires=expiry.isoformat(), edited=edited.isoformat(),
                requested=peer.requests[0][1].isoformat(), editDelayed=control,
                observed=observed.isoformat(), originals=peer.originals,
                uploads={k: v.isoformat() for k, v in peer.upload_times.items()},
                before=before, committed=after, after=checked, mutations=peer.mutations,
                donorRetained=True, replacementInodePreserved=True, summerSha256=sha(source), winterSha256=sha(target))


def run(worker, order, command, late, control):
    with tempfile.TemporaryDirectory() as tmp, running_peer(EditPeer) as peer:
        return trial(Path(tmp), worker, peer, order, command, late, control)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--sdk', type=Path, required=True)
    parser.add_argument('--signed-package', type=Path, required=True)
    parser.add_argument('--control', action='store_true', help='Require the delayed second upload at 98a2b39f.')
    parser.add_argument('--late', action='store_true', help='Publish the old ID after the replacement is mapped.')
    args = parser.parse_args()
    if not __debug__ or {n for _, n in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace with assertions enabled.')
    worker = args.worker.resolve(strict=True)
    result = dict(workerSha256=sha(worker), control=args.control, late=args.late, cases=[])
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=4) as pool:
        signed, result['signedAssemblies'] = compile_oracle(
            args.sdk.resolve(), args.signed_package.resolve(), Path(tmp)/'observer')
        trials = [{label: pool.submit(run, worker, order, cmd, args.late, args.control and cmd is None)
                   for label, cmd in [('rust', None), ('shipping', signed)]}
                  for order in (['Summer', 'Winter'], ['Winter', 'Summer'])]
        result['cases'] = [{k: v.result() for k, v in pair.items()} for pair in trials]
    print(json.dumps(result, indent=2))
