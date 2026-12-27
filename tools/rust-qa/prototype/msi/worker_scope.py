"""Resolve conditional worker inputs from the two original 6860e960 build receipts."""
import argparse
import json
from pathlib import Path
import re
import struct
import sys
import tomllib

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import payload
from editor_portions import code_symbols
from editor_terms import section
from license_review import UNKNOWN, WORKER, archive, checked, digest, encode, receipt, require
from worker_indirect import target as indirect
from worker_literals import ARCH, EVIDENCE, REVISION
from worker_portions import ROOT, source_files

LOCK = 'a00219863def5f8d1dd46ae1eab0237a0c932273b7dce6ac6b5a055b491350e8'
YAML = 'ifw-yaml-assessment v0.0.0'
PARSER = 'serde-saphyr v2.2.0'
ICU = 'icu_provider v2.4.0'
HTTP = 'reqwest v0.13.5'
TOWER = 'tower v0.5.3'
REDIRECT = 'tower-http v0.6.11'
SOURCE_ONLY = {'encoding_rs v0.8.44', 'encoding_rs_io v0.1.8', 'simdutf8 v0.1.5',
               'sync_wrapper v1.0.2', 'scopeguard v1.2.0'}
X64 = 'core_detect v1.0.0'
PARENTS = {'core_detect': ['encoding_rs'], 'scopeguard': ['encoding_rs'],
           'encoding_rs': ['encoding_rs_io'], 'encoding_rs_io': ['serde-saphyr'],
           'serde-saphyr': ['ifw-yaml-assessment'], 'simdutf8': ['encoding_rs'],
           'sync_wrapper': ['reqwest', 'tower'], 'tower': ['reqwest', 'tower-http']}
COUNT = {'BoxCloneSyncService': 20, 'BoxCloneSyncServiceLayer': 7, 'ReaderInput': 42, 'ChunkedChars': 3,
         'with_deserializer_from_str_with_options': 6, 'StrInput': 94}
ABSENT = ('BoxLayer', 'BoxService', 'SyncWrapper', 'SyncStream', 'from_reader', 'DecodeReaderBytes',
          'h3_client', 'encoding_rs', 'simdutf8', 'sync_wrapper')


def parents(lock, units):
    # Limit the locked graph to the worker. simd_cesu8 is a separate locked user of simdutf8.
    found = {name: [] for name in PARENTS}
    for item in lock:
        if item['name'] + ' v' + item['version'] in units:
            for dep in item.get('dependencies', []):
                name = dep.split()[0]
                if name in found:
                    found[name].append(item['name'])
    require(found == PARENTS, 'Changed worker dependency routes')
    return found


def features(compiler):
    result = {}
    keys = SOURCE_ONLY | {HTTP, TOWER, REDIRECT, YAML, PARSER, ICU}
    if compiler['target'].startswith('x86_64-'):
        keys.add(X64)
    for key in sorted(keys):
        row, = [r for r in compiler['compilerUnits']['units'] if r['package'] == key
                and compiler['target'] in r['compiledFor'] and 'lib' in r['kinds']]
        result[key] = row['features']
    require(result[PARSER] == ['deserialize', 'serialize'] and result[ICU] == ['baked']
            and not set(result[HTTP]).intersection({'charset', 'stream', 'multipart', 'blocking', 'http3'})
            and 'balance' not in result[TOWER], 'Review changed worker features')
    return result


def code_lines(files, pattern):
    """Report source sites for manual checking, including cfg-gated sites."""
    return [f'{name}:{i}' for name, raw in sorted(files.items())
            for i, line in enumerate(raw.splitlines(), 1)
            if not line.lstrip().startswith(b'//') and re.search(pattern, line)]


def yaml_sites(project, parser):
    uses = code_lines(project, rb'serde_saphyr::from_|from_reader|DecodeReaderBytes')
    require(uses == ['src/anchors.rs:377', 'src/codec.rs:77', 'src/scalar_breaks.rs:76', 'src/scalar_breaks.rs:363']
            and uses == code_lines(project, rb'serde_saphyr::from_str_with_options')
            and 'src/de/include_stack.rs' not in parser, 'Changed project YAML callers')
    live = parser['src/de/live_events.rs']
    require(b'LiveEvents::from_str(input, options)' in parser['src/de/with_deserializer.rs']
            and b'Parser::with_options(StrInput::new(input), parser_options)' in parser['src/de/include.rs']
            and b'StringParser(BaseParser<\'a, StrInput<\'a>>)' in live
            and b'GranitParser::StreamParser(parser) => parser.next()' in live
            and live.count(b'buffered_input_from_reader_with_limit(') == 1
            and b'DecodeReaderBytesBuilder::new()' in parser['src/de/buffered_input.rs'],
            'Changed YAML stream construction')
    return uses


def http_sites(client, tower, redirect):
    require(client['src/async_impl/h3_client/mod.rs'].startswith(b'#![cfg(feature = "http3")]')
            and b'#[cfg(feature = "charset")]\nuse encoding_rs::' in client['src/async_impl/response.rs']
            and b'#[cfg(any(feature = "stream", feature = "multipart", feature = "blocking"))]\n'
                b'    pub(crate) fn stream' in client['src/async_impl/body.rs']
            and b'use sync_wrapper as _;' in client['src/lib.rs'], 'Changed Reqwest gates')
    require(b'SyncWrapper::new(inner)' in tower['src/util/boxed/sync.rs']
            and b'BoxCloneSyncService(Box::new(inner))' in tower['src/util/boxed_clone_sync.rs']
            and not code_lines({k: v for k, v in tower.items() if 'clone_sync' in k}, rb'SyncWrapper|sync_wrapper')
            and not code_lines(redirect, rb'\b(BoxLayer|BoxService|boxed|sync_wrapper)\b'),
            'Changed Tower service paths')
    uses = code_lines(client, rb'\b(BoxLayer|BoxService|boxed|sync_wrapper|encoding_rs)\b')
    require(uses == [f'src/async_impl/body.rs:{n}' for n in (105, 146, 149, 378, 385, 402, 404, 405, 406)]
            + ['src/async_impl/client.rs:3118', 'src/async_impl/client.rs:3125',
               'src/async_impl/h3_client/mod.rs:18', 'src/async_impl/response.rs:23', 'src/lib.rs:263'],
            'Changed HTTP callers')
    return uses


def symbol_sites(entries):
    require(not any(token in s for s in entries for token in ABSENT), 'Review worker symbol')
    rows = {k: sorted(s for s in entries if k in s) for k in COUNT}
    require({k: len(v) for k, v in rows.items()} == COUNT, 'Changed worker symbol counts')
    return {k: dict(count=len(v), namesSha256=digest(encode(v))) for k, v in rows.items()}


def portion_terms(keys, grants, selections):
    # No claim of actual emitted bytes for a conditional grant.
    result = {}
    for key in sorted(keys):
        terms = grants[key]['sourceTerms']
        if key == ICU:
            require(terms == 'Unicode-3.0 AND MIT AND CC-BY-SA-4.0', 'Changed ICU terms')
            terms = 'Unicode-3.0 AND MIT'
        elif key in selections:
            require(terms == selections[key]['sourceTerms'], 'Different source grant')
            terms = selections[key]['workerPortion']
        else:
            require(terms in ('MIT', 'Unicode-3.0'), 'Review additional terms for ' + key)
        result[key] = terms
    return result


def target(label, portable, installed, reports, lock):
    prior = indirect(label, portable, installed, reports)
    units = json.loads(reports.read(f'reports/worker-cargo-{label}.json'))['units']
    portions = json.loads(reports.read('reports/worker-portions.json'))['targets'][label]['selectedPortions']
    with archive(portable) as package:
        root = f'immich-folder-watch-windows-{label}/'
        worker = package.read(root + WORKER)
        compiler = json.loads(package.read(root + receipt(WORKER)))
    _, _, code = section(worker, compiler['target'], b'.text')
    pe, = struct.unpack_from('<I', worker, 60)
    start, count = struct.unpack_from('<II', worker, pe + 12)
    names = [s for s, _ in code_symbols(worker, start, count, 1, len(code)) if s.startswith('_R')]
    project = {p: (ROOT / 'tools/rust-qa/yaml' / p).read_bytes() for p in units[YAML]['files']}
    require(digest(encode({p: digest(raw) for p, raw in project.items()})) == units[YAML]['filesSha256'],
            'Changed YAML input')
    icu = source_files(ICU, units)
    require(b'#[cfg(feature = "alloc")]\npub mod hello_world;' in icu['src/lib.rs']
            and 'src/hello_world.rs' not in icu and 'src/marker.rs' in icu, 'Changed ICU selection')
    residual = set(prior['withoutSymbolOrIcuMatch'])
    excluded = SOURCE_ONLY | ({X64} if label == 'x64' else set())
    require(excluded | {ICU} <= residual and (X64 in units) == (label == 'x64'), 'Changed indirect inputs')
    decoder = source_files('encoding_rs v0.8.44', units)
    require(b'core_detect::is_x86_feature_detected!' in decoder['src/utf_8.rs']
            and b'simdutf8::compat::imp::' in decoder['src/utf_8.rs']
            and b'scopeguard::guard(' in decoder['src/mem.rs'], 'Changed decoder helper paths')
    grants = prior['indirect']
    return dict(msiSha256=prior['msiSha256'], workerSha256=prior['workerSha256'],
                noticesSha256=prior['noticesSha256'], licenseConcluded=UNKNOWN,
                compilerSha256=digest(encode(compiler)), indirectSha256=digest(encode(prior)),
                parents=parents(lock, units), compilerFeatures=features(compiler),
                projectCallers=yaml_sites(project, source_files(PARSER, units)),
                httpCallers=http_sites(*(source_files(k, units) for k in (HTTP, TOWER, REDIRECT))),
                symbols=symbol_sites(names), absentTokens=ABSENT,
                sourceOnly={key: grants[key]['sourceTerms'] for key in sorted(excluded)},
                conditionalPortions=portion_terms(residual - excluded, grants, portions))


def review(archives, evidence):
    lock = tomllib.loads(checked(ROOT / 'rust/Cargo.lock', LOCK).decode())['package']
    listing = ROOT / 'docs/rust/candidate-6860e960.sha256'
    pins = {k: v for v, k in (s.split() for s in listing.read_text().splitlines())}
    with archive(checked(evidence, EVIDENCE)) as reports:
        targets = {label: target(label, *payload(archives, REVISION, pins, label), reports, lock) for label in ARCH}
    return dict(revision=REVISION, targets=targets, lockSha256=LOCK, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('evidence', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
