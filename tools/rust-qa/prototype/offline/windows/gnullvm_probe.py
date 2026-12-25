"""Replay only our own trusted, isolated GNU LLVM builds. Never launch a Windows image."""
import argparse
from collections import Counter, defaultdict
from io import BytesIO
import json
from pathlib import Path
import runpy
import struct
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
from coff_inputs import archive_members, check_reads, sha, unpack

original_bytes = runpy.run_path(str(HERE.parents[1] / 'msi/rebuild_imports.py'))['original_bytes']
pe_imports = runpy.run_path(str(HERE.parents[2] / 'windows-imports/formats.py'))['pe_imports']
LLD = '34ff5dd1c4322b23ac9c87c60ae7ab37e4a0dbcb46de598f2722fa0b83f1215c'
TARGETS = {'x86_64': ('x64', 0x8664), 'aarch64': ('arm64', 0xaa64)}
UCRT = {
    'x86_64': '55e5a0ed31e0664e8e9076466b98255b531d4adcb117ff84bbaae6dfcc6d2e0e',
    'aarch64': '6461c3bb35bf94d1fc15c40cf74aaa590ca44d2a27977ba122da7ca957adc542',
}
WINDOWS_RS = {
    'x86_64': '7d7617eae9e20e8026c39861f3c59906772bc8370996b9de45d12f53e4c78465',
    'aarch64': 'cd18bd02383f76d06385b08252519dc0244b56db48f40ac3f5a30dbc376156bc',
}
SYSTEM = set('''kernel32 advapi32 user32 ole32 combase comctl32 shlwapi shell32 ntdll imm32 gdi32
dwmapi oleaut32 bcryptprimitives uiautomationcore uxtheme setupapi dxgi msi ws2_32 winhttp iphlpapi
crypt32 bcrypt api-ms-win-core-synch-l1-2-0'''.split())
SYSTEM.update('api-ms-win-crt-' + name + '-l1-1-0' for name in
              'stdio locale runtime heap private string math environment filesystem convert time utility'.split())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def inspect_image(path, machine, role):
    imports = pe_imports(path, machine)
    unexpected = {name.lower() for name in imports} - {name + '.dll' for name in SYSTEM}
    require(imports and not unexpected, f'Unexpected direct imports {sorted(unexpected)}')
    image = path.read_bytes()
    require(b'/probe/' not in image and b'/repo/' not in image, 'Unmapped build path')
    pe, = struct.unpack_from('<I', image, 60)
    subsystem, flags = struct.unpack_from('<HH', image, pe + 24 + 68)
    require(subsystem == (2 if role == 'desktop' else 3) and flags & 0x160 == 0x160,
            'Check subsystem, ASLR, high entropy and NX')
    require(image[pe+8:pe+12] == bytes(4), 'Unexpected timestamp')
    for index in (6, 13):
        require(struct.unpack_from('<II', image, pe + 24 + 112 + index * 8) == (0, 0),
                'Unexpected debug or delayed import directory')
    return dict(sha256=sha(path), bytes=len(image), imports=imports, subsystem=subsystem, flags=hex(flags))


def response_args(lines, files, arch, role):
    """Accept only the observed options. Replace the build's absolute map path."""
    options = set('''-lldmingw -debug:symtab -build-id:no -WX:no -verbose -timestamp:0 -opt:ref -demangle
    -auto-import -runtime-pseudo-reloc -opt:noicf -fat-lto-objects:no -alternatename:__image_base__=__ImageBase
    -subsystem:windows'''.split())
    machine = '-machine:' + TARGETS[arch][0]
    output = '-out:immich_folder_watch' + ('_worker' if role == 'worker' else '') + '.exe'
    args = []
    maps = 0
    for line in lines:
        if line.startswith('-lldmap:'):
            maps += 1
        elif line.startswith('/libpath:'):
            # LLD has expanded every library reference to an explicit input.
            continue
        elif line in options or line in (machine, output) or (
                line in files and line.endswith(('.o', '.rlib', '.a')) and line[0].isalnum()):
            args.append(line)
        else:
            raise ValueError('Unreviewed LLD argument ' + line)
    require(maps == 1 and args.count(machine) == args.count(output) == 1 and files <= set(args),
            'Missing or duplicate output, machine, map or absent input')
    return args + ['-lldmap:replay.map'], output[5:]


def mapped_objects(lines):
    sizes = Counter()
    for line in lines:
        parts = line.split()
        if len(parts) != 4 or ':(' not in parts[3]:
            continue
        name = parts[3].split(':(', 1)[0]
        if name.endswith(('.o', '.obj')) and not name.endswith('.rcgu.o') and int(parts[1], 16):
            sizes[name] += int(parts[1], 16)
    require(sizes, 'Missing native contributions')
    return sizes


def native(root, files, reads, sizes):
    sources = defaultdict(list)
    for archive, name in reads:
        if name in sizes:
            sources[name].append(archive)
    by_archive = {}
    objects = []
    for name, size in sorted(sizes.items()):
        if name in files:
            require(name.endswith('/crt2.o'), 'Unexpected loose object ' + name)
            digest, parent = sha(root/name), None
        else:
            require(len(sources[name]) == 1, 'Unresolved or ambiguous member ' + name)
            parent, = sources[name]
            library = Path(parent).name
            require(library in ('libmingw32.a', 'libmingwex.a', 'libmsvcrt.a', 'libunwind.a')
                    or (library.startswith(('libring-', 'liblibsqlite3_sys-')) and library.endswith('.rlib')),
                    'Unreviewed native contribution ' + library)
            if parent not in by_archive:
                by_archive[parent] = archive_members(root/parent)
            matches = [row['sha256'] for row in by_archive[parent] if row['name'] == name]
            require(len(matches) == 1, 'Expected one archive member ' + name)
            digest, = matches
        objects.append(dict(object=Path(name).name, library=Path(parent).name if parent else None,
                            objectSha256=digest, mappedBytes=size))
    return objects


def reference_objects(evidence):
    """The hosted records authenticate exactly the retained x64 objects, not all VC files."""
    pins = {'desktop': '8d98e19959718f841003885fbc764f22e07eb97583d1657b825fa4fe3a0d57ad',
            'worker': '8e8ed1ec84c6c36d78a88337c77ecd7c9bba18e80c392143863b7a630aaf6614'}
    objects = {}
    for role, pin in pins.items():
        path = evidence/(role + '.zip')
        require(sha(path) == pin, 'Different hosted link report')
        with ZipFile(path) as capture:
            contributions = json.loads(capture.read('comparison.json'))['nativeContributions']
        for name, row in contributions.items():
            if row['archive'].lower().endswith(('msvcrt.lib', 'vcruntime.lib')):
                require(row['candidates'] == 1, 'Ambiguous reference object')
                objects[row['memberSha256']] = name
    require(len(objects) == 34, 'Different reference object count')
    return objects


def check_members(path, fingerprint, reference):
    require(fingerprint not in reference, 'Original VC object supplied directly')
    if path.suffix not in ('.rlib', '.a'):
        return 0
    members = archive_members(path)
    for member in members:
        if member['sha256'] in reference:
            raise ValueError('Original VC object in ' + path.name + ': ' + reference[member['sha256']])
    return len(members)


def replay(work, folder, arch, role, image, reference):
    linker = work/'llvm/bin/lld'
    require(sha(linker) == LLD, 'Different linker')
    with tempfile.TemporaryDirectory(dir=work) as temporary:
        root = Path(temporary)
        files = set(unpack(folder/'link.tar', root))
        args, binary = response_args((root/'response.txt').read_text().splitlines(), files, arch, role)
        inputs = {}
        checked = 0
        for path in sorted(files):
            name = Path(path).name
            require(name not in inputs, 'Duplicate input name ' + name)
            digest = sha(root/path)
            if name == 'libwindows.0.52.0.a':
                require(digest == WINDOWS_RS[arch], 'Unmatched windows-rs import archive')
            elif path.endswith('.a') or name in ('crt2.o', 'crtbegin.o', 'crtend.o'):
                original = Path('/')/path
                require(original.is_relative_to(work/'llvm') and digest == sha(original),
                        'Unmatched toolchain input ' + path)
            checked += check_members(root/path, digest, reference)
            inputs[name] = digest
        require(inputs['libmsvcrt.a'] == UCRT[arch] == sha(work/f'llvm/{arch}-w64-mingw32/lib/libucrt.a'),
                'Unexpected C runtime archive')
        with (root/'verbose.log').open('xb') as log:
            subprocess.run([linker, '-flavor', 'link', *args], cwd=root, env={'LC_ALL': 'C'},
                           stdout=log, stderr=subprocess.STDOUT, check=True)
        require(sha(root/binary) == image['sha256'], 'Different executable after relink')
        reads = check_reads(root/'verbose.log', root, files)
        with (root/'replay.map').open() as stream:
            sizes = mapped_objects(stream)
        with (folder/'link.map').open() as stream:
            expected = {key.lstrip('/'): value for key, value in mapped_objects(stream).items()}
        require(sizes == expected, 'Native map contributions changed')
        return dict(inputs=inputs, archiveEntriesChecked=checked, objects=native(root, files, reads, sizes),
                    replaySha256=sha(root/binary))


def cargo_delta(folder, original, target):
    messages = [json.loads(line) for line in (folder/'cargo.jsonl').read_text().splitlines()]
    require(messages[-1] == dict(reason='build-finished', success=True), 'Incomplete build')
    units = []
    executables = []
    for msg in messages:
        if msg['reason'] != 'compiler-artifact':
            continue
        location, identity = msg['package_id'].rsplit('#', 1)
        if '@' in identity:
            package, version = identity.rsplit('@', 1)
        else:
            package, version = location.rsplit('/', 1)[1], identity
        if msg.get('executable'):
            executables.append(Path(msg['executable']))
        units.append(dict(package=f'{package} v{version}', targetName=msg['target']['name'],
                          kinds=sorted(msg['target']['kind']), features=sorted(msg['features']),
                          compiledFor=sorted({target if f'/{target}/release/' in p else 'host'
                                              for p in msg['filenames']})))
    require(executables == [folder.parent/'target'/target/'release'/original['binary']], 'Unexpected output')

    def normalized(records, triple):
        return Counter(json.dumps(dict(row, compiledFor=['target' if p == triple else p
                                                        for p in row['compiledFor']]), sort_keys=True)
                       for row in records)

    old = normalized(original['units'], original['target'])
    new = normalized(units, target)
    return dict(compiled=len(units), reference=len(original['units']),
                removed=[json.loads(line) for line in sorted((old-new).elements())],
                added=[json.loads(line) for line in sorted((new-old).elements())])


def probe(work, archives, evidence):
    reference = reference_objects(evidence)
    report = {}
    for arch, (label, machine) in TARGETS.items():
        target = arch + '-pc-windows-gnullvm'
        with ZipFile(BytesIO(original_bytes(archives, 'windows-compiler-' + label))) as compiler:
            for role, name in [('worker', 'build.json'), ('desktop', 'compiler.json')]:
                folder = work/f'{arch}-{role}'
                ref = json.loads(compiler.read(f'prototype-{role}/{name}'))['compilerUnits']
                delta = cargo_delta(folder, ref, target)
                image = inspect_image(work/'target'/target/'release'/ref['binary'], machine, role)
                link = replay(work, folder, arch, role, image, reference)
                report[folder.name] = dict(image=image, cargo=delta, link=link)
    return dict(images=report, linkerSha256=LLD, excludedX64Objects=reference, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('archives', type=Path)
    parser.add_argument('evidence', type=Path, help='Pinned worker.zip and desktop.zip from the hosted x64 links')
    args = parser.parse_args()
    print(json.dumps(probe(args.work.resolve(), args.archives, args.evidence), sort_keys=True, indent=2))
