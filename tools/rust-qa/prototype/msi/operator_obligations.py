"""Check whether the two Windows support links need any SDK library or ordinal as input."""
import argparse
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import process_guard
import build_windows_launcher as launcher
from archive_rights import original
from license_review import archive, encode, require
from operator_notices import readback
from paired_rights import CURRENT
from rebuild_imports import (GUARD, HOST, LLD, ROOT, SOURCES, STARTER, TARGETS, check_control, checked,
                             definition, digest, imports, metadata)


def declarations(source, program):
    """Read only the two pinned sources' simple extern blocks. Do not copy PE hints."""
    blocks = re.findall(r'#\[link\(name = "(\w+)"\)\]\s+unsafe extern "system" \{([^{}]+)\}', source)
    expected = launcher.IMPORTS if program == STARTER else {**process_guard.IMPORTS, 'msi.dll': ['MsiSetPropertyW']}
    names = {dll + '.dll': sorted(re.findall(r'\bfn (\w+)\(', body)) for dll, body in blocks}
    require(len(blocks) == len(expected) and names == expected, 'Unexpected source declarations')
    return {('msi' if dll == 'msi.dll' else dll[:-4].upper()) + '.dll': dict.fromkeys(entries, 0)
            for dll, entries in names.items()}


def code(image):
    pe, = struct.unpack_from('<I', image, 60)
    count, = struct.unpack_from('<H', image, pe + 6)
    size, = struct.unpack_from('<H', image, pe + 20)
    rows = [struct.unpack_from('<8s8xII12xI', image, pe + 24 + size + 40*i) for i in range(count)]
    executable = [(name, length, offset) for name, length, offset, flags in rows if flags & 0x20000000]
    require(len(executable) == 1, 'Expected one executable section')
    name, length, offset = executable[0]
    require(name.rstrip(b'\0') == b'.text' and 0 < length <= len(image) - offset, 'Unexpected code span')
    return image[offset:offset+length]


def build(work, tools, arch, program, image, receipt):
    folder = work / program.split('.')[0]
    folder.mkdir()
    target = TARGETS[arch]
    source, pin = SOURCES[program]
    if program == STARTER:
        pin = launcher.SOURCE_SHA256
        crate, kind, flags = 'ifw_windows_portable_start', 'bin', ['/entry:ifw_start', '/subsystem:windows']
    else:
        crate, kind, flags = 'ifw_process_guard', 'lib', ['/dll', '/noentry', '/export:IfwObserveProcesses']
        process_guard.verify_libraries(arch, receipt['sdkImportLibrarySha256'])
    data = subprocess.check_output(['git', 'show', CURRENT + ':' + source], cwd=ROOT)
    require(digest(data) == receipt['sourceSha256'] == pin and digest(image) == receipt['sha256']
            and receipt['revision'] == CURRENT and receipt['target'] == target, 'Different compiler receipt')
    libraries = declarations(data.decode(), program)
    (folder / 'input.rs').write_bytes(data)

    def run(*command):
        subprocess.run(command, cwd=folder, env={'TMPDIR': str(folder)}, check=True)

    run(tools / 'bin/rustc', '--sysroot', work, '--edition=2024', '--crate-name', crate,
        '--crate-type', kind, '--target', target, '--emit=obj', '-Cpanic=abort',
        '-Copt-level=2', '-Cdebuginfo=0', '-o', 'input.obj', 'input.rs')

    def link(label, specs, *, hints=False):
        out = folder / label
        out.mkdir()
        libs = []
        for dll, symbols in specs.items():
            spec, lib = out / (dll + '.def'), out / (dll + '.lib')
            spec.write_text(definition(dll, symbols, hints), encoding='ascii')
            run(tools / LLD, '-flavor', 'link', '/lib', '/machine:' + arch, '/def:' + str(spec), '/out:' + str(lib))
            libs.append(lib)
        path = out / program
        run(tools / LLD, '-flavor', 'link', '/nologo', '/nodefaultlib', *flags, '/machine:' + arch,
            '/dynamicbase', '/highentropyva', '/nxcompat', '/opt:ref', '/incremental:no',
            '/timestamp:0', '/debug:none', '/out:' + str(path), 'input.obj', *libs)
        return path

    path = link('named', libraries)
    process_guard.windows_codegen.verify_image(path, [str(work)], target)
    named = path.read_bytes()
    require(link('repeat', libraries).read_bytes() == named, 'Different repeated link')
    tables = process_guard.pe_imports(path, process_guard.windows_codegen.MACHINES[target])
    require({dll: sorted(names) for dll, names in tables.items()} ==
            {dll: sorted(names) for dll, names in libraries.items()}, 'Different named imports')
    for entries in libraries.values():
        for name in entries:
            key = name.encode() + b'\0'
            require(named.count(key) == named.count(b'\0\0' + key) == 1, 'Different import hint')
    if program == GUARD:
        control = link('ordinal', {**libraries, 'msi.dll': {'MsiSetPropertyW': '#145'}})
        process_guard.inspect_image(control, target)
        zero = control.read_bytes()
    else:
        launcher.inspect_image(path, target)
        zero = named
    historical = imports(arch, program, current=True)
    require(link('historical', historical, hints=True).read_bytes() == image, 'Different historical replay')
    check_control(image, zero, historical)
    require(code(named) == code(image), 'Different machine code')
    return dict(originalSha256=digest(image), sourceSha256=pin, namedSha256=digest(named),
                namedImports=tables, controlSha256=digest(zero), codeSha256=digest(code(image)),
                originalSdkInputs=receipt['sdkImportLibrarySha256'])


def review(archives, rust_std, tools):
    for path, pin in HOST.items():
        checked(tools / path, pin)
    pins = json.loads(checked(ROOT / 'rust/toolchain-inputs.json',
                              '942619e0b7dc58c2e5439d5dd5f8bf4d185a25f799ba3f9010e809de8243b51c'))
    lines = checked(ROOT / 'docs/rust/candidate-6860e960.sha256',
                    '69e5db3825eb446035235d5292b9cdc377f52ddbc48a250b521fa6e4bddb82da').decode().splitlines()
    hashes = {name: sha for sha, name in (line.split() for line in lines)}
    results = {}
    for arch, target in TARGETS.items():
        facts = readback(archives, arch, hashes)
        raw = original(archives, f'windows-support-{arch}-{CURRENT}.zip', hashes)
        pin = pins['targets'][target]['rust-std']['sha256']
        with tempfile.TemporaryDirectory() as work, archive(raw) as z:
            files, _ = metadata(checked(rust_std / (target + '.tar.xz'), pin), target, Path(work))
            images = {}
            for name, base, record in [(STARTER, 'prototype-worker/', 'launcher-compiler.json'),
                                       (GUARD, 'process-guard/', 'compiler.json')]:
                receipt = json.loads(z.read(base + record))
                require(receipt['sha256'] == facts['images'][name]['sha256'], 'Different installed image')
                images[name] = build(Path(work), tools, arch, name, z.read(base + name), receipt)
            results[arch] = dict(msiSha256=facts['msiSha256'], images=images, metadata=files, rustStdSha256=pin)
    return dict(revision=CURRENT, host=HOST, targets=results, windowsExecutionVerified=False,
                operatorEntitlementsVerified=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('rust_std', type=Path)
    parser.add_argument('--toolchain', type=Path, default=ROOT / 'artifacts/rust/toolchain')
    args = parser.parse_args()
    sys.stdout.buffer.write(encode(review(args.archives, args.rust_std, args.toolchain.resolve())))
