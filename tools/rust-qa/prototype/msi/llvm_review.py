"""Cross-check per-program license evidence against the two original LLVM-MinGW MSI companions."""
import argparse
from collections import Counter
import json
from pathlib import Path, PurePosixPath
import re
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from license_review import (EDITOR, WORKER, NOTICES, PROJECT, UNKNOWN, archive, digest, encode,
                            receipt, require)
from rebuild_imports import ROOT

TRAY = 'packaging/flatpak/icons/512x512/apps/io.github.voltkraft.immich-folder-watch.png'
TRAY_SHA256 = '0a9877db22201a4d3a133511dbe58ad667be399f585d402e956474ffe28c3ed6'
ROLES = {'desktop': EDITOR, 'worker': WORKER}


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
                    and notices['documents']['collections']['quotations'] == 193, 'Different notice evidence')
            with archive(raw) as texts:
                manifest = json.loads(texts.read('manifest.json'))
                lines = credit_lines(texts, supplement, rust['coverage']['noLiteralMatch'])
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
                if name == EDITOR:
                    programs[name]['tray'] = icon(image, (ROOT / TRAY).read_bytes())
        require(set().union(*(p['inputs'] for p in programs.values())) == packages.keys(),
                'Unaccounted Cargo source')
        targets[label] = dict(msiSha256=msi, openFiles=files, programs=programs, licenseDeclared=PROJECT,
                              licenseConcluded=UNKNOWN, cargoPackages=len(packages), attributionSearch=lines)
    return dict(revision=revision, reports=hashes, targets=targets, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='Directory with original Actions ZIPs')
    parser.add_argument('revision')
    parser.add_argument('reports', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
