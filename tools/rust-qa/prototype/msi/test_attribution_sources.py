"""Portable controls for the separate-credit review. No external files or downloads."""
from pathlib import Path
import tempfile
import unittest

import attribution_sources as credits


class AttributionTests(unittest.TestCase):
    def test_exact_offset_and_complete_line(self):
        line = b'// Copyright 2024 the Color Authors'
        text = b'// header\r\n' + line + b'\r\n' + line + b'\r\n'
        start = text.index(line)
        second = text.rindex(line)
        first_range = (start, start + len(line), 'first')
        last_range = (second, second + len(line), 'second')
        rows = credits.trace('src/lib.rs', text, [first_range, last_range])
        self.assertEqual([(r['line'], r['retain']) for r in rows], [(2, ['first']), (3, ['second'])])
        for bad in ([], [first_range], [first_range, (second + 1, len(text), 'second')]):
            with self.assertRaisesRegex(ValueError, 'Missing credit'):
                credits.trace('src/lib.rs', text, bad)

    def test_owner_and_source_required(self):
        data = b'// Author: Example\n'
        sha = credits.digest(data)
        key = 'source-notices/' + sha + '.txt'
        meta = dict(sha256=sha, ranges=[dict(sha256=sha, start=0, bytes=len(data))])
        package = dict(notices=[key], sourceAttributions={'src/lib.rs': meta})
        args = ('owner/src/lib.rs', 'src/lib.rs', data)
        intervals = credits.intervals(*args, package, {key: data})
        self.assertEqual(credits.trace('src/lib.rs', data, intervals)[0]['kind'], 'author')
        with self.assertRaises(ValueError):
            credits.intervals(*args, package, {key: b'Other'})
        with self.assertRaises(ValueError):
            credits.intervals(*args, package | dict(notices=[]), {key: data})

    def test_distinguish_declarations_from_other_markers(self):
        raw = ('Copyright © 2024 Holder\nThe above copyright notice and this permission notice\n'
               'Copyright [yyyy] [name of copyright owner]\n// Author: Contributor\n').encode()
        matches = credits.trace('example', raw, [(0, len(raw), 'whole')])
        self.assertEqual([x['kind'] for x in matches], ['copyright', 'other', 'other', 'author'])

    def test_no_inferred_owner(self):
        row = dict(packages=['example v1'])
        credits.disposition(row, {'example v1': dict(markers=[dict(kind='other')])})
        self.assertEqual(row['scope'], 'no separate claim found')
        with self.assertRaises(ValueError):
            credits.disposition(row, {'example v1': dict(markers=[dict(kind='copyright')])})

    def test_publisher_line_endings_only(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / 'half').write_bytes(b'Copyright: 2021 Example\n')
            result = {}
            credits.publisher(credits.DONORS['half'], b'Copyright: 2021 Example\r\n', folder, result)
            self.assertIn('half', result)
            with self.assertRaises(ValueError):
                credits.publisher(credits.DONORS['half'], b'Copyright: 2020 Example\r\n', folder, {})
