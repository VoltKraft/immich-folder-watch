"""Check an authenticated source-bound x64 MSI recipe, optionally relink offline on Windows."""
import argparse
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

# Always use the package checkout's recipe, even if this verifier came from a later review.
if __name__ == '__main__':
    sys.path.insert(0, str(Path.cwd() / 'tools/rust-qa/prototype/msi'))
import candidate
import inventory
from inventory import require
import offline_msi as offline
import process_guard

GUARD = 'process-guard/process-guard.dll'
GUARD_RECORD = 'process-guard/compiler.json'
PORTABLE_RECORD = 'windows-package.json'


def payload_texts():
    # This driver uses the authenticated package checkout, including its workflow.
    workflow = candidate.ROOT / '.github/workflows/rust-candidate-windows.yaml'
    return b'candidate_binaries.py payload' in workflow.read_bytes()


def inspect(payload, receipt, revision, payload_hash, receipt_hash, work):
    """Authenticate before extraction. Keep the hosted guard outside the native build inputs."""
    offline.check(payload, payload_hash)
    offline.check(receipt, receipt_hash)
    facts = json.loads(receipt.read_bytes())
    require(re.fullmatch('[a-f0-9]{40}', revision) and facts['revision'] == revision
            and facts['architecture'] == 'x64' and facts['target'] == offline.TARGET
            and facts['sdkSha256'] == candidate.PRIVATE_SDK and facts.get('sourceBinder')
            and re.fullmatch('[a-f0-9]{64}', facts['sha256']) and facts['sha256'] == facts['repeatedSha256'],
            'Expected the source-built x64 double-build receipt at the requested revision')
    inputs = work / 'payload'
    names = [offline.PORTABLE, offline.MESSAGE, offline.COMPILER, PORTABLE_RECORD]
    attached = ['LICENSE', 'SOURCE.txt'] if payload_texts() else []
    with ZipFile(payload) as package:
        require(sorted(package.namelist()) == sorted(names + [GUARD, GUARD_RECORD] + attached),
                'Unexpected x64 payload members')
        # The operator import verified the complete directions against the early
        # project download. Keep both texts out of the replay and its MSI inputs.
        if attached:
            heading = f'Immich Folder Watch private Windows installer inputs for x64\nRevision {revision}\n'
            require(inventory.sha(package.read('LICENSE')) == facts['files']['LICENSE']
                    and package.read('SOURCE.txt').startswith(heading.encode()), 'Different payload texts')
        for name in names:
            package.extract(name, inputs)
        guard = json.loads(package.read(GUARD_RECORD))
        require(guard == facts['processGuard'], 'Different guard receipt')
        image = Path(package.extract(GUARD, work))
        process_guard.verify_guard(image, 'x64', guard)
    metadata = json.loads((inputs / PORTABLE_RECORD).read_bytes())
    require(metadata['revision'] == revision
            and metadata['repeatSha256'] == metadata['packageSha256'] == facts['archiveSha256']
            and metadata['entries'] == {k: v for k, v in facts['files'].items() if k != 'SHA256SUMS'},
            'Different portable package record')
    recipe = inventory.windows_recipe(inputs, 'x64', revision, guard, private=True)
    require(recipe == {k: v for k, v in facts.items() if k not in ('sha256', 'repeatedSha256')},
            'Different source-built MSI recipe')
    return facts


def check_guest():
    """Require a disconnected x64 guest. Do not change any network settings."""
    require(sys.platform == 'win32' and os.environ.get('PROCESSOR_ARCHITECTURE') == 'AMD64'
            and sys.maxsize > 2**32, 'Native Windows x64 required')
    shell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    subprocess.run([shell, '-NoProfile', '-NonInteractive', '-Command',
                    "if (Get-NetAdapter -IncludeHidden -ErrorAction Stop | Where-Object Status -eq 'Up') "
                    "{ throw 'Use an offline VM' }"], check=True, timeout=60)


def rebuild_messages(inputs, work, facts):
    """Relocate just the tool paths used by the package checkout's message builder."""
    expected = json.loads((inputs / offline.COMPILER).read_bytes())
    tools = {'rust-lld.exe'} if 'RESOURCE' in candidate.MESSAGE else set(offline.MESSAGE_TOOLS)
    require(set(expected['tools']) == tools, 'Unexpected message tools')
    rust = candidate.ROOT / 'artifacts/rust/toolchain'
    require(Path(shutil.which('rustc.exe') or '').resolve() == (rust / 'bin/rustc.exe').resolve(),
            'Use the pinned checkout compiler')
    for name, tool in expected['tools'].items():
        hosted = PureWindowsPath(tool['path'])
        require(hosted.is_absolute() and hosted.name == name, 'Unexpected hosted tool path')
        local = (rust / 'lib/rustlib' / offline.TARGET / 'bin' / name if name == 'rust-lld.exe'
                 else Path(shutil.which(name) or ''))
        offline.check(local, tool['sha256'])
        tool['path'] = str(local.resolve(strict=True))
    candidate.MESSAGE['build'](facts['revision'], work / 'message-resource')
    require(json.loads((work / offline.COMPILER).read_bytes()) == expected, 'Different rebuilt message receipt')
    require((work / offline.MESSAGE).read_bytes() == (inputs / offline.MESSAGE).read_bytes(),
            'Different rebuilt message DLL')


def rebuild(work, facts, receipt_hash, sdk, output):
    """Use externally provisioned tools and compile a fresh guard. Never install the MSI."""
    offline.check(sdk, candidate.PRIVATE_SDK)
    require(not output.exists(), 'Choose a new output directory')
    check_guest()
    inputs = work / 'payload'
    rebuild_messages(inputs, work, facts)
    # Bind the freshly compiled image. Keep the checked producer-format metadata
    # because its original linker path and line endings affect the package UUID.
    (work / offline.MESSAGE).replace(inputs / offline.MESSAGE)
    candidate.compile_msi(inputs, sdk, output, 'x64', facts['revision'], private=True)
    offline.check(output / 'prototype.msi', facts['sha256'])
    offline.check(output / 'build.json', receipt_hash)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', help='full package checkout commit')
    parser.add_argument('payload', type=Path, help='original windows-payload-x64 Actions ZIP')
    parser.add_argument('receipt', type=Path, help='original build.json from the authenticated MSI artifact')
    parser.add_argument('--payload-sha256', required=True)
    parser.add_argument('--receipt-sha256', required=True)
    parser.add_argument('--rebuild', type=Path, nargs=2, metavar=('PRIVATE_NUPKG', 'NEW_OUTPUT'),
                        help='also relink twice on a disconnected Windows x64 VM')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        area = Path(temp)
        record = inspect(args.payload, args.receipt, args.revision, args.payload_sha256, args.receipt_sha256, area)
        if args.rebuild:
            rebuild(area, record, args.receipt_sha256, *(p.resolve() for p in args.rebuild))
        print(json.dumps(dict(revision=args.revision, recipeMatched=True, rebuilt=bool(args.rebuild),
                              expectedMsiSha256=record['sha256'], receiptSha256=args.receipt_sha256)))
