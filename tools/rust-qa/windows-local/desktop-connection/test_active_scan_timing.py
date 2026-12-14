"""Check active scan observations using synthetic profile metadata and a local test peer."""
from copy import deepcopy
from http.client import HTTPConnection
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import ntfs_active_history as active

with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[2]/'prototype'), *sys.path]):
    import large_active_history as history


class ActiveTimingTests(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.profile = Path(area.name)
        self.root = self.profile/'backups'
        self.root.mkdir()

    def test_metadata_only_from_new_generations(self):
        old = self.root/'ifw-backup-0000000000000001'
        old.mkdir()
        (old/'recovery.manifest').write_bytes(b'old')
        progress = history.ScanProgress(self.profile)
        current = self.root/'ifw-backup-0000000000000002'
        current.mkdir()
        staged = current/'snapshot.partial'
        staged.touch()
        progress.sample(2000)
        staged.write_bytes(b'fake database')
        progress.sample(4000)
        progress.sample(6000)
        self.assertNotIn('manifest', progress.backup)
        staged.rename(current/'snapshot.db')
        (current/'recovery.manifest').write_bytes(b'sealed')
        (current/'private').write_bytes(b'not for the report')
        progress.sample(8000)
        self.assertEqual(progress.backup, dict(samples=4, errors=0,
            partial=dict(firstMs=2000, peakMs=4000, bytes=13),
            snapshot=dict(firstMs=8000, peakMs=8000, bytes=13),
            manifest=dict(firstMs=8000, peakMs=8000, bytes=6)))

    def test_timeout_keeps_only_counts_and_times(self):
        peer = SimpleNamespace()
        def timeout(operation):
            self.assertEqual(operation, 'scan')
            peer.observer.request('GET', '/api/assets/private/original')
            peer.observer.request('GET', '/api/albums')
            peer.observer.request('POST', '/api/search/metadata')
            peer.observer.request('POST', '/api/assets')
            raise subprocess.TimeoutExpired(['private'], 180)

        timings = dict(firstScan=123)
        progress = {}
        with self.assertRaises(TimeoutError) as raised:
            history.timed_scan(SimpleNamespace(profile=self.profile, call=timeout), peer,
                               timings, progress, 'download')
        self.assertEqual(timings, dict(firstScan=123))
        self.assertIsNone(peer.observer)
        message = str(raised.exception)
        self.assertLess(len(message), 1000)
        self.assertIn('download scan timed out', message)
        self.assertNotIn('private', message)
        self.assertNotIn(str(self.profile), message)
        self.assertEqual(json.loads(message.split('observed ')[1]), progress['download'])
        self.assertEqual(progress['download']['requests']['api']['count'], 4)

    def test_receiver_isolates_each_scan(self):
        with history.mirror.receiver(handler=history.ObservedPeer) as peer:
            def request(_):
                client = HTTPConnection('127.0.0.1', peer.server_port, timeout=5)
                try:
                    client.request('GET', '/api/albums', headers={'x-api-key':history.mirror.sync_flow.KEY})
                    response = client.getresponse()
                    self.assertEqual(response.status, 200)
                    response.read()
                finally:
                    client.close()
            timings, progress = {}, {}
            for stage in ('firstScan', 'download', 'reopened'):
                history.timed_scan(SimpleNamespace(profile=self.profile, call=request),
                                   peer, timings, progress, stage)
                self.assertEqual(progress[stage]['requests']['albums']['count'], 1)
                self.assertGreater(timings[stage], 0)
                self.assertIsNone(peer.observer)

    def test_incomplete_or_impossible_progress_fails_replay(self):
        timings = dict(firstScan=10_000_000)
        request = dict(firstMs=0, lastMs=2, count=1)
        requests = dict(api=dict(firstMs=0, lastMs=2, count=3),
                        albums=request.copy(), search=request.copy(), upload=request.copy())
        backup = dict(samples=1, errors=0, snapshot=dict(firstMs=10, peakMs=10, bytes=123))
        evidence = dict(firstScan=dict(requests=requests, backup=backup))
        active.verify_progress(evidence, timings)
        for change in (lambda r: r['requests'].pop('albums'),
                       lambda r: r['requests']['api'].update(count=2),
                       lambda r: r['requests']['search'].update(lastMs=11),
                       lambda r: r['backup']['snapshot'].update(bytes=-1),
                       lambda r: r['backup'].update(errors=True),
                       lambda r: r['backup'].update(path='private')):
            trial = deepcopy(evidence)
            change(trial['firstScan'])
            with self.assertRaises(ValueError):
                active.verify_progress(trial, timings)


if __name__ == '__main__':
    unittest.main()
