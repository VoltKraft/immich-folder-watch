"""Remove the selected colliding member from a live mirror while both server assets stay active."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import duplicate_names as d
import upload_new_stop as watch


def trial(worker, area, peer):
    root, profile = area/'mirror', area/'profile'
    root.mkdir()
    photo = root/d.NAME
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    argv = [str(worker),'--profile',str(profile)]
    def call(command, draft=None):
        child = subprocess.run([*argv,command], input=json.dumps(draft) if draft else None, capture_output=True,
                               encoding='utf-8',timeout=40,env=env)
        assert d.download_order.KEY not in child.stdout+child.stderr
        assert child.returncode in (0,1), (command, child.returncode, child.stderr)
        return json.loads(child.stdout)
    peer.assets[d.B]['album'] = None
    call('save',d.settings(call('describe'),root,peer))
    with watch.monitoring(argv,env) as (proc, queue):
        def passes(last_page):
            at = len(peer.pages)
            return watch.wait_report(queue,lambda r:peer.pages[at:].count(last_page) >= 4,timeout=45)
        first = passes(2)
        assert not first['failed'] and photo.read_bytes() == peer.assets[d.A]['bytes']
        old, clock = d.state(profile)
        identity = photo.stat()
        peer.assets[d.B]['album'] = d.ALBUM
        before = passes(3)
        assert not before['failed'] and d.state(profile) == (old,clock) and (photo.stat().st_ino == identity.st_ino)
        start = len(peer.requests)
        peer.assets[d.A]['album'] = None
        after = passes(2)
        recovered = list((root/'.ifw-internal-album-removals').glob('*/'+d.NAME))
        rows, after_clock = d.state(profile)
        assert after['failed'] and not (after['uploaded'] or after['downloaded'] or after['pending'])
        assert not recovered and photo.read_bytes() == peer.assets[d.A]['bytes'] and os.path.samestat(photo.stat(),identity)
        assert (rows,after_clock) == (old,clock) and d.B not in peer.requests[start:] and not peer.mutations
        assert watch.stop(proc) == 0
    before_restart = len(peer.requests)
    restart = call('scan')
    assert restart['failed'] and not (restart['pending'] or restart['uploaded'] or restart['downloaded'])
    assert d.state(profile) == (rows,after_clock) and not peer.requests[before_restart:]
    assert photo.read_bytes() == peer.assets[d.A]['bytes'] and os.path.samestat(photo.stat(),identity)
    assert not peer.mutations and not any(r['trashed'] for r in peer.assets.values())
    assert (root/d.CONTROL_NAME).read_bytes() == peer.assets[d.CONTROL]['bytes']
    return dict(workerSha256=d.digest(worker.read_bytes()), mappedBefore=old[d.NAME], mappedAfter=rows[d.NAME],
                stillInAlbum=d.B, activeOriginals={k:d.digest(r['bytes']) for k,r in peer.assets.items()},
                retainedFileId=photo.stat().st_ino, recoveryFiles=len(recovered), originalRequests=peer.requests[start:],
                mutations=peer.mutations, live={k:after[k] for k in ('unchanged','failed','downloaded','uploaded')},
                restart={k:restart[k] for k in ('unchanged','failed','downloaded','uploaded')})


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker',type=Path)
    args=parser.parse_args()
    with d.running_peer() as peer, tempfile.TemporaryDirectory() as work:
        print(json.dumps(trial(args.worker.resolve(strict=True),Path(work),peer),indent=2))
