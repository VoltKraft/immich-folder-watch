"""Compile the archived Windows package and fingerprint the COFF inputs of its final link."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

CONTROL = '589014bd62d2fed1c67958b826e7429aeced0bf1'
CANDIDATE = 'fea47882d9e42d8743e26b331e1b099eb1ec18bf'
TARGET = 'x86_64-pc-windows-msvc'
LINKER = '9f3aa9de13df67e33628e552f0560d72923b45d7c9f81f9f3cd2b8191f3c8e62'
BINARIES = {'worker': 'immich-folder-watch-worker.exe', 'desktop': 'immich-folder-watch.exe'}
IMAGES = {
    CONTROL: {
        'worker': '9aa45e395d6d6195ca79dd4a98bf2add2f6ad0a1208cc12ff8a48be8d6223caa',
        'desktop': '9c31f2f63b5fc31d95afa62ac4980f6e78d397708130a1bbbfcbb7014183fff9',
    },
    CANDIDATE: {
        'worker': 'd3167a67c1a070a0d24cf19c87cd1023ace5699820b1afadfe22335de1bbc18c',
        'desktop': 'a3cbee256b7ed51dc9651a10dc0dec8c7eec440fd06476f6f747fd9dd136646b',
    },
}
RECEIPTS = {
    'worker': 'a99db9a5bb3a43408a057455011b369b2d27ac5c449e515c5344e8a9423b05cf',
    'desktop': 'c2e7c9320ba01e122a62e47429e496c664ebac565fc3574e4e208352da28362d',
}
RECEIPT_CONTENTS = {
    'worker': 'de3ff0a87ba28c43b748b4abf88518fe10b9cba54a6a8ab9d8dcd5c665c292fb',
    'desktop': '6eb507c007af8515dfaa20282639cf95ff44b00a9ba1e947832c65f34952b604',
}
SOURCE = {
    'run': 49133086402,
    'compilerArtifactId': 16684639593,
    'compilerArchiveSha256': '8558a423badb3bd0fe368fc7049250fe1d57e3cb31ddc4c41fa0ce304e8ece3b',
    'payloadArtifactId': 16685331611,
    'payloadArchiveSha256': 'cd579c697031ca830c1eb3e514e76b0cd5e8b28565b809dbcd5848af5f2ba055',
    'packageSha256': '902d328d6592a60e0b93a512780bd546a996b17f8f59a634f9cd5c0131f18aee',
}


def compile_worker(root, capture, revision):
    qa = root/'tools/rust-qa'
    output = root/'artifacts/rust/local-vm-inputs/prototype-worker'
    output.mkdir(parents=True)
    env = {**os.environ, 'CARGO_HOME': str(root/'artifacts/rust/cargo-home'),
           'CARGO_TARGET_DIR': str(root/'artifacts/rust/prototype-worker-build')}
    python = [sys.executable, '-B']
    subprocess.run([*python, qa/'workspace_sources.py', TARGET, '--fetch', '--output', output/'sources.json'],
                   cwd=root, env=env, check=True, stdout=subprocess.DEVNULL)
    options = [] if revision == CONTROL else ['--target', TARGET]
    subprocess.run([*python, qa/'prototype/build_windows_launcher.py', output, *options], cwd=root, env=env, check=True)
    subprocess.run([*python, qa/'prototype/portable_units.py', '--windows-worker', output, '--revision', revision, *options],
                   cwd=root/'rust', env={**env, 'LLD_REPRODUCE': str(capture)}, check=True)
    return output, 'build.json'


def compile_desktop(root, capture, revision):
    from gui import prototype_build

    original = prototype_build.compile_desktop

    def observe(package, binary, target, env, output, registry_digest, revision):
        # Both packages use the same prepared registry. Capture only the product's link.
        if binary == BINARIES['desktop']:
            env = {**env, 'LLD_REPRODUCE': str(capture)}
        return original(package, binary, target, env, output, registry_digest, revision)

    # The candidate compiler parses sys.argv. Give it only the original x64 job's options.
    original_args = sys.argv
    sys.argv = [str(root/'tools/rust-qa/gui/prototype_build.py')]
    if revision != CONTROL:
        sys.argv.extend(['--target', TARGET])
    prototype_build.compile_desktop = observe
    try:
        prototype_build.main()
    finally:
        prototype_build.compile_desktop = original
        sys.argv = original_args
    return root/'artifacts/rust/local-vm-inputs/prototype-desktop', 'compiler.json'


def check_receipt(revision, role, compiler, recorded):
    units = recorded['compilerUnits']
    if (revision not in IMAGES or recorded['revision'] != revision or recorded['target'] != TARGET
            or units['binary'] != BINARIES[role] or units['target'] != TARGET
            or compiler['linkerSha256'] != LINKER or recorded['codegen']['linkerSha256'] != LINKER):
        raise ValueError('Native compiler receipt selected different sources, program, target or linker')


def receipt_contents(recorded):
    # Cargo reports nativeBuildDirectives in build-script completion order. Preserve all
    # values and list order while comparing the JSON object independently of key order.
    encoded = json.dumps(recorded, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()


def report(revision, role, output, compiler, recorded, receipt_sha, index):
    facts = json.loads(index)
    image_field = 'sha256' if role == 'worker' else 'executableSha256'
    if facts['linkerSha256'] != LINKER or facts['imageSha256'] != recorded[image_field]:
        raise ValueError('The link inputs and compiler receipt describe different executables or linkers')
    expected = IMAGES[revision][role]
    result = dict(revision=revision, role=role, expectedImage=expected, observedImage=facts['imageSha256'],
                  matchesOriginal=facts['imageSha256'] == expected, compiler=compiler,
                  indexSha256=hashlib.sha256(index).hexdigest())
    if revision == CANDIDATE:
        # package.windows_image retains the original compiler receipt byte-for-byte.
        contents = receipt_contents(recorded)
        result.update(source=SOURCE, expectedReceipt=RECEIPTS[role], observedReceipt=receipt_sha,
                      matchesReceiptBytes=receipt_sha == RECEIPTS[role], matchesImage=result['matchesOriginal'],
                      expectedReceiptContents=RECEIPT_CONTENTS[role], observedReceiptContents=contents,
                      matchesReceipt=contents == RECEIPT_CONTENTS[role])
        result['matchesOriginal'] = result['matchesImage'] and result['matchesReceipt']
    output.mkdir(parents=True, exist_ok=False)
    (output/'index.json').write_bytes(index)
    (output/'comparison.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, indent=2))
    # Keep diagnostic evidence for a new compiler sample, but never qualify it as the candidate.
    if revision == CANDIDATE and not result['matchesOriginal']:
        raise ValueError('The reproduced image or receipt does not match the pinned candidate package')


def main(role, output, index_python, revision):
    root = Path.cwd()
    if (os.name != 'nt' or revision not in IMAGES
            or subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() != revision):
        raise ValueError('Expected the archived Windows x64 compiler checkout')
    sys.path.insert(0, str(root/'tools/rust-qa'))
    from prototype import windows_codegen

    _, compiler, _, linker = windows_codegen.release(os.environ)
    name = BINARIES[role]
    with tempfile.TemporaryDirectory(prefix='ifw-link-') as tmp:
        work = Path(tmp)
        capture = work/'link.tar'
        directory, receipt = (compile_worker if role == 'worker' else compile_desktop)(root, capture, revision)
        raw = (directory/receipt).read_bytes()
        recorded = json.loads(raw)
        check_receipt(revision, role, compiler, recorded)
        # Replay the linker response before recording hashes. No product executable runs here.
        indexed = work/'indexed'
        # Use the same Python minor as the offline guest for Windows path validation.
        # The archived Cargo/compiler drivers above retain the runner's default Python.
        subprocess.run([index_python, '-B', Path(__file__).with_name('coff_inputs.py'), 'index',
                        capture, directory/name, linker, indexed, '--linker-sha256', compiler['linkerSha256']], check=True)
        report(revision, role, output, compiler, recorded, hashlib.sha256(raw).hexdigest(),
               (indexed/'index.json').read_bytes())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('role', choices=BINARIES)
    parser.add_argument('--revision', choices=IMAGES, default=CONTROL)
    parser.add_argument('output', type=Path)
    parser.add_argument('--index-python', type=Path, required=True)
    args = parser.parse_args()
    main(args.role, args.output.resolve(), args.index_python, args.revision)
