"""Cross-check per-program license evidence against the two original LLVM-MinGW MSI companions."""
import argparse
from collections import Counter
import json
from pathlib import Path, PurePosixPath
import re
import runpy
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import editor_terms
import installer_terms
import linked_sources
import notice_delta
import worker_terms
import notice_collections
import windows_attributions
from license_review import (EDITOR, WORKER, NOTICES, PROJECT, UNKNOWN, archive, digest, encode,
                            receipt, require)
from rebuild_imports import ROOT

TRAY = 'packaging/flatpak/icons/512x512/apps/io.github.voltkraft.immich-folder-watch.png'
TRAY_SHA256 = '0a9877db22201a4d3a133511dbe58ad667be399f585d402e956474ffe28c3ed6'
ROLES = {'desktop': EDITOR, 'worker': WORKER}


LEGACY = 'af03720db80a6bea63d3183c8def3a8851b4f468'
RUNTIME = 'repository/rust/audit/notices/rust-runtime-credits.txt'
WINDOWS = Path(__file__).resolve().parent.parent / 'offline/windows'
# Paths with no literal match at af03720d. Keep testing the same ten dated lines.
PREVIOUS_GAPS = (
    'COPYRIGHT',
    'excerpts/compiler-builtins/compiler-builtins/src/probestack.rs.1-9.txt',
    'excerpts/compiler-builtins/libm/src/math/cbrt.rs.1-5.txt',
    'excerpts/compiler-builtins/libm/src/math/hypot.rs.1-6.txt',
    'excerpts/core/src/slice/memchr.rs.1-2.txt',
    'excerpts/std/src/sync/mpmc/mod.rs.113-140.txt',
    'excerpts/vendor/gimli-0.34.0/src/constants.rs.1-16.txt',
    'library/COPYRIGHT-excerpts.txt',
    'library/compiler-builtins/LICENSE.txt',
    'library/vendor/addr2line-0.27.1/LICENSE-MIT',
    'library/vendor/object-0.39.1/LICENSE-MIT',
    'licenses/Unicode-3.0.txt',
)


def delivered(texts, std, coverage, documents, legacy):
    """Match the two supplements to the bytes actually delivered inside the MSI."""
    member = documents['runtimeCredits']
    raw = texts.read(RUNTIME)
    record = notice_collections.runtime(raw)
    require(member == dict(path=RUNTIME, **record), 'Different runtime report')
    expected = dict(std['notices'])
    with archive(legacy) as bundle:
        for path in ('CREDITS.TXT', 'LICENSE.TXT'):
            key = 'llvm-3.9.0/' + path
            expected['llvm-3.9.0/compiler-rt/' + path] = digest(bundle.read(path if path == 'CREDITS.TXT' else key))
    require(expected == record['sources'] and len(std['notices']) == 94 and not coverage['noLiteralMatch']
            and coverage['literalMatches'].keys() == std['notices'].keys()
            and all(RUNTIME in paths for paths in coverage['literalMatches'].values()),
            'Missing or different Rust source credits')
    return raw


def components(texts, arch, crt, unwind):
    # Object and source identities from the header-removal controls at af03720d.
    for report, pin in ((crt, '80801e7be612e43a97ba012251e5cad5b1bc9dd981d1424742f057ddb5ade996'),
                        (unwind, '496a710dd46f0767b1118a85648d2416c0b38271907cb1c3064be3b295a0b38b')):
        data = {k: v for k, v in report.items() if k not in ('revision', 'images')}
        require(digest(encode(data)) == pin, 'Review changed native runtime objects')
    pins = runpy.run_path(str(WINDOWS.parent.parent / 'gnullvm_notices.py'))['HASHES']
    members = {'repository/' + path: texts.read('repository/' + path) for path in pins}
    require(all(digest(members['repository/' + path]) == pin for path, pin in pins.items()),
            'Different GNU LLVM runtime texts')
    select = runpy.run_path(str(WINDOWS / 'mingw_grants.py'))['selection']
    expression, refs = select(arch, members)
    return dict(mingw=expression, hasExtractedLicensingInfos=refs, windowsRs='MIT',
                libunwind='Apache-2.0 WITH LLVM-exception')


def cargo(units, target, packages):
    """Distinguish host-only, target-only and shared inputs. A unit need not survive the link."""
    owners = {}
    for unit in units:
        platforms = set(unit['compiledFor'])
        require(platforms and platforms <= {'host', target}, 'Unexpected compilation target')
        owners.setdefault(unit['package'], set()).update(platforms)
    require(owners.keys() <= packages.keys(), 'Unlisted Cargo input')
    rows = {}
    for name, contexts in owners.items():
        row = packages[name]
        scope = 'both' if len(contexts) == 2 else 'host' if 'host' in contexts else 'target'
        selected = row.get('reviewedTopLevelLicense')
        require(selected or (name.endswith(' v0.0.0') and row['licenseConcluded'] == PROJECT),
                'Missing source choice for ' + name)
        rows[name] = dict(scope=scope, sourceChoice=selected or PROJECT, conclusion=row['licenseConcluded'])
    return dict(inputs=rows, counts=Counter(r['scope'] for r in rows.values()),
                unresolved=Counter(r['scope'] for r in rows.values() if r['conclusion'] == UNKNOWN))


def native_objects(objects, packages):
    """Match the retained non-Rust members to candidates in the installed source inventory."""
    ring = packages['ring v0.17.14']
    selection = ring['ringTargetSelection']
    paths = [p for p in selection['archSourceCandidates'] if p.endswith('.c')]
    generated = selection['generatedFrom']
    paths.extend(p for p in generated if p.endswith(('.o', '.S')))
    inputs = ring['ringSourceInputs']
    sqlite = packages['libsqlite3-sys v0.40.0']['retainedNativeInputs']
    rows = {}
    for item in objects:
        library = item['library'] or ''
        if not library.endswith('.rlib'):
            continue
        name = item['object']
        stem = re.sub(r'^[0-9a-f]{16}-', '', PurePosixPath(name).stem)
        require(name not in rows and item['mappedBytes'] > 0, 'Duplicate or empty member')
        if library.startswith('liblibsqlite3_sys-') and stem == 'sqlite3':
            path = 'sqlite3/sqlite3.c'
            expected = sqlite[path]
        else:
            require(library.startswith('libring-'), 'Unreviewed native member in Rust archive')
            matches = [p for p in paths if PurePosixPath(p).stem == stem]
            require(len(matches) == 1, 'No unique source candidate for ' + name)
            path, = matches
            expected = inputs[path]
        direct = path.endswith('.o')
        if direct:
            require(expected == item['objectSha256'], 'Different preassembled ring member')
        rows[name] = dict(memberSha256=item['objectSha256'], candidate=path, candidateSha256=expected,
                          generator=generated.get(path), exactObject=direct)
    return rows


def unresolved(document, msi):
    package, = document['packages']
    require(package['licenseDeclared'] == PROJECT and package['licenseConcluded'] == UNKNOWN
            and sha256(package) == msi, 'Different MSI declaration or conclusion')
    files = [f for f in document['files'] if f['licenseConcluded'] == UNKNOWN]
    rows = {PurePosixPath(f['fileName']).name: sha256(f) for f in files}
    require(len(files) == 3 and rows.keys() == {EDITOR, WORKER, NOTICES}, 'Review changed open files')
    return rows


def sha256(item):
    value, = [c['checksumValue'] for c in item['checksums'] if c['algorithm'] == 'SHA256']
    return value


def icon(image, data):
    require(digest(data) == TRAY_SHA256 and image.count(data) == 1, 'Expected one original tray PNG')
    return dict(source=TRAY, sha256=TRAY_SHA256, offset=image.index(data))


def credit_lines(notices, supplement, missing):
    """Look separately for concrete attribution lines, without treating them as whole grants."""
    lines = {}
    with archive(supplement) as original:
        for path in missing:
            for line in original.read(path).decode().splitlines():
                line = line.lstrip(' /*')
                if re.match(r'Copyright (?:[(]c[)] |© )?[0-9]{4}', line):
                    # The next sentence of the probestack comment continues on a separate line.
                    lines[line.removesuffix(' See the COPYRIGHT')] = []
    for path in notices.namelist():
        data = notices.read(path)
        for text, paths in lines.items():
            if text.encode() in data:
                paths.append(path)
    return lines


def shaders(image, packages):
    pins = packages['egui-wgpu v0.37.0']['retainedShaderInputs']
    require(pins.keys() == {'src/egui.wgsl', 'src/texture_copy.wgsl'}, 'Review changed shader inputs')
    rows = {}
    for path, sha in pins.items():
        data = (ROOT / windows_attributions.GUI / 'egui-wgpu-0.37.0' / path).read_bytes()
        require(digest(data) == sha and image.count(data) == 1, 'Expected one original shader ' + path)
        rows[path] = dict(sha256=sha, offset=image.index(data), size=len(data), selected='MIT')
    return rows


def worker_sources(members, proof):
    require(members.keys() == proof.keys(), 'Different worker member set')
    for key, row in members.items():
        source = 'crate-object' if row['exactObject'] else 'compiled'
        require(proof[key] == dict(row, sourceIdentity=source), 'Different source for ' + key)


def division_delivery(texts, notices, label, reference):
    path = notice_delta.DIVISION
    count = texts.namelist().count(path)
    required = label == 'x64'
    require(count == int(required), 'Different division notice selection')
    row = notices['documents'].get('divisionCredits')
    guide = texts.read('NOTICE.txt').decode().splitlines()
    require(guide.count(path) == count, 'Different division notice guide')
    if required:
        material = texts.read(path)
        require(material == reference and digest(material) == notice_delta.DIVISION_SHA
                and row == dict(path=path, sha256=digest(material)), 'Different installed division evidence')
        return material
    require(row is None, 'Unexpected division evidence')


def reassess(document, files, composition, programs, label, *, current=False):
    """Provide scoped findings alongside immutable SPDX data. Never claim a grant for uncovered portions."""
    notice = composition['proposedFile']
    require(sha256(notice) == files[NOTICES] and notice['licenseConcluded'] == UNKNOWN,
            'Different proposed archive conclusion')
    decisions = {NOTICES: notice}
    for name in (EDITOR, WORKER):
        row, = [f for f in document['files'] if PurePosixPath(f['fileName']).name == name]
        if current:
            text = ('The combined project program is governed by AGPL-3.0-only. Preserve the separate '
                    'conditions of the incorporated portions. ')
            text += ('See editorTerms for font, graphics and data contributions. '
                     if name == EDITOR else 'See nativeTerms for SQLite bindings and ring contributions. ')
            text += ('Component decisions are scoped to the verified inputs and portions. '
                     'No exhaustive license expression is asserted for this file.')
            if label == 'x64':
                text += ' Retain the BSD notices in the installed notice ZIP.'
        else:
            text = ('The Windows editor contains the project icon, two MIT shaders and five OFL-1.1 fonts. '
                    'HarfBuzz and FreeType notices were verified. Review retained graphics adaptations. '
                    if name == EDITOR else
                    'The worker retains SQLite and ring objects. Preserve their separate terms. '
                    'The webpki and untrusted grants were verified. Review generated binding contributions. ')
            text += ('The source worksheet includes non-program material. Keep the Cargo, Rust, LLVM and MinGW '
                     'component findings separate from an expression for the complete linked file.')
            if label == 'x64':
                text += ' Keep the separate division notice with the distribution.'
        require(programs[name]['rustRuntime']['imageSha256'] == sha256(row), 'Different reviewed image')
        decisions[name] = dict(row, licenseComments=text)
    package, = document['packages']
    if current:
        return dict(files=decisions, package=dict(package, licenseComments=(
            'AGPL-3.0-only applies to the project installer sources and process guard. '
            'The twelve installed files and one installer action form the package. '
            'The four accompanying source and receipt records are outside it. '
            'The combined programs retain component obligations. The notice collection includes '
            'independent material. No complete license expression has been established for this aggregate.')))
    return dict(files=decisions, package=dict(package, licenseComments=(
        'AGPL-3.0-only is the project declaration. The linked applications and mixed notice archive '
        'have separate outstanding conclusions. Keep the installer action and the accompanying '
        'documentation in scope. No single package expression has been established.')))


def review(directory, revision, reports):
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected a full product commit')
    pins = (ROOT / 'docs/rust' / ('candidate-' + revision[:8] + '.sha256')).read_text().splitlines()
    hashes = {}

    def read(name):
        data = (reports / name).read_bytes()
        hashes[name] = digest(data)
        return data

    def report(name):
        result = json.loads(read(name + '.json'))
        require(result['revision'] == revision, 'Different review revision for ' + name)
        return result

    def original(name):
        name += '-' + revision + '.zip'
        raw = (directory / name).read_bytes()
        require(digest(raw) + '  ' + name in pins, 'Different artifact ' + name)
        return archive(raw)

    crt, unwind, std, credits, delta = map(report, ('crt', 'unwind', 'windows-rust-std', 'compiler-rt', 'delta'))
    supplement = read('windows-rust-std-notices.zip')
    require(std['pairedCompilerArtifacts'] is True and credits['pairedCompilerArtifacts'] is True
            and delta['synthetic'] is False and not any(x['distributionApproved'] for x in (std, credits, delta))
            and credits['rustReportSha256'] == hashes['windows-rust-std.json']
            and credits['rustSupplementSha256'] == std['supplementSha256']
            == digest(supplement)
            and credits['supplementSha256'] == digest(read('compiler-rt-notices.zip')),
            'Unpaired or different review material')
    require(std['packages']['windows-link']['sourceGrant']['selected'] == 'MIT', 'Check Rust REUSE evidence')
    historical = revision == LEGACY
    current = revision not in (LEGACY, notice_delta.SEPARATE)
    starter = imports = None
    if current and revision != installer_terms.NAMED_REVISION:
        starter = read('starter.json')
        imports = read('imports.json')
    if not historical:
        composition, worker, attribution = map(report, ('composition', 'worker-native', 'attributions'))
        require(composition['reportSha256'] == hashes['delta.json']
                and all(item['distributionApproved'] is False for item in (composition, worker, attribution)),
                'Different or unpaired supplemental evidence')
        division_notice = read('windows-division-notice.txt')
        worksheets = linked_sources.evidence(read('summary.json'), read('decisions.json'))
        rust_selection = runpy.run_path(str(WINDOWS / 'rust_grants.py'))['selection']
    targets = {}
    for label, arch in (('x64', 'x86_64'), ('arm64', 'aarch64')):
        suffix = label if label == 'x64' else label + '-experimental'
        rust = std['targets'][label]
        notices = delta['targets'][label]
        with original('private-rust-msi-' + suffix) as installer:
            msi = digest(installer.read('prototype.msi'))
            with archive(installer.read('companion.zip')) as companion:
                document = json.loads(companion.read('installer.spdx.json'))
                inventory = json.loads(companion.read('inventory.json'))
                if current:
                    portable_spdx = companion.read('portable.spdx.json')
                    boundary = installer_terms.review(label, revision, document, inventory, companion,
                                                      json.loads(installer.read('build.json')), starter, imports)
        files = unresolved(document, msi)
        require(msi == inventory['msiSha256'] == notices['msiSha256']
                and inventory['revision'] == revision and len(inventory['installed']) == 12
                and all(inventory['installed'][n]['sha256'] == h for n, h in files.items()),
                'Different cabinet evidence')
        prefix = 'immich-folder-watch-windows-' + label
        with original('windows-payload-' + label) as payload:
            data = payload.read(prefix + '.zip')
        require(digest(data) == inventory['portableSha256'] == rust['portableSha256'], 'Different portable ZIP')
        programs = {}
        with archive(data) as portable:
            raw = portable.read(prefix + '/' + NOTICES)
            require(files[NOTICES] == digest(raw) == notices['noticesSha256'] == rust['coverage']['noticesSha256']
                    and notices['documents']['collections']['quotations'] == (193 if historical else 192),
                    'Different notice evidence')
            with archive(raw) as texts:
                manifest = json.loads(texts.read('manifest.json'))
                lines = credit_lines(texts, supplement, PREVIOUS_GAPS)
                if not historical:
                    runtime = delivered(texts, std, rust['coverage'], notices['documents'],
                                        read('compiler-rt-notices.zip'))
                    require(len(lines) == 10 and all(RUNTIME in paths for paths in lines.values()),
                            'Missing dated attribution')
                    native_supplement = texts.read('repository/rust/audit/notices/native-supplement.md')
                    installed = None
                    if current:
                        require(portable_spdx == texts.read('portable.spdx.json'), 'Different portable SPDX')
                        installed = division_delivery(texts, notices, label, division_notice)
                    decisions = linked_sources.reconcile(manifest['packages'], worksheets)
                    variants = linked_sources.variants(texts, decisions)
                    grants = components(texts, arch, crt, unwind)
            packages = manifest['packages']
            for role, name in ROLES.items():
                image = portable.read(prefix + '/' + name)
                row = rust['programs'][role]
                record = portable.read(prefix + '/' + receipt(name))
                require(files[name] == digest(image) == row['sha256']
                        == crt['images'][arch][role] == unwind['images'][arch][role]
                        and digest(record) == row['receiptSha256'] == inventory['installed'][receipt(name)]['sha256'],
                        'Different link evidence for ' + name)
                compiler = json.loads(record)
                units = compiler['compilerUnits']
                require(units['target'] == rust['target'] == arch + '-pc-windows-gnullvm'
                        and units['binary'] == name, 'Wrong program or platform')
                programs[name] = cargo(units['units'], units['target'], packages)
                native = native_objects(compiler['gnullvm']['objects'], packages)
                require(len(native) == (0 if name == EDITOR else 25 if label == 'x64' else 21),
                        'Review changed native members')
                programs[name]['nativeMembers'] = native
                if not historical:
                    evidence = attribution['targets'][label][name]
                    require(evidence['sha256'] == files[name] and evidence['receiptSha256'] == digest(record),
                            'Different source dependency observation')
                    if name == EDITOR:
                        programs[name]['shaders'] = shaders(image, packages)
                    else:
                        proof = worker['targets'][label]
                        require(proof['workerSha256'] == files[name], 'Different native worker')
                        worker_sources(native, proof['nativeMembers'])
                    programs[name]['rustRuntime'] = rust_selection(
                        std, label, role, record, runtime, native=native_supplement, division=division_notice,
                        installed=installed)
                    if current:
                        program = programs[name]
                        program['combinedWork'] = installer_terms.combined_work(
                            json.loads(portable_spdx), name, revision, files[name], units, decisions)
                        if name == EDITOR:
                            program['editorTerms'] = editor_terms.review(image, compiler, decisions, raw)
                        else:
                            with archive(raw) as texts:
                                program['nativeTerms'] = worker_terms.review(label, image, compiler, native, texts)
                            program['cargoEvidence'] = worker_terms.cargo_evidence(
                                label, compiler, decisions, json.loads(read('worker-cargo-' + label + '.json')),
                                program['rustRuntime'], json.loads(read('worker-headers.json')))
                if name == EDITOR:
                    programs[name]['tray'] = icon(image, (ROOT / TRAY).read_bytes())
        require(set().union(*(p['inputs'] for p in programs.values())) == packages.keys(),
                'Unaccounted Cargo source')
        targets[label] = dict(msiSha256=msi, openFiles=files, programs=programs, licenseDeclared=PROJECT,
                              licenseConcluded=UNKNOWN, cargoPackages=len(packages), attributionSearch=lines)
        if not historical:
            collection = composition['targets'][label]
            require(collection['msiSha256'] == msi, 'Different notice review installer')
            if current:
                targets[label]['packageEvidence'] = boundary
            targets[label].update(supplementalReview=reassess(document, files, collection, programs, label,
                                                              current=current),
                                  sourceDecisions=decisions, sourceVariants=variants,
                                  nativeRuntime=grants, installedRuntimeCredits=digest(runtime))
    return dict(revision=revision, reports=hashes, targets=targets, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='Directory with original Actions ZIPs')
    parser.add_argument('revision')
    parser.add_argument('reports', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
