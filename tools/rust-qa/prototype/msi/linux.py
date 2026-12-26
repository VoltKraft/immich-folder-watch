"""Write two private Windows installers on Linux or verify a completed build offline."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import uuid

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import linux_support
from linux_support import ROOT, binaries, candidate, require
import build
import inventory
import linux_inventory
import linux_payload

PRODUCT = 'prototype.msi'
MEMBERS = (PRODUCT, 'companion.zip', 'build.json', 'LICENSE', 'SOURCE.txt')
WRITER = ROOT / 'tools/rust-msi'
MANIFEST = 'tools/rust-msi/Cargo.toml'


def encoded(data):
    return (json.dumps(data, sort_keys=True, indent=2) + '\n').encode()


def actions_project(arch, revision):
    require(os.environ['GITHUB_SHA'] == revision, 'Different Actions revision')
    source = dict(run=int(os.environ['GITHUB_RUN_ID']), id=int(os.environ['SOURCE_ID']),
                  sha256=os.environ['SOURCE_DIGEST'].removeprefix('sha256:'))
    binaries.check_reference(revision, arch, source)
    return source


def directions(facts, project):
    revision = facts['revision']
    if project:
        reference = f"""Retrieve {binaries.PROJECT}-{revision}.zip with the same account
https://github.com/VoltKraft/immich-folder-watch/actions/runs/{project['run']}/artifacts/{project['id']}
SHA-256 {project['sha256']}
Verify the original ZIP and retention in the authenticated listing.
Follow README.md in that ZIP to restore project.pack and check inputs.json.
If the link has expired, ask the provider for the corresponding sources."""
    else:
        reference = 'Local build. Keep the matching checkout and build inputs with this copy.'
    return f"""Immich Folder Watch private Windows installer for {binaries.LABELS[facts['architecture']]}
Revision {revision}
Installer SHA-256 {facts['sha256']}
The project uses GNU AGPL version 3 only. See LICENSE. No warranty.

{reference}

See tools/rust-qa/prototype/msi/linux/README.md in that revision.
Use tools/rust-msi and the pinned Rust and LLVM-MinGW inputs on Linux.
Keep the portable ZIP with its third-party notices, the helper sources,
the compiler inputs and the matching dependencies with the project.
The starter, event and guard compiler records reproduce Windows metadata
for compatibility. See linuxSupport in build.json for the actual Linux
tools and repeated links. Check the installed files and SPDX documents
in companion.zip. This private build grants no distribution approval.
""".encode()


def recipe(identity, payload, helpers, writer_digest):
    require(re.fullmatch('[a-f0-9]{64}', writer_digest), 'Invalid writer hash')
    arch, revision = identity['architecture'], identity['revision']
    sources = [WRITER / 'Cargo.toml', WRITER / 'Cargo.lock', *(WRITER / 'src').rglob('*.rs'),
               Path(__file__).resolve(), HERE / 'linux_payload.py', HERE / 'linux_support.py',
               HERE / 'linux_inventory.py', HERE / 'rust_readback.py']
    inputs = {path.relative_to(ROOT).as_posix(): build.digest(path) for path in sources}
    facts = dict(identity, **payload, linuxSupport=linux_support.report(arch, revision, helpers),
                 writerSources=inputs, builderSha256=inputs['tools/rust-qa/prototype/msi/linux.py'])
    # Do not let the chosen local paths or host ELF layout change the MSI identity.
    code = uuid.uuid5(candidate.FAMILIES[arch], json.dumps(facts, sort_keys=True))
    facts.update(packageCode=linux_payload.guid(code), writerSha256=writer_digest,
                 writerBuild=['cargo', 'build', '--release', '--frozen', '--manifest-path', MANIFEST],
                 nativeTested=False, distributionApproved=False)
    facts['command'] = ['ifw-msi', arch, facts['version'], facts['productCode'], facts['packageCode'],
                        'STAGE', PRODUCT]
    return facts


def inspect(stage, msi, inputs, facts, companion):
    import rust_readback
    check = rust_readback.verify(stage, msi, facts['architecture'], facts['version'],
                                 facts['productCode'], facts['packageCode'])
    digest = build.digest(msi)
    receipt = dict(facts, sha256=digest, repeatedSha256=digest, readback=check)
    inventory.write(companion, linux_inventory.material(msi, inputs, receipt))
    return dict(receipt, companionSha256=build.digest(companion))


def documents(root, facts, source):
    license_text = binaries.git('cat-file', 'blob', facts['revision'] + ':LICENSE')
    extra = {'build.json': encoded(facts), 'LICENSE': license_text, 'SOURCE.txt': directions(facts, source)}
    sums = {name: inventory.sha(extra[name]) if name in extra else build.digest(root / name) for name in MEMBERS}
    extra['SHA256SUMS'] = ''.join(f'{digest}  {name}\n' for name, digest in sums.items()).encode()
    return extra


def verify_product(identity, inputs, writer, dest, source):
    require(linux_payload.regular_files(dest) == set(MEMBERS) | {'SHA256SUMS'}, 'Unexpected installer files')
    with TemporaryDirectory() as tmp:
        stage = Path(tmp) / 'stage'
        payload, helpers = linux_payload.prepare(stage, identity['architecture'], identity['revision'], inputs, source)
        # A separate observer can verify the MSI without acquiring or executing the writer.
        digest = (json.loads((dest / 'build.json').read_bytes())['writerSha256']
                  if writer is None else build.digest(writer))
        facts = recipe(identity, payload, helpers, digest)
        receipt = inspect(stage, dest / PRODUCT, inputs, facts, Path(tmp) / 'companion.zip')
        require(build.digest(dest / 'companion.zip') == receipt['companionSha256'], 'Different companion')
        for name, data in documents(dest, receipt, source).items():
            require((dest / name).read_bytes() == data, 'Different ' + name)
    return receipt


def build_product(identity, inputs, writer, dest, source, fetch):
    require(not dest.exists() and not dest.is_symlink(), 'Choose a new installer directory')
    require(writer.is_file() and not writer.is_symlink() and os.access(writer, os.X_OK), 'Expected the Rust writer')
    arch, revision = identity['architecture'], identity['revision']
    rebuilt = linux_support.compile_helpers(arch, revision, fetch)
    digest = build.digest(writer)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        results = []
        for attempt in ('first', 'second'):
            root = Path(tmp) / attempt
            root.mkdir()
            stage, output = root / 'stage', root / 'linked'
            output.mkdir()
            payload, helpers = linux_payload.prepare(stage, arch, revision, inputs, source)
            require(rebuilt == helpers, 'Recompiled helpers differ from the selected inputs')
            facts = recipe(identity, payload, helpers, digest)
            msi = output / PRODUCT
            subprocess.run([writer.resolve(), *facts['command'][1:-2], stage.resolve(), msi.resolve()], check=True)
            results.append(inspect(stage, msi, inputs, facts, output / 'companion.zip'))
        require(build.digest(writer) == digest and results[0] == results[1],
                'Different writer, repeated MSI, companion or readback')
        for name, data in documents(output, results[1], source).items():
            (output / name).write_bytes(data)
        output.rename(dest)
    return results[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=candidate.TARGETS)
    parser.add_argument('revision')
    parser.add_argument('inputs', type=Path)
    parser.add_argument('writer', type=Path, help='Pinned Rust writer executable or - for offline readback')
    parser.add_argument('dest', type=Path)
    parser.add_argument('--actions', action='store_true', help='Require the matching private project reference')
    parser.add_argument('--fetch', action='store_true', help='Fetch a missing pinned Rust target archive')
    parser.add_argument('--verify', action='store_true', help='Verify an existing directory without executing the writer')
    args = parser.parse_args()
    if not sys.flags.isolated or not sys.dont_write_bytecode or sys.platform != 'linux':
        parser.error('Run with python3 -IB on Linux')
    os.umask(0o077)
    identity = candidate.identity(args.arch, args.revision)
    source = actions_project(args.arch, args.revision) if args.actions else None
    if args.verify:
        require(not args.fetch, 'Offline verification never downloads tools')
        writer = None if args.writer == Path('-') else args.writer
        result = verify_product(identity, args.inputs, writer, args.dest, source)
    else:
        result = build_product(identity, args.inputs, args.writer, args.dest, source, args.fetch)
    print(json.dumps({key: result[key] for key in ('revision', 'architecture', 'version', 'sha256', 'companionSha256')}))


if __name__ == '__main__':
    main()
