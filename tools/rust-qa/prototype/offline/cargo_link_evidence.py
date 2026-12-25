"""Cross-reference open Cargo SPDX dependencies with original sources and x64 link evidence."""
import argparse
from collections import Counter, defaultdict
import csv
import io
import json
from pathlib import Path, PurePosixPath
import re
import sys
import tarfile
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import cargo_link_inputs as links
    import notice_inventory as notices
    from notice_inventory import digest, members, require, sha
finally:
    sys.path.pop(0)


def get(source, name):
    require(source.namelist().count(name) == 1, 'Missing or repeated ' + name)
    return source.read(name)


def portable(archive, platform, revision):
    windows = platform.startswith('windows')
    arch = platform.split('-')[1]
    prefix = 'immich-folder-watch-' + platform
    label = 'x86_64' if arch == 'x64' else 'aarch64-experimental'
    kind = 'windows-payload-' + arch if windows else 'rust-portable-' + label
    with ZipFile(archive(kind)) as source:
        raw = get(source, prefix + ('.zip' if windows else '.tar.gz'))
    if windows:
        files = members(raw)
    else:
        files = {}
        with tarfile.open(fileobj=io.BytesIO(raw), mode='r|gz') as package:
            for item in package:
                if item.isdir() and item.name == prefix:
                    continue
                require(item.isfile() and item.name not in files and item.size < 128 << 20, 'Invalid portable member')
                files[item.name] = package.extractfile(item).read()
    require(all(n.startswith(prefix + '/') for n in files), 'Wrong package prefix')
    files = {n[len(prefix) + 1:]: v for n, v in files.items()}
    checksums = [sha(v) + '  ' + n for n, v in files.items() if n != 'SHA256SUMS']
    require(files['REVISION.txt'].decode().strip() == revision
            and sorted(files['SHA256SUMS'].decode().splitlines()) == sorted(checksums), 'Wrong package members')
    return sha(raw), files


def dependencies(files, platform, revision, receipt, worksheet):
    origin = files['third-party-notices.zip']
    notes = members(origin)
    doc = json.loads(notes['portable.spdx.json'])
    manifest = json.loads(notes['manifest.json'])
    row = worksheet['targets'][platform]
    require(manifest['platform'] == platform and manifest['revision'] == revision
            and receipt == row['portableSha256'] and sha(notes['portable.spdx.json']) == row['spdxSha256']
            and sha(notes['manifest.json']) == row['manifestSha256'] and sha(origin) == row['noticesSha256'],
            'Different notice package')
    unresolved = notices.cargo_rows(manifest, doc['packages'])
    for path, checksum in manifest['notices'].items():
        require(sha(notes[path]) == checksum, 'Changed notice ' + path)
    ids = {p['name'] + ' v' + p['versionInfo']: p['SPDXID'] for p in doc['packages']
           if p['SPDXID'].startswith('SPDXRef-Cargo-')}
    executables = {p['name']: p for p in doc['packages'] if p['SPDXID'].startswith('SPDXRef-Executable-')}
    edges = defaultdict(list)
    for edge in doc['relationships']:
        if edge['relationshipType'] == 'BUILD_DEPENDENCY_OF':
            edges[edge['spdxElementId'], edge['relatedSpdxElement']].append(edge.get('comment'))
    return unresolved, manifest, ids, executables, edges


def program_receipt(files, revision, target, role, manifest, executables, compiler_zip):
    stem = 'immich-folder-watch' + ('-worker' if role == 'worker' else '')
    exe = stem + ('.exe' if compiler_zip else '')
    name = stem + '-compiler.json' if compiler_zip else 'compiler.json'
    image, proof = sha(files[exe]), sha(files[name])
    compiler = json.loads(files[name])
    if compiler_zip:
        with ZipFile(compiler_zip) as source:
            prefix = 'prototype-' + role + '/'
            receipt = prefix + ('compiler.json' if role == 'desktop' else 'build.json')
            require(get(source, prefix + exe) == files[exe] and get(source, receipt) == files[name],
                    'Windows compiler ZIP mismatch')
        expected = compiler['sha256' if role == 'worker' else 'executableSha256'].lower()
        units = compiler['compilerUnits']
    else:
        expected = compiler['executables'][exe]['sha256']
        units = compiler['compilerUnits'][exe]
    program = manifest['programs'][exe]
    require(program['sha256'] == expected == image and program['compilerReceiptSha256'] == proof
            and compiler['revision'] == revision and units['target'] == compiler['target'] == target
            and units['binary'] == exe, 'Different compiler receipt')
    require(executables[exe]['checksums'] == [{'algorithm': 'SHA256', 'checksumValue': image}],
            'Different SPDX executable')
    return dict(image=image, compiler=proof, target=target, exe=exe), compiler, units


def roles_for(units, expected, edges, source, dest, target):
    roles = sorted({kind for x in units for kind in x['compiledFor']})
    require(roles and set(roles) <= {'host', target} and roles == expected
            and edges[(source, dest)] == ['Cargo compiled for: ' + ', '.join(roles)],
            'SPDX compiler dependency mismatch ' + source)
    targets = [u['targetName'] for u in units if target in u['compiledFor']]
    require(len(targets) == int(target in roles), 'Ambiguous target library')
    return '+'.join(roles), ''.join(targets)


def link_fields(platform, key, bound, target_name):
    if not target_name:
        require(key not in bound, 'Host-only record has a target link')
        return dict(stage='host-only')
    if platform.endswith('-arm64'):
        return dict(stage='compiler-receipt')
    require(key in bound, 'Unmatched x64 target ' + key)
    data = bound[key]
    if platform == 'windows-x64':
        return data
    return dict(stage=links.linux_stage(data), **{k: v for k, v in data.items() if k != 'registryPackage'})


def inspect(archive, platform, worksheet, options):
    revision = options.revision
    windows = platform.startswith('windows')
    arch = platform.split('-')[1]
    target = ('aarch64' if arch == 'arm64' else 'x86_64') + ('-pc-windows-msvc' if windows else '-unknown-linux-gnu')
    receipt, files = portable(archive, platform, revision)
    packages, manifest, ids, executables, edges = dependencies(files, platform, revision, receipt, worksheet)
    captures = {}
    if platform == 'linux-x64':
        captures = links.linux_capture(options.linux, options.linux_sha256, revision, receipt, files)
    windows_zip = archive('windows-compiler-' + arch) if windows else None
    results, programs, details = [], {}, {}
    for role in ['desktop', 'worker']:
        app, compiler, units = program_receipt(files, revision, target, role, manifest, executables, windows_zip)
        programs[role] = app
        exe = app['exe']
        per_key = defaultdict(list)
        for unit in units['units']:
            per_key[unit['package']].append(unit)
        expected = manifest['programs'][exe]['cargo']
        require(per_key.keys() == expected.keys(), 'Compiler package keys differ')
        bound = {}
        if captures:
            bound, details[role] = links.linux_bindings(captures[exe], units, revision)
            lock = links.manifest(revision, 'rust/desktop/Cargo.lock' if role == 'desktop' else 'rust/Cargo.lock')
            indexed = {p['name'] + ' v' + p['version']: p for p in lock['package']}
            require(len(indexed) == len(lock['package']), 'Ambiguous lockfile package')
            for key, entry in bound.items():
                links.check_origin(entry, key, indexed, manifest['packages'][key])
            programs[role]['registryIds'] = len(bound) - len(details[role])
            programs[role]['localIds'] = len(details[role])
        elif platform == 'windows-x64':
            bound, details[role] = links.windows_capture(getattr(options, role), getattr(options, role + '_sha256'),
                                                         revision, role, app['image'], app['compiler'], compiler)
        for key in sorted(per_key.keys() & packages.keys()):
            roles, name = roles_for(per_key[key], expected[key], edges, ids[key], executables[exe]['SPDXID'], target)
            entry = packages[key]
            tree = entry['compilerTree']
            row = dict(cargo=key, platform=platform, program=role, roles=roles, targetName=name, spdx=ids[key],
                       archiveSha256=entry['archiveSha256'],
                       compilerTreeSha256=tree.get('compilerTreeSha256') or tree['sha256'],
                       manifestSha256=notices.manifest_row_sha256(entry))
            results.append(dict(row, **link_fields(platform, key, bound, name)))
    require(set(packages) == {r['cargo'] for r in results}, 'SPDX package with no compiler units')
    selected = {ids[k] for k in packages}
    require(sum(len(x) for (a, b), x in edges.items() if a in selected) == len(results), 'Extra SPDX edges')
    return results, (packages, manifest['notices']), programs, details


def source_index(tar, keys, unique=False):
    wanted = {k.replace(' v', '-') + '.crate': k for k in keys}
    require(len(wanted) == len(keys), 'Ambiguous archive keys')
    found = defaultdict(list)
    with tarfile.open(fileobj=tar, mode='r|') as src:
        for item in src:
            filename = PurePosixPath(item.name).name
            if filename not in wanted:
                continue
            key = wanted[filename]
            require(item.isfile() and item.size < 32 << 20 and sha(src.extractfile(item).read()) == keys[key],
                    'Wrong source bytes ' + key)
            require(item.name not in found[key], 'Repeated crate path')
            found[key].append(item.name)
    require(found.keys() == keys.keys() and (not unique or all(len(v) == 1 for v in found.values())),
            'Missing or repeated source')
    return found


def sources(archive, records, worksheet):
    keys = {k: row['archiveSha256'] for k, row in worksheet['openCargo'].items()}
    source = notices.source_tar(archive('windows-x64-sources'))
    require(notices.review_sources(source, worksheet['revision'], records) == worksheet['fileReview'],
            'Source ranges differ')
    with source.open('rb') as stream:
        roots = {'windows-x64-sources': source_index(stream, keys, unique=True)}
    for kind in ['rust-linux-inputs-x86_64', 'rust-linux-inputs-aarch64-experimental']:
        with ZipFile(archive(kind)) as pkg:
            raw = get(pkg, 'candidate/originals.tar')
            require(sha(raw) + '  originals.tar' in get(pkg, 'candidate/SHA256SUMS').decode().splitlines(),
                    'Different original inputs')
            roots[kind] = source_index(io.BytesIO(raw), keys)
    return {k: {name: sorted(entries[k]) for name, entries in roots.items()} for k in sorted(keys)}


def summarize(rows):
    by_key, stages = defaultdict(set), defaultdict(Counter)
    identities = set()
    for row in rows:
        identity = row['cargo'], row['platform'], row['program']
        require(identity not in identities, 'Repeated program dependency')
        identities.add(identity)
        stages[row['platform'] + '/' + row['program']][row['stage']] += 1
        by_key[row['cargo']].add(row['stage'])
    priority = ['text', 'sections-no-text', 'extracted-no-retained-section', 'input-no-extraction', 'compiled-no-input']
    groups = {}
    for key, observed in sorted(by_key.items()):
        default = 'host-only' if observed == {'host-only'} else 'no-linux-x64-target'
        groups[key] = next((stage for stage in priority if stage in observed), default)
    return dict(programRows=len(rows), targetRows=len({i[:2] for i in identities}),
                variants=len({(r['cargo'], r['manifestSha256']) for r in rows}),
                keys=len(groups), programs=stages, keyCounts=Counter(groups.values()), linuxByKey=groups)


def verify(options):
    require(re.fullmatch('[0-9a-f]{40}', options.revision)
            and digest(options.worksheet) == options.worksheet_sha256, 'Invalid revision or worksheet')
    worksheet = json.loads(options.worksheet.read_bytes())
    require(worksheet['revision'] == options.revision and worksheet['openCargo'], 'Wrong worksheet scope')
    archive, used = notices.originals(options.verified, options.revision)
    rows, records, programs, details = [], {}, {}, {}
    for target in ['linux-x64', 'linux-arm64', 'windows-x64', 'windows-arm64']:
        subset, records[target], programs[target], extra = inspect(archive, target, worksheet, options)
        rows.extend(subset)
        if extra:
            details[target] = extra
    require(notices.worksheet(records) == worksheet['openCargo'], 'Open Cargo rows differ')
    locations = sources(archive, records, worksheet)
    captures = {key: getattr(options, key + '_sha256') for key in ('worksheet', 'linux', 'desktop', 'worker')}
    summary = summarize(rows)
    summary.update(revision=options.revision, inputs=captures, archives=used, binaries=programs,
                   localIds=details['linux-x64'], ambiguousCoff=details['windows-x64'],
                   copies={kind: Counter(len(item[kind]) for item in locations.values())
                           for kind in next(iter(locations.values()))})
    return rows, summary, locations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    for name in ('worksheet', 'linux', 'desktop', 'worker'):
        parser.add_argument('--' + name, type=Path, required=True)
        parser.add_argument('--' + name + '-sha256', required=True)
    parser.add_argument('verified', type=Path)
    parser.add_argument('output', type=Path)
    options = parser.parse_args()
    rows, summary, locations = verify(options)
    options.output.mkdir(mode=0o700)
    for name, data in [('summary.json', summary), ('sources.json', locations)]:
        (options.output / name).write_text(json.dumps(data, sort_keys=True, indent=2) + '\n', encoding='utf-8')
    fields = ['cargo', 'platform', 'program', 'roles', 'stage', 'targetName', 'spdx']
    fields.extend(sorted(set().union(*(row.keys() for row in rows)) - set(fields)))
    with (options.output / 'programs.tsv').open('x', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter='\t', lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    main()
