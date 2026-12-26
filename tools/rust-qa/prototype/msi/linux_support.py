"""Build the starter and both installer DLLs on Linux. No Windows host runs here."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / 'offline'), str(HERE.parent / 'offline/windows')]
import candidate
import candidate_binaries as binaries
import recipient_portable as portable
import recipient_support as support
from recipient_portable import require, rust

HOST = ROOT / 'artifacts/rust/toolchain'
CACHE = ROOT / 'artifacts/rust/windows-services/target-inputs'


def standard_library(arch):
    pins = json.loads(rust.checked(ROOT / 'rust/toolchain-inputs.json', portable.TOOLCHAIN))
    return pins['targets'][candidate.TARGETS[arch]]['rust-std']


def report(arch, revision, files):
    """Distinguish the actual host from the compatibility records used in the ZIP."""
    require(set(files) == set(binaries.NATIVE), 'Expected only the three helpers and three records')
    return dict(revision=revision, target=candidate.TARGETS[arch], experimental=arch == 'arm64',
                compilerFiles={name: rust.digest(data) for name, data in files.items()},
                linuxStarterLinks=2, linuxGuardLinks=2, linuxMessageLinks=2, linuxTools=rust.HOST,
                rustStdSha256=standard_library(arch)['sha256'], toolchainManifestSha256=portable.TOOLCHAIN,
                reconstructedNativeReceipts=True, nativeBuilt=False,
                referenceRevision=portable.REFERENCE,
                referenceReceiptSha256=dict(support.REFERENCE_RECEIPTS[arch], starter=portable.REFERENCE_RECEIPTS[arch]))


def compile_helpers(arch, revision, fetch, host=HOST, cache=CACHE):
    library = standard_library(arch)
    url = library['url']
    std = cache / Path(url).name
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        if not std.exists():
            require(fetch, 'Cache the pinned Rust target archive first or use --fetch')
            std = work / std.name
            subprocess.run(['curl', '--fail', '--location', '--retry', '3', '--proto', '=https',
                            '--proto-redir', '=https', '--output', std, url], check=True)
        # Both recipes verify the full archive before extracting Rust metadata only.
        dlls, starter = work / 'dlls', work / 'starter'
        dlls.mkdir()
        starter.mkdir()
        support.build(dlls, host, std, revision, arch)
        files = {path: (dlls / path).read_bytes() for path in binaries.RESOURCES}
        for name, data in portable.starter(starter, host, std, revision, None, arch).items():
            files['prototype-worker/' + name] = data
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=candidate.TARGETS)
    parser.add_argument('revision')
    parser.add_argument('output', type=Path)
    parser.add_argument('--fetch', action='store_true', help='Fetch missing pinned Rust target archive')
    args = parser.parse_args()
    if not sys.flags.isolated or not sys.dont_write_bytecode or sys.platform != 'linux':
        parser.error('Run with python3 -IB on Linux')
    os.umask(0o077)
    head = subprocess.check_output(['git', '--no-replace-objects', 'rev-parse', 'HEAD'], cwd=ROOT, text=True)
    require(head.strip() == args.revision, 'Different project revision')
    files = compile_helpers(args.arch, args.revision, args.fetch)
    receipt = report(args.arch, args.revision, files)
    args.output.mkdir(mode=0o700, parents=True)
    for name, data in files.items():
        path = args.output / name
        path.parent.mkdir(mode=0o700, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(data)
    print(json.dumps(receipt, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
