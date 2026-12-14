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
CANDIDATE = '01d419856ec34dfb4d6ad291c8882dbc5d7aa67f'
TARGET = 'x86_64-pc-windows-msvc'
LINKER = '9f3aa9de13df67e33628e552f0560d72923b45d7c9f81f9f3cd2b8191f3c8e62'
BINARIES = {'worker': 'immich-folder-watch-worker.exe', 'desktop': 'immich-folder-watch.exe'}
IMAGES = {
    CONTROL: {
        'worker': '9aa45e395d6d6195ca79dd4a98bf2add2f6ad0a1208cc12ff8a48be8d6223caa',
        'desktop': '9c31f2f63b5fc31d95afa62ac4980f6e78d397708130a1bbbfcbb7014183fff9',
    },
    CANDIDATE: {
        'worker': 'b6aac55f0e6966b2d6bd2b394878b58683e951df4424bf5fab802fd8ea2c48ca',
        'desktop': '35f260d8a2bbe4235377a4822fb7b2026468ffbb94517dd19e7818661bdb178a',
    },
}
RECEIPTS = {
    'worker': '561e510dd76838e64f46395a641a0731f8db409d64287b3236672f0fc75b9fcb',
    'desktop': 'fbbc2630a0b7dc7c27ab48960b0dd277c27489b481098fb6db73d4b59efac4fb',
}
RECEIPT_CONTENTS = {
    'worker': 'b8dc00863be69ecd848dba34c935309b076d78214f3040b12beb71d68848644c',
    'desktop': '5628a3b1185bb9868e106bd55d681d2430ddddbf1a3a25206a15b9f5eb0fb212',
}
SOURCE = {
    'run': 49222593780,
    'compilerArtifactId': 16722715219,
    'compilerArchiveSha256': 'dd56d55917037030eea8510f8076de334ba3195f7156480da5dd6fa9f854b3a6',
    'payloadArtifactId': 16722204008,
    'payloadArchiveSha256': 'ed366e8b9147a518c38c0c23c6137e725dd5b148f98dbf083c1f3a8145af0479',
    'packageSha256': 'e72f1b1c381f801f2dc28179a777a12d2847ba70e0f5f17bfd4a36fff8aaae55',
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
