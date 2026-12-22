"""Rebuild both x64 MSI support DLLs on Linux. Windows records are comparison inputs only."""
import argparse
import json
import os
from pathlib import Path, PureWindowsPath
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from recipient_portable import (REFERENCE, ROOT, TOOLCHAIN, code, named_imports, native_metadata,
                                process_guard, require, rust)
import candidate

TARGET = candidate.TARGETS['x64']
MESSAGE = candidate.MESSAGE
REFERENCE_RECEIPTS = {
    'process-guard': '07be57f085e7d5640ae4d2d7d26f0137462a0a8cae6b0c2cffdd305ac05d7afc',
    'message-resource': 'b3d0667b936be626513efad184f95e60275a821a639f6afc9ca74d80ddd2e427',
}


def encode(role, record):
    """Only the project revision may differ from the original Windows metadata."""
    def serialize(data):
        guard = role == 'process-guard'
        text = json.dumps(data, indent=2, sort_keys=guard) + '\n'
        return (text if guard else text.replace('\n', '\r\n')).encode()

    reference = serialize(dict(record, revision=REFERENCE))
    require(rust.digest(reference) == REFERENCE_RECEIPTS[role], 'Review changed Windows ' + role + ' metadata')
    return serialize(record)


def message_record(revision, native, source, resource, binary):
    # This path and size describe the producer's Windows linker, never the Linux tool used here.
    windows = PureWindowsPath(r'D:\a\immich-folder-watch\immich-folder-watch\artifacts\rust\toolchain')
    tool = windows / 'lib/rustlib' / TARGET / 'bin/rust-lld.exe'
    describe = MESSAGE['describe']
    require(describe(binary)['sha256'] == MESSAGE['IMAGES']['x64'], 'Different linked message DLL')
    return dict(revision=revision, target=TARGET, source=dict(path=MESSAGE['SOURCE'], **describe(source)),
                resource=describe(resource),
                tools={'rust-lld.exe': dict(path=str(tool), size=122674176, sha256=native['linkerSha256'])},
                commands=[MESSAGE['command'](TARGET)], rustc=native['rustc'],
                rustDistributionSha256=native['rustDistributionSha256'],
                dll=dict(name=MESSAGE['DLL'], **describe(binary), **MESSAGE['inspect'](binary, TARGET)))


def link(work, host, revision, pins):
    env = {'TMPDIR': str(work)}
    linker = host / rust.LLD
    obj = work / 'guard.obj'
    guard = work / process_guard.BINARY
    subprocess.run([host / 'bin/rustc', '--sysroot', work.parent, '--edition=2024',
                    '--crate-name=ifw_process_guard', '--crate-type=lib', '--target', TARGET,
                    '--emit=obj', '-Cpanic=abort', '-Copt-level=2', *code.arguments(ROOT)[0],
                    '-o', obj, process_guard.SOURCE], cwd=ROOT, env=env, check=True)
    generated = named_imports.link(linker, 'x64', obj, guard, process_guard.SOURCE, process_guard.NAMED, env)
    native = native_metadata(pins, guard)
    receipt = process_guard.named_receipt('x64', revision, code.sha(guard), native)
    require(generated == receipt['generatedImportSha256'], 'Different process guard import definitions')
    process_guard.verify_guard(guard, 'x64', receipt)

    source = (ROOT / MESSAGE['SOURCE']).read_bytes()
    resource = MESSAGE['resource'](source)
    (work / 'Messages.res').write_bytes(resource)
    subprocess.run([linker, *MESSAGE['command'](TARGET)[1:]], cwd=work, env=env, check=True)
    binary = (work / MESSAGE['DLL']).read_bytes()
    event = message_record(revision, native, source, resource, binary)
    return {'process-guard/' + guard.name: guard.read_bytes(),
            'process-guard/compiler.json': encode('process-guard', receipt),
            'message-resource/' + MESSAGE['DLL']: binary,
            'message-resource/compiler.json': encode('message-resource', event)}


def build(folder, host, std, revision):
    """Write just the two DLLs and reconstructed records into an existing empty directory."""
    require(sys.platform == 'linux' and re.fullmatch('[0-9a-f]{40}', revision),
            'Use Linux and the complete project revision')
    require(folder.is_dir() and not folder.is_symlink() and not any(folder.iterdir()), 'Use an empty support folder')
    host = host.resolve()
    for path, digest in rust.HOST.items():
        require(code.sha(host / path) == digest, 'Different Linux Rust tool ' + path)
    pins = json.loads(rust.checked(ROOT / 'rust/toolchain-inputs.json', TOOLCHAIN))
    target_hash = pins['targets'][TARGET]['rust-std']['sha256']
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        rust.metadata(rust.checked(std, target_hash), TARGET, root)
        first, second = root / 'first', root / 'second'
        first.mkdir()
        second.mkdir()
        files = link(first, host, revision, pins)
        require(files == link(second, host, revision, pins), 'Different repeated MSI support builds')
    for role in REFERENCE_RECEIPTS:
        (folder / role).mkdir(mode=0o700)
    for path, data in files.items():
        with (folder / path).open('xb') as stream:
            stream.write(data)
    return dict(revision=revision, compilerFiles={k: rust.digest(v) for k, v in files.items()},
                linuxGuardLinks=2, linuxMessageLinks=2, linuxTools=rust.HOST,
                rustStdSha256=target_hash, toolchainManifestSha256=TOOLCHAIN,
                reconstructedNativeReceipts=True, referenceReceiptSha256=REFERENCE_RECEIPTS,
                nativeBuilt=False, independentRecipient=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    for argument in ('host', 'std', 'folder'):
        parser.add_argument(argument, type=Path)
    if not sys.flags.isolated or not sys.dont_write_bytecode or sys.platform != 'linux':
        parser.error('Use python3.13 -IB on Linux')
    args = parser.parse_args()
    require(subprocess.check_output(['git', '--no-replace-objects', 'rev-parse', 'HEAD'],
                                    cwd=ROOT, text=True).strip() == args.revision, 'Different project revision')
    os.umask(0o077)
    args.folder.mkdir()
    print(json.dumps(build(**vars(args)), indent=2, sort_keys=True))
