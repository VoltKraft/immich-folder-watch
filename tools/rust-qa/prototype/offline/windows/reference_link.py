"""Compile the archived Windows package and fingerprint the COFF inputs of its final link."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

REVISION = '589014bd62d2fed1c67958b826e7429aeced0bf1'
TARGET = 'x86_64-pc-windows-msvc'
IMAGES = {
    'worker': ('immich-folder-watch-worker.exe', '9aa45e395d6d6195ca79dd4a98bf2add2f6ad0a1208cc12ff8a48be8d6223caa'),
    'desktop': ('immich-folder-watch.exe', '9c31f2f63b5fc31d95afa62ac4980f6e78d397708130a1bbbfcbb7014183fff9'),
}


def compile_worker(root, capture):
    qa = root/'tools/rust-qa'
    output = root/'artifacts/rust/local-vm-inputs/prototype-worker'
    output.mkdir(parents=True)
    env = {**os.environ, 'CARGO_HOME': str(root/'artifacts/rust/cargo-home'),
           'CARGO_TARGET_DIR': str(root/'artifacts/rust/prototype-worker-build')}
    python = [sys.executable, '-B']
    subprocess.run([*python, qa/'workspace_sources.py', TARGET, '--fetch', '--output', output/'sources.json'],
                   cwd=root, env=env, check=True, stdout=subprocess.DEVNULL)
    subprocess.run([*python, qa/'prototype/build_windows_launcher.py', output], cwd=root, env=env, check=True)
    subprocess.run([*python, qa/'prototype/portable_units.py', '--windows-worker', output, '--revision', REVISION],
                   cwd=root/'rust', env={**env, 'LLD_REPRODUCE': str(capture)}, check=True)
    return output, 'build.json'


def compile_desktop(root, capture):
    from gui import prototype_build

    original = prototype_build.compile_desktop

    def observe(package, binary, target, env, output, registry_digest, revision):
        # Both packages use the same prepared registry. Capture only the product's link.
        if binary == IMAGES['desktop'][0]:
            env = {**env, 'LLD_REPRODUCE': str(capture)}
        return original(package, binary, target, env, output, registry_digest, revision)

    prototype_build.compile_desktop = observe
    try:
        prototype_build.main()
    finally:
        prototype_build.compile_desktop = original
    return root/'artifacts/rust/local-vm-inputs/prototype-desktop', 'compiler.json'


def main(role, output, index_python):
    root = Path.cwd()
    if os.name != 'nt' or subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() != REVISION:
        raise ValueError('Expected the archived Windows x64 compiler checkout')
    sys.path.insert(0, str(root/'tools/rust-qa'))
    from prototype import windows_codegen

    _, compiler, _, linker = windows_codegen.release(os.environ)
    name, expected = IMAGES[role]
    with tempfile.TemporaryDirectory(prefix='ifw-link-') as tmp:
        work = Path(tmp)
        capture = work/'link.tar'
        directory, receipt = (compile_worker if role == 'worker' else compile_desktop)(root, capture)
        recorded = json.loads((directory/receipt).read_bytes())
        image_field = 'sha256' if role == 'worker' else 'executableSha256'
        if recorded['revision'] != REVISION or recorded['target'] != TARGET or recorded['codegen']['linkerSha256'] != compiler['linkerSha256']:
            raise ValueError('Native compiler receipt selected different sources, target or linker')
        # Replay the linker response before recording hashes. No product executable runs here.
        indexed = work/'indexed'
        # Use the same Python minor as the offline guest for Windows path validation.
        # The archived Cargo/compiler drivers above retain the runner's default Python.
        subprocess.run([index_python, '-B', Path(__file__).with_name('coff_inputs.py'), 'index',
                        capture, directory/name, linker, indexed, '--linker-sha256', compiler['linkerSha256']], check=True)
        facts = json.loads((indexed/'index.json').read_bytes())
        if facts['imageSha256'] != recorded[image_field]:
            raise ValueError('The link inputs and compiler receipt describe different executables')
        output.mkdir(parents=True, exist_ok=False)
        (output/'index.json').write_bytes((indexed/'index.json').read_bytes())
        result = dict(revision=REVISION, role=role, expectedImage=expected, observedImage=facts['imageSha256'],
                      matchesOriginal=facts['imageSha256'] == expected, compiler=compiler)
        (output/'comparison.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
        print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('role', choices=IMAGES)
    parser.add_argument('output', type=Path)
    parser.add_argument('--index-python', type=Path, required=True)
    args = parser.parse_args()
    main(args.role, args.output.resolve(), args.index_python)
