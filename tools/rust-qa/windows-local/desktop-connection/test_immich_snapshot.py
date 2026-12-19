"""Host-only tests of offline staging, supervision and replay. No Docker or guest is launched."""
import base64
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import immich_snapshot as batch
import immich_snapshot_verify as replay
from immich_snapshot_verify import ALBUM, CLIP, HTTPS, VIDEO, digest, read
import install
from test_extra_snapshots import archive


class ImmichSnapshots(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.folder = self.root/'evidence'
        self.folder.mkdir()
        self.attempt = self.folder/'immich/attempt-1'
        self.attempt.mkdir(parents=True)
        self.project = 'ifw-proto-'+'a'*32

    def test_trial_and_media_boundaries(self):
        replay.check_trials(['real-immich', ALBUM, HTTPS], None)
        replay.check_trials(['build-language', ALBUM, 'offline-connection'], None)
        replay.check_trials(['pipe-loss', 'ntfs-unchanged', 'no-tray', 'connection-history',
                             'offline-membership', ALBUM, 'screen-reader'], None)
        wrong = self.root/CLIP
        wrong.write_bytes(b'unknown video')
        for trials, clip in (([], None), ([ALBUM]*2, None), (['paired-desktops'], None),
                             (['build-language'], None), ([ALBUM, 'upload-new-in-place'], None),
                             (['prototype-msi'], None), ([VIDEO], None), ([HTTPS], wrong), ([VIDEO], wrong)):
            with self.subTest(trials=trials), self.assertRaises(ValueError):
                replay.check_trials(trials, clip)

    def test_only_immich_guests_get_a_peer(self):
        with patch.object(batch.batch, 'observe_copy') as copy:
            for trial in (*replay.OFFLINE, *replay.PEERS):
                batch.observe_child(None, trial, None, {}, [])
                options = {} if trial in replay.OFFLINE else dict(prepare=batch.prepare, observe=batch.observe)
                copy.assert_called_with(None, trial, None, {}, [], **options)

    def test_common_seed_and_sealed_observers(self):
        package, receipt, runtime = (self.root/name for name in ('package', 'receipt', 'runtime'))
        pin, hashes = archive(package, receipt, 'b'*40)
        runtime.write_bytes(b'python')
        (self.root/'OVMF_VARS_4M.qcow2').write_bytes(b'firmware')
        self.enterContext(patch.multiple(install.bootstrap, ISO_SHA=digest(package),
                                        PYTHON_SHA=digest(runtime), FIRMWARE=self.root))
        seed = self.root/'seed'
        seed.mkdir()
        install.standard_seed(seed, runtime)
        base = dict(pin, files={f.name: digest(f) for f in seed.iterdir()})
        args = SimpleNamespace(ram=3072, iso=package, python=runtime, package=package,
                               receipt=receipt, video=self.root/CLIP)
        args.video.write_bytes(b'synthetic clip')
        install.write_json(self.root/'video.json', dict(sha256=digest(args.video)))
        self.enterContext(patch.object(replay, 'CLIP_SHA', digest(args.video)))

        def stage(qa, source, target):
            for name in (CLIP, 'video.json'):
                (target/name).write_bytes((source.parent/name).read_bytes())

        def certificates(target):
            target.mkdir()
            for name in batch.https_disc.TLS_FILES:
                (target/name).write_bytes(name.encode())

        def dvd(path, label, directory):
            labels.append(label)
            if label == 'IFWGUIWAIT':
                return path.write_bytes(b'wait')
            manifest = directory/'manifest.json'
            files = {f.relative_to(directory).as_posix(): digest(f)
                     for f in directory.rglob('*') if f.is_file() and f != manifest}
            self.assertEqual(read(manifest)['files'], files)
            path.write_bytes(manifest.read_bytes())

        self.enterContext(patch.object(install, 'make_dvd', dvd))
        self.enterContext(patch.object(install.subprocess, 'check_output', return_value=''))
        self.enterContext(patch.object(batch, 'headroom'))
        self.enterContext(patch.object(batch.video_slot, 'create', return_value={'bytes': 32768}))
        self.enterContext(patch.object(batch.https_disc, 'stage_video', stage))
        # install.observer_files loads https_disc via runpy, so prepopulate only the tmpfs inputs.
        for trial in replay.PEERS:
            with self.subTest(trial=trial):
                work, out = self.root/trial, self.folder/trial
                work.mkdir()
                out.mkdir()
                if trial in replay.TLS:
                    certificates(work/'https-certificates')
                labels = []
                inputs = batch.prepare(args, trial, work, out, base, dict(storage='encrypted-local'))
                self.assertEqual(labels, (['IFWGUIWAIT'] if trial in replay.TLS else []) + ['IFWGUIJOB'])
                self.assertFalse((work/'seed.iso').exists())
                self.assertFalse((out/CLIP).exists())
                self.assertEqual(digest(work/'job.iso'), inputs['observerDiscSha256'])
                inputs['files']['unexpected'] = 'a'*64
                with self.assertRaisesRegex(ValueError, 'inventory'):
                    replay.inventory(out, inputs, hashes, args.video)

    def test_supervisor_starts_only_one_original_peer_and_reports_failure(self):
        session = batch.PeerSession(self.root, self.folder, ALBUM, dict(peer={}), [])
        with patch.object(batch.subprocess, 'Popen') as launch:
            self.assertFalse(session)
            launch.assert_not_called()
            proc = launch.return_value
            proc.poll.return_value = None
            with patch.object(Path, 'is_socket', return_value=True):
                self.assertFalse(session)
                self.assertFalse(session)
            launch.assert_called_once()
            self.assertEqual(launch.call_args.args[0][2:], [replay.PEERS[ALBUM], self.root/'immich.sock',
                                                           self.folder/'sample.png', self.folder/'immich'])
            proc.poll.return_value = proc.wait.return_value = 1
            with self.assertRaisesRegex(RuntimeError, 'peer failed'):
                bool(session)
            session.finish()
            self.assertEqual(session.stats['peer']['exit'], 1)

    def test_cleanup_checks_only_the_named_compose_resources(self):
        install.write_json(self.attempt/'ready.json', dict(composeProject=self.project))
        with patch.object(batch.subprocess, 'check_output', return_value='') as docker:
            batch.confirm_cleanup(self.attempt)
            self.assertEqual(docker.call_count, 3)
            for call in docker.call_args_list:
                self.assertEqual(call.args[0][-2:], ['--filter', 'label=com.docker.compose.project='+self.project])
            docker.return_value = 'still-running\n'
            with self.assertRaisesRegex(ValueError, 'cleanup'):
                batch.confirm_cleanup(self.attempt)

    def test_http_raw_frames_and_independent_peer(self):
        sample = self.folder/'sample.png'
        sample.write_bytes(replay.SERVER['png']())
        inputs = dict(trial='real-immich', revision='a'*40, packageSha256='b'*64, files={'sample.png': digest(sample)})
        snapshot = dict(assetId='asset', album='Windows Camera', sha256=digest(sample))
        native = dict(observations=[dict(snapshot=snapshot)]*2)
        payload = json.dumps(native, separators=(',', ':')).encode()
        serial = self.root/'serial.log'
        serial.write_bytes(b'IFW-DESKTOP RESULT '+base64.b64encode(payload)+b'\r\n')
        install.write_json(self.folder/'result.json', native)
        child = {}
        batch.capture_com1(self.root, self.folder, inputs['trial'], child)
        self.assertEqual((self.folder/'native-com1-result.json').read_bytes(), payload)
        ready = dict(sourceRevision=inputs['revision'], packageSha256=inputs['packageSha256'],
                     version=dict(major=3, minor=4, patch=2), serverImage=replay.SERVER['SERVER'],
                     hostAvailableBeforeStart=9*install.GIB, composeProject=self.project,
                     containerLimitsMiB=replay.CAPS, sampleSha256=digest(sample))
        remote = dict(assetId='asset', albumId='album', members=['asset'], assetCount=1, albumName=snapshot['album'],
                      originalBytes=sample.stat().st_size, sha256=digest(sample))
        checks = {phase: dict(remote=remote, local=snapshot, requests=i, uploads=1)
                  for i, phase in enumerate(('upload', 'restart'), 1)}
        server = dict(ready, checks=checks, uploads=[dict(id='asset', status=201)],
                      requests=[['POST', '/api/assets', 201], ['GET', '/api/albums', 200]])
        cleanup = dict(project=self.project, containers=[], networks=[], volumes=[])
        for name, value in dict(checks, ready=ready, server=server, cleanup=cleanup).items():
            install.write_json(self.attempt/(name+'.json'), value)
        self.assertEqual(replay.evidence(self.folder, inputs, child)['project'], self.project)
        with self.assertRaisesRegex(ValueError, 'fresh'):
            replay.evidence(self.folder, inputs, dict(retryInputs={'2': {}}))
        install.write_json(self.attempt/'restart.json', dict(checks['restart'], uploads=2))
        with self.assertRaisesRegex(ValueError, 'phase'):
            replay.evidence(self.folder, inputs, child)
        checks['restart']['uploads'] = 2
        install.write_json(self.attempt/'server.json', server)
        with self.assertRaisesRegex(ValueError, 'snapshots'):
            replay.evidence(self.folder, inputs, child)
        serial.write_bytes(serial.read_bytes()*2)
        with self.assertRaises(ValueError):
            batch.capture_com1(self.root, self.folder, inputs['trial'], child)

    def test_video_transfer_matches_probe_and_guest_chunks(self):
        slot = dict(bytes=32768, imageBytes=8*install.MIB)
        probe = dict(durations=[1]*4, sha256=['b'*64]*4, route='usb-slot', slot=slot, chunkBytes=32768)
        guest = dict(assetId='clip', route='usb-slot', chunks=186, bytes=6079342, multipartSha256='a'*64, status=201)
        upload = dict(id='clip', result='created', route='usb-slot', status=201, frames=186, multipartBytes=6079342,
                      multipartSha256='a'*64, filename=CLIP, bytes=6078464, sha256=replay.CLIP_SHA)
        install.write_json(self.attempt/'probe.json', probe)
        install.write_json(self.attempt/'stream.json', upload)
        result = dict(videoUpload=guest, videoProbeSeconds=probe['durations'])
        replay.verify_stream(self.attempt, dict(videoSlot=slot), result, upload)
        guest['chunks'] -= 1
        with self.assertRaisesRegex(ValueError, 'stream'):
            replay.verify_stream(self.attempt, dict(videoSlot=slot), result, upload)
        with self.assertRaisesRegex(ValueError, 'probe'):
            replay.verify_stream(self.attempt, dict(videoSlot=dict(slot, offset=0)), result, upload)

    def test_album_switch_retains_memberships_and_original(self):
        from test_album_selection_peer import example

        _, result = example()
        fixture = result['fixture']
        photo = self.attempt/fixture['filename']
        photo.write_bytes(replay.SERVER['png']())
        fixture['sha256'] = digest(photo)
        result['checks']['initial']['file']['bytes'] = photo.stat().st_size
        memberships = {key: [[fixture['assetId'], photo.name]] for key in ('library', *fixture['albums'].values())}
        checks = {name: dict(phase['host'], albumReads=n, memberships=memberships.copy())
                  for n, (name, phase) in enumerate(result['checks'].items(), 1)}
        server = dict(checks=checks, uploads=[], requests=[[r['method'], r['path'], r['status']]
                                                           for r in result['requests']])
        ready = dict(fixture=fixture)
        replay.verify_album(self.attempt, ready, server, result)
        checks['restart']['memberships'].pop('library')
        with self.assertRaisesRegex(ValueError, 'membership'):
            replay.verify_album(self.attempt, ready, server, result)


if __name__ == '__main__':
    unittest.main()
