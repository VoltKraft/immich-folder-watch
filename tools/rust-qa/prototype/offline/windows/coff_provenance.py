"""Read back the two archived Windows x64 COFF indexes without running a linker."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import tarfile
import zipfile


# The indexes are observations of these exact builds. Never carry their counts
# or the observed differences over to another compiler or package revision.
REVISION = 'bc7b7918849bf5d16f182fd3b583315599b774b5'
TARGET = 'x86_64-pc-windows-msvc'
PACKAGE = 'c2897b09587def96c2a58cb818705985370f635e9aae9ac08824398676e3a57e'
HOSTED = {
    'desktop': '94d4cb36abbf8298b5771fa9050b7dbc3d47d81d045a770058b785f5cb3ac2f2',
    'worker': '57c80883feaa8dc5ea8befd4160b24370ed1ec88ba096fc49bb8a4463c2f73e3',
}
GUEST = 'dea921559bd603bb9c69eead58f856ba52741bc78f3d1246725f7375b102c558'
MEDIA = '26d0a19dd60e3999df194adfaf9346bdd358a6eb22b9263fa0cac67785dd2152'
CRATES = {
    'ring-0.17.14': 'a4689e6c2294d81e88dc6261c768b63bc4fcdb852be6d1352498b114f61383b7',
    'windows_x86_64_msvc-0.52.6': '589f6da84c646204747d1270a2a5661ea66ed1cced2631d546fdfb155959f9ec',
}
IMPORT = 'windows.0.52.0.lib'


def require(condition, reason):
    """Stop before emitting a report if a binding or comparison failed."""
    if not condition:
        raise ValueError(reason)


def digest(stream):
    """Hash a file or archive member without materializing it on disk."""
    return hashlib.file_digest(stream, 'sha256').hexdigest()


def checked(path, expected):
    """Require the retained file to match the digest in its parent receipt."""
    with path.open('rb') as stream:
        require(digest(stream) == expected, f'Digest mismatch: {path.name}')
    return path


def zip_hash(archive, name):
    """Hash an exact ZIP entry."""
    with archive.open(name) as stream:
        return digest(stream)


def original_objects(directory):
    """Read the prebuilt x64 objects directly from both pinned Cargo archives."""
    result = {}
    for crate, pin in CRATES.items():
        path = checked(directory / (crate + '.crate'), pin)
        with tarfile.open(path, 'r|gz') as archive:
            for entry in archive:
                if (entry.name != f'{crate}/lib/{IMPORT}' and
                        not re.fullmatch(r'ring-0\.17\.14/pregenerated/[^/]+-nasm\.o', entry.name)):
                    continue
                name = PurePosixPath(entry.name).name
                require(entry.isfile() and name not in result, 'Ambiguous original: ' + name)
                with archive.extractfile(entry) as stream:
                    result[name] = digest(stream)
    require(IMPORT in result and len(result) == 13, 'Unexpected original objects')
    return result


def normalized(index):
    """Preserve repetitions in the response and reject ambiguous path shortening."""
    files = index['files']
    order = index['capturedFileOrder']
    require(Counter(order) == Counter(files.keys()), 'Incomplete capture order')
    names = [PurePosixPath(path).name for path in order]
    require(len(set(n.casefold() for n in names)) == len(names), 'Ambiguous basename')
    by_name = {PurePosixPath(k).name: v for k, v in files.items()}
    response = []
    search_paths = 0
    for row in index['orderedResponse']:
        if 'file' in row:
            require(row['file'] in files, 'Unrecorded explicit file')
            response.append(('file', PurePosixPath(row['file']).name))
        else:
            argument = row['argument']
            if argument.lower().startswith('/libpath:'):
                search_paths += 1
            elif argument.upper().startswith('/NATVIS:'):
                response.append(('natvis', PurePosixPath(argument).name))
            else:
                response.append(('argument', argument))
    return names, by_name, response, search_paths


def contributions(index):
    """Bind each direct data contribution to the numbered object in that response."""
    result = []
    for row in index['dataContributions']:
        i = row['responseIndex']
        require(0 <= i < len(index['orderedResponse']), 'Invalid data response position')
        path = index['orderedResponse'][i].get('file')
        require(path and path.endswith('.rcgu.o') and row['bytes'] > 0
                and row['objectSha256'] == index['files'][path]['sha256'], 'Unbound data object')
        result.append(dict(row, name=PurePosixPath(path).name))
    return result


def differences(left, right):
    """Compare every member by ordinal, including repeated DLL names."""
    changed = []
    count = 0
    for name, a in left.items():
        b = right[name]
        require(a.get('observedMemberNames') == b.get('observedMemberNames'),
                'Different observed names: ' + name)
        if name.endswith(('.rlib', '.lib')):
            members = a['members']
            require(len(members) == len(b['members']), 'Different member count: ' + name)
            count += len(members)
            for i, (x, y) in enumerate(zip(members, b['members'])):
                if x != y:
                    require(x['name'] == y['name'] == 'lib.rmeta' and x['bytes'] == y['bytes']
                            and x['sha256'] != y['sha256'] and a['sha256'] != b['sha256'],
                            'Unexpected archive member difference: ' + name)
                    changed.append(dict(archive=name, ordinal=i, hosted=x['sha256'], guest=y['sha256']))
        if a['sha256'] != b['sha256']:
            if name.endswith('.rlib'):
                require(changed and changed[-1]['archive'] == name and a['bytes'] == b['bytes'],
                        'Unexplained archive difference: ' + name)
            else:
                require(name.endswith(('-cgu.04.rcgu.o', '-cgu.11.rcgu.o')),
                        'Unexpected input difference: ' + name)
                changed.append(dict(object=name, hosted=a['sha256'], guest=b['sha256'],
                                    hostedBytes=a['bytes'], guestBytes=b['bytes']))
        else:
            require(a == b, 'Inconsistent file record: ' + name)
    return count, changed


def tool_inputs(index, tools, originals):
    """Join the guest paths to exact SDK, VC and Rust tool archive entries."""
    names = {}
    for name in tools.namelist():
        names.setdefault(name.casefold(), []).append(name)
    matched = {}
    for path, row in index['files'].items():
        name = PurePosixPath(path).name
        if name == IMPORT:
            require(row['sha256'] == originals[IMPORT], 'Changed Windows import archive')
        elif name.endswith('.lib') or (name.endswith('.rlib') and PurePosixPath(path).parent.name == 'lib'):
            require(path.startswith('C/q/n/tools/'), 'Unrecognized tool input: ' + name)
            entries = names.get(path.removeprefix('C/q/n/tools/').casefold(), [])
            require(len(entries) == 1 and zip_hash(tools, entries[0]) == row['sha256'],
                    'Missing, ambiguous or changed tool input: ' + name)
            matched[entries[0]] = row['sha256']
    return matched


def cargo_inputs(index, units):
    """Compare target name multiplicities without guessing versions of duplicate names."""
    require(units['target'] == TARGET, 'Wrong compiler target')
    target = Counter(u['targetName'] for u in units['units']
                     if u['compiledFor'] == [TARGET] and u['kinds'] == ['lib'])
    linked = Counter()
    observed = 0
    for path, row in index['files'].items():
        if not path.endswith('.rlib') or PurePosixPath(path).parent.name == 'lib':
            continue
        match = re.fullmatch(r'lib(.+)-[0-9a-f]{16}\.rlib', PurePosixPath(path).name)
        require(match and PurePosixPath(path).parent.name == 'out', 'Unexpected target archive')
        linked[match[1]] += 1
        observed += bool(row.get('observedMemberNames'))
    require(not (linked - target), 'Archive without target library unit')
    return dict(targetLibraries=target.total(), captured=linked.total(), observedNamesIn=observed,
                absentFromCapture=target - linked, repeatedTargetNames={k: n for k, n in target.items() if n > 1})


def native_objects(files, originals):
    """Compare captured ring NASM objects to the crate and count other native names."""
    result = {}
    for prefix in ('ring', 'libsqlite3_sys'):
        rows = [v for k, v in files.items() if k.startswith('lib' + prefix + '-') and k.endswith('.rlib')]
        require(len(rows) == 1, 'Missing or duplicate native archive: ' + prefix)
        row = rows[0]
        native = {}
        for member in row['members']:
            name = PureWindowsPath(member['name']).name
            if name.endswith('.o') and not name.endswith('.rcgu.o'):
                require(name not in native, 'Duplicate native member: ' + name)
                native[name] = member['sha256']
        observed = row['observedMemberNames'].keys() & native.keys()
        if prefix == 'ring':
            nasm = {k: v for k, v in originals.items() if k != IMPORT}
            require({k: v for k, v in native.items() if k.endswith('-nasm.o')} == nasm
                    and nasm.keys() <= observed, 'Missing or changed ring NASM object')
        result[prefix] = dict(captured=len(native), observed=len(observed),
                              unobserved=sorted(native.keys() - observed), objects=native)
        if prefix == 'ring':
            result[prefix]['matchedCrateObjects'] = sorted(nasm)
    return result


def compare(role, hosted, guest, compiler, tools, originals):
    """Compare inputs for one program, keeping data offsets separate from object identity."""
    order, files, response, searches = normalized(hosted)
    other_order, other, args, other_searches = normalized(guest)
    require(order == other_order and response == args, 'Input order or argument mismatch')
    count, changed = differences(files, other)
    data = [contributions(i) for i in (hosted, guest)]
    layout = [[(r['offset'], r['bytes'], r['alignment']) for r in rows] for rows in data]
    require(layout[0] == layout[1], 'Different direct data layout')
    matched = tool_inputs(guest, tools, originals)
    cargo = cargo_inputs(hosted, compiler['compilerUnits'])
    require(cargo == cargo_inputs(guest, compiler['compilerUnits']), 'Different target groups')
    desktop = role == 'desktop'
    require((IMPORT in files) == desktop and len(matched) == (28 if desktop else 29),
            'Missing import or compiler libraries')
    require(sum(k.endswith('.rlib') for k in matched) == 13, 'Wrong Rust sysroot count')
    if desktop:
        require(data[0] == data[1] and len(changed) == 37 and all('archive' in x for x in changed),
                'Unexpected desktop differences')
    else:
        require(len(changed) == 2 and all('object' in x for x in changed)
                and [[r['responseIndex'] for r in rows] for rows in data] == [[13], [6]]
                and {x['object'] for x in changed} == {rows[0]['name'] for rows in data},
                'Unexpected worker differences')
    return dict(capturedFiles=len(files), explicitFiles=sum(k == 'file' for k, _ in response),
                librarySearchPaths=[searches, other_searches], archiveMembers=count, differences=changed,
                sysrootLibraries=sum(k.endswith('.rlib') for k in matched),
                sdkAndVcLibraries=sum(k.lower().endswith('.lib') for k in matched),
                directData=dict(hosted=data[0], guest=data[1]), toolInputs=matched, cargo=cargo,
                native={IMPORT: originals[IMPORT]} if desktop else native_objects(files, originals))


def verify(candidate, offline):
    """Bind the two hosted reproductions and local guest to the original packaged binaries."""
    directory = offline / 'guest-build/native-01'
    verified = json.loads(checked(directory / 'verified.json', GUEST).read_bytes())
    media = offline / 'candidate-media/files'
    inputs = json.loads(checked(media / 'inputs.json', MEDIA).read_bytes())
    require(verified['revision'] == inputs['revision'] == REVISION
            and verified['nativeZipSha256'] == verified['expectedZipSha256'] == PACKAGE,
            'Guest and package disagree')
    tool_pin = inputs['files']['tools.zip']
    guest_pin = verified['files']['coff.zip']
    originals = original_objects(offline / 'isolated/kit/inputs/artifacts/rust/assessment-cache/registry/cache/reviewed')
    package = candidate / 'windows-payload-x64/immich-folder-watch-windows-x64.zip'
    programs = {}
    with (zipfile.ZipFile(checked(package, PACKAGE)) as payload,
          zipfile.ZipFile(checked(directory / 'returned/coff.zip', guest_pin)) as local,
          zipfile.ZipFile(checked(media / 'tools.zip', tool_pin)) as tools):
        linker = zip_hash(tools, f'rust/lib/rustlib/{TARGET}/bin/rust-lld.exe')
        for role, pin in HOSTED.items():
            source = candidate / 'checks/hosted-comparisons-01' / (role + '.zip')
            with zipfile.ZipFile(checked(source, pin)) as archive:
                comparison = json.loads(archive.read('comparison.json'))
                require(comparison['indexSha256'] == zip_hash(archive, 'index.json'), 'Unbound hosted index')
                hosted = json.loads(archive.read('index.json'))
            guest = json.loads(local.read(role + '/index.json'))
            base = 'immich-folder-watch-windows-x64/immich-folder-watch' + ('-worker' if role == 'worker' else '')
            image = zip_hash(payload, base + '.exe')
            receipt = zip_hash(payload, base + '-compiler.json')
            compiler = json.loads(payload.read(base + '-compiler.json'))
            require(comparison['role'] == role and compiler['revision'] == comparison['revision'] == REVISION
                    and compiler['target'] == TARGET, 'Wrong hosted role or revision')
            require(image == comparison['expectedImage'] == comparison['observedImage']
                    == hosted['imageSha256'] == guest['imageSha256'] == verified['files'][role + '.exe']
                    == compiler.get('executableSha256', compiler.get('sha256')), 'Image mismatch')
            require(receipt == comparison['expectedReceipt'] == comparison['observedReceipt']
                    == verified['files'][role + '.json'], 'Compiler receipt mismatch')
            require(linker == hosted['linkerSha256'] == guest['linkerSha256']
                    == compiler['codegen']['linkerSha256'], 'Linker mismatch')
            programs[role] = dict(imageSha256=image, compilerSha256=receipt,
                                  **compare(role, hosted, guest, compiler, tools, originals))
            del hosted, guest
    return dict(revision=REVISION, target=TARGET, packageSha256=PACKAGE, linkerSha256=linker,
                guestReceipt=GUEST, mediaReceipt=MEDIA, hostedArchives=HOSTED, crates=CRATES,
                guestArchive=guest_pin, toolArchive=tool_pin, programs=programs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', type=Path, help='bc7b7918 local-1216 directory')
    parser.add_argument('offline', type=Path, help='bc7b791/offline/windows-current directory')
    args = parser.parse_args()
    print(json.dumps(verify(args.candidate, args.offline), indent=2, sort_keys=True))
