import json
from pathlib import Path
from tempfile import TemporaryDirectory
import struct
import unittest
from unittest.mock import patch

import editor_terms as editor

from editor_terms import GUI, HB, compare_code, contributors, encoded, language_table, location, quadrature, section, strings


class EditorTerms(unittest.TestCase):
    def test_editor_receipts_are_bound_to_product_and_target(self):
        def sample(revision, label):
            return json.dumps(dict(revision=revision, label=label)).encode()

        labels = ('x64', 'arm64')
        pins = {rev: {label: editor.digest(sample(rev, label)) for label in labels}
                for rev in ('earlier', 'current')}
        with patch.object(editor, 'CONTROL_RECEIPTS', pins):
            raw = sample('current', 'x64')
            self.assertEqual(editor.compiler_receipt(raw, 'current', 'x64'), json.loads(raw))
            for revision, label in [('earlier', 'x64'), ('current', 'arm64'), ('unreviewed', 'x64')]:
                with self.subTest(revision=revision, label=label), self.assertRaisesRegex(ValueError, 'receipt'):
                    editor.compiler_receipt(raw, revision, label)
            pins['earlier']['x64'] = editor.digest(raw)
            with self.assertRaisesRegex(ValueError, 'revision'):
                editor.compiler_receipt(raw, 'earlier', 'x64')

    def test_virtual_address_and_file_offset_are_distinct(self):
        image = bytearray(1024)
        image[:2] = b'MZ'
        struct.pack_into('<I', image, 60, 128)
        struct.pack_into('<4sHHIIIHHH', image, 128, b'PE\0\0', 0xaa64, 1, 0, 0, 0, 112, 0, 0x20b)
        struct.pack_into('<Q', image, 176, 0x140000000)
        struct.pack_into('<8s4I', image, 128 + 24 + 112, b'.rdata', 4, 4096, 512, 512)
        image[512:516] = b'data'
        target = 'aarch64-pc-windows-gnullvm'
        self.assertEqual(section(image, target), (0x140001000, 512, b'data'))
        with self.assertRaisesRegex(ValueError, 'target'):
            section(image, 'x86_64-pc-windows-gnullvm')
        with self.assertRaisesRegex(ValueError, 'Truncated'):
            section(image[:-1], target)

    def test_relocated_strings_and_ambiguous_matches(self):
        words = ['int', 'uint', 'bool', 'half', 'int8', 'half2', 'void']
        data = bytearray()
        table = bytearray()
        for word in words:
            table.extend(struct.pack('<QQ', 4096 + len(data), len(word)))
            data.extend(word.encode())
        self.assertEqual(strings(data + table, 4096, words), len(data))
        for bad in (data + table + table, data + table[:-1], data.replace(b'uint', b'int2') + table,
                    data + table[:-16] + struct.pack('<QQ', 4092, 4), data + table[:-8] + bytes(8)):
            with self.assertRaisesRegex(ValueError, 'HLSL'):
                strings(bad, 4096, words)

    def test_diagnostic_requires_all_four_fields(self):
        path = 'example-1/src/lib.rs'
        data = ('/ifw/source/' + GUI + '/' + path).encode()
        record = struct.pack('<QQII', 1024, len(data), 17, 5)
        self.assertEqual(location(data + record, 1024, path, 17, 5), [len(data)])
        for bad in (data, data + bytes(8) + record[8:], data + record[:8] + bytes(8) + record[16:],
                    data + record[:16] + bytes(4) + record[20:], data + record[:-4] + bytes(4)):
            with self.assertRaisesRegex(ValueError, 'panic location'):
                location(bad, 1024, path, 17, 5)

    def test_symbolic_values_and_packed_maps(self):
        files = {HB + 'ot_shaper_use.rs': '    pub const U: u8 = 9;'}
        self.assertEqual(list(encoded('hb_use_u8', '1,U,2,', files)), [1, 9, 2])
        group = '(0x1, 0x338, 0x226E)'
        packed = list(encoded('_hb_ucd_dm2_u32_map', 'HB_CODEPOINT_ENCODE3_11_7_14 ' + group, {}))
        self.assertEqual(packed, [(1 << 21) | (0x38 << 14) | 0x226e])
        wide = list(encoded('_hb_ucd_dm2_u64_map', 'HB_CODEPOINT_ENCODE3 ' + group, {}))
        self.assertEqual(wide, [(1 << 42) | (0x338 << 21) | 0x226e])
        self.assertEqual(list(encoded('_hb_ucd_i16', '1, 0xab, -40,', {})), [1, 171, -40])

    def test_coefficient_order_and_incomplete_data(self):
        root = 'GAUSS_LEGENDRE_COEFFS_'
        text = ''.join(f'pub const {root}{n}_HALF: &[(f64, f64)] = &[' +
                       ','.join(f'(1.0, {x}.0)' for x in range(n // 2)) + '];' for n in (8, 24))
        data = struct.pack('<12d', *reversed(range(12)))
        self.assertEqual(quadrature(text, data, 32)[root + '8_HALF'], [120, 112, 104, 96])
        with self.assertRaisesRegex(ValueError, 'coefficients'):
            quadrature(text, data[8:], 32)

    def test_code_agreement_requires_every_non_relocated_byte(self):
        # A regular COFF object with one named section, 64 bytes and one 4-byte relocation.
        obj = bytearray(160)
        struct.pack_into('<HHIIIH', obj, 0, 0x8664, 1, 0, 134, 0, 0)
        struct.pack_into('<8s6I2HI', obj, 20, b'/4', 0, 0, 64, 60, 124, 0, 1, 0, 0)
        obj[60:124] = bytes(range(64))
        struct.pack_into('<IIH', obj, 124, 5, 0, 4)
        section_name = '.text$example'
        obj[138:138 + len(section_name)] = section_name.encode()
        linked = obj[60:124]
        linked[5:9] = b'abcd'
        row = compare_code(obj, 0x8664, section_name, linked)
        self.assertEqual(row['comparedBytes'], 60)
        with self.assertRaisesRegex(ValueError, 'COFF contribution'):
            compare_code(obj, 0x8664, '.text$unrelated', linked)
        for index in (0, 4, 9, 63):
            changed = linked.copy()
            changed[index] ^= 1
            with self.assertRaisesRegex(ValueError, 'Different editor code'):
                compare_code(obj, 0x8664, section_name, changed)
        for offset, kind in ((0, 6), (61, 4)):
            struct.pack_into('<IIH', obj, 124, offset, 0, kind)
            with self.assertRaisesRegex(ValueError, 'relocation'):
                compare_code(obj, 0x8664, section_name, linked)

    def test_target_versions_are_separate_from_host_and_sysroot_namesakes(self):
        def message(name, version, kind, path):
            return dict(reason='compiler-artifact', package_id=f'registry#demo@{version}',
                        filenames=[path], executable=path if kind == 'bin' else None,
                        features=[], profile={'test': False}, target=dict(name=name, kind=[kind]))

        target = 'x86_64-pc-windows-gnullvm'
        root = '/target/' + target + '/release/'
        messages = [message('demo', '1', 'lib', root + 'libdemo-a.rlib'),
                    message('demo', '2', 'lib', root + 'libdemo-b.rlib'),
                    message('demo', '2', 'lib', '/target/release/libdemo-h.rlib'),
                    message('immich-folder-watch', '0', 'bin', root + 'immich-folder-watch.exe'),
                    dict(reason='build-finished', success=True)]
        units = [dict(package='demo v' + m['package_id'][-1], features=[], kinds=m['target']['kind'],
                      targetName=m['target']['name'], compiledFor=[target if i != 2 else 'host'])
                 for i, m in enumerate(messages[:-1])]
        mapped = {'libdemo-b.rlib': 24, 'libdemo-sys.rlib': 88}
        compiler = dict(compilerUnits=dict(binary='immich-folder-watch.exe', target=target, rootPackage='demo v0',
                                           units=[units[i] for i in [3, 0, 2, 1]], nativeBuildDirectives={}),
                        gnullvm=dict(inputs=mapped))
        with TemporaryDirectory() as work:
            folder = Path(work)
            (folder / 'cargo.jsonl').write_text('\n'.join(map(json.dumps, messages)))
            rows = contributors(folder, compiler, mapped)
            self.assertEqual(rows['cargo']['demo v1']['mappedRustCodeBytes'], 0)
            self.assertEqual(rows['cargo']['demo v2']['mappedRustCodeBytes'], 24)
            self.assertEqual(rows['otherInputs'], {'libdemo-sys.rlib': 88})
            with self.assertRaisesRegex(ValueError, 'Unrecognized'):
                contributors(folder, compiler, {**mapped, 'unlisted.rlib': 1})

    def test_language_table_requires_paired_ids_and_dereferenced_tags(self):
        rows = [(n, f'en-{n}'.encode()) for n in range(10)]
        body = b''.join(tag for _, tag in rows)
        table = b''.join(struct.pack('<H6xQQ', n, 4096 + n * 4, len(tag)) for n, tag in rows)
        self.assertEqual(language_table(4096, body + table, rows), [len(body)])
        for candidate in (body, body + table[:-1], body.replace(b'en-4', b'en-7') + table,
                          body + table[:-24] + struct.pack('<H6xQQ', 2, 4096 + 36, 4)):
            self.assertEqual(language_table(4096, candidate, rows), [])
