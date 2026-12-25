"""Reconcile generated HTTP and certificate tables and scoped grants in both Windows workers."""
import argparse
import json
from pathlib import Path
import re
import struct
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import payload
from editor_portions import code_symbols
from editor_terms import section
from license_review import NOTICES, UNKNOWN, WORKER, archive, checked, digest, encode, receipt, require
from worker_portions import ARCH, REVIEWS, ROOT, VENDOR, reports_for, source_files

HTTP = 'http v1.5.0'
PKI = 'rustls-webpki v0.103.17'
VERIFY = 'rustls-platform-verifier v0.7.1'
ENCODING = 'encoding_rs v0.8.44'
TOWER = 'tower-http v0.6.11'
ADLER = 'simd-adler32 v0.3.10'
SHA = 'sha2 v0.11.1'
WIDTH = 'unicode-width v0.2.3'
CHANNEL = 'futures-channel v0.3.34'
UTIL = 'futures-util v0.3.34'
SITES = {
    WIDTH: {'src/gen/lookup.rs': [(32, 21), (38, 25)]},
    CHANNEL: {'src/oneshot.rs': [(130, 13)]},
    UTIL: {'src/future/future/map.rs': [(58, 49), (62, 17)], 'src/future/ready.rs': [(32, 35)],
           'src/future/select.rs': [(106, 25), (111, 42)], 'src/future/try_future/try_flatten.rs': [(61, 42)]},
    'smallvec v1.16.6': {'src/lib.rs': [(368, 54), (387, 46), (1393, 14), (2033, 9)]},
    'tokio-rustls v0.26.6': {'src/client.rs': [(349, 13), (363, 17)], 'src/common/handshake.rs': [(66, 18)],
                             'src/common/mod.rs': [(288, 51)]},
}
CREDITS = ('portable-source-credits.md', 'data-supplement.md',
           'ports-followup.md', 'accesskit-Chromium-BSD', 'ports-supplement.md', 'native-supplement.md',
           'simd-adler32-0.3.10-Chromium-BSD', 'simd-adler32-0.3.10-Chromium-header')


def pointers(data, base, words, *, slices=False):
    """Match all pointers, including null slots and the lengths of Rust byte slices."""
    anchor = max(words, key=len, default=b'')
    require(anchor, 'Empty reference table')
    stride = 16 if slices else 8
    found = []
    for value in re.finditer(re.escape(anchor), data):
        for ptr in re.finditer(re.escape(struct.pack('<Q', base + value.start())), data):
            start = ptr.start() - stride * words.index(anchor)
            if start < 0 or start + len(words) * stride > len(data):
                continue
            for i, word in enumerate(words):
                pos = start + i * stride
                address, = struct.unpack_from('<Q', data, pos)
                offset = address - base
                if slices and struct.unpack_from('<Q', data, pos + 8)[0] != len(word):
                    break
                if not word:
                    if address:
                        break
                elif not 0 <= offset <= len(data) - len(word) or data[offset:offset+len(word)] != word:
                    break
            else:
                found.append(start)
    return sorted(found)


def offsets(data, text, count, pos):
    matches = [pos + m.start() for m in re.finditer(re.escape(text), data)]
    require(text and len(matches) == count, 'Different worker table count')
    return matches


def character_map(source, name):
    marker = name + b': [u8; 256] = ['
    require(source.count(marker) == 1, 'Expected one HTTP character map')
    body = source.split(marker)[1].split(b'];')[0]
    body = re.sub(rb'//[^\n]*', b'', body)
    body = re.sub(rb"b'(\\'|.)'", lambda m: str(m[1][-1]).encode(), body)
    result = bytes(int(x) for x in body.split(b',') if x.strip())
    require(len(result) == 256, 'Different HTTP character map')
    return result


def http_tables(files, base, pos, data):
    status = files['src/status.rs']
    headers = files['src/header/name.rs']
    uri = files['src/uri/mod.rs']
    codes = {int(code): text for code, text in re.findall(rb'^    \((\d+), \w+, "([^"]+)"\);', status, re.M)}
    reasons = [codes.get(i, b'') for i in range(100, 512)]
    names = re.findall(rb'^    \(\w+, \w+, b"([^"]+)"\);', headers, re.M)
    digits = b''.join(str(i).encode() for i in range(100, 1000))
    require(digits in status.replace(b'\\\n', b'') and len(names) == len(set(names)) == 81
            and len(codes) == sum(map(bool, reasons)) == 62, 'Changed HTTP inputs')
    reason_refs = pointers(data, base, reasons)
    header_refs = pointers(data, base, names)
    require(len(reason_refs) == 1 and len(header_refs) == 2, 'Changed HTTP pointer tables')
    # The RFC quotation is in rustdoc, outside the parser and the character map.
    excerpt = uri.splitlines()[55:66]
    require(len(excerpt) == 11 and all(s.startswith(b'/// >') for s in excerpt)
            and all(s[6:] not in data for s in excerpt if len(s) > 25), 'Review HTTP excerpt')
    return dict(statusDigits=offsets(data, digits, 1, pos), reasons=len(codes), slots=len(reasons),
                reasonPointers=pos + reason_refs[0], reasonLengths=offsets(data, bytes(map(len, reasons)), 1, pos),
                names=len(names), headerPointers=[pos + x for x in header_refs],
                headerLengths=offsets(data, bytes(map(len, names)), 3, pos),
                uriMap=offsets(data, character_map(uri, b'URI_CHARS'), 1, pos),
                headerMap=offsets(data, character_map(headers, b'HEADER_CHARS'), 2, pos),
                h2Map=offsets(data, character_map(headers, b'HEADER_CHARS_H2'), 0, pos))


def webpki(files, base, pos, data):
    paths = re.findall(rb'include_bytes!\("(data/distrusted/.+?)"\)', files['src/verify_cert.rs'])
    rows = {'src/' + path.decode(): files['src/' + path.decode()] for path in paths}
    require(len(paths) == len(rows) == 8 and all(len(v) == 118 for v in rows.values()),
            'Changed certificate data')
    refs = pointers(data, base, list(rows.values()), slices=True)
    require(len(refs) == 1, 'Different certificate pointers')
    lines = files['src/subject_name/dns_name.rs'].splitlines()
    require(lines[533:535] == [b'#[cfg(test)]', b'mod tests {'] and b'wwW.tESt.fr' in lines[642]
            and b'*.example.com would match' in lines[770], 'Changed DNS test boundary')
    return dict(sliceTable=pos + refs[0], dnsTestGuard=534,
                records={k: dict(sha256=digest(v), offset=offsets(data, v, 1, pos)[0]) for k, v in rows.items()})


def encoding_guards(files):
    locations = {}
    marker = b'publicdomain/zero/1.0/'
    guard = b'#[cfg(all(test, feature = "alloc"))]\nmod tests {'
    for name, body in files.items():
        if marker not in body:
            continue
        if name == 'src/lib.rs':
            require(b'#[cfg(test)]\nmod test_labels_names;' in body and guard in body.split(marker)[0],
                    'Changed encoding_rs test guard')
        else:
            require(body.split(marker)[1].lstrip().startswith(guard), 'Changed decoder test guard')
        locations[name] = body[:body.index(guard)].count(b'\n') + 1
    require(len(locations) == 14 and 'src/test_labels_names.rs' not in files, 'Different test inputs')
    return locations


def functions(label, target, image):
    _, pos, code = section(image, target, b'.text')
    pe, = struct.unpack_from('<I', image, 60)
    start, count, header = struct.unpack_from('<IIH', image, pe + 12)
    require(image[pe + 24 + header:pe + 32 + header] == b'.text\0\0\0', 'Unexpected code section order')
    entries = [(s, pos + n) for s, n in code_symbols(image, start, count, 1, len(code)) if s.startswith('_R')]
    groups = ['_4http3uriNtB2_3Uri11from_shared', '_4http6statusNtB2_10StatusCode16canonical_reason',
              '_4http6header4name9parse_hdr', '_4http6header4nameNtB5_14StandardHeader10from_bytes',
              '_6webpki12subject_name8dns_name16verify_dns_names', '_4sha26sha25611compress256',
              '_24rustls_platform_verifier12verification7windowsNtB5_16CertificateStore3new',
              '_24rustls_platform_verifier12verification7windowsNtB5_9CertChain19verify_chain_policy',
              '_24rustls_platform_verifier12verification7windows.*18ServerCertVerifier18verify_server_cert',
              '_10tower_http15follow_redirect6policy6Policy.*8redirect',
              '_12simd_adler323imp4' + ('sse2' if label == 'x64' else 'neon') + '3imp6update']
    result = {}
    for pattern in groups:
        matches = [(s, offset) for s, offset in entries if re.search(pattern + '$', s)]
        require(len(matches) == 1, 'Unexpected worker entry for ' + pattern)
        symbol, offset = matches[0]
        result[symbol] = offset
    require(len(set(result.values())) == len(groups), 'Aliased worker entries')
    return result


def retained_locations(label, files, base, pos, data):
    """Match all four fields in Rust panic locations for crates with no direct text in the map."""
    prefix = '/ifw/source/rust/../' + VENDOR if label == 'x64' else '/ifw/vendor'
    result = {}
    for key, sites in SITES.items():
        paths = dict(sites)
        if key == UTIL and label == 'x64':
            paths['src/sink/feed.rs'] = [(39, 37)]
        for path, coords in paths.items():
            short = key.replace(' v', '-') + '/' + path
            name = (prefix + '/' + short).encode()
            lines = files[key][path].splitlines()
            for line, column in coords:
                require(0 < column <= len(lines[line-1]), 'Invalid source coordinate')
                matches = []
                for item in re.finditer(re.escape(name), data):
                    raw = struct.pack('<QQII', base + item.start(), len(name), line, column)
                    matches.extend(pos + m.start() for m in re.finditer(re.escape(raw), data))
                require(matches, 'Missing worker location in ' + short)
                result[f'{short}:{line}:{column}'] = matches
    return result


def width_tables(source, pos, data):
    result = {}
    for name, size in [('WIDTH_ROOT', 256), ('WIDTH_MIDDLE', 1280), ('WIDTH_LEAVES', 6016)]:
        body = source.split(b'static ' + name.encode() + b':', 1)[1].split(b'([', 1)[1].split(b']);', 1)[0]
        raw = bytes(int(v, 16) for v in re.findall(b'0x[0-9A-Fa-f]+', body))
        require(len(raw) == size, 'Changed Unicode width table')
        result[name] = dict(bytes=size, offset=offsets(data, raw, 1, pos)[0], sha256=digest(raw))
    return result


def grants(credits, manifest, packages):
    """Check all licensed documents and source ranges for the selected crates."""
    found = {}
    for name in CREDITS:
        path = 'repository/rust/audit/notices/' + name
        raw = credits.read(path)
        require(raw == (ROOT / 'rust/audit/notices' / name).read_bytes(), 'Different worker supplement')
        found[path] = digest(raw)
    for key in packages:
        row = manifest['packages'][key]
        vendor = ROOT / VENDOR / key.replace(' v', '-')
        for path in row['notices']:
            raw = credits.read(path)
            if path.startswith('crates/'):
                require(raw == (vendor / path.split('/', 2)[2]).read_bytes(), 'Changed crate text')
            found[path] = digest(raw)
        for name, source in row['sourceAttributions'].items():
            data = checked(vendor / name, source['sha256'])
            for item in source['ranges']:
                path = 'source-notices/' + item['sha256'] + '.txt'
                start = item['start']
                require(path in row['notices'] and found[path] == item['sha256']
                        and data[start:start + item['bytes']] == credits.read(path), 'Wrong worker attribution')
    require(all(manifest['notices'][path] == sha for path, sha in found.items()), 'Different notice index')
    require(digest(encode(found)) == 'a5867b1277e396cb7e24425663f33bd2a295638771e360a6f20ac2c84807578b',
            'Changed worker grants')
    return found


def check_compiler(image, compiler, revision, machine, cargo, expected):
    """Require the entire receipt for this revision, even if a different build produced the same image."""
    require(compiler['revision'] == revision and compiler['target'] == machine
            and digest(image) == compiler['sha256'] == compiler['gnullvm']['replaySha256']
            == cargo['workerSha256'] == expected
            and digest(encode(compiler)) == cargo['compilerSha256'],
            'Requalify changed worker or compiler inputs')


def check_delivery(inventory, notices, paired):
    require(inventory['msiSha256'] == paired['msiSha256']
            and digest(notices) == paired['openFiles'][NOTICES], 'Different worker installer or notices')


def target(label, revision, portable, inventory, baseline, cargo):
    prefix = 'immich-folder-watch-windows-' + label
    with archive(portable) as package:
        parts = {k: package.read(prefix + '/' + k) for k in (WORKER, receipt(WORKER), NOTICES)}
    check_delivery(inventory, parts[NOTICES], baseline)
    image = parts[WORKER]
    compiler = json.loads(parts[receipt(WORKER)])
    machine = ARCH[label] + '-pc-windows-gnullvm'
    check_compiler(image, compiler, revision, machine, cargo, baseline['openFiles'][WORKER])
    arm = label == 'arm64'
    terms = {HTTP: 'MIT', PKI: 'LicenseRef-webpki-plural', VERIFY: 'MIT AND BSD-3-Clause',
             TOWER: 'MIT', ENCODING: 'MIT AND BSD-3-Clause', SHA: 'MIT AND Apache-2.0' if arm else 'MIT',
             ADLER: 'MIT AND BSD-3-Clause' if arm else 'MIT'}
    terms.update({k: 'MIT' if k == CHANNEL else baseline['sourceDecisions'][k]['terms'] for k in SITES})
    files = {k: source_files(k, cargo['units']) for k in terms}
    require(not any(p.startswith('src/compression/') for p in files[TOWER])
            and ('src/sha256/aarch64_sha2.rs' in files[SHA]) == arm
            and ('src/sha512/aarch64_sha3.rs' in files[SHA]) == arm, 'Changed worker modules')
    with archive(parts[NOTICES]) as credits:
        manifest = json.loads(credits.read('manifest.json'))
        program = manifest['programs'][WORKER]
        require(manifest['revision'] == revision and manifest['platform'] == 'windows-' + label
                and program['sha256'] == digest(image)
                and program['compilerReceiptSha256'] == digest(parts[receipt(WORKER)]), 'Wrong worker credits')
        for key in terms:
            require(manifest['packages'][key]['archiveSha256'] == baseline['sourceDecisions'][key]['archiveSha256'],
                    'Different worker source')
        texts = grants(credits, manifest, terms)
    base, pos, data = section(image, machine)
    return dict(msiSha256=inventory['msiSha256'], workerSha256=digest(image), noticesSha256=digest(parts[NOTICES]),
                portions=terms, grantMembers=texts, functions=functions(label, machine, image),
                http=http_tables(files[HTTP], base, pos, data), webpki=webpki(files[PKI], base, pos, data),
                locations=retained_locations(label, files, base, pos, data),
                widths=width_tables(files[WIDTH]['src/gen/tables.rs'], pos, data),
                encodingTestGuards=encoding_guards(files[ENCODING]), licenseConcluded=UNKNOWN)


def review(archives, reports, revision, manifest=None):
    require(revision in REVIEWS, 'Unreviewed worker revision')
    manifest = manifest or ROOT / f'docs/rust/candidate-{revision[:8]}.sha256'
    pins = {name: value for value, name in (line.split() for line in manifest.read_text().splitlines())}
    targets = {}
    for label in ('x64', 'arm64'):
        paired, cargo = reports_for(reports, revision, label)
        portable, inventory = payload(archives, revision, pins, label)
        targets[label] = target(label, revision, portable, inventory, paired, cargo)
    return dict(revision=revision, referenceRevision=revision, targets=targets, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('reports', type=Path)
    parser.add_argument('revision')
    parser.add_argument('--manifest', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
