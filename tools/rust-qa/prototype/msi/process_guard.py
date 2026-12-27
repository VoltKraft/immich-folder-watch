"""Build and independently inspect the private MSI's immediate process check."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[1] / 'windows-imports'))
import windows_codegen
sys.path.insert(0, str(HERE))
import named_imports
from formats import pe_imports
from windows_codegen import ROOT, sha

SOURCE = HERE / 'process_guard.rs'
BINARY = 'process-guard.dll'
EXPORT = 'IfwObserveProcesses'
PROPERTY = 'IfwPrototypeOpen'
TARGETS = {arch: target for target, arch in windows_codegen.ARCHITECTURES.items()}
SDK = '10.0.26100.0'
LIBRARIES = {
    'x64': {'kernel32.lib': '842f5ce7ad8cf5aab7491b791e7968d2be510ae93f4019d3311797289399d221',
            'msi.lib': '95ce33c8f30d683562dd07e5e9b82f1468ff11778dd7626f7bf2499585c83e16'},
    'arm64': {'kernel32.lib': '1110e8f9bf593d2bc051a4be0660cf1d9af123975a0508f9cb2a9e83ad58adcf',
              'msi.lib': 'd5735801d78b4445eaea89d9181617b9616ff72c2ca066cf00cb7994cb2572bc'},
}
IMPORTS = {'kernel32.dll': ['CloseHandle', 'CreateToolhelp32Snapshot', 'GetLastError',
                            'Process32FirstW', 'Process32NextW'], 'msi.dll': ['#145']}


NAMED = {**IMPORTS, 'msi.dll': ['MsiSetPropertyW']}
SDK_BUILDER = '572be7712a3695912884bd517a1264d3bd512bda5f8260170ccb184cd25c48e9'


def verify_msi_library(path, machine):
    """Bind the SDK's ordinal-only PE import to its MsiSetPropertyW COFF definition."""
    data = path.read_bytes()
    if not data.startswith(b'!<arch>\n'):
        raise ValueError('Expected an SDK COFF archive')
    pos = 8
    matches = 0
    while pos < len(data):
        header = data[pos:pos + 60]
        size = int(header[48:58])
        member = data[pos + 60:pos + 60 + size]
        if header[58:60] != b'`\n' or size < 0 or len(member) != size:
            raise ValueError('Bad SDK archive member')
        pos += 60 + size + size % 2
        if member[20:].startswith(b'MsiSetPropertyW\0'):
            sig, ext, version, arch, _, length, ordinal, flags = struct.unpack_from('<HHHHIIHH', member)
            if ((sig, ext, version, arch, length, ordinal, flags) != (0, 0xffff, 0, machine, 24, 145, 0)
                    or member[20:] != b'MsiSetPropertyW\0msi.dll\0'):
                raise ValueError('Unexpected MsiSetPropertyW import object')
            matches += 1
    if matches != 1 or pos != len(data):
        raise ValueError('Expected one MsiSetPropertyW short import')


def verify_libraries(arch, hashes):
    if hashes != LIBRARIES[arch]:
        raise ValueError('Unexpected SDK import library receipt')


def inspect_image(path, target, *, named=False):
    """Check the direct export, absent loader callbacks and exact OS import set."""
    image = path.read_bytes()
    windows_codegen.inspect_pe(image, target)
    pe, = struct.unpack_from('<I', image, 60)
    opt = pe + 24
    count, = struct.unpack_from('<H', image, pe + 6)
    size, flags = struct.unpack_from('<HH', image, pe + 20)
    entry, = struct.unpack_from('<I', image, opt + 16)
    dll_flags, = struct.unpack_from('<H', image, opt + 70)
    directories, = struct.unpack_from('<I', image, opt + 108)
    if (size != 240 or not flags & 0x2000 or entry or dll_flags & 0x160 != 0x160 or directories != 16
            or any(struct.unpack_from('<Q', image, opt + 112 + index * 8)[0] for index in (9, 13, 14))):
        raise ValueError('Expected a hardened DLL without an entry point, TLS, delay imports or CLR')
    sections = [struct.unpack_from('<IIII12xI', image, opt + size + 40 * i + 8) for i in range(count)]

    def offset(rva, length, executable=False):
        for virtual, address, raw_size, raw, attributes in sections:
            delta = rva - address
            if (0 <= delta and delta + length <= min(virtual, raw_size)
                    and raw + delta + length <= len(image)
                    and attributes & 0xe0000000 == (0x60000000 if executable else 0x40000000)):
                return raw + delta
        raise ValueError('Unmapped or incorrectly protected guard section')

    export, length, _, import_size = struct.unpack_from('<4I', image, opt + 112)
    if length < 40 or import_size != 60:
        raise ValueError('Unexpected export or import directory size')
    name, base, functions, names, function_table, name_table, ordinals = struct.unpack_from(
        '<7I', image, offset(export, length) + 12)
    symbol, = struct.unpack_from('<I', image, offset(name_table, 4))
    code, = struct.unpack_from('<I', image, offset(function_table, 4))
    offset(code, 1, executable=True)
    if ((base, functions, names) != (1, 1, 1) or export <= code < export + length
            or struct.unpack_from('<H', image, offset(ordinals, 2))[0] != 0
            or any(not image.startswith((text + '\0').encode(), offset(rva, len(text) + 1))
                   for rva, text in ((symbol, EXPORT), (name, BINARY)))
            or (PROPERTY + '\0').encode('utf-16le') not in image):
        raise ValueError('Unexpected guard export or MSI property')
    imports = pe_imports(path, windows_codegen.MACHINES[target])
    if {name.lower(): sorted(entries) for name, entries in imports.items()} != (NAMED if named else IMPORTS):
        raise ValueError('Unexpected process guard imports')


def verify_codegen(record, target, *, named=False):
    pin = json.loads((ROOT / 'rust/toolchain-inputs.json').read_bytes())
    version = [f"rustc {pin['version']} ({pin['commit'][:9]} 2026-11-09)", 'binary: rustc',
               'commit-hash: ' + pin['commit'], 'commit-date: 2026-11-09', 'host: ' + target,
               'release: ' + pin['version'], 'LLVM version: 23.1.5']
    expected = dict(rustDistributionSha256=pin['targets'][target]['rust']['sha256'],
                    linker='rust-lld.exe', linkerSha256=windows_codegen.LINKERS[target],
                    linkerFlavor='lld-link', linkFlags=windows_codegen.LINK_FLAGS,
                    debugInfo=0, remappedSourceRoots=['/ifw/source'], windowsSdk=SDK,
                    coffTimestamp=0, debugDirectoryBytes=0)
    if named:
        del expected['windowsSdk']
        if record != dict(expected, rustc=version):
            raise ValueError('Unexpected named support compiler receipt')
        return
    if (not re.fullmatch(r'\d+\.\d+\.\d+', record['vcToolsVersion'])
            or record != dict(expected, rustc=version, vcToolsVersion=record['vcToolsVersion'])):
        raise ValueError('Unexpected native guard compiler receipt')


def receipt_for(arch, revision, digest, repeated, codegen, hashes):
    return dict(name=BINARY, architecture=arch, revision=revision, target=TARGETS[arch],
                sha256=digest, repeatedSha256=repeated, sourceSha256=sha(SOURCE),
                builderSha256=SDK_BUILDER, codegen=codegen,
                sdkImportLibrarySha256=hashes, imports=IMPORTS, export=EXPORT, property=PROPERTY)


def named_receipt(arch, revision, digest, codegen):
    return dict(name=BINARY, architecture=arch, revision=revision, target=TARGETS[arch],
                sha256=digest, repeatedSha256=digest, sourceSha256=sha(SOURCE),
                builderSha256=sha(Path(__file__)), codegen=codegen,
                importBuilderSha256=sha(Path(named_imports.__file__)),
                generatedImportSha256=named_imports.hashes(NAMED), imports=NAMED, export=EXPORT, property=PROPERTY)


def verify_guard(path, arch, receipt):
    """Check the extracted Binary stream on either host. The MSI caller binds the revision."""
    try:
        target = TARGETS[arch]
        revision = receipt['revision']
        codegen = receipt['codegen']
        digest = sha(path)
        named = 'generatedImportSha256' in receipt
        if named:
            if digest != named_imports.IMAGES[BINARY][arch]:
                raise ValueError('Unexpected named guard digest')
            expected = named_receipt(arch, revision, digest, codegen)
        else:
            hashes = receipt['sdkImportLibrarySha256']
            verify_libraries(arch, hashes)
            expected = receipt_for(arch, revision, digest, digest, codegen, hashes)
        if not re.fullmatch('[0-9a-f]{40}', revision) or receipt != expected:
            raise ValueError('Process guard differs from the compiler receipt or current sources')
        verify_codegen(codegen, target, named=named)
        inspect_image(path, target, named=named)
    except (AttributeError, IndexError, KeyError, TypeError, struct.error) as error:
        raise ValueError('Malformed process guard image or receipt') from error


def build_once(work, arch, env, linker, roots):
    target = TARGETS[arch]
    image, obj = work / BINARY, work / 'guard.obj'
    rustc = shutil.which('rustc.exe', path=env['PATH'])
    subprocess.run([rustc, '--edition=2024', '--crate-name=ifw_process_guard', '--crate-type=lib',
                    '--target', target, '--emit=obj', '-Cpanic=abort', '-Copt-level=2',
                    *windows_codegen.arguments(ROOT)[0], '-o', str(obj), str(SOURCE)],
                   cwd=ROOT, env=env, check=True)
    named_imports.link(linker, arch, obj, image, SOURCE, NAMED, env)
    metadata = windows_codegen.verify_image(image, [*roots, str(work)], target)
    inspect_image(image, target, named=True)
    return image, metadata


def compile_guard(destination, arch, revision):
    """Publish a new process-guard.dll only after identical, isolated native builds."""
    target = TARGETS[arch]
    env, codegen, roots, linker = windows_codegen.release(os.environ, target=target, support=True)
    with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
        image, metadata = build_once(Path(first), arch, env, linker, roots)
        repeat, metadata2 = build_once(Path(second), arch, env, linker, roots)
        if metadata != metadata2 or image.read_bytes() != repeat.read_bytes():
            raise ValueError('Independent guard builds differ')
        receipt = named_receipt(arch, revision, sha(image), {**codegen, **metadata})
        verify_guard(image, arch, receipt)
        destination.mkdir(parents=True, exist_ok=True)
        with (destination / BINARY).open('xb') as out:
            out.write(image.read_bytes())
        return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=TARGETS)
    parser.add_argument('revision')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    receipt = compile_guard(args.output, args.arch, args.revision)
    with (args.output / 'compiler.json').open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write('\n')
