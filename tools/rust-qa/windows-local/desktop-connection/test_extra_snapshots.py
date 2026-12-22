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
        queued = self.pin['revision'] == ntfs.QUEUED_EDIT
        for script in ('upload_new_held_edits.py', 'upload_new_stop.py', 'upload_new_final_inventory.py', 'worker_flow.py'):
            key = 'kit/' + script
            self.assertEqual(key in inputs['files'], queued)
            if queued:
                self.assertEqual(inputs['files'][key], replay.digest(install.QA/script))
                incomplete = deepcopy(inputs)
                del incomplete['files'][key]
                with self.assertRaisesRegex(ValueError, 'inventory'):
                    replay.extra_inventory(incomplete, {}, self.pin, self.hashes, (kit, receipt))
        old = deepcopy(inputs)
        old['files']['upload_new_in_place.py'] = '14359d70d8150e165084fd8a021386f624197dfaee1b618a558701d0e6bfbca9'
        manifest = json.dumps(install.manifest(old, old['files']), indent=2) + '\n'
        old['manifestSha256'] = hashlib.sha256(manifest.encode()).hexdigest()
        if queued:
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
        if self.pin['revision'] == ntfs.QUEUED_EDIT:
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
