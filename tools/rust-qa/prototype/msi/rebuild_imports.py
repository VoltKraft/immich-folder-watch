"""Reproduce the historical Windows inputs or verify the new starter with Linux Rust and generated OS imports."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[4]
REVISION = '0caf81653c615fa148419f7e68d19b46aa8a39ba'
STARTER = 'Start-Immich-Folder-Watch.exe'
GUARD = 'process-guard.dll'
TARGETS = {'x64': 'x86_64-pc-windows-msvc', 'arm64': 'aarch64-pc-windows-msvc'}
SOURCES = {
    STARTER: ('rust/apps/windows-portable-start/main.rs',
              '4b2fc88f968cd48bb9c357d008b73fbfba7bf5748d05a4c19355602a66551277'),
    GUARD: ('tools/rust-qa/prototype/msi/process_guard.rs',
            '2b2ee6541ece20edbd14e7c733f429996358482f99cde09bbf54cb0086fa0841'),
}
LLD = 'lib/rustlib/x86_64-unknown-linux-gnu/bin/rust-lld'
HOST = {
    LLD: '9fe419ad20d121580a5289b36b4c32a1d4ce13cf6c5d113d71d890a1a43cdeba',
    'bin/rustc': '5073422953727c9427a76b7fce03aa9404da46315e5a1e4965389512a41e8db0',
    'lib/librustc_driver-62d0ff9ea62999cc.so': '20629597820a2c395b11ffa497fd1d0a7967583694e3766158f58c32b5e538da',
    'lib/libLLVM.so.23.1-rust-1.100.0-stable': '517f2e2d3762ccd6fe742c1b2fc720f447777c2589c99f58e7d12bfacf7b908c',
}
MIT = 'b71bd43a069ca0641a9ecfe585ca7b3c53b5cc1608f8b68321168698e28b5ea1'
NOTICES = ('native-followup', 'portable-source-credits', 'ports-supplement')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, expected):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError(f'Unexpected SHA-256 for {path.name}')
    return data


def metadata(raw, target, sysroot):
    """Populate only two metadata files. No Rust archive or Windows library enters the link."""
    base = f'rust-std-1.100.0-{target}'
    relative = Path('lib/rustlib') / target / 'lib'
    folder = sysroot / relative
    folder.mkdir(parents=True)
    pattern = rf'{base}/rust-std-{target}/{relative}/lib(core|compiler_builtins)-[a-f0-9]{{16}}\.rmeta'
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:xz') as archive:
        license_text = archive.extractfile(base + '/LICENSE-MIT').read()
        files = {}
        for member in archive:
            match = re.fullmatch(pattern, member.name)
            if not match:
                continue
            if not member.isfile() or match[1] in files:
                raise ValueError('Ambiguous Rust metadata')
            data = archive.extractfile(member).read()
            (folder / Path(member.name).name).write_bytes(data)
            files[match[1]] = digest(data)
    if set(files) != {'core', 'compiler_builtins'} or digest(license_text) != MIT:
        raise ValueError('Missing Rust metadata or different Rust license')
    return files, license_text


def original_bytes(archives, stem):
    name = f'{stem}-{REVISION}.zip'
    manifest = checked(ROOT / 'docs/rust/candidate-0caf8165.sha256',
                       '57e62b6b26aa5de4ae474e9a9454c213922cf26b32cc1ce6c5f576afddb2c919').decode().splitlines()
    expected, = [line.split()[0] for line in manifest if line.endswith('  ' + name)]
    return checked(archives / name, expected)


def originals(archives, arch, grant):
    prefix = 'immich-folder-watch-windows-' + arch
    raw = original_bytes(archives, 'windows-payload-' + arch)
    with ZipFile(io.BytesIO(raw)) as payload:
        guard = payload.read('process-guard/' + GUARD)
        with ZipFile(io.BytesIO(payload.read(prefix + '.zip'))) as portable:
            launcher = portable.read(prefix + '/' + STARTER)
            with ZipFile(io.BytesIO(portable.read(prefix + '/third-party-notices.zip'))) as notices:
                for source in NOTICES:
                    if grant not in notices.read(f'repository/rust/audit/notices/{source}.md'):
                        raise ValueError('Different Rust notice in ' + source)
    return {GUARD: guard, STARTER: launcher}, digest(raw)


def imports(arch, program, *, current=False):
    """Named import hints observed in the PEs. Only MsiSetPropertyW uses an ordinal."""
    if program == GUARD:
        return {'KERNEL32.dll': dict(CloseHandle=162, CreateToolhelp32Snapshot=285, GetLastError=658,
                                     Process32FirstW=1124, Process32NextW=1126),
                'msi.dll': {'MsiSetPropertyW': '#145'}}
    kernel = dict(CloseHandle=162, CreateProcessW=263, ExitProcess=395, GetCommandLineW=517,
                  GetFileAttributesW=629, GetModuleFileNameW=678, GetUserDefaultUILanguage=849,
                  lstrcpynW=1680 if arch == 'x64' else 1674)
    libraries = {'KERNEL32.dll': kernel}
    if not current:
        kernel.update(FreeLibrary=473, LoadLibraryExW=1019)
        libraries['SHELL32.dll'] = dict(ShellExecuteW=433 if arch == 'x64' else 432)
    libraries['USER32.dll'] = dict(MessageBoxW=670)
    return libraries


def definition(dll, symbols, hinted):
    lines = ['LIBRARY ' + dll, 'EXPORTS']
    for name, hint in symbols.items():
        if isinstance(hint, str):
            field = ' @' + hint.removeprefix('#') + ' NONAME'
        else:
            field = f' @{hint}' if hinted else ''
        lines.append(' ' + name + field)
    return '\n'.join(lines) + '\n'


def compare(original, rebuilt, control, libraries):
    if rebuilt != original:
        raise ValueError('Rebuilt image differs from the original payload')
    check_control(original, control, libraries)


def check_control(original, control, libraries):
    expected = bytearray(original)
    for symbols in libraries.values():
        for name, hint in symbols.items():
            if isinstance(hint, str):
                continue
            item = hint.to_bytes(2, 'little') + name.encode('ascii') + b'\0'
            if original.count(item) != 1:
                raise ValueError('Unexpected named import hint for ' + name)
            start = original.index(item)
            expected[start:start + 2] = b'\0\0'
    if control != expected:
        raise ValueError('Unexpected difference outside the named import hints')


def rebuild(work, toolchain, arch, program, original, *, current=False):
    folder = work / program.split('.')[0]
    folder.mkdir()
    source, pin = SOURCES[program]
    if current:
        # Keep the frozen comparison independent of the current launcher module.
        if program != STARTER or original is not None:
            raise ValueError('The current starter has no historical input')
        paths = sys.path.copy()
        try:
            sys.path.insert(0, str(ROOT / 'tools/rust-qa/prototype'))
            import build_windows_launcher as starter
        finally:
            sys.path[:] = paths
        pin = starter.SOURCE_SHA256
        data = checked(ROOT / starter.SOURCE, pin)
    else:
        data = subprocess.check_output(['git', 'show', REVISION + ':' + source], cwd=ROOT)
        if digest(data) != pin:
            raise ValueError('Unexpected historical source ' + source)
    (folder / 'input.rs').write_bytes(data)
    if program == GUARD:
        crate, kind = 'ifw_process_guard', 'lib'
        flags = ['/dll', '/noentry', '/export:IfwObserveProcesses']
    else:
        crate, kind = 'ifw_windows_portable_start', 'bin'
        flags = ['/entry:ifw_start', '/subsystem:windows']

    def run(*command):
        subprocess.run(command, cwd=folder, env={'TMPDIR': str(folder)}, check=True)

    run(toolchain / 'bin/rustc', '--sysroot', work, '--edition=2024', '--crate-name', crate,
        '--crate-type', kind, '--target', TARGETS[arch], '--emit=obj', '-Cpanic=abort',
        '-Copt-level=2', '-Cdebuginfo=0', '-o', 'input.obj', 'input.rs')
    libraries = imports(arch, program, current=current)

    def link(hinted):
        output = folder / ('observed' if hinted else 'zero')
        output.mkdir()
        libs = []
        for dll, symbols in libraries.items():
            spec = output / (dll + '.def')
            spec.write_text(definition(dll, symbols, hinted), encoding='ascii')
            library = output / (dll + '.lib')
            run(toolchain / LLD, '-flavor', 'link', '/lib', '/machine:' + arch,
                '/def:' + str(spec), '/out:' + str(library))
            libs.append(library)
        image = output / program
        run(toolchain / LLD, '-flavor', 'link', '/nologo', '/nodefaultlib', *flags, '/machine:' + arch,
            '/dynamicbase', '/highentropyva', '/nxcompat', '/opt:ref', '/incremental:no',
            '/timestamp:0', '/debug:none', '/out:' + str(image), 'input.obj', *libs)
        return image.read_bytes()

    rebuilt, control = link(True), link(False)
    if current:
        binary = folder / 'observed' / program
        starter.windows_codegen.verify_image(binary, [str(work)], TARGETS[arch])
        starter.inspect_image(binary, TARGETS[arch])
        if digest(rebuilt) != starter.SDK_IMAGE_SHA256[arch]:
            raise ValueError('Rebuilt starter differs from the reviewed image')
        check_control(rebuilt, control, libraries)
    else:
        compare(original, rebuilt, control, libraries)
    return dict(sourceSha256=pin, sha256=digest(rebuilt), size=len(rebuilt), imports=libraries,
                zeroHintSha256=digest(control))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path, nargs='?', help='Archived 0caf8165 payloads (historical comparison)')
    parser.add_argument('--current-starter', action='store_true', help='Verify both LLVM-MinGW-era launcher pins')
    parser.add_argument('rust_std', type=Path)
    parser.add_argument('--toolchain', type=Path, default=ROOT / 'artifacts/rust/toolchain')
    args = parser.parse_args()
    if args.current_starter == bool(args.archives):
        parser.error('Supply either the original archives or --current-starter')
    toolchain = args.toolchain.resolve()
    for path, pin in HOST.items():
        checked(toolchain / path, pin)
    pins = json.loads(checked(ROOT / 'rust/toolchain-inputs.json',
                              '942619e0b7dc58c2e5439d5dd5f8bf4d185a25f799ba3f9010e809de8243b51c'))
    targets = {}
    for arch, target in TARGETS.items():
        with tempfile.TemporaryDirectory() as work:
            pin = pins['targets'][target]['rust-std']['sha256']
            raw = checked(args.rust_std / (target + '.tar.xz'), pin)
            files, grant = metadata(raw, target, Path(work))
            if args.current_starter:
                result = rebuild(Path(work), toolchain, arch, STARTER, None, current=True)
                targets[target] = dict(rustStdSha256=pin, metadata=files, images={STARTER: result})
                continue
            images, archive = originals(args.archives, arch, grant)
            results = {name: rebuild(Path(work), toolchain, arch, name, data) for name, data in images.items()}
            targets[target] = dict(archiveSha256=archive, rustStdSha256=pin, metadata=files, images=results)
    report = dict(targets=targets, host=HOST, rustMitSha256=MIT)
    if not args.current_starter:
        report['revision'] = REVISION
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
