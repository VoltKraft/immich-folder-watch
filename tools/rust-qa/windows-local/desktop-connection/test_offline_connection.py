"""Check the offline-connection observer and host verifier with synthetic reports."""
from copy import deepcopy
from pathlib import Path
import queue
import runpy
import tempfile
import unittest
from unittest.mock import Mock

import offline_connection_ui as ui


CHECK = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'prototype/offline_connection_check.py'))
MISSING, REPLACED = CHECK['MISSING'], CHECK['REPLACED']
MEDIA = r'Y:\media'


def scan(pid, reason=None, uploaded=0, unchanged=0):
    return dict(watcherPid=pid, reason=reason, failed=int(reason is not None), uploaded=uploaded,
                downloaded=0, unchanged=unchanged, pending=0, periodicOnlySources=int(reason is not None))


def packet():
    def drive(file_id, *attempts):
        return dict(letter='Y:', before=dict(fileId=file_id), after=dict(fileId=file_id),
                    attempts=list(attempts), privateLetterReleased=True)

    def saved(status):
        ok = status == 200
        probes = [['GET','/api/server/ping',200,True], ['GET','/api/albums',status,True]]
        if ok:
            probes += [['POST','/api/assets',400,True]] * 10
        return dict(exit=int(not ok), report=dict(ok=ok, apiKeyState='Passed' if ok else 'Failed'), routes=probes)

    rename = dict(method='rename')
    forced = dict(method='remove-private-subst')
    fallback = dict(forced, renameWinError=32)
    previous = dict(sourceRevision='old', workerSha256='older', mediaDetach=drive('10',rename,fallback),
                    steps={key:dict(exit=1,routes=[]) for key in ('savedValidKey','savedRejectedKey')})
    independent = dict(watcherPid=30, watcherExit=0, mediaDetach=drive('20',forced), replacement=drive('21'),
                       fileBefore=dict(fileId='22'), fileAfter=dict(fileId='22'), missing=scan(30,MISSING,1),
                       refusals=[scan(30,REPLACED,0,1) for _ in range(2)], recovery=scan(30,None,1,1),
                       yamlSha256Before='e'*64, yamlSha256After='e'*64, replacementSha256='c'*64,
                       originalsSha256=['a'*64,'b'*64], uploadsSha256=['a'*64,'b'*64],
                       mappings=[[r'C:\inbox','neighbor.jpg','independent-photo-id'],
                                 [MEDIA,'returned.jpg','synthetic-photo-id']])
    current = dict(sourceRevision='current', workerSha256='newer', mediaDetach=drive('30',rename,forced),
                   watcherPid=40, watcherExit=0, uploads=1, uploadSha256='b'*64, independentInbox=independent,
                   yamlSha256Before='d'*64, yamlSha256After='d'*64,
                   steps=dict(savedValidKey=saved(200), savedRejectedKey=saved(401), detachedScan=scan(40,MISSING)))
    overview = '0 uploaded  ·  1 unchanged  ·  0 failed'
    first = dict(watcherPid=50, editorPid=51, hwnd=1, exit=0, overview=overview, detachedDuringChecks=True,
                 success='Connection check passed', denied='Connection check failed', detachedScan=scan(50,MISSING))
    second = dict(watcherPid=60, editorPid=61, hwnd=2, exit=0, overview=overview)
    snapshot = dict(fileId=42, originalSha256='b'*64)
    native = dict(sessions=[first,second], mediaDetach=drive('40',fallback), uploads=1, configSha256='f'*64,
                  sourceFileId=40, snapshot=snapshot, restartSnapshot=deepcopy(snapshot),
                  configuredSource=dict(savedPath=MEDIA,selectedPath=MEDIA,before=True,whileDetached=False,after=True),
                  probes=[['valid-key','GET','/api/albums',200,True,False],['revoked-key','GET','/api/albums',401,True,False]])
    inputs = dict(revision='current', connectionControl=dict(revision='old', workerSha256='older'))
    return inputs, dict(sha256={ui.WORKER:'newer'}, temporaryProfilesRemoved=True,
                        workers=dict(previous=previous,current=current), ui=native)


class OfflineConnection(unittest.TestCase):
    def test_only_the_requested_worker_trial_bypasses_rename(self):
        with tempfile.TemporaryDirectory() as name:
            base = Path(name)
            (base / 'media').mkdir()
            for force in (False, True):
                with self.subTest(entire_drive=force):
                    denied = PermissionError()
                    denied.winerror = 32
                    source = Mock(mode=None, base=base, media=base / 'absent',
                                  evidence=dict(before=CHECK['drive_identity'](base/'media'), attempts=[]))
                    source.physical_media.rename.side_effect = denied
                    CHECK['Source'].detach(source, entire_drive=force)
                    self.assertEqual(source.physical_media.rename.call_count, int(not force))
                    source.unmount.assert_called_once_with()
                    attempt, = source.evidence['attempts']
                    self.assertEqual(attempt['method'], 'remove-private-subst')
                    self.assertEqual(attempt.get('renameWinError'), None if force else 32)

    def test_accepts_the_control_and_two_candidate_profiles(self):
        ui.verify(*packet())

    def test_rejects_incomplete_or_contradictory_evidence(self):
        for path, replacement in (
                ('ui.sessions.0.detachedScan.failed', 0),
                ('ui.probes.1.5', True),
                ('workers.previous.steps.savedRejectedKey.routes', [['GET','/api/albums',401,True]]),
                ('workers.current.steps.savedRejectedKey.routes.1.2', 200),
                ('workers.current.steps.detachedScan.watcherPid', 99),
                ('workers.current.steps.detachedScan.periodicOnlySources', 0),
                ('workers.current.mediaDetach.attempts.1', dict(method='rename')),
                ('workers.current.independentInbox.missing.uploaded', 0),
                ('workers.current.independentInbox.refusals.0.reason', MISSING),
                ('workers.current.independentInbox.refusals.1.uploaded', 1),
                ('workers.current.independentInbox.refusals.1.pending', 1),
                ('workers.current.independentInbox.replacement.letter', 'X:'),
                ('workers.current.independentInbox.replacement.before.fileId', '20'),
                ('workers.current.independentInbox.replacement.privateLetterReleased', False),
                ('workers.current.independentInbox.mediaDetach.after.fileId', '21'),
                ('workers.current.independentInbox.fileAfter.fileId', '23'),
                ('workers.current.independentInbox.recovery.watcherPid', 33),
                ('workers.current.independentInbox.uploadsSha256.1', 'c'*64),
                ('workers.current.independentInbox.mappings.1.0', r'X:\media'),
                ('workers.current.independentInbox.yamlSha256After', '0'*64)):
            with self.subTest(path=path):
                inputs, result = packet()
                target = result
                *parents, field = [int(k) if k.isnumeric() else k for k in path.split('.')]
                for key in parents:
                    target = target[key]
                target[field] = replacement
                with self.assertRaises(AssertionError):
                    ui.verify(inputs, result)

    def test_waits_for_the_named_source_and_detects_early_exit(self):
        proc = Mock(pid=33)
        proc.poll.return_value = None
        reports = queue.Queue()
        stale = dict(scan(33,MISSING), errors=['other folder: ' + MISSING])
        reports.put(stale)
        reports.put(dict(stale, errors=[MEDIA + ': ' + MISSING]))
        self.assertEqual(CHECK['wait_scan'](proc, reports, MEDIA, reason=MISSING), scan(33,MISSING))
        reports.put(dict(stale, errors=['private diagnostic']))
        reports.put(None)
        with self.assertRaises(RuntimeError) as error:
            CHECK['wait_scan'](proc, reports, MEDIA, reason=MISSING)
        self.assertNotIn('private diagnostic', str(error.exception))

    def test_rejects_an_upload_before_the_expected_identity_failure(self):
        proc = Mock(pid=33)
        proc.poll.return_value = None
        reports = queue.Queue()
        reports.put(dict(scan(33,uploaded=1), errors=[]))
        with self.assertRaisesRegex(AssertionError, 'Unexpected transfer'):
            CHECK['wait_scan'](proc, reports, MEDIA, reason=REPLACED)


if __name__ == '__main__':
    unittest.main()
