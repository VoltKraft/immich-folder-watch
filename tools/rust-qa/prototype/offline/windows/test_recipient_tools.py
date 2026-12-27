"""Portable controls for the disconnected alternative tool build."""
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import recipient_tools as trial


class ToolTrial(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name).resolve()
        self.image = self.root / 'target' / trial.TARGET / 'debug' / 'deps' / 'sample.exe'
        self.image.parent.mkdir(parents=True)
        self.image.write_bytes(b'original')
        self.source = self.root / 'source.rs'
        self.source.write_text('usage: example', encoding='utf-8')
        self.enterContext(redirect_stdout(io.StringIO()))

    def record(self, path=None, test=True):
        return json.dumps(dict(reason='compiler-artifact', executable=str(path or self.image),
                               profile=dict(test=test)))

    def test_selects_test_once_even_with_ordinary_binary_and_status(self):
        self.assertEqual(trial.outputs([self.record(test=False), self.record(),
                                        '{"reason":"build-finished"}'], 'debug', 1, self.root), [self.image])

    def test_rejects_repeated_and_missing_test(self):
        for records in ([], [self.record()] * 2):
            with self.assertRaisesRegex(ValueError, 'selection'):
                trial.outputs(records, 'debug', len(records) or 1, self.root)

    def test_rejects_wrong_directory_target_and_extension(self):
        for path in (self.root / 'sample.exe', self.image.with_suffix('.dll'),
                     self.root / 'target/x86_64-pc-windows-msvc/debug/sample.exe',
                     self.image.parent / '..' / 'sample.exe'):
            with self.assertRaisesRegex(ValueError, 'output path'):
                trial.outputs([self.record(path)], 'debug', 1, self.root)

    def test_manifest_binds_role_name_and_bytes(self):
        expected = hashlib.sha256(f'{trial.digest(self.image)}  test/sample.exe\n'.encode()).hexdigest()
        trial.compare({'test': [self.image]}, expected)
        with self.assertRaisesRegex(ValueError, 'manifest'):
            trial.compare({'other': [self.image]}, expected)
        self.image.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'manifest'):
            trial.compare({'test': [self.image]}, expected)

    def test_source_edit_must_reach_image(self):
        def rebuild():
            self.image.write_bytes(self.source.read_bytes())
            return [self.image]

        trial.modify(self.source, 'usage:', self.image, rebuild)
        self.assertEqual(self.image.read_text(), trial.MARKER + ' usage: example')

    def test_refuses_stale_image_and_unrelated_change(self):
        for payload in (b'original', b'other'):
            def rebuild():
                self.image.write_bytes(payload)
                return [self.image]

            self.source.write_text('usage: example', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Modification missing'):
                trial.modify(self.source, 'usage:', self.image, rebuild)

    def test_refuses_missing_or_ambiguous_marker_and_preexisting_image_text(self):
        for source in ('missing', 'usage: usage:', 'usage:'):
            self.source.write_text(source, encoding='utf-8')
            if source == 'usage:':
                self.image.write_bytes(trial.MARKER.encode())
            with self.assertRaisesRegex(ValueError, 'Unexpected diagnostic'):
                trial.modify(self.source, 'usage:', self.image, self.fail)

    def test_product_pair_uses_staged_root_for_both_manifests(self):
        flags = 'CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_RUSTFLAGS'
        with (patch.dict(os.environ, {flags: f'--remap-path-prefix={trial.ROOT}=/ifw/source -Clink-arg=extra'}),
              patch.object(trial.os, 'chdir') as cd, patch.object(trial, 'edit_application') as edit):
            trial.application_pair(self.root)
            self.assertEqual(os.environ[flags], f'--remap-path-prefix={self.root}=/ifw/source')
            self.assertEqual(os.environ['IFW_BUILD_REVISION'], trial.REVISION)
            self.assertEqual([call.args[0] for call in cd.call_args_list], [self.root / 'rust', self.root])
            self.assertEqual([call.args[0].relative_to(self.root).as_posix() for call in edit.call_args_list],
                             ['rust/apps/immich-folder-watch/src/worker/main.rs', 'rust/desktop/src/main.rs'])

    def test_application_edit_and_byte_exact_restoration(self):
        original = b'fn main() {\n}\n'
        self.source.write_bytes(original)
        self.image.write_bytes(original)
        observed = []

        def rebuild():
            observed.append(self.source.read_bytes())
            self.image.write_bytes(observed[-1])
            return self.image

        trial.edit_application(self.source, 'fn main() {', trial.digest(self.image), rebuild)
        self.assertEqual(len(observed), 3)
        self.assertEqual(observed[0], observed[2])
        self.assertIn(b'--ifw-recipient-trial', observed[1])
        self.assertEqual(self.source.read_bytes(), original)

    def test_application_build_failure_recovers_source(self):
        original = b'fn main() {\n}\n'
        self.source.write_bytes(original)

        def rebuild():
            if self.source.read_bytes() != original:
                raise RuntimeError('failed build')
            return self.image

        with self.assertRaisesRegex(RuntimeError, 'failed build'):
            trial.edit_application(self.source, 'fn main() {', trial.digest(self.image), rebuild)
        self.assertEqual(self.source.read_bytes(), original)

    def test_requires_exact_original_before_applying_edit(self):
        self.source.write_bytes(b'fn main() {\n}\n')
        with self.assertRaisesRegex(ValueError, 'Different original'):
            trial.edit_application(self.source, 'fn main() {', '0' * 64, lambda: self.image)

    def test_refuses_unrestored_binary(self):
        self.source.write_bytes(b'fn main() {\n}\n')

        def rebuild():
            if b'--ifw-recipient-trial' in self.source.read_bytes():
                self.image.write_bytes(self.source.read_bytes())
            return self.image

        with self.assertRaisesRegex(ValueError, 'not restored'):
            trial.edit_application(self.source, 'fn main() {', trial.digest(self.image), rebuild)

    def test_no_command_before_input_check(self):
        with patch.object(trial, 'INPUTS', {self.image: '0' * 64}), patch.object(Path, 'iterdir', return_value=iter([])), \
                patch.object(trial, 'run') as command:
            with self.assertRaisesRegex(ValueError, 'Unexpected input'):
                trial.prepare()
            command.assert_not_called()


if __name__ == '__main__':
    unittest.main()
