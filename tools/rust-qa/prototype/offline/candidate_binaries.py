"""Supply and check the early project reference for private Windows support and compiler ZIPs."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import re
import runpy
import sys
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from candidate_msi_source import LABELS, PROJECT, digest, git, members, require

STARTER = 'prototype-worker/Start-Immich-Folder-Watch.exe'
LAUNCH = 'prototype-worker/launcher-compiler.json'
MESSAGE = 'message-resource/ImmichFolderWatchMessages.dll'
GUARD = 'process-guard/process-guard.dll'
RESOURCES = (MESSAGE, 'message-resource/compiler.json', GUARD, 'process-guard/compiler.json')
NATIVE = (STARTER, LAUNCH, *RESOURCES)
PROGRAMS = {
    STARTER: LAUNCH,
    'prototype-desktop/immich-folder-watch.exe': 'prototype-desktop/compiler.json',
    'prototype-worker/immich-folder-watch-worker.exe': 'prototype-worker/build.json',
}
ATTACHED = ('LICENSE', 'SOURCE.txt')
NOTICES = 'third-party-notices.zip'
SUPPORT = {*NATIVE, *ATTACHED}
COMPILER = {*SUPPORT, *PROGRAMS, *PROGRAMS.values(), 'prototype-worker/sources.json', NOTICES}


def verify_tools(arch, launcher, messages, guard):
    """Match the SDK-free support route before accepting the source directions."""
    prototype = Path(__file__).resolve().parents[1]
    saved = sys.path[:]
    try:
        # Use the observer's vetted recipes. Never import from a downloaded archive.
        sys.path[:0] = [str(prototype), str(prototype / 'msi')]
        import build_windows_launcher as starter
        import process_guard as action
    finally:
        sys.path[:] = saved
    event = runpy.run_path(str(prototype.parent / 'platform-logs/build_message_dll.py'))
    starter.verify_named(launcher, arch)
    target = action.TARGETS[arch]
    for row in (launcher, guard):
        action.verify_codegen(row['codegen'], target, named=True)
    require(guard == action.named_receipt(arch, guard['revision'], action.named_imports.IMAGES[action.BINARY][arch],
                                          guard['codegen']), 'Different named process guard')
    require(messages['dll']['sha256'] == event['IMAGES'][arch]
            and messages['source']['sha256'] == event['SOURCE_SHA256'] and messages['resource'] == event['RESOURCE']
            and messages['commands'] == [event['command'](target)] and set(messages['tools']) == {'rust-lld.exe'}
            and launcher['linkerSha256'] == launcher['codegen']['linkerSha256']
            == messages['tools']['rust-lld.exe']['sha256'], 'Different event build or linker')


def check_reference(revision, arch, source):
    require(re.fullmatch('[a-f0-9]{40}', revision) and arch in LABELS
            and all(type(source[k]) is int and source[k] > 0 for k in ('id', 'run'))
            and re.fullmatch('[a-f0-9]{64}', source['sha256']), 'Invalid native source reference')


def helper_directions(revision, *, payload):
    """Keep earlier downloads reproducible against their own candidate workflow."""
    import candidate_receipt
    if b'msi/linux_support.py' in candidate_receipt.workflow(revision):
        return """See tools/rust-qa/prototype/msi/linux/README.md. Rebuild the three helpers
with linux_support.py and the installer with linux.py and tools/rust-msi.
The helper records reproduce the old Windows metadata for compatibility.
The Linux tool hashes and repeated links are recorded in build.json.
Obtain the matching dependency sources and Rust tools separately."""
    if payload:
        return """Obtain required dependency sources and authorized tools separately. For modified WiX
see docs/rust/wix-candidate-rebuild.md. No SDK or runtime rights are granted."""
    return 'Use separately authorized Windows tools. No SDK or runtime rights are granted.'


def payload_evidence(revision, arch, source, read):
    """Keep instructions with the loose DLLs even when downloaded without the installer."""
    check_reference(revision, arch, source)
    target = ('x86_64' if arch == 'x64' else 'aarch64') + '-pc-windows-msvc'
    hashes = {name: digest(read(name)) for name in RESOURCES}
    event = json.loads(read('message-resource/compiler.json'))
    guard = json.loads(read('process-guard/compiler.json'))
    require(all(row['revision'] == revision and row['target'] == target for row in (event, guard))
            and event['dll']['sha256'] == hashes[MESSAGE] and guard['architecture'] == arch
            and guard['sha256'] == guard['repeatedSha256'] == hashes[GUARD], 'Different payload resources')
    text = f"""Immich Folder Watch private Windows installer inputs for {LABELS[arch]}
Revision {revision}
The project uses GNU AGPL version 3 only. See LICENSE. No warranty.

Download and verify the matching project with the same account
https://github.com/VoltKraft/immich-folder-watch/actions/runs/{source['run']}/artifacts/{source['id']}
{PROJECT}-{revision}.zip
SHA-256 {source['sha256']}

Check the original ZIPs against the authenticated Actions listing. The link
expires. If access fails, contact the provider for the matching materials.
Follow README.md in the project ZIP to restore project.pack and verify inputs.json.
See .github/workflows/rust-candidate-windows.yaml and tools/rust-qa/prototype/msi/README.md.
Keep tools/rust-qa/prototype/msi/process_guard.rs, process_guard.py and named_imports.py
and tools/rust-qa/platform-logs/Messages.mc and build_message_dll.py with their inputs.
For the editor, worker and starter keep the README.md, LICENSE and third-party-notices.zip
inside immich-folder-watch-windows-{arch}.zip. Keep all notices with the programs.
{helper_directions(revision, payload=True)}

Installer DLLs and compiler records (SHA-256)
"""
    text += ''.join(f'{value}  {name}\n' for name, value in hashes.items())
    return {'LICENSE': git('cat-file', 'blob', revision + ':LICENSE'), 'SOURCE.txt': text.encode()}


def payload_files(arch):
    names = {f'immich-folder-watch-windows-{arch}.zip', *RESOURCES}
    if arch == 'x64':
        names.add('windows-package.json')
    return names


def check_payload_texts(package, revision, arch, source):
    """Require the format selected by the product workflow, independent of the supplied ZIP."""
    import candidate_receipt
    expected = payload_files(arch)
    attached = b'candidate_binaries.py payload' in candidate_receipt.workflow(revision)
    members(package, expected | set(ATTACHED) if attached else expected, 'Unexpected payload members')
    if attached:
        extra = payload_evidence(revision, arch, source, package.read)
        require(all(package.read(name) == raw for name, raw in extra.items()), 'Different payload source directions')
        return {name: digest(raw) for name, raw in extra.items()}


def evidence(revision, arch, source, read):
    """Use exactly the same six native files and two accompanying texts in both uploads."""
    check_reference(revision, arch, source)
    target = ('x86_64' if arch == 'x64' else 'aarch64') + '-pc-windows-msvc'
    hashes = {name: digest(read(name)) for name in NATIVE}
    launcher = json.loads(read(LAUNCH))
    messages = json.loads(read('message-resource/compiler.json'))
    guard = json.loads(read('process-guard/compiler.json'))
    require(all(row['revision'] == revision and row['target'] == target for row in (launcher, messages, guard))
            and launcher['sha256'] == hashes[STARTER] and messages['dll']['sha256'] == hashes[MESSAGE]
            and guard['architecture'] == arch and guard['sha256'] == guard['repeatedSha256'] == hashes[GUARD],
            'Different support program or compiler record')
    verify_tools(arch, launcher, messages, guard)
    text = f"""Immich Folder Watch private Windows build inputs for {LABELS[arch]}
Revision {revision}
The project uses GNU AGPL version 3 only. See LICENSE. No warranty.

Download the matching project and build instructions with the same account
https://github.com/VoltKraft/immich-folder-watch/actions/runs/{source['run']}/artifacts/{source['id']}
{PROJECT}-{revision}.zip
SHA-256 {source['sha256']}

Compare the original ZIPs against the authenticated Actions listing.
The link expires. If access fails, contact the provider of this copy.
Follow README.md in that project to restore project.pack and check inputs.json.
Use .github/workflows/rust-candidate-windows.yaml for the compile and payload
steps. See tools/rust-qa/prototype/msi/README.md for the guard and event DLL.
For the starter and guard keep tools/rust-qa/prototype/msi/named_imports.py.
For the message resource keep tools/rust-qa/platform-logs/build_message_dll.py
and Messages.mc. The three helpers use the Rust linker.
{helper_directions(revision, payload=False)}

Keep these texts with both windows-support-{arch} and windows-compiler-{arch}.
The compiler download additionally contains the LLVM-MinGW editor and worker.
Keep its third-party-notices.zip with them. Obtain their matching dependencies
and build inputs separately. The x64 compiler kit applies to x64 only.

Support files shared by both downloads (SHA-256)
"""
    text += ''.join(f'{value}  {name}\n' for name, value in hashes.items())
    return {'LICENSE': git('cat-file', 'blob', revision + ':LICENSE'), 'SOURCE.txt': text.encode()}


def notices(portable, revision, arch, read):
    """Check all program and compiler bytes before associating any notice with a raw EXE."""
    prefix = f'immich-folder-watch-windows-{arch}/'
    mapping = {}
    for program, record in PROGRAMS.items():
        name = Path(program).stem
        mapping[name + '.exe'] = program
        mapping[name + '-compiler.json'] = record
    names = {*mapping, 'REVISION.txt', 'LICENSE', 'README.md', NOTICES}
    members(portable, {prefix + name for name in names | {'SHA256SUMS'}}, 'Unexpected portable members')
    hashes = {name: digest(portable.read(prefix + name)) for name in sorted(names)}
    require(portable.read(prefix + 'SHA256SUMS') == ''.join(
        f'{value}  {name}\n' for name, value in hashes.items()).encode()
        and portable.read(prefix + 'REVISION.txt') == (revision + '\n').encode()
        and portable.read(prefix + 'LICENSE') == read('LICENSE'), 'Different portable manifest or license')
    require(all(digest(read(path)) == hashes[name] for name, path in mapping.items()),
            'Different portable program or compiler record')
    raw = portable.read(prefix + NOTICES)
    with ZipFile(BytesIO(raw)) as archive:
        manifest = json.loads(archive.read('manifest.json'))
        texts = manifest['notices']
        members(archive, {*texts, 'NOTICE.txt', 'manifest.json', 'portable.spdx.json'}, 'Unexpected notice members')
        programs = manifest['programs']
        require(manifest['platform'] == 'windows-' + arch and manifest['revision'] == revision
                and archive.read('NOTICE.txt').startswith(f'{prefix[:-1]} at {revision}\n\n'.encode())
                and texts and all(digest(archive.read(name)) == value for name, value in texts.items()),
                'Different notice text or identity')
        require(set(programs) == {Path(name).name for name in PROGRAMS}, 'Different notice program set')
        for name, row in programs.items():
            compiler = Path(name).stem + '-compiler.json'
            require(row['sha256'] == hashes[name] and row['compilerReceipt'] == compiler
                    and row['compilerReceiptSha256'] == hashes[compiler], 'Different notice compiler inputs')
        spdx = digest(archive.read('portable.spdx.json'))
    hashes['SHA256SUMS'] = digest(portable.read(prefix + 'SHA256SUMS'))
    return raw, hashes, spdx


def stage(mode, arch, root, payload=None):
    revision = os.environ['GITHUB_SHA']
    source = dict(run=int(os.environ['GITHUB_RUN_ID']), id=int(os.environ['SOURCE_ID']),
                  sha256=os.environ['SOURCE_DIGEST'].removeprefix('sha256:'))
    require(mode in ('support', 'verify', 'applications', 'payload') and (mode == 'applications') == (payload is not None),
            'Supply a portable ZIP only for the applications')
    # The Windows workspace also contains the separate Notebook build. Upload only the three named folders.
    folders = [root / name for name in ('prototype-worker', 'message-resource', 'process-guard')]
    paths = ([p for folder in folders for p in (folder, *folder.rglob('*'))]
             if mode == 'support' else list(root.rglob('*')))
    expected = {'support': set(NATIVE), 'verify': SUPPORT, 'payload': payload_files(arch),
                'applications': COMPILER - {NOTICES}}[mode]
    require(not root.is_symlink() and all(not p.is_symlink() and (p.is_dir() or p.is_file()) for p in paths)
            and {p.relative_to(root).as_posix() for p in paths if p.is_file()} == expected,
            'Unexpected build input files')

    def read(name):
        return (root / name).read_bytes()

    extra = (payload_evidence if mode == 'payload' else evidence)(revision, arch, source, read)
    if mode in ('support', 'payload'):
        require(all(not (root / n).exists() and not (root / n).is_symlink() for n in extra), 'Use fresh outputs')
    else:
        require(all(read(name) == data for name, data in extra.items()), 'Different native source directions')
        if mode == 'verify':
            return
        with ZipFile(payload) as package:
            extra = {NOTICES: notices(package, revision, arch, read)[0]}
    for name, data in extra.items():
        with (root / name).open('xb') as stream:
            stream.write(data)


def check_compiler(directory, records, revision, arch):
    """Verify one compiler standalone or as part of the complete private candidate import."""
    from candidate_packs import archive, member

    project = records[PROJECT]
    compiler = records['windows-compiler-' + arch]
    payload = records['windows-payload-' + arch]
    require(project['run'] == compiler['run'] == payload['run'], 'Different compiler workflow run')
    with archive(directory, compiler) as raw, archive(directory, payload) as packed:
        members(raw, COMPILER, 'Unexpected compiler members')
        extra = evidence(revision, arch, project, raw.read)
        require(all(raw.read(name) == data for name, data in extra.items()), 'Different compiler source directions')
        require(all(member(raw, name) == member(packed, name) for name in RESOURCES), 'Different payload resources')
        texts = check_payload_texts(packed, revision, arch, project)
        with ZipFile(BytesIO(packed.read(f'immich-folder-watch-windows-{arch}.zip'))) as portable:
            original, files, spdx = notices(portable, revision, arch, raw.read)
        require(original == raw.read(NOTICES), 'Different compiler notices')
        row = dict(sourceId=project['id'], noticesSha256=digest(original), files=files, portableSpdxSha256=spdx,
                   supportFiles={name: member(raw, name) for name in sorted(SUPPORT)})
        if texts:
            row['payloadTexts'] = texts
        return row


def check_kit(directory, records, revision):
    """Match the mixed x64 source download to the separately checked compiler and portable ZIP."""
    from candidate_packs import archive, member

    kit = records['windows-x64-sources']
    compiler = records['windows-compiler-x64']
    payload = records['windows-payload-x64']
    require(kit['run'] == compiler['run'] == payload['run'], 'Different source kit workflow run')
    inputs = ('windows-x64-sources.tar', 'desktop.zip', 'worker.zip')
    with archive(directory, kit) as source, archive(directory, compiler) as raw, archive(directory, payload) as packed:
        members(source, {*inputs, 'SHA256SUMS', *ATTACHED, NOTICES}, 'Unexpected x64 source kit members')
        require(all(member(source, n) == member(raw, n) for n in (*ATTACHED, NOTICES)),
                'Different x64 source kit notices')
        hashes = {name: member(source, name) for name in inputs}
        require(source.read('SHA256SUMS') == ''.join(f'{v}  {k}\n' for k, v in hashes.items()).encode(),
                'Different x64 source kit checksums')
        receipt = json.loads(packed.read('windows-package.json'))
        require(receipt['revision'] == revision, 'Different x64 source kit revision')
        for role in ('desktop', 'worker'):
            name = role + '.zip'
            require(receipt['compilerInputs'][role]['digest'] == 'sha256:' + hashes[name],
                    'Different x64 source kit compiler ZIP')
            prefix = 'prototype-' + role + '/'
            files = {path.removeprefix(prefix) for path in COMPILER if path.startswith(prefix)}
            with ZipFile(BytesIO(source.read(name))) as programs:
                members(programs, files, 'Unexpected x64 source kit compiler files')
                require(all(member(programs, path) == member(raw, prefix + path) for path in files),
                        'Different x64 source kit compiler file')
    return hashes


def check(directory, records, revision):
    from candidate_packs import archive, member

    results = {}
    for arch in LABELS:
        row = check_compiler(directory, records, revision, arch)
        support = records['windows-support-' + arch]
        require(support['run'] == records[PROJECT]['run'], 'Different support workflow run')
        with archive(directory, support) as package:
            members(package, SUPPORT, 'Unexpected support members')
            require(all(member(package, name) == value for name, value in row['supportFiles'].items()),
                    'Different support download')
        final = records['private-rust-msi-' + LABELS[arch]]
        with archive(directory, final) as installer:
            require(json.loads(installer.read('build.json'))['files'] == row['files'], 'Different installed files')
            with ZipFile(BytesIO(installer.read('companion.zip'))) as companion:
                require(member(companion, 'portable.spdx.json') == row['portableSpdxSha256'],
                        'Different portable SPDX bytes in companion')
        results[arch] = row
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('support', 'verify', 'applications', 'payload'))
    parser.add_argument('arch', choices=LABELS)
    parser.add_argument('root', type=Path)
    parser.add_argument('payload', type=Path, nargs='?')
    stage(**vars(parser.parse_args()))
