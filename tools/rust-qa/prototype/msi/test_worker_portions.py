from pathlib import Path
import struct
import unittest
from unittest.mock import patch

import worker_portions as w


def member(name, data):
    return name.ljust(48) + str(len(data)).encode().ljust(10) + b'\x60\n' + data + b'\n' * (len(data) % 2)


class WorkerPortions(unittest.TestCase):
    def test_map_distinguishes_two_versions_and_loose_object(self):
        rows = ['1000 0010 4 demo-111.demo.rcgu.o:(.text$main)',
                '1010 0020 4 demo-222.demo.rcgu.o:(.text$main)',
                '1030 0003 1 /build/demo-111.demo.rcgu.o:(.text$main)']
        layout = w.map_sections(rows, 4096, 51)
        self.assertEqual(set(layout), {'libdemo-111.rlib', 'libdemo-222.rlib', 'demo-111.demo.rcgu.o'})
        self.assertEqual(layout['libdemo-222.rlib']['demo-222.demo.rcgu.o']['.text$main'], (16, 32))
        for changed in (rows[::-1], rows + ['1033 0001 4 demo-222.demo.rcgu.o:(.text$main)']):
            with self.assertRaises(ValueError):
                w.map_sections(changed, 4096, 52)
        with self.assertRaisesRegex(ValueError, 'out-of-range'):
            w.map_sections(rows, 4096, 50)

    def test_distinguish_missing_and_duplicate_archive_members(self):
        name = 'foo-111.aaa.rcgu.o'
        table = b'!<arch>\n' + member(b'//', name.encode() + b'/\n')
        obj = member(b'/0', b'abc')
        self.assertEqual(w.archive_objects(table + obj, {name: 0}), {name: b'abc'})
        for changed in (table, table + obj + obj, table + obj[:-2]):
            with self.assertRaises(ValueError):
                w.archive_objects(changed, {name: 0})

    def test_only_mask_recorded_fields(self):
        linked = b'1234....90'
        original = b'1234567890'
        for label, kind in [('x64', 4), ('x64', 11), ('arm64', 3)]:
            rel = (4, 0, kind)
            w.compare_body(label, original, linked, [rel])
            for changed in [b'0234....90', b'1234....91', linked[:-1]]:
                with self.assertRaises(ValueError):
                    w.compare_body(label, original, changed, [rel])
            for wrong in [[(4, 0, 0)], [rel, rel], [(7, 0, kind)]]:
                with self.assertRaisesRegex(ValueError, 'relocation'):
                    w.compare_body(label, original, linked, wrong)

    def test_check_short_section_and_reject_wrong_machine_or_owner(self):
        name = '.text$foo'
        obj = (struct.pack('<HHIIIHH', 0x8664, 1, 0, 63, 0, 0, 0)
               + struct.pack('<8s6I2HI', b'/4', 0, 0, 3, 60, 0, 0, 0, 0, 0x20)
               + b'abc\x0e\0\0\0.text$foo\0')
        expected = {name: (1, 3)}
        self.assertEqual(w.compare_object('x64', obj, expected, b'Zabc'), {})
        for args in [('x64', expected, b'Zacc'), ('arm64', expected, b'Zabc'),
                     ('x64', {'.text$bar': (1, 3)}, b'Zabc')]:
            with self.assertRaises(ValueError):
                w.compare_object(args[0], obj, *args[1:])

    def test_rust_escapes_do_not_consume_following_digits(self):
        self.assertEqual(w.rust_bytes(br'\0123\x0045\\0\"'), b'\x00123\x0045\\0"')
        with self.assertRaises(ValueError):
            w.rust_bytes(br'\xQQ')

    def test_tables_keep_full_bytes_and_exact_file_offsets(self):
        blob = b'A' * 64
        files = {'data/table.rs.data': b'b"abc" b"' + blob + b'"'}
        row = w.icu_tables(files, b'---' + blob, 100)
        self.assertEqual(row['scanned'], 1)
        self.assertEqual(row['matches'][0]['offset'], 103)
        self.assertEqual(row['matches'][0]['index'], 1)
        self.assertEqual(w.icu_tables(files, blob[:-1], 100)['matches'], [])
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            w.icu_tables(files, b'A' + blob, 100)

    def test_generate_both_module_references_from_patch(self):
        script = (b'const PRIVATE: &str = "\\\npub mod __private$$ {}\nuse other::__private$$;\n";\n'
                  b'PRIVATE.replace("$$", &patch_version)')
        self.assertEqual(w.generated_module(script, '1.0.229'),
                         b'pub mod __private229 {}\nuse other::__private229;\n')
        with self.assertRaises(ValueError):
            w.generated_module(script.replace(b'patch_version', b'major'), '1.0.229')

    def test_encoding_index_requires_exact_upstream_notice(self):
        with self.assertRaisesRegex(ValueError, 'WHATWG'):
            w.encoding_tables(b'// index source', b'wrong notice')

    def test_test_boundary_is_specific_to_the_verified_source(self):
        key = 'rustls v0.23.46'
        decisions = {key: {'terms': 'MIT AND LicenseRef-picoquic-test'}}
        with (patch.object(w, 'OUTSIDE', {}),
              patch.object(w, 'GUARDED', {key: ('src/a.rs', 1, b'example')}),
              patch.object(w, 'source_files', return_value={'src/a.rs': b'#[cfg(prod)]\nmod tests { /*example*/ }'})):
            with self.assertRaisesRegex(ValueError, 'test boundary'):
                w.scope('x64', {}, decisions, None)

    def test_excluded_port_must_be_absent_from_compiler_inputs(self):
        key = 'tower v0.5.3'
        filename = 'src/load/peak_ewma.rs'
        with (patch.object(w, 'OUTSIDE', {key: w.OUTSIDE[key]}),
              patch.object(w, 'source_files', return_value={filename: b'port'})):
            with self.assertRaisesRegex(ValueError, 'compiled donor'):
                w.scope('x64', {}, {key: {'terms': 'MIT AND Apache-2.0'}}, None)

    def test_wrong_report_revision_architecture_or_approval(self):
        cargo = dict(revision=w.REVISION, target='x86_64-pc-windows-gnullvm', distributionApproved=False)
        paired = dict(revision=w.REVISION, distributionApproved=False, targets={'x64': {}})
        for extra in ({}, dict(revision=w.MINIMAL_WIX), dict(target='aarch64-pc-windows-gnullvm'),
                      dict(distributionApproved=True)):
            with self.subTest(extra=extra), patch.object(w, 'checked', side_effect=[
                    w.encode(paired), w.encode(dict(cargo, **extra))]):
                if extra:
                    with self.assertRaisesRegex(ValueError, 'Mismatched'):
                        w.reports_for(Path(), w.REVISION, 'x64')
                else:
                    self.assertEqual(w.reports_for(Path(), w.REVISION, 'x64'), ({}, cargo))
