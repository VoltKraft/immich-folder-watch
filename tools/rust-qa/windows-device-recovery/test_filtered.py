"""Portable tests for the e2845a6c diagnostic overlay. No compiler or Windows VM needed."""
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

import filtered


class DiagnosticOverlay(unittest.TestCase):
    def test_only_the_windows_programming_feature_is_new(self):
        original = dict(units=[dict(package='windows v0.62.2', features=['Win32_Graphics_Direct3D12']),
                               dict(package='other', features=['std'])], nativeBuildDirectives={})
        original_bytes = json.dumps(original)
        units = filtered.expected_units(original)
        self.assertEqual(json.dumps(original), original_bytes)
        self.assertEqual(units['units'][0]['features'], ['Win32_Graphics_Direct3D12', 'Win32_System_WindowsProgramming'])
        self.assertEqual(units['units'][1:], original['units'][1:])
        with self.assertRaisesRegex(ValueError, 'Windows features'):
            filtered.expected_units(units)
        original['units'][0]['features'].clear()
        with self.assertRaisesRegex(ValueError, 'Windows features'):
            filtered.expected_units(original)

    def test_instrument_only_an_empty_overlay(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        archive = subprocess.check_output(['git', 'archive', filtered.REVISION, 'rust/desktop',
                                           'tools/rust-qa/windows-device-recovery'], cwd=filtered.HERE.parents[2])
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(root, filter='data')
        desktop = root/'rust/desktop'
        source = {p.relative_to(desktop).as_posix(): filtered.sha(p) for p in (desktop/'src').rglob('*.rs')}
        reference = dict(sourceSha256=source)
        with tempfile.TemporaryDirectory() as tmp:
            overlay = Path(tmp)
            with self.assertRaisesRegex(ValueError, 'desktop inputs'):
                filtered.instrument(root, overlay, dict(sourceSha256={}))
            self.assertEqual(list(overlay.iterdir()), [])
            qa, changed = filtered.instrument(root, overlay, reference)
            self.assertEqual(changed['src/device_qa.rs'], qa['device_qa.rs'])
            self.assertEqual(qa['filtered.py'], filtered.sha(filtered.HERE/'filtered.py'))
            self.assertEqual({name for name, digest in source.items() if filtered.sha(overlay/name) != digest},
                             {'src/graphics.rs', 'src/main.rs'})
            self.assertTrue(all(filtered.sha(desktop/name) == digest for name, digest in source.items()))
            self.assertFalse((desktop/'src/device_qa.rs').exists())
            with self.assertRaisesRegex(ValueError, 'new private desktop'):
                filtered.instrument(root, overlay, reference)


if __name__ == '__main__':
    unittest.main()
