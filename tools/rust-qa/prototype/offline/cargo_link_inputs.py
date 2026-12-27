"""Relate Cargo compiler units to separately authenticated Linux and Windows x64 link captures."""
from collections import Counter, defaultdict
import json
from pathlib import PurePosixPath, PureWindowsPath
import re
import subprocess
import sys
import tomllib

import native_provenance as linux
from notice_inventory import digest, fonts, members, require, sha

sys.path.insert(0, str(fonts.QA / 'prototype/offline/windows'))
try:
    import coff_provenance as windows
finally:
    sys.path.pop(0)


def manifest(revision, path):
    data = subprocess.check_output(['git', '--no-replace-objects', 'show', revision + ':' + path],
                                   cwd=fonts.ROOT, env=dict(PATH='/usr/bin:/bin', GIT_NO_LAZY_FETCH='1',
                                                            GIT_ALLOW_PROTOCOL='', GIT_CONFIG_GLOBAL='/dev/null'))
    return tomllib.loads(data.decode())


def check_origin(row, key, lock, source):
    require(key in lock, 'Cargo target missing from original lockfile')
    package = lock[key]
    if 'registryPackage' in row:
        require(package.get('source') == linux.REGISTRY and package.get('checksum') == source.get('archiveSha256')
                and package.get('checksum'), 'Registry identity differs from original lockfile')
    else:
        require('source' not in package, 'Expected a local entry in the original lockfile')


def local_id(key, revision):
    """Derive hosted Cargo path IDs without accepting an unverified target name as identity."""
    name, version = key.rsplit(' v', 1)
    if name in {'egui', 'epaint', 'unicode-bidi'}:
        relative = 'tools/rust-qa/gui/artifacts/text/' + name
    elif name == 'hyper-util':
        relative = 'artifacts/rust/realtime-sources/hyper-util'
    else:
        relative = {'desktop-tray': 'rust/desktop-tray',
                    'immich-folder-watch': 'rust/apps/immich-folder-watch',
                    'ifw-yaml-assessment': 'tools/rust-qa/yaml'}.get(name, 'rust/crates/' + name)

        package = manifest(revision, relative + '/Cargo.toml')['package']
        declared = package['version']
        if declared == {'workspace': True}:
            declared = manifest(revision, 'rust/Cargo.toml')['workspace']['package']['version']
        require(package['name'] == name and declared == version, 'Different Git-local manifest')
    suffix = version if PurePosixPath(relative).name == name else name + '@' + version
    return 'path+file:///tmp/ifw-prototype-build-' + revision[:8] + '/source/' + relative + '#' + suffix


def linux_bindings(program, receipt, revision):
    """Keep distinct registry versions even where the target names coincide."""
    linux.target_archives(program, receipt)
    expected = Counter((u['package'], u['targetName'].replace('-', '_')) for u in receipt['units']
                       if receipt['target'] in u['compiledFor'] and set(u['kinds']) & {'lib', 'rlib'})
    bound, local = {}, {}
    for row in program['targetRlibs']:
        target = re.fullmatch(r'lib(\w+)-[0-9a-f]{16}\.rlib', row['library'])[1]
        if 'registryPackage' in row:
            key = row['registryPackage'].replace('@', ' v')
        else:
            candidates = [k for k, t in expected if t == target and expected[k, t]]
            require(len(candidates) == 1, 'Ambiguous local target ' + target)
            key = candidates[0]
            value = local_id(key, revision)
            require(sha(value.encode()) == row['packageIdSha256'], 'Different local Cargo ID for ' + key)
            local[key] = dict(packageId=value, sha256=row['packageIdSha256'], library=row['library'])
        require(expected[key, target] == 1 and key not in bound, 'Duplicate or missing Cargo target ' + key)
        expected[key, target] -= 1
        bound[key] = row
    require(not +expected, 'Unaccounted target')
    return bound, local


def linux_stage(row):
    for stage, field in [('compiled-no-input', 'linkerInput'), ('input-no-extraction', 'extracted'),
                         ('extracted-no-retained-section', 'retained'), ('sections-no-text', 'textBytes')]:
        if not row[field]:
            return stage
    return 'text'


def linux_capture(path, pin, revision, archive_sha, files):
    require(digest(path) == pin, 'Wrong Linux capture')
    raw = path.read_bytes()
    linux.replay(raw, revision, archive_sha, files)
    return json.loads(members(raw)['link/object-index.json'])['programs']


def windows_capture(path, pin, revision, role, image, proof, compiler):
    require(digest(path) == pin, 'Wrong Windows capture')
    files = members(path.read_bytes())
    require(files.keys() == {'comparison.json', 'index.json'}, 'Unexpected COFF index entries')
    facts = json.loads(files['comparison.json'])
    index = json.loads(files['index.json'])
    require(facts['revision'] == revision and facts['role'] == role
            and facts['indexSha256'] == sha(files['index.json'])
            and facts['expectedImage'] == facts['observedImage'] == index['imageSha256'] == image
            and facts['expectedReceipt'] == facts['observedReceipt'] == proof
            and index['linkerSha256'] == compiler['codegen']['linkerSha256']
            and all(facts[k] is True for k in ('matchesOriginal', 'matchesImage', 'matchesReceipt',
                                               'matchesReceiptBytes')), 'Different Windows compiler or capture')
    windows.normalized(index)
    windows.cargo_inputs(index, compiler['compilerUnits'])
    repeated = facts.get('repeatedTargetArchives')
    if 'repeatedTargetArchives' in facts:
        require(isinstance(repeated, list) and repeated, 'Invalid Cargo evidence')
    return windows_bindings(index['files'], compiler['compilerUnits'], repeated)


def observed_names(obj):
    # LLD reports basenames. ring's NASM objects use full paths while imports can share a name.
    observed = obj.get('observedMemberNames', {})
    counts = Counter(PureWindowsPath(row['name']).name for row in obj['members'])
    require(all(counts[name] and type(n) is int and n > 0 for name, n in observed.items()),
            'Unknown or invalid COFF member observation')
    return dict(observedMemberNames=len(observed),
                uniqueMemberNames=sum(counts[name] == 1 for name in observed),
                repeatedMemberNames=sum(counts[name] > 1 for name in observed))


def exact_versions(names, captures, rows):
    """Match both linked and absent versions from the pinned Cargo artifact observations."""
    expected = {(target, key) for target, keys in names.items() if len(keys) > 1 for key in keys}
    observed = {r['library']: r for target, keys in names.items() if len(keys) > 1 for r in captures[target]}
    result = {}
    seen = set()
    for row in rows:
        key, target, name = row['package'], row['targetName'], row['library']
        require((target, key) in expected and key not in result and name not in seen
                and re.fullmatch('lib' + re.escape(target) + r'-[0-9a-f]{16}\.rlib', name)
                and re.fullmatch('[0-9a-f]{64}', row['sha256'])
                and row['packageId'] == linux.REGISTRY + '#' + key.replace(' v', '@'),
                'Wrong or repeated Cargo observation')
        seen.add(name)
        entry = observed.pop(name, None)
        require(row['linkerInput'] is (entry is not None), 'Incorrect COFF input status')
        proof = dict(packageIdSha256=sha(row['packageId'].encode()))
        if entry is None:
            result[key] = dict(stage='coff-not-captured', **proof)
        else:
            require(entry['sha256'] == row['sha256'], 'Different COFF and Cargo archives')
            stage = 'coff-name-observed' if entry['observedMemberNames'] else 'coff-input-only'
            result[key] = dict(stage=stage, **entry, **proof)
    require(not observed and len(result) == len(expected), 'Incomplete repeated Cargo bindings')
    return result


def windows_bindings(files, receipt, repeated=None):
    """Require Cargo output hashes to disambiguate versions that share a target name."""
    names, captures = defaultdict(list), defaultdict(list)
    for unit in receipt['units']:
        if unit['compiledFor'] == [receipt['target']] and unit['kinds'] == ['lib']:
            names[unit['targetName']].append(unit['package'])
    for path, obj in files.items():
        name = PurePosixPath(path)
        if name.suffix != '.rlib' or name.parent.name == 'lib':
            continue
        match = re.fullmatch(r'lib(.+)-[0-9a-f]{16}\.rlib', name.name)
        require(match and name.parent.name == 'out' and match[1] in names
                and re.fullmatch('[0-9a-f]{64}', obj['sha256']), 'Unmatched COFF archive')
        captures[match[1]].append(dict(library=name.name, sha256=obj['sha256'],
                                       **observed_names(obj)))
    result = {} if repeated is None else exact_versions(names, captures, repeated)
    ambiguous = {}
    for target, keys in names.items():
        observed = captures[target]
        require(len(observed) <= len(keys), 'Excess COFF archive count')
        if len(keys) > 1:
            if repeated is not None:
                continue
            ambiguous[target] = dict(packages=sorted(keys), archives=sorted(observed, key=lambda a: a['library']))
            for key in keys:
                result[key] = dict(stage='coff-ambiguous-version')
        elif not observed:
            result[keys[0]] = dict(stage='coff-not-captured')
        else:
            candidate, = observed
            stage = 'coff-name-observed' if candidate['observedMemberNames'] else 'coff-input-only'
            result[keys[0]] = dict(stage=stage, **candidate)
    return result, ambiguous
