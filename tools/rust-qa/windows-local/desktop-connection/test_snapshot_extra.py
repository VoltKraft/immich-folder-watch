"""Offline child setup and replay using synthetic standard-console records."""
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

import candidate_pair as current
import clock_notifications as previous
import device_recovery as device
import install
import snapshot_batch as batch
import test_album_names
import test_clock_notifications
import test_device_recovery
import verify_snapshot_batch as replay


PIN = dict(revision=current.REVISION, packageSha256=current.PACKAGE)
HASHES = {**current.PAIR, 'REVISION.txt': '9'*64}


class SnapshotExtra(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.args = SimpleNamespace(controls=self.root, package=self.root/'candidate.zip',
                                    receipt=self.root/'receipt.json')
        self.args.receipt.write_text(json.dumps(dict(PIN, entries=HASHES)))

    def test_only_exact_package_pairs(self):
        self.assertEqual(set(batch.DEVICE_COMPILERS),
                         {current.PREVIOUS, current.DISCONNECT, current.SESSION_MONITOR, current.DIRECTORY_RECHECK,
                          current.STOP_CONTROL, current.STOP_FIX, current.REVISION, current.LOCAL_RECOVERY,
                          current.QUEUED_EDIT, current.COMMIT_EDIT, current.MAPPING_EDIT, current.INCOMPLETE_EDIT,
                          current.BATCH_EDIT, current.PARENT_EDIT, current.CLOSE_EDIT, current.NTFS_EDIT,
                          current.WAL_EDIT, current.SEPARATION_EDIT, current.HANDOFF_EDIT, current.PUBLICATION_EDIT,
                          current.RUST_2862})
        for trial in batch.EXTRA_OBSERVERS:
            observer = install.product_observer(trial)
            check = observer['check_package']
            for revision, (package, pair) in current.PACKAGES.items():
                check(revision, package, pair)
                for other, (archive, _) in current.PACKAGES.items():
                    if other != revision:
                        with self.subTest(trial=trial, revision=revision, mixed=other), self.assertRaises(ValueError):
                            check(revision, archive, pair)
            for name in current.PAIR:
                with self.subTest(trial=trial, name=name), self.assertRaises(ValueError):
                    check(current.REVISION, current.PACKAGE, {**current.PAIR, name: previous.PAIR[name]})
            with self.assertRaises(ValueError):
                check(previous.REVISION, current.PACKAGE, current.PAIR)
            self.assertNotIn('seed.iso', ' '.join(install.optical_drives(None, trial)))

    def test_excluded_worker_cannot_supply_a_current_observation(self):
        stale = {**current.PAIR, device.WORKER: current.STOP_CONTROL_PAIR[device.WORKER]}
        for trial in batch.STANDARD_OBSERVERS:
            check = install.product_observer(trial)['check_package']
            with self.subTest(trial=trial), self.assertRaises(ValueError):
                check(current.REVISION, current.PACKAGE, stale)

    def test_clock_control_archive_and_replay(self):
        observer = install.product_observer(previous.MODE)
        control = observer['CONTROL']
        archive = batch.options(previous.MODE, self.root)['clock_control']
        archive.parent.mkdir(parents=True)
        worker = b'private archived worker'
        with zipfile.ZipFile(archive, 'w') as z:
            z.writestr(replay.PREFIX + previous.WORKER, worker)
            z.writestr(replay.PREFIX + 'REVISION.txt', control['revision'])
        with patch.dict(control, packageSha256=replay.digest(archive), workerSha256=sha256(worker).hexdigest()), \
                patch.object(install, 'product_observer', return_value=observer), \
                patch.object(batch, 'package_pin', return_value=PIN):
            batch.check_offline(self.args, [previous.MODE])
            inputs = self.inventory(previous.MODE, observer['stage'], archive)
            inputs['clockControl'] = control.copy()
            self.assertEqual(replay.control(inputs, self.root, PIN), control['revision'])
            self.verify_inventory(inputs)
            inputs['clockControl']['workerSha256'] = current.PAIR[previous.WORKER]
            with self.assertRaisesRegex(ValueError, 'clock control'):
                replay.control(inputs, self.root, PIN)
            inputs['clockControl'] = control.copy()
            archive.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'archive'):
                batch.check_offline(self.args, [previous.MODE])
            with self.assertRaisesRegex(ValueError, 'archive'):
                self.verify_inventory(inputs)

    def inventory(self, trial, stage, *args):
        job = self.root/'job'
        job.mkdir()
        files = {'app/'+key: value for key, value in HASHES.items()}
        files.update(stage(job, *args))
        return dict(PIN, files=files, trial=trial)

    def verify_inventory(self, inputs):
        raw = json.dumps(install.manifest(inputs, inputs['files']), indent=2) + '\n'
        inputs['manifestSha256'] = sha256(raw.encode()).hexdigest()
        replay.extra_inventory(inputs, {}, PIN, HASHES, None, self.root)

    def test_no_diagnostic_or_control_in_album_trial(self):
        observer = install.product_observer('album-names')
        inputs = self.inventory('album-names', observer['stage'])
        self.verify_inventory(inputs)
        inputs['files'][device.DIAGNOSTIC] = 'a'*64
        with self.assertRaisesRegex(ValueError, 'staged observer'):
            self.verify_inventory(inputs)
        with self.assertRaisesRegex(ValueError, 'comparison input'):
            replay.control(dict(inputs, clockControl=previous.CONTROL), self.root, PIN)

    def test_unqualified_package_cannot_use_an_older_device_fixture(self):
        revision = current.TEXT
        self.assertNotIn(revision, batch.DEVICE_COMPILERS)
        with self.assertRaisesRegex(ValueError, 'No matching device recovery compiler'):
            device.diagnostic(revision)
        with self.assertRaisesRegex(ValueError, 'No matching device recovery compiler'):
            replay.extra_inventory(dict(trial=device.MODE), {}, dict(revision=revision), HASHES, None, self.root)

    def test_filtered_diagnostic_requires_verified_recipe_and_original_editor(self):
        revision = device.FILTERED_REVISION
        self.assertEqual(batch.DEVICE_COMPILERS[revision], device.FILTERED_RECEIPT)
        receipt, image = self.root/'compiler.json', self.root/device.GUI
        image.write_bytes(b'isolated cross build')
        fixture = device.HERE.parents[1]/'windows-device-recovery'
        qa = {name: device.digest(fixture/name) for name in ('build.py', 'device_qa.rs', 'filtered.py')}
        facts = dict(fixture='windows-device-recovery-gnullvm-v1', revision=revision, observerRevision=revision,
                     target='x86_64-pc-windows-gnullvm', qaSha256=qa, executableSha256=device.digest(image),
                     originalEditorSha256=current.PACKAGES[revision][1][device.GUI],
                     gnullvm=dict(replaySha256=device.digest(image)),
                     lockSha256='a64064e5eab61ad723b6e8c3cbca368b66778bf16bd898b1179a0e039030398f',
                     registryReceiptSha256='5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02')

        def select(**changes):
            receipt.write_text(json.dumps(dict(facts, **changes)))
            return patch.dict(os.environ, IFW_QA_DEVICE_INPUT=str(self.root),
                              IFW_QA_DEVICE_COMPILER_SHA256=device.digest(receipt))

        with select(), self.assertRaisesRegex(ValueError, 'filtered diagnostic receipt'):
            device.diagnostic(revision)
        with select(), patch.object(device, 'FILTERED_RECEIPT', device.digest(receipt)):
            self.assertEqual(device.diagnostic(revision), (receipt, image, facts))
        for change in (dict(target='x86_64-pc-windows-msvc'), dict(lockSha256=device.LOCK),
                       dict(registryReceiptSha256='adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7'),
                       dict(qaSha256={}), dict(originalEditorSha256=current.TEXT_PAIR[device.GUI]),
                       dict(gnullvm=dict(replaySha256='a'*64))):
            with self.subTest(change=change), select(**change), \
                    patch.object(device, 'FILTERED_RECEIPT', device.digest(receipt)), self.assertRaises(ValueError):
                device.diagnostic(revision)

    def test_local_diagnostic_cannot_use_the_hosted_receipt_or_another_builder(self):
        for revision, prefix in ((current.RUST_2862, 'RUST_2862'),
                                 (current.LOCAL_RECOVERY, 'LOCAL'), (current.QUEUED_EDIT, 'EDIT'),
                                 (current.COMMIT_EDIT, 'COMMIT'), (current.MAPPING_EDIT, 'MAPPING'),
                                 (current.INCOMPLETE_EDIT, 'INCOMPLETE'), (current.BATCH_EDIT, 'BATCH'),
                                 (current.PARENT_EDIT, 'PARENT'), (current.CLOSE_EDIT, 'CLOSE'),
                                 (current.NTFS_EDIT, 'NTFS'), (current.WAL_EDIT, 'WAL'),
                                 (current.SEPARATION_EDIT, 'SEPARATION'), (current.HANDOFF_EDIT, 'HANDOFF'), (current.PUBLICATION_EDIT, 'PUBLICATION')):
            with self.subTest(revision=revision):
                self.check_local_diagnostic(revision, prefix)

    def check_local_diagnostic(self, revision, prefix):
        pin = prefix + '_RECEIPT'
        self.assertEqual(batch.DEVICE_COMPILERS[revision], getattr(device, pin))
        receipt, image = self.root/'compiler.json', self.root/device.GUI
        image.write_bytes(b'local diagnostic')
        fixture = device.HERE.parents[1]/'windows-device-recovery'
        qa = {name: device.digest(fixture/name) for name in ('build.py', 'device_qa.rs', 'filtered.py')}
        facts = dict(fixture='windows-device-recovery-gnullvm-local-v1', revision=revision, observerRevision=revision,
                     target='x86_64-pc-windows-gnullvm', qaSha256=qa, executableSha256=device.digest(image),
                     originalEditorSha256=current.PACKAGES[revision][1][device.GUI], gnullvm=dict(replaySha256=device.digest(image)),
                     originalCompilerSha256=getattr(device, prefix + '_COMPILER'),
                     localBuilderSha256=getattr(device, prefix + '_BUILDER'),
                     lockSha256='a64064e5eab61ad723b6e8c3cbca368b66778bf16bd898b1179a0e039030398f',
                     registryReceiptSha256='adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7')

        def select(**changes):
            receipt.write_text(json.dumps(dict(facts, **changes)))
            return patch.dict(os.environ, IFW_QA_DEVICE_INPUT=str(self.root),
                              IFW_QA_DEVICE_COMPILER_SHA256=device.digest(receipt))

        with select(), self.assertRaisesRegex(ValueError, 'filtered diagnostic receipt'):
            device.diagnostic(revision)
        with select(), patch.object(device, pin, device.digest(receipt)):
            self.assertEqual(device.diagnostic(revision), (receipt, image, facts))
        for change in (dict(localBuilderSha256='0'*64), dict(originalCompilerSha256='1'*64),
                       dict(fixture='windows-device-recovery-gnullvm-v1'), dict(observerRevision=current.REVISION),
                       dict(originalEditorSha256=current.PAIR[device.GUI]), dict(gnullvm=dict(replaySha256='2'*64))):
            with self.subTest(change=change), select(**change), \
                    patch.object(device, pin, device.digest(receipt)), self.assertRaises(ValueError):
                device.diagnostic(revision)

    def test_diagnostic_must_match_the_selected_observer_and_remain_available(self):
        self.enterContext(patch.dict(PIN, revision=current.STOP_FIX, packageSha256=current.STOP_FIX_PACKAGE))
        self.enterContext(patch.dict(HASHES, current.STOP_FIX_PAIR))
        self.args.receipt.write_text(json.dumps(dict(PIN, entries=HASHES)))
        receipt, image = self.root/'compiler.json', self.root/device.GUI
        image.write_bytes(b'isolated QA image')
        qa = device.HERE.parents[1]/'windows-device-recovery'
        facts = dict(fixture='windows-device-recovery-v1', revision=current.STOP_FIX,
                     target='x86_64-pc-windows-msvc', observerRevision='2507487f1b9b52620a4eb63839a48be9ee4b0c46',
                     executableSha256=device.digest(image), lockSha256=device.LOCK,
                     registryReceiptSha256=device.REGISTRY, qaSha256={
                         n: sha256((qa/n).read_text('utf-8').encode()).hexdigest() for n in ('build.py', 'device_qa.rs')})
        receipt.write_text(json.dumps(facts))
        with patch.dict(os.environ, IFW_QA_DEVICE_INPUT=str(self.root), IFW_QA_DEVICE_COMPILER_SHA256=device.digest(receipt)), \
                patch.object(batch, 'package_pin', return_value=PIN), \
                patch.dict(batch.DEVICE_COMPILERS, {current.STOP_FIX: device.digest(receipt)}):
            batch.check_offline(self.args, [device.MODE])
            inputs = self.inventory(device.MODE, device.stage, current.STOP_FIX)
            self.verify_inventory(inputs)
            with patch.dict(batch.DEVICE_COMPILERS, {current.STOP_FIX: 'a'*64}):
                with self.assertRaisesRegex(ValueError, 'Different device recovery build'):
                    batch.check_offline(self.args, [device.MODE])
                with self.assertRaisesRegex(ValueError, 'Different device recovery build'):
                    self.verify_inventory(inputs)
            with self.assertRaisesRegex(ValueError, 'compiler receipt'):
                device.diagnostic(previous.REVISION)
            receipt.write_text(json.dumps(dict(facts, observerRevision='c'*40)))
            with patch.dict(os.environ, IFW_QA_DEVICE_COMPILER_SHA256=device.digest(receipt)), \
                    self.assertRaisesRegex(ValueError, 'compiler receipt'):
                batch.check_offline(self.args, [device.MODE])
            receipt.write_text(json.dumps(facts))
            image.unlink()
            with self.assertRaisesRegex(ValueError, 'diagnostic input'):
                batch.check_offline(self.args, [device.MODE])
            with self.assertRaisesRegex(ValueError, 'diagnostic input'):
                self.verify_inventory(inputs)

    def test_new_native_receipts_refuse_the_prior_package(self):
        replacements = {previous.REVISION: current.REVISION, previous.PACKAGE: current.PACKAGE,
                        **{previous.PAIR[k]: v for k, v in current.PAIR.items()}}
        for make in (test_clock_notifications.sample, test_album_names.sample, test_device_recovery.example):
            original = make()
            install.validate_result(*original)
            data = json.dumps(original)
            for old, new in replacements.items():
                data = data.replace(old, new)
            inputs, desktop, result = json.loads(data)
            child = dict(productObserverAccepted=True, desktop=desktop)
            for attempt in (result, original[2]):
                for name in ('native-com1-result.json', 'result.json'):
                    (self.root/name).write_text(json.dumps(attempt))
                child['nativeDesktopSha256'] = replay.digest(self.root/'native-com1-result.json')
                with self.subTest(trial=inputs['trial'], revision=attempt['sourceRevision']):
                    if attempt is result:
                        replay.native_result(self.root, inputs, child, PIN)
                    else:
                        with self.assertRaises(ValueError):
                            replay.native_result(self.root, inputs, child, PIN)


if __name__ == '__main__':
    unittest.main()
