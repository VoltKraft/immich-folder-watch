"""Portable controls for the inlined rendering observations."""
import struct
import unittest

import editor_rendering as renderer
import editor_shaping as shaping


class RenderingTests(unittest.TestCase):
    def test_matrix_requires_intermediate_binary32_rounding(self):
        text = ('fn compute_erf7(simd: S, x: Self) -> Self { FRAC_2_SQRT_PI '
                'Self::splat(simd, 0.1) Self::splat(simd, 0.2) Self::splat(simd, 0.3) let p3')
        coefficients = renderer.coefficients(text)
        self.assertEqual(struct.pack('<f', coefficients['bicubic']['m22']), bytes.fromhex('feffbf3f'))
        self.assertEqual(coefficients['roundedBlur']['coefficient1'], renderer.f32(.2))
        with self.assertRaisesRegex(ValueError, 'polynomial'):
            renderer.coefficients(text.replace('FRAC_2_SQRT_PI', 'PI'))

    def test_rip_displacement_uses_end_of_instruction_and_all_lanes(self):
        code = bytes.fromhex('440f2825f8ffffff')
        scalar = struct.pack('<f', -.5)
        rows = list(renderer.x64_operands(code, 64, scalar * 4, 64, 12))
        self.assertEqual(renderer.operands(rows, {'m': .5})['m']['operandFileOffset'], 12)
        self.assertEqual(list(renderer.x64_operands(code, 64, scalar * 3 + bytes(4), 64, 12)), [])
        self.assertEqual(list(renderer.x64_operands(code, 63, scalar * 4, 64, 12)), [])

    def test_scalar_broadcast_and_unreferenced_data(self):
        code = bytes.fromhex('c46279181d02000000')
        words = struct.pack('<ff', .75, .5)
        rows = list(renderer.x64_operands(code, 10, words, 17, 0))
        self.assertEqual(rows[0][1]['lanes'], 1)
        with self.assertRaisesRegex(ValueError, 'coefficient'):
            renderer.operands(rows, {'a': .75})

    def test_neon_requires_matching_register_and_both_halves(self):
        def read(high, source):
            return list(renderer.arm64_operands(struct.pack('<III', 0x52800009, high, source)))

        rows = read(0x72a7e009, 0x4e040d20)
        self.assertEqual(rows[0][0], struct.pack('<f', .5))
        self.assertEqual(rows[0][1]['register'], 9)
        self.assertFalse(read(0x72a7e00a, 0x4e040d20))
        self.assertFalse(read(0x72a7e009, 0x4e040d40))
        self.assertFalse(read(0x7287e009, 0x4e040d20))

    def test_linked_code_must_match_text_and_digest(self):
        row = dict(offset=1, bytes=2, linkedSha256=renderer.digest(b'ab'))
        self.assertEqual(renderer.code_bytes(b'cab', 1, 2, row), b'ab')
        with self.assertRaisesRegex(ValueError, 'outside'):
            renderer.code_bytes(b'cab', 1, 1, row)
        with self.assertRaisesRegex(ValueError, 'Different'):
            renderer.code_bytes(b'cba', 1, 2, row)

    def test_macroman_uses_encoded_byte_as_index(self):
        rows = [(n * 2, n) for n in reversed(range(128, 256))]
        self.assertEqual(shaping.macroman(rows), list(range(256, 512, 2)))
        with self.assertRaisesRegex(ValueError, 'indices'):
            shaping.macroman(rows[:-1] + rows[:1])

    def test_modified_classes_retain_exact_two_differences(self):
        values = list(range(256))
        values[84] = values[91] = 0
        rust = 'static MODIFIED_COMBINING_CLASS: &[u8; 256] = &[' + ','.join(map(str, values)) + '];'
        original = values.copy()
        original[84], original[91] = 4, 5

        def compare():
            donor = '_hb_modified_combining_class[256] = {' + ','.join(map(str, original)) + '};'
            return shaping.combining(rust, donor, '')

        self.assertEqual(compare(), bytes(values))
        original[84] = 0
        with self.assertRaisesRegex(ValueError, 'combining'):
            compare()

    def test_table_matches_must_be_unique_including_overlap(self):
        arrays = {'pair': b'aa'}
        self.assertEqual(shaping.match(arrays, b'caa', 7)['pair']['offset'], 8)
        for data in (b'a', b'aaa'):
            with self.assertRaisesRegex(ValueError, 'one complete'):
                shaping.match(arrays, data, 0)

    def test_check_donor_copyright_and_permission_separately(self):
        grant = 'Permission is hereby ' + 'granted ' * 100 + 'MODIFICATIONS.'
        text = 'Copyright 2021\n' + grant
        files = {'input': '/*\n * Copyright 2021\n * ' + grant + '\n */'}
        self.assertEqual(shaping.upstream_terms(files, text), ['Copyright 2021'])
        for altered in (grant, text.replace('granted', 'excluded')):
            with self.assertRaisesRegex(ValueError, 'credit'):
                shaping.upstream_terms(files, altered)
