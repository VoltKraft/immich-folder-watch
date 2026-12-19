"""Replacements for specific reviewed Cargo samples. Never patch the registry cache."""
from hashlib import sha256
import re
from struct import pack


SHADER = 'egui-wgpu-0.37.0'
SHADER_FILE = 'src/egui.wgsl'
SHADER_SOURCE = '70d31d5eed11e069f53c0c2bf6aca225242c2716806760ffdd1d74dc3c667998'

# Port of Alan Wolfe's MIT implementation. The full notice is in
# rust/audit/notices/samples-8.md. Operate on fragment centers in gamma space.
OFFSET = b"""// Jimenez IGN from Alan Wolfe's MIT implementation, IGNLDS/main.py:33
// https://github.com/Atrix256/IGNLDS/blob/a9f3ab9b5f4edfd0e3e186f1192dca747e7ef3bc/main.py#L33
// Map the fractional part to a signed offset of under half an 8-bit step.
fn quantization_offset(pixel: vec2<f32>, steps: f32) -> f32 {
    let horizontal = 0.06711056 * pixel.x;
    let vertical = 0.00583715 * pixel.y;
    let phase = fract(horizontal + vertical);
    let centered = fract(52.9829189 * phase) - 0.5;
    return (centered * 0.95) / (steps - 1.0);
}

"""


def shader(source):
    if sha256(source).hexdigest() != SHADER_SOURCE:
        raise ValueError('Different egui WGSL input')
    start = source.index(b'// ---')
    end = source.index(b'// 0-1 linear')
    before = b'dither_interleaved(out_color_gamma.rgb, 256.0, in.position)'
    after = b'out_color_gamma.rgb + quantization_offset(in.position.xy, 256.0)'
    if source[end:].count(before) != 2:
        raise ValueError('Unexpected egui fragment input')
    return source[:start] + OFFSET + source[end:].replace(before, after)


FONT = 'read-fonts-0.41.0'


def _edit(files, path, digest, replacements):
    raw = files[path]
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Different font input ' + path)
    lines = raw.decode().splitlines(keepends=True)
    for first, last, text in reversed(replacements):
        lines[first - 1:last] = [text + '\n'] if text else []
    output = ''.join(lines).encode()
    if output.count(b'#[test]') != raw.count(b'#[test]'):
        raise ValueError('Changed test count ' + path)
    files[path] = output


def _lookup_samples(files):
    _edit(files, 'src/tables/aat.rs', '3fcaea1850a6da2cdd7dffe09a269171a8d3a8784f72bf6a207e506580ab99b3', [
        (553, 553, ''),
        (556, 567, '''        let words = [
            2u16, 6, 3, 12, 1, 6,
            42, 41, 9, 47, 43, 7, 49, 48, 12,
        ];'''),
        (571, 571, '        let expected = [(41..=42, 9), (43..=47, 7), (48..=49, 12)];'),
        (577, 577, '        for fail in [0, 10, 40, 50, u16::MAX] {'),
        (584, 599, '''        let words = [
            4u16, 6, 3, 12, 1, 6,
            42, 41, 30, 47, 43, 34, 49, 48, 44,
            71, 72, 81, 82, 83, 84, 85, 91, 92,
        ];'''),
        (603, 613, '''        let expected = [
            (41, 71), (42, 72), (43, 81), (44, 82), (45, 83),
            (46, 84), (47, 85), (48, 91), (49, 92),
        ];'''),
        (617, 617, '        for fail in [0, 10, 40, 50, u16::MAX] {'),
        (622, 622, ''),
        (625, 637, '        let words = [6u16, 4, 4, 16, 2, 0, 31, 321, 32, 123, 413, 999, 414, 777];'),
        (641, 641, '        let expected = [(31, 321), (32, 123), (413, 999), (414, 777)];'),
        (645, 645, '        for fail in [0, 10, 30, 33, 412, 415, u16::MAX] {'),
        (710, 715, '            4, 31, 4, 32, 4, 305, 5, 413, 4, 414, 4,'),
        (737, 741, '''        for (glyph, class) in [(31, 4), (32, 4), (305, 5), (413, 4), (414, 4)] {
            assert_eq!(table.class(GlyphId::new(glyph)).unwrap(), class);
        }'''),
        (767, 768, ''),
        (771, 801, '''        let header = [7u16, 10, 18, 40, 60];
        let class_table = [23u16, 4];
        let classes = [5u8, 3, 4, 6];
        let state_array = [
            0u8, 0, 0, 0, 1, 0, 0,
            0, 0, 0, 3, 1, 0, 0,
            0, 2, 0, 0, 0, 4, 0,
            0,
        ];
        let entry_table = [18u16, 0, 32, 0x803c, 32, 0x803e, 18, 0, 18, 0x8040];'''),
        (810, 811, '''        for (gid, class) in [(23u16, 5), (24, 3), (25, 4), (26, 6)] {
            assert_eq!(table.class(GlyphId16::from(gid)).unwrap(), class);'''),
        (815, 818, '''            ((0, 4), (2, 0x803c)),
            ((2, 1), (2, 0x803e)),
            ((1, 3), (0, 0)),
            ((2, 5), (0, 0x8040)),'''),
    ])
    _edit(files, 'src/tables/feat.rs', '57a2aba0b6aace426b65313e9d35fe94d31f79c6cf4660088a540613b58ad7b3', [
        (48, 51, '''            (0, 1, 0, NameId::new(410), false, 0),
            (2, 2, 0x8000, NameId::new(420), true, 0),
            (5, 3, 0xC002, NameId::new(430), true, 2),
            (8, 1, 0, NameId::new(440), false, 0),'''),
        (69, 72, '''            &[(2, NameId::new(411))],
            &[(1, NameId::new(421)), (5, NameId::new(422))],
            &[(1, NameId::new(431)), (2, NameId::new(432)), (7, NameId::new(433))],
            &[(6, NameId::new(441))],'''),
        (93, 93, '        let valid_features = [0, 2, 5, 8];'),
        (106, 116, '''        BeBuffer::new().extend([65536u32, 4 << 16, 0])
            .extend([0u16, 1, 0, 60, 0, 410])
            .extend([2u16, 2, 0, 64, 0x8000, 420])
            .extend([5u16, 3, 0, 72, 0xC002, 430])
            .extend([8u16, 1, 0, 84, 0, 440])
            .extend([2u16, 411, 1, 421, 5, 422, 1, 431, 2, 432, 7, 433, 6, 441])'''),
    ])
    _edit(files, 'src/tables/ltag.rs', 'da40f17ecedba7bba21cb53732d77fbe38549d0a16de9f3a857ac232df1f381d', [
        (37, 45, '''        let buf = BeBuffer::new().extend([1u32, 0, 3])
            .extend([24u16, 2, 26, 5, 31, 3])
            .extend(b"dept-BRfil".iter().copied());
        let expected_tags = [(0, "de"), (1, "pt-BR"), (2, "fil")];'''),
        (49, 51, '''        for (idx, tag) in expected_tags {
            assert_eq!(ltag.index_for_tag(tag), Some(idx));
        }'''),
    ])


def _glyph_samples(files):
    # Three variable-length groups, a branch and two fixed pushes.
    stream = [181, 11, 12, 13, 14, 15, 16, 75, 176, 21, 80, 88]
    expected = ['PUSHB[5] 11 12 13 14 15 16', 'MPPEM', 'PUSHB[0] 21', 'LT', 'IF']
    for n, op, label in [(35, 27, 'ELSE'), (41, 89, 'EIF'), (31, 43, 'CALL')]:
        values = [(n * k + 17) % 256 for k in range(n)]
        stream.extend([64, n, *values, op])
        expected.extend(['NPUSHB ' + ' '.join(map(str, values)), label])
    lines = ['        let bytecode = [']
    for i in range(0, len(stream), 16):
        lines.append('            ' + ', '.join(map(str, stream[i:i+16])) + ',')
    lines.extend(['        ];', '        let expected = ['])
    lines.extend('            "' + s + '",' for s in expected)
    lines.append('        ];')
    _edit(files, 'src/tables/glyf/bytecode/decode.rs',
          '9291d2eecb5bee79a39c41bf3ccd8df0a5a5379262a0702f9448188d1377956f', [(142, 183, '\n'.join(lines))])


def _kern_samples(files):
    # Small class matrices, with nonzero glyph bases, repeated classes and gaps.
    def table(left, right, base):
        rows = [0, 1, 2, 1, 0, 2, 1, 2]
        cols = [2, 1, 0, 1, 2, 1, 0, 2, 1]
        left_offset = 16 + 3 * 3 * 2
        right_offset = left_offset + 4 + len(rows) * 2
        end = right_offset + 4 + len(cols) * 2
        data = pack('>I6H', end, 2, 0, 6, left_offset, right_offset, 16)
        data += pack('>9h', 0, 0, 0, 0, -base, base, 0, base + 1, -base - 1)
        data += pack('>10H', left, 8, *(16 + 6 * row for row in rows))
        return data + pack('>11H', right, 9, *(2 * col for col in cols))

    first = pack('>I9H', 22, 0, 0, 1, 6, 0, 0, 11, 12, 9)
    data = pack('>II', 65536, 3) + first + table(31, 57, 17) + table(301, 507, 25)
    fixture = ['    const KERN_FORMAT_2: &[u8] = &[']
    for i in range(0, len(data), 16):
        fixture.append('        ' + ', '.join(map(str, data[i:i+16])) + ',')
    fixture.append('    ];')
    _edit(files, 'src/tables/kern.rs', '603f4ea29c436c49155af0d9837fe33187a007bb4412f9f0a9704039d5e4a1c8', [
        (278, 280, '        // Left classes select rows relative to the subtable.\n\n'),
        (287, 288, '        // Right classes are column offsets in bytes.\n'),
        (432, 485, '''        for (index, left, right, delta) in [(1, 31, 57, 17), (2, 301, 507, 25)] {
            let mut cases = Vec::new();
            for row in 0..8 {
                let v = match row {
                    1 | 3 | 6 => delta,
                    2 | 5 | 7 => -delta - 1,
                    _ => 0,
                };
                for (col, value) in [-v, v, 0, v, -v, v, 0, -v, v].into_iter().enumerate() {
                    cases.push((left + row, right + col as u32, -value));
                }
            }
            check_format_2(&subtables[index], &cases);
        }'''),
        (501, 581, '\n'.join(fixture)),
    ])


def _type1_samples(files):
    # Compare length and a stable FNV-1a checksum instead of embedding
    # serialized glyphs, dictionary samples, or their formatted SVG paths.
    path = 'src/ps/type1.rs'
    raw = files[path]
    expected = '9cbfe57589e4bf94e7b45c775ca8f3f7b8b2c44ee29d41510097d24ab8d9fbbc'
    if sha256(raw).hexdigest() != expected:
        raise ValueError('Different Type 1 test input')

    def fingerprint(data):
        result = 14695981039346656037
        for byte in data:
            result = ((result ^ byte) * 1099511628211) % (1 << 64)
        return f'({len(data)}, {result}u64)'

    def array(name, entries):
        values = ',\n            '.join(map(fingerprint, entries))
        return f'        let {name} = [\n            {values},\n        ];'

    def vectors(first, last):
        return [bytes(map(int, re.findall(rb'[0-9]+', line))) for line in raw.splitlines()[first - 1:last]]

    base, private = re.findall(rb'const EXPECTED_PREFIX: &str = r#"(.*?)"#;', raw, re.S)
    paths = re.findall(rb'"(M[0-9][^"]+)"', raw)
    _edit(files, path, expected, [
        (1514, 1517, '''            b"00112233445566778899AABBCCDDEEFF",
            &[0, 17, 34, 51, 68, 85, 102, 119, 136, 153, 170, 187, 204, 221, 238, 255],'''),
        (1524, 1527, r'''            b"0011 2233445566\n778899AAB\tBCCD     DEEFF",
            &[0, 17, 34, 51, 68, 85, 102, 119, 136, 153, 170, 187, 204, 221, 238, 255],'''),
        (1533, 1533, '        check_hex_decode(b"0011.2233445566778899AABBCCDDEEFF", &[0, 17]);'),
        (1538, 1538, '        check_hex_decode(b"ABC", &[171, 192]);'),
        (1549, 1552, '''        let pfa = font_test_data::type1::NOTO_SERIF_REGULAR_SUBSET_PFA;
        let pos = find_eexec_data(pfa).unwrap();
        let cipher = decode_hex(pfa[pos..].iter().copied()).take(16).collect::<Vec<_>>();'''),
        (1603, 1619, '''    fn sample(bytes: &[u8]) -> (usize, u64) {
        let sum = bytes.iter().fold(14695981039346656037u64, |h, b| {
            (h ^ u64::from(*b)).wrapping_mul(1099511628211)
        });
        (bytes.len(), sum)
    }

    fn check_noto_serif_base(base: &[u8]) {
        assert_eq!(sample(&base[..%d]), %s);''' % (len(base), fingerprint(base))),
        (1623, 1632, f'        assert_eq!(sample(&private[..{len(private)}]), {fingerprint(private)});'),
        (1843, 1850, array('expected_subrs', vectors(1845, 1849))),
        (1859, 1859, '                assert_eq!(sample(subr), expected);'),
        (1923, 1934, array('expected_charstrings_prefix', vectors(1925, 1933))),
        (1937, 1937, '            assert_eq!(sample(&charstring[..expected.0]), expected);'),
        (2145, 2154, array('expected_eval_prefix', paths)),
        (2161, 2161, '            assert_eq!(sample(&commands.to_svg().as_bytes()[..expected_prefix.0]), *expected_prefix);'),
    ])



def _specification_quotes(files):
    # Retain links and line numbering. Replace quotations with the rule used here.
    edits = {
        'tables/hdmx.rs': [(129, 129, '        // Records include padding.')],
        'tables/instance_record.rs': [(54, 55, '            // The sentinel suppresses the name.')],
        'tables/variations.rs': [
            (288, 290, '                // Two-byte counts carry a tag in bit 15.'),
            (1456, 1457, '        // Clamp to the final entry per the specification.'),
        ],
        'ps/num.rs': [(357, 359, '        // Exercise both lengths of the real-number terminator.')],
        'ps/cff/index.rs': [(197, 201, '    // The first object starts at offset 1.')],
        'ps/cff/stack.rs': [
            (8, 9, '/// Allow 513 operands for CFF2.'),
            (240, 241, '    /// Reconstruct the sequence by adding each delta to its predecessor.'),
        ],
    }
    for path, spans in edits.items():
        path = 'src/' + path
        lines = files[path].splitlines(keepends=True)
        for start, end, comment in spans:
            block = lines[start - 1:end]
            if not all(line.lstrip().startswith(b'//') for line in block) or b'"' not in block[0]:
                raise ValueError('Different font specification quote ' + path)
            lines[start - 1:end] = [comment.encode() + b'\n'] + [b'\n'] * (end - start)
        files[path] = b''.join(lines)


def reduce_optional(name, files):
    if name == SHADER:
        files[SHADER_FILE] = shader(files[SHADER_FILE])
    elif name == FONT:
        _lookup_samples(files)
        _glyph_samples(files)
        _kern_samples(files)
        _type1_samples(files)
        _specification_quotes(files)
    else:
        raise ValueError('Unknown sample projection')
