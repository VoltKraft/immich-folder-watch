"""Replay synthetic host records and the ordinary Windows observer without a VM."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import install
import verify_snapshot_batch as replay


def write(path, data):
    path.write_text(json.dumps(data) + '\n')


def sealed(inputs):
    manifest = json.dumps(install.manifest(inputs, inputs['files']), indent=2)+'\n'
    return dict(inputs, manifestSha256=hashlib.sha256(manifest.encode()).hexdigest())


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.out = self.root/'batch'
        self.trial = 'connection-history'
        self.child = self.out/self.trial
        self.child.mkdir(parents=True)
        self.path = self.root/'candidate.zip'
        self.receipt = self.root/'receipt.json'
        revision = 'a'*40
        files = {name: name.encode() for name in install.PACKAGE_FILES}
        files['REVISION.txt'] = revision.encode()
        hashes = {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}
        with zipfile.ZipFile(self.path, 'w') as archive:
            for name, value in files.items():
                archive.writestr(replay.PREFIX + name, value)
            archive.writestr(replay.PREFIX + 'SHA256SUMS', ''.join(f'{v}  {k}\n' for k, v in hashes.items()))
        self.pin = dict(revision=revision, packageSha256=replay.digest(self.path))
        write(self.receipt, dict(self.pin, entries=hashes, repeatSha256=self.pin['packageSha256']))
        runtime = install.bootstrap.PYTHON_SHA
        inputs = dict(self.pin, isoSha256=install.bootstrap.ISO_SHA)
        write(self.out/'inputs.json', dict(inputs, trial='snapshot-base', files={'python.zip': runtime}))
        scripts = self.root/'history'
        scripts.mkdir()
        staged = {'app/'+k: v for k, v in hashes.items()}
        staged.update(install.observer_files(scripts, self.trial, None))
        write(self.child/'inputs.json', sealed(dict(inputs, trial=self.trial, pythonSha256=runtime,
              observerDiscSha256='b'*64, files=staged)))
        desktop = dict(fs='NTFS', label='IFWDesktop', user='ifw-ui', administrator=False, session=1,
                       explorer=12, preparationMediumAbsent=True, logonCleanup=True)
        write(self.child/'desktop-ready.json', dict(desktop=desktop, scratch='child'))
        first = dict(sessionId=1, quitExit=0, editorPid=33, watcherPid=44, entries=list('abcde'))
        result = dict(sourceRevision=revision, sha256={k: v for k, v in hashes.items() if k.endswith('.exe')},
                      standardUser=True, architecture='AMD64', first=first, reopened=dict(first, editorPid=34,
                      watcherPid=45), uploadCount=0, mappings=0, accountClocks=0, lastSuccessfulSync=None)
        self.raw = self.child/'native-com1-result.json'
        write(self.raw, result)
        write(self.child/'result.json', result)
        gib = install.GIB
        event = dict(guest=True, reason='guest-shutdown')
        sample = dict(availableHost=6*gib, freeTmpfs=4*gib, freeDiskBytes=10*gib, fileLength=gib)
        for folder in (self.out, self.child):
            write(folder/'qmp.jsonl', dict(event='SHUTDOWN', data=event))
            write(folder/'resources.jsonl', sample)
        seed = dict(event='DEVICE_TRAY_MOVED', data={'id': 'seed-disc', 'tray-open': True})
        qmp = self.out/'qmp.jsonl'
        qmp.write_text(json.dumps(seed)+'\n'+qmp.read_text())
        disk = dict(removed=True, keyDestroyed=True, keyStorage='sealed anonymous memfd', encryption='luks',
                    filesystem='btrfs', image='/proc/123/fd/4',
                    format='qcow2', virtualBytes=42*gib, reserveBytes=8*gib, maxFileBytes=43*gib, lastSample=sample)
        common = dict(completed=True, scratchRemoved=True, storage='encrypted-local', network='none',
                      logicalDiskGiB=42, compact=False, diskFileLimit=43*gib, maxDiskFileLength=gib,
                      imageIndex=2, ramMiB=3072, vcpus=2, reserveWatcherExit=0, minDiskFree=10*gib,
                      minHostAvailable=6*gib, minTmpfsFree=4*gib, shutdownEvents=[event],
                      helperExit=dict(code=os.CLD_EXITED, status=0),
                      qemuMemory={'base-memory': 3*gib, 'plugged-memory': 0})
        original = dict(healthy=True, backing=False, inode=3, bytes=gib, firmwareSha256='c'*64, encryptedSha256='d'*64)
        counters = dict(write_errs=0, read_errs=0, flush_errs=0, corruption_errs=1, generation_errs=0)
        snapshot = dict(original=original, verifiedAfterBatch=True, storageCounters={'device': counters})
        write(self.out/'installation.json', dict(common, trial='snapshot-base', trials=[self.trial],
              passed=[self.trial], snapshotRequested=True, seedEjected=True, encryptedDisk=disk,
              scratch='base', lastPhase='PROVISION', snapshot=snapshot))
        clone = dict(source=original, compared=True, child=dict(original, inode=4, encryptedSha256='e'*64))
        write(self.child/'installation.json', dict(common, trial=self.trial, scratch='child', desktop=desktop,
              lastPhase='READY', uiResultAccepted=True, shutdownAcknowledged=True,
              nativeDesktopSha256=replay.digest(self.raw), encryptedDisk=dict(disk, image='/proc/123/fd/7', snapshot=clone)))

    def verify(self, *trials):
        return replay.verify(self.path, self.receipt, self.out, trials or [self.trial])

    def reject(self, path, key, wrong):
        original = path.read_bytes()
        data = json.loads(original)
        target = data
        *parents, field = key.split('.')
        for parent in parents:
            target = target[parent]
        target[field] = wrong
        write(path, data)
        with self.subTest(path=path, key=key), self.assertRaises((ValueError, RuntimeError)):
            self.verify()
        path.write_bytes(original)

    def test_notebook_replays_native_job_and_independent_build(self):
        batch = replay.batch
        pair = batch.candidate_pair
        revision = self.pin['revision']
        entries = replay.read(self.receipt)['entries']
        images = {k: v for k, v in entries.items() if k.endswith('.exe')}
        self.enterContext(patch.dict(pair.PACKAGES, {revision: (self.pin['packageSha256'], images)}))
        trial = batch.CONSUMER
        folder = self.root/revision/'test/desktop-consumer-windows-x64'
        folder.mkdir(parents=True)
        executable = folder/'job-notebook.exe'
        executable.write_bytes(b'private notebook')
        notebook = replay.digest(executable)
        compiler = folder/'compiler.json'
        write(compiler, dict(revision=revision, target='x86_64-pc-windows-msvc',
                             executableSha256=notebook, dependencies={'root': 'job-notebook'}))
        self.enterContext(patch.dict(batch.NOTEBOOKS, {revision: ('test', notebook, replay.digest(compiler))}))
        self.enterContext(patch.object(batch.install, 'MSVC_NOTEBOOK_CONTROLS', frozenset({revision})))
        self.assertEqual(batch.options(trial, self.root, revision=revision)['consumer_build'], folder)
        batch.consumer_build(self.root, self.pin, entries)
        out = self.child.rename(self.out/trial)
        (out/'consumer-compiler.json').write_bytes(compiler.read_bytes())
        base = replay.read(self.out/'inputs.json')
        for script in ('provision.ps1', 'session.ps1', 'clear-logon.ps1'):
            base['files'][script] = replay.digest(install.HERE/script)
        base['files']['finish.ps1'] = replay.digest(install.CORE/'finish.ps1')
        write(self.out/'inputs.json', base)
        write(self.out/'installation.json', dict(replay.read(self.out/'installation.json'), trials=[trial], passed=[trial]))
        inputs = dict(replay.read(out/'inputs.json'), trial=trial, consumerSha256=notebook,
                      files={'app/'+k: v for k, v in entries.items()})
        scripts = self.root/'job'
        scripts.mkdir()
        inputs['files'].update(install.observer_files(scripts, trial, None))
        inputs['files']['app/job-notebook.exe'] = notebook
        write(out/'inputs.json', sealed(inputs))
        ready = replay.read(out/'desktop-ready.json')
        ready['desktop']['sid'] = 'S-1-5-21-1-2-3-1000'
        write(out/'desktop-ready.json', ready)
        menu = 'owner=17, 1/Open 2/Quit '
        ui = dict(productWindow=10, activatedBy=20, productPid=13, firstPid=17, secondPid=19,
                  openOwner=17, quitOwner=17, openLabel='Open', quitLabel='Quit', openMenu=menu, quitMenu=menu,
                  explorerPid=12, hiddenDuringWork=True, hiddenAtCompletion=True, restoredCheck='On',
                  secondStartedHidden=True, secondaryExit=0, productExit=0, firstExit=0, secondExit=0)
        state = {'config.yaml': 'a', 'sync-state.db': 'b'}
        activity = ['Application started', 'Settings saved: long batches', 'Job started: long batches', 'Window hidden',
                    'Job completed: long batches (40 batches, sum of squares 22140)', 'Window opened',
                    'Application stopped', 'Application started', 'Window opened', 'Application stopped']
        result = dict(sha256=images, sourceRevision=revision, packageSha256=self.pin['packageSha256'],
                      consumerSha256=notebook, standardUser=True, architecture='AMD64', ui=ui,
                      authenticode=dict.fromkeys([*images, 'job-notebook.exe'], 'NotSigned'),
                      productStateBefore=state, productStateAfter=state, activity=activity,
                      settings='long batches\n', sumOfSquares=22140,
                      permissions=dict(exit=1, entriesAfter=[], activity=dict(exit=1, filesBefore=state, filesAfter=state),
                                       broad=dict(rules=[dict(sid='S-1-5-32-546')]),
                                       private=dict(user=ready['desktop']['sid'], rules=[])))

        def run(**changes):
            for name in ('native-com1-result.json', 'result.json'):
                write(out/name, dict(result, **changes))
            stats = dict(replay.read(out/'installation.json'), trial=trial, desktop=ready['desktop'],
                         nativeDesktopSha256=replay.digest(out/'native-com1-result.json'))
            write(out/'installation.json', stats)
            return replay.verify(self.path, self.receipt, self.out, [trial], controls=self.root)

        self.assertEqual(run()['passed'], [trial])
        for change in (dict(activity=activity[:-1]), dict(activity=activity+[activity[4]]),
                       dict(ui=dict(ui, explorerPid=99)), dict(consumerSha256='e'*64)):
            with self.subTest(change=change), self.assertRaises((ValueError, RuntimeError, AssertionError)):
                run(**change)
        (out/'consumer-compiler.json').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'compiler receipt'):
            run()
        executable.unlink()
        with self.assertRaisesRegex(ValueError, 'independent desktop input'):
            batch.consumer_build(self.root, self.pin, entries)

    def test_notebook_preflight_uses_extracted_candidate_transfer(self):
        batch = replay.batch
        revision = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
        package, entries = batch.candidate_pair.PACKAGES[revision]
        pin = dict(revision=revision, packageSha256=package)
        folder = self.root/revision/'cloud-50667456778/desktop-consumer-windows-x64'
        folder.mkdir(parents=True)
        executable = folder/'job-notebook.exe'
        executable.write_bytes(b'synthetic notebook')
        notebook = replay.digest(executable)
        compiler = folder/'compiler.json'
        write(compiler, dict(revision=revision, target='x86_64-pc-windows-msvc',
                             executableSha256=notebook, dependencies={'root': 'job-notebook'}))
        collection = batch.NOTEBOOKS[revision][0]
        with patch.dict(batch.NOTEBOOKS, {revision: (collection, notebook, replay.digest(compiler))}):
            self.assertEqual(batch.consumer_build(self.root, pin, entries), notebook)
            folder.parent.rename(self.root/revision/'cloud-50667456696')
            with self.assertRaisesRegex(ValueError, 'independent desktop input'):
                batch.consumer_build(self.root, pin, entries)

    def test_notebook_cannot_substitute_for_different_provisioning(self):
        batch = replay.batch
        self.assertEqual(set(batch.NOTEBOOKS), {batch.candidate_pair.REVISION, batch.candidate_pair.STOP_CONTROL,
                                                batch.candidate_pair.STOP_FIX, batch.candidate_pair.DIRECTORY_RECHECK,
                                                batch.candidate_pair.SESSION_MONITOR, batch.candidate_pair.RUNTIME_CREDITS,
                                                batch.candidate_pair.DIVISION, batch.candidate_pair.TEXT,
                                                batch.candidate_pair.FIRST_MINGW, batch.candidate_pair.PREVIOUS_MSVC,
                                                batch.candidate_pair.DISCONNECT})
        with self.assertRaisesRegex(ValueError, 'pinned Windows Job Notebook'):
            batch.options(batch.CONSUMER, self.root, revision=batch.candidate_pair.PREVIOUS)
        for revision, (build, _, _) in batch.NOTEBOOKS.items():
            folder = batch.options(batch.CONSUMER, self.root, revision=revision)['consumer_build']
            self.assertEqual(folder, self.root/revision/build/'desktop-consumer-windows-x64')
        batch.check_trials(['session-end', *batch.EXTRA_OBSERVERS, batch.CONSUMER], self.root, None)
        for trial in ('product-ime', 'product-display', 'smb-loopback', 'three-folders'):
            with self.subTest(trial=trial), self.assertRaises(ValueError):
                batch.options(trial, self.root)
        for stats in (dict(retryInputs={'1': {}}), dict(observerFailures={'1': 'failed'}), dict(peer={})):
            with self.assertRaisesRegex(ValueError, 'offline Job Notebook'):
                batch.consumer_activity(stats, {})

    def test_completed_batch(self):
        report = self.verify()
        self.assertEqual(report['passed'], [self.trial])
        self.assertEqual(report['packageSha256'], self.pin['packageSha256'])
        self.assertEqual(report['observations'][self.trial]['nativeSha256'], replay.digest(self.raw))
        self.reject(self.child/'inputs.json', 'manifestSha256', 'f'*64)

    def test_old_editor_script_requires_matching_historical_package(self):
        pair = replay.batch.candidate_pair
        inputs = replay.read(self.child/'inputs.json')
        hashes = replay.read(self.receipt)['entries']
        editor = 'tools/rust-qa/prototype/windows_editor.py'
        inputs['files'][editor] = '9310b6b4074f55da80f3e38de2ec868f6e241145fabed46fb8b7546759fb3235'

        def check(pin):
            replay.extra_inventory(sealed(dict(inputs, **pin)), {}, pin, hashes, None)

        for revision in (pair.PREVIOUS, pair.DISCONNECT, pair.SESSION_MONITOR, pair.DIRECTORY_RECHECK):
            pin = dict(revision=revision, packageSha256=pair.PACKAGES[revision][0])
            check(pin)
            with self.assertRaisesRegex(ValueError, 'inventory'):
                check(dict(pin, packageSha256='0'*64))
        for revision in (pair.RUST_2930, pair.RUST_2862, pair.STOP_CONTROL, pair.BATCH_EDIT, pair.PARENT_EDIT,
                         pair.CLOSE_EDIT, pair.NTFS_EDIT, pair.WAL_EDIT, pair.SEPARATION_EDIT, pair.HANDOFF_EDIT,
                         pair.PUBLICATION_EDIT):
            with self.assertRaisesRegex(ValueError, 'inventory'):
                check(dict(revision=revision, packageSha256=pair.PACKAGES[revision][0]))
        with self.assertRaisesRegex(ValueError, 'inventory'):
            check(self.pin)
        inputs['files'][editor] = '1'*64
        with self.assertRaisesRegex(ValueError, 'inventory'):
            check(pin)

    def test_archived_session_inventory_requires_the_exact_package(self):
        pair = replay.batch.candidate_pair
        observer = install.product_observer('session-end')
        hashes = replay.read(self.receipt)['entries']
        files = {'app/'+k: hashes[k] for k in install.PACKAGE_FILES}
        files.update(observer['stage'](self.root))
        files.update(observer['BATCH_SOURCES'])

        def check(revision, package):
            pin = dict(revision=revision, packageSha256=package)
            inputs = sealed(dict(pin, trial='session-end', files=files))
            replay.extra_inventory(inputs, {}, pin, hashes, None)

        check(pair.BATCH_EDIT, pair.BATCH_PACKAGE)
        for revision, package in ((pair.PARENT_EDIT, pair.PARENT_PACKAGE), (pair.BATCH_EDIT, '0'*64)):
            with self.assertRaisesRegex(ValueError, 'inventory'):
                check(revision, package)
        files.update(observer['PARENT_SOURCES'])
        check(pair.PARENT_EDIT, pair.PARENT_PACKAGE)
        for revision, package in ((pair.RUST_2930, pair.RUST_2930_PACKAGE),
                                  (pair.RUST_2862, pair.RUST_2862_PACKAGE),
                                  (pair.PUBLICATION_EDIT, pair.PUBLICATION_PACKAGE),
                                  (pair.HANDOFF_EDIT, pair.HANDOFF_PACKAGE),
                                  (pair.SEPARATION_EDIT, pair.SEPARATION_PACKAGE),
                                  (pair.WAL_EDIT, pair.WAL_PACKAGE), (pair.NTFS_EDIT, pair.NTFS_PACKAGE),
                                  (pair.CLOSE_EDIT, pair.CLOSE_PACKAGE),
                                  (pair.PARENT_EDIT, '0'*64),
                                  (pair.BATCH_EDIT, pair.BATCH_PACKAGE)):
            with self.assertRaisesRegex(ValueError, 'inventory'):
                check(revision, package)
        files.update(observer['HANDOFF_SOURCES'])
        check(pair.HANDOFF_EDIT, pair.HANDOFF_PACKAGE)
        for revision, package in ((pair.HANDOFF_EDIT, pair.PUBLICATION_PACKAGE),
                                  (pair.PUBLICATION_EDIT, pair.PUBLICATION_PACKAGE),
                                  (pair.PUBLICATION_EDIT, pair.HANDOFF_PACKAGE)):
            with self.assertRaisesRegex(ValueError, 'inventory'):
                check(revision, package)
        files.update(observer['RUST_2862_SOURCES'])
        check(pair.RUST_2862, pair.RUST_2862_PACKAGE)
        for revision, package in ((pair.RUST_2862, pair.RUST_2930_PACKAGE),
                                  (pair.RUST_2930, pair.RUST_2930_PACKAGE),
                                  (pair.RUST_2930, pair.RUST_2862_PACKAGE)):
            with self.assertRaisesRegex(ValueError, 'inventory'):
                check(revision, package)
        files.update(observer['HANDOFF_SOURCES'])
        files['session_end_guest.py'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'inventory'):
            check(pair.HANDOFF_EDIT, pair.HANDOFF_PACKAGE)
        files.update(observer['PARENT_SOURCES'])
        with self.assertRaisesRegex(ValueError, 'inventory'):
            check(pair.PARENT_EDIT, pair.PARENT_PACKAGE)
        files.update(observer['BATCH_SOURCES'])
        with self.assertRaisesRegex(ValueError, 'inventory'):
            check(pair.BATCH_EDIT, pair.BATCH_PACKAGE)

    def test_parent_dvd_observers_are_tied_to_the_exact_archive(self):
        pair = replay.batch.candidate_pair
        # Keep the archive checks independent of a new diagnostic build.
        self.enterContext(patch.dict(replay.batch.DEVICE_COMPILERS, {pair.RUST_2930: '3'*64}))
        archived_2862 = {
            'clock-notifications': 'd9363aa01f698641006da12e187f9e231fe4ccef233862faa7a021cf355c664c',
            'device-recovery': '1600362d4d932134c5657a5e6031fb25f497b7af8b2f31c0b1b40749c79d4f2b',
        }
        for trial, name, previous in (
                ('clock-notifications', 'candidate_pair.py', 'f170856660dd8630df3a9a9553d79f5f657cfb71c3bfa3c9474405d92d4df039'),
                ('device-recovery', 'device_recovery.py', 'e9948604eeef2ffc7c9c82e4454e759370f1e527b517acf93f95bacdd6c26027')):
            def check(revision, package, selected, *, staged_hash=None):
                pin = dict(revision=revision, packageSha256=package)
                hashes = {**pair.PACKAGES[revision][1], 'REVISION.txt': '1'*64}
                staged = {name: staged_hash or replay.digest(install.HERE/name)}
                if trial == 'device-recovery':
                    staged['device-compiler.json'] = replay.batch.DEVICE_COMPILERS[revision]
                observer = {'stage': lambda folder, **kwargs: staged, 'RECEIPT': 'device-compiler.json',
                            'control_archive': lambda controls: controls/'test.zip'}
                files = {'app/'+k: hashes[k] for k in install.PACKAGE_FILES}
                inputs = sealed(dict(pin, trial=trial, files={**files, **staged, name: selected}))
                with patch.object(install, 'product_observer', return_value=observer):
                    replay.extra_inventory(inputs, {}, pin, hashes, None)
            check(pair.PARENT_EDIT, pair.PARENT_PACKAGE, previous)
            check(pair.CLOSE_EDIT, pair.CLOSE_PACKAGE, replay.digest(install.HERE/name))
            check(pair.NTFS_EDIT, pair.NTFS_PACKAGE, replay.digest(install.HERE/name))
            check(pair.RUST_2930, pair.RUST_2930_PACKAGE, replay.digest(install.HERE/name))
            check(pair.RUST_2862, pair.RUST_2862_PACKAGE, archived_2862[trial], staged_hash='4'*64)
            for revision, package in ((pair.RUST_2862, pair.RUST_2930_PACKAGE),
                                      (pair.RUST_2930, pair.RUST_2930_PACKAGE),
                                      (pair.PARENT_EDIT, pair.PARENT_PACKAGE)):
                with self.subTest(trial=trial, revision=revision), self.assertRaisesRegex(ValueError, 'inventory'):
                    check(revision, package, archived_2862[trial], staged_hash='4'*64)
            for revision, package in ((pair.RUST_2930, pair.RUST_2930_PACKAGE),
                                      (pair.RUST_2862, pair.RUST_2862_PACKAGE),
                                      (pair.PUBLICATION_EDIT, pair.PUBLICATION_PACKAGE),
                                      (pair.HANDOFF_EDIT, pair.HANDOFF_PACKAGE),
                                      (pair.SEPARATION_EDIT, pair.SEPARATION_PACKAGE),
                                      (pair.WAL_EDIT, pair.WAL_PACKAGE), (pair.NTFS_EDIT, pair.NTFS_PACKAGE),
                                      (pair.CLOSE_EDIT, pair.CLOSE_PACKAGE),
                                      (pair.BATCH_EDIT, pair.BATCH_PACKAGE),
                                      (pair.PARENT_EDIT, pair.CLOSE_PACKAGE)):
                with self.subTest(trial=trial, revision=revision), self.assertRaisesRegex(ValueError, 'inventory'):
                    check(revision, package, previous)
            with self.assertRaisesRegex(ValueError, 'inventory'):
                check(pair.PARENT_EDIT, pair.PARENT_PACKAGE, '0'*64)

    def test_rust_msi_package_uses_all_ntfs_edit_controls(self):
        trial = replay.batch.ntfs
        for name in ('RUST_2862', 'RUST_2930'):
            revision = getattr(replay.batch.candidate_pair, name)
            self.assertEqual(getattr(trial, name), revision)
            self.assertEqual(trial.edit_scripts(revision), trial.BATCH_SCRIPTS)
            self.assertIn('upload_batch_overlap.py', trial.edit_scripts(revision))

    def test_batch_edit_checks_each_offline_observer_and_retry(self):
        batch = replay.batch
        pin = dict(self.pin, revision=batch.candidate_pair.BATCH_EDIT)
        hashes = replay.read(self.receipt)['entries']
        app = {'app/'+k: hashes[k] for k in install.PACKAGE_FILES}
        trials = ('connection-history', 'connection-details', 'tray-restart', 'cleanup-permissions',
                  'screen-reader', 'offline-membership', 'membership-interruption', 'log-target')
        self.assertEqual(set(trials), set(batch.TRIALS) - {
            *batch.PRESEAL, *batch.STANDARD_OBSERVERS, batch.CONSUMER, batch.ntfs.MODE})

        # Host-only tests have the original reader scripts but no private NVDA archive.
        reader = install.product_observer('screen-reader')
        script = reader['HERE']/'screen_reader.py'
        media = {reader['ASSET']: reader['DIGEST'], script.relative_to(install.REPO).as_posix(): replay.digest(script)}
        self.enterContext(patch.object(install, 'product_observer', return_value={'stage': lambda job: media.copy()}))
        for trial in trials:
            with self.subTest(trial=trial):
                job = self.root/trial
                job.mkdir()
                observer = install.observer_files(job, trial, None)
                files = {**app, **observer}
                inputs = dict(pin, trial=trial, files=files)
                if trial in batch.CONTROLS:
                    folder = 'log-target-control' if trial == 'log-target' else 'membership-control'
                    files[folder+'/'+replay.WORKER] = '1'*64
                    files[folder+'/REVISION.txt'] = '2'*64
                inputs = sealed(inputs)
                replay.extra_inventory(inputs, {}, pin, hashes, None)
                with self.assertRaisesRegex(ValueError, 'manifest'):
                    replay.extra_inventory(dict(inputs, manifestSha256='0'*64), {}, pin, hashes, None)
                name = next(key for key in observer if key.endswith('.py'))
                for changed in ({**files, name: '0'*64}, {k: v for k, v in files.items() if k != name},
                                {**files, 'extra.ps1': '1'*64}):
                    with self.assertRaisesRegex(ValueError, 'inventory'):
                        replay.extra_inventory(sealed(dict(inputs, files=changed)), {}, pin, hashes, None)
                retry = dict(retryInputs={'2': observer})
                if trial == 'screen-reader':
                    with self.assertRaisesRegex(ValueError, 'screen reader'):
                        replay.extra_inventory(inputs, dict(observerFailures={'1': 'failed'}), pin, hashes, None)
                else:
                    replay.extra_inventory(inputs, retry, pin, hashes, None)
                    retry['retryInputs']['2'] = {**observer, name: '0'*64}
                with self.assertRaisesRegex(ValueError, 'replacement'):
                    replay.extra_inventory(inputs, retry, pin, hashes, None)

    def test_requires_exact_trials_and_packages(self):
        for trials in [(self.trial, self.trial), ('connection-details',), (self.trial, 'connection-details')]:
            with self.subTest(trials=trials), self.assertRaises(ValueError):
                self.verify(*trials)
        self.reject(self.out/'installation.json', 'passed', [])
        self.reject(self.receipt, 'repeatSha256', '1'*64)
        self.reject(self.receipt, 'revision', 'b'*40)
        for folder in (self.out, self.child):
            self.reject(folder/'inputs.json', 'packageSha256', '1'*64)

    def test_rejects_reuse_or_incomplete_shutdown(self):
        self.reject(self.out/'installation.json', 'snapshot.verifiedAfterBatch', False)
        self.reject(self.out/'installation.json', 'snapshot.storageCounters.device.read_errs', 1)
        for folder in (self.out, self.child):
            self.reject(folder/'installation.json', 'encryptedDisk.keyDestroyed', False)
            qmp = folder/'qmp.jsonl'
            contents = qmp.read_text()
            qmp.write_text(json.dumps(dict(event='BLOCK_IO_ERROR'))+'\n'+contents)
            with self.assertRaisesRegex(RuntimeError, 'BLOCK_IO_ERROR'):
                self.verify()
            qmp.write_text(contents)
            self.reject(folder/'resources.jsonl', 'freeDiskBytes', 1)
        for key, wrong in [('source.inode', 5), ('compared', False), ('child.backing', True),
                           ('child.firmwareSha256', 'f'*64), ('child.encryptedSha256', 'd'*64)]:
            self.reject(self.child/'installation.json', 'encryptedDisk.snapshot.'+key, wrong)
        self.reject(self.child/'installation.json', 'shutdownAcknowledged', False)

    def test_replays_native_bytes_even_if_the_normalized_report_and_hash_agree(self):
        self.reject(self.child/'result.json', 'uploadCount', 1)
        self.reject(self.raw, 'uploadCount', 1)
        result = replay.read(self.raw)
        result['reopened']['watcherPid'] = result['first']['watcherPid']
        write(self.raw, result)
        write(self.child/'result.json', result)
        path = self.child/'installation.json'
        write(path, dict(replay.read(path), nativeDesktopSha256=replay.digest(self.raw)))
        with self.assertRaisesRegex(RuntimeError, 'history'):
            self.verify()

    def test_membership_comparisons_require_different_controls(self):
        hashes = {replay.WORKER: '1'*64, 'REVISION.txt': '2'*64}
        selection = 'membership-control'
        pin = dict(revision=install.CONTROL_REVISIONS[selection], packageSha256=install.CONTROL_PACKAGES[selection])
        inputs = dict(trial='offline-membership', files={selection+'/'+k: v for k, v in hashes.items()},
                      membershipControl=dict(pin, nonce='0'*32, workerSha256=hashes[replay.WORKER]))
        with patch.object(replay, 'package', return_value=(pin, hashes)):
            self.assertEqual(replay.control(inputs, self.root, self.pin), pin['revision'])
            with self.assertRaisesRegex(ValueError, 'earlier Windows package'):
                replay.control(dict(inputs, trial='membership-interruption'), self.root, self.pin)
