"""Reopen a saved NTFS source after a second folder uploaded during its absence."""
import hashlib
import json
import os
import runpy
import subprocess
import threading
from http.server import ThreadingHTTPServer


def trial(disc, directory, mappings):
    if os.name == 'nt':
        private_source = runpy.run_path(str(disc / 'offline_connection_check.py'))['private_source']
        with private_source(directory / 'camera-volume') as volume:
            result = observe(disc, directory, mappings, volume)
        result['ntfsDrive'] = volume.evidence
        assert result['ntfsDrive']['privateLetterReleased']
        return result
    return observe(disc, directory, mappings, None)


def observe(disc, directory, mappings, volume):
    fixture = runpy.run_path(str(disc / 'worker_flow.py'))
    watch = runpy.run_path(str(disc / 'upload_new_stop.py'))
    profile = directory / 'profile'
    camera = (volume.media if volume else directory) / 'Camera originals~edited'
    neighbor = directory / 'Other camera'
    camera.mkdir()
    neighbor.mkdir()
    photo = camera / 'photo.jpg'
    other = neighbor / 'neighbor.jpg'
    photo.write_bytes(fixture['PHOTO'])
    first_directory, first_photo = camera.stat(), photo.stat()
    other_bytes = fixture['PHOTO'] + b' independent original'
    returned_bytes = fixture['PHOTO'] + b' returned original'
    exe = disc / 'immich-folder-watch-worker.exe'

    def disconnect():
        if volume:
            volume.detach()
        else:
            camera.rename(directory / 'Unplugged camera')
        assert not camera.exists()

    def reconnect():
        if volume:
            volume.reattach()
        else:
            (directory / 'Unplugged camera').rename(camera)
        assert os.path.samestat(first_directory, camera.stat()) and os.path.samestat(first_photo, photo.stat())

    def command_result(command, settings=None):
        run = subprocess.run([exe, '--profile', profile, command],
                             input=json.dumps(settings) if settings is not None else '',
                             text=True, capture_output=True, timeout=60)
        assert fixture['KEY'] not in run.stdout + run.stderr
        return run

    def call(command, settings=None):
        run = command_result(command, settings)
        if run.returncode:
            raise RuntimeError(f'{command} failed ({run.returncode}): {run.stderr}')
        return json.loads(run.stdout)

    with ThreadingHTTPServer(('127.0.0.1', 0), fixture['Peer']) as peer:
        peer.uploads, peer.rejected_key_requests = [], 0
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            sources = [dict(path=str(folder), mode='uploadAll', extensions=['.jpg'])
                       for folder in (camera, neighbor)]
            draft = dict(call('describe'), serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                         apiKey=fixture['KEY'], allowInsecureHttp=True, batchIntervalSeconds=1,
                         sources=sources)
            call('save', draft)
            peer.upload_receipt = {'id': 'camera-photo-id'}
            assert call('scan')['uploaded'] == 1
            before = mappings(profile)
            row, = before['rows']
            assert row[1:] == (str(camera), photo.name, 'camera-photo-id')
            assert peer.uploads == [fixture['PHOTO']]

            peer.upload_receipt = {'id': 'neighbor-photo-id'}
            with watch['monitoring']([exe, '--profile', profile], os.environ.copy()) as (process, reports):
                watch['wait_report'](reports, lambda r: 'uploaded' in r)
                disconnect()
                other.write_bytes(other_bytes)
                unavailable = watch['wait_report'](reports, lambda r: r['uploaded'] == 1, timeout=40)
                reconnect()
                returned = camera / 'returned.jpg'
                peer.upload_receipt = {'id': 'returned-photo-id'}
                returned.write_bytes(returned_bytes)
                recovered = watch['wait_report'](reports, lambda r: r['uploaded'] == 1, timeout=40)
                disconnect()
                assert watch['stop'](process) == 0
            during = mappings(profile)
            assert during['databaseFile'] == before['databaseFile'] and len(during['rows']) == 3
            assert row in during['rows']
            added = {mapping[1:] for mapping in during['rows'] if mapping != row}
            assert added == {(str(neighbor), other.name, 'neighbor-photo-id'),
                             (str(camera), returned.name, 'returned-photo-id')}
            live_bodies = [fixture['PHOTO'], other_bytes, returned_bytes]
            assert peer.uploads == live_bodies

            cold_photo = neighbor / 'cold.jpg'
            cold_bytes = fixture['PHOTO'] + b' cold original'
            cold_photo.write_bytes(cold_bytes)
            peer.upload_receipt = {'id': 'cold-photo-id'}
            cold_run = command_result('scan')
            cold = json.loads(cold_run.stderr if cold_run.returncode else cold_run.stdout)
            if cold_run.returncode:
                directory_unavailable = (cold['error'] == 'could not resolve the configured directory'
                                         or ('does not exist' in cold['error'] and str(camera) in cold['error']))
                assert cold_run.returncode == 1 and directory_unavailable, cold
                assert mappings(profile) == during and peer.uploads == live_bodies
                call('save', dict(call('describe'), sources=sources[1:]))
                assert call('scan')['uploaded'] == 1
            else:
                assert cold['uploaded'] == 1, cold
            all_bodies = [*live_bodies, cold_bytes]
            assert peer.uploads == all_bodies
            final = mappings(profile)
            assert final['databaseFile'] == before['databaseFile'] and len(final['rows']) == 4
            assert all(row in final['rows'] for row in during['rows'])
            newest, = [r for r in final['rows'] if r not in during['rows']]
            assert newest[1:] == (str(neighbor), cold_photo.name, 'cold-photo-id')
            reconnect()
            if cold_run.returncode:
                call('save', dict(call('describe'), sources=sources))
            saved = call('describe')['sources']
            assert [source['path'] for source in saved] == [str(camera), str(neighbor)]
            for _ in range(2):
                resumed = call('scan')
                assert resumed['uploaded'] == 0 and not resumed['errors'], resumed
                assert mappings(profile) == final and peer.uploads == all_bodies
            assert photo.read_bytes() == fixture['PHOTO'] and other.read_bytes() == other_bytes
            assert returned.read_bytes() == returned_bytes and cold_photo.read_bytes() == cold_bytes
            return dict(camera=str(camera), directoryId=first_directory.st_ino, photoId=first_photo.st_ino,
                        directoryAndOriginalRestored=True, savedSources=[s['path'] for s in saved],
                        liveNeighborUploaded=unavailable['uploaded'], liveCameraAfterReturn=recovered['uploaded'],
                        errorsWhileAbsent=unavailable['errors'],
                        coldNeighbor=dict(exit=cold_run.returncode, result=cold),
                        reopenedUploads=[0, 0], initialState=before, liveState=during, reopenedState=final,
                        originalBodies=[hashlib.sha256(body).hexdigest() for body in peer.uploads])
        finally:
            peer.shutdown()
            thread.join()
