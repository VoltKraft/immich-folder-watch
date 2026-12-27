"""Observe an edit after the original is reattached by a duplicate upload.

Use a private Linux namespace with loopback only. Exercise both source
orders against the signed .NET worker and the extracted Rust worker.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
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
    ALBUMS, ASSET, NAME, REMOTE, compile_oracle, donor_copy,
    mappings, now, photo, private_environment, running_peer, settings, sha, snapshot, stopped,
)
from download_order import KEY
from live_replacement_edit import EDIT, EDITED, EditPeer


class DuplicatePeer(EditPeer):
    """Reuse the unassigned asset on a byte-for-byte match."""
    def do_POST(self):
        peer = self.server
        if self.path != '/api/assets' or ASSET in peer.upload_times:
            return super().do_POST()
        msg = BytesParser(policy=policy.default).parsebytes(
            b'Content-Type: ' + self.headers['Content-Type'].encode() + b'\r\n\r\n' + self.body())
        item, = (p for p in msg.iter_parts() if p.get_param('name', header='content-disposition') == 'assetData')
        data = item.get_payload(decode=True)
        name = item.get_filename()
        peer.mutations.append(['POST', name, hashlib.sha256(data).hexdigest()])
        original = peer.assets[ASSET]
        if (self.headers.get('x-api-key') != KEY or name != NAME or data != original['bytes']
                or original['album'] is not None or original['trashed']):
            return self.reply(409, {})
        peer.upload_times[ASSET] = now()
        self.reply(201, {'id': ASSET, 'status': 'duplicate'})


def trial(home, worker, peer, order, shipping, control):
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
    peer.assets[ASSET]['album'] = None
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
    assert EDITED != REMOTE
    source.write_bytes(REMOTE)
    inode = source.stat().st_ino
    peer.allowed_uploads = {NAME: (REMOTE, 'summer')}
    polls = []
    peer.after_listing = lambda key: polls.append((key, now()))
    label = 'shipping' if shipping else 'rust'

    def state():
        return mappings(active, roots, old['account_scope'])

    def committed(key):
        return any(r['asset_id'] == key and r['status'] == 0 for r in state()['rows'])

    def pulls(since):
        return {key: sum(album == key and stamp > since for album, stamp in polls) for key in ALBUMS}

    @contextmanager
    def watch():
        with subprocess.Popen(command, env=env, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, text=True) as child:
            def wait_for(predicate, seconds):
                end = time.monotonic() + seconds
                while not predicate():
                    assert child.poll() is None and time.monotonic() < end, (
                        label, order, child.poll(), state(), peer.mutations, peer.originals)
                    time.sleep(.1)
            try:
                yield wait_for
                child.communicate('stop\n', timeout=18)
                assert child.returncode == 0, (label, child.returncode)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()

    with watch() as wait:
        wait(lambda: peer.assets[ASSET]['album'] == 'summer' and committed(ASSET), 25)
        assigned = now()
        wait(lambda: min(pulls(assigned).values()) >= 2, 42)
        before = state()
        assert not peer.requests and not target.exists() and now() < expiry
        peer.allowed_uploads = {NAME: (EDITED, 'summer')}
        edited = now()
        source.write_bytes(EDITED)
        if control:
            wait(lambda: (expiry - now()).total_seconds() <= 2, 70)
            assert now() < expiry and EDIT not in peer.upload_times
            assert state() == before and not peer.originals and not target.exists()
            assert min(pulls(edited).values()) >= 2
        wait(lambda: peer.assets.get(EDIT, {}).get('album') == 'summer' and committed(EDIT), 32)
        after = state()
        observed = now()
        print(label, order, 'seconds before expiry', (expiry - peer.upload_times[EDIT]).total_seconds(),
              file=sys.stderr, flush=True)
        assert (observed >= expiry) == control
        wait(lambda: min(pulls(expiry).values()) >= 2, 100)
        checked = state()

    assert state() == checked == after
    with watch() as wait:
        restarted = now()
        wait(lambda: min(pulls(restarted).values()) >= 2 and (now() - restarted).total_seconds() > 5, 42)

    assert state() == checked
    assert snapshot(donor) == original and (home/'former.jpg').read_bytes() == REMOTE
    assert source.read_bytes() == EDITED and source.stat().st_ino == inode
    assert not target.exists() and not peer.originals and not peer.requests
    assert peer.upload_times[ASSET] < edited < expiry and edited < peer.upload_times[EDIT]
    assert (peer.upload_times[EDIT] >= expiry) == control
    expected = []
    assert set(peer.assets) == {ASSET, EDIT}
    for key, data, report in ((ASSET, REMOTE, before), (EDIT, EDITED, after)):
        asset = peer.assets[key]
        assert asset['album'] == 'summer' and asset['bytes'] == data and not asset['trashed']
        expected.extend([['POST', NAME, hashlib.sha256(data).hexdigest()],
                         ['PUT', '/api/albums/summer/assets', {'ids': [key]}]])
        row, = report['rows']
        assert row['album_name'] == 'Summer' and row['asset_id'] == key and row['rowid'] == old['rowid']
        assert row['status'] == row['direction'] == 0
        assert mark < row['last_synchronized_at_utc'] <= report['clock']
    assert after['clock'] > before['clock']
    assert peer.mutations == expected, peer.mutations
    return dict(order=order, marked=mark, expires=expiry.isoformat(), edited=edited.isoformat(),
                editDelayed=control, observed=observed.isoformat(), originals=peer.originals,
                uploads={k: v.isoformat() for k, v in peer.upload_times.items()},
                before=before, committed=after, reopened=state(), mutations=peer.mutations,
                donorRetained=True, replacementInodePreserved=True, summerSha256=sha(source),
                originalSha256=sha(home/'former.jpg'))


def run(worker, order, command, control):
    with tempfile.TemporaryDirectory() as tmp, running_peer(DuplicatePeer) as peer:
        return trial(Path(tmp), worker, peer, order, command, control)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--sdk', type=Path, required=True)
    parser.add_argument('--signed-package', type=Path, required=True)
    parser.add_argument('--control', action='store_true', help='Require the delayed second upload at 11ed12c4.')
    args = parser.parse_args()
    if not __debug__ or {n for _, n in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace with assertions enabled.')
    worker = args.worker.resolve(strict=True)
    result = dict(workerSha256=sha(worker), control=args.control, cases=[])
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=4) as pool:
        signed, result['signedAssemblies'] = compile_oracle(
            args.sdk.resolve(), args.signed_package.resolve(), Path(tmp)/'observer')
        trials = [{label: pool.submit(run, worker, order, cmd, args.control and cmd is None)
                   for label, cmd in [('rust', None), ('shipping', signed)]}
                  for order in (['Summer', 'Winter'], ['Winter', 'Summer'])]
        result['cases'] = [{k: v.result() for k, v in pair.items()} for pair in trials]
    print(json.dumps(result, indent=2))
