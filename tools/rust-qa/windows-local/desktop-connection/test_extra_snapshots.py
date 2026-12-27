"""Use tiny synthetic media to check the second batch without starting a guest."""
import hashlib
from copy import deepcopy
import json
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

import install
import snapshot_batch as batch
from snapshot_batch import ntfs
import verify_snapshot_batch as replay


def archive(path, receipt, revision):
    files = {name: name.encode() for name in install.PACKAGE_FILES}
    files['REVISION.txt'] = revision.encode()
    hashes = {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}
    with zipfile.ZipFile(path, 'w') as package:
        for name, value in files.items():
            package.writestr(replay.PREFIX + name, value)
        package.writestr(replay.PREFIX+'SHA256SUMS', ''.join(f'{v}  {k}\n' for k, v in hashes.items()))
    pin = dict(revision=revision, packageSha256=replay.digest(path))
    install.write_json(receipt, dict(pin, entries=hashes, repeatSha256=pin['packageSha256']))
    return pin, hashes


def held_receipt(worker):
    """Synthetic NTFS observations including a committed transfer and an interrupted request."""
    data = dict(workerSha256=worker)
    sequences = dict(mapped='prev sent edit', interrupted='sent next edit next',
                     committed='sent next next', remapped='prev sent edit next next',
                     debounce='prev edit', rejected='prev sent edit')
    for case, sequence in sequences.items():
        bodies = sequence.split()
        names = ['live.jpg', 'next.jpg'] if 'next' in bodies else ['live.jpg']
        if case in ('committed', 'interrupted'):
            names = ['batch\\' + name for name in names]
        contents = [b'sent' if case == 'committed' else b'edit', b'next']
        rows = [[name, hashlib.sha256(body).hexdigest(), 0, 0] for name, body in zip(names, contents)]
        data[case] = dict(nativeWatchSources=1, requests=len(bodies), received=bodies, afterRestart=rows,
                          repeatedUploads=0)
    return data


def commit_receipt(worker):
    sent = hashlib.sha256(b'sent').hexdigest()
    edit = hashlib.sha256(b'edit').hexdigest()
    data = dict(workerSha256=worker, cases={})
    for name, sequence, first in (
            ('in-place', 'sent edit', 1), ('atomic', 'sent edit', 1), ('previous', 'prev sent edit', 1),
            ('live', 'sent edit', 0), ('unchanged', 'sent', 0), ('new-time', 'sent edit', 1)):
        current = edit if sequence.endswith('edit') else sent
        stamp = 1700000002 if name == 'new-time' else 1700000001
        data['cases'][name] = dict(
            passed=True, nativeWatchSources=1, periodicOnlySources=0, journalBytes=4616,
            before=dict(file=70, sha256=sent, mtimeNs=1700000001 * 10**9),
            after=dict(file=71 if name == 'atomic' else 70, sha256=current, mtimeNs=stamp * 10**9),
            received=[[201, value] for value in sequence.split()], expectedId=current,
            afterStop=[['live.jpg', edit if name == 'live' else sent, 0, 0]],
            scans=[dict(uploaded=n, mappings=[['live.jpg', current, 0, 0]]) for n in (first, 0)])
    return data


def mapping_receipt(worker):
    """Keep distinct copies of each SQLite checkpoint, as in the guest JSON."""
    data = dict(workerSha256=worker, cases={})
    prev, edit, gate = (hashlib.sha256(body).hexdigest() for body in (b'prev', b'edit', b'gate'))
    original = [['live.jpg', prev, 0, 0, '', 1, '2026-12-22T21:22:48.0991202+00:00']]
    edited = [['live.jpg', edit, 0, 0, '', 1, '2026-12-22T21:22:50.0197446+00:00']]
    locked = [['gate.jpg', gate, 0, 0, '', 2, '2026-12-22T21:22:50.0318610+00:00'], *edited]
    assigned = [['Live.JPG', edit, 0, 0, 'A', 1, '2026-12-22T21:22:50.0197446+00:00']]
    base = dict(passed=True, nativeWatchSources=1, periodicOnlySources=0, stopExit=0)
    previous = dict(base, previous=original, afterStop=original, afterSave=original)
    for case in ('locked', 'locked-stop'):
        data['cases'][case] = dict(previous,
            barrier=dict(processed=2, failed=2, gateStatus=503, mappingBusy=True, lockedThroughStop=case == 'locked-stop'),
            received=[[201, 'prev'], [503, 'gate'], [201, 'edit'], [201, 'gate']],
            scans=[dict(uploaded=n, mappings=locked, assignments=[]) for n in (2, 0)])
    data['cases']['album'] = dict(previous, barrier=None, received=[[201, 'prev'], [201, 'sent'], [201, 'edit']],
        scans=[dict(uploaded=1, mappings=assigned, assignments=[['one', edit]]),
               dict(uploaded=0, mappings=edited, assignments=[['one', edit]])])
    received = [[503, 'sent'], [201, 'edit']]
    data['cases']['rejected-live'] = dict(base, barrier=dict(rejectedStatus=503, mappingBusy=True, pending=1),
        staleReports=0, beforeStop=edited, afterStop=edited, received=received, receivedBeforeStop=received,
        scans=[dict(uploaded=0, mappings=edited, assignments=[]) for _ in range(2)])
    return json.loads(json.dumps(data))


def incomplete_receipt(worker):
    data = dict(workerSha256=worker, cases={})
    prev, edit, free = (hashlib.sha256(body).hexdigest() for body in (b'prev', b'edit', b'free'))
    previous = ['live.jpg', prev, 0, 0, '', 1, '2026-12-22T21:22:48.0991202+00:00']
    other = ['new.jpg', free, 0, 0, '', 2, '2026-12-22T21:22:49.0991202+00:00']
    assigned = ['live.jpg', edit, 0, 0, 'A', 1, '2026-12-22T21:22:50.0197446+00:00']
    sent = [[201, body] for body in ('prev', 'sent', 'free')]
    for order, album, calls in (('owner-first', 'A', 2), ('album-first', '', 1)):
        last = [*assigned[:4], album, *assigned[5:]]
        partial = dict(uploaded=1, failed=1, pending=0, downloaded=0, assignments=[], mappings=[previous, other],
                       errors=[r'C:\work\media: watch tree exceeds 128 levels'], received=sent)
        recovery = dict(uploaded=1, failed=0, pending=0, downloaded=0, assignments=[['one', edit]],
                        mappings=[assigned, other], errors=[], received=sent + [[201, 'edit']])
        repeat = dict(recovery, uploaded=0, assignments=[['one', edit]] * calls, mappings=[last, other])
        data['cases'][order] = dict(passed=True, nativeWatchSources=1, periodicOnlySources=0, stopExit=0,
                                    previous=[previous], scans=[partial, recovery, repeat])
    return json.loads(json.dumps(data))


def overlap_receipt(worker):
    results = []
    for mode in (None, 'uploadNew', 'uploadAll'):
        for count in (1, 2):
            names = ['first.jpg', 'second.jpg'][:count]
            for first in (False, True):
                arrivals = [16] if count == 1 else [1, 1.01]
                src, prefix = ('child', '') if mode and first else ('pictures', 'Child/' if mode else '')
                rows = [[src, prefix+n, 'Child', 'id-'+n] for n in names]
                saved = [['id-'+n, i, '2026-12-22T21:22:59.0991202+00:00'] for i, n in enumerate(names, 1)]
                assignments = [['Child', n] for n in names]
                results.append(dict(childMode=mode, albumFirst=first, originals=count,
                                    nativeWatchSources=2, pending=[0, 2*count, 1, 0],
                                    uploadsByReport=[0, 0, 0, count], arrivalFromLaunch=0.1,
                                    firstFromLaunch=0.1+arrivals[0],
                                    uploads=[dict(name=n, secondsFromArrival=t) for n, t in zip(names, arrivals)],
                                    mappings=rows, watchAssignments=assignments, checkpoints=saved,
                                    restart=dict(uploaded=0, failed=0, pending=0, mappings=deepcopy(rows), posts=names,
                                                 checkpoints=deepcopy(saved), assignments=deepcopy(assignments))))
    return dict(workerSha256=worker, maxBatchSize=2, intervalSeconds=16, previous=False, rust=results)


class ExtraSnapshots(unittest.TestCase):
    def test_in_place_observer_is_the_windows_helper(self):
        self.assertEqual(Path(ntfs.__file__).resolve(), install.HERE/'upload_new_in_place.py')
        self.assertEqual(ntfs.MODE, 'upload-new-in-place')

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.package = self.root/'package.zip'
        self.receipt = self.root/'receipt.json'
        self.pin, self.hashes = archive(self.package, self.receipt, 'a'*40)
        self.python = self.root/'embedded.zip'
        self.python.write_bytes(b'fake runtime')
        (self.root/'OVMF_VARS_4M.qcow2').write_bytes(b'fake firmware')
        self.enterContext(patch.multiple(install.bootstrap, ISO_SHA=replay.digest(self.package),
                                        PYTHON_SHA=replay.digest(self.python), FIRMWARE=self.root))
        seed = self.root/'base'
        seed.mkdir()
        install.standard_seed(seed, self.python)
        self.seed = {f.name: replay.digest(f) for f in seed.iterdir()}

    def prepare(self, trial, ntfs_inputs=None):
        root = self.root/trial
        root.mkdir()
        discs = []

        def dvd(path, label, directory):
            discs.append(label)
            if label == 'IFWGUIWAIT':
                path.write_bytes(b'wait')
            else:
                self.assertEqual(label, 'IFWGUIJOB')
                manifest = directory/'manifest.json'
                files = {p.relative_to(directory).as_posix(): replay.digest(p)
                         for p in directory.rglob('*') if p.is_file() and p != manifest}
                self.assertEqual(files, replay.read(manifest)['files'])
                path.write_bytes(manifest.read_bytes())

        with patch.object(install, 'make_dvd', dvd), patch.object(install.subprocess, 'check_output', return_value=''):
            inputs = install.prepare(root, self.package, self.python, self.package, self.receipt,
                                     'encrypted-local', trial, root, snapshot_files=self.seed,
                                     **batch.options(trial, self.root, ntfs_inputs))
            if trial in batch.PRESEAL:
                batch.preseal(root, root, inputs)
                self.assertEqual(discs, ['IFWGUIWAIT', 'IFWGUIJOB'])
            else:
                self.assertEqual(discs, ['IFWGUIJOB'])
        self.assertFalse((root/'seed.iso').exists())
        self.assertFalse((root/'job').exists())
        self.assertEqual(replay.digest(root/'job.iso'), inputs['observerDiscSha256'])
        self.assertEqual(replay.read(root/'job.iso'), install.manifest(inputs, inputs['files']))
        replay.extra_inventory(inputs, {}, self.pin, self.hashes, ntfs_inputs)
        return inputs

    def test_screen_reader_input_is_checked_before_provisioning(self):
        args = SimpleNamespace(controls=self.root/'controls')
        reader = dict(install.product_observer('screen-reader'), ROOT=self.root)
        installer = self.root/'artifacts/rust/windows-reader/input'/reader['ASSET']
        with patch.object(install, 'product_observer', return_value=reader):
            batch.check_offline(args, ['build-language'])
            with self.assertRaisesRegex(ValueError, 'pinned portable NVDA'):
                batch.check_offline(args, ['screen-reader'])
            installer.parent.mkdir(parents=True)
            installer.write_bytes(b'wrong media')
            with self.assertRaisesRegex(ValueError, 'pinned portable NVDA'):
                batch.check_offline(args, ['screen-reader'])
            checked = []
            reader['check_installer'] = checked.append
            batch.check_offline(args, ['build-language', 'screen-reader'])
            self.assertEqual(checked, [installer])

    def test_selected_worker_controls_are_checked_before_provisioning(self):
        args = SimpleNamespace(controls=self.root)
        for trial, (argument, selection) in batch.CONTROLS.items():
            with self.subTest(trial=trial):
                package, receipt = batch.options(trial, self.root)[argument]
                with self.assertRaises(FileNotFoundError):
                    batch.check_offline(args, [trial])
                package.parent.mkdir(parents=True)
                receipt.parent.mkdir()
                pin, _ = archive(package, receipt, install.CONTROL_REVISIONS[selection])
                with self.assertRaises(ValueError):
                    batch.check_offline(args, [trial])
                with patch.dict(install.CONTROL_PACKAGES, {selection: pin['packageSha256']}):
                    batch.check_offline(args, [trial])
                    original = replay.read(receipt)
                    for key in ('revision', 'repeatSha256', 'worker', 'marker'):
                        changed = replay.read(receipt)
                        if key in ('worker', 'marker'):
                            member = replay.WORKER if key == 'worker' else 'REVISION.txt'
                            changed['entries'][member] = '0'*64
                        else:
                            changed[key] = '0'*len(changed[key])
                        receipt.write_text(json.dumps(changed))
                        with self.subTest(field=key), self.assertRaises(ValueError):
                            batch.check_offline(args, [trial])
                        receipt.write_text(json.dumps(original))
        # A batch without historical comparisons needs no original ZIPs.
        batch.check_offline(SimpleNamespace(controls=self.root/'empty'), ['build-language'])

    def test_presealed_language_and_detached_folder(self):
        old_zip, old_receipt = batch.options('offline-connection', self.root)['connection_control']
        self.assertEqual(old_zip.relative_to(self.root).parts[0], 'b6435a0')
        old_zip.parent.mkdir(parents=True)
        old_receipt.parent.mkdir()
        pin, _ = archive(old_zip, old_receipt, install.CONTROL_REVISIONS['connection-control'])
        with patch.dict(install.CONTROL_PACKAGES, {'connection-control': pin['packageSha256']}):
            inputs = self.prepare('offline-connection')
            self.assertEqual(replay.control(inputs, self.root, self.pin), pin['revision'])
            inputs['connectionControl']['workerSha256'] = '0'*64
            with self.assertRaisesRegex(ValueError, 'Control differs'):
                replay.control(inputs, self.root, self.pin)
        language = self.prepare('build-language')
        with self.assertRaisesRegex(ValueError, 'pending'):
            batch.preseal(self.root/'build-language', self.root, language)
        with self.assertRaisesRegex(ValueError, 'manifest'):
            replay.extra_inventory(dict(language, manifestSha256='0'*64), {}, self.pin, self.hashes, None)
        del language['files']['tools/rust-qa/prototype/shipping-handover/windows/pending_scan.py']
        with self.assertRaisesRegex(ValueError, 'inventory'):
            replay.extra_inventory(language, {}, self.pin, self.hashes, None)

    def test_wrong_seed_or_missing_and_unused_kit(self):
        self.seed['unexpected'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'provisioning'):
            self.prepare('build-language')
        for trials, pair in [([ntfs.MODE], None), (['build-language'], [self.root, self.receipt]),
                             ([ntfs.MODE, ntfs.MODE], [self.root, self.receipt])]:
            with self.subTest(trials=trials), self.assertRaises(ValueError):
                batch.check_trials(trials, self.root, pair)
        self.assertEqual(set(batch.PRESEAL), set(batch.TRIALS).intersection(install.DEFERRED_OBSERVERS))

    def test_in_place_media_and_replay(self):
        self.check_in_place_media_and_replay()

    def test_queued_edit_media_and_replay(self):
        self.assertEqual(ntfs.QUEUED_EDIT, batch.candidate_pair.QUEUED_EDIT)
        self.pin, self.hashes = archive(self.package, self.receipt, ntfs.QUEUED_EDIT)
        with patch.object(install.bootstrap, 'ISO_SHA', replay.digest(self.package)):
            self.check_in_place_media_and_replay()

    def test_commit_edit_media_and_replay(self):
        self.assertEqual(ntfs.COMMIT_EDIT, batch.candidate_pair.COMMIT_EDIT)
        self.pin, self.hashes = archive(self.package, self.receipt, ntfs.COMMIT_EDIT)
        with patch.object(install.bootstrap, 'ISO_SHA', replay.digest(self.package)):
            self.check_in_place_media_and_replay()

    def test_mapping_edit_media_and_replay(self):
        self.assertEqual(ntfs.MAPPING_EDIT, '0e2739813656741a71b6a1222638ae322f29e89a')
        self.pin, self.hashes = archive(self.package, self.receipt, ntfs.MAPPING_EDIT)
        with patch.object(install.bootstrap, 'ISO_SHA', replay.digest(self.package)):
            self.check_in_place_media_and_replay()

    def test_incomplete_owner_media_and_replay(self):
        self.assertEqual(ntfs.INCOMPLETE_EDIT, '98cc6afe2fbe5bb306585a733a246aff424912af')
        self.pin, self.hashes = archive(self.package, self.receipt, ntfs.INCOMPLETE_EDIT)
        with patch.object(install.bootstrap, 'ISO_SHA', replay.digest(self.package)):
            self.check_in_place_media_and_replay()

    def test_overlap_batch_media_and_replay(self):
        self.assertEqual(ntfs.BATCH_EDIT, '44fb4fa42b348de1486359c37bc80fbe2d0d8920')
        self.pin, self.hashes = archive(self.package, self.receipt, ntfs.BATCH_EDIT)
        with patch.object(install.bootstrap, 'ISO_SHA', replay.digest(self.package)):
            self.check_in_place_media_and_replay()

    def test_parent_edit_media_and_replay(self):
        self.assertEqual(ntfs.PARENT_EDIT, batch.candidate_pair.PARENT_EDIT)
        self.pin, self.hashes = archive(self.package, self.receipt, ntfs.PARENT_EDIT)
        with patch.object(install.bootstrap, 'ISO_SHA', replay.digest(self.package)):
            self.check_in_place_media_and_replay()

    def test_close_edit_media_and_replay(self):
        self.assertEqual(ntfs.CLOSE_EDIT, batch.candidate_pair.CLOSE_EDIT)
        self.pin, self.hashes = archive(self.package, self.receipt, ntfs.CLOSE_EDIT)
        with patch.object(install.bootstrap, 'ISO_SHA', replay.digest(self.package)):
            self.check_in_place_media_and_replay()

    def test_ntfs_start_media_and_replay(self):
        self.assertEqual(ntfs.NTFS_EDIT, batch.candidate_pair.NTFS_EDIT)
        self.pin, self.hashes = archive(self.package, self.receipt, ntfs.NTFS_EDIT)
        with patch.object(install.bootstrap, 'ISO_SHA', replay.digest(self.package)):
            self.check_in_place_media_and_replay()

    def test_rust_2930_media_and_replay(self):
        self.pin, self.hashes = archive(self.package, self.receipt, batch.candidate_pair.RUST_2930)
        with patch.object(install.bootstrap, 'ISO_SHA', replay.digest(self.package)):
            self.check_in_place_media_and_replay()

    def test_rust_2862_media_and_replay(self):
        self.pin, self.hashes = archive(self.package, self.receipt, batch.candidate_pair.RUST_2862)
        with patch.object(install.bootstrap, 'ISO_SHA', replay.digest(self.package)):
            self.check_in_place_media_and_replay()

    def test_download_publication_media_and_replay(self):
        self.assertEqual(ntfs.PUBLICATION_EDIT, batch.candidate_pair.PUBLICATION_EDIT)
        self.pin, self.hashes = archive(self.package, self.receipt, ntfs.PUBLICATION_EDIT)
        with patch.object(install.bootstrap, 'ISO_SHA', replay.digest(self.package)):
            self.check_in_place_media_and_replay()

    def test_interrupted_handoff_media_and_replay(self):
        self.assertEqual(ntfs.HANDOFF_EDIT, batch.candidate_pair.HANDOFF_EDIT)
        self.pin, self.hashes = archive(self.package, self.receipt, ntfs.HANDOFF_EDIT)
        with patch.object(install.bootstrap, 'ISO_SHA', replay.digest(self.package)):
            self.check_in_place_media_and_replay()

    def test_displaced_wal_media_and_replay(self):
        self.assertEqual(ntfs.SEPARATION_EDIT, batch.candidate_pair.SEPARATION_EDIT)
        self.pin, self.hashes = archive(self.package, self.receipt, ntfs.SEPARATION_EDIT)
        with patch.object(install.bootstrap, 'ISO_SHA', replay.digest(self.package)):
            self.check_in_place_media_and_replay()

    def test_wal_close_media_and_replay(self):
        self.assertEqual(ntfs.WAL_EDIT, batch.candidate_pair.WAL_EDIT)
        self.pin, self.hashes = archive(self.package, self.receipt, ntfs.WAL_EDIT)
        with patch.object(install.bootstrap, 'ISO_SHA', replay.digest(self.package)):
            self.check_in_place_media_and_replay()

    def test_overlap_batch_checks_originals_timing_and_restart(self):
        worker = self.hashes[ntfs.WORKER]
        data = overlap_receipt(worker)
        ntfs.verify_overlap_batches(data, worker)
        for path, replacement in (
                (('workerSha256',), '0'*64), (('previous',), True), (('rust',), data['rust'][:-1]),
                (('rust', 1, 'albumFirst'), False), (('rust', 4, 'pending', 2), 2),
                (('rust', 2, 'uploadsByReport'), [0, 2, 0, 0]),
                (('rust', 2, 'uploadsByReport'), [0, 0, 1, 1]),
                (('rust', 2, 'checkpoints', 1, 1), 1),
                (('rust', 2, 'restart', 'checkpoints', 1, 1), 3),
                (('rust', 2, 'restart', 'checkpoints', 1, 2), '2026-12-22T21:23:00.0991202+00:00'),
                (('rust', 1, 'restart', 'assignments'), [['Child', 'first.jpg']] * 2),
                (('rust', 3, 'uploads', 0, 'extra'), True),
                (('rust', 4, 'uploadsByReport', 3), 0), (('rust', 0, 'firstFromLaunch'), 1.1),
                (('rust', 2, 'uploads', 1, 'secondsFromArrival'), 16),
                (('rust', 3, 'uploads', 1, 'name'), 'first.jpg'),
                (('rust', 6, 'arrivalFromLaunch'), float('nan')),
                (('rust', 7, 'mappings', 0, 2), ''), (('rust', 9, 'nativeWatchSources'), 1),
                (('rust', 10, 'watchAssignments'), []), (('rust', 11, 'restart', 'uploaded'), 1),
                (('rust', 8, 'restart', 'mappings', 0, 3), 'different')):
            changed = deepcopy(data)
            target = changed
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = replacement
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'overlapping upload batches'):
                ntfs.verify_overlap_batches(changed, worker)

    def test_incomplete_owner_checks_each_checkpoint_in_both_orders(self):
        worker = self.hashes[ntfs.WORKER]
        data = incomplete_receipt(worker)
        ntfs.verify_incomplete_owner(data, worker)
        for case in data['cases']:
            for path, replacement in (
                    (('previous', 0, 1), '0'*64), (('nativeWatchSources',), 0), (('passed',), 1),
                    (('scans', 0, 'errors'), ['other']), (('scans', 0, 'assignments'), [['one', 'prev']]),
                    (('scans', 0, 'mappings', 0, 6), '2026-12-22T21:22:59.0991202+00:00'),
                    (('scans', 0, 'received'), [[201, 'prev'], [201, 'sent']]),
                    (('scans', 1, 'mappings', 1, 5), 3), (('scans', 1, 'assignments'), []),
                    (('scans', 2, 'received', 3, 1), 'prev'), (('scans', 2, 'uploaded'), 1)):
                changed = deepcopy(data)
                target = changed['cases'][case]
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = replacement
                with self.subTest(case=case, path=path), self.assertRaisesRegex(ValueError, 'incomplete owner'):
                    ntfs.verify_incomplete_owner(changed, worker)

    def test_mapping_edits_require_live_recovery_and_both_scans(self):
        worker = self.hashes[ntfs.WORKER]
        data = mapping_receipt(worker)
        ntfs.verify_mapping_edits(data, worker)
        repeated = deepcopy(data)
        scan = repeated['cases']['album']['scans'][1]
        scan['assignments'] *= 2
        scan['mappings'][0][4] = 'A'
        ntfs.verify_mapping_edits(repeated, worker)
        prev = hashlib.sha256(b'prev').hexdigest()
        for case in data['cases']:
            missing = deepcopy(data)
            del missing['cases'][case]
            with self.subTest(missing=case), self.assertRaisesRegex(ValueError, 'mapping edits'):
                ntfs.verify_mapping_edits(missing, worker)
            invalid = [(('passed',), 1), (('nativeWatchSources',), 0), (('periodicOnlySources',), 1),
                       (('stopExit',), False), (('received', 0, 0), 200), (('received', 1, 1), 'wrong'),
                       (('afterStop', 0, 5), 2), (('afterStop', 0, 6), 'changed'),
                       (('scans', 0, 'mappings', 0, 0), 'other.jpg'), (('scans', 0, 'mappings', 0, 1), prev),
                       (('scans', 1, 'mappings', 0, 1), prev), (('scans', 0, 'uploaded'), 3),
                       (('scans', 1, 'uploaded'), 1), (('scans', 1, 'assignments'), [['one', prev]])]
            if case != 'rejected-live':
                invalid += [(('previous', 0, 1), '0'*64), (('afterSave', 0, 4), 'A')]
            if case.startswith('locked'):
                invalid += [(('barrier', 'lockedThroughStop'), case == 'locked'), (('barrier', 'mappingBusy'), False),
                            (('received', 2, 1), 'gate'), (('scans', 1, 'mappings', 1, 1), prev)]
            elif case == 'album':
                invalid += [(('scans', 0, 'assignments'), []), (('scans', 0, 'assignments'), [['one', prev]]),
                            (('scans', 0, 'mappings', 0, 4), ''), (('scans', 1, 'mappings', 0, 4), 'B')]
            else:
                invalid += [(('beforeStop',), []), (('receivedBeforeStop',), [[503, 'sent']]),
                            (('staleReports',), 3), (('barrier', 'pending'), 0)]
            for path, value in invalid:
                changed = deepcopy(data)
                item = changed['cases'][case]
                for key in path[:-1]:
                    item = item[key]
                item[path[-1]] = value
                with self.subTest(case=case, path=path), self.assertRaisesRegex(ValueError, 'mapping edits'):
                    ntfs.verify_mapping_edits(changed, worker)

    def test_commit_edits_reject_incomplete_or_inconsistent_checkpoints(self):
        worker = self.hashes[ntfs.WORKER]
        data = commit_receipt(worker)
        ntfs.verify_commit_edits(data, worker)
        for case in data['cases']:
            missing = deepcopy(data)
            del missing['cases'][case]
            with self.subTest(missing=case), self.assertRaisesRegex(ValueError, 'SQLite commit'):
                ntfs.verify_commit_edits(missing, worker)
            for path, invalid in ((('passed',), 1), (('nativeWatchSources',), 0), (('periodicOnlySources',), 1),
                                  (('journalBytes',), 512), (('journalBytes',), 513.0),
                                  (('before', 'file'), 0), (('after', 'file'), 70 if case == 'atomic' else 71),
                                  (('after', 'mtimeNs'), 0), (('after', 'sha256'), '0'*64),
                                  (('received', 0, 0), 200), (('received', 0, 1), 'edit'),
                                  (('expectedId',), 'a'*64), (('afterStop', 0, 1), 'b'*64),
                                  (('scans', 0, 'mappings', 0, 1), 'c'*64),
                                  (('scans', 1, 'mappings', 0, 1), 'd'*64),
                                  (('scans', 0, 'uploaded'), 2), (('scans', 1, 'uploaded'), 1)):
                changed = deepcopy(data)
                item = changed['cases'][case]
                for key in path[:-1]:
                    item = item[key]
                item[path[-1]] = invalid
                with self.subTest(case=case, path=path), self.assertRaisesRegex(ValueError, 'SQLite commit'):
                    ntfs.verify_commit_edits(changed, worker)

    def check_in_place_media_and_replay(self):
        kit = self.root/'kit'
        kit.mkdir()
        for name in ('QueueReference.dll', 'msi-worker.zip', 'runtime.zip'):
            (kit/name).write_bytes(name.encode())
        observer = dict(msiSha256=install.MSI_SHA, assemblySha256=replay.digest(kit/'QueueReference.dll'),
                        sourceSha256=replay.digest(install.QA/'dotnet/OverlapReference.cs'))
        shipping = dict(msiSha256=install.MSI_SHA, installRecordSha256='b'*64,
                        runtimeSha256=replay.digest(kit/'runtime.zip'))
        install.write_json(kit/'queue-observer.json', observer)
        install.write_json(kit/'shipping-worker.json', dict(shipping, msiFiles={},
                           workerArchiveSha256=replay.digest(kit/'msi-worker.zip')))
        receipt = self.root/'checked.json'
        expected = dict(inputsOnly=True, msiInputs=dict(shipping, workerAssemblies={}, observer=observer),
                        portable=dict(revision=self.pin['revision'], zipSha256=self.pin['packageSha256'],
                                      workerSha256=self.hashes[ntfs.WORKER]))
        install.write_json(receipt, expected)
        self.enterContext(patch.multiple(ntfs, MSI_INVENTORY=replay.digest(kit/'shipping-worker.json'),
                                        OBSERVER_INVENTORY=replay.digest(kit/'queue-observer.json')))
        # Keep the real copy and inventory logic. Only the external MSI fixture is synthetic.
        def stage(*args):
            with patch.object(ntfs.subprocess, 'check_output', return_value=json.dumps(expected)):
                return ntfs.stage(*args)

        with patch.object(install.runpy, 'run_path', return_value={'stage': stage}):
            inputs = self.prepare(ntfs.MODE, (kit, receipt))
        self.check_ntfs_result(inputs)
        parent = self.pin['revision'] in (ntfs.PARENT_EDIT, ntfs.CLOSE_EDIT, ntfs.NTFS_EDIT,
                                          ntfs.WAL_EDIT, ntfs.SEPARATION_EDIT, ntfs.HANDOFF_EDIT, ntfs.PUBLICATION_EDIT,
                                          ntfs.RUST_2862, ntfs.RUST_2930)
        overlap = parent or self.pin['revision'] == ntfs.BATCH_EDIT
        owner = overlap or self.pin['revision'] == ntfs.INCOMPLETE_EDIT
        mapping = owner or self.pin['revision'] == ntfs.MAPPING_EDIT
        commit = mapping or self.pin['revision'] == ntfs.COMMIT_EDIT
        queued = commit or self.pin['revision'] == ntfs.QUEUED_EDIT
        for script in ('upload_new_held_edits.py', 'upload_new_stop.py', 'upload_new_final_inventory.py',
                       'worker_flow.py', 'upload_new_commit_edits.py', 'upload_new_mapping_edits.py',
                       'upload_new_incomplete_owner.py', 'upload_batch_interval.py', 'upload_batch_overlap.py'):
            key = 'kit/' + script
            required = {'upload_new_commit_edits.py': commit, 'upload_new_mapping_edits.py': mapping,
                        'upload_new_incomplete_owner.py': owner, 'upload_batch_interval.py': overlap,
                        'upload_batch_overlap.py': overlap}.get(script, queued)
            self.assertEqual(key in inputs['files'], required)
            if required:
                self.assertEqual(inputs['files'][key], replay.digest(install.QA/script))
                incomplete = deepcopy(inputs)
                del incomplete['files'][key]
                with self.assertRaisesRegex(ValueError, 'inventory'):
                    replay.extra_inventory(incomplete, {}, self.pin, self.hashes, (kit, receipt))
            changed = deepcopy(inputs)
            changed['files'][key] = '0'*64
            with self.assertRaisesRegex(ValueError, 'inventory'):
                replay.extra_inventory(changed, {}, self.pin, self.hashes, (kit, receipt))
        if mapping:
            old = deepcopy(inputs)
            old['files']['kit/upload_new_mapping_edits.py'] = '3a4b583ca674d4a32e0050fe96f304331a7fa1d2bdb93f116212a4141aeff052'
            manifest = json.dumps(install.manifest(old, old['files']), indent=2) + '\n'
            old['manifestSha256'] = hashlib.sha256(manifest.encode()).hexdigest()
            if overlap:
                with self.assertRaisesRegex(ValueError, 'inventory'):
                    replay.extra_inventory(old, {}, self.pin, self.hashes, (kit, receipt))
            else:
                replay.extra_inventory(old, {}, self.pin, self.hashes, (kit, receipt))
        archived_parent = '51e66438413222df4508688b3f7dfd4afb7d914b2ac804fda0117d935038cc6c'
        archived_2862 = '1f5fa91dc92fecf443cf202b72023d8e846b1de1d68c23e267ac4998b3aa5727'
        for helper, reject in [('14359d70d8150e165084fd8a021386f624197dfaee1b618a558701d0e6bfbca9', queued),
                               ('2941e02cdf0630baa1fdef917dc8b8a42f74c81a69a3d05fa781ea94c56586e2', commit),
                               ('d59da62004fef1d5a94d7eb2a173e373e9f4909ad33ba3d362537989e67bc372', mapping),
                               ('d9baa3198ec5a3d04fed9fa22e01d37d09c3506da8eb6b2128a132f5b6aa85b9', owner),
                               ('4e667804ffbc32de17aa67f47d7191fe5771b6aa0cf0af9353aedf55e8554896', overlap),
                               ('c137be880e51543ab8a94c023a975f2419c6debb1d0e041143ca359b55f0632d', parent),
                               (archived_parent, True),
                               (archived_2862, True),
                               ('0'*64, True)]:
            old = deepcopy(inputs)
            old['files']['upload_new_in_place.py'] = helper
            manifest = json.dumps(install.manifest(old, old['files']), indent=2) + '\n'
            old['manifestSha256'] = hashlib.sha256(manifest.encode()).hexdigest()
            if helper == archived_parent and self.pin['revision'] == ntfs.PARENT_EDIT:
                # The synthetic ZIP is accepted only when pinned as the exact parent package.
                with patch.object(batch.candidate_pair, 'PARENT_PACKAGE', self.pin['packageSha256']):
                    replay.extra_inventory(old, {}, self.pin, self.hashes, (kit, receipt))
            if helper == archived_2862 and self.pin['revision'] == ntfs.RUST_2862:
                with patch.object(batch.candidate_pair, 'RUST_2862_PACKAGE', self.pin['packageSha256']):
                    replay.extra_inventory(old, {}, self.pin, self.hashes, (kit, receipt))
            if reject:
                with self.assertRaisesRegex(ValueError, 'inventory'):
                    replay.extra_inventory(old, {}, self.pin, self.hashes, (kit, receipt))
            else:
                replay.extra_inventory(old, {}, self.pin, self.hashes, (kit, receipt))
        inputs['files']['kit/candidate.zip'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'inventory'):
            replay.extra_inventory(inputs, {}, self.pin, self.hashes, (kit, receipt))
        (kit/'msi-worker.zip').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'MSI comparison'):
            batch.ntfs_inventory((kit, receipt), self.pin, self.hashes)

    def check_ntfs_result(self, inputs):
        fixture = runpy.run_path(str(install.QA/'shipping-handover/windows/upload_new_ntfs.py'))
        ids = {n: dict(file=i, size=len(body), mtimeNs=fixture['STAMP'])
               for i, (n, body) in enumerate(fixture['BEFORE'].items(), 1)}
        hashes = {n: hashlib.sha256(b).hexdigest() for n, b in fixture['ORIGINALS'].items()}
        uploaded = ['after-events.jpg', 'arrival.jpg', 'after-restart.jpg']
        rows = [[i, n, 'id-'+n, len(fixture['ORIGINALS'][n])] for i, n in enumerate(uploaded)]
        case = dict(baselineIdentities=ids, originalSha256=hashes, repeatedUploads=0, uploaded=uploaded,
                    admitted=uploaded[:-1], editedOriginalAdmitted=False, committedBeforeRestart=rows[:-1],
                    finalRows=rows, beforeClock=[1], finalClock=[2])
        report = dict(inputs['ntfsInputs'], inputsOnly=False, shipping=case, rust=case, sameAdmissions=True,
                      sourceRevision=inputs['revision'], standardUser=True, architecture='AMD64',
                      sha256={k: v for k, v in self.hashes.items() if k.endswith('.exe')})
        desktop = dict(fs='NTFS', label='IFWDesktop', user='ifw-ui', administrator=False, session=1,
                       explorer=1, preparationMediumAbsent=True, logonCleanup=True)
        overlap = self.pin['revision'] in (ntfs.BATCH_EDIT, ntfs.PARENT_EDIT, ntfs.CLOSE_EDIT, ntfs.NTFS_EDIT,
                                           ntfs.WAL_EDIT, ntfs.SEPARATION_EDIT, ntfs.HANDOFF_EDIT, ntfs.PUBLICATION_EDIT,
                                           ntfs.RUST_2862, ntfs.RUST_2930)
        if overlap or self.pin['revision'] in (ntfs.QUEUED_EDIT, ntfs.COMMIT_EDIT, ntfs.MAPPING_EDIT, ntfs.INCOMPLETE_EDIT):
            with self.assertRaisesRegex(ValueError, 'queued uploadNew'):
                install.validate_result(inputs, desktop, report)
            report['heldEdits'] = held_receipt(self.hashes[ntfs.WORKER])
            for case, field, value in [('remapped', 'requests', 4), ('rejected', 'received', ['prev', 'sent']),
                                       ('debounce', 'nativeWatchSources', 0), ('mapped', 'repeatedUploads', 1),
                                       ('committed', 'afterRestart', []), ('interrupted', 'requests', 3)]:
                wrong = deepcopy(report)
                wrong['heldEdits'][case][field] = value
                with self.subTest(case=case), self.assertRaisesRegex(ValueError, 'queued uploadNew'):
                    install.validate_result(inputs, desktop, wrong)
        else:
            with self.assertRaisesRegex(ValueError, 'Unexpected queued'):
                install.validate_result(inputs, desktop, dict(report, heldEdits=held_receipt(self.hashes[ntfs.WORKER])))
        if overlap or self.pin['revision'] in (ntfs.COMMIT_EDIT, ntfs.MAPPING_EDIT, ntfs.INCOMPLETE_EDIT):
            with self.assertRaisesRegex(ValueError, 'SQLite commit'):
                install.validate_result(inputs, desktop, report)
            with self.assertRaisesRegex(ValueError, 'SQLite commit'):
                install.validate_result(inputs, desktop, dict(report, commitEdits=commit_receipt('0'*64)))
            report['commitEdits'] = commit_receipt(self.hashes[ntfs.WORKER])
        else:
            with self.assertRaisesRegex(ValueError, 'Unexpected SQLite commit'):
                install.validate_result(inputs, desktop, dict(report, commitEdits=commit_receipt(self.hashes[ntfs.WORKER])))
        if overlap or self.pin['revision'] in (ntfs.MAPPING_EDIT, ntfs.INCOMPLETE_EDIT):
            with self.assertRaisesRegex(ValueError, 'mapping edits'):
                install.validate_result(inputs, desktop, report)
            with self.assertRaisesRegex(ValueError, 'mapping edits'):
                install.validate_result(inputs, desktop, dict(report, mappingEdits=mapping_receipt('0'*64)))
            report['mappingEdits'] = mapping_receipt(self.hashes[ntfs.WORKER])
            if overlap:
                with self.assertRaisesRegex(ValueError, 'mapping edits'):
                    install.validate_result(inputs, desktop, report)
                scans = report['mappingEdits']['cases']['album']['scans']
                scans[1]['mappings'] = deepcopy(scans[0]['mappings'])
                with self.assertRaisesRegex(ValueError, 'mapping edits'):
                    install.validate_result(inputs, desktop, report)
                cases = report['mappingEdits']['cases']
                cases['owner-first'] = deepcopy(cases['album'])
                for case in ('album', 'owner-first'):
                    changed = deepcopy(report)
                    changed['mappingEdits']['cases'][case]['scans'][1]['assignments'] *= 2
                    with self.assertRaisesRegex(ValueError, 'mapping edits'):
                        install.validate_result(inputs, desktop, changed)
        else:
            with self.assertRaisesRegex(ValueError, 'Unexpected uploadNew mapping'):
                install.validate_result(inputs, desktop, dict(report, mappingEdits=mapping_receipt(self.hashes[ntfs.WORKER])))
        if overlap or self.pin['revision'] == ntfs.INCOMPLETE_EDIT:
            with self.assertRaisesRegex(ValueError, 'incomplete owner'):
                install.validate_result(inputs, desktop, report)
            with self.assertRaisesRegex(ValueError, 'incomplete owner'):
                install.validate_result(inputs, desktop, dict(report, incompleteOwner=incomplete_receipt('0'*64)))
            report['incompleteOwner'] = incomplete_receipt(self.hashes[ntfs.WORKER])
            if overlap:
                with self.assertRaisesRegex(ValueError, 'incomplete owner'):
                    install.validate_result(inputs, desktop, report)
                for case in report['incompleteOwner']['cases'].values():
                    case['scans'][2] = dict(deepcopy(case['scans'][1]), uploaded=0)
        else:
            with self.assertRaisesRegex(ValueError, 'Unexpected incomplete owner'):
                install.validate_result(inputs, desktop, dict(report, incompleteOwner=incomplete_receipt(self.hashes[ntfs.WORKER])))
        if overlap:
            with self.assertRaisesRegex(ValueError, 'overlapping upload batches'):
                install.validate_result(inputs, desktop, report)
            report['overlapBatches'] = overlap_receipt(self.hashes[ntfs.WORKER])
        else:
            with self.assertRaisesRegex(ValueError, 'Unexpected overlapping upload batches'):
                install.validate_result(inputs, desktop, dict(report, overlapBatches={}))
        raw = self.root/'native-ntfs-upload-new-in-place.json'
        install.write_json(raw, report)
        install.write_json(self.root/'result.json', report)
        stats = dict(desktop=desktop, ntfsComparisonAccepted=True, nativeNtfsSha256=replay.digest(raw))
        self.assertEqual(replay.native_result(self.root, inputs, stats, self.pin), replay.digest(raw))
        with self.assertRaisesRegex(ValueError, 'not confirmed'):
            replay.native_result(self.root, inputs, dict(stats, ntfsComparisonAccepted=False), self.pin)
        install.write_json(raw, dict(report, sameAdmissions=False))
        with self.assertRaisesRegex(ValueError, 'COM1'):
            replay.native_result(self.root, inputs, stats, self.pin)
        install.write_json(self.root/'result.json', replay.read(raw))
        with self.assertRaisesRegex(ValueError, 'admitted different files'):
            replay.native_result(self.root, inputs, dict(stats, nativeNtfsSha256=replay.digest(raw)), self.pin)
