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

    signing = {'gpg-verify': 'true', 'gpg-verify-summary': 'true'}
    refusals = {}
    for label, reason in [('priorRef', 'does not advertise'), ('commitSignedOnlyByAnotherKey', 'public key'),
                          ('unsignedCommit', 'signature'), ('signedSummaryStillAdvertisesPriorRef', 'does not advertise'),
                          ('unsignedSummary', 'summary.sig'), ('gpg-verifyDisabled', 'must verify'),
                          ('gpg-verify-summaryDisabled', 'must verify')]:
        policy = signing.copy()
        if label.endswith('Disabled'):
            policy[label.removesuffix('Disabled')] = 'false'
        refusals[label] = dict(exit=1, error=reason, deployment=dict(commit=check.SHIPPING, origin='offline-switch-test'),
                               signingPolicy=policy, keyringSha256='a' * 64)
    destination = '/tmp/home/.var/app/example/data/profile'
    result = dict(predecessor=check.SHIPPING, candidate=initial['commit'],
                  testOrigin=dict(fingerprint='A' * 40, policy=signing.copy()), originRefusals=refusals,
                  runningPredecessor=dict(exit=1, message='Close the .NET Flatpak in every session'),
                  latePredecessor=dict(exit=1, message='Cannot verify a matching process (PID 12)', hostImageProbe=''),
                  restoreWhileWatching=dict(exit=1, message='The Flatpak profile is in use.'), donorRows=rows(1),
                  sessions=starts(initial, 2), firstReturnedRows=rows(len(assets)-1), finalRows=rows(len(assets)),
                  lastSignedStartRequests=[['GET', '/api/server/ping', 200], ['POST', '/api/assets', 400]],
                  uploadCount=len(assets), lastSignedUploadProbe=dict(kind='empty-permission-probe', bodyBytes=84, status=400))
    result['sessions'][0]['destination'] = destination
    if upgrade:
        inputs['profileSuccessor'] = current
        pending = dict(state='updating', fromCommit=initial['commit'], toCommit=current['commit'],
                       format='ifw-flatpak-writer-update-v2', generation='b' * 64, sourcePolicy='origin:' + 'c' * 64,
                       fromWorkerSha256=initial['files'][check.WORKER], toWorkerSha256=current['files'][check.WORKER])
        installed = dict(commit=current['commit'], origin='offline-switch-test')
        result['secondRustPackage'] = dict(interruption=dict(stoppedHostExit=-9, pending=pending, installed=installed),
                                           signingPolicy=signing, fingerprint='A' * 40, keyring='a' * 64,
                                           signedPredecessor=check.SHIPPING, origin='offline-switch-test',
                                           ready=dict(pending, state='ready'), activeWatcher=dict(exit=1, message='Busy'),
                                           staleOrigin=dict(exit=1, message='Unapproved predecessor'),
                                           unsignedSummary=dict(exit=1, message='No summary.sig'),
                                           beforeConfirmation=dict(exit=1, message=destination + ' --update-imported-profile --from-origin'),
                                           oldRust=dict(exit=1, message=destination), repeatConfirmation=dict(exit=0),
                                           sessions=starts(current, 3))
    sessions = [dict(exit=0, architecture='x86_64', gui=dict(pid=i), instance=str(i)) for i in range(10, 16)]
    return inputs, dict(completed=True, desktopSessions=sessions, installedProfileCopy=result)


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

    def test_require_the_actual_refusal_and_successful_desktop_exits(self):
        inputs, report = sample(False)
        result = report['installedProfileCopy']
        for value in (None, True, 0, -9, '1'):
            with self.subTest(value=value), patch.dict(result['runningPredecessor'], exit=value):
                with self.assertRaises(ValueError):
                    check.verify(inputs, report, False)
        for key in ('runningPredecessor', 'latePredecessor', 'restoreWhileWatching'):
            with self.subTest(key=key), patch.dict(result[key], message='Unrelated process error'):
                with self.assertRaises(ValueError):
                    check.verify(inputs, report, False)
        late = result['latePredecessor']
        with patch.dict(late, message='matching process (PID 13)'):
            with self.assertRaises(ValueError):
                check.verify(inputs, report, False)
        with patch.dict(late, message='Permission denied'):
            with self.assertRaises(ValueError):
                check.verify(inputs, report, False)
            late['hostImageProbe'] = 'readlink: Permission denied'
            check.verify(inputs, report, False)
        with patch.dict(late, message='Close the shipping .NET Flatpak'):
            check.verify(inputs, report, False)
        for value in (False, 1, None):
            with self.subTest(exit=value), patch.dict(report['desktopSessions'][4], exit=value):
                with self.assertRaises(ValueError):
                    check.verify(inputs, report, False)

    def test_process_guard_needs_both_verified_images_and_an_independent_lock_refusal(self):
        for upgrade in (False, True):
            inputs, report = sample(upgrade)
            result = report['installedProfileCopy']
            live = result['sessions'][1]
            probes = [dict(role=role, pid=live[role], exit=1, output='',
                           error=f"readlink: /proc/{live[role]}/exe: Permission denied")
                      for role in ('pid', 'workerPid')]
            result['restoreLiveEvidence'] = dict(markerBusy=True, probes=probes)
            result['separateSharedLockRefusal'] = dict(
                exit=1, message='The Flatpak profile is in use. Close its editor and worker before switching.')
            check.verify(inputs, report, upgrade)
            refusal = result['restoreWhileWatching']
            for role in ('pid', 'workerPid'):
                refusal['message'] = (f"Cannot verify the executable of a matching process (PID {live[role]}). "
                                      "Close any running Immich Folder Watch sessions or retry from a host session "
                                      "with access to that process. Permission denied (os error 13)")
                check.verify(inputs, report, upgrade)
            for record, changes in (
                    (result, {'restoreLiveEvidence': None}),
                    (result['restoreLiveEvidence'], {'markerBusy': False}),
                    (result['restoreLiveEvidence'], {'probes': probes[:1]}),
                    (probes[0], {'exit': True}), (probes[1], {'pid': live['pid']}),
                    (probes[1], {'error': 'Permission denied'}),
                    (result['separateSharedLockRefusal'], {'message': 'Unrelated error'}),
                    (result['separateSharedLockRefusal'], {'exit': 0}),
                    (refusal, {'message': refusal['message'].replace(f"PID {live['workerPid']}", 'PID 999')}),
                    (refusal, {'message': 'An unrelated profile is in use.'}),
                    (refusal, {'message': 'Permission denied'})):
                with self.subTest(upgrade=upgrade, changes=changes), patch.dict(record, changes):
                    with self.assertRaises(ValueError):
                        check.verify(inputs, report, upgrade)

    def test_last_signed_requests_must_confirm_one_permission_probe(self):
        inputs, report = sample(False)
        for statuses in ([], [200], [400, 400]):
            report['installedProfileCopy']['lastSignedStartRequests'] = [['POST', '/api/assets', s] for s in statuses]
            with self.subTest(statuses=statuses), self.assertRaises(ValueError):
                check.verify(inputs, report, False)

    def test_signed_origin_and_deliberately_disabled_policy_controls(self):
        inputs, report = sample(False)
        result = report['installedProfileCopy']
        refusals = result['originRefusals']
        for label, key, value in [('priorRef', 'error', 'I/O error'), ('unsignedCommit', 'exit', 0),
                                  ('unsignedSummary', 'keyringSha256', 'd' * 64),
                                  ('gpg-verifyDisabled', 'signingPolicy', result['testOrigin']['policy'])]:
            with self.subTest(label=label), patch.dict(refusals[label], {key: value}):
                with self.assertRaises(ValueError):
                    check.verify(inputs, report, False)
        del refusals['commitSignedOnlyByAnotherKey']
        with self.assertRaises(ValueError):
            check.verify(inputs, report, False)

    def test_upgrade_requires_signed_policy_and_writer_exclusion(self):
        inputs, report = sample(True)
        second = report['installedProfileCopy']['secondRustPackage']
        for key in ('activeWatcher', 'oldRust', 'beforeConfirmation', 'staleOrigin'):
            with self.subTest(key=key), patch.dict(second[key], message='I/O error'):
                with self.assertRaises(ValueError):
                    check.verify(inputs, report, True)
        for change in (dict(fingerprint='D' * 40), dict(keyring='e' * 64), dict(signingPolicy={}),
                       dict(repeatConfirmation=dict(exit=False)), dict(unsignedSummary=dict(exit=0))):
            with self.subTest(change=change), patch.dict(second, change):
                with self.assertRaises(ValueError):
                    check.verify(inputs, report, True)
        for change in (dict(format='other'), dict(generation=''), dict(sourcePolicy='unverified')):
            with self.subTest(change=change), patch.dict(second['interruption']['pending'], change), \
                    patch.dict(second['ready'], change):
                with self.assertRaises(ValueError):
                    check.verify(inputs, report, True)
        second['interruption']['installed']['commit'] = 'unrelated'
        with self.assertRaises(ValueError):
            check.verify(inputs, report, True)


if __name__ == '__main__':
    unittest.main()
