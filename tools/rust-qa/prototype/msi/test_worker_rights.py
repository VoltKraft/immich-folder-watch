"""Portable controls for worker data and grant boundaries. No binary inputs are required."""
from copy import deepcopy
import struct
import unittest

import worker_rights as rights


class WorkerTables(unittest.TestCase):
    def test_sparse_reason_table_requires_null_gaps_and_pointer_order(self):
        words = [b'good', b'', b'temporary']
        data = b'goodtemporary' + struct.pack('<3Q', 4096, 0, 4100)
        self.assertEqual(rights.pointers(data, 4096, words), [13])
        for table in [(4100, 0, 4096), (4096, 1, 4100), (4095, 0, 4100), (4096, 0, 4101)]:
            with self.subTest(table=table):
                self.assertEqual(rights.pointers(data[:13] + struct.pack('<3Q', *table), 4096, words), [])

    def test_slice_checks_all_lengths_and_bounds(self):
        words = [b'a', b'bc']
        data = b'abc' + struct.pack('<4Q', 1024, 1, 1025, 2)
        self.assertEqual(rights.pointers(data, 1024, words, slices=True), [3])
        for bad in (data[:-1], data[:11] + b'\x02' + data[12:], b'd' + data[1:]):
            self.assertEqual(rights.pointers(bad, 1024, words, slices=True), [])

    def test_zero_tables_are_not_a_match(self):
        for words in ([], [b'', b'']):
            with self.assertRaises(ValueError):
                rights.pointers(bytes(64), 100, words)

    def test_required_byte_multiplicity(self):
        self.assertEqual(rights.offsets(b'aabbccbb', b'bb', 2, 1024), [1026, 1030])
        for value in (b'a', b'bb', b'', b'd'):
            with self.assertRaises(ValueError):
                rights.offsets(b'aabbccbb', value, 1, 0)

    def test_http_character_map_preserves_punctuation_and_skips_comments(self):
        src = b"MAP: [u8; 256] = [b',', b'\\'', // 42\n" + b'0,' * 254 + b'];'
        self.assertEqual(rights.character_map(src, b'MAP'), b",'" + bytes(254))
        for value in (src * 2, src.replace(b'0,', b'', 1), b'MAP'):
            with self.assertRaises(ValueError):
                rights.character_map(value, b'MAP')

    def test_changes_to_cc0_scope(self):
        guard = b'#[cfg(all(test, feature = "alloc"))]\nmod tests {'
        marker = b'publicdomain/zero/1.0/'
        files = {f'{i}.rs': marker + b'\n' + guard for i in range(13)}
        files['src/lib.rs'] = b'#[cfg(test)]\nmod test_labels_names;\n' + guard + b'\n' + marker
        self.assertEqual(rights.encoding_guards(files)['src/lib.rs'], 3)
        for key in ('0.rs', 'src/lib.rs', 'src/test_labels_names.rs'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                rights.encoding_guards({**files, key: marker + b'\nmod tests {'})

    def test_compiler_requires_same_image_and_inputs(self):
        image = b'fixture'
        digest = rights.digest(image)
        compiler = dict(revision='updated', target='x64', sha256=digest,
                        gnullvm=dict(replaySha256=digest, inputs={'test': 'input'}))
        cargo = dict(compilerSha256=rights.digest(rights.encode(compiler)), workerSha256=digest)
        rights.check_compiler(image, compiler, 'updated', 'x64', cargo, digest)
        altered = deepcopy(compiler)
        altered['gnullvm']['inputs']['test'] = 'other'
        for data, receipt in [(image, altered), (image + b'X', compiler), (image, dict(compiler, revision='old'))]:
            with self.assertRaisesRegex(ValueError, 'Requalify'):
                rights.check_compiler(data, receipt, 'updated', 'x64', cargo, digest)

    def test_panic_location_checks_source_pointer_and_coordinates(self):
        from unittest.mock import patch
        key = 'example v1.0'
        path = 'src/lib.rs'
        source = {key: {path: b'text'}}
        name = b'/ifw/vendor/example-1.0/src/lib.rs'
        with patch.object(rights, 'SITES', {key: {path: [(1, 3)]}}):
            for address, length, line, column in [(4096, len(name), 1, 3), (4097, len(name), 1, 3),
                                                  (4096, len(name)-1, 1, 3), (4096, len(name), 1, 2)]:
                data = name + struct.pack('<QQII', address, length, line, column)
                if address == 4096 and length == len(name) and column == 3:
                    result = rights.retained_locations('arm64', source, 4096, 32, data)
                    self.assertEqual(list(result.values()), [[32 + len(name)]])
                else:
                    with self.assertRaises(ValueError):
                        rights.retained_locations('arm64', source, 4096, 32, data)

    def test_equal_image_cannot_replace_the_new_compiler_record(self):
        image = b'fixture'
        digest = rights.digest(image)
        compiler = dict(revision='new', target='x64', sha256=digest, gnullvm=dict(replaySha256=digest))
        older = dict(compiler, revision='old')
        cargo = dict(compilerSha256=rights.digest(rights.encode(older)), workerSha256=digest)
        with self.assertRaisesRegex(ValueError, 'Requalify'):
            rights.check_compiler(image, compiler, 'new', 'x64', cargo, digest)

    def test_delivery_matches_the_paired_review(self):
        paired = dict(msiSha256='a', openFiles={rights.NOTICES: rights.digest(b'original')})
        rights.check_delivery(dict(msiSha256='a'), b'original', paired)
        for installer, notices in [('b', b'original'), ('a', b'changed')]:
            with self.assertRaisesRegex(ValueError, 'Different worker installer or notices'):
                rights.check_delivery(dict(msiSha256=installer), notices, paired)
