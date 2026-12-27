"""Reconcile color, codec and arithmetic contributions in two pinned editor pairs."""
import argparse
import json
from pathlib import Path
import re
import struct
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from editor_terms import CONTROL_RECEIPTS, GUI, NOTICES_DIR, REVISION, ROOT, WIX_TEXT_REVISION
from editor_terms import compiler_receipt, section, strings
from license_review import EDITOR, NOTICES, UNKNOWN, archive, digest, encode, receipt, require


# Compare the actual target libraries, including inputs omitted by feature guards.
SOURCES = {
    'color v0.3.3': 'x11_colors flags colorspace',
    'crc32fast v1.5.5': 'table',
    'dpi v0.1.2': 'lib libm',
    'fdeflate v0.3.7': 'tables decompress',
    'image v0.25.10': 'lib codecs/jpeg/transform codecs/png codecs/bmp/encoder',
    'libm v0.2.16': 'math/acosh math/asinh math/log math/log1p math/rint math/generic/rint',
    'miniz_oxide v0.9.1': 'inflate/core deflate/stream',
    'moxcms v0.8.1': 'defaults xyy profile',
    'png v0.18.1': 'filter/mod filter/paeth filter/simd',
    'simd-adler32 v0.3.10': 'imp/mod imp/neon imp/avx2 imp/sse2 imp/ssse3',
}
CREDITS = ['data-followup.md', 'data-supplement.md', 'ports-supplement.md', 'rust-runtime-credits.txt',
           'simd-adler32-0.3.10-Chromium-header', 'simd-adler32-0.3.10-Chromium-BSD']
REPORTS = {
    REVISION: ('b234c35a107c897b4f678d5319b21537d1d7785b71f00df355761fb766e2c400',
               '139fd94294d7fa7c107fd99be9240e85615c93424920f2194aca21acd11ecb76'),
    WIX_TEXT_REVISION: ('dc3a37edc96893e1dc648bb2158aaeb030cae05c4694dc0c727799fc170abc29',
                        '442cdec84a38961733bb4df61748cc30db8be25bf2db6740a8bb4c8167f50421'),
}


def code_symbols(image, start, count, text_index, text_size):
    """Read only functions in the editor code section, ignoring data and auxiliary records."""
    names = start + 18 * count
    require(0 < start < names <= len(image) - 4, 'Truncated COFF symbols')
    size, = struct.unpack_from('<I', image, names)
    require(4 <= size <= len(image) - names, 'Truncated COFF strings')
    cursor = start
    while cursor < names:
        key, offset, index, kind, _, aux = struct.unpack_from('<8sIhHBB', image, cursor)
        cursor += 18 * (1 + aux)
        require(cursor <= names, 'Truncated auxiliary entry')
        if index != text_index or kind != 0x20:
            continue
        require(offset < text_size, 'Function outside editor code')
        if key.startswith(bytes(4)):
            pos = int.from_bytes(key[4:], 'little')
            require(4 <= pos < size, 'Invalid COFF function name offset')
            end = image.find(b'\0', names + pos, names + size)
            require(end > names + pos, 'Unterminated COFF function name')
            key = image[names + pos:end]
        yield key.rstrip(b'\0').decode('ascii'), offset


def functions(image, target, label):
    """Match the named Rust instances by their defined code addresses in the installed images."""
    _, pos, code = section(image, target, b'.text')
    pe, = struct.unpack_from('<I', image, 60)
    start, count, header = struct.unpack_from('<IIH', image, pe + 12)
    require(image[pe + 24 + header:pe + 32 + header] == b'.text\0\0\0', 'Unexpected code section order')
    entries = [(s, pos + n) for s, n in code_symbols(image, start, count, 1, len(code)) if s.startswith('_R')]
    groups = {
        'colorFlags': r'_5color5flagsNt\w+_5FlagsNt.*5Debug3fmt',
        'velloColorDebug': r'_5color7dynamic12DynamicColor.*5Debug3fmtCs\w+_9vello_cpu',
        'oklab': r'_5color10colorspaceNt\w+_5OklabNt\w+_10ColorSpace16from_linear_srgb',
        'bmp': r'_5image6codecs3bmp7encoder18written_pixel_info',
        'imagePng': r'_5image6codecs3pngI.*10PngDecoderI.*11with_limitsB\w+_',
        'arboardPng': r'_5image6codecs3pngI.*10PngDecoderI.*11with_limitsCs\w+_7arboard',
        'paeth': r'_3png6filter5paeth8unfilter',
        'deflate': r'_11miniz_oxide7deflate6stream7deflate',
        'inflate': r'_8fdeflate10decompress17decompress_to_vec',
        'colorProfile': r'_6moxcms7profileNt\w+_12ColorProfile10rgb_to_xyz',
        'acosh': r'_4libm4math5acosh5acosh', 'asinh': r'_4libm4math5asinh5asinh',
        'log1p': r'_4libm4math5log1p5log1p',
    }
    if label == 'x64':
        groups.update(rint=r'_4libm4math4rint4rint', rintf=r'_4libm4math4rint5rintf')
    simd = ['sse2', 'ssse3', 'avx2'] if label == 'x64' else ['neon']
    for name in simd:
        groups[name] = f'_12simd_adler323imp{len(name)}{name}3imp6update'
    out = {}
    for key, pattern in groups.items():
        matches = [(s, n) for s, n in entries if re.search(pattern + '$', s)]
        require(len(matches) == 1, 'Expected one defined editor function for ' + key)
        symbol, offset = matches[0]
        out[key] = dict(symbol=symbol, offset=offset)
    require(len({v['offset'] for v in out.values()}) == len(groups), 'Aliased editor code addresses')
    return out


def tables(files, image, target):
    """Compare complete ordered arrays and their initialized offsets without executing code."""
    addr, pos, data = section(image, target)
    names = re.findall(r'^    "(\w+)",', files['color/x11_colors'], re.M)
    require(len(set(names)) == len(names) == 142, 'Different CSS palette')
    offset = strings(data, addr, names)
    out = {'cssNames': dict(entries=len(names), offset=pos + offset, namesSha256=digest(encode(names)))}
    for path, name, count in [('crc32fast/table', 'CRC32_TABLE', 4096),
                              ('fdeflate/tables', 'FIXED_LITLEN_TABLE', 512),
                              ('fdeflate/tables', 'FIXED_DIST_TABLE', 32)]:
        definition = files[path].split(name + ':', 1)[1].split(' = [', 1)[1].split('];', 1)[0]
        values = [int(x, 0) for x in re.findall(r'0x[0-9a-fA-F]+|[0-9]+', definition)]
        require(len(values) == count, 'Different source table ' + name)
        raw = struct.pack(f'<{count}I', *values)
        require(data.count(raw) == 1, 'Missing or repeated table ' + name)
        out[name] = dict(entries=count, offset=pos + data.index(raw), sha256=digest(raw))
    return out


def selections(label, features):
    """Distinguish source-kit grants from terms on the identified emitted portions."""
    require(features['image'] == ['bmp', 'png'] and 'unstable' not in features['png']
            and 'std' in features['dpi'] and 'nightly' not in features['simd-adler32'],
            'Recheck conditional editor sources')
    require(label in ('x64', 'arm64'), 'Wrong editor architecture')
    arm = label == 'arm64'
    return dict(cssNames='MIT AND LicenseRef-W3C-2023', oklab='MIT', imageBmpPng='MIT',
                pngPaeth='MIT', deflateAndCrc='MIT', libmLogarithms='MIT AND SunPro',
                simdAdler='MIT AND BSD-3-Clause' if arm else 'MIT',
                moxcms='BSD-3-Clause AND MIT',
                sourceOnly=['image JPEG transform (IJG)', 'png unstable SIMD (libpng-2.0)',
                            'miniz_oxide inflate coverage tests (Zlib)', 'dpi no_std libm port (MIT)',
                            *([] if arm else ['simd-adler32 Chromium NEON port (BSD-3-Clause)'])])


def white_points(source, data):
    """Repeat the const XyY calculation for the four specified temperatures, not a symbol search."""
    temps = re.findall(r'const WHITE_POINT_(\w+): XyY = white_point_from_temperature\((\d+)\);', source)
    require(len(temps) == 4, 'Different white point inputs')
    evidence = {}
    for name, value in temps:
        t = float(value)
        require(4000 < t <= 7000, 'Different temperature branch')
        x = -4.6070 * (1e9 / (t*t*t)) + 2.9678 * (1e6 / (t*t)) + 0.09911 * (1e3 / t) + 0.244063
        y = -3.0 * (x*x) + 2.870 * x - 0.275
        reciprocal = 1.0 / y
        xyz = (x * reciprocal, 1.0, (1.0 - x - y) * reciprocal)
        evidence[name] = dict(kelvin=int(t), completeTriples=data.count(struct.pack('<ddd', *xyz)),
                              xMatches=data.count(struct.pack('<d', xyz[0])),
                              zMatches=data.count(struct.pack('<d', xyz[2])))
    return evidence


def source_files():
    """Keep the original reviewed sources, including the code excluded from both target graphs."""
    files = {key.split()[0] + '/' + name: (ROOT / GUI / key.replace(' v', '-') / 'src' / (name + '.rs')).read_bytes()
             for key, names in SOURCES.items() for name in names.split()}
    hashes = {k: digest(v) for k, v in files.items()}
    require(digest(encode(hashes)) == '3e5ab39d85029a5fd40d01c28a15fa0ee73c00ab36945ab9107972b8de4e0d0f',
            'Check changed editor sources and guards')
    return {k: v.decode() for k, v in files.items()}, hashes


def source_ranges(files, packages, grants):
    """Match the two original Sun forms to actual selected Cargo ranges and runtime text."""
    out = {}
    row = packages['libm v0.2.16']
    for name in ['math/log', 'math/log1p']:
        raw = files['libm/' + name].encode()
        source = row['sourceAttributions']['src/' + name + '.rs']
        part = source['ranges'][1]
        text = raw[part['start']:part['start'] + part['bytes']]
        path = 'source-notices/' + part['sha256'] + '.txt'
        lines = b''.join(raw.splitlines(keepends=True)[3:9])
        require(source['sha256'] == digest(raw) and lines in text and digest(text) == part['sha256']
                and path in row['notices'] and grants[path] == text and lines in grants[NOTICES_DIR + 'rust-runtime-credits.txt'],
                'Missing original Sun notice for ' + name)
        out[name] = dict(member=path, linesFourToNineSha256=digest(lines))
    return out


def review_target(label, payload, prior, link, files, revision):
    prefix = 'immich-folder-watch-windows-' + label
    with archive(payload) as outer, archive(outer.read(prefix + '.zip')) as inner:
        image, compiler_raw, notices = [inner.read(prefix + '/' + n) for n in (EDITOR, receipt(EDITOR), NOTICES)]
    compiler = compiler_receipt(compiler_raw, revision, label)
    target = compiler['target']
    require(digest(image) == compiler['gnullvm']['replaySha256'] == link['imageSha256'] == prior['openFiles'][EDITOR]
            and digest(notices) == link['noticesSha256'] == prior['openFiles'][NOTICES], 'Different editor inputs')
    units = compiler['compilerUnits']['units']
    features = {u['package'].split()[0]: u['features'] for u in units if u['package'] in SOURCES
                and 'lib' in u['kinds'] and target in u['compiledFor']}
    require(len(features) == len(SOURCES), 'Missing editor library')
    with archive(notices) as texts:
        manifest = json.loads(texts.read('manifest.json'))
        packages = manifest['packages']
        grants = {}
        for name in CREDITS:
            path = NOTICES_DIR + name
            grants[path] = texts.read(path)
            require(digest(grants[path]) == manifest['notices'][path]
                    and grants[path] == (ROOT / 'rust/audit/notices' / name).read_bytes(), 'Different credits ' + name)
        for key in SOURCES:
            decision = prior['sourceDecisions'][key]
            require(packages[key]['archiveSha256'] == decision.get('archiveSha256', decision.get('upstreamSha256')),
                    'Different source archive ' + key)
            for path in packages[key]['notices']:
                text = texts.read(path)
                require(digest(text) == manifest['notices'][path], 'Different notice ' + path)
                grants[path] = text
        sun = source_ranges(files, packages, grants)
    w3c = grants[NOTICES_DIR + 'data-supplement.md'].split(b'### LicenseRef-W3C-2023\n\n```text\n')[1].split(b'```')[0]
    require(digest(w3c) == '7f867ac2bf3086585c6038526c243fe7c60598043efc437565da7ca2911b945d',
            'Different W3C software and document terms')
    mapped = link['codeEvidence']['directContributors']['cargo']
    require(mapped['miniz_oxide v0.8.9']['mappedRustCodeBytes'] == 0
            and mapped['miniz_oxide v0.9.1']['mappedRustCodeBytes'] > 0, 'Different miniz_oxide inputs')
    return dict(imageSha256=digest(image), noticesSha256=digest(notices), receiptSha256=digest(compiler_raw),
                target=target, libraryFeatures=features, directInputs={k: mapped[k] for k in SOURCES},
                functions=functions(image, target, label), tables=tables(files, image, target),
                whitePoints=white_points(files['moxcms/defaults'], section(image, target)[2]),
                observedNotices=len(grants), noticesDigest=digest(encode({k: digest(v) for k, v in grants.items()})),
                sunNotices=sun, hasExtractedLicensingInfos=[dict(licenseId='LicenseRef-W3C-2023',
                                                               extractedText=w3c.decode())],
                portions=selections(label, features), licenseConcluded=UNKNOWN)


def compare(archives, reports, revision):
    """Bind the supplemental findings to the existing MSI readback and original editor links."""
    raw, links = [(reports / n).read_bytes() for n in ('review.json', 'editor-links.json')]
    review_sha, links_sha = REPORTS[revision]
    require(digest(raw) == review_sha and digest(links) == links_sha, 'Different MSI review or editor links')
    prior, link = json.loads(raw), json.loads(links)
    require(prior['revision'] == link['revision'] == revision, 'Different editor report revisions')
    files, hashes = source_files()
    pins = (ROOT / f'docs/rust/candidate-{revision[:8]}.sha256').read_text().splitlines()
    result = {}
    for label in CONTROL_RECEIPTS[revision]:
        name = f'windows-payload-{label}-{revision}.zip'
        payload = (archives / name).read_bytes()
        require(digest(payload) + '  ' + name in pins, 'Different editor payload')
        result[label] = review_target(label, payload, prior['targets'][label], link['targets'][label], files, revision)
    return dict(revision=revision, targets=result, sources=hashes, reviewSha256=review_sha,
                editorLinksSha256=links_sha, distributionApproved=False)


def check_link(row, work):
    """Optionally require the rebuilt link map to confirm every observed COFF location."""
    target = row['target']
    build = work / 'target' / target / 'release/build'
    image = (build.parent / EDITOR).read_bytes()
    require(digest(image) == row['imageSha256'], 'Different rebuilt image')
    address, offset, _ = section(image, target, b'.text')
    pe, = struct.unpack_from('<I', image, 60)
    base, = struct.unpack_from('<Q', image, pe + 48)
    symbols = {v['symbol']: v['offset'] for v in row['functions'].values()}
    with (work / (target.split('-')[0] + '-desktop/link.map')).open() as stream:
        for line in stream:
            if '.rcgu.o:(.text' not in line:
                continue
            rva, length, _, member = line.split()
            symbol = member[:-1].split('$')[-1]
            if symbol in symbols:
                require(int(length, 16) > 0 and int(rva, 16) + base - address + offset == symbols.pop(symbol),
                        'Different mapped address for ' + symbol)
    require(not symbols, 'Missing mapped editor functions ' + str(sorted(symbols)))
    for key, wanted, excluded in [
            ('image v0.25.10', 'src/codecs/png.rs', 'src/codecs/jpeg/'),
            ('png v0.18.1', 'src/filter/paeth.rs', 'src/filter/simd.rs'),
            ('dpi v0.1.2', 'src/lib.rs', 'src/libm.rs')]:
        unit = row['directInputs'][key]['library'].removeprefix('lib').removesuffix('.rlib')
        crate, version = key.split(' v')
        dep = build / crate / unit.split('-')[-1] / 'out' / (unit + '.d')
        check_rule(dep.read_text(), crate + '-' + version, wanted, excluded)


def check_rule(text, name, wanted, excluded):
    """Only parse the first make rule in the fixed-path build tree."""
    prefix = '/' + name + '/'
    paths = text.splitlines()[0].split(': ', 1)[1].split()
    require(all(prefix in f for f in paths) and any(f.endswith(prefix + wanted) for f in paths)
            and not any(prefix + excluded in f for f in paths), 'Review editor dependencies for ' + name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('reports', type=Path)
    parser.add_argument('--revision', choices=REPORTS, default=REVISION)
    parser.add_argument('--check-link', nargs=2, action='append', metavar=('LABEL', 'GNU_BUILD'),
                        help='Also verify a rebuilt x64 or arm64 link and three rustc dependency files')
    args = parser.parse_args()
    result = compare(args.archives, args.reports, args.revision)
    for label, work in args.check_link or []:
        check_link(result['targets'][label], Path(work))
    sys.stdout.buffer.write(encode(result))
