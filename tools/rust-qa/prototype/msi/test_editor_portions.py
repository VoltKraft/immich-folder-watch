"""Portable controls for the installed editor contribution comparison."""
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import editor_portions as portions

from editor_portions import NOTICES_DIR, check_rule, code_symbols, digest, selections, source_ranges, white_points


class EditorPortions(unittest.TestCase):
    def records(self, *, pos=4, offset=0, aux=0, strings=b'_Rfunction\0'):
        def entry(name, index, kind, extra=0):
            return struct.pack('<8sIhHBB', name, offset, index, kind, 2, extra)
        name = struct.pack('<II', 0, pos)
        blob = (b'prefix' + entry(b'data', 2, 0x20) + entry(b'notcode', 1, 0)
                + entry(b'short', 1, 0x20, 1) + entry(b'aux', 1, 0x20)
                + entry(name, 1, 0x20, aux) + struct.pack('<I', len(strings) + 4) + strings)
        return list(code_symbols(blob, 6, 5, 1, 32))

    def test_mixed_reports_rejected_before_accessing_payloads(self):
        old = json.dumps(dict(revision='earlier')).encode()
        new = json.dumps(dict(revision='current')).encode()
        pins = {'current': (digest(new), digest(new))}
        with TemporaryDirectory() as temp, patch.object(portions, 'REPORTS', pins):
            root = Path(temp)
            (root / 'review.json').write_bytes(new)
            (root / 'editor-links.json').write_bytes(old)
            with self.assertRaisesRegex(ValueError, 'editor links'):
                portions.compare(root, root, 'current')
            pins['current'] = (digest(new), digest(old))
            with self.assertRaisesRegex(ValueError, 'report revisions'):
                portions.compare(root, root, 'current')

    def test_only_code_symbols_are_included(self):
        self.assertEqual(self.records(offset=31), [('short', 31), ('_Rfunction', 31)])

    def test_truncated_coff_tables(self):
        with self.assertRaisesRegex(ValueError, 'Truncated COFF symbols'):
            list(code_symbols(b'no symbols', 6, 1, 1, 32))
        with self.assertRaisesRegex(ValueError, 'auxiliary'):
            self.records(aux=1)

    def test_out_of_bounds_strings_and_unterminated_names(self):
        for pos in [0, 3, 42]:
            with self.assertRaisesRegex(ValueError, 'name offset'):
                self.records(pos=pos)
        with self.assertRaisesRegex(ValueError, 'Unterminated'):
            self.records(strings=b'unterminated')

    def test_address_must_be_in_initialized_code(self):
        with self.assertRaisesRegex(ValueError, 'outside'):
            self.records(offset=32)

    def test_architecture_split_and_feature_guards(self):
        base = dict(image=['bmp', 'png'], png=[], dpi=['std'], **{'simd-adler32': ['std']})
        self.assertEqual(selections('arm64', base)['simdAdler'], 'MIT AND BSD-3-Clause')
        self.assertEqual(selections('x64', base)['simdAdler'], 'MIT')
        for change in [{'png': ['unstable']}, {'dpi': []}, {'simd-adler32': ['nightly']},
                       {'image': ['bmp', 'jpeg', 'png']}]:
            with self.assertRaisesRegex(ValueError, 'conditional'):
                selections('arm64', base | change)

    def test_numeric_components_do_not_imply_a_complete_triple(self):
        source = ''.join(f'const WHITE_POINT_D{n}: XyY = white_point_from_temperature({n});'
                         for n in (5003, 6000, 6504, 6300))
        data = struct.pack('<d', 0.9639061644994781)
        result = white_points(source, data)['D5003']
        self.assertEqual((result['xMatches'], result['completeTriples']), (1, 0))
        with self.assertRaisesRegex(ValueError, 'temperature branch'):
            white_points(source.replace('5003', '9000'), data)

    def test_each_sun_notice_must_match_both_the_cargo_and_runtime_text(self):
        files, ranges, grants = {}, {}, {}
        runtime = NOTICES_DIR + 'rust-runtime-credits.txt'
        grants[runtime] = b''
        for name in ['math/log', 'math/log1p']:
            lines = (name + '\n') * 6
            source = 'a\nb\nc\n' + lines
            files['libm/' + name] = source
            value = digest(lines.encode())
            grants['source-notices/' + value + '.txt'] = lines.encode()
            grants[runtime] += lines.encode()
            part = dict(start=6, bytes=len(lines), sha256=value)
            ranges['src/' + name + '.rs'] = dict(sha256=digest(source.encode()), ranges=[{}, part])
        packages = {'libm v0.2.16': dict(sourceAttributions=ranges, notices=list(grants))}
        self.assertEqual(len(source_ranges(files, packages, grants)), 2)
        for key in grants:
            with self.assertRaisesRegex(ValueError, 'Sun notice'):
                source_ranges(files, packages, grants | {key: b''})

    def test_dependency_decisions_are_bound_to_the_actual_crate_and_first_rule(self):
        def check(inputs):
            check_rule('out: ' + inputs + '\nsecond: /other/src/lib.rs\n',
                       'example-1', 'src/lib.rs', 'src/path/')
        check('/root/example-1/src/lib.rs')
        for bad in ['other-1', 'example-1/src/path/file.rs', 'example-1/src/path/lib.rs']:
            with self.assertRaisesRegex(ValueError, 'dependencies'):
                check('/root/example-1/src/lib.rs /root/' + bad)
