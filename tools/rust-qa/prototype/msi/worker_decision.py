"""Conclude the two original 6860e960 worker files from the matched program and portion reviews."""
import argparse
from collections import Counter
import json
from pathlib import Path
import struct
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import payload
from editor_portions import code_symbols
from license_review import NOTICES, PROJECT, UNKNOWN, WORKER, archive, checked, digest, encode, receipt, require
from worker_obligations import ARCH, CHACHA, DONOR, EVIDENCE, PORTS, REVISION, ROOT, SNIPPETS, SPDX

OBLIGATIONS = '188ec22f4407774f275aac595a68565994b95e525e39a8361e72118d4912860d'
ROOT_PACKAGE = 'immich-folder-watch v0.0.0'
RING = 'LicenseRef-ring-public-domain'
RUNTIME = 'repository/rust/audit/notices/rust-runtime-credits.txt'
LLVM = 'Apache-2.0 WITH LLVM-exception'
# Supplements to the narrower worker selections in the three preceding reviews.
CHOICES = {
    'icu_collections v2.4.0': 'Unicode-3.0 AND ICU',
    'icu_normalizer v2.4.0': 'Unicode-3.0 AND ICU',
    'idna v1.1.0': 'MIT AND Unicode-3.0',
    'libsqlite3-sys v0.40.0': 'MIT AND blessing AND BSD-3-Clause',
    'rand v0.10.4': 'MIT',
    'ring v0.17.14': 'Apache-2.0 AND ISC AND MIT AND BSD-3-Clause AND ' + RING,
    'untrusted v0.9.0': 'LicenseRef-untrusted-0.9.0',
}
IMPORTS = {'lib' + k + '.a' for k in ('advapi32 bcrypt dbghelp kernel32 msi ntdll ole32 shell32 '
                                      'synchronization user32 userenv ws2_32').split()}


def flatten(expressions):
    """Only explicit selections qualify. Never turn alternatives into simultaneous conditions."""
    terms = set()
    for expr in expressions:
        for term in expr.split(' AND '):
            if term == '(' + LLVM + ')':
                term = LLVM
            require(term == LLVM or (term and term not in (UNKNOWN, 'NONE')
                    and term.replace('-', '').replace('.', '').isalnum()), 'Unselected term ' + term)
            terms.add(term)
    return terms


def image_scope(data, arch, spdx):
    """Check all physical sections, symbol tail and program data in the authenticated PE."""
    pe, = struct.unpack_from('<I', data, 60)
    signature, machine, count, _, symbols, entries, size, flags = struct.unpack_from('<4sHHIIIHH', data, pe)
    expected = ['.text', '.rdata', '.data', '.pdata']
    if arch == 'arm64':
        expected += ['.eh_fram', '.rodata']
    expected += ['.tls', '.reloc']
    require(signature == b'PE\0\0' and machine == {'arm64': 0xaa64, 'x64': 0x8664}[arch]
            and count == len(expected) and size == 240 and flags == 34
            and struct.unpack_from('<H', data, pe + 24)[0] == 0x20b
            and data[pe + 152:pe + 160] == bytes(8), 'Changed program format or resources')
    cursor, = struct.unpack_from('<I', data, pe + 84)
    bounds = {}
    for i, name in enumerate(expected):
        section, length, address, raw, start = struct.unpack_from('<8sIIII', data, pe + 24 + size + 40*i)
        require(section.rstrip(b'\0').decode() == name and start == cursor and raw, 'Unexpected section')
        if i == 0:
            entry, = struct.unpack_from('<I', data, pe + 40)
            require(address <= entry < address + length, 'Changed entry point')
        cursor = start + raw
        bounds[name] = (start, start + min(length, raw))
    table = symbols + 18*entries
    end = table + struct.unpack_from('<I', data, table)[0]
    require(cursor == symbols and end <= len(data) < end + 512 and not any(data[end:]), 'Unmapped payload')
    symbols = [s for s, _ in code_symbols(data, symbols, entries, 1, bounds['.text'][1] - bounds['.text'][0])]
    markers = ('_26immich_folder_watch_worker', '_19brotli_decompressor', '_13unicode_width',
               '_15icu_collections', '_14icu_properties', '_14icu_normalizer', 'specialized_div_rem')
    matches = {m: sum(m in n for n in symbols) for m in markers}
    require(all(matches.values()), 'Missing worker implementation')
    channels = [s for s in symbols if '_15futures_channel' in s]
    require(len(channels) == 26 and all('7oneshot' in s for s in channels)
            and not any('xoshiro' in s.lower() or 'SmallRng' in s for s in symbols), 'Recheck donor use')
    item, = [f for f in spdx['files'] if f['fileName'].endswith('/' + WORKER)]
    require(dict(algorithm='SHA256', checksumValue=digest(data)) in item['checksums']
            and item['licenseConcluded'] == UNKNOWN, 'Different worker file')
    link, = [r for r in spdx['relationships'] if r['spdxElementId'] == item['SPDXID']]
    require(link['relationshipType'] == 'COPY_OF', 'Changed source link')
    data_grants = {}
    first, last = bounds['.rdata']
    for row in spdx['snippets']:
        if row['snippetFromFile'] != item['SPDXID']:
            continue
        span, = row['ranges']
        start, stop = span['startPointer']['offset'] - 1, span['endPointer']['offset']
        require(first <= start < stop <= last and row['comment'] == 'SHA-256 ' + digest(data[start:stop]),
                'Different embedded data')
        data_grants[row['SPDXID']] = row['licenseConcluded']
    require(Counter(data_grants.values()) == {'MIT': 1, 'BSD-3-Clause AND MIT': 6,
            'MIT AND Unicode-3.0': 3, 'Unicode-3.0': 13}, 'Different data grants')
    return dict(sections=bounds, symbols=matches, snippets=data_grants, portable=link['relatedSpdxElement'])


def selection(key, source, applicable, selections):
    if not applicable:
        return None
    choice = selections.get(key, source)
    require(flatten([choice]) <= flatten([source]), 'Unreviewed selection for ' + key)
    return choice


def cargo_ledger(review, program, manifest, units, direct, prior, scope, portions, rights, obligations):
    facts = program['cargoEvidence']
    host = set(facts['hostOnly'])
    absent = set(facts['absentCargoArchives'])
    linked = {k for k, row in units.items() if row.get('linkedSha256')}
    require(set(program['inputs']) == set(manifest['cargo']) == set(units) - {WORKER} | host
            and linked == set(direct) | set(prior['indirect']) and not direct.keys() & prior['indirect'].keys()
            and linked | absent == set(units) - {WORKER} and len(linked) == facts['linkedCargoArchives']
            and all(r['mappedBytes'] > 0 for r in direct.values()), 'Incomplete Cargo coverage')
    choices = {k: v['workerPortion'] for k, v in portions['selectedPortions'].items()}
    choices.update(rights['portions'])
    choices.update(scope['conditionalPortions'])
    choices.update(CHOICES)
    require(choices[CHACHA] == obligations['chacha20']['terms']
            and not obligations['additionalTermsFromUnresolvedInputs'], 'Review indirect grants')
    ledger = {}
    for key in sorted(program['inputs']):
        src = review['sourceDecisions'][key]
        if key in host:
            kind = 'host'
        elif key in absent:
            kind = 'absent rlib'
        elif key in scope['sourceOnly']:
            kind = 'inactive path'
        elif key in direct:
            kind = 'mapped'
        elif key == CHACHA:
            kind = 'caller'
        elif key in scope['conditionalPortions']:
            kind = 'conditional'
        else:
            row = prior['indirect'][key]
            require(row['retainedIcuTables'] or row['namedEntries'], 'Unresolved path ' + key)
            kind = 'data' if row['retainedIcuTables'] else 'symbol'
        terms = selection(key, src['terms'], kind not in ('host', 'absent rlib', 'inactive path'), choices)
        ledger[key] = dict(source=src['terms'], additions=src.get('projectAdditions'), evidence=kind,
                           component=terms)
    require(sum(v['evidence'] == 'conditional' for v in ledger.values()) == obligations['unresolvedRetention']
            and all(ledger[k]['evidence'] == 'mapped' for k in ledger if ledger[k]['component'] == PROJECT)
            and ledger[ROOT_PACKAGE]['component'] == PROJECT, 'Incomplete program coverage')
    return ledger


def link_ledger(arch, compiler, units, portions, program, native):
    link = compiler['gnullvm']
    files = link['inputs']
    rust = program['rustRuntime']
    libs = rust['libraries']
    mapped = portions['directRustCode']
    runtime = {}
    for name, row in libs.items():
        require(files[row['archive']] == row['sha256'], 'Different Rust runtime')
        runtime[name] = dict(mapped=name in mapped['runtime'], selected=row['selected'],
                             additions=row.get('additions', {}))
    groups = dict(application=sorted(mapped['application']), runtime=sorted(v['archive'] for v in libs.values()),
                  cargo=sorted(v['archive'] for v in units.values() if v.get('linkedSha256')),
                  startup=['crt2.o', 'crtbegin.o', 'crtend.o', 'symbols.o'],
                  mingw=['libmingw32.a', 'libmingwex.a', 'libmsvcrt.a'],
                  llvm=['libunwind.a', f'libclang_rt.builtins-{ARCH[arch]}.a'],
                  imports=sorted(IMPORTS | ({'libwindows.0.52.0.a'} if arch == 'arm64' else set())))
    require(Counter(n for names in groups.values() for n in names) == Counter(files.keys())
            and all(files[v['archive']] == v['linkedSha256'] for v in units.values() if v.get('linkedSha256'))
            and len(groups['application']) == 17 and len(runtime) == 20
            and not rust['openSourceComparisons'], 'Unassigned link input')
    members = program['nativeMembers']
    selected = {v['object']: v['objectSha256'] for v in link['objects'] if v['library'] in groups['cargo']}
    require(selected == {k: v['memberSha256'] for k, v in members.items()}, 'Different native Cargo objects')
    counts = Counter(v['library'] or v['object'] for v in link['objects'] if v['object'] not in members)
    require(counts.keys() == set(groups['mingw']) | {'libunwind.a', 'crt2.o'} and counts['libunwind.a'] == 5
            and sum(counts.values()) == (36 if arch == 'x64' else 28), 'Changed native runtime')
    return dict(files=groups, runtime=runtime, nativeMembers=counts, mingw=native['mingw'],
                llvm=native['libunwind'], windowsRs=native['windowsRs'], division=rust['accompanyingNotice'])


def credits(archive_file, review, program, compiler, cargo):
    manifest = json.loads(archive_file.read('manifest.json'))
    entry = manifest['programs'][WORKER]
    hashes = manifest['notices']
    require(manifest['revision'] == compiler['revision'] == REVISION
            and entry['compilerReceiptSha256'] == cargo['compilerSha256'] == digest(encode(compiler))
            and set(entry['cargo']) == {u['package'] for u in compiler['compilerUnits']['units']}
            and entry['rootPackage'] == compiler['compilerUnits']['rootPackage'] == ROOT_PACKAGE
            and entry['sha256'] == cargo['workerSha256']
            and archive_file.read('repository/LICENSE') == (ROOT / 'LICENSE').read_bytes(),
            'Different application receipt')
    paths = []
    for key in entry['cargo']:
        package = manifest['packages'][key]
        decision = review['sourceDecisions'][key]
        if decision['basis'] == 'project':
            require(package['licenseDeclared'] == decision['terms'] == PROJECT
                    and package['notices'] == ['repository/LICENSE'], 'Different project grant')
        elif decision['basis'] == 'reduced':
            require(package['archiveSha256'] == decision['upstreamSha256']
                    and package['compilerTree']['compilerTreeSha256'] == decision['compilerTreeSha256']
                    and decision['projectAdditions'] == PROJECT, 'Different reduced kit')
        else:
            require(package['archiveSha256'] == decision['archiveSha256'], 'Different source for ' + key)
        require(package['notices'], 'Missing credits for ' + key)
        paths.extend(package['notices'])
    delivery = program['nativeTerms']['delivery']
    require(len(paths) == delivery['associations'] and len(set(paths)) == delivery['notices']
            and set(paths) <= hashes.keys() and hashes[RUNTIME] == program['rustRuntime']['runtimeCreditsSha256']
            and all(digest(archive_file.read(n)) == h for n, h in hashes.items()), 'Incomplete credit inventory')
    return entry, dict(associations=len(paths), paths=len(set(paths)), runtimeSha256=hashes[RUNTIME],
                       manifestSha256=digest(archive_file.read('manifest.json')))


def conclude(ledger, links, snippets):
    file_terms = flatten([links['mingw'], links['llvm'], links['windowsRs'], *snippets.values()])
    for row in links['runtime'].values():
        file_terms.update(flatten([row['selected'], *row['additions'].values()]))
    for row in ledger.values():
        if row['component'] and row['evidence'] not in ('conditional', 'symbol'):
            file_terms.update(flatten([row['component']]))
    # No new condition may rest solely on speculative retention or a name in a type parameter.
    for row in ledger.values():
        require(not row['component'] or flatten([row['component']]) <= file_terms,
                'Review uncertain contribution')
    require(PROJECT in file_terms and LLVM in file_terms, 'Missing program or toolchain conditions')
    return ' AND '.join([PROJECT] + ['(' + t + ')' if t == LLVM else t for t in sorted(file_terms - {PROJECT})])


def references(expression, native, document, notices):
    selected = {t for t in flatten([expression]) if t.startswith('LicenseRef-')}
    refs = {r['licenseId']: r for r in native['hasExtractedLicensingInfos'] + document['hasExtractedLicensingInfos']
            if r['licenseId'] in selected}
    declarations = notices.read('repository/rust/audit/notices/math-resolution.md').decode()
    text = declarations.split('## ' + RING + '\n')[1].strip()
    require('SUPERCOP ref10' in text and 'Mike Hamburg' in text, 'Missing ring declaration')
    refs[RING] = dict(licenseId=RING, extractedText=text,
                      comment='The mapped ref10 and vpaes inputs use these declarations. Keep the covering grants.')
    if DONOR in selected:
        parts = notices.read(PORTS).decode().split('```text\n')[1:3]
        text = '\n\n'.join(part.split('\n```')[0] for part in parts)
        require('Jack Lloyd and Jeffrey Walton' in text and 'Wei Dai' in text, 'Missing Crypto++ declaration')
        refs[DONOR] = dict(licenseId=DONOR, extractedText=text,
                           comment='ARM64 chacha20 adaptation. The compilation statement gives context.')
    require(refs.keys() == selected, 'Incomplete additional licensing information')
    return [refs[k] for k in sorted(refs)]


def verify_terms(arch, expression, refs, rust):
    fixed = {PROJECT, 'Apache-2.0', LLVM, 'BSD-2-Clause', 'BSD-3-Clause', 'ICU', 'ISC',
             'LicenseRef-MinGW-w64-PD', 'LicenseRef-MinGW-w64-pseudo-reloc', 'LicenseRef-Sun-2004',
             RING, 'LicenseRef-untrusted-0.9.0', 'LicenseRef-webpki-plural', 'MIT', 'SunPro',
             'Unicode-3.0', 'ZPL-2.1', 'blessing'}
    specific = {'x64': {'SMLNJ', 'LicenseRef-MinGW-w64-Marshall'}, 'arm64': {DONOR}}
    require(flatten([expression]) == fixed | specific[arch], 'Changed target grants')
    disclosure, = rust['extractedLicenses']
    sun, = [v for v in refs if v['licenseId'] == 'LicenseRef-Sun-2004']
    permission = ('Permission to use, copy, modify, and distribute this software is freely granted, '
                  'provided that this notice is preserved.')
    require(sun['licenseId'] == disclosure['licenseId']
            and ' '.join(disclosure['extractedText'].split()).count(permission) == 2
            and permission in ' '.join(sun['extractedText'].replace('*', '').split()), 'Changed Sun terms')


def target(arch, portable, installed, evidence, indirect, snippets, obligations):
    def previous(bundle, name='worker'):
        return json.loads(bundle.read('reports/' + name + '.json'))['targets'][arch]

    review = previous(evidence, 'review')
    program = review['programs'][WORKER]
    portions = previous(evidence, 'worker-portions')
    rights = previous(evidence, 'worker-rights')
    prior, scope, last = map(previous, (indirect, snippets, obligations))
    cargo = json.loads(evidence.read(f'reports/worker-cargo-{arch}.json'))
    document = json.loads(obligations.read(f'spdx/{arch}.spdx.json'))
    with archive(portable) as package:
        root = f'immich-folder-watch-windows-{arch}/'
        worker = package.read(root + WORKER)
        notices = package.read(root + NOTICES)
        compiler = json.loads(package.read(root + receipt(WORKER)))
    combined = program['combinedWork']
    require(installed['msiSha256'] == review['msiSha256']
            and all(r['msiSha256'] == installed['msiSha256'] for r in (prior, scope, last, rights))
            and digest(worker) == compiler['sha256'] == compiler['gnullvm']['replaySha256']
            == cargo['workerSha256'] == program['rustRuntime']['imageSha256'] == combined['imageSha256']
            and combined['license'] == PROJECT and combined['componentConditionsRetained']
            and all(digest(worker) == r['workerSha256'] and digest(notices) == r['noticesSha256']
                    for r in (prior, scope, last, portions, rights)), 'Different candidate')
    image = image_scope(worker, arch, document)
    require(image['portable'] == 'DocumentRef-Portable:' + combined['declaration'], 'Different portable program')
    native = review['nativeRuntime']
    with archive(notices) as package:
        entry, checks = credits(package, review, program, compiler, cargo)
        ledger = cargo_ledger(review, program, entry, cargo['units'], portions['directRustCode']['cargo'],
                              prior, scope, portions, rights, last)
        links = link_ledger(arch, compiler, cargo['units'], portions, program, native)
        expression = conclude(ledger, links, image['snippets'])
        refs = references(expression, native, document, package)
        verify_terms(arch, expression, refs, program['rustRuntime'])
    note = ('AGPL-3.0-only governs the combined worker. AND retains concurrent conditions on the respective '
            'linked libraries, native objects and integrated data under the reviewed component choices. '
            'Keep all credits, source notices, changes and the division credits. See worker.json '
            'for program, data and input scope. Public-domain declarations are limited to the named portions. '
            'Exact retention of every inlined portion and recipient delivery are unverified.')
    return dict(workerSha256=digest(worker), noticesSha256=digest(notices), msiSha256=installed['msiSha256'],
                licenseConcluded=expression, licenseComments=note, hasExtractedLicensingInfos=refs,
                combinedProgram=PROJECT, copyrightText=UNKNOWN, image=image, credits=checks, link=links,
                cargo=ledger, generated=portions['generated'], macros=portions['hostProceduralMacros'],
                native=program['nativeTerms'], previousTargetReportSha256=digest(encode(last)))


def review(directory):
    listing = ROOT / 'docs/rust/candidate-6860e960.sha256'
    pins = {k: v for v, k in (s.split() for s in listing.read_text().splitlines())}
    base = directory / 'IFW-6860e960-private-qa.zip'
    with (archive(checked(directory / 'IFW-6860e960-msi-review.zip', EVIDENCE)) as evidence,
          archive(checked(directory / 'IFW-6860e960-msi-spdx.zip', SPDX)) as indirect,
          archive(checked(directory / 'IFW-6860e960-msi-snippets.zip', SNIPPETS)) as snippets,
          archive(checked(directory / 'IFW-6860e960-msi-obligations.zip', OBLIGATIONS)) as obligations):
        targets = {a: target(a, *payload(base, REVISION, pins, a), evidence, indirect, snippets, obligations)
                   for a in ARCH}
    return dict(revision=REVISION, targets=targets, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
