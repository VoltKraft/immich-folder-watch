"""Migrate a second older Rust album while the first album changes title in Immich."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import tempfile

from album_separator import albums, native_id, setup
from upload_new_stop import monitoring, stop, wait_report


def verify(worker, previous, area, control):
    a, b = r'Family\2026', r'Travel\2026'
    old_a, old_b = (s.replace('\\', '_') for s in (a, b))
    with setup(previous, area) as (profile, mirror, peer, scan):
        peer.albums = {'album-a': a, 'album-b': b}
        peer.assets = {k: albums.photo('album-' + k, 'photo.jpg', k) for k in ('a', 'b')}
        donor = scan()
        assert donor['downloaded'] == 2 and not donor['failed'], donor
        initial, clock = albums.state(profile)
        ids = {folder: [native_id(mirror / folder), native_id(mirror / folder / 'photo.jpg')]
               for folder in (old_a, old_b)}
        occupied = mirror / b
        occupied.mkdir()
        marker = occupied / 'independent.txt'
        marker.write_bytes(b'preserve this independent directory')
        marker_id = native_id(marker)
        private_album = mirror / 'Personal notes'
        private_album.mkdir()
        private_id = native_id(private_album)
        env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
        env['NO_PROXY'] = '127.0.0.1'
        with monitoring([str(worker), '--profile', str(profile)], env) as (proc, reports):
            def settle(refused):
                reads = peer.album_reads
                report = wait_report(reports, lambda r: peer.album_reads >= reads + 6
                                     and bool(r['failed']) == refused and not r['pending'], timeout=40)
                return {k: report[k] for k in ('downloaded', 'uploaded', 'failed', 'pending', 'errors')}

            first = settle(True)
            current, current_clock = albums.state(profile)
            assert current[a + '/photo.jpg'] == initial[old_a + '/photo.jpg']
            assert current[old_b + '/photo.jpg'] == initial[old_b + '/photo.jpg'] and current_clock == clock
            assert native_id(marker) == marker_id
            peer.albums = {'album-a': 'Renamed', 'album-b': b}
            parked = area / 'parked'
            occupied.rename(parked)
            last = settle(control)
            stop(proc)
        final, final_clock = albums.state(profile)
        paths = (a, old_b) if control else ('Renamed', b)
        assert {k: r[1] for k, r in final.items()} == {s + '/photo.jpg': k for s, k in zip(paths, ('a', 'b'))}, final
        for folder, old, asset in zip(paths, (old_a, old_b), ('a', 'b')):
            local = mirror / folder / 'photo.jpg'
            assert [native_id(local.parent), native_id(local)] == ids[old]
            assert local.read_bytes() == peer.assets[asset]['bytes']
        assert final[paths[1] + '/photo.jpg'] == initial[old_b + '/photo.jpg']
        assert not peer.mutations and native_id(parked / marker.name) == marker_id
        assert native_id(private_album) == private_id and not list(private_album.iterdir())
        requests = Counter(peer.originals)
        assert requests['a'] >= 2 and requests['b'] == (1 if control else 2), requests
        if not control:
            restarted = scan(worker)
            assert not any(restarted[k] for k in ('failed', 'pending', 'uploaded', 'downloaded'))
            assert albums.state(profile) == (final, final_clock) and Counter(peer.originals) == requests and not peer.mutations
        return dict(control=control, initial=initial, blocked=first, afterRename=last, final=final,
                    fileAndDirectoryIds=ids, originalRequests=dict(requests), mutations=peer.mutations)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous-worker', type=Path, required=True)
    parser.add_argument('--control', action='store_true', help='observe the intermediate worker with a global rename guard')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as name:
        print(json.dumps(verify(args.worker.resolve(strict=True), args.previous_worker.resolve(strict=True),
                                Path(name), args.control), indent=2))
