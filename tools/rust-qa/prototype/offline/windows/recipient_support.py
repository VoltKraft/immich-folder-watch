"""Rebuild the x64 or experimental ARM64 MSI support DLLs with Linux tools only."""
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

MESSAGE = candidate.MESSAGE
LINKER_SIZES = {'x64': 122674176, 'arm64': 109875712}
REFERENCE_RECEIPTS = {
    'x64': {
        'process-guard': '07be57f085e7d5640ae4d2d7d26f0137462a0a8cae6b0c2cffdd305ac05d7afc',
        'message-resource': 'b3d0667b936be626513efad184f95e60275a821a639f6afc9ca74d80ddd2e427',
    },
    'arm64': {
        # Derived from the named guard recipe at REFERENCE. The event pin is from recipient_package.py.
        'process-guard': 'fc60060cd6fd9071ee54f9cd630c4bb0ab1aacb09bee5466f3d15869bba4ca32',
        'message-resource': '942057b57a41f717af96c1d3dbcf0ab9b65449a49e43233a903e640a8cf43f98',
    },
}


def encode(role, record, arch):
    """Only the project revision may differ from the target's reference metadata."""
    def serialize(data):
        guard = role == 'process-guard'
        text = json.dumps(data, indent=2, sort_keys=guard) + '\n'
        return (text if guard else text.replace('\n', '\r\n')).encode()

    reference = serialize(dict(record, revision=REFERENCE))
    require(rust.digest(reference) == REFERENCE_RECEIPTS[arch][role], 'Review changed Windows ' + role + ' metadata')
    return serialize(record)


def message_record(revision, native, source, resource, binary, arch):
    target = candidate.TARGETS[arch]
    # This path and size describe the producer's Windows linker, never the Linux tool used here.
    windows = PureWindowsPath(r'D:\a\immich-folder-watch\immich-folder-watch\artifacts\rust\toolchain')
    tool = windows / 'lib/rustlib' / target / 'bin/rust-lld.exe'
    describe = MESSAGE['describe']
    require(describe(binary)['sha256'] == MESSAGE['IMAGES'][arch], 'Different linked message DLL')
    return dict(revision=revision, target=target, source=dict(path=MESSAGE['SOURCE'], **describe(source)),
                resource=describe(resource),
                tools={'rust-lld.exe': dict(path=str(tool), size=LINKER_SIZES[arch], sha256=native['linkerSha256'])},
                commands=[MESSAGE['command'](target)], rustc=native['rustc'],
                rustDistributionSha256=native['rustDistributionSha256'],
                dll=dict(name=MESSAGE['DLL'], **describe(binary), **MESSAGE['inspect'](binary, target)))


def link(work, host, revision, pins, arch):
    target = candidate.TARGETS[arch]
    env = {'TMPDIR': str(work)}
    linker = host / rust.LLD
    obj = work / 'guard.obj'
    guard = work / process_guard.BINARY
    subprocess.run([host / 'bin/rustc', '--sysroot', work.parent, '--edition=2024',
                    '--crate-name=ifw_process_guard', '--crate-type=lib', '--target', target,
                    '--emit=obj', '-Cpanic=abort', '-Copt-level=2', *code.arguments(ROOT)[0],
                    '-o', obj, process_guard.SOURCE], cwd=ROOT, env=env, check=True)
    generated = named_imports.link(linker, arch, obj, guard, process_guard.SOURCE, process_guard.NAMED, env)
    native = native_metadata(pins, guard, target)
    receipt = process_guard.named_receipt(arch, revision, code.sha(guard), native)
    require(generated == receipt['generatedImportSha256'], 'Different process guard import definitions')
    process_guard.verify_guard(guard, arch, receipt)

    source = (ROOT / MESSAGE['SOURCE']).read_bytes()
    resource = MESSAGE['resource'](source)
    (work / 'Messages.res').write_bytes(resource)
    subprocess.run([linker, *MESSAGE['command'](target)[1:]], cwd=work, env=env, check=True)
    binary = (work / MESSAGE['DLL']).read_bytes()
    event = message_record(revision, native, source, resource, binary, arch)
    return {'process-guard/' + guard.name: guard.read_bytes(),
            'process-guard/compiler.json': encode('process-guard', receipt, arch),
            'message-resource/' + MESSAGE['DLL']: binary,
            'message-resource/compiler.json': encode('message-resource', event, arch)}


def build(folder, host, std, revision, arch='x64'):
    """Write just the two DLLs and reconstructed records into an existing empty directory."""
    require(sys.platform == 'linux' and re.fullmatch('[0-9a-f]{40}', revision),
            'Use Linux and the complete project revision')
    require(folder.is_dir() and not folder.is_symlink() and not any(folder.iterdir()), 'Use an empty support folder')
    host = host.resolve()
    for path, digest in rust.HOST.items():
        require(code.sha(host / path) == digest, 'Different Linux Rust tool ' + path)
    pins = json.loads(rust.checked(ROOT / 'rust/toolchain-inputs.json', TOOLCHAIN))
    target = candidate.TARGETS[arch]
    target_hash = pins['targets'][target]['rust-std']['sha256']
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        rust.metadata(rust.checked(std, target_hash), target, root)
        first, second = root / 'first', root / 'second'
        first.mkdir()
        second.mkdir()
        files = link(first, host, revision, pins, arch)
        require(files == link(second, host, revision, pins, arch), 'Different repeated MSI support builds')
    for role in REFERENCE_RECEIPTS[arch]:
        (folder / role).mkdir(mode=0o700)
    for path, data in files.items():
        with (folder / path).open('xb') as stream:
            stream.write(data)
    return dict(revision=revision, target=target, experimental=arch == 'arm64',
                compilerFiles={k: rust.digest(v) for k, v in files.items()},
                linuxGuardLinks=2, linuxMessageLinks=2, linuxTools=rust.HOST,
                rustStdSha256=target_hash, toolchainManifestSha256=TOOLCHAIN,
                reconstructedNativeReceipts=True, referenceReceiptSha256=REFERENCE_RECEIPTS[arch],
                nativeBuilt=False, independentRecipient=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--arch', choices=REFERENCE_RECEIPTS, default='x64')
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
