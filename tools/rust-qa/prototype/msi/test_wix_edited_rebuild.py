"""Inert checks for standalone edited sources. No compiler or downloaded files."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import wix_edited_rebuild as trial


class EditedRebuild(unittest.TestCase):
    def test_refuse_different_input_before_staging(self):
        with TemporaryDirectory() as temp, patch.object(trial.net, 'prepare') as prepare:
            path = Path(temp) / 'unknown'
            path.write_bytes(b'other selection')
            output = path.with_name('result')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                trial.prepare(path, output)
            self.assertFalse(output.exists())
            prepare.assert_not_called()

    def setUp(self):
        self.texts = {f'{i}.cs': b'cs' for i in range(708)}
        self.cpp = {f'{i}.h': b'cpp' for i in range(143)}
        self.info = dict(changes={}, managedChanges={}, sourceRevision='commit', bindingsSource={}, changeDate='today', change='edits')
        self.base = {f'{i}.cs': b'cs' for i in range(853)}
        self.base['build.py'] = b'example'
        self.bundle = self.enterContext(patch.object(trial.stage, 'bundle', side_effect=lambda *args: self.base.copy()))
        self.enterContext(patch.object(trial.bindings, 'MIT', trial.sha(b'notice')))
        self.enterContext(patch.object(trial, 'MANAGED', trial.sha(trial.stage.manifest(self.texts))))
        self.enterContext(patch.object(trial, 'NATIVE', trial.sha(trial.stage.manifest(self.cpp))))

    def assemble(self, notice=b'notice'):
        return trial.combine(self.texts, self.cpp, notice, self.info, {})

    def test_source_pins_and_notice_are_independent(self):
        for inputs, key, error in ((self.texts, '1.cs', 'managed'), (self.cpp, '0.h', 'native')):
            with patch.dict(inputs, {key: b'x'}), self.assertRaisesRegex(ValueError, error):
                self.assemble()
        with self.assertRaisesRegex(ValueError, 'notice'):
            self.assemble(b'other notice')
        self.bundle.assert_not_called()

    def test_change_record_and_builder_belong_to_final_manifest(self):
        with patch.object(trial.stage, 'manifest', wraps=trial.stage.manifest) as manifest:
            with self.assertRaisesRegex(ValueError, 'manifest'):
                self.assemble()
            baseline = manifest.call_args.args[0]
        self.assertEqual(baseline[trial.bindings.NOTICE], b'notice')
        self.assertIn(b'"independentRecipient": false', baseline['changes.json'])
        with patch.object(trial, 'MANIFEST', trial.sha(trial.stage.manifest(baseline))):
            self.assertEqual(self.assemble(), baseline)
            for target, change in ((self.info, {'change': 'other'}), (self.base, {'build.py': b'x'})):
                with patch.dict(target, change), self.assertRaisesRegex(ValueError, 'manifest'):
                    self.assemble()
