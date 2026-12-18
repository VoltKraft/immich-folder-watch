"""Host-only staging and receipt checks for the disposable clock and notification trial."""
import base64
from contextlib import nullcontext
from copy import deepcopy
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from zipfile import ZipFile

import clock_notifications as suite
import install


def clock(label, mode, cleanup):
    live = label in ('live', 'upgrade')
    atomic = label == 'atomic'
    asset = 'test-original'
    def state(stamp, mapped=False):
        entries = [dict(asset_id='initial')]
        if mapped:
            entries.append(dict(asset_id=asset))
        return dict(sync_entries=entries, sync_account_status=[
            dict(account_scope='scope', rowid=1, last_successful_sync_utc=stamp)])
    cut = 1 if atomic else 2
    end = cut if mode == 'sync' else 3
    codes = [201] if mode == 'sync' else [201, 200]
    return dict(mode=mode, cleanup=cleanup, expected='atomic' if atomic else 'split',
                interruption='writer reservation between commits' if live else 'mapping schema refused after server acknowledgement',
                workerPid=7, killedProcessExit=1, mappingDiagnostic=None if live else ['refused'],
                before=state(1), interrupted=state(cut), recovered=state(end, not cleanup),
                assetId=asset, posts=[dict(id=asset, originalSha256=asset, httpStatus=code) for code in codes],
                albumAssignments=[asset]*len(codes), newFileIdentity=[1, 2], recoveredFileIdentity=None if cleanup else [1, 2],
                recoveryScan=dict(lastSuccessfulSync=end), quietRestart=dict(unchanged=1 if cleanup else 2,
                    uploaded=0, downloaded=0, pending=0, failed=0))


def sample():
    control = suite.CONTROL['workerSha256']
    current = suite.PAIR[suite.WORKER]
    files = {'app/'+k: v for k, v in suite.PAIR.items()}
    files['clock-control/'+suite.WORKER] = control
    inputs = dict(revision=suite.REVISION, packageSha256=suite.PACKAGE, trial=suite.MODE,
                  files=files, clockControl=dict(suite.CONTROL))
    desktop = dict(session=1, explorer=11, fs='NTFS', label='IFWDesktop', user='ifw-ui', administrator=False,
                   preparationMediumAbsent=True, logonCleanup=True)
    prefs = dict(before=dict(master='Off', dnd='On'), after=dict(master='On', dnd='Off'))
    action = dict(previous=False, notificationSettings=deepcopy(prefs), restoredSettings=dict(after=dict(prefs['before'])),
                  transferClock=1, row=['photo', 'failure-notice-original'],
                  ui=dict(wasHidden=True, activatedByShellClick=True, nativeShown=True, shellPid=11,
                          uiAfterActivation='Overview', message=suite.MESSAGES['sync'], exit=0, recovered=True,
                          savedHttp='On', draftHttpBefore='Off', draftHttpAfter='Off'))
    delivery = dict(previous=False, row=['photo', 'independent-during-delivery-failure'], clock=1,
                    ui=dict(knownShellRefusal=True, deliveryBanner=True, visibleAcceptedWarning=True,
                            watcherPreserved=True, draft='staged', quitExit=0, editorPid=3, reopenedEditor=4,
                            oldExplorer=11, restoredExplorer=12, diagnosis=dict(
                                acceptedBody='Your requested scan has finished.', nextBody=suite.MESSAGES['access'])))
    order = dict(orders={}, notificationSettings=deepcopy(prefs), restored=dict(prefs['before']))
    for first, other in [('sync', 'access'), ('access', 'sync')]:
        pages = ['Overview' if first == 'sync' else 'Connection', 'Overview']
        popups = [dict(message=suite.MESSAGES[name], page=page, shellPid=8)
                  for name, page in zip((first, other), pages)]
        order['orders'][first] = dict(first=first, previous=False, row=['photo', 'order-original'], transferClock=1,
                                      ui=dict(directConnectionButton=True, shown=2, quitExit=0, secondsBetween=12, popups=popups))
    clocks = {label: dict(workerSha256=current if label == 'atomic' else control,
                         recoveryWorkerSha256=control if label in ('live', 'split') else current,
                         cases=[clock(label, mode, cleanup) for mode, cleanup in suite.CASES]) for label in suite.CLOCKS}
    return inputs, desktop, dict(session=1, sourceRevision=suite.REVISION, packageSha256=suite.PACKAGE,
        standardUser=True, architecture='AMD64', sha256=dict(suite.PAIR), control=dict(suite.CONTROL), profilesRemoved=True,
        notices=dict(action=action, order=order, delivery=delivery), clocks=clocks, errors={}, missedIntervals=[])


class ClockNotifications(unittest.TestCase):
    def test_isolated_staging_keeps_both_console_guards(self):
        with tempfile.TemporaryDirectory() as name:
            job = Path(name)
            with mock.patch.object(suite, 'control_worker', return_value=b'fixture'):
                files = suite.stage(job)
            self.assertEqual(files, {p.relative_to(job).as_posix(): sha256(p.read_bytes()).hexdigest()
                                    for p in job.rglob('*') if p.is_file()})
            guest = (job/'windows_guest.py').read_text()
            delivery = (job/'notification_delivery.ps1').read_text()
            self.assertIn(r'ifw-desktop-qa\ifw-ui', guest)
            self.assertIn(r'IFW-DESKTOP-QA\ifw-ui', delivery)
            self.assertIn('IsUserAnAdmin()', guest)
            self.assertIn('hasNetworkAdapter', guest)
            self.assertIn('GetOwner', delivery)
            self.assertIn("$env:SESSIONNAME -ine 'Console'", delivery)
            self.assertIn('[IfwNoticeConsole]::WTSGetActiveConsoleSessionId()', delivery)
            self.assertLess(delivery.index('Focus-ReopenedEditor'), delivery.index("Select-Page 'Settings'"))
            restored = delivery.split('$newShell=Wait-RestoredShell', 1)[1]
            self.assertLess(restored.index('Focus-ReopenedEditor'), restored.index("Select-Page 'Overview'"))
            self.assertIn('not on_console()', guest)
            self.assertIn('accepted_clock.py', files)
            self.assertTrue(all('notification_'+k+'.py' in files for k in suite.NOTICES))

    def test_active_console_required_even_when_sessionname_is_missing(self):
        state = {'__name__': 'guest', '__file__': __file__}
        exec(dict(suite.observer_sources())['windows_guest.py'], state)
        with mock.patch.object(ctypes, 'windll', create=True) as dll, mock.patch.dict(os.environ, {}, clear=True):
            kernel = dll.kernel32
            def identify(pid, output):
                self.assertEqual(pid, os.getpid())
                ctypes.cast(output, ctypes.POINTER(ctypes.c_uint32))[0] = process
                return success
            kernel.ProcessIdToSessionId.side_effect = identify
            for label, process, active, success, allowed in (
                    (None, 2, 2, True, True), ('Console', 2, 2, True, True),
                    ('RDP-Tcp#1', 2, 2, True, False), (None, 0, 0, True, False),
                    ('Console', 2, 1, True, False), (None, 2, 2, False, False),
                    (None, 0xffffffff, 0xffffffff, True, False)):
                if label is None:
                    os.environ.pop('SESSIONNAME', None)
                else:
                    os.environ['SESSIONNAME'] = label
                kernel.WTSGetActiveConsoleSessionId.return_value = active
                self.assertEqual(bool(state['on_console']()), allowed)

    def test_delivery_diagnostics_keep_only_fixed_stages_and_numeric_frames(self):
        with tempfile.TemporaryDirectory() as name:
            home = Path(name)
            (home/'begin-check').touch()
            (home/'other').touch()
            marker = home/'notice-failure.json'
            marker.write_text(json.dumps(dict(line=8, stack=[2, 8], hr=-1, other='private')))
            self.assertEqual(suite.delivery_failure(home), dict(stages=['begin-check'], line=8, stack=[2, 8], hr=-1))
            marker.write_text(json.dumps(dict(line=8, stack=['private'], hr=-1)))
            self.assertEqual(suite.delivery_failure(home), dict(stages=['begin-check']))

    def test_order_diagnostic_separates_orders_and_omits_raw_text(self):
        source = dict(suite.observer_sources())['notification_order.ps1']
        self.assertTrue(source.startswith(b'try {\n'))
        self.assertTrue(source.endswith(suite.NOTICE_FAILURE))
        self.assertTrue(source.rstrip().endswith(b'throw\n}'))
        with tempfile.TemporaryDirectory() as name:
            home = Path(name)
            (home/'access').mkdir()
            (home/'access/access.jpg').write_bytes(b'private')
            self.assertEqual(suite.order_failure(home), {'access': dict(stages=['access.jpg'])})
            folder = home/'sync'
            folder.mkdir()
            (folder/'sync').touch()
            (folder/'stderr').write_text('private')
            marker = folder/'notice-failure.json'
            marker.write_text(json.dumps(dict(line=12, stack=[12, 88], hr=-2, command='private')))
            self.assertEqual(suite.order_failure(home)['sync'], dict(stages=['sync'], line=12, stack=[12, 88], hr=-2))
            for bad in ('{', '[]', 'null', '[1]', json.dumps(dict(line=True, stack=[], hr=1)),
                        json.dumps(dict(line=5, stack=[1]*9, hr=-2))):
                marker.write_text(bad)
                self.assertEqual(suite.order_failure(home)['sync'], dict(stages=['sync']))

    def test_control_rejects_another_archive_revision_or_worker(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)/'old.zip'
            with ZipFile(path, 'w') as archive:
                archive.writestr('immich-folder-watch-windows-x64/REVISION.txt', 'e'*40)
                archive.writestr('immich-folder-watch-windows-x64/'+suite.WORKER, b'fixture')
            with self.assertRaisesRegex(ValueError, 'archive'):
                suite.control_worker(path)
            with mock.patch.dict(suite.CONTROL, packageSha256=sha256(path.read_bytes()).hexdigest()):
                for overrides in [dict(revision='e'*40), dict(workerSha256=sha256(b'fixture').hexdigest())]:
                    with self.subTest(values=overrides), mock.patch.dict(suite.CONTROL, overrides):
                        with self.assertRaisesRegex(ValueError, 'worker or revision'):
                            suite.control_worker(path)

    def test_only_the_original_candidate_is_admitted(self):
        for revision, archive, entries in [('a'*40, suite.PACKAGE, suite.PAIR),
                                           (suite.REVISION, 'b'*64, suite.PAIR),
                                           (suite.REVISION, suite.PACKAGE, {suite.WORKER: 'c'*64})]:
            with self.assertRaisesRegex(ValueError, 'bc7b7918'):
                suite.check_package(revision, archive, entries)

    def test_prepare_refuses_before_creating_the_seed(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            receipt = root / 'receipt.json'
            receipt.write_text(json.dumps(dict(revision='a'*40, packageSha256=suite.PACKAGE,
                                                repeatSha256=suite.PACKAGE, entries=suite.PAIR)))
            with mock.patch.object(install.bootstrap, 'digest', side_effect=[
                    install.bootstrap.ISO_SHA, install.bootstrap.PYTHON_SHA, suite.PACKAGE]):
                with self.assertRaisesRegex(ValueError, 'bc7b7918'):
                    install.prepare(root, None, None, None, receipt, 'encrypted-local', suite.MODE, None)
            self.assertFalse((root / 'seed').exists())

    def test_replay_keeps_bounded_live_misses_distinct_from_failures(self):
        inputs, desktop, result = sample()
        miss = dict(label='upgrade', mode='sync', cleanup=False, attempt=1, reason=suite.MISSED)
        result['missedIntervals'].append(miss)
        install.validate_result(inputs, desktop, result)
        for field in (dict(label='atomic'), dict(reason='changed transfer'), dict(attempt=2)):
            result['missedIntervals'] = [{**miss, **field}]
            with self.assertRaisesRegex(ValueError, 'observation miss'):
                install.validate_result(inputs, desktop, result)

    def test_host_replay_and_original_failure_receipt(self):
        inputs, desktop, result = sample()
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            for failed in (False, True):
                if failed:
                    result['errors']['live'] = dict(line=249)
                raw = json.dumps(result).encode()
                stats = dict(desktop=desktop)
                install.save_result(root, inputs, stats, base64.b64encode(raw))
                self.assertEqual((root/'native-com1-result.json').read_bytes(), raw)
                self.assertIs(stats['uiResultAccepted'], not failed)
                if failed:
                    with self.assertRaises(RuntimeError):
                        install.require_combined_checks(inputs, stats)
                else:
                    install.require_combined_checks(inputs, stats)

    def test_reject_crossed_inputs_and_missing_observations(self):
        for field in ('revision', 'packageSha256', 'workerSha256'):
            inputs, desktop, result = sample()
            result['control'][field] = 'other'
            with self.subTest(field=field), self.assertRaises(ValueError):
                install.validate_result(inputs, desktop, result)
        for change in (
                lambda r: r.update(session=2),
                lambda r: r.update(profilesRemoved=False),
                lambda r: r.update(sourceRevision='1'*40),
                lambda r: r['clocks']['upgrade'].update(recoveryWorkerSha256=suite.CONTROL['workerSha256']),
                lambda r: r['clocks']['atomic']['cases'].pop(),
                lambda r: r['clocks']['atomic']['cases'][0]['interrupted']['sync_account_status'][0].update(last_successful_sync_utc=2),
                lambda r: r['clocks']['split']['cases'][0]['quietRestart'].update(uploaded=1),
                lambda r: r['notices']['action']['ui'].update(activatedByShellClick=False),
                lambda r: r['notices']['delivery']['ui'].update(watcherPreserved=False),
                lambda r: r['notices']['delivery']['ui'].update(restoredExplorer=11),
                lambda r: r['notices']['order']['restored'].update(master='On'),
                lambda r: r['notices']['order']['orders']['access']['ui']['popups'].reverse(),
                lambda r: r['notices']['order']['orders']['sync']['ui'].update(secondsBetween=300)):
            inputs, desktop, result = sample()
            change(result)
            with self.subTest(line=change.__code__.co_firstlineno), self.assertRaises((RuntimeError, ValueError)):
                install.validate_result(inputs, desktop, result)

    def test_only_exact_live_miss_can_repeat_with_another_profile(self):
        with tempfile.TemporaryDirectory() as name:
            area = Path(name)
            fake = area/'worker'
            fake.write_bytes(b'fake')
            fixture = dict(KEY='fixture', running_peer=lambda *_: nullcontext())
            for label, reason, count in (('live', suite.MISSED, suite.LIVE_ATTEMPTS),
                                         ('upgrade', 'wrong clock', 1), ('split', suite.MISSED, 1)):
                misses = []
                run = fixture['run_trial'] = mock.Mock(side_effect=AssertionError(reason))
                with mock.patch.object(suite.runpy, 'run_path', return_value=fixture), self.assertRaises(AssertionError):
                    suite.run_clocks(label, fake, fake, area, misses)
                self.assertEqual(run.call_count, count)
                self.assertEqual([m['attempt'] for m in misses], list(range(1, count+1)) if count > 1 else [])
                self.assertEqual(len({call.args[1] for call in run.call_args_list}), count)
                self.assertEqual(list(area.iterdir()), [fake])
