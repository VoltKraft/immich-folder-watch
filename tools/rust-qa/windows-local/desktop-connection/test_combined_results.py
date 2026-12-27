"""Verify optional guest observations without starting a desktop or guest."""
import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import install


class CombinedResults(unittest.TestCase):
    def setUp(self):
        pair = {n: str(i)*64 for i, n in enumerate(install.PACKAGE_FILES) if n.endswith('.exe')}
        self.inputs = dict(trial='three-folders', revision='a'*40, packageSha256='b'*64,
                           portableUpdate={}, consumerSha256='c'*64, files={'app/'+n: h for n, h in pair.items()})
        self.desktop = dict(session=2, explorer=11, sid='qa', fs='NTFS', label='IFWDesktop', user='ifw-ui',
                            administrator=False, preparationMediumAbsent=True, logonCleanup=True)
        common = dict(sha256=pair, sourceRevision=self.inputs['revision'], packageSha256=self.inputs['packageSha256'],
                      standardUser=True, architecture='AMD64')
        self.notebook = dict(common, ui=dict(explorerPid=11), permissions=dict(private=dict(user='qa')))
        phases = ('initial', 'stopped', 'paused', 'resumed', 'live', 'restart')
        self.result = dict(common, sessions=[{}]*4, observations=dict.fromkeys(phases),
                           restartInventoryReads=1, observedPauseSeconds=3,
                           jobNotebook=dict(passed=True, report=self.notebook))
        # Isolate the supervisor's checks from the portable, three-folder and consumer UI verifiers.
        self.modules = self.enterContext(patch.object(install.runpy, 'run_path',
                                                     return_value=dict(verify_processes=Mock(), verify=Mock())))

    def test_notebook_requires_an_explicit_pass_and_original_desktop(self):
        for value in (None, {}, dict(passed=False), dict(passed=1, report=self.notebook),
                      dict(passed='false', report=self.notebook), dict(passed=True),
                      dict(passed=True, report=dict(self.notebook, ui=dict(explorerPid=15))),
                      dict(passed=True, report=dict(self.notebook, sha256={}))):
            with self.subTest(value=value), self.assertRaises(install.NotebookFailure):
                install.validate_result(self.inputs, self.desktop, dict(self.result, jobNotebook=value))
        stats = dict(desktop=self.desktop)
        install.record_desktop_result(self.inputs, stats, self.result)
        self.assertIs(stats['jobNotebookAccepted'], True)
        self.assertEqual(self.modules.return_value['verify'].call_args.args[1]['trial'], 'desktop-consumer')
        install.require_combined_checks(self.inputs, stats)

    def test_failed_notebook_keeps_the_receipt_and_fails_after_shutdown(self):
        stats = dict(desktop=self.desktop)
        failure = dict(self.result, jobNotebook=dict(passed=False, error='hidden job failed'))
        raw = json.dumps(failure, indent=2).encode()
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            install.save_result(root, self.inputs, stats, base64.b64encode(raw))
            self.assertEqual((root/'native-com1-result.json').read_bytes(), raw)
            self.assertTrue(stats['uiResultAccepted'])
            self.assertIs(stats['jobNotebookAccepted'], False)
            install.record_desktop_result(self.inputs, stats, self.result)
            with self.assertRaisesRegex(RuntimeError, 'Job Notebook'):
                install.require_combined_checks(self.inputs, stats)

    def test_only_requested_observations_gate_completion(self):
        service = dict(trial='prototype-msi', checkUploadNewReplacement=True)
        for inputs, field in ((self.inputs, 'jobNotebookAccepted'), (service, 'uploadNewReplacementAccepted')):
            for stats in ({}, {field: False}, {field: 1}, {field: 'true'}):
                with self.subTest(field=field, stats=stats), self.assertRaises(RuntimeError):
                    install.require_combined_checks(inputs, stats)
            install.require_combined_checks(inputs, {field: True})
        del self.inputs['consumerSha256'], self.result['jobNotebook']
        stats = dict(desktop=self.desktop)
        install.record_desktop_result(self.inputs, stats, self.result)
        self.assertNotIn('jobNotebookAccepted', stats)
        install.require_combined_checks(self.inputs, stats)
        install.require_combined_checks(dict(trial='prototype-msi'), {})
        install.require_combined_checks(dict(trial='desktop-consumer', consumerSha256='c'*64), {})

    def test_failed_primary_result_remains_fatal(self):
        with self.assertRaisesRegex(RuntimeError, 'three-folder session'):
            install.record_desktop_result(self.inputs, dict(desktop=self.desktop),
                                          dict(self.result, restartInventoryReads=0))

    def test_checkpoint_return_is_required_only_when_requested(self):
        inputs = dict(trial='guided-return')
        install.require_combined_checks(inputs, {})
        inputs['checkpointReturn'] = {}
        for value in (None, False, 1, 'true'):
            with self.subTest(value=value), self.assertRaisesRegex(RuntimeError, 'WPF checkpoint'):
                install.require_combined_checks(inputs, dict(checkpointReturnAccepted=value))

    @patch.object(install, 'validate_result')
    def test_checkpoint_return_preserves_the_native_report_before_shutdown(self, validate):
        inputs = dict(trial='guided-return', checkpointReturn={})
        report = dict(msi={'reinstall': {}}, checkpointReturn={})
        raw = json.dumps(report, indent=2).encode()
        verify = self.modules.return_value['verify']
        verify.return_value = dict(evidenceSha256='f'*64)
        for failure in (None, ValueError('failed second return')):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as name:
                root = Path(name)
                stats = dict(desktop=self.desktop, shippingReceipts=report['msi'])
                verify.side_effect = failure
                install.save_result(root, inputs, stats, base64.b64encode(raw))
                validate.assert_called_with(inputs, self.desktop, report)
                verify.assert_called_with(inputs, self.desktop, report)
                self.assertEqual((root/'native-com1-result.json').read_bytes(), raw)
                self.assertEqual(json.loads((root/'result.json').read_bytes()), report)
                self.assertIs(stats['checkpointReturnAccepted'], failure is None)
                self.assertIs(stats['uiResultAccepted'], failure is None)
                if failure is None:
                    self.assertEqual(stats['checkpointReturn'], verify.return_value)
                    install.require_combined_checks(inputs, stats)
                else:
                    with self.assertRaisesRegex(RuntimeError, 'failed second return'):
                        install.require_combined_checks(inputs, stats)


if __name__ == '__main__':
    unittest.main()
