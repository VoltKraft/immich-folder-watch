"""Link the portable x64 starter using only the Windows SDK's OS import libraries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools/rust-qa/windows-imports'))
from formats import pe_imports

TARGET = 'x86_64-pc-windows-msvc'
SOURCE = Path('rust/apps/windows-portable-start/main.rs')
BINARY = 'Start-Immich-Folder-Watch.exe'
LIBRARIES = ('kernel32', 'shell32', 'user32')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inspect_image(path):
    image = path.read_bytes()
    pe, = struct.unpack_from('<I', image, 0x3c)
    optional = pe + 24
    entry, = struct.unpack_from('<I', image, optional + 16)
    subsystem, = struct.unpack_from('<H', image, optional + 68)
    delayed_imports, delayed_size = struct.unpack_from('<II', image, optional + 112 + 8 * 13)
    imports = {dll.lower(): sorted(names) for dll, names in pe_imports(path, 0x8664).items()}
    if set(imports) != {name + '.dll' for name in LIBRARIES} or delayed_imports or delayed_size:
        raise ValueError(f'Portable starter must import only the three Windows system DLLs: {imports.keys()}')
    if subsystem != 2 or not entry:
        raise ValueError('Portable starter must be an x64 Windows GUI executable with an entry point')
    return imports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    sdk_version = os.environ['WindowsSDKVersion'].strip('\\/')
    sdk = Path(os.environ['WindowsSdkDir']) / 'Lib' / sdk_version / 'um/x64'
    libraries = [sdk / (name + '.lib') for name in LIBRARIES]
    linker = Path(shutil.which('link.exe') or 'link.exe').resolve(strict=True)
    version = subprocess.check_output(['rustc', '-vV'], text=True).splitlines()
    pinned = json.loads((ROOT / 'rust/toolchain-inputs.json').read_bytes())
    if 'host: ' + TARGET not in version or 'commit-hash: ' + pinned['commit'] not in version:
        raise ValueError('Expected the pinned native x64 Rust compiler')
    image = out / BINARY
    with tempfile.TemporaryDirectory() as work:
        obj = Path(work) / 'launcher.obj'
        subprocess.run(['rustc', '--edition=2024', '--crate-name=ifw_windows_portable_start',
                        '--crate-type=bin', '--target', TARGET, '--emit=obj', '-Cpanic=abort',
                        '-Copt-level=2', '-Cdebuginfo=0', '-o', str(obj), str(SOURCE)], cwd=ROOT, check=True)
        # The single Rust object has no CRT startup. Suppress every library directive in the
        # object; linking must succeed with only these explicitly selected OS import libraries.
        subprocess.run([str(linker), '/nologo', '/nodefaultlib', '/entry:ifw_start', '/subsystem:windows',
                        '/machine:x64', '/dynamicbase', '/highentropyva', '/nxcompat', '/opt:ref',
                        '/incremental:no', '/timestamp:0', '/out:' + str(image), str(obj), *map(str, libraries)], check=True)
    receipt = dict(revision=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                   target=TARGET, sha256=sha(image), sourceSha256=sha(ROOT / SOURCE), entryPoint='ifw_start',
                   imports=inspect_image(image), rustc=version, linkerSha256=sha(linker), windowsSdk=sdk_version,
                   sdkImportLibrarySha256={p.name: sha(p) for p in libraries})
    (out / 'launcher-compiler.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
