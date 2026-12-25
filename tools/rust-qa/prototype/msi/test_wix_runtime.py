"""Offline controls for the native WiX runtime input inventory."""
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import wix_runtime as crt


class RuntimeInputs(unittest.TestCase):
    def test_omission_is_the_only_allowed_change(self):
        row = dict(inputs=['a', crt.OMIT, *sorted(crt.EMPTY)], sha256='pin', bytes=42)
        before = {'original.o': row}
        after = copy.deepcopy(before)
        after['original.o']['inputs'].remove(crt.OMIT)
        crt.compare(before, after)
        for change in [dict(sha256='different'), dict(bytes=0), dict(inputs=['a']), dict(inputs=['a', 'extra.h'])]:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'Different control'):
                crt.compare(before, {'original.o': dict(row, **change)})
        with self.assertRaisesRegex(ValueError, 'object set'):
            crt.compare(before, {})

    def test_link_input_identity(self):
        rows = {f'file-{n}': dict(origin='WiX') for n in range(19)}
        for key, count in crt.COUNTS.items():
            rows.update({f'{key}-{n}': dict(origin=key) for n in range(count)})
        self.assertEqual(len(crt.objects(dict(retained=rows))), 30)
        rows['LLVM-MinGW-0']['origin'] = 'other'
        with self.assertRaisesRegex(ValueError, 'link inputs'):
            crt.objects(dict(retained=rows))

    def test_require_the_actual_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'native.json').write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                crt.review(root, root / 'output.zip')
            self.assertFalse((root / 'output.zip').exists())

    def test_include_trace_rejects_outside_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'trial'
            root.mkdir()
            (root / 'original.c').touch()
            (root / 'config.h').touch()
            path = root / 'file.d'
            path.write_text('file.o: original.c ' + chr(92) + '\n config.h\n')
            with patch.object(crt, 'ROOT', root):
                self.assertEqual(crt.inputs(path, root), ['config.h', 'original.c'])
                (root.parent / 'extra.h').touch()
                path.write_text('file.o: original.c ../extra.h\n')
                with self.assertRaisesRegex(ValueError, 'external header'):
                    crt.inputs(path, root)

    def test_required_header_controls(self):
        self.assertEqual(len(crt.EMPTY), 6)
        self.assertIn(crt.MINGW_INCLUDE + 'msxml.h', crt.EMPTY)
        self.assertNotIn(crt.OMIT, crt.EMPTY)
        with self.assertRaisesRegex(ValueError, 'Missing original'):
            crt.repeat({}, {}, crt.EMPTY)
