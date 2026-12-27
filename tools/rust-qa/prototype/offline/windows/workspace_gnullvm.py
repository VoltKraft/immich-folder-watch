"""Cross-check the private e2845a6c Windows test suite on Linux without launching Windows images."""
import argparse
from collections import Counter
import json
import os
import re
import shutil
from pathlib import Path, PureWindowsPath
import struct
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
try:
    from gnullvm import PINS, probe
finally:
    sys.path.pop(0)

REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
ARCHIVE = 'e7441f8353ba73304181d120527e9f609fc2b20c7f548d3fa11e91cb20aec01e'
TARGET = 'x86_64-pc-windows-gnullvm'
WORK = Path('/scratch/work')
check = probe.require


def capture(args, additional_crates=()):
    """Run Cargo's Linux rustc command. Keep only the measurements from our own link."""
    additional = any(name in additional_crates for flag, name in zip(args, args[1:]) if flag == '--crate-name')
    check(shutil.which(args[0]) == '/host/bin/rustc' and ('--test' in args or 'snapshot_rows' in args or additional),
          'Use only the isolated Linux compiler for Windows workspace tests')
    check(TARGET in args and '--out-dir' in args, 'Expected an explicit LLVM-MinGW output')
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        link = folder / 'link.tar'
        command = [*args, f'-Clink-arg=-Wl,--reproduce={link},-Map,{folder}/link.map']
        # Forward just Cargo's documented jobserver pipe to rustc.
        jobserver = re.search(r'--jobserver-auth=(\d+),(\d+)', os.environ.get('CARGO_MAKEFLAGS', ''))
        descriptors = tuple(map(int, jobserver.groups())) if jobserver else ()
        result = subprocess.run(command, pass_fds=descriptors)
        if result.returncode:
            raise SystemExit(result.returncode)
        files = set(probe.unpack(link, folder))
        lines = (folder / 'response.txt').read_text().splitlines()
        output, = (line[5:] for line in lines if line.startswith('-out:'))
        check(Path(output).name == output and output.endswith('.exe'), 'Unexpected linker output')
        entries = 0
        inputs = {}
        for path in sorted(files):
            name = Path(path).name
            check(name not in inputs and name.endswith(('.rlib', '.o', '.a')), 'Unexpected link input ' + name)
            digest = probe.sha(folder / path)
            if name.endswith('.a') or name in ('crt2.o', 'crtbegin.o', 'crtend.o'):
                original = Path('/') / path
                check(original.is_relative_to(WORK / 'llvm') and probe.sha(original) == digest,
                      'Unexpected system library ' + name)
            entries += probe.check_members(folder / path, digest, PINS['excludedX64Objects'])
            inputs[name] = digest
        with (folder / 'link.map').open() as stream:
            objects = probe.mapped_objects(stream)
        built = Path(args[args.index('--out-dir') + 1]) / output
        data = dict(sha256=probe.sha(built), entries=entries, files=len(files), inputs={k: v for k, v in inputs.items()
                    if k.endswith('.a') or k in ('crt2.o', 'crtbegin.o', 'crtend.o')},
                    objects={Path(k).name: v for k, v in objects.items()})
        with (WORK / 'captures' / (output + '.json')).open('x') as out:
            json.dump(data, out, sort_keys=True)


def units(stream, prefix):
    """Compare actual Cargo identities and features, accounting for the two checkout roots."""
    messages = [json.loads(line) for line in stream.splitlines()]
    check(messages and messages[-1] == {'reason': 'build-finished', 'success': True}, 'Incomplete Cargo stream')
    counts, programs = Counter(), {}
    for message in messages:
        if message['reason'] != 'compiler-artifact':
            continue
        target, profile = message['target'], message['profile']
        key = (message['package_id'].removeprefix(prefix), target['name'], tuple(target['kind']),
               tuple(sorted(message['features'])), profile['test'], profile['opt_level'],
               profile['debug_assertions'], profile['overflow_checks'])
        counts[key] += 1
        if message.get('executable') and (profile['test'] or target['name'] == 'snapshot_rows'):
            check(key not in programs, 'Duplicate executable identity')
            programs[key] = message['executable']
    check(programs, 'Missing executable records')
    return counts, programs


def compare(original, fresh):
    old, before = units(original, 'path+file:///D:/a/immich-folder-watch/immich-folder-watch/')
    new, after = units(fresh, 'path+file:///scratch/rebuild/project/')
    check(old == new and before.keys() == after.keys(), 'Different Cargo selection')
    return old.total(), {key: (PureWindowsPath(before[key]).name, after[key]) for key in before}


def imports(path, cross):
    libraries = probe.pe_imports(path, 0x8664)
    if cross:
        for dll, names in libraries.items():
            check(dll.lower() in {name + '.dll' for name in probe.SYSTEM}
                  or (dll.lower() == 'userenv.dll' and names == ['GetUserProfileDirectoryW']),
                  'Unexpected import ' + dll)
        raw = path.read_bytes()
        pe, = struct.unpack_from('<I', raw, 60)
        check(raw[pe+8:pe+12] == bytes(4), 'Unexpected timestamp')
        subsystem, flags = struct.unpack_from('<HH', raw, pe + 24 + 68)
        check(subsystem == 3 and flags & 0x160 == 0x160, 'Different subsystem or protection flags')
        for index in (6, 13):
            check(struct.unpack_from('<II', raw, pe + 24 + 112 + index * 8) == (0, 0),
                  'Debug or delayed import directory')
    return dict(total=sum(map(len, libraries.values())),
                ucrt=sum(len(v) for k, v in libraries.items() if k.lower().startswith('api-ms-win-crt-')),
                vc=sum(len(v) for k, v in libraries.items() if k.lower().startswith('vcruntime')),
                userenv=sum(len(v) for k, v in libraries.items() if k.lower() == 'userenv.dll'))


def check_executable(work, path, profile):
    absolute = Path(path)
    relative = absolute.relative_to(WORK / 'target' / TARGET / profile)
    root = work / 'target' / TARGET / profile
    output = root / relative
    check('..' not in relative.parts and output.resolve().is_relative_to(root.resolve())
          and output.suffix == '.exe' and output.is_file() and not output.is_symlink(),
          'Different cross-build output')
    return output


def inspect(work, original):
    check(probe.sha(original) == ARCHIVE, 'Different original workspace archive')
    rows, counts = [], []
    with ZipFile(original) as archive, tempfile.TemporaryDirectory() as tmp:
        manifest = json.loads(archive.read('build.json'))
        check(manifest['revision'] == REVISION and manifest['target'] == 'x86_64-pc-windows-msvc',
              'Wrong Windows reference')
        for stream, profile, expected in [('compiler.jsonl', 'debug', 43), ('snapshot-compiler.jsonl', 'release', 1)]:
            artifacts, pairs = compare(archive.read(stream), (work / stream).read_bytes())
            counts.append(artifacts)
            check(len(pairs) == expected, 'Unexpected number of programs')
            for key, (name, path) in sorted(pairs.items()):
                old = Path(tmp) / 'reference.exe'
                old.write_bytes(archive.read(name))
                record = manifest['binaries'][name] if profile == 'debug' else manifest['snapshotReader']
                check(probe.sha(old) == record['sha256'], 'Different reference image')
                fresh = check_executable(work, path, profile)
                rows.append(dict(package=key[0], target=key[1], kind=key[2], profile=profile,
                                 original=imports(old, False), current=imports(fresh, True),
                                 originalName=name, name=fresh.name, sha256=probe.sha(fresh)))
    check(len({row['name'] for row in rows}) == 44, 'Duplicate output names')
    return dict(revision=REVISION, target=TARGET, cargoArtifacts=counts, programs=rows, distributionApproved=False)


def static_inputs(kit):
    """Use the verified original application links as the comparison set for native inputs."""
    inputs, objects = {}, set()
    for role, expected in [('desktop', 'c402402e8829c0de50dbf32ab8fc9251ace57de62a2a381bf3129893b3f07e48'),
                           ('worker', 'fec9f8db5917f8717f11c3b47450af41dddc1ace6599e7644372ad42da3cc38b')]:
        path = kit / 'reference' / (role + '.json')
        check(probe.sha(path) == expected, 'Different product link receipt')
        link = json.loads(path.read_bytes())['gnullvm']
        inputs.update(link['inputs'])
        objects.update(row['object'] for row in link['objects'])
    return inputs, objects


def check_capture(capture, image, inputs, objects):
    check(capture['sha256'] == image and capture['entries'] > 0 and capture['files'] > 0,
          'Unbound link capture')
    native = capture['inputs']
    check(native.get('libmsvcrt.a') == probe.UCRT['x86_64'] and all(
        inputs.get(name) == digest for name, digest in native.items()), 'Changed native library')
    names = capture['objects']
    extra = 'lib64_libmingwex_a-isnan.o'
    check(names and all(size > 0 for size in names.values())
          and set(names) <= objects | {extra}, 'Different mapped object')
    if extra in names:
        check('libmingwex.a' in native and names[extra] == 39, 'Different isnan contribution')
    return extra in names


def verify(work, observed, kit, original):
    """Compare two fresh Linux builds to the archived Windows Cargo selection and to each other."""
    check(probe.sha(kit / 'kit.json') == '2edaf65c083701c8d0131296abd40e3a4882fcb09459d0a41ca527b64cac2afa',
          'Different filtered kit')
    check(probe.sha(kit.parent / 'rebuild/sources.json') ==
          'd0efedc6a35d7a83a1bed3f2c8af908e699875de4c197dd8573056a6c6fa7c81', 'Different source projection')
    first = inspect(work, original)
    second = inspect(observed, original)
    check(first == second, 'Different compiler selection or image bytes between builds')
    inputs, objects = static_inputs(kit)
    archive = work / 'llvm/x86_64-w64-mingw32/lib/libmingwex.a'
    check(probe.sha(archive) == inputs[archive.name], 'Different math library')
    matches = [row['sha256'] for row in probe.archive_members(archive) if row['name'] == 'lib64_libmingwex_a-isnan.o']
    check(matches == ['616fad7e9194350aeea89bd9e62d2c024d1f6116993991b03957d11e32a4ecb9'],
          'Different isnan archive member')
    files = observed / 'captures'
    check({path.name for path in files.iterdir()} == {r['name'] + '.json' for r in first['programs']},
          'Unexpected link capture set')
    counts, names, libraries = Counter(), set(), set()
    for row in first['programs']:
        link = json.loads((files / (row['name'] + '.json')).read_bytes())
        row['isnan'] = check_capture(link, row['sha256'], inputs, objects)
        counts.update(files=link['files'], entries=link['entries'], isnan=int(row['isnan']))
        names.update(link['objects'])
        libraries.update(link['inputs'])
    first['links'] = dict(counts, objectNames=len(names), nativeInputs=len(libraries),
                          excludedObjects=len(PINS['excludedX64Objects']))
    return first


if __name__ == '__main__':
    if sys.argv[1:2] == ['capture']:
        capture(sys.argv[2:])
        raise SystemExit()
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('work', 'observed', 'kit', 'original'):
        parser.add_argument(name, type=Path)
    print(json.dumps(verify(**vars(parser.parse_args())), indent=2, sort_keys=True))
