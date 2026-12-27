"""Replay the private device trial with synthetic receipts and a dummy compiler artifact."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import clock_notifications as candidate
import candidate_pair as pins
import device_recovery as trial
import install
import snapshot_batch


def frame(handle, before, after):
    return dict(pid=42, hwnd=handle, session=2, role='ControlType.Edit', name='Immich API URL',
                owned=True, focusedBefore=True, focusedAfter=True, before=before, after=after,
                pixels=241, columns=78, rows=12, beforeSha256='d'*64, afterSha256='e'*64)


def example():
    files = {'app/'+k: v for k, v in candidate.PAIR.items()}
    files.update({trial.DIAGNOSTIC: 'a'*64, trial.RECEIPT: 'b'*64})
    inputs = dict(trial=trial.MODE, revision=candidate.REVISION, packageSha256=candidate.PACKAGE, files=files)
    desktop = dict(session=2, explorer=11, fs='NTFS', label='IFWDesktop', user='ifw-ui',
                   administrator=False, preparationMediumAbsent=True, logonCleanup=True)
    cases = {}
    for mode in trial.CASES:
        row = dict(editorSha256=files[trial.DIAGNOSTIC], workerSha256=candidate.PAIR[trial.WORKER],
                   exit=0, pid=42, unchanged=True, before=frame(5, trial.FIRST, trial.SECOND),
                   after=frame(5, trial.SECOND, trial.FIRST))
        if mode == 'ordinary':
            row.update(editorSha256=candidate.PAIR[trial.GUI], trace=[])
        elif mode == 'retry':
            row['trace'] = ['mode retry', 'request 1 reject', 'cpu-retry', 'request 2 normal', 'attach 1 WARP']
        elif mode == 'limit':
            row.update(exit=1, trace=['mode limit', 'request 1 reject', 'cpu-retry', 'request 2 reject', 'unavailable'])
            del row['before'], row['after']
        else:
            row['trace'] = ['mode '+mode, 'request 1 normal', 'attach 1 WARP', 'remove '+mode, 'removed 0x887A0005',
                            'callback Unknown', 'request 2 normal', 'attach 2 WARP']
            row['after']['hwnd'] = 7
            if mode == 'hidden':
                row.update(hiddenUntilOpen=True, peerExit=0)
        cases[mode] = row
    report = dict(standardUser=True, architecture='AMD64', session=2, sourceRevision=candidate.REVISION,
                  sha256=candidate.PAIR, packageSha256=candidate.PACKAGE, compilerSha256='b'*64,
                  profilesRemoved=True, cases=cases, errors={})
    return inputs, desktop, report


class DeviceRecovery(unittest.TestCase):
    def test_only_the_diagnostic_may_inject_a_failure(self):
        inputs, desktop, report = example()
        install.validate_result(inputs, desktop, report)
        for key in ('ordinary', 'retry', 'limit', 'visible', 'hidden'):
            with self.subTest(key=key):
                bad = deepcopy(report)
                bad['cases'][key]['editorSha256'] = 'f'*64
                with self.assertRaises(ValueError):
                    install.validate_result(inputs, desktop, bad)
                bad = deepcopy(report)
                del bad['cases'][key]
                with self.assertRaises(ValueError):
                    install.validate_result(inputs, desktop, bad)

    def test_no_retry_loop_or_inferred_loss(self):
        inputs, desktop, report = example()
        for mode, index, line in [('retry', 1, 'request 1 normal'), ('retry', 2, 'attach 1 WARP'),
                                  ('visible', 4, 'removed 0x00000000'), ('hidden', 3, 'remove visible'),
                                  ('visible', 5, 'callback Destroyed'), ('hidden', 6, 'request 3 normal'),
                                  ('limit', 4, 'attach 1 WARP')]:
            bad = deepcopy(report)
            bad['cases'][mode]['trace'][index] = line
            with self.subTest(line=line), self.assertRaises(ValueError):
                install.validate_result(inputs, desktop, bad)

    def test_same_process_draft_pixels_and_cleanup_required(self):
        inputs, desktop, report = example()
        for path, key, value in [((), 'profilesRemoved', False), ((), 'compilerSha256', 'f'*64),
                                 (('cases', 'limit'), 'exit', 0), (('cases', 'retry'), 'unchanged', False),
                                 (('cases', 'hidden'), 'hiddenUntilOpen', False), (('cases', 'hidden'), 'peerExit', 1),
                                 (('cases', 'visible', 'after'), 'focusedBefore', False),
                                 (('cases', 'visible', 'after'), 'before', ''),
                                 (('cases', 'visible', 'after'), 'beforeSha256', 'e'*64),
                                 (('cases', 'visible', 'after'), 'pid', 99),
                                 (('cases', 'hidden', 'after'), 'hwnd', 5)]:
            bad = deepcopy(report)
            at = bad
            for part in path:
                at = at[part]
            at[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                install.validate_result(inputs, desktop, bad)

    def test_local_diagnostic_follows_the_original_editor_and_builder(self):
        revision = pins.RUST_2930
        self.assertEqual(snapshot_batch.DEVICE_COMPILERS[revision], trial.RUST_2930_RECEIPT)
        self.assertNotEqual(trial.RUST_2930_RECEIPT, trial.RUST_2862_RECEIPT)
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            image = root/trial.GUI
            image.write_bytes(b'local diagnostic')
            qa = trial.HERE.parents[1]/'windows-device-recovery'
            record = dict(fixture='windows-device-recovery-gnullvm-local-v1', revision=revision,
                          observerRevision=revision, target='x86_64-pc-windows-gnullvm',
                          lockSha256='a64064e5eab61ad723b6e8c3cbca368b66778bf16bd898b1179a0e039030398f',
                          registryReceiptSha256='adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7',
                          qaSha256={n: trial.digest(qa/n) for n in ('build.py', 'device_qa.rs', 'filtered.py')},
                          executableSha256=trial.digest(image), gnullvm={'replaySha256': trial.digest(image)},
                          originalEditorSha256=pins.RUST_2930_PAIR[trial.GUI],
                          originalCompilerSha256=trial.RUST_2930_COMPILER,
                          localBuilderSha256=trial.RUST_2930_BUILDER)
            receipt = root/'compiler.json'
            for key, value in [(None, None), ('localBuilderSha256', trial.RUST_2862_BUILDER),
                               ('originalCompilerSha256', trial.RUST_2862_COMPILER),
                               ('originalEditorSha256', pins.RUST_2862_PAIR[trial.GUI])]:
                receipt.write_text(json.dumps({**record, **({key: value} if key else {})}))
                checksum = trial.digest(receipt)
                with self.subTest(field=key), mock.patch.object(trial, 'RUST_2930_RECEIPT', checksum), \
                        mock.patch.dict(os.environ, IFW_QA_DEVICE_INPUT=name, IFW_QA_DEVICE_COMPILER_SHA256=checksum):
                    if key is None:
                        self.assertEqual(trial.diagnostic(revision), (receipt, image, record))
                        with self.assertRaisesRegex(ValueError, 'filtered diagnostic receipt'):
                            trial.diagnostic(pins.RUST_2862)
                    else:
                        with self.assertRaises(ValueError):
                            trial.diagnostic(revision)

    def test_separate_compiler_and_payload_pins(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            image = folder/trial.GUI
            image.write_bytes(b'dummy diagnostic')
            qa = trial.HERE.parents[1]/'windows-device-recovery'
            receipt = folder/'compiler.json'
            receipt.write_text(json.dumps(dict(fixture='windows-device-recovery-v1', revision=candidate.REVISION,
                lockSha256=trial.LOCK, registryReceiptSha256=trial.REGISTRY,
                target='x86_64-pc-windows-msvc', observerRevision='0cc5ec4dd63d1ddb0f2d3f93075d678e0f9bd41a', executableSha256=trial.digest(image),
                qaSha256={'build.py': '8d5f523e74f1aa5e13eda748292fedb287bff09a4b68af2ae16595ed4d20ff57',
                          'device_qa.rs': trial.digest(qa/'device_qa.rs')})))
            job = folder/'job'
            job.mkdir()
            with mock.patch.dict(os.environ, IFW_QA_DEVICE_INPUT=name, IFW_QA_DEVICE_COMPILER_SHA256=trial.digest(receipt)):
                files = install.observer_files(job, trial.MODE, folder)
                self.assertEqual(files, {p.name: trial.digest(p) for p in job.iterdir()})
                self.assertEqual(files[trial.DIAGNOSTIC], trial.digest(image))
                self.assertNotIn(trial.GUI, files)
                image.write_bytes(b'different')
                with self.assertRaisesRegex(ValueError, 'compiler receipt'):
                    trial.stage(job)
                receipt.write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError, 'diagnostic input'):
                    trial.stage(job)


if __name__ == '__main__':
    unittest.main()
