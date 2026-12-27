"""Private source selection controls. Never invoke a compiler or executable."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import wix_edited_cli as trial


class EditedDirect(unittest.TestCase):
    def test_restore_historical_selection_and_native_pins_on_error(self):
        with self.assertRaisesRegex(RuntimeError, 'compiler'):
            with trial.identities():
                self.assertEqual(trial.native.REPORT, trial.REPORT)
                self.assertEqual(trial.cli.SELECTION, trial.EDITED)
                raise RuntimeError('compiler')
        self.assertEqual(trial.native.REPORT, trial.ORIGINAL_REPORT)
        self.assertEqual(trial.cli.SELECTION, trial.BASE)
        with patch.object(trial.cli, 'SELECTION', trial.EDITED), self.assertRaises(ValueError):
            with trial.identities():
                self.fail('accepted different baseline')

    def test_reject_other_profiles_and_missing_credits(self):
        files = {'src/wix/wix/' + str(i) + '.cs': b'example' for i in range(859)}
        files.update({trial.bindings.NOTICE: b'mit', 'notices/SimpleJson.txt': b'json'})
        with (patch.object(trial.bindings, 'MIT', trial.sha(b'mit')),
              patch.object(trial.producer.selected, 'NOTICE', trial.sha(b'json')),
              patch.object(trial.cli, 'native_files', return_value=range(142))):
            trial.check_scope(files)
            for name in (trial.bindings.NOTICE, 'notices/SimpleJson.txt'):
                with self.assertRaises(ValueError):
                    trial.check_scope(files | {name: b'wrong'})
            del files['src/wix/wix/0.cs']
            for name in (trial.cli.source.ERRORS + '.txt', trial.cli.source.ICON, 'sdk.json'):
                with self.subTest(path=name), self.assertRaises(ValueError):
                    trial.check_scope(files | {name: b'other'})

    def test_changed_input_refused_before_any_build(self):
        with TemporaryDirectory() as temp, patch.object(trial.native, 'build') as build:
            path = Path(temp) / 'unknown.zip'
            path.write_bytes(b'unknown')
            with self.assertRaisesRegex(ValueError, 'archive SHA'):
                trial.prepare(path, path, path)
            if trial.sys.platform == 'linux':
                with self.assertRaisesRegex(ValueError, 'archive SHA'):
                    trial.compare(path, None, None, None, None)
            build.assert_not_called()
