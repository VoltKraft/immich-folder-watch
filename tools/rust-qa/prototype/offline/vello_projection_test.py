"""Portable regressions for the source and notice boundaries of Vello."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import vello_projection as vello
finally:
    sys.path.pop(0)


def fixture():
    comments = b'    /// Old documentation\n' * 400
    return {
        'README.md': b'# Example',
        'src/filter_effects.rs': comments,
        'src/pixmap.rs': comments,
        'LICENSE-MIT': b'unchanged',
        vello.MODULE: b''.join(f'// {i}\n'.encode() for i in range(1, 711)),
    }


class VelloProjectionTests(unittest.TestCase):
    def test_notice_and_checkout_line_endings(self):
        data = vello.credits()
        for marker in (b'Copyright 2025 the Fearless_SIMD Authors',
                       b'Copyright (c) 2018 Raph Levien', b'Copyright (c) 2020 Raph Levien',
                       b'Copyright 2006 The Android Open Source Project',
                       b'Copyright 2020 Yevhenii Reizner', b'Copyright 2012 Google Inc.'):
            self.assertIn(marker, data)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'credits.txt'
            with patch.object(vello, 'NOTICE', path):
                path.write_bytes(data.replace(b'\n', b'\r\n'))
                self.assertEqual(vello.credits(), data)
                path.write_bytes(data.replace(b'Raph Levien', b'unknown'))
                with self.assertRaisesRegex(ValueError, 'Different Vello credits'):
                    vello.credits()

    def test_tree_mismatches_are_atomic(self):
        files = fixture()
        snapshot = files.copy()
        with self.assertRaisesRegex(ValueError, 'original Vello tree'):
            vello.project(files)
        self.assertEqual(files, snapshot)
        with patch.object(vello, 'ORIGINAL_TREE', vello.tree(snapshot)):
            with self.assertRaisesRegex(ValueError, 'projected Vello tree'):
                vello.project(files)
        self.assertEqual(files, snapshot)

    def test_exact_replacement_boundaries(self):
        files = fixture()
        original = files.copy()
        vello._replace(files)
        old = original[vello.MODULE].splitlines(keepends=True)
        for start, end in [(468, 546), (356, 399), (313, 315)]:
            del old[start - 1:end]
        result = files[vello.MODULE]
        for new in (vello.ORIGIN, vello.INTEGRALS, vello.SUBDIVIDE):
            self.assertEqual(result.count(new), 1)
            result = result.replace(new, b'')
        self.assertEqual(result, b''.join(old))
        self.assertEqual(files['LICENSE-MIT'], original['LICENSE-MIT'])
        self.assertIn(vello.credits(), files['README.md'])
        for path, changed in [('src/filter_effects.rs', [237, 238, 335, 336, 340, 341,
                                                        345, 346, 350, 351]),
                              ('src/pixmap.rs', [395, 396, 397])]:
            self.assertEqual(len(files[path].splitlines()), 400)
            self.assertEqual([i for i, line in enumerate(files[path].splitlines(), 1)
                              if line != b'    /// Old documentation'], changed)

    def test_documentation_rejects_code(self):
        with self.assertRaisesRegex(ValueError, 'documentation comments'):
            vello._comments(b'    pub fn render() {}\n', [(1, 1, [b'Override'])])


if __name__ == '__main__':
    unittest.main()
