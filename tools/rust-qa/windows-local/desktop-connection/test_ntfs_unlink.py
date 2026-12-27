"""Check workspace selection, guest scripts and COM1 evidence without booting Windows."""
import base64
from contextlib import ExitStack
import ctypes
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import candidate_pair
import install
import ntfs_active_history as active
import ntfs_profile_media as media
import ntfs_replacements as replacements
import ntfs_transfers as transfers
import ntfs_unlink as trial
from test_ntfs_album_history import evidence as album_history_result
from test_ntfs_restart import evidence as restart_evidence


REVISION = 'c' * 40


def archive(path, targets, *, worker_kind='bin', worker_package='immich_folder_watch', owners=None, **overrides):
    binaries = {}
    messages = []
    with ZipFile(path, 'w') as package:
        for index, target in enumerate(targets):
            name = f'{target}-{index}.exe'
            program = name.encode()
            original = 'D:\\build\\' + name
            kind = [worker_kind if target == trial.WORKER_BIN else 'lib']
            owner = worker_package if target == trial.WORKER_BIN else target
            if target in trial.START_OWNERS:
                kind = ['test']
                owner = (owners or trial.START_OWNERS)[target]
            messages.append(dict(reason='compiler-artifact', profile=dict(test=True), executable=original,
                                 package_id=owner, target=dict(name=target, kind=kind)))
            binaries[name] = dict(package=owner, target=target, kind=kind, original=original,
                                  sha256=hashlib.sha256(program).hexdigest())
            package.writestr(name, program)
        stream = '\n'.join(map(json.dumps, messages)).encode()
        receipt = dict(suite='workspace', revision=REVISION, target='x86_64-pc-windows-msvc', binaries=binaries,
                       lockSha256=trial.digest(install.REPO/'rust/Cargo.lock'),
                       compilerSha256=hashlib.sha256(stream).hexdigest())
        package.writestr('compiler.jsonl', stream)
        package.writestr('build.json', json.dumps(dict(receipt, **overrides)))
    return trial.digest(path)


def synthetic_result(*, guards=False, revision=REVISION):
    pair = {name: str(i)*64 for i, name in enumerate(install.PACKAGE_FILES) if name.endswith('.exe')}
    inputs = dict(trial='ntfs-unlink', revision=revision, packageSha256='a'*64, unlinkWorkspace={'test': True},
                  files={'app/'+n: sha for n, sha in pair.items()})
    desktop = dict(session=2, explorer=11, fs='NTFS', label='IFWDesktop', user='ifw-ui',
                   administrator=False, preparationMediumAbsent=True, logonCleanup=True)
    plan = trial.TESTS
    if guards:
        plan = plan | trial.GUARD_TESTS
        harnesses = {}
        for i, (target, (_, filename)) in enumerate(trial.harnesses(revision).items(), 1):
            inputs['files'][filename] = str(i+4)*64
            harnesses[target] = dict(name=f'{target}-original.exe', sha256=inputs['files'][filename])
        inputs['unlinkWorkspace'].update(guardTests=True, harnesses=harnesses)
    tests = {key: dict(exit=0, log=f'test {test} ... ok\ntest result: ok. 1 passed; 0 failed; '
                       '0 ignored; 0 measured; 5 filtered out;') for key, (_, test) in plan.items()}
    names = {}
    for mode in ('unlink', 'move-then-unlink', 'hard-link', 'win32-delete', 'legacy-disposition', 'legacy-hard-link',
                 'cancel-disposition', 'delete-both-links', 'cancel-final-link'):
        counts = dict(before=1, afterMove=1, twoNames=2, afterFirstRemoval=1, clearedWithDeleterOpen=1,
                      movedOutsideAfterCancel=1, markedWithDeleterOpen=0, survivingLink=1,
                      afterUnlink=int(mode in ('hard-link', 'legacy-hard-link')))
        names[mode] = {phase: dict(fileStandardLink=dict(ntstatus='0x0', returned=12, accessible=count))
                       for phase, count in counts.items()}
    albums = {}
    for case in trial.CASES:
        asset = 'photo-000' if case == 'cancelFirst' else 'photo-256'
        trash = case in ('immediate', 'delayed', 'survivingLink')
        before = [10, asset, 'Large Album', 0, None]
        after = [*before[:3], 1, '2026-12-17T00:00:00Z'] if trash else before.copy()
        changes = [['DELETE', '/api/assets', dict(ids=[asset], force=False)]] if trash else []
        original = hashlib.sha256(('synthetic original ' + asset).encode()).hexdigest()
        albums[case] = dict(workerSha256=pair[trial.WORKER], asset=asset, unaffectedOriginals=256, localAbsent=True,
                            trashed=trash, mutations=changes, before=before, after=after, restartExitCode=0, restartErrors=[],
                            restart=dict(uploaded=0, downloaded=0, unchanged=256, pending=0, failed=0),
                            moveOutside=dict(remoteActive=True), retainHardLink=dict(remoteActive=True),
                            beforeOutsideUnlink=dict(remoteActive=True), unlinkedOutside=True,
                            windowsWorkerHandle=dict(afterDownload=dict(workerHoldsFile=True), beforeMove=dict(workerHoldsFile=True)),
                            replacedThenMoved=dict(unavailablePass=1, oldFileId=2, copyFileId=3),
                            restoredLocalEdit=dict(postRemovalOriginalsRead=[asset]),
                            cancelledDisposition=dict(whilePending=dict(pageTwoRequests=3, mutations=[], row=before.copy()),
                                                      survivingOriginalSha256=original))
    offline = albums['offlineEdit']
    content = b'synthetic original photo-256'
    offline['windowsWorkerHandle']['beforeOfflineUnlink'] = dict(workerHoldsFile=True)
    offline['restoredLocalEdit'].update(
        originalSha256=hashlib.sha256(content).hexdigest(),
        offlineEditSha256=hashlib.sha256(b'X' * len(content)).hexdigest(),
        reopenedUnchanged=257, reopenedPages=1, originalsThroughStop=['photo-256'],
        observations=[dict(pages=2, originals=1, failed=1, errors=['restored local file differs']),
                      dict(pages=3, originals=1, failed=1, errors=['local absence was not observed'])])
    albums['delayed']['settledBeforeMove'] = {'failed': 0}
    report = dict(architecture='AMD64', standardUser=True, sourceRevision=revision, packageSha256=inputs['packageSha256'],
                  unlinkWorkspace=inputs['unlinkWorkspace'], sha256=pair, temporaryProfilesRemoved=True,
                  tests=tests, names=names, albums=albums, errors={})
    return inputs, desktop, report


def restored_album_result(worker):
    cold = runpy.run_path(str(install.QA/'cold_album_membership.py'))
    photo = cold['PHOTO']
    original = dict(device=3, fileId='201', mtimeNs='1717060500000000000',
                    sha256=hashlib.sha256(photo).hexdigest())
    rows = {name: dict(path='photo.jpg', id=cold['ASSET'], album=album, status=0, direction=1, rowId=index,
                       synchronizedAt='2026-12-14T01:02:03.0000000+00:00')
            for index, (name, album) in enumerate((('first', 'One'), ('second', 'Two')), 1)}
    cases = {}
    for case in ('unchanged', 'edited', 'replaced'):
        retained = original.copy()
        if case == 'edited':
            retained['sha256'] = hashlib.sha256(b'E' * len(photo)).hexdigest()
        if case == 'replaced':
            retained['fileId'] = '202'
        failed = int(case != 'unchanged')
        cases[case] = dict(restarts=[dict(failed=failed, unchanged=2-failed) for _ in range(2)],
                           original=original.copy(), retained=retained, explicitRecovery=case == 'edited',
                           mappings=rows)
    return dict(workerSha256=worker, control=False, cases=cases)


def peer_result(worker):
    def stamp(minute, second):
        return f'2026-12-16T00:{minute:02}:{second:02}.0000000+00:00'

    def case(previous):
        scans = []
        mappings = {}
        for index in range(4):
            minute, second = 1 + index//2, (index % 2)*10
            pulled = ['winter'] if index == 0 else []
            if index == (0 if previous else 2):
                pulled.append('summer')
            scan = dict(downloaded=len(pulled), uploaded=0, failed=0, pending=0,
                        unchanged=(0, 1, 2 if previous else 1, 2)[index])
            for key in pulled:
                inode = 3 if key == 'summer' else 2
                data = b'\xff\xd8synthetic ' + key.encode() + b' original\xff\xd9'
                mappings[key] = dict(rowId=inode, rowSha256=str(inode)*64, synchronized=stamp(minute, second+1),
                                     file=[1, inode, 1, len(data), hashlib.sha256(data).hexdigest()])
            scans.append(dict(started=stamp(minute, second), finished=stamp(minute, second+2),
                              lists=[None, 'summer', 'winter'], tombstonePresent=index < 2,
                              originals=pulled, mappings=mappings.copy(), scan=scan,
                              clock=max(row['synchronized'] for row in mappings.values())))
        return dict(workerSha256=trial.PEER_INPUTS['workerSha256'] if previous else worker,
                    markedPath='Mirror/Summer/remote.jpg', markedAssetId=None,
                    marked=stamp(0, 0), expires=stamp(2, 0), scans=scans)

    return dict(previous=case(True), candidate=case(False))


def peer_package(root):
    package = root/'immich-folder-watch-windows-x64.zip'
    prefix = 'immich-folder-watch-windows-x64/'
    payload = b'synthetic previous worker'
    with ZipFile(package, 'w') as archive:
        archive.writestr(prefix+'REVISION.txt', trial.PEER_INPUTS['revision'])
        archive.writestr(prefix+trial.WORKER, payload)
    pins = dict(packageSha256=trial.digest(package), workerSha256=hashlib.sha256(payload).hexdigest())
    receipt = dict(revision=trial.PEER_INPUTS['revision'], entries={trial.WORKER: pins['workerSha256']},
                   packageSha256=pins['packageSha256'], repeatSha256=pins['packageSha256'])
    (root/'windows-package.json').write_text(json.dumps(receipt), encoding='utf-8')
    return pins


def account_tombstone_result(worker):
    def stamp(minutes, seconds):
        return f'2026-12-14T01:{minutes:02}:{seconds:02}.0000000+00:00'

    cases = []
    for scope in ('asset', 'nested', 'separate'):
        for order in (['Summer', 'Winter'], ['Winter', 'Summer']):
            scans = []
            transfer = 0 if scope == 'separate' else 2
            for index in range(4):
                clock = stamp(0, 0) if index < transfer else stamp(1 if transfer == 0 else 2, 1)
                scan = dict(uploaded=0, downloaded=int(index == transfer), unchanged=int(index > transfer),
                            pending=0, failed=0, errors=[], lastSuccessfulSync=clock)
                minute, second = 1 + index//2, (index % 2)*10
                scans.append(dict(started=stamp(minute, second), finished=stamp(minute, second+2),
                                  lists=['summer', 'winter'], originals=['remote-id'] if index == transfer else [],
                                  scan=scan, clock=clock, tombstonePresent=index < 2,
                                  mappingSha256=None if index < transfer else 'b'*64,
                                  file=None if index < transfer else [4, 17, 1, 84, active.DOWNLOAD]))
            cases.append(dict(scope=scope, order=order, scans=scans, marked=stamp(0, 0), expires=stamp(2, 0),
                              markedAssetId='remote-id' if scope == 'asset' else None,
                              markedPath='Summer/remote.jpg' if scope == 'asset' else 'Summer/Winter/remote.jpg',
                              targetPath='Summer/Winter/remote.jpg' if scope == 'nested' else 'Winter/remote.jpg',
                              donorRetained=True, fixturesRemoved=True))
    return dict(workerSha256=worker, cases=cases)


def active_history_result(worker, revision):
    clock = '2026-12-14T01:02:03.0000000+00:00'

    def scan(up=0, down=0, same=0, error=None):
        return dict(uploaded=up, downloaded=down, unchanged=same, pending=0, failed=int(bool(error)),
                    errors=[error] if error else [], lastSuccessfulSync=clock)

    result = {}
    for name, count in (('boundary', 100_001), ('wide', 99_999), ('large', 320_000)):
        result[name] = dict(workerSha256=worker, sourceRevision=revision, previous=False, historyPreserved=True,
                            scanElapsedNs=dict(firstScan=100, download=300, reopened=200),
                            historyRows=count, historyTextBytes=count*710, databaseBytes=count*1250,
                            historySha256='3'*64, uploadSha256=active.UPLOAD, downloadSha256=active.DOWNLOAD,
                            selectedIds=['local-id', 'remote-id'], clock=clock, firstScan=scan(up=1),
                            download=scan(down=1), reopened=scan(same=2))
    for name, count in (('guards', 513), ('filter', 100_001)):
        results = dict(filter_change=dict(historyRows=count, historySha256='4'*64, membershipGenerations=[1, 2, 3],
                                          staleReceipt=False, originalMembershipRestored=True, excluded=scan(),
                                          restored=scan(same=1), uploads=0, deletes=[], originals=['remote-id']))
        if name == 'guards':
            results.update(
                tombstone=dict(heldScans=[scan(), scan()], afterExpiry=scan(down=1), restarted=scan(same=1),
                               uploads=0, deletes=[], originals=['remote-id']),
                duplicate=dict(watched=scan(same=1), refused=scan(error='make local deletion ambiguous'),
                               restarted=scan(error='make local deletion ambiguous'), uploads=1, deletes=[], originals=[]),
                malformed=dict(refused=scan(error='invalid stored value in last_write_time_utc'),
                               recovered=scan(up=1, down=1), restarted=scan(same=2), uploads=1, deletes=[],
                               originals=['remote-id']))
        result[name] = dict(workerSha256=worker, seedSha256=worker, excludedRows=count, results=results)
    return result


def replacement_result(worker):
    def stamp(second):
        return f'2026-01-02T00:{second//60:02}:{second%60:02}.0000000+00:00'

    def row(asset, album, at, size, number=1, status=0):
        return dict(asset=asset, album=album, direction=int(asset != 'uploaded-x.jpg'), size=size,
                    rowId=number, synchronized=stamp(at), status=status, expires=stamp(120) if status else None,
                    sha256=str(number)*64)

    def scan(at, upload=0, error=None):
        return dict(uploaded=upload, downloaded=0, pending=0, failed=int(bool(error)), lastSuccessfulSync=stamp(at),
                    errors=[error] if error else [], syncError=error)

    result = dict(workerSha256=worker, cases=[], localTrash=[])
    for kind, order in replacements.CASES:
        published = kind in replacements.MIRRORS
        albums = ['summer', 'winter'] if published else ['winter']
        seed = dict(clock=stamp(0), rows=[row('remote-id', 'Summer', 0, 160, status=int(kind != 'retained'))])
        if kind.endswith('-tick'):
            seed['rows'][0]['expires'] = '2026-01-02T00:02:00.0000001+00:00'
        case = dict(kind=kind, order=order, initial=seed, listed=albums, donorRetained=True, fixturesRemoved=True)
        case['winterInitially'] = [] if kind.startswith('unlisted') or kind == 'published' else [
            'remote-id' if published else 'winter-id']
        if 'Library' in order or kind in replacements.GAP:
            case.update(winterInitially=[], albumName='' if 'Library' in order else 'Winter',
                        excluded=['y.jpg'], previousInTrash=True)
            if 'Library' in order:
                case['listed'] = [None, 'summer', 'winter']
        if kind != 'vacant':
            case['edited'] = case['preserved'] = [2, 45, 1, 200, 160, replacements.LOCAL]
        if kind in replacements.GAP:
            case['gap'] = dict(started=stamp(122), sources=[['elsewhere', 'uploadAll', False]],
                               scan=dict(scan(0), unchanged=0), inactive=seed,
                               selected=seed, file=case['edited'], original=[2, 45, 1, 100, 160, replacements.REMOTE])
        if kind in replacements.OCCUPIED:
            error = replacements.CONFLICT if kind in replacements.CONFLICTS else None
            started = 125 if kind in replacements.EXPIRED else 5
            after = dict(seed, clock=stamp(started+7))
            case.update(started=stamp(started), finished=stamp(started+10), cleanup=[replacements.INDEPENDENT],
                        originals=['uploaded-y.jpg'], requests=[['uploaded-y.jpg', stamp(started+5)]],
                        mutations=[['POST', 'y.jpg', replacements.INDEPENDENT]], scan=scan(started+7, 1, error),
                        restart=scan(started+7, error=error), after=after, reopened=after)
        else:
            asset, size, digest = ('remote-id', 160, replacements.REMOTE) if published else (
                'winter-id', 165, replacements.WINTER)
            summer = [row('uploaded-x.jpg', 'Summer', 10, 160)] if published else []
            after = dict(clock=stamp(123), rows=summer+[row(asset, 'Winter', 123, size, 1+int(published))])
            file = [2, 46, 1, 305, size, digest]
            case.update(visible=stamp(7 if kind == 'listed' else 12), committed=stamp(11) if published else None,
                        observed=stamp(36), originals=[asset], requests=[[asset, stamp(122)]],
                        before=dict(clock=stamp(10), rows=summer) if published else seed,
                        after=after, reopened=after, restart=scan(123), file=file, reopenedFile=file,
                        polls=[[name, stamp(at)] for at in (20, 30, 121, 131) for name in albums], reports=4,
                        mutations=[['POST', 'x.jpg', replacements.LOCAL],
                                   ['PUT', '/api/albums/summer/assets', {'ids': ['uploaded-x.jpg']}]] if published else [])
        result['cases'].append(case)
    for cold, missing in ((False, False), (True, False), (True, True)):
        reports = [dict(uploaded=0, downloaded=0, failed=int(missing), pending=0,
                        errors=[replacements.HOLD] if missing else []) for _ in range(3)]
        common = dict(account_scope='a'*64, source_path='media', source_key='MEDIA', album_name='Summer')
        rows = {'remote.jpg': dict(common, relative_path='remote.jpg', rowid=1, direction=1, status=0, file_size=31,
                                   tombstone_expires_at_utc=None, asset_id='remote-id'),
                'local.jpg': dict(common, relative_path='local.jpg', rowid=2, direction=0, status=int(missing),
                                  file_size=29 if missing else 49, last_synchronized_at_utc=stamp(0),
                                  tombstone_expires_at_utc=stamp(120) if missing else None,
                                  asset_id='local-id' if missing else 'replacement-id')}
        n = 1 if missing else 2
        result['localTrash'].append(dict(workerSha256=worker, previous=False, cold=cold, missingReceipt=missing,
            afterExpiry=False, lifetimeTicks=1_200_000_000, originals=['remote-id', 'local-id'],
            trash=[dict(path='/api/assets', body=dict(force=False, ids=['local-id']))],
            remotePreserved=True, replacementPreserved=True, uploadNsFromExpiry=[-125_000_000_000, -10_000_000_000][:n],
            albumAssignments=['local-id', 'replacement-id'][:n], uploadSha256=replacements.UPLOADS[:n],
            reports=reports, rowsAfterRestart=rows))
    return json.loads(json.dumps(result))


class Unlink(unittest.TestCase):
    def test_stage_two_libraries_and_worker_test_bin_separately_from_the_product(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            path = root/'workspace.zip'
            sha = archive(path, [*trial.HARNESSES, 'another_library'])
            product = root/'app'/trial.WORKER
            product.parent.mkdir()
            product.write_bytes(b'original packaged worker')
            files = {}
            receipt = trial.stage(root, install.QA, path, 'sha256:'+sha, REVISION, files)
            self.assertTrue(receipt['alignment54'])
            self.assertEqual(receipt['transferSha256'], files['ntfs_transfers.py'])
            self.assertEqual(receipt['writerSha256'], files['cleanup_open_writer.py'])
            self.assertEqual(trial.writer_plan(receipt, files), dict(open_writer=True, keep=True, scan=True))
            for field in ('singleScan', 'keepAfterUpload', 'writerSha256'):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    trial.writer_plan({key: value for key, value in receipt.items() if key != field}, files)
            transfers = runpy.run_path(str(root/'ntfs_transfers.py'))
            for case in transfers['CASES']:
                subprocess.run([sys.executable, '-IB', '-c', transfers['ENTRY'], root/(case+'.py'), '--help'],
                               cwd=root, check=True, stdout=subprocess.DEVNULL)
            with self.assertRaisesRegex(ValueError, 'Missing or unexpected'):
                transfers['verify']({}, 'a'*64, REVISION)
            self.assertEqual(receipt['profileMediaSha256'], files['ntfs_profile_media.py'])
            self.assertIs(receipt['lateLogClaim'], True)
            self.assertEqual(runpy.run_path(str(root/'ntfs_profile_media.py'))['SPELLINGS'], media.SPELLINGS)
            self.assertIs(receipt['guardTests'], True)
            self.assertEqual(set(receipt['harnesses']), set(trial.HARNESSES))
            self.assertEqual({n for n in files if n.endswith('.exe')},
                             {'safe_fs.exe', 'immich_folder_watch.exe', 'worker-guard-tests.exe'})
            self.assertEqual(product.read_bytes(), b'original packaged worker')
            self.assertTrue(all(trial.digest(root/n) == sha for n, sha in files.items()))
            subprocess.run([sys.executable, '-IB', root/'large_folder_deletion.py', '--help'], cwd=root,
                           check=True, stdout=subprocess.DEVNULL)
            report = dict(unlinkWorkspace=receipt, tests={})
            with patch.object(trial, 'HERE', root), patch.object(subprocess, 'run') as invoke:
                invoke.return_value = subprocess.CompletedProcess([], 0, stdout='synthetic')
                trial.run_exact_tests(root, {}, report)
                self.assertIs(receipt['indexTests'], True)
                expected = trial.TESTS | trial.GUARD_TESTS | trial.INDEX_TESTS
                self.assertEqual(set(report['tests']), set(expected))
                self.assertEqual(len(invoke.call_args_list), 9)
                self.assertEqual([call.args[0] for call in invoke.call_args_list],
                                 [[root/trial.HARNESSES[target][1], '--exact', '--nocapture', test]
                                  for target, test in expected.values()])
                (root/'worker-guard-tests.exe').write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError, 'Different executable'):
                    trial.run_exact_tests(root, {}, report)

    def test_replay_checks_workspace_receipt_against_the_original_archive(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            path = root/'workspace.zip'
            sha = archive(path, trial.HARNESSES)
            files = {}
            receipt = trial.stage(root, install.QA, path, sha, REVISION, files)
            inputs = dict(revision=REVISION, files=files, unlinkWorkspace=receipt)
            trial.verify_workspace(path, sha, inputs)
            for key in ('archiveSha256', 'compilerSha256'):
                with self.subTest(key=key), patch.dict(receipt, {key: '0'*64}), self.assertRaises(ValueError):
                    trial.verify_workspace(path, sha, inputs)
            for target, (_, filename) in trial.HARNESSES.items():
                entry = receipt['harnesses'][target]
                with self.subTest(target=target), patch.dict(files, {filename: '0'*64}):
                    with self.assertRaises(ValueError):
                        trial.verify_workspace(path, sha, inputs)
                    with patch.dict(entry, sha256='0'*64), self.assertRaises(ValueError):
                        trial.verify_workspace(path, sha, inputs)

    def test_writer_commands_keep_distinct_reports_and_failures(self):
        with tempfile.TemporaryDirectory() as name, patch.object(transfers, 'CASES', ('cleanup_open_writer',)):
            root = Path(name)
            worker = root / 'worker.exe'
            worker.write_bytes(b'worker')
            for failed in (False, True):
                reports, errors = {}, {}
                with patch.object(subprocess, 'run') as invoke:
                    invoke.side_effect = [subprocess.CompletedProcess([], int(failed), stdout='"scan"', stderr='scan failed'),
                                          subprocess.CompletedProcess([], 0, stdout='"live"'),
                                          subprocess.CompletedProcess([], 0, stdout='"keep"')]
                    transfers.exercise(root, worker, {}, reports, errors)
                commands = [call.args[0] for call in invoke.call_args_list]
                self.assertEqual([cmd[cmd.index(worker)+1:] for cmd in commands],
                                 [[], ['--live'], ['--keep-after-upload']])
                expected = dict(worker=trial.digest(worker), result='live', keep='keep')
                if not failed:
                    expected['scan'] = 'scan'
                self.assertEqual(reports['cleanup_open_writer'], expected)
                self.assertEqual(errors, {'cleanup_open_writer.scan': dict(exit=1, log='scan failed')} if failed else {})

    def test_archived_transfer_plans_do_not_claim_new_coverage(self):
        for observer, (writer, keep) in trial.PRE_SCAN_OBSERVERS.items():
            workspace = dict(transferSha256=observer)
            files = {'ntfs_transfers.py': observer}
            if writer:
                workspace['writerSha256'] = files['cleanup_open_writer.py'] = 'b'*64
            if keep:
                workspace['keepAfterUpload'] = True
            with self.subTest(observer=observer):
                self.assertEqual(trial.writer_plan(workspace, files), dict(open_writer=writer, keep=keep, scan=False))
                with self.assertRaises(ValueError):
                    trial.writer_plan(dict(workspace, singleScan=True), files)
                with self.assertRaises(ValueError):
                    trial.writer_plan(workspace, {**files, 'ntfs_transfers.py': 'a'*64})

    def test_open_writer_needs_distinct_scan_and_live_retries_and_both_originals(self):
        record = dict(workerSha256='a'*64, live=True, control=False, retainedAfterClose=True, linksBeforeClose=1,
                      restoredMtime=True, secondsHeldAfterUpload=11, quietRestart=True,
                      committedBeforeEdit='2026-12-13T10:35:50Z', originals=[
                          '6977cb43c4d8dafcd327d5e188725d391b3f25d365894db09b74966c88d2574a',
                          'ef5284881ab103e6884c054cbd8ef51c763d2881d2a21013e88931b6c5c148ae'])
        single = dict(record, live=False, secondsHeldAfterUpload=0)
        old = dict(worker='a'*64, result=record)
        pair = dict(old, scan=single)
        check = transfers.verify_writer_trials
        check(old, 'a'*64, keep=False, scan=False)
        check(pair, 'a'*64, keep=False, scan=True)
        for row, scan in ((old, True), (pair, False), (dict(pair, result=single), True), (dict(pair, scan=record), True)):
            with self.assertRaises(ValueError):
                check(row, 'a'*64, keep=False, scan=scan)
        with self.assertRaises(ValueError):
            check(pair, 'a'*64, keep=True, scan=True)
        for mode in ('result', 'scan'):
            for field, value in dict(control=True, retainedAfterClose=False, restoredMtime=False, linksBeforeClose=0,
                                     secondsHeldAfterUpload=10, quietRestart=False, committedBeforeEdit=None,
                                     workerSha256='b'*64, failures=['edit'], originals=record['originals'][:1]).items():
                with self.subTest(mode=mode, field=field), self.assertRaises(ValueError):
                    check({**pair, mode: {**pair[mode], field:value}}, 'a'*64, keep=False, scan=True)

    def test_reject_stale_and_ambiguous_inputs(self):
        for overrides in (dict(revision='d'*40), dict(compilerSha256='a'*64), dict(target='aarch64-pc-windows-msvc'),
                          dict(targets=[*trial.HARNESSES, 'safe_fs']), dict(targets=trial.TESTS),
                          dict(targets=[*trial.HARNESSES, trial.WORKER_BIN]), dict(worker_kind='lib'),
                          dict(worker_package='other'), dict(bad_digest=True)):
            with self.subTest(overrides=overrides), tempfile.TemporaryDirectory() as name:
                root = Path(name)
                path = root/'workspace.zip'
                mismatch = overrides.pop('bad_digest', False)
                sha = archive(path, overrides.pop('targets', trial.HARNESSES), **overrides)
                with self.assertRaises(ValueError):
                    trial.stage(root, install.QA, path, 'a'*64 if mismatch else sha, REVISION, {})

    def test_accept_complete_result(self):
        inputs, desktop, result = synthetic_result()
        self.assertEqual(install.manifest(inputs, {})['unlinkWorkspace'], inputs['unlinkWorkspace'])
        install.validate_result(inputs, desktop, result)

    def test_staged_guards_require_all_exact_results_and_original_harnesses(self):
        inputs, desktop, result = synthetic_result(guards=True)
        install.validate_result(inputs, desktop, result)
        for key in trial.GUARD_TESTS:
            with self.subTest(key=key):
                saved = result['tests'].pop(key)
                with self.assertRaises(ValueError):
                    install.validate_result(inputs, desktop, result)
                for bad in (dict(saved, exit=101), result['tests']['safe_fs'],
                            dict(saved, log=saved['log'].replace('1 passed', '0 passed'))):
                    result['tests'][key] = bad
                    with self.assertRaises(ValueError):
                        install.validate_result(inputs, desktop, result)
                result['tests'][key] = saved
        inputs['files']['worker-guard-tests.exe'] = 'f'*64
        with self.assertRaisesRegex(ValueError, 'inconsistent'):
            install.validate_result(inputs, desktop, result)
        inputs, desktop, result = synthetic_result(guards=True)
        del inputs['unlinkWorkspace']['guardTests']
        with self.assertRaisesRegex(ValueError, 'inconsistent'):
            install.validate_result(inputs, desktop, result)

    def test_reservation_tests_are_required_together_for_a_new_receipt(self):
        inputs, desktop, result = synthetic_result(guards=True)
        inputs['unlinkWorkspace']['indexTests'] = True
        result['unlinkWorkspace']['indexTests'] = True
        for key, (_, test) in trial.INDEX_TESTS.items():
            with self.assertRaisesRegex(ValueError, 'incomplete native'):
                install.validate_result(inputs, desktop, result)
            result['tests'][key] = dict(exit=0, log=f'test {test} ... ok\ntest result: ok. 1 passed; 0 failed; '
                                         '0 ignored; 0 measured; 8 filtered out;')
        install.validate_result(inputs, desktop, result)
        for record in (inputs, result):
            record['unlinkWorkspace']['indexTests'] = False
        with self.assertRaisesRegex(ValueError, 'reservation test plan'):
            install.validate_result(inputs, desktop, result)

    def test_ntfs_start_requires_both_integration_tests_from_their_own_packages(self):
        revision = candidate_pair.NTFS_EDIT
        self.assertEqual(trial.START_REVISION, revision)
        self.assertEqual(trial.START_OWNERS, {'handles': 'safe_fs', 'stopped_wal': 'ifw_persistence'})
        targets = [*trial.HARNESSES, 'handles', 'stopped_wal', 'ifw_persistence']
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)/'workspace.zip'
            sha = archive(path, targets, revision=revision)
            receipt = trial.workspace_receipt(path, sha, revision)
            self.assertEqual(set(receipt['harnesses']), set(targets)-{'ifw_persistence'})
            files = {filename: receipt['harnesses'][target]['sha256']
                     for target, (_, filename) in trial.harnesses(revision).items()}
            inputs = dict(revision=revision, files=files, unlinkWorkspace=receipt)
            trial.verify_workspace(path, sha, inputs)
            for name in ('handles.exe', 'stopped_wal.exe'):
                with self.subTest(changed=name), self.assertRaisesRegex(ValueError, 'staged workspace'):
                    trial.verify_workspace(path, sha, dict(inputs, files={**files, name: '0'*64}))
            for test, owner in trial.START_OWNERS.items():
                for bad in ([t for t in targets if t != test], [t for t in targets if t != owner],
                            [*targets, test], [*targets, owner]):
                    sha = archive(path, bad, revision=revision)
                    with self.subTest(targets=bad), self.assertRaises(ValueError):
                        trial.workspace_receipt(path, sha, revision)
                wrong = {**trial.START_OWNERS, test: 'immich_folder_watch'}
                sha = archive(path, targets, revision=revision, owners=wrong)
                with self.assertRaisesRegex(ValueError, 'integration test package'):
                    trial.workspace_receipt(path, sha, revision)

    def test_restart_observer_is_staged_only_for_the_link_recovery_package(self):
        for revision, plan in trial.BACKUP_PLANS.items():
            with tempfile.TemporaryDirectory() as name:
                root = Path(name)
                path = root/'workspace.zip'
                targets = list(trial.harnesses(revision))
                if revision == trial.START_REVISION:
                    targets.append('ifw_persistence')
                sha = archive(path, targets, revision=revision)
                files = {}
                with ExitStack() as stack:
                    if revision in trial.PEER_REVISIONS:
                        stack.enter_context(patch.dict(os.environ, IFW_NTFS_PEER_CONTROL=str(root)))
                        stack.enter_context(patch.dict(trial.PEER_INPUTS, peer_package(root)))
                    receipt = trial.stage(root, install.QA, path, sha, revision, files)
                    if revision in trial.PEER_REVISIONS:
                        self.assertEqual(receipt['peerTombstone'], trial.PEER_INPUTS)
                        self.assertEqual(files[trial.PEER_CONTROL], trial.PEER_INPUTS['workerSha256'])
                        self.assertEqual(files[trial.PEER_OBSERVER], trial.PEER_INPUTS['observerSha256'])
                    else:
                        self.assertNotIn('peerTombstone', receipt)
                        self.assertFalse({trial.PEER_CONTROL, trial.PEER_OBSERVER} & files.keys())
                self.assertEqual(receipt['backupTests'], list(plan))
                if revision in trial.REPLACEMENT_REVISIONS:
                    self.assertEqual(receipt['replacementSha256'], files['ntfs_replacements.py'])
                    self.assertEqual(receipt['replacementInputs'], trial.REPLACEMENT_INPUTS)
                    staged = dict(files, **{'app/'+n: 'a'*64 for n in install.PACKAGE_FILES if n.endswith('.exe')})
                    inputs = dict(trial='ntfs-unlink', revision=revision, packageSha256='b'*64,
                                  files=staged, unlinkWorkspace=receipt)
                    job = json.loads(json.dumps(install.manifest(inputs, staged)))
                    self.assertEqual(job['mode'], 'ntfs-unlink')
                    self.assertEqual(job['unlinkWorkspace']['replacementSha256'], files['ntfs_replacements.py'])
                    for script, expected in trial.REPLACEMENT_INPUTS.items():
                        self.assertEqual(trial.digest(root/script), expected)
                    subprocess.run([sys.executable, '-IB', root/'local_trash_replacement.py', '--help'],
                                   cwd=root, check=True, stdout=subprocess.DEVNULL)
                else:
                    self.assertNotIn('replacementSha256', receipt)
                    self.assertNotIn('ntfs_replacements.py', files)
                    self.assertFalse(trial.REPLACEMENT_INPUTS.keys() & files.keys())
                if revision in trial.ALBUM_HISTORY_REVISIONS:
                    expected_inputs = trial.album_inputs(revision)
                    self.assertEqual(receipt['albumHistoryInputs'], expected_inputs)
                    self.assertEqual(receipt['albumHistorySha256'], files['ntfs_album_history.py'])
                    for script, expected in expected_inputs.items():
                        self.assertEqual(files[script], expected)
                        self.assertEqual(trial.digest(root/script), expected)
                    scripts = ['large_cold_history.py', 'large_album_rename.py', 'large_filtered_move.py']
                    if revision in trial.RENAME_CONFLICT_REVISIONS:
                        scripts.append('album_rename_conflict.py')
                        report = dict(sourceRevision=revision, unlinkWorkspace=receipt, tests={})
                        with patch.object(trial, 'HERE', root), patch.object(subprocess, 'run') as invoke:
                            invoke.return_value = subprocess.CompletedProcess([], 0, stdout='synthetic')
                            trial.run_exact_tests(root, {}, report)
                            ntfs_renames = revision in trial.NTFS_RENAME_REVISIONS
                            indexed_moves = revision in trial.INDEXED_MOVE_REVISIONS
                            peer = trial.PEER_TESTS if revision in trial.PEER_REVISIONS else {}
                            start = revision == trial.START_REVISION
                            self.assertEqual(len(report['tests']), 13 + int(ntfs_renames) + int(indexed_moves)
                                             + len(peer) + (6 if start else 0))
                            if start:
                                for key, (target, test) in trial.START_TESTS.items():
                                    self.assertIn(key, report['tests'])
                                    self.assertIn([root/(target+'.exe'), '--exact', '--nocapture', test],
                                                  [call.args[0] for call in invoke.call_args_list])
                            for key, (_, test) in peer.items():
                                self.assertIn(key, report['tests'])
                                self.assertIn([root/'immich_folder_watch.exe', '--exact', '--nocapture', test],
                                              [call.args[0] for call in invoke.call_args_list])
                            if indexed_moves:
                                scripts.append('indexed_album_move.py')
                                self.assertIn([root/'immich_folder_watch.exe', '--exact', '--nocapture',
                                               'upload_worker::rename_moves::'
                                               'indexed_album_move_releases_only_selected_children'],
                                              [call.args[0] for call in invoke.call_args_list])
                            if ntfs_renames:
                                self.assertIn([root/'immich_folder_watch.exe', '--exact', '--nocapture',
                                               'upload_worker::rename_moves::'
                                               'pinned_ntfs_rename_requires_the_original_file_and_parent'],
                                              [call.args[0] for call in invoke.call_args_list])
                            self.assertIn([root/'immich_folder_watch.exe', '--exact', '--nocapture',
                                           'upload_worker::albums::album_move_checks_every_destination_and_rolls_back_a_late_conflict'],
                                          [call.args[0] for call in invoke.call_args_list])
                    else:
                        self.assertNotIn('album_rename_conflict.py', files)
                    for script in scripts:
                        subprocess.run([sys.executable, '-X', 'utf8', '-IB', root/script, '--help'],
                                       cwd=root, check=True, stdout=subprocess.DEVNULL)
                else:
                    self.assertNotIn('albumHistoryInputs', receipt)
                    self.assertNotIn('ntfs_album_history.py', files)
                    self.assertNotIn('large_cold_history.py', files)
                    self.assertNotIn('large_album_rename.py', files)
                    self.assertNotIn('large_filtered_move.py', files)
                if revision in trial.ACTIVE_HISTORY_REVISIONS:
                    self.assertEqual(receipt['activeHistoryInputs'], trial.ACTIVE_HISTORY_INPUTS)
                    self.assertEqual(receipt['activeHistorySha256'], files['ntfs_active_history.py'])
                    for script, expected in trial.ACTIVE_HISTORY_INPUTS.items():
                        self.assertEqual(files[script], expected)
                        self.assertEqual(trial.digest(root/script), expected)
                    for script in ('active_history_guards.py', 'large_active_history.py'):
                        subprocess.run([sys.executable, '-X', 'utf8', '-IB', root/script, '--help'],
                                       cwd=root, check=True, stdout=subprocess.DEVNULL)
                else:
                    self.assertNotIn('activeHistoryInputs', receipt)
                    self.assertNotIn('ntfs_active_history.py', files)
                    self.assertNotIn('active_history_guards.py', files)
                    self.assertNotIn('large_active_history.py', files)
                if revision in trial.RESTORED_ALBUM_REVISIONS:
                    self.assertEqual(receipt['restoredAlbumInputs'], trial.RESTORED_ALBUM_INPUTS)
                    for script, expected in trial.RESTORED_ALBUM_INPUTS.items():
                        self.assertEqual(files[script], expected)
                        self.assertEqual(trial.digest(root/script), expected)
                    subprocess.run([sys.executable, '-IB', root/'restored_album_edit.py', '--help'],
                                   cwd=root, check=True, stdout=subprocess.DEVNULL)
                else:
                    self.assertNotIn('restoredAlbumInputs', receipt)
                    self.assertFalse(trial.RESTORED_ALBUM_INPUTS.keys() & files.keys())
                if 'publicationPair' in plan:
                    self.assertEqual(receipt['restartSha256'], files['ntfs_restart.py'])
                    self.assertEqual(receipt['restartSha256'], trial.digest(root/'ntfs_restart.py'))
                else:
                    self.assertNotIn('restartSha256', receipt)
                    self.assertNotIn('ntfs_restart.py', files)

    def test_offline_edit_needs_the_live_handle_and_first_mismatch_report(self):
        self.assertIn('edbe202430b4232cd4c49c5e3728d214f0820b07', trial.OFFLINE_EDIT_REVISIONS)
        self.assertLessEqual(trial.OFFLINE_EDIT_REVISIONS, trial.INDEXED_MOVE_REVISIONS)
        for change in (
            lambda x: x['windowsWorkerHandle'].pop('beforeOfflineUnlink'),
            lambda x: x['restoredLocalEdit'].update(reopenedUnchanged=256),
            lambda x: x['restoredLocalEdit'].update(offlineEditSha256='0'*64),
            lambda x: x['restoredLocalEdit']['observations'].pop(0),
            lambda x: x['restoredLocalEdit']['observations'].pop(),
            lambda x: x['restoredLocalEdit']['originalsThroughStop'].append('photo-256'),
        ):
            record = synthetic_result()[2]['albums']['offlineEdit']
            trial.verify_offline_edit(record)
            change(record)
            with self.assertRaisesRegex(ValueError, 'offline edit'):
                trial.verify_offline_edit(record)

    def test_changed_save_revisions_require_both_large_imports_and_link_recovery(self):
        self.assertIn('01d419856ec34dfb4d6ad291c8882dbc5d7aa67f', trial.INDEXED_MOVE_REVISIONS)
        self.assertIn('0c18cca72fdcdac1ca9908f3b77394f2d7177c62', trial.INDEXED_MOVE_REVISIONS)
        self.assertNotIn('0b717dbc23217861094403bd0d29c20d08ca4e2e', trial.INDEXED_MOVE_REVISIONS)
        self.assertLessEqual(trial.INDEXED_MOVE_REVISIONS, trial.NTFS_RENAME_REVISIONS)
        self.assertIn('0b717dbc23217861094403bd0d29c20d08ca4e2e', trial.NTFS_RENAME_REVISIONS)
        self.assertNotIn('d1ef8a39f8e51c0bc53666b2eacb09e37447d722', trial.NTFS_RENAME_REVISIONS)
        self.assertLessEqual(trial.NTFS_RENAME_REVISIONS, trial.RENAME_CONFLICT_REVISIONS)
        self.assertIn('d1ef8a39f8e51c0bc53666b2eacb09e37447d722', trial.RENAME_CONFLICT_REVISIONS)
        self.assertNotIn('635d0c64ed1022f2ad0df6ce4316b3325ba34e7e', trial.RENAME_CONFLICT_REVISIONS)
        self.assertLessEqual(trial.RENAME_CONFLICT_REVISIONS, trial.ALBUM_HISTORY_REVISIONS)
        self.assertIn('635d0c64ed1022f2ad0df6ce4316b3325ba34e7e', trial.ALBUM_HISTORY_REVISIONS)
        self.assertLessEqual(trial.ALBUM_HISTORY_REVISIONS, trial.ACTIVE_HISTORY_REVISIONS)
        self.assertNotIn('49860d2b5153e6279359a7bc939666a216916aef', trial.ALBUM_HISTORY_REVISIONS)
        self.assertIn('49860d2b5153e6279359a7bc939666a216916aef', trial.ACTIVE_HISTORY_REVISIONS)
        self.assertLessEqual(trial.ACTIVE_HISTORY_REVISIONS, trial.RESTORED_ALBUM_REVISIONS)
        self.assertNotIn('a83ecf87cebfabf171644a777eec9df0002b400d', trial.ACTIVE_HISTORY_REVISIONS)
        self.assertIn('a83ecf87cebfabf171644a777eec9df0002b400d', trial.RESTORED_ALBUM_REVISIONS)
        self.assertIn('49418a6fdc5cf8088b27f03eabd72e73af66c2fe', trial.RESTORED_ALBUM_REVISIONS)
        self.assertIn('9153d990cc4868b043839c9288f9c14f4ef56579', trial.RESTORED_ALBUM_REVISIONS)
        self.assertNotIn('b38fec328663985b84575b55d61cb08c5c904332', trial.RESTORED_ALBUM_REVISIONS)
        for revision in ('1782c07f84f89d880aa7639234373b7d5db6f225', 'b38fec328663985b84575b55d61cb08c5c904332',
                         *trial.RESTORED_ALBUM_REVISIONS):
            with self.subTest(revision=revision):
                self.assertIn(revision, trial.SAVE_CHANGED_REVISIONS)
                self.assertIn(revision, trial.WAL_IMPORT_REVISIONS)
                self.assertIn(revision, trial.LARGE_IMPORT_REVISIONS)
                self.assertEqual(trial.BACKUP_PLANS[revision], trial.BACKUP_TESTS | trial.LINK_TESTS)
        previous = '600e58ab6a2d083fbb72faaf840f9a3d32cbd976'
        self.assertIn(previous, trial.WAL_IMPORT_REVISIONS)
        self.assertNotIn(previous, trial.SAVE_CHANGED_REVISIONS)

    def test_first_backup_controls_and_link_recovery_require_separate_native_results(self):
        for revision, plan in trial.BACKUP_PLANS.items():
            inputs, desktop, result = synthetic_result(guards=True, revision=revision)
            inputs['unlinkWorkspace'].update(indexTests=True, backupTests=list(plan))
            result['unlinkWorkspace'] = inputs['unlinkWorkspace'].copy()
            additional = trial.RENAME_CONFLICT_TESTS if revision in trial.RENAME_CONFLICT_REVISIONS else {}
            if revision in trial.NTFS_RENAME_REVISIONS:
                additional = additional | trial.NTFS_RENAME_TESTS
            if revision in trial.INDEXED_MOVE_REVISIONS:
                additional = additional | trial.INDEXED_MOVE_TESTS
            if revision in trial.PEER_REVISIONS:
                additional = additional | trial.PEER_TESTS
            if revision == trial.START_REVISION:
                additional = additional | trial.START_TESTS
            for key, (_, test) in (trial.INDEX_TESTS | plan | additional).items():
                result['tests'][key] = dict(exit=0, log=f'test {test} ... ok\ntest result: ok. 1 passed; 0 failed; '
                                             '0 ignored; 0 measured; 8 filtered out;')
            if 'publicationPair' in plan:
                inputs['files']['ntfs_restart.py'] = 'd'*64
                for record in (inputs, result):
                    record['unlinkWorkspace']['restartSha256'] = 'd'*64
                with self.assertRaisesRegex(ValueError, 'NTFS restart'):
                    install.validate_result(inputs, desktop, result)
                result['restart'] = {'observed': True}
                inputs['files']['ntfs_restart.py'] = 'b'*64
                with self.assertRaisesRegex(ValueError, 'NTFS restart'):
                    install.validate_result(inputs, desktop, result)
                inputs['files']['ntfs_restart.py'] = 'd'*64
                with self.assertRaises(ValueError):
                    install.validate_result(inputs, desktop, result)
                worker = inputs['files']['app/'+trial.WORKER]
                large = revision in trial.LARGE_IMPORT_REVISIONS
                result['restart'] = restart_evidence(worker=worker, large=not large)
                with self.assertRaisesRegex(ValueError, 'large-import evidence'):
                    install.validate_result(inputs, desktop, result)
                result['restart'] = restart_evidence(
                    worker=worker, large=large, wal=revision in trial.WAL_IMPORT_REVISIONS,
                    save_changed=revision in trial.SAVE_CHANGED_REVISIONS)
                if revision in trial.SAVE_CHANGED_REVISIONS:
                    cases = result['restart'].pop('saveChanged')
                    with self.assertRaisesRegex(ValueError, 'retained Save'):
                        install.validate_result(inputs, desktop, result)
                    result['restart']['saveChanged'] = cases
                if revision in trial.RESTORED_ALBUM_REVISIONS:
                    inputs['files'].update(trial.RESTORED_ALBUM_INPUTS)
                    for record in (inputs, result):
                        record['unlinkWorkspace']['restoredAlbumInputs'] = trial.RESTORED_ALBUM_INPUTS.copy()
                    with self.assertRaisesRegex(ValueError, 'restored album evidence'):
                        install.validate_result(inputs, desktop, result)
                    result['restoredAlbumEdit'] = restored_album_result(worker)
                    for script, expected in trial.RESTORED_ALBUM_INPUTS.items():
                        inputs['files'][script] = '0'*64
                        with self.assertRaisesRegex(ValueError, 'restored album evidence'):
                            install.validate_result(inputs, desktop, result)
                        inputs['files'][script] = expected
                if revision in trial.ACTIVE_HISTORY_REVISIONS:
                    files = inputs['files']
                    files.update(trial.ACTIVE_HISTORY_INPUTS)
                    files['ntfs_active_history.py'] = '8'*64
                    for record in (inputs, result):
                        record['unlinkWorkspace'].update(activeHistoryInputs=trial.ACTIVE_HISTORY_INPUTS.copy(),
                                                         activeHistorySha256='8'*64)
                    with self.assertRaisesRegex(ValueError, 'active history evidence'):
                        install.validate_result(inputs, desktop, result)
                    result['activeHistory'] = active_history_result(worker, revision)
                    if revision in trial.ACCOUNT_TOMBSTONE_REVISIONS:
                        with self.assertRaisesRegex(ValueError, 'Missing or unexpected active history'):
                            install.validate_result(inputs, desktop, result)
                        result['activeHistory']['accountTombstones'] = account_tombstone_result(worker)
                    for script in (*trial.ACTIVE_HISTORY_INPUTS, 'ntfs_active_history.py'):
                        expected = files[script]
                        files[script] = '0'*64
                        with self.assertRaisesRegex(ValueError, 'active history evidence'):
                            install.validate_result(inputs, desktop, result)
                        files[script] = expected
                if revision in trial.ALBUM_HISTORY_REVISIONS:
                    files = inputs['files']
                    expected_inputs = trial.album_inputs(revision)
                    files.update(expected_inputs)
                    files['ntfs_album_history.py'] = '7'*64
                    for record in (inputs, result):
                        record['unlinkWorkspace'].update(albumHistoryInputs=expected_inputs.copy(),
                                                         albumHistorySha256='7'*64)
                    with self.assertRaisesRegex(ValueError, 'album history evidence'):
                        install.validate_result(inputs, desktop, result)
                    result['albumHistory'] = album_history_result(worker, revision)
                    if revision in trial.RENAME_CONFLICT_REVISIONS:
                        with self.assertRaisesRegex(ValueError, 'album history results'):
                            install.validate_result(inputs, desktop, result)
                        result['albumHistory'] = album_history_result(worker, revision, conflicts=True)
                        if revision in trial.NTFS_RENAME_REVISIONS:
                            with self.assertRaisesRegex(ValueError, 'album history results'):
                                install.validate_result(inputs, desktop, result)
                            result['albumHistory'] = album_history_result(
                                worker, revision, conflicts=True, ntfs_renames=True)
                            if revision in trial.INDEXED_MOVE_REVISIONS:
                                with self.assertRaisesRegex(ValueError, 'album history results'):
                                    install.validate_result(inputs, desktop, result)
                                result['albumHistory'] = album_history_result(
                                    worker, revision, conflicts=True, ntfs_renames=True, indexed_moves=True)
                    else:
                        files['album_rename_conflict.py'] = trial.RENAME_CONFLICT_INPUTS['album_rename_conflict.py']
                        with self.assertRaisesRegex(ValueError, 'Unexpected album history conflict fixture'):
                            install.validate_result(inputs, desktop, result)
                        del files['album_rename_conflict.py']
                    for script in (*expected_inputs, 'ntfs_album_history.py'):
                        expected = files[script]
                        files[script] = '0'*64
                        with self.assertRaisesRegex(ValueError, 'history evidence'):
                            install.validate_result(inputs, desktop, result)
                        files[script] = expected
                else:
                    with self.assertRaisesRegex(ValueError, 'Unexpected album history evidence'):
                        install.validate_result(inputs, desktop, dict(result, albumHistory={}))
                if revision in trial.REPLACEMENT_REVISIONS:
                    files.update(trial.REPLACEMENT_INPUTS)
                    files['ntfs_replacements.py'] = '8'*64
                    for record in (inputs, result):
                        record['unlinkWorkspace'].update(replacementInputs=trial.REPLACEMENT_INPUTS.copy(),
                                                         replacementSha256='8'*64)
                    with self.assertRaisesRegex(ValueError, 'replacement evidence'):
                        install.validate_result(inputs, desktop, result)
                    result['replacements'] = replacement_result(worker)
                    original = result['replacements']['cases']
                    for (archived, observer), count in ((trial.PREVIOUS_REPLACEMENT, 16),
                                                        (trial.DIRECT_REPLACEMENT, 20)):
                        result['replacements']['cases'] = original[:count]
                        with self.assertRaisesRegex(ValueError, 'Incomplete replacement evidence'):
                            install.validate_result(inputs, desktop, result)
                        files['ntfs_replacements.py'] = observer
                        for record in (inputs, result):
                            record['unlinkWorkspace']['replacementSha256'] = observer
                        if revision == archived:
                            install.validate_result(inputs, desktop, result)
                        else:
                            with self.assertRaisesRegex(ValueError, 'Incomplete replacement evidence'):
                                install.validate_result(inputs, desktop, result)
                        files['ntfs_replacements.py'] = '8'*64
                        for record in (inputs, result):
                            record['unlinkWorkspace']['replacementSha256'] = '8'*64
                    result['replacements']['cases'] = original
                    for script in (*trial.REPLACEMENT_INPUTS, 'ntfs_replacements.py'):
                        expected = files[script]
                        files[script] = '0'*64
                        with self.assertRaisesRegex(ValueError, 'replacement evidence'):
                            install.validate_result(inputs, desktop, result)
                        files[script] = expected
                elif revision in trial.ACCOUNT_TOMBSTONE_REVISIONS:
                    with self.assertRaisesRegex(ValueError, 'Unexpected replacement evidence'):
                        install.validate_result(inputs, desktop, dict(result, replacements={}))
                if revision in trial.PEER_REVISIONS:
                    with self.assertRaisesRegex(ValueError, 'upload peer evidence'):
                        install.validate_result(inputs, desktop, result)
                    files[trial.PEER_CONTROL] = trial.PEER_INPUTS['workerSha256']
                    files[trial.PEER_OBSERVER] = trial.PEER_INPUTS['observerSha256']
                    for record in (inputs, result):
                        record['unlinkWorkspace']['peerTombstone'] = trial.PEER_INPUTS.copy()
                    result['peerTombstone'] = peer_result(worker)
                install.validate_result(inputs, desktop, result)
            else:
                install.validate_result(inputs, desktop, result)
                with self.assertRaisesRegex(ValueError, 'Unexpected NTFS restart'):
                    trial.verify(inputs, dict(result, restart={}))
            for key in plan | additional:
                saved = result['tests'].pop(key)
                with self.assertRaisesRegex(ValueError, 'incomplete native'):
                    install.validate_result(inputs, desktop, result)
                result['tests'][key] = saved
            for record in (inputs, result):
                record['unlinkWorkspace']['backupTests'] = []
            with self.assertRaisesRegex(ValueError, 'backup test plan'):
                install.validate_result(inputs, desktop, result)
            with self.assertRaisesRegex(ValueError, 'guest backup test plan'):
                trial.run_exact_tests(None, {}, result)

    def test_restored_album_guest_uses_private_area_and_checks_its_staged_inputs(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            path = root/'workspace.zip'
            revision = '9153d990cc4868b043839c9288f9c14f4ef56579'
            sha = archive(path, trial.HARNESSES, revision=revision)
            receipt = trial.stage(root, install.QA, path, sha, revision, {})
            worker = root/trial.WORKER
            worker.write_bytes(b'packaged worker')
            expected = restored_album_result(trial.digest(worker))
            env = {'TEMP': str(root)}
            with patch.object(trial, 'HERE', root), patch.object(subprocess, 'run') as invoke:
                invoke.return_value = subprocess.CompletedProcess([], 0, stdout=json.dumps(expected))
                self.assertEqual(trial.run_restored_album(root, worker, env, receipt), expected)
                self.assertEqual(invoke.call_args.args[0],
                                 [sys.executable, '-X', 'utf8', '-IB', root/'restored_album_edit.py', worker])
                self.assertEqual(invoke.call_args.kwargs['cwd'], root)
                self.assertEqual(invoke.call_args.kwargs['env'], env)
                invoke.return_value = subprocess.CompletedProcess([], 1, stderr='failed cold start')
                with self.assertRaisesRegex(RuntimeError, 'failed cold start'):
                    trial.run_restored_album(root, worker, env, receipt)
                (root/'cold_album_membership.py').write_bytes(b'different')
                with self.assertRaisesRegex(ValueError, 'Different restored album observer'):
                    trial.run_restored_album(root, worker, env, receipt)
                self.assertEqual(invoke.call_count, 2)

    def test_restored_album_rejects_stale_control_failed_recovery_and_mixed_file_ids(self):
        inputs, desktop, legacy = synthetic_result()
        worker = inputs['files']['app/'+trial.WORKER]
        legacy['restoredAlbumEdit'] = restored_album_result(worker)
        with self.assertRaisesRegex(ValueError, 'Unexpected restored album evidence'):
            install.validate_result(inputs, desktop, legacy)
        for change in (
            lambda x: x.update(control=True),
            lambda x: x.update(workerSha256='b'*64),
            lambda x: x['cases'].pop('replaced'),
            lambda x: x['cases']['edited'].update(explicitRecovery=False),
            lambda x: x['cases']['edited']['restarts'][1].update(failed=0, unchanged=2),
            lambda x: x['cases']['edited']['retained'].update(fileId='202'),
            lambda x: x['cases']['replaced']['retained'].update(fileId='201'),
            lambda x: x['cases']['edited']['retained'].update(mtimeNs='1'),
            lambda x: x['cases']['unchanged']['retained'].update(sha256='c'*64),
            lambda x: x['cases']['edited']['mappings']['second'].update(rowId=1),
        ):
            result = restored_album_result(worker)
            change(result)
            with self.assertRaisesRegex(ValueError, 'restored album'):
                trial.verify_restored_album(result, worker)

    def test_active_history_requires_exact_variants_transfers_and_guard_results(self):
        worker = '7'*64
        active.verify(active_history_result(worker, REVISION), worker, REVISION)
        for change in (
            lambda x: x.pop('wide'),
            lambda x: x['wide'].update(historyTextBytes=64*1024**2),
            lambda x: x['boundary'].update(historyRows=100_000),
            lambda x: x['large'].update(sourceRevision='1'*40),
            lambda x: x['large'].update(databaseBytes=128*1024**2),
            lambda x: x['large'].update(workerSha256='1'*64),
            lambda x: x['wide'].update(historyPreserved=False),
            lambda x: x['wide'].pop('scanElapsedNs'),
            lambda x: x['large']['scanElapsedNs'].pop('reopened'),
            lambda x: x['large']['scanElapsedNs'].update(download=True),
            lambda x: x['boundary']['scanElapsedNs'].update(firstScan=0),
            lambda x: x['boundary']['reopened'].update(uploaded=1),
            lambda x: x['large']['reopened'].update(lastSuccessfulSync=None),
            lambda x: x['guards']['results']['tombstone']['heldScans'].pop(),
            lambda x: x['guards']['results']['duplicate'].update(deletes=['/api/assets']),
            lambda x: x['guards']['results']['malformed']['refused'].update(downloaded=1),
            lambda x: x['filter'].update(seedSha256='2'*64),
            lambda x: x['filter']['results']['filter_change'].update(membershipGenerations=[1, 1, 1]),
        ):
            result = active_history_result(worker, REVISION)
            change(result)
            with self.assertRaisesRegex(ValueError, 'active history'):
                active.verify(result, worker, REVISION)
        inputs, desktop, legacy = synthetic_result()
        with self.assertRaisesRegex(ValueError, 'Unexpected active history'):
            install.validate_result(inputs, desktop, dict(legacy, activeHistory={}))

    def test_peer_control_requires_both_original_builds_and_matching_observer(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            with patch.dict(os.environ, IFW_NTFS_PEER_CONTROL=name), patch.dict(trial.PEER_INPUTS, peer_package(root)):
                files = {trial.PEER_OBSERVER: trial.PEER_INPUTS['observerSha256']}
                receipt = root/'windows-package.json'
                original = json.loads(receipt.read_text())
                for key in ('repeatSha256', 'revision', 'packageSha256'):
                    receipt.write_text(json.dumps(dict(original, **{key: '0'*64})))
                    with self.assertRaisesRegex(ValueError, 'upload peer control package'):
                        trial.stage_peer_control(root, install.QA, files)
                receipt.write_text(json.dumps(original))
                with self.assertRaisesRegex(ValueError, 'control or observer'):
                    trial.stage_peer_control(root, install.QA, {trial.PEER_OBSERVER: '0'*64})

    def test_peer_tombstone_requires_the_specific_control_and_no_early_candidate_download(self):
        self.assertIn('9bd98eb0b94a4d401a4d246d66b240247d0b6395', trial.PEER_REVISIONS)
        self.assertIn('3c272064d2a18d5d96035da5ce9e27a22b87c46b', trial.PEER_REVISIONS)
        self.assertIn('eb9e9adba31ff29759aae2d7de31d744235dcedb', trial.PEER_REVISIONS)
        self.assertIn('89770be31685d810e66b12843d9d9a5d41d1a5ae', trial.PEER_REVISIONS)
        self.assertIn('586c6c36fd6116e6927dae12b23f188ab5b7ae96', trial.PEER_REVISIONS)
        self.assertIn('bc7b7918849bf5d16f182fd3b583315599b774b5', trial.PEER_REVISIONS)
        self.assertIn('d0e8d92e854256ad7416fcade700aa41049c9293', trial.PEER_REVISIONS)
        self.assertIn('bcb582c189ec9a4f81e98ce75241614e716cdd5d', trial.PEER_REVISIONS)
        self.assertIn('6db1b8ece884a478711654c55f791936b1730699', trial.PEER_REVISIONS)
        self.assertIn('56a250079d0ebbe4f2751c9714648ad801ea706e', trial.PEER_REVISIONS)
        self.assertIn('07e3a7efc245916cccf2236985b6cb91d56fd93c', trial.PEER_REVISIONS)
        self.assertIn('0caf81653c615fa148419f7e68d19b46aa8a39ba', trial.PEER_REVISIONS)
        self.assertIn('af03720db80a6bea63d3183c8def3a8851b4f468', trial.PEER_REVISIONS)
        self.assertIn('c77a5a00379ad3899d7860458a85ad81f07f77d2', trial.PEER_REVISIONS)
        self.assertIn('35097ab0763ca096a4f72f31693caed26507bf6c', trial.PEER_REVISIONS)
        self.assertIn('6860e9607a6d1a4e52ca5ead4f8699ad35b927c0', trial.PEER_REVISIONS)
        for revision in (candidate_pair.REVISION, candidate_pair.BATCH_EDIT, candidate_pair.PARENT_EDIT,
                         candidate_pair.CLOSE_EDIT, candidate_pair.NTFS_EDIT):
            for group in (trial.PEER_REVISIONS, trial.ACTIVE_HISTORY_REVISIONS,
                          trial.WAL_IMPORT_REVISIONS, trial.LARGE_IMPORT_REVISIONS,
                          trial.SAVE_CHANGED_REVISIONS, trial.NTFS_RENAME_REVISIONS,
                          trial.INDEXED_MOVE_REVISIONS, trial.REPLACEMENT_REVISIONS,
                          trial.ACCOUNT_TOMBSTONE_REVISIONS, trial.OFFLINE_EDIT_REVISIONS,
                          trial.RENAME_CONFLICT_REVISIONS, trial.ALBUM_HISTORY_REVISIONS,
                          trial.RESTORED_ALBUM_REVISIONS):
                self.assertIn(revision, group)
        revision = candidate_pair.CLOSE_EDIT
        self.assertLessEqual(trial.PEER_REVISIONS, trial.REPLACEMENT_REVISIONS)
        self.assertNotIn(trial.PEER_INPUTS['revision'], trial.PEER_REVISIONS)
        worker = '5'*64
        files = {'app/'+trial.WORKER: worker, trial.PEER_OBSERVER: trial.PEER_INPUTS['observerSha256'],
                 trial.PEER_CONTROL: trial.PEER_INPUTS['workerSha256']}
        inputs = dict(revision=revision, files=files, unlinkWorkspace=dict(peerTombstone=trial.PEER_INPUTS))
        report = dict(peerTombstone=peer_result(worker))
        trial.verify_peer(inputs, report)
        report['peerTombstone']['candidate']['scans'][2]['scan']['unchanged'] = 2
        trial.verify_peer(inputs, report)
        with self.assertRaisesRegex(ValueError, 'Unexpected upload peer evidence'):
            trial.verify_peer(dict(inputs, revision=trial.PEER_INPUTS['revision']), report)
        for key in files:
            with self.assertRaises(ValueError):
                trial.verify_peer(dict(inputs, files=dict(files, **{key: '0'*64})), report)
        for change in (
            lambda x: x.pop('previous'),
            lambda x: x['previous']['scans'][1]['scan'].update(unchanged=2),
            lambda x: x['previous']['scans'][1]['mappings'].pop('summer'),
            lambda x: x['previous']['scans'][2]['scan'].update(unchanged=1),
            lambda x: x['candidate']['scans'][1]['scan'].update(unchanged=True),
            lambda x: x['candidate']['scans'][1]['scan'].update(unchanged=2),
            lambda x: x['candidate']['scans'][2]['scan'].update(unchanged=0),
            lambda x: x['previous']['scans'][0]['originals'].remove('summer'),
            lambda x: x['candidate'].update(markedAssetId='summer'),
            lambda x: x['candidate']['scans'][0]['originals'].append('summer'),
            lambda x: x['candidate']['scans'][0]['originals'].clear(),
            lambda x: x['candidate']['scans'][1].update(tombstonePresent=False),
            lambda x: x['candidate']['scans'][1].update(finished=x['candidate']['expires']),
            lambda x: x['candidate']['scans'][2].update(tombstonePresent=True),
            lambda x: x['candidate']['scans'][2]['originals'].clear(),
            lambda x: x['candidate']['scans'][2]['mappings']['summer']['file'].pop(),
            lambda x: x['candidate']['scans'][3]['mappings']['winter'].update(rowId=99),
            lambda x: x['candidate']['scans'][3]['mappings']['summer']['file'].__setitem__(1, 99),
            lambda x: x['candidate']['scans'][3].update(clock=x['candidate']['marked']),
        ):
            cases = json.loads(json.dumps(peer_result(worker)))
            change(cases)
            with self.assertRaises(ValueError):
                trial.verify_peer(inputs, dict(peerTombstone=cases))

    def test_account_tombstones_require_both_orders_exact_expiry_and_stable_restart(self):
        worker = '7'*64
        revision = 'f20c4f99ec6b2361dfea179085f974b7c0ea2eac'
        self.assertIn(revision, trial.ACCOUNT_TOMBSTONE_REVISIONS)
        self.assertLessEqual(trial.ACCOUNT_TOMBSTONE_REVISIONS, trial.OFFLINE_EDIT_REVISIONS)
        self.assertNotIn('edbe202430b4232cd4c49c5e3728d214f0820b07', trial.ACCOUNT_TOMBSTONE_REVISIONS)
        reports = active_history_result(worker, revision)
        reports['accountTombstones'] = account_tombstone_result(worker)
        active.verify(reports, worker, revision, account_tombstones=True)
        with self.assertRaisesRegex(ValueError, 'unexpected active history'):
            active.verify(reports, worker, revision)
        for change in (
            lambda x: x.pop(),
            lambda x: x[1].update(order=x[0]['order']),
            lambda x: x[2].update(targetPath='Winter/remote.jpg'),
            lambda x: x[3].update(markedAssetId='remote-id'),
            lambda x: x[5].update(donorRetained=False),
            lambda x: x[4].update(fixturesRemoved=False),
            lambda x: x[0].update(expires=x[0]['marked']),
            lambda x: x[1]['scans'][1].update(finished=x[1]['expires']),
            lambda x: x[2]['scans'][0].update(originals=['remote-id']),
            lambda x: x[3]['scans'][1].update(lists=['winter']),
            lambda x: x[3]['scans'][1].update(tombstonePresent=False),
            lambda x: x[0]['scans'][2].update(tombstonePresent=True),
            lambda x: x[5]['scans'][0].update(originals=[]),
            lambda x: x[5]['scans'][1].update(clock=x[5]['marked']),
            lambda x: x[1]['scans'][2].update(originals=['remote-id']*2),
            lambda x: x[0]['scans'][3]['file'].__setitem__(1, 18),
            lambda x: x[1]['scans'][3]['file'].__setitem__(-1, 'f'*64),
            lambda x: x[3]['scans'][3].update(mappingSha256='f'*64),
            lambda x: x[4]['scans'][3]['scan'].update(downloaded=1),
        ):
            reports['accountTombstones'] = account_tombstone_result(worker)
            change(reports['accountTombstones']['cases'])
            with self.assertRaises(ValueError):
                active.verify(reports, worker, revision, account_tombstones=True)

    def test_replacements_reject_early_download_cleanup_unconfirmed_reuse_and_restart_changes(self):
        worker = '3'*64
        result = replacement_result(worker)
        replacements.verify(result, worker)
        for change in (
            lambda x: x['cases'].pop(),
            lambda x: x['cases'][0].update(order=['Inbox', 'Winter']),
            lambda x: x['cases'][1]['scan'].update(errors=[]),
            lambda x: x['cases'][2]['preserved'].__setitem__(1, 181),
            lambda x: x['cases'][3].update(cleanup=[]),
            lambda x: x['cases'][4].update(winterInitially=['winter-id']),
            lambda x: x['cases'][5]['restart'].update(uploaded=1),
            lambda x: x['cases'][6].update(started=x['cases'][6]['initial']['clock']),
            lambda x: x['cases'][7]['restart'].update(failed=0),
            lambda x: x['cases'][8]['initial']['rows'][0].update(expires='2026-01-02T00:02:00.0000000+00:00'),
            lambda x: x['cases'][9]['restart'].update(errors=[]),
            lambda x: x['cases'][14].update(visible=x['cases'][14]['observed']),
            lambda x: x['cases'][15].update(winterInitially=[]),
            lambda x: x['cases'][10]['before'].update(rows=[]),
            lambda x: x['cases'][11].update(polls=[]),
            lambda x: x['cases'][12]['requests'][0].__setitem__(1, x['cases'][12]['observed']),
            lambda x: x['cases'][13]['before']['rows'][0].update(rowId=2),
            lambda x: x['cases'][13]['mutations'].append(['POST', 'x.jpg', replacements.LOCAL]),
            lambda x: x['cases'][13]['reopened'].update(rows=[]),
            lambda x: x['cases'][12]['reopenedFile'].__setitem__(1, 182),
            lambda x: x['localTrash'].pop(),
            lambda x: x['localTrash'][0].update(workerSha256='0'*64),
            lambda x: x['localTrash'][0]['trash'][0]['body'].update(force=True),
            lambda x: x['localTrash'][1]['uploadNsFromExpiry'].__setitem__(1, 1),
            lambda x: x['localTrash'][1].update(cold=False),
            lambda x: x['localTrash'][2]['reports'][1].update(failed=0),
            lambda x: x['localTrash'][2]['rowsAfterRestart']['local.jpg'].update(status=0),
        ):
            damaged = json.loads(json.dumps(result))
            change(damaged)
            with self.assertRaises(ValueError):
                replacements.verify(damaged, worker)

    def test_whole_library_switch_protects_the_edit_and_requires_one_conflict_on_each_start(self):
        worker = '3'*64
        result = replacement_result(worker)
        cases = result['cases'][16:20]
        self.assertEqual([(c['kind'], c['order']) for c in cases], [
            (kind, order) for kind in ('library-expired', 'library-tick')
            for order in (['Library', 'Inbox'], ['Inbox', 'Library'])])
        for case in cases:
            for change in (
                lambda c: c.update(albumName='Winter'),
                lambda c: c.update(excluded=[]),
                lambda c: c.update(previousInTrash=False),
                lambda c: c.update(listed=['summer', 'winter']),
                lambda c: c.update(started=c['initial']['clock']),
                lambda c: c['initial']['rows'][0].update(expires='2026-01-02T00:02:00.0000002+00:00'),
                lambda c: c['after'].update(rows=[]),
                lambda c: c['reopened']['rows'][0].update(rowId=2),
                lambda c: c['mutations'].append(['POST', 'x.jpg', replacements.LOCAL]),
                lambda c: c['scan'].update(failed=0, errors=[], syncError=None),
                lambda c: c['restart'].update(failed=2),
                lambda c: c.update(cleanup=[replacements.LOCAL]),
                lambda c: c['preserved'].__setitem__(1, 182),
            ):
                damaged = json.loads(json.dumps(case))
                change(damaged)
                with self.assertRaises(ValueError):
                    replacements.verify_case(damaged, case['kind'], case['order'])

    def test_unrelated_start_preserves_the_expired_row_and_in_place_edit_until_reselection(self):
        worker = '3'*64
        result = replacement_result(worker)
        replacements.verify(result, worker)
        with self.assertRaisesRegex(ValueError, 'Conflicting replacement observer'):
            replacements.verify(result, worker, previous=True, direct=True)
        cases = result['cases'][20:]
        self.assertEqual([(c['kind'], c['order']) for c in cases], [
            (f'gap-{album.lower()}-{duration}', order)
            for album in ('Library', 'Winter') for duration in ('expired', 'tick')
            for order in ([album, 'Inbox'], ['Inbox', album])])
        for case in cases:
            for change in (
                lambda c: c.pop('gap'),
                lambda c: c['gap']['sources'].append(['Winter', 'sync', False]),
                lambda c: c['gap'].update(started=c['initial']['clock']),
                lambda c: c['gap'].update(started=c['finished']),
                lambda c: c['gap']['scan'].update(uploaded=1),
                lambda c: c['gap']['scan'].update(unchanged=1),
                lambda c: c['gap']['scan'].update(lastSuccessfulSync=c['started']),
                lambda c: c['gap']['inactive'].update(rows=[]),
                lambda c: c['gap']['selected'].update(clock=c['started']),
                lambda c: c['gap']['selected']['rows'][0].update(status=0),
                lambda c: c['gap']['file'].__setitem__(1, 99),
                lambda c: c['gap']['original'].__setitem__(1, 99),
                lambda c: c.update(albumName='Summer'),
                lambda c: c.update(previousInTrash=False),
                lambda c: c['mutations'].append(['POST', 'x.jpg', replacements.LOCAL]),
                lambda c: c['restart'].update(failed=0),
                lambda c: c['reopened'].update(rows=[]),
            ):
                damaged = json.loads(json.dumps(case))
                change(damaged)
                with self.assertRaises(ValueError):
                    replacements.verify_case(damaged, case['kind'], case['order'])

    def test_only_the_replacement_observer_gets_a_larger_ntfs_result(self):
        self.assertIn('83b43f00850439d494ff33454609e686cacbaa27', trial.REPLACEMENT_REVISIONS)
        self.assertIn('ebfbe9f5d7c3e378711365d47216f0a448ed8cdc', trial.REPLACEMENT_REVISIONS)
        self.assertIn('f6ca516cc64acf0c6591f03946548c9c3cc12851', trial.REPLACEMENT_REVISIONS)
        self.assertIn('58d546665ad7dd1b74c445563b025ea3dc1974db', trial.REPLACEMENT_REVISIONS)
        self.assertIn('2d37d9187c717f32d2100b5fd269165bedfc8515', trial.REPLACEMENT_REVISIONS)
        self.assertIn('37a79e7706d19b9ec4c5e167e1f9dca2fa01c917', trial.REPLACEMENT_REVISIONS)
        self.assertIn('bb98cf11ca2b64e9f710f77fe8d7f1dbee013170', trial.REPLACEMENT_REVISIONS)
        self.assertIn('00ef48f4fca976135323ff8f360a69aab3244cb1', trial.REPLACEMENT_REVISIONS)
        self.assertIn('567c847299727fc1e7bd24791f043bf2f77c0102', trial.REPLACEMENT_REVISIONS)
        self.assertIn('f69ded148f2eb0fb1e8be85af2441bafe0072266', trial.REPLACEMENT_REVISIONS)
        self.assertIn('7fb475ba29d8080d4d36cf66206a2e1b81611cf0', trial.REPLACEMENT_REVISIONS)
        self.assertIn('11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5', trial.REPLACEMENT_REVISIONS)
        self.assertNotIn('98a2b39f2750335d2ca5c110b3a90fb9591d0d53', trial.REPLACEMENT_REVISIONS)
        self.assertNotIn('f20c4f99ec6b2361dfea179085f974b7c0ea2eac', trial.REPLACEMENT_REVISIONS)
        self.assertLessEqual(trial.REPLACEMENT_REVISIONS, trial.ACCOUNT_TOMBSTONE_REVISIONS)
        session = ' '.join((trial.HERE/'session.ps1').read_text().split())
        self.assertIn("$resultLimit = if ($job.mode -ceq 'product-budget') { 2MB } "
                      "elseif ($job.mode -ceq 'ntfs-unlink' -and $job.unlinkWorkspace.replacementSha256) { 256KB } "
                      "else { 131072 } if ($bytes.Length -gt $resultLimit) { throw", session)
        # The preceding 7fb475ba native COM1 payload already included the 20 direct imports.
        extra = replacement_result('f'*64)['cases'][20:]
        estimate = 183_831 + len(json.dumps(extra, separators=(',', ':')).encode())
        self.assertGreater(estimate, 192*1024)
        self.assertLess(estimate, 256*1024)

    def test_active_history_runner_isolates_each_result_and_retains_failure(self):
        with tempfile.TemporaryDirectory() as name:
            area = Path(name)
            worker = area/trial.WORKER
            reports, errors = {}, {}
            env = dict(TEMP=name)

            def invoke(command, **kwargs):
                self.assertEqual(command[:4], [sys.executable, '-X', 'utf8', '-IB'])
                self.assertEqual(command[5:9], [worker, '--temp-root', area, '--output'])
                self.assertEqual(kwargs['cwd'], area)
                self.assertEqual(kwargs['env'], env)
                output = command[9]
                self.assertEqual(output.parent, area)
                if '--wide' in command:
                    return subprocess.CompletedProcess(command, 1, stderr='wide failed')
                with output.open('x') as stream:
                    json.dump([command[4].name, *command[10:]], stream)
                return subprocess.CompletedProcess(command, 0)

            with patch.object(subprocess, 'run', side_effect=invoke):
                active.exercise(area, worker, env, reports, errors)
            self.assertEqual(errors, {'activeHistory.wide': dict(exit=1, log='wide failed')})
            self.assertEqual(reports, dict(boundary=['large_active_history.py'],
                                           large=['large_active_history.py', '--large'],
                                           guards=['active_history_guards.py'],
                                           filter=['active_history_guards.py', '--large-filter']))

    def test_existing_donor_is_never_reused_or_removed(self):
        with tempfile.TemporaryDirectory() as name:
            area = Path(name)
            local, common = area/'local', area/'common'
            local.mkdir()
            donor = common/'Immich Folder Watch/config.yaml'
            donor.parent.mkdir(parents=True)
            donor.write_bytes(b'pre-existing synthetic fixture')
            identity = donor.stat().st_ino
            with self.assertRaises(FileExistsError), ExitStack() as stack:
                media.fixtures(stack, area, local, common)
            self.assertEqual(donor.read_bytes(), b'pre-existing synthetic fixture')
            self.assertEqual(donor.stat().st_ino, identity)
            self.assertFalse((local/'Immich Folder Watch').exists())

    def test_profile_probe_requires_every_refusal_and_exact_cleanup(self):
        inputs, desktop, result = synthetic_result()
        inputs['unlinkWorkspace']['profileMediaSha256'] = inputs['files']['ntfs_profile_media.py'] = 'e'*64
        with self.assertRaises(KeyError):
            install.validate_result(inputs, desktop, result)
        observation = dict(workerSha256=inputs['files']['app/'+trial.WORKER],
                           refused={n: list(media.DRAFT) for n in media.SPELLINGS},
                           savedRefused=list(media.SAVED), protectedConnections=0, settingsUnchanged=True,
                           private={n: [i, i, hashlib.sha256(media.original(n)).hexdigest()]
                                    for i, n in enumerate(media.FILES, 1)},
                           uploads=[hashlib.sha256(media.ORDINARY).hexdigest()],
                           scanUploads=[1, 0], siblingRemoved=True, fixturesRemoved=True)
        result['profileMedia'] = observation
        install.validate_result(inputs, desktop, result)
        for field, altered in (
                ('workerSha256', 'f'*64), ('protectedConnections', 1), ('settingsUnchanged', False),
                ('refused', dict(observation['refused'], stageDot=['save'])),
                ('savedRefused', ['scan', 'watch']), ('fixturesRemoved', False),
                ('private', dict(observation['private'], service=[2, 33, observation['private']['service'][2]])),
                ('private', dict(observation['private'], stage=[4, 4, 'b'*64])),
                ('siblingRemoved', False), ('scanUploads', [1, 1]), ('uploads', ['a'*64])):
            with self.subTest(field=field), self.assertRaises(ValueError):
                result['profileMedia'] = dict(observation, **{field: altered})
                install.validate_result(inputs, desktop, result)
        result['profileMedia'] = observation
        inputs['unlinkWorkspace']['lateLogClaim'] = True
        with self.assertRaises(KeyError):
            install.validate_result(inputs, desktop, result)
        logs = {'day.log': [23, '1' * 64]}
        claim = dict(exit=1, refused=True, before=logs, after=logs, privateDiagnostics=2,
                     extraUploads=0, claimRemoved=True)
        result['profileMedia'] = dict(observation, lateClaim=claim)
        install.validate_result(inputs, desktop, result)
        for field, altered in [('before', {}), ('exit', 0), ('refused', False), ('privateDiagnostics', 1),
                               ('after', {'day.log': [24, '1' * 64]}), ('after', {'day.log': [23, '2' * 64]}),
                               ('extraUploads', 1), ('claimRemoved', False)]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                result['profileMedia'] = dict(observation, lateClaim=dict(claim, **{field: altered}))
                install.validate_result(inputs, desktop, result)
        del inputs['unlinkWorkspace']['lateLogClaim']
        result['profileMedia'] = observation
        inputs['files']['ntfs_profile_media.py'] = 'a'*64
        with self.assertRaises(ValueError):
            install.validate_result(inputs, desktop, result)

    def test_alignment_pair_changes_only_the_output_pointer(self):
        helper = runpy.run_path(str(install.QA/'windows_delete_name.py'))
        for refuse in (False, True):
            calls = []

            def query(handle, ios, output, size, info_class):
                address = ctypes.cast(output, ctypes.c_void_p).value
                calls.append((handle, ctypes.cast(ios, ctypes.c_void_p).value, address, size, info_class))
                block = ctypes.cast(ios, ctypes.POINTER(helper['IoStatus'])).contents
                self.assertEqual(block.information, 0)
                self.assertEqual(ctypes.string_at(address, size), bytes(12))
                if refuse and address % 8:
                    return ctypes.c_int32(0xc0000005).value
                block.information = size
                links = helper['LinkInfo'].from_address(address)
                links.accessible = links.total = 1
                return 0

            samples = helper['link_alignment'](7, query, lambda status: 998)
            ios, base = calls[0][1:3]
            self.assertEqual((ios % 8, base % 8), (0, 0))
            self.assertEqual(calls, [(7, ios, base, 12, 54), (7, ios, base+4, 12, 54)])
            if refuse:
                self.assertEqual(samples[1]['ntstatus'], '0xc0000005')
                self.assertEqual(samples[1]['win32Error'], 998)
                self.assertIsNone(samples[1]['accessible'])
            inputs, desktop, result = synthetic_result()
            inputs['unlinkWorkspace']['alignment54'] = True
            before = result['names']['delete-both-links']['before']
            with self.assertRaises(KeyError):
                install.validate_result(inputs, desktop, result)
            before['alignment54'] = samples
            install.validate_result(inputs, desktop, result)
            for index, key, value in ((0, 'returned', 0), (1, 'ioStatusMod8', 4), (1, 'requested', 16),
                                      (1, 'bufferMod8', 0), (0, 'ntstatus', '0xc0000005')):
                with self.subTest(index=index, key=key), self.assertRaises(ValueError):
                    before['alignment54'] = [s.copy() for s in samples]
                    before['alignment54'][index][key] = value
                    install.validate_result(inputs, desktop, result)

    def test_retain_os_error_and_phase_on_native_failure(self):
        inputs, desktop, result = synthetic_result()
        result['tests']['safe_fs'] = dict(exit=101, log='unlink_windows.rs:177:50\nOs { code: 998 }')
        stats = dict(desktop=desktop)
        payload = json.dumps(result).encode()
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            install.save_result(root, inputs, stats, base64.b64encode(payload))
            self.assertEqual((root/'native-ntfs-unlink.json').read_bytes(), payload)
            self.assertFalse(stats['ntfsComparisonAccepted'])
            self.assertFalse(stats['uiResultAccepted'])
            self.assertIn('998', stats['ntfsComparisonError'])
            self.assertIn('unlink_windows.rs:177', stats['ntfsComparisonError'])

    def test_reject_incomplete_or_unsafe_observations(self):
        for keys, value in (
                (('tests', 'safe_fs', 'log'), 'test result: ok. 0 passed; 0 failed; 0 ignored;'),
                (('names', 'delete-both-links', 'afterFirstRemoval', 'fileStandardLink', 'accessible'), 0),
                (('albums', 'immediate', 'windowsWorkerHandle', 'afterDownload', 'workerHoldsFile'), False),
                (('albums', 'delayed', 'mutations', 0, 2, 'force'), True),
                (('albums', 'cancelFirst', 'cancelledDisposition', 'whilePending', 'mutations'), ['DELETE']),
                (('albums', 'cancelLast', 'after', 3), 1),
                (('albums', 'survivingLink', 'workerSha256'), 'bad'),
                (('albums', 'replacement', 'replacedThenMoved', 'copyFileId'), 2),
                (('albums', 'offlineEdit', 'restart', 'uploaded'), 1)):
            with self.subTest(keys=keys):
                inputs, desktop, result = synthetic_result()
                row = result
                for field in keys[:-1]:
                    row = row[field]
                row[keys[-1]] = value
                with self.assertRaises(ValueError):
                    install.validate_result(inputs, desktop, result)


if __name__ == '__main__':
    unittest.main()
