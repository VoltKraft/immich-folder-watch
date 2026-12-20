"""Private handover report checks with isolated synthetic rows."""
import copy
import unittest
from unittest.mock import patch

import installed_receipt as check


def package(tag):
    return dict(revision=tag, commit=tag, files={check.EDITOR: tag + '-editor', check.WORKER: tag + '-worker'})


def sample(upgrade, initial=None, current=None):
    current = current or package('candidate')
    initial = (initial or package('control')) if upgrade else current
    inputs = dict(installedFlatpak=initial, architecture='x86_64', ostree=check.SHIPPING, signedOriginUpdate=True,
                  installedProfileCopy=True, workerSha256=initial['files'][check.WORKER])
    assets = ['signed-first-id', 'installed-rust-id']
    if upgrade:
        assets.append('second-installed-rust-id')
    assets.append('signed-return-id')

    def rows(n):
        return dict(sync_entries=[dict(rowid=i + 1, asset_id=asset) for i, asset in enumerate(assets[:n])],
                    sync_account_status=[dict(last_successful_sync_utc=n)])

    def starts(app, count):
        return [dict(pid=i, workerPid=i+1, instance=str(i), selection='imported', rows=rows(count),
                     worker=app['files'][check.WORKER], editor=app['files'][check.EDITOR]) for i in (1, 3)]

    result = dict(predecessor=check.SHIPPING, candidate=initial['commit'], runningPredecessor=dict(exit=1),
                  latePredecessor=dict(exit=1), restoreWhileWatching=dict(exit=1), donorRows=rows(1),
                  sessions=starts(initial, 2), firstReturnedRows=rows(len(assets)-1), finalRows=rows(len(assets)),
                  uploadCount=len(assets), lastSignedUploadProbe=dict(kind='empty-permission-probe', bodyBytes=84, status=400))
    if upgrade:
        inputs['profileSuccessor'] = current
        pending = dict(state='updating', fromCommit=initial['commit'], toCommit=current['commit'],
                       fromWorkerSha256=initial['files'][check.WORKER], toWorkerSha256=current['files'][check.WORKER])
        result['secondRustPackage'] = dict(interruption=dict(stoppedHostExit=-9, pending=pending),
                                           ready=dict(pending, state='ready'), activeWatcher=dict(exit=1),
                                           oldRust=dict(exit=1), repeatConfirmation=dict(exit=0), sessions=starts(current, 3))
    return inputs, dict(completed=True, desktopSessions=[{} for _ in range(6)], installedProfileCopy=result)


class InstalledReports(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(check, 'CANDIDATE', check.package_digest(package('candidate'))))
        self.enterContext(patch.object(check, 'CONTROL', check.package_digest(package('control'))))

    def test_paired_successor_requires_explicit_selection_and_exact_predecessor(self):
        successor = package(check.PAIRED_REVISION)
        with patch.object(check, 'PAIRED', check.package_digest(successor)):
            for upgrade in (False, True):
                inputs, report = sample(upgrade, initial=package('candidate'), current=successor)
                result = check.verify(inputs, report, upgrade, check.PAIRED_REVISION)
                self.assertEqual(result['uploads'], 4 if upgrade else 3)
                with self.assertRaisesRegex(ValueError, 'candidate'):
                    check.verify(inputs, report, upgrade)
            inputs, report = sample(True, initial=package('control'), current=successor)
            with self.assertRaisesRegex(ValueError, 'upgrade predecessor'):
                check.verify(inputs, report, True, check.PAIRED_REVISION)

    def test_recent_candidates_require_the_exact_predecessor(self):
        with patch.object(check, 'PAIRED', check.package_digest(package(check.PAIRED_REVISION))), \
                patch.object(check, 'RUNTIME', check.package_digest(package(check.RUNTIME_REVISION))), \
                patch.object(check, 'DIVISION', check.package_digest(package(check.DIVISION_REVISION))), \
                patch.object(check, 'DATABASE', check.package_digest(package(check.DATABASE_REVISION))), \
                patch.object(check, 'NAMED', check.package_digest(package(check.NAMED_REVISION))):
            for older, prior, revision in (
                    ('candidate', check.PAIRED_REVISION, check.RUNTIME_REVISION),
                    (check.PAIRED_REVISION, check.RUNTIME_REVISION, check.DIVISION_REVISION),
                    (check.RUNTIME_REVISION, check.DIVISION_REVISION, check.DATABASE_REVISION),
                    (check.DIVISION_REVISION, check.DATABASE_REVISION, check.NAMED_REVISION)):
                with self.subTest(revision=revision):
                    current = package(revision)
                    for upgrade in (False, True):
                        inputs, report = sample(upgrade, initial=package(prior), current=current)
                        result = check.verify(inputs, report, upgrade, revision)
                        self.assertEqual(result['uploads'], 4 if upgrade else 3)
                        with self.assertRaisesRegex(ValueError, 'candidate'):
                            check.verify(inputs, report, upgrade, prior)
                    inputs, report = sample(True, initial=package(older), current=current)
                    with self.assertRaisesRegex(ValueError, 'upgrade predecessor'):
                        check.verify(inputs, report, True, revision)

    def test_both_trials(self):
        for upgrade in (False, True):
            inputs, report = sample(upgrade)
            self.assertEqual(check.verify(inputs, report, upgrade)['uploads'], 4 if upgrade else 3)
            with self.assertRaises(ValueError):
                check.verify(inputs, report, not upgrade)

    def test_preserve_rows_account_time_and_permission_probe(self):
        for upgrade in (False, True):
            inputs, original = sample(upgrade)
            for path, value in (
                    (('firstReturnedRows', 'sync_entries', 0, 'asset_id'), 'other'),
                    (('finalRows', 'sync_entries', 0, 'rowid'), 71),
                    (('finalRows', 'sync_account_status', 0, 'last_successful_sync_utc'), 2),
                    (('lastSignedUploadProbe', 'bodyBytes'), 200),
                    (('sessions', 1, 'workerPid'), 2),
                    (('sessions', 0, 'worker'), 'stale'),
                    (('uploadCount',), 5)):
                with self.subTest(path=path, upgrade=upgrade):
                    report = copy.deepcopy(original)
                    item = report['installedProfileCopy']
                    for key in path[:-1]:
                        item = item[key]
                    item[path[-1]] = value
                    with self.assertRaises(ValueError):
                        check.verify(inputs, report, upgrade)

    def test_altered_pending_and_ready_records_still_need_original_worker(self):
        inputs, report = sample(True)
        second = report['installedProfileCopy']['secondRustPackage']
        for state in (second['interruption']['pending'], second['ready']):
            state['toWorkerSha256'] = 'substituted'
        with self.assertRaisesRegex(ValueError, 'interrupted update'):
            check.verify(inputs, report, True)

    def test_wrong_package(self):
        inputs, report = sample(True)
        inputs['profileSuccessor']['commit'] = 'other'
        with self.assertRaisesRegex(ValueError, 'candidate'):
            check.verify(inputs, report, True)


if __name__ == '__main__':
    unittest.main()
