"""Bound the effect of conditional Cargo inputs on worker terms at 6860e960."""
import argparse
import json
from pathlib import Path
import struct
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import payload
from editor_portions import code_symbols
from editor_terms import section
from license_review import NOTICES, UNKNOWN, WORKER, archive, checked, digest, encode, receipt, require
from worker_literals import ARCH, EVIDENCE, REVISION
from worker_portions import ROOT, source_files

SNIPPETS = 'bf05d911a4e44f66cb148aa2ba2f37810605187529cd63740cfc1558a7541c0b'
SPDX = '18de8ebb23a9e6b9eb107bd69d1f5333e0b47be88a9411544031d709d7dc8ea0'
DONOR = 'LicenseRef-CryptoPP-public-domain'
CHACHA = 'chacha20 v0.10.2'
PORTS = 'repository/rust/audit/notices/ports-followup.md'
GRANTS = {'MIT': b'permission is hereby granted', 'Unicode-3.0': b'unicode license v3'}


def tables(worker, spdx):
    item, = [f for f in spdx['files'] if f['fileName'].endswith('/' + WORKER)]
    require(dict(algorithm='SHA256', checksumValue=digest(worker)) in item['checksums'], 'Different worker')
    found = {}
    for key in ('WIDTH_ROOT', 'WIDTH_MIDDLE', 'WIDTH_LEAVES'):
        row, = [s for s in spdx['snippets'] if s['snippetFromFile'] == item['SPDXID'] and s['name'] == key]
        span, = row['ranges']
        start, end = [span[p]['offset'] for p in ('startPointer', 'endPointer')]
        require(1 <= start <= end <= len(worker) and row['licenseConcluded'] == 'MIT AND Unicode-3.0'
                and all(v['reference'] == item['SPDXID'] for v in span.values())
                and row['comment'] == 'SHA-256 ' + digest(worker[start - 1:end]), 'Different width evidence')
        found[key] = row['SPDXID']
    return found


def calls(code, labels):
    """Match ARM64 BL within this single short .text section. All offsets are section-relative."""
    require(len(code) < (1 << 27), 'Check branch reach')
    destinations = {}
    for suffix in ('3rng', 'NtB4_13ReseedingCore13try_to_reseed'):
        pos, = [off for name, off in labels if name.endswith('_4rand4rngs6thread' + suffix)]
        destinations[pos] = suffix
    result = {}
    for i, (word,) in enumerate(struct.iter_unpack('<I', code[:len(code) // 4 * 4])):
        if word >> 26 != 0x25:
            continue
        immediate = ((word & 0x3ffffff) ^ 0x2000000) - 0x2000000
        dest = (i + immediate) * 4
        if dest not in destinations:
            continue
        start = max(off for _, off in labels if off <= i * 4)
        caller, = [n for n, off in labels if off == start and '_11tungstenite' in n]
        key = caller.split('_11tungstenite')[1]
        entry = result.setdefault(key, {})
        require(destinations[dest] not in entry, 'Duplicate call')
        entry[destinations[dest]] = dict(call=i * 4, destination=dest)
    require(set(result) == {'8protocol5frame5frameNtB5_11FrameHeader15set_random_mask',
                            '9handshake6client12generate_key'}
            and all(len(row) == 2 for row in result.values()), 'Changed worker callers')
    return result


def selection(label, units, compiler, worker):
    unit, = [r for r in compiler['compilerUnits']['units'] if r['package'] == CHACHA]
    require(unit['features'] == ['rng'] and unit['compiledFor'] == [compiler['target']], 'Changed features')
    sources = source_files(CHACHA, units)
    backends = sorted(k for k in sources if k.startswith('src/backends/'))
    _, _, code = section(worker, compiler['target'], b'.text')
    pe, = struct.unpack_from('<I', worker, 60)
    start, count = struct.unpack_from('<II', worker, pe + 12)
    labels = list(code_symbols(worker, start, count, 1, len(code)))
    if label == 'x64':
        require(backends == ['src/backends/avx2.rs', 'src/backends/soft.rs', 'src/backends/sse2.rs'],
                'Changed x64 selection')
        name, = [s for s, _ in labels if '_8chacha203rng' in s and '9Generator8generate' in s
                 and s.endswith('_11tungstenite')]
        return dict(backends=backends, generator=name, terms='MIT')
    rand = source_files('rand v0.10.4', units)
    thread = rand['src/rngs/thread.rs']
    sites = source_files('tungstenite v0.30.0', units)
    require(backends == ['src/backends/neon.rs']
            and b'Adapted from the Crypto++' in sources[backends[0]]
            and b'backends::neon::rng_inner::<R, V>(self, buffer);' in sources['src/rng.rs']
            and b'type Core = chacha20::ChaChaCore<' in thread and b'inner: Core,' in thread
            and sum(v.count(b'.try_to_reseed(') for v in rand.values()) == 1
            and b'self.try_to_reseed();\n        }\n        self.inner.generate(results);' in thread
            and b'rand::random()' in sites['src/handshake/client.rs']
            and b'self.mask = Some(generate_mask());' in sites['src/protocol/frame/frame.rs']
            and b'rand::random()' in sites['src/protocol/frame/mask.rs'], 'Changed ARM64 selection')
    return dict(backends=backends, calls=calls(code, labels), terms='MIT AND ' + DONOR)


def obligations(label, conditional, prior, credits):
    require(len(conditional) == (29 if label == 'x64' else 33)
            and (CHACHA in conditional) == (label == 'arm64'), 'Changed conditional set')
    found = {}
    for key, expression in conditional.items():
        terms = set(expression.split(' AND '))
        members = prior['indirect'][key]['members']
        texts = {p: credits.read(p) for p in members}
        require(all(digest(raw) == prior['noticeMembers'][p] for p, raw in texts.items()),
                'Changed worker credit')
        matches = {}
        for grant in terms & GRANTS.keys():
            matches[grant] = [p for p, raw in texts.items() if GRANTS[grant] in raw.lower()]
            require(matches[grant], 'Missing grant for ' + key)
        if key == CHACHA:
            raw = credits.read(PORTS)
            require(raw == (ROOT / PORTS.removeprefix('repository/')).read_bytes()
                    and b'Jack Lloyd and Jeffrey Walton' in raw and b'as a compilation' in raw,
                    'Different donor declaration')
            matches[DONOR] = [PORTS]
        require(terms == matches.keys(), 'Review additional term for ' + key)
        found[key] = dict(terms=expression, grantLocations=matches, retainMembers=members)
    return found


def target(label, portable, installed, snippets, indirect, evidence):
    scope = json.loads(snippets.read('reports/worker.json'))['targets'][label]
    prior = json.loads(indirect.read('reports/worker.json'))['targets'][label]
    units = json.loads(evidence.read(f'reports/worker-cargo-{label}.json'))['units']
    with archive(portable) as package:
        root = f'immich-folder-watch-windows-{label}/'
        worker = package.read(root + WORKER)
        notices = package.read(root + NOTICES)
        compiler = json.loads(package.read(root + receipt(WORKER)))
    require(installed['msiSha256'] == scope['msiSha256'] == prior['msiSha256']
            and digest(worker) == scope['workerSha256'] == prior['workerSha256']
            and digest(notices) == scope['noticesSha256'] == prior['noticesSha256']
            and digest(encode(compiler)) == scope['compilerSha256']
            and digest(encode(prior)) == scope['indirectSha256'], 'Different evidence')
    witnesses = tables(worker, json.loads(snippets.read(f'spdx/{label}.spdx.json')))
    route = selection(label, units, compiler, worker)
    with archive(notices) as credits:
        decisions = obligations(label, scope['conditionalPortions'], prior, credits)
        ports = digest(credits.read(PORTS))
    residual = {k: v for k, v in decisions.items() if k != CHACHA}
    return dict(msiSha256=scope['msiSha256'], workerSha256=digest(worker), noticesSha256=digest(notices),
                scopeSha256=digest(encode(scope)), independentTables=witnesses, independentTerms=sorted(GRANTS),
                conditionalInputs=decisions, chacha20=route, donorNoticeSha256=ports,
                additionalTermsFromUnresolvedInputs=sorted({t for r in residual.values()
                                                           for t in r['grantLocations']} - GRANTS.keys()),
                unresolvedRetention=len(residual), licenseConcluded=UNKNOWN)


def review(directory):
    listing = ROOT / 'docs/rust/candidate-6860e960.sha256'
    pins = {k: v for v, k in (s.split() for s in listing.read_text().splitlines())}
    base = directory / 'IFW-6860e960-private-qa.zip'
    with (archive(checked(directory / 'IFW-6860e960-msi-snippets.zip', SNIPPETS)) as snippets,
          archive(checked(directory / 'IFW-6860e960-msi-spdx.zip', SPDX)) as indirect,
          archive(checked(directory / 'IFW-6860e960-msi-review.zip', EVIDENCE)) as evidence):
        targets = {a: target(a, *payload(base, REVISION, pins, a), snippets, indirect, evidence) for a in ARCH}
    return dict(revision=REVISION, targets=targets, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
