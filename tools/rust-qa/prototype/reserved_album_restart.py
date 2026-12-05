"""Verify a cold library restart when a second album takes an existing folder's name."""
import json
import os
import subprocess

import duplicate_album_titles as albums


def verify(worker, home):
    profile, media = home / 'cold-profile', home / 'cold-mirror'
    media.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'

    def run(verb, draft=None):
        p = subprocess.run([worker, '--profile', profile, verb], env=env, input=json.dumps(draft), text=True,
                           capture_output=True, timeout=60)
        assert albums.download_order.KEY not in p.stdout + p.stderr
        outcome = json.loads(p.stdout)
        assert p.returncode == int(bool(outcome.get('failed'))), (verb, p.returncode, outcome)
        return outcome

    with albums.running_peer() as peer:
        family_seed = 'known-family-photo'
        peer.albums[albums.FAMILY] = 'Family'
        peer.assets[family_seed] = albums.photo(albums.FAMILY, 'seed.jpg', family_seed)
        run('save', albums.settings(run('describe'), media, peer))
        assert run('scan')['downloaded'] == 2
        initial, _ = albums.state(profile)
        old_path = media / 'Holiday/first.jpg'
        old_directory, old_file = old_path.parent.stat(), old_path.stat()
        local = media / 'Holiday/pending.jpg'
        local.write_bytes(b'photo taken while the app was closed')
        peer.allowed_uploads[local.name] = (local.read_bytes(), albums.LEFT)
        albums.introduce_conflict(peer, other_title='Holiday')
        peer.albums[albums.LEFT] = '.ifw-internal-test'
        phases = []
        for launch in range(2):
            report = run('scan')
            rows, clock = albums.state(profile)
            kept = {**albums.BEFORE, **albums.UNRELATED, 'Family/seed.jpg': family_seed}
            albums.verify_files(media, peer, rows, kept)
            assert report['failed'] and report['downloaded'] == (2 if launch == 0 else 0)
            assert not peer.mutations and not (media / 'Holiday/second.jpg').exists()
            assert all(rows[name] == row for name, row in initial.items())
            assert os.path.samestat(old_directory, old_path.parent.stat()) and os.path.samestat(old_file, old_path.stat())
            phases.append(dict(rows=rows, clock=clock, downloaded=report['downloaded']))
        assert phases[0]['clock'] == phases[1]['clock'] and local.read_bytes() == peer.allowed_uploads[local.name][0]
        peer.albums.update({albums.LEFT: 'Holiday', albums.RIGHT: 'Guest'})
        report = run('scan')
        assert not report['failed'] and report['downloaded'] == report['uploaded'] == 1, report
        uploaded = 'uploaded-' + local.name
        assert peer.mutations == [['POST', local.name, albums.duplicate_names.digest(local.read_bytes())],
                                  ['PUT', '/api/albums/' + albums.LEFT + '/assets', {'ids': [uploaded]}]], peer.mutations
        after, _ = albums.state(profile)
        assert after['Holiday/pending.jpg'][1:3] == [uploaded, 'Holiday'] and peer.assets[uploaded]['album'] == albums.LEFT
        assert after['Guest/second.jpg'][1] == albums.SECOND
        assert (media / 'Guest/second.jpg').read_bytes() == peer.assets[albums.SECOND]['bytes']
        assert all(after[name] == row for name, row in initial.items()) and os.path.samestat(old_file, old_path.stat())

        # Empty albums need directory validation even when there are no original filenames to check.
        peer.albums['too-long'] = 'x' * 300
        extra = 'extra-family-photo'
        peer.assets[extra] = albums.photo(albums.FAMILY, 'later.jpg', extra)
        long_title = run('scan')
        assert long_title['failed'] and long_title['downloaded'] == 1, long_title
        final, _ = albums.state(profile)
        assert final['Family/later.jpg'][1] == extra and (media / 'Family/later.jpg').read_bytes() == peer.assets[extra]['bytes']
        assert all(final[path] == row for path, row in after.items())
        assert len(peer.mutations) == 2
        return dict(affectedAlbum=albums.LEFT, claimant=albums.RIGHT, before=initial, coldStarts=phases,
                    resumed=after, releasedUpload=peer.mutations, emptyOverlongAlbumErrors=long_title['failed'],
                    independentOriginal=extra, initialDirectoryId=old_directory.st_ino, initialFileId=old_file.st_ino)
