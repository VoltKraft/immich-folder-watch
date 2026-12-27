"""Private e2845a6c source and object comparison for ring 0.17.14. No application execution."""
import argparse
from contextlib import ExitStack
import io
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tarfile
from zipfile import ZipFile

search = sys.path[:]
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import assembly_regeneration as assembly
    from assembly_regeneration import require, sha
    import recipient_sources as stage
finally:
    sys.path[:] = search

DECISIONS = 'd061e31e801e996e17839865935b28979987acc88db36ae40a474496d6c92ee0'
NASM = 'b8f669038b178d8b151acf3d2f74633766a34d5e94f893c28bacf25cd0e5927a'
LINUX = 'artifacts/rust/cargo-home/registry/cache/reviewed/ring-0.17.14.crate'
WINDOWS = 'inputs/artifacts/rust/assessment-cache/registry/cache/reviewed/ring-0.17.14.crate'
HEADER = 'ring_core_generated/prefix_symbols_nasm.inc'
# Match the original prefix lengths so offsets, alignment and debug lengths need no adjustment.
SOURCE = '/crate/inputs-review-nasm-data/'
DEST = '/crate/object-review-nasm-data/'


def crate(stream, path):
    with tarfile.open(fileobj=stream, mode='r|') as archive:
        members = []
        for item in archive:
            if item.name == path:
                require(item.isfile() and item.size <= 2 << 20 and not members, 'Invalid ring member')
                members.append(archive.extractfile(item).read())
    require(len(members) == 1 and sha(members[0]) == assembly.CRATE, 'Unexpected ring input')
    return members[0]


def source_inputs(transfer, staged):
    # The same ring archive must be available before and after each base64 projection.
    with transfer.open('rb') as raw:
        require(stage.digest(raw) == stage.TRANSFER, 'Unexpected QA transfer')
        raw.seek(0)
        with ZipFile(raw) as qa:
            for flavor in ('rust-linux-inputs-x86_64', 'rust-linux-inputs-aarch64-experimental', 'windows-x64-sources'):
                windows = flavor.startswith('windows')
                archive = 'windows-x64-sources.tar' if windows else 'candidate/originals.tar'
                with qa.open(f'archives/{flavor}-{stage.REVISION}.zip') as inner, ZipFile(inner) as kit:
                    with kit.open(archive) as stream:
                        crate(stream, WINDOWS if windows else LINUX)
    for name, path in [('projected.tar', LINUX), ('filtered.tar', WINDOWS)]:
        with (staged / name).open('rb') as stream:
            require(stage.digest(stream) == stage.EXPECTED[name], 'Unexpected ' + name)
            stream.seek(0)
            data = crate(stream, path)
    return assembly.provenance.unpack(data, 'ring-' + assembly.VERSION)


def windows_inputs(review, files, selections):
    require(review['revision'] == stage.REVISION, 'Wrong MSI revision')
    result = {}
    for arch, cpu in [('x64', 'x86_64'), ('arm64', 'aarch64')]:
        target = review['targets'][arch]
        programs = target['programs']
        editor = programs['immich-folder-watch.exe']
        worker = programs['immich-folder-watch-worker.exe']
        package = 'ring v' + assembly.VERSION
        require(package in worker['inputs'] and package not in editor['inputs'] and not editor['nativeMembers'],
                'Changed Windows program scope')
        credits = worker['nativeTerms']['ring']['objects']
        members = worker['nativeMembers']
        generated = selections[cpu + '-pc-windows-msvc']['generatedFrom']
        selected = {path: gen for path, gen in generated.items() if not path.endswith('.asm')}
        observed = {}
        for name, row in members.items():
            path = row['candidate']
            if path == 'sqlite3/sqlite3.c':
                continue
            generator = row['generator']
            require(sha(files[path]) == row['candidateSha256'] and credits[name]['creditSource'] == (generator or path),
                    'Wrong ring source or credit ' + name)
            if path.startswith('pregenerated/'):
                direct = arch == 'x64'
                require(row['exactObject'] is direct and path not in observed and
                        (not direct or (Path(path).name == name and row['memberSha256'] == sha(files[path]))),
                        'Wrong object identity ' + name)
                observed[path] = generator
        require(credits.keys() == {name for name, row in members.items() if row['candidate'] != 'sqlite3/sqlite3.c'}
                and observed == selected and len(observed) == (12 if arch == 'x64' else 11),
                'Unexpected generated Windows inputs')
        result[arch] = dict(msiSha256=target['msiSha256'], worker=observed)
    return result


def nasm_header(build):
    """Repeat the win32 and win64 branches of the pinned build.rs prefix writer."""
    table = build.decode()
    rename = re.findall(r'\("(\w+)", "(\w+)"\)', table.split('static SYMBOLS_TO_RENAME:')[1].split('];')[0])
    symbols = re.findall(r'"(\w+)"', table.split('static SYMBOLS_TO_PREFIX:')[1].split('];')[0])
    require((len(rename), len(symbols)) == (7, 155), 'Unexpected prefix table')
    names = rename + [(name, 'ring_core_0_17_14__' + name) for name in symbols]

    def block(prefix):
        return ''.join(f'%define {prefix}{old} {prefix}{new}\n' for old, new in names)

    guard = 'ring_core_generated_PREFIX_SYMBOLS_NASM_INC'
    return (f'\n%ifndef {guard}\n%define {guard}\n\n%ifidn __OUTPUT_FORMAT__,win32\n'
            + block('_') + '\n%else\n' + block('') + '\n%endif\n%endif\n').encode()


def isolated(inputs, source, output, *arguments, nasm=None):
    """Supply only verified input bytes. Keep the existing namespace and filesystem controls."""
    cmd = ['/usr/bin/unshare', '--user', '--map-current-user', '--net', '--',
           '/usr/bin/python3', '-ISB', '-c', assembly.CHECK_NET, os.readlink('/proc/self/ns/net'),
           '/usr/bin/bwrap', '--unshare-user', '--disable-userns', '--assert-userns-disabled',
           '--unshare-pid', '--unshare-ipc', '--unshare-uts', '--die-with-parent', '--new-session',
           '--cap-drop', 'ALL', '--clearenv', '--setenv', 'PATH', '/usr/bin:/bin', '--setenv', 'LC_ALL', 'C']
    for path in assembly.RUNTIME:
        cmd.extend(['--ro-bind', path, path])
    files = {SOURCE + name: raw for name, raw in inputs.items()}
    require(source in inputs and re.fullmatch(r'[\w.-]+\.(?:asm|S|o)', output)
            and all(re.fullmatch(r'(?:[\w-]+/)*[\w-]+\.(?:pl|asm|inc)', name) for name in inputs),
            'Unexpected input path')
    if nasm is not None:
        require(sha(nasm) == NASM, 'Unreviewed assembler')
        files['/usr/bin/nasm'] = nasm
    original = 'system {"/usr/bin/perl"} "/usr/bin/perl", $source, "elf", $dest;'
    require(assembly.RUN.count(original) == 1, 'Review changed generator control')
    runner = assembly.RUN.replace(original, 'system { $ARGV[2] } @ARGV[2 .. $#ARGV];')
    with ExitStack() as stack:
        descriptors = []
        for path, data in files.items():
            fd = os.memfd_create('private-ring-input')
            stack.callback(os.close, fd)
            require(os.write(fd, data) == len(data), 'Incomplete private input')
            os.lseek(fd, 0, os.SEEK_SET)
            descriptors.append(fd)
            if path == '/usr/bin/nasm':
                cmd.extend(['--perms', '0555'])
            cmd.extend(['--ro-bind-data', str(fd), path])
        cmd.extend(['--dev-bind', '/dev/null', '/dev/null', '--size', str(2 << 20), '--tmpfs', DEST.rstrip('/'),
                    '--chdir', '/crate', '--remount-ro', '/', '--',
                    '/usr/bin/perl', '-e', runner, SOURCE + source, DEST + output, *arguments])
        result = subprocess.run(cmd, env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}, cwd='/',
                                stdin=subprocess.DEVNULL, capture_output=True, pass_fds=tuple(descriptors), timeout=15)
    require(result.returncode == 0 and not result.stderr,
            'Isolation failure for ' + output + ': ' + result.stderr[:300].decode('ascii', 'replace'))
    return result.stdout


def compare_object(name, original, rebuilt):
    """Require a full-file match except timestamp, two CodeView paths and .file auxiliary data."""
    require(len(original) == len(rebuilt) >= 60, 'Changed size ' + name)
    symbols = struct.unpack_from('<I', original, 8)[0]
    debug_size, debug_start = struct.unpack_from('<16xII', original, 20)
    require(original[20:28] == b'.debug$S' and original[symbols:symbols+8] == b'.file\0\0\0'
            and original[symbols+17:symbols+18] == b'\x01', 'Unexpected COFF layout')
    actual = bytearray(rebuilt)
    actual[4:8] = original[4:8]
    debug = rebuilt[debug_start:debug_start+debug_size]
    recorded_prefix = None
    for folder, suffix in [(SOURCE, '.asm'), (DEST, '.o')]:
        leaf = Path(name).with_suffix(suffix).name.encode() + b'\0'
        marker = folder.encode() + leaf
        require(debug.count(marker) == 1, 'Expected one CodeView path')
        start = debug_start + debug.index(marker)
        prefix = original[start:start+len(folder)]
        require(prefix.endswith(b'\\pregenerated\\') and original[start+len(folder):][:len(leaf)] == leaf,
                'Wrong archived debug path')
        require(recorded_prefix in (None, prefix), 'Inconsistent archived paths')
        recorded_prefix = prefix
        actual[start:start+len(folder)] = prefix
        if folder == SOURCE:
            require(rebuilt[symbols+18:symbols+36] == folder.encode()[:18], 'Wrong .file record')
            actual[symbols+18:symbols+36] = prefix[:18]
    require(actual == original, 'Different regenerated COFF ' + name)


def regenerate(files, selections, nasm):
    header = nasm_header(files['build.rs'])
    require(header == files['pregenerated/' + HEADER], 'Changed NASM header')
    targets = {p: gen for target in selections.values() for p, gen in target['generatedFrom'].items()
               if not p.endswith('.o')}
    # Also exercise the five out-of-scope Win32 objects present in the archive.
    generators = {Path(path).stem: path for path in files if path.endswith('.pl')}
    for path in files:
        if path.endswith('-win32n.asm'):
            targets[path] = generators[Path(path).name.removesuffix('-win32n.asm')]
    require(len(targets) == 51, 'Different source coverage')
    report = {}
    objects = set()
    for path, gen in sorted(targets.items()):
        output = Path(path).name
        flavor = Path(path).stem.rsplit('-', 1)[1]
        if flavor == 'win32n':
            helpers = ['x86asm.pl', 'x86nasm.pl']
        else:
            helpers = ['x86_64-xlate.pl' if flavor in ('elf', 'nasm') else 'arm-xlate.pl']
        inputs = {p: files[p] for p in [gen] + ['crypto/perlasm/' + name for name in helpers]}
        args = ['-fPIC'] if flavor == 'win32n' else []
        raw = isolated(inputs, gen, output, '/usr/bin/perl', SOURCE + gen, flavor, *args, DEST + output)
        require(files[path] == raw, 'Different generated source ' + path)
        report[path] = dict(generator=gen, sha256=sha(raw), bytes=len(raw))
        if path.endswith('.asm'):
            name = Path(output).with_suffix('.o').name
            fmt = 'win32' if flavor == 'win32n' else 'win64'
            data = isolated({output: raw, HEADER: header}, output, name,
                            '/usr/bin/nasm', '-o', DEST + name, '-f', fmt, '-i', 'include/', '-i', SOURCE,
                            '-Xgnu', '-gcv8', SOURCE + output, nasm=nasm)
            original = files['pregenerated/' + name]
            compare_object(name, original, data)
            objects.add('pregenerated/' + name)
            report[path].update(object=name, originalSha256=sha(original), objectBytes=len(data))
    require(objects == {p for p in files if p.endswith('.o')} and len(objects) == 17, 'Unexpected object inventory')
    return report


def verify(transfer, staged, decisions, assembler):
    files = source_inputs(transfer, staged)
    selections = assembly.provenance.source_notices.ring_targets(files['build.rs'], files)
    data = assembly.provenance.authenticated(decisions, DECISIONS, 16 << 20)
    with ZipFile(io.BytesIO(data)) as archive:
        windows = windows_inputs(json.loads(archive.read('link/review.json')), files, selections)
    nasm = assembly.provenance.authenticated(assembler, NASM, 2 << 20)
    return dict(revision=stage.REVISION, crateSha256=assembly.CRATE, assemblerSha256=NASM,
                transferSha256=stage.TRANSFER, decisionsSha256=DECISIONS, windows=windows,
                distributionApproved=False, independentRecipient=False,
                runtime={p: sha(Path(p).read_bytes()) for p in assembly.RUNTIME},
                sources=regenerate(files, selections, nasm))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('transfer', 'staged', 'decisions', 'assembler'):
        parser.add_argument(name, type=Path)
    print(json.dumps(verify(**vars(parser.parse_args())), indent=2, sort_keys=True))
