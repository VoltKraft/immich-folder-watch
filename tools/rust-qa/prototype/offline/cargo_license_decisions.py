"""Replay explicit source decisions against the original Cargo archives and optionally a package worksheet."""
import argparse
from collections import Counter
import io
import json
import re
from pathlib import Path
import sys
import tarfile
import tomllib

search = sys.path[:]
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import cargo_history
    import cargo_remaining_trees
    import notice_inventory
    import notice_excerpt_index
    from cargo_readme import LOCKS, canonical, check_lock, native, require, sha
    sys.path.insert(0, str(native.QA / 'combined-profile'))
    import licenses
    from sources import kit_sources
finally:
    sys.path[:] = search

ROOT = native.QA.parents[1]
TABLE = ROOT / 'docs/rust/cargo-license-decisions.md'
TABLE_SHA = 'c1dec602350b4c807720f0e2a88e76306fa04f12eb182adf0f034e1292ade74c'
RECORDS_SHA = 'b5080ba1f1e77f8a64397780cb53e4784f6df3c9c0df8abdb988f404b95102fb'
TARGETS_SHA = 'fe2f589aee13b3d76ee3dcbc4718f41c760a20cfec0f54efbe7491b80f50a24c'
OPEN_KEYS_SHA = '9b5ff82caf14a811103454c42df252819827552e840378102d03e7b5ec1b8da2'


def decisions(text):
    """Use only the two reviewed lists. Neither a Cargo string nor a marker scan selects new keys."""
    prior = cargo_history.source_decisions(cargo_history.REVIEW.read_text(encoding='utf-8'))
    rows = [line for line in text.splitlines() if line.startswith('| `')]
    require(sha(('\n'.join(rows)+'\n').encode()) == TABLE_SHA, 'Changed source decision table')
    for line in rows:
        _, key, group, license_id, grant, digest, _ = (value.strip(' `') for value in line.split('|'))
        require(key not in prior, 'Duplicate source decision for '+key)
        prior[key] = dict(sourceLicense=license_id, archiveSha256=digest, group=group, grant=grant)
    return prior


def top_level(decision):
    """Only these reviewed file-specific additions are absent from Cargo's top-level choice."""
    selection = decision['sourceLicense']
    # unicode-ident and unicode-properties require Unicode-3.0 in the
    # manifest. For idna that additional grant applies to a test input.
    if decision.get('group') == 'Plural':
        return 'ISC'
    if decision.get('group') == 'Encoding':
        return selection.removesuffix(' AND CC0-1.0')
    if decision.get('group') in ('Cursor', 'Family', 'Tests', 'Covenant', 'Examples', 'IDNA', 'Bench', 'Conduct', 'Queue'):
        return selection.split(' AND ')[0]
    return selection


def verify_grant(key, decision, files):
    """Compare the complete permission and warranty terms. Preserve the original, including all credits."""
    def normalized(data):
        return b' '.join(data.split())

    grant = decision['grant']
    if grant.startswith('rust/audit/notices/'):
        require(grant in licenses.supplements(key.split(' v')[0]), 'Unrelated supplement for '+key)
        actual = normalized((ROOT/grant).read_bytes())
    else:
        actual = normalized(files[grant])
    choice = top_level(decision)
    if choice == 'ISC':
        # The publisher uses a plural verb where the SPDX template fixes the singular form.
        require(key == 'untrusted v0.9.0' and decision['sourceLicense'] == 'LicenseRef-untrusted-0.9.0'
                and sha(files[grant]) == '7abd9b6960dcf7d4d0a48606a5b71bfe37d472db68d70637f3a58a56785f1621',
                'Different untrusted grant')
        return
    if choice in ('MIT', 'MIT AND Unicode-3.0', 'MIT AND BSD-3-Clause'):
        reference = normalized((ROOT / 'rust/audit/notices/accesskit-MIT').read_bytes())
        if key == 'bytemuck v1.25.2':
            # SPDX MIT explicitly permits this insertion. Preserve it in the actual notice.
            reference = reference.replace(b'permission notice shall',
                                          b'permission notice (including the next paragraph) shall')
        if decision.get('group') == 'Bindings':
            # Only these publishers' explicitly identified bytes omit the final period.
            require(sha(files[grant]) == 'c2cfccb812fe482101a8f04597dfc5a9991a6b2748266c47ac91b6a5aae15383'
                    and sha(files['license-apache-2.0']) == 'c16f8dcf1a368b83be78d826ea23de4079fe1b4469a0ab9ee20563f37ff3d44b',
                    'Changed Microsoft terms for '+key)
            reference = reference.removesuffix(b'.')
        require(actual.endswith(reference), 'Different MIT terms for '+key)
        if key == 'tracing-core v0.1.36':
            require(normalized(files['src/spin/LICENSE']).endswith(reference), 'Missing spin grant')
        if key == 'uuid v1.29.3':
            require(reference in normalized(files['src/rng.rs']), 'Missing getrandom grant')
        if key in ('atomic-waker v1.1.2', 'futures-lite v2.6.1'):
            third = files['LICENSE-THIRD-PARTY']
            require(sha(third) == '6226d0632e2e1a80c23597e964da9812ae193c535fe058154afb034e94167aa5'
                    and normalized(third).endswith(reference), 'Changed third-party terms for '+key)
        if choice == 'MIT AND BSD-3-Clause':
            whatwg = files['LICENSE-WHATWG']
            require(key == 'encoding_rs v0.8.44'
                    and sha(whatwg) == '838118388fe5c2e7f1dbbaeed13e1c7f3ebf88be91319c7c1d77c18e987d1a50'
                    and all(normalized(whatwg) in normalized(files[p].replace(b'//', b''))
                            for p in ('src/data.rs', 'src/lib.rs')), 'Different WHATWG terms')
            return
        if choice == 'MIT':
            return
        actual = normalized(files['LICENSE-UNICODE'])
    if choice in ('Unicode-3.0', 'MIT AND Unicode-3.0'):
        reference = (ROOT / 'tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt').read_bytes()
        terms = normalized(reference).partition(b'NOTICE TO USER:')[2]
        marker = b'SPDX-License-Identifier: Unicode-3.0' if choice == 'Unicode-3.0' else b'UNICODE LICENSE V3'
        require(terms and terms in actual and marker in actual,
                'Different Unicode terms for '+key)
    else:
        reference = normalized((ROOT / 'rust/audit/notices/egui-Apache-2.0').read_bytes())
        if choice == 'Apache-2.0 AND MIT' and key == 'dpi v0.1.2':
            # Only the appendix placeholders use braces in this archive.
            terms, appendix = reference.split(b'APPENDIX:')
            reference = terms + b'APPENDIX:' + appendix.replace(b'[', b'{').replace(b']', b'}')
            mit = normalized((ROOT / 'rust/audit/notices/accesskit-MIT').read_bytes())
            require(mit in normalized(files['LICENSE-LIBM-MIT'])
                    and b'SPDX-License-Identifier: MIT' in files['src/libm.rs'], 'Missing libm grant')
        else:
            require(choice == 'Apache-2.0', 'Unsupported selection for '+key)
        require(actual == reference, 'Different Apache terms for '+key)


def inspect(key, decision, files, credits):
    prefix = key.replace(' v', '-')
    name, version = key.split(' v')
    manifest = tomllib.loads(files['Cargo.toml'].decode())['package']
    original = tomllib.loads(files['Cargo.toml.orig'].decode())['package']
    inherited = {'workspace': True}
    declared = manifest['license']
    require(manifest['name'] == original['name'] == name and manifest['version'] == version
            and original['version'] in (version, inherited) and original['license'] in (declared, inherited)
            and 'license-file' not in manifest and 'license-file' not in original,
            'Changed Cargo declaration for '+key)
    declared = declared.replace('/', ' OR ')
    if declared == '(MIT OR Apache-2.0) AND Unicode-3.0':
        choices = ['MIT AND Unicode-3.0', 'Apache-2.0 AND Unicode-3.0']
    elif declared == '(Apache-2.0 OR MIT) AND BSD-3-Clause':
        choices = ['MIT AND BSD-3-Clause', 'Apache-2.0 AND BSD-3-Clause']
    else:
        choices = declared.split(' OR ')
    require(top_level(decision) in choices, 'Unavailable license choice for '+key)
    if 'grant' in decision:
        verify_grant(key, decision, files)

    hashes = {path: sha(data) for path, data in files.items()}
    tree = dict(originalSha256=decision['archiveSha256'], compilerTreeSha256=sha(canonical(hashes)+b'\n'),
                files=len(files), transformations=[])
    attribution, notices = {}, {}
    source = native.source_notices
    pending = {}
    if credits:
        require(credits['archiveSha256'] == decision['archiveSha256'], 'Changed source credit for '+key)
        pending = dict(credits['files'])
    for path, data in files.items():
        member = Path(path)
        require(not source.audit.protocol_input(name, member), 'Protocol grant needs separate review')
        if source.package_notice(member):
            notices['crates/'+prefix+'/'+path] = hashes[path]
        elif member.suffix.lower() in source.SOURCE_SUFFIXES:
            source.note_source(attribution, path, data, pending.pop(path, None))
    require(attribution and not pending, 'Missing attribution or credit for '+key)
    for path, record in attribution.items():
        notices.update({p: sha(b) for p, b in source.excerpt_members(record, files[path]).items()})
    row = dict(name=name, version=version, archiveSha256=decision['archiveSha256'])
    for path in licenses.supplements(name):
        notices['repository/'+path] = sha((ROOT/path).read_bytes())
    for path, digest in licenses.upstream_notices(row, hashes).items():
        notices['repository/'+path] = digest
    verify_credits(name, decision, files, attribution, notices)
    return dict(**decision, declared=declared, compilerTree=tree, notices=notices, files=attribution)


def verify_credits(name, decision, files, attribution, notices):
    """Check special source credits separately from the top-level Cargo choice."""
    group = decision.get('group')
    if group == 'Plural':
        grant = b' '.join(files['LICENSE.txt'].replace(b'//', b'').split()).partition(b'Permission to use')[2]
        require(len(attribution) == 6 and grant and all(
            b'Permission to use' + grant in b' '.join(files[p].replace(b'//', b'').replace(b'#', b'').split())
            for p in attribution), 'Missing plural ISC headers')
    if group == 'Cursor':
        expected = {'5e8180c67533a501bfe005444ec2a724287b92aea527ab8b15e298ec585251a4',
                    '49cdc96592b58b3f79de8cbbccba1acff38f9469e5e1acdb1cf35c06cb33f6b6',
                    '50d04c96062fee03d39483d8c5933a88daa772056951c42cbe87a87f22c34644'}
        require(expected <= {r['sha256'] for r in attribution['src/lib.rs']['ranges']},
                'Missing W3C attribution, license or short notice')
    if group == 'Encoding':
        require(sum(b'creativecommons.org/publicdomain/zero/1.0/' in files[p] for p in attribution) == 15,
                'Missing encoding test dedications')
    if group == 'Port':
        require(b'vitaut/zmij/tree/b32688a1849d1b8f092c1740c61a6b05ea4679ae' in files['README.md']
                and notices.get('repository/rust/audit/notices/zmij-1.0.23-vitaut-MIT')
                == 'a69b36adb8d116376bcd580772fa45f08fffecc17833cb9822532f4e4f5ec372',
                'Missing upstream port grant')
    if group == 'Family':
        require('repository/rust/audit/notices/accesskit-Chromium-BSD' in notices
                and any(b'LICENSE.chromium' in files[p] for p in attribution), 'Missing Chromium terms')
    if decision['sourceLicense'] == 'MIT AND CC0-1.0':
        require(any(b'creativecommons.org/publicdomain/zero/1.0/' in files[p] for p in attribution),
                'Missing test dedication')
    if group == 'Covenant':
        require(any(Path(p).name == 'CODE_OF_CONDUCT.md' and b'Contributor Covenant' in files[p]
                    and b'version 1.4' in files[p] for p in attribution), 'Missing policy attribution')
    if group == 'Conduct':
        text = files['CODE_OF_CONDUCT.md']
        require(b'Node.js Policy on Trolling' in text and b'Contributor Covenant v1.3.0' in text,
                'Missing Rust policy sources')
    if group == 'Queue':
        path = 'src/mpsc/queue.rs'
        require(path in attribution and b'2010-2011 Dmitry Vyukov' in files[path]
                and b'The views and conclusions contained' in files[path], 'Missing queue terms')
    if group == 'Examples':
        if name == 'url':
            marker = b'web-platform-tests/wpt/blob/befe66343e5f21dc464c8c772c6d20695936714f/url/'
            require(all(marker in files['tests/'+f] for f in ('urltestdata.json', 'setters_tests.json')),
                    'Changed web-platform-tests origin')
        else:
            require(name == 'thiserror' and b'jyn514/rcc/blob/0.8.0' in files['tests/test_expr.rs']
                    and b'Examples drawn from Rustup' in files['tests/test_expr.rs'], 'Missing example origin')
    if group == 'IDNA':
        require(sha(files['tests/IdnaTestV2.txt']) == 'ffcf59f6e97d765caa5ac8315e9511ba3b42955a554cbc431e4c016f20d25ca9'
                and b'mathiasbynens/punycode.js' in files['tests/punycode_tests.json'], 'Changed IDNA test data')
    if group == 'Bench':
        paths = ('benches/common/mod.rs', 'benches/construct.rs', 'tests/serde.rs')
        require(all(b'zbraniecki/tinystr' in files[p] for p in paths), 'Missing tinystr credits')
    if name == 'vcpkg':
        fixtures = {p: data for p, data in files.items() if Path(p).suffix.lower() in ('.a', '.lib', '.dll')}
        counts = Counter(Path(p).suffix for p in fixtures)
        require(counts == {'.lib': 211, '.dll': 120, '.a': 10}
                and all(p.startswith('test-data/') and not data for p, data in fixtures.items()),
                'Changed vcpkg native fixtures')


def unpack(key, raw):
    prefix = key.replace(' v', '-')
    if key != 'windows v0.62.2':
        return native.unpack(raw, prefix)
    # This one archive exceeds the native crate reader's 64 MiB limit.
    # Validate its members with the existing bounded Cargo reader first.
    hashes = cargo_remaining_trees.file_hashes(key, raw)
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r|gz') as archive:
        files = {item.name.removeprefix(prefix+'/'): archive.extractfile(item).read() for item in archive}
    require({path: sha(data) for path, data in files.items()} == hashes, 'Different Windows binding files')
    return files


def historical_locks(revision):
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected original revision')
    return {role: tomllib.loads(native.git('cat-file', 'blob', revision + ':' + path).decode())['package']
            for role, path in LOCKS.items()}


def original(paths, key, digest, verified, revision):
    """Allow replay after removal of these dependencies from the normal source caches."""
    filename = key.replace(' v', '-') + '.crate'
    prefix = filename.removesuffix('.crate')
    if verified and (prefix in kit_sources.PINS or key in {'zbus-lockstep v0.5.2', 'zbus-lockstep-macros v0.5.2'}):
        archive, _ = notice_inventory.originals(verified, revision)
        with tarfile.open(notice_inventory.source_tar(archive('windows-x64-sources')), 'r:') as kit:
            items = [m for m in kit if Path(m.name).name == filename]
            require(len(items) == 1 and items[0].isfile() and items[0].size < 16 << 20,
                    'Expected one historical original for ' + key)
            raw = kit.extractfile(items[0]).read()
        require(sha(raw) == digest, 'Different historical original for ' + key)
        return raw
    archives = [p/filename for p in paths if (p/filename).is_file()]
    require(archives, 'Missing original archive for ' + key)
    raw = None
    for path in archives:
        if (kit_sources.PINS.get(prefix) == digest and path.stat().st_size <= 32 << 20
                and sha(path.read_bytes()) == kit_sources.DERIVED[prefix]):
            continue
        raw = native.authenticated(path, digest, 32 << 20)
    require(raw is not None, 'Missing historical original for ' + key)
    return raw


def sources(revision=cargo_remaining_trees.STOP, verified=None):
    locks = historical_locks(revision).values()
    credits = native.source_credits(revision)
    cache = ROOT / 'artifacts/rust'
    paths = [cache/'cargo-home/registry/cache/ifw-originals', *sorted(cache.glob('gui-registry/*/registry/cache/reviewed'))]
    records = {}
    for key, decision in sorted(decisions(TABLE.read_text(encoding='utf-8')).items()):
        matches = [rows for rows in locks if any(p['name']+' v'+p['version'] == key for p in rows)]
        require(matches, 'Missing locked source for '+key)
        for entries in matches:
            check_lock(key, decision['archiveSha256'], entries)
        raw = original(paths, key, decision['archiveSha256'], verified, revision)
        records[key] = inspect(key, decision, unpack(key, raw), credits.get(key))
    require(sha(canonical(records)) == RECORDS_SHA, 'Review changed source, attribution or notice bytes')
    return records


def compare(records, report):
    """Reject changed source, selected terms, attribution scope or transformations across all applicable targets."""
    review = report['fileReview']
    require(sha(canonical(sorted(review))) == OPEN_KEYS_SHA, 'Different open Cargo key set')
    targets = {k: sorted(review[k]['targets']) for k in records}
    require(sha(canonical(targets)) == TARGETS_SHA, 'Different target selection')
    counts = Counter()
    for key, item in records.items():
        package, row = report['openCargo'][key], review[key]
        files = {path: dict(sha256=record['sha256'], ranges=record['ranges'])
                 for path, record in row['files'].items()}
        require(row['archiveSha256'] == item['archiveSha256'] and row['compilerTree'] == item['compilerTree']
                and row['selected'] == top_level(item)
                and package['declared'] == item['declared']
                and not row['grants'] and row['notices'] == item['notices'] and files == item['files'],
                'Changed candidate evidence for '+key)
        counts.update(row['targets'].keys())
    return dict(revision=report['revision'], matched=counts, remainingSources=sorted(review.keys()-records.keys()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worksheet', type=Path, help='Private notice_inventory.py --file-review report')
    parser.add_argument('--revision', help='Full candidate commit')
    parser.add_argument('--sha256', help='Expected worksheet digest')
    parser.add_argument('--verified', type=Path, help='Read retired dependencies from the original verified kit')
    args = parser.parse_args()
    if any((args.revision, args.worksheet, args.sha256)) and not all((args.revision, args.worksheet, args.sha256)):
        parser.error('Supply --worksheet, --revision and --sha256 together')
    records = sources(args.revision or cargo_remaining_trees.STOP, args.verified)
    result = dict(records=records, licenses=Counter(row['sourceLicense'] for row in records.values()),
                  files=sum(r['compilerTree']['files'] for r in records.values()),
                  ranges=sum(len(f['ranges']) for r in records.values() for f in r['files'].values()))
    if args.worksheet:
        raw = args.worksheet.read_bytes()
        notice_excerpt_index.index(raw, args.revision, args.sha256)
        result['candidate'] = compare(records, json.loads(raw))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
