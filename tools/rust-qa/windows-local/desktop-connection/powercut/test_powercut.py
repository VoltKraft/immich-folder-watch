"""Small host-only tests. No VM, Windows program or disk image is needed."""
import base64
from contextlib import nullcontext
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import zipfile


HERE = Path(__file__).resolve().parent
proof = runpy.run_path(str(HERE / 'verify.py'))
supervisor = runpy.run_path(str(HERE / 'supervisor.py'))
media = proof['MEDIA']
bundle = media['bundle']
save = media['save']
sha = proof['sha']


class TestCampaign(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_describe_failure(self):
        active = self.root / 'active'
        active.mkdir()
        db = active / 'sync-state.db'
        db.write_bytes(b'x' * 18 + b'\x02\x02')
        (active / 'sync-state.db-wal').write_bytes(b'private')
        (self.root / 'prototype-v1').write_bytes(b'Immich Folder Watch imported profile v1\n')
        message = f'Check the registered import at {self.root}. the SQLite database is busy'
        self.assertEqual(bundle.describe_failure(self.root, json.dumps(dict(error=message))),
                         dict(scope='profile', reason='busy', header='wal',
                              profile=dict(marker=True, backups=False, lock=False, reservation=False),
                              sizes=dict(database=20, journal='missing', wal=7, shm='missing')))
        self.assertEqual(db.read_bytes(), b'x' * 18 + b'\x02\x02')
        self.assertEqual(len(list(active.iterdir())), 2)

    def test_replay_diagnoses_a_copy_only(self):
        import sqlite3
        from contextlib import closing
        active = self.root / 'active'
        active.mkdir()
        with closing(sqlite3.connect(self.root / 'original')) as cx:
            cx.execute('PRAGMA journal_mode=WAL')
            cx.execute('CREATE TABLE sync_entries(asset_id, relative_path)')
            cx.execute("INSERT INTO sync_entries VALUES ('private', 'private'), ('new-rust-asset', 'from-rust.jpg')")
            cx.commit()
            for suffix in ('', '-wal'):
                (active / ('sync-state.db' + suffix)).write_bytes((self.root / ('original' + suffix)).read_bytes())
        (active / 'sync-state.db-shm').write_bytes(bytes(32768))
        before = {p.name: p.read_bytes() for p in active.iterdir()}
        result = bundle.describe_failure(self.root, '{"error":"the database journal requires inspection"}')
        self.assertEqual(result['observation'], dict(zeroHeader=True, equalHeaders=True, initialized=False,
                         version=False, wholeFrames=True, indexedToEnd=False, sameSalt=False,
                         integrity=True, twoRows=True, second=True))
        self.assertNotIn('private', json.dumps(result))
        self.assertEqual(before, {p.name: p.read_bytes() for p in active.iterdir()})

    def test_describe_failure_with_untrusted_output(self):
        for output in ('private', '[]', '{"error":["private"]}', '{"error":"the SQLite database is busy private"}'):
            self.assertEqual(bundle.describe_failure(self.root, output),
                             dict(scope='other', reason='unknown', header='unavailable',
                                  profile=dict(marker=False, backups=False, lock=False, reservation=False),
                                  sizes=dict.fromkeys(('database', 'journal', 'wal', 'shm'), 'missing')))

    def test_failed_retry_classifies_only_the_registered_invoker(self):
        def direct():
            pass

        def relay(profile, *action):
            result = SimpleNamespace(returncode=1, stderr=json.dumps(dict(
                error='the source journal requires separate admission (source Unchanged)',
                other='private')))
            assert not result.returncode

        for action in ('scan', 'describe', 'private'):
            try:
                relay(self.root, action)
            except AssertionError as error:
                tb = error.__traceback__
                self.assertEqual(bundle.failed_command(tb, self.root, [direct]), {})
                self.assertEqual(bundle.failed_command(tb, self.root / 'other', [direct, relay]), {})
                report = bundle.failed_command(tb, self.root, [direct, relay])
                self.assertNotIn('private', json.dumps(report))
                if action == 'private':
                    self.assertEqual(report, {})
                else:
                    self.assertEqual(report[action]['reason'], 'journal-admission')
                    self.assertEqual(report[action]['exit'], 1)
            else:
                self.fail('expected a failed command')

    def package(self, extra=None):
        revision = 'a' * 40
        self.archive = self.root / 'sample.zip'
        data = {n: n.encode() for n in bundle.MEMBERS}
        data['REVISION.txt'] = revision.encode()
        hashes = {n: sha(v) for n, v in data.items()}
        data['SHA256SUMS'] = ''.join(f'{hashes[n]}  {n}\n' for n in sorted(hashes)).encode()
        with zipfile.ZipFile(self.archive, 'w') as archive:
            for name, value in data.items():
                archive.writestr(bundle.ROOT + name, value)
            if extra:
                archive.writestr(bundle.ROOT + extra, b'')
        checksum = bundle.digest(self.archive)
        receipt = dict(revision=revision, packageSha256=checksum, repeatSha256=checksum, entries=hashes)
        return self.archive, receipt, revision, checksum

    def test_full_portable(self):
        args = self.package()
        pair = self.root / 'pair'
        pair.mkdir()
        (pair / bundle.WORKER).write_bytes(bundle.WORKER.encode())
        self.assertEqual(bundle.check(*args, pair)['sha256'], args[3])
        self.assertEqual(set(p.name for p in pair.iterdir()), bundle.MEMBERS | {'SHA256SUMS'})

    def test_different_starter_or_repeat(self):
        args = self.package()
        args[1]['entries']['Start-Immich-Folder-Watch.exe'] = '0' * 64
        with self.assertRaises(ValueError):
            bundle.check(*args)
        args = self.package()
        args[1]['repeatSha256'] = '1' * 64
        with self.assertRaises(ValueError):
            bundle.check(*args)

    def test_extra_member(self):
        with self.assertRaises(ValueError):
            bundle.check(*self.package('../unused'))

    def test_unrelated_pair(self):
        args = self.package()
        with self.assertRaises(ValueError):
            bundle.check(*args, self.root)

    def fixture(self):
        phase = self.root / 'cut-import'
        phase.mkdir()
        previous = self.root / 'prepare'
        previous.mkdir()
        state = dict(healthy=True, backing=False, inode=42, bytes=12345,
                     encryptedSha256='a' * 64, firmwareSha256='b' * 64)
        save(previous / 'after.json', state)
        save(phase / 'before.json', state)
        save(phase / 'after.json', dict(state, encryptedSha256='c' * 64))
        save(phase / 'console-confirmed.json', dict(stage='cut-import'))
        cache = {'direct': True, 'no-flush': False}
        devices = [dict(device='os', inode=42, cache=cache), dict(device='firmware', inode=17, cache=cache)]
        save(phase / 'devices.json', dict(memory={'base-memory': 3072 << 20, 'plugged-memory': 0}, writable=devices))
        save(phase / 'guard.json', dict(pid=77, reserveWatcherExit=0))
        sample = dict(availableHost=10 << 30, freeTmpfs=7 << 30, freeDiskBytes=55 << 30, fileLength=12345)
        (phase / 'resources.jsonl').write_text(json.dumps(sample))
        (phase / 'qmp.jsonl').touch()
        save(phase / 'cut.json', dict(signal=9, childPid=77, observedNs=111, sentNs=1000111, written=10, diskFlushes=1))
        return phase, previous, dict(maxFileBytes=43 << 30, reserveBytes=8 << 30)

    def test_match_disk_and_guard(self):
        self.assertEqual(proof['check_transition'](*self.fixture()), 1)

    def test_changed_disk(self):
        phase, previous, disk = self.fixture()
        state = bundle.read(previous / 'after.json')
        (previous / 'after.json').write_text(json.dumps(dict(state, inode=44)))
        with self.assertRaises(AssertionError):
            proof['check_transition'](phase, previous, disk)

    def test_io_error(self):
        args = self.fixture()
        (args[0] / 'qmp.jsonl').write_text(json.dumps(dict(event='BLOCK_IO_ERROR')))
        with self.assertRaises(AssertionError):
            proof['check_transition'](*args)

    def test_missing_flush(self):
        args = self.fixture()
        cut = args[0] / 'cut.json'
        cut.write_text(json.dumps(dict(bundle.read(cut), diskFlushes=0)))
        with self.assertRaises(AssertionError):
            proof['check_transition'](*args)

    def test_device_ignores_flushes(self):
        args = self.fixture()
        path = args[0] / 'devices.json'
        devices = bundle.read(path)
        devices['writable'][0]['cache']['no-flush'] = True
        path.write_text(json.dumps(devices))
        with self.assertRaises(AssertionError):
            proof['check_transition'](*args)

    def test_cut_has_to_match_guard_pid(self):
        args = self.fixture()
        guard = args[0] / 'guard.json'
        guard.write_text(json.dumps(dict(bundle.read(guard), pid=19)))
        with self.assertRaises(AssertionError):
            proof['check_transition'](*args)

    def test_missing_confirmation_does_not_authorize_input(self):
        with patch.object(supervisor['install'], 'send_standard_login') as submit:
            self.assertFalse(supervisor['confirm_console'](self.root, self.root, None, None))
            submit.assert_not_called()

    def test_bad_transition_prevents_a_second_boot(self):
        state = supervisor['campaign'].__globals__
        check = Mock(side_effect=RuntimeError('Blocked transition'))
        boot = Mock()
        args = SimpleNamespace(mode='checkpoint', iso=self.root / 'empty', output=self.root)
        overrides = dict(module=Mock(return_value=SimpleNamespace(check_transition=check)),
                         provision=Mock(return_value={'counters': []}), observer=Mock(),
                         continuity=Mock(return_value={}))
        with patch.dict(state['MEDIA'], overrides), patch.dict(
                state, dict(boot=boot, encrypted_disk=Mock(return_value=nullcontext(None)))):
            with self.assertRaisesRegex(RuntimeError, 'Blocked transition'):
                supervisor['campaign'](args, self.root, dict(encryptedDisk={}), [])
        self.assertEqual(boot.call_count, 1)
        self.assertFalse((self.root / 'cut-import').exists())

    def test_changed_receipt_stops_before_dvd_creation(self):
        package, receipt, revision, sha256 = self.package()
        path = self.root / 'receipt.json'
        save(path, receipt)
        args = SimpleNamespace(receipt=path, package=package, revision=revision, package_sha256=sha256)
        original = dict(receiptSha256=bundle.digest(path), packageSha256=sha256)
        path.write_text(json.dumps(dict(receipt, revision='b' * 40)))
        with patch.object(media['install'], 'observer_files') as stage, self.assertRaises(AssertionError):
            media['observer'](args, self.root, self.root / 'prepare', original, None)
        stage.assert_not_called()

    def test_guard_did_not_finish(self):
        args = self.fixture()
        (args[0] / 'resource-watcher-stop.json').touch()
        with self.assertRaises(AssertionError):
            proof['check_transition'](*args)

    def test_checkpoint_matches_both_digests(self):
        (self.root / 'cut-import').mkdir()
        (self.root / 'cut-transfer').mkdir()
        save(self.root / 'cut-import/ack.json', dict(imported=dict(alreadyImported=False)))
        checkpoint = dict(sequence=3, profileId='first', configSha256='a' * 64, databaseSha256='b' * 64)
        save(self.root / 'cut-transfer/ack.json', dict(imported=dict(alreadyImported=True), secondIdentity=42,
             firstScan=dict(unchanged=1, uploaded=0), scan=dict(unchanged=1, uploaded=1, lastSuccessfulSync='t'),
             checkpoint=checkpoint))
        result = dict(repeatedUploads=0, rows=dict(sync_entries=[{}, dict(asset_id='new-rust-asset')],
                      sync_account_status=[dict(last_successful_sync_utc='t')]),
                      originals={'from-dotnet.jpg': [33, sha(proof['FIRST'])], 'from-rust.jpg': [42, sha(proof['SECOND'])]},
                      restored=checkpoint)
        check = proof['check_checkpoint']
        self.assertEqual(check(self.root, dict(mediaIdentity=33), result)['newUploads'], 1)
        result['restored'] = dict(checkpoint, databaseSha256='c' * 64)
        with self.assertRaises(AssertionError):
            check(self.root, dict(mediaIdentity=33), result)

    def test_serial_peer_delivers_only_duplicate(self):
        peer = media['peer']
        data = peer.ORIGINAL
        fields = {'filename': 'accepted-before-mapping.jpg', 'isFavorite': 'false',
                  'fileModifiedAt': '2026-01-01T00:00:00.0000000Z', 'fileCreatedAt': '2026-01-01T00:00:00Z'}
        parts = [f'--test\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode()
                 for key, value in fields.items()]
        parts.append(b'--test\r\nContent-Disposition: form-data; name="assetData"; filename="accepted-before-mapping.jpg"\r\n\r\n'
                     + data + b'\r\n--test--\r\n')
        body = b''.join(parts)
        baseline = dict(local={'row': 1}, length=len(data), sha256=sha(data), modifiedTicks=639028224000000000)
        request = dict(method='POST', path='/api/assets', localBeforeResponse=baseline['local'], length=len(body),
                       body=base64.b64encode(body).decode(), contentType='multipart/form-data; boundary=test')
        for action in ('cut-accepted', 'recover-accepted'):
            phase = self.root / action
            phase.mkdir()
            with patch.object(peer.socket, 'socket') as mock, patch.object(peer.select, 'select', return_value=([1], [], [])):
                relay = peer.HostPeer(self.root, phase, dict(stage=action), save)
                mock.return_value.recv.return_value = b'IFW-UPLOAD ' + json.dumps(request).encode() + b'\n'
                response = relay.poll(baseline)
                if action == 'cut-accepted':
                    asset = response['asset']['id']
                    self.assertFalse(response['responseDelivered'])
                    mock.return_value.sendall.assert_not_called()
                else:
                    self.assertIsNone(response)
                    reply = json.loads(mock.return_value.sendall.call_args.args[0])
                    self.assertEqual(reply, dict(httpStatus=200, body=dict(id=asset, status='duplicate')))
        self.assertEqual(len(list((self.root / 'remote-assets').iterdir())), 1)


if __name__ == '__main__':
    unittest.main()
