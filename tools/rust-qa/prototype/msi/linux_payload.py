"""Validate the portable archive and stage just the fixed Rust writer inputs."""
import json
from pathlib import Path
import stat
import uuid
from zipfile import ZipFile

from linux_support import binaries, candidate, portable, require, rust, support
import build
import process_guard
import schema_scope


def regular_files(root):
    require(root.is_dir() and not root.is_symlink(), 'Expected a plain directory')
    paths = list(root.rglob('*'))
    require(all(not path.is_symlink() and (path.is_dir() or path.is_file()) for path in paths),
            'Unexpected link or special file')
    return {path.relative_to(root).as_posix() for path in paths if path.is_file()}


def checked_zip(package, names):
    require(sorted(package.namelist()) == sorted(names), 'Unexpected or duplicate ZIP members')
    require(all(stat.S_IFMT(row.external_attr >> 16) in (0, stat.S_IFREG) for row in package.infolist())
            and sum(row.file_size for row in package.infolist()) < 512 * 1024**2, 'Unexpected ZIP type or size')


def programs(archive, files, revision, arch):
    prefix = archive.stem + '/'
    with ZipFile(archive) as package:
        checked_zip(package, [prefix + name for name in build.FILES])
        files.mkdir()
        for name in build.FILES:
            (files / name).write_bytes(package.read(prefix + name))
    with ZipFile(files / binaries.NOTICES) as nested:
        checked_zip(nested, set(nested.namelist()))
        manifest = json.loads(nested.read('manifest.json'))
        spdx = json.loads(nested.read('portable.spdx.json'))
        require(set(manifest['nativeComponents']) == {'mingw-w64', 'libunwind', 'windows-rs'}
                and spdx['name'] == archive.stem + '-' + revision, 'Different LLVM-MinGW notices')
        division = 'docs/rust/windows-division-notice.txt'
        require(('repository/' + division in nested.namelist()) == (arch == 'x64'), 'Unexpected division credits')
        for path in ['rust/audit/notices/rust-runtime-credits.txt'] + ([division] if arch == 'x64' else []):
            require(nested.read('repository/' + path) == binaries.git('cat-file', 'blob', revision + ':' + path),
                    'Different Windows runtime credits')
    compiled = {}
    for program, compiler in binaries.PROGRAMS.items():
        path = files / Path(program).name
        compiled[program] = path.read_bytes()
        compiled[compiler] = (files / (path.stem + '-compiler.json')).read_bytes()
        record = json.loads(compiled[compiler])
        candidate.check_program(path, record, arch, gnu=True)
        require(record['revision'] == revision
                and record.get('executableSha256', record.get('sha256')) == rust.digest(compiled[program]),
                'Different program revision or image')
    # This also checks the ZIP manifest, all notice texts, compiler records,
    # embedded font evidence, runtime terms and the portable SPDX associations.
    proof = portable.review(archive, revision, compiled, arch)
    return compiled, proof


def support_files(inputs, stage, revision, arch, compiled):
    files = {path: (inputs / path).read_bytes() for path in binaries.RESOURCES}
    files.update({name: compiled[name] for name in (binaries.LAUNCH, binaries.STARTER)})
    launch = json.loads(files[binaries.LAUNCH])
    messages = json.loads(files['message-resource/compiler.json'])
    guard = json.loads(files['process-guard/compiler.json'])
    binaries.verify_tools(arch, launch, messages, guard)
    require(all(row['revision'] == revision and row['target'] == candidate.TARGETS[arch]
                for row in (launch, messages, guard)), 'Different helper target or revision')
    for role, record in [('message-resource', messages), ('process-guard', guard)]:
        require(files[role + '/compiler.json'] == support.encode(role, record, arch), 'Different helper metadata')
    require(files[binaries.LAUNCH] == portable.launcher_record(
        revision, json.loads(rust.checked(portable.ROOT / 'rust/toolchain-inputs.json', portable.TOOLCHAIN)),
        stage / 'files' / portable.launcher.BINARY, launch['generatedImportSha256'], arch), 'Different starter record')
    image = stage / process_guard.BINARY
    image.write_bytes(files[binaries.GUARD])
    process_guard.verify_guard(image, arch, guard)
    data = files[binaries.MESSAGE]
    (stage / build.EVENT_DLL).write_bytes(data)
    event = candidate.MESSAGE
    require(messages['dll'] == dict(name=build.EVENT_DLL, **event['describe'](data),
                                    **event['inspect'](data, candidate.TARGETS[arch])), 'Different message resource')
    return files, guard


def guid(value):
    return '{' + str(value).upper() + '}'


def components(stage, arch):
    folder = 'Immich Folder Watch Rust Prototype'
    event = '{6F1882D0-CAD8-5D56-A7DD-FD0641674E2F}'
    if arch == 'arm64':
        folder += ' (ARM64 experimental)'
        event = guid(uuid.uuid5(candidate.FAMILIES[arch], 'event messages'))
    table = stage / 'files.tsv'
    with table.open('x', encoding='utf-8', newline='\n') as stream:
        for name in sorted(build.FILES | {build.EVENT_DLL}):
            component = event if name == build.EVENT_DLL else schema_scope.component_id(folder, name)
            path = (stage if name == build.EVENT_DLL else stage / 'files') / name
            print(name, component, *schema_scope.file_hash(path.read_bytes()), sep='\t', file=stream)
    return build.digest(table)


def prepare(stage, arch, revision, inputs, source=None):
    names = regular_files(inputs)
    required = {f'immich-folder-watch-windows-{arch}.zip', *binaries.RESOURCES}
    if source is not None:
        require(names == binaries.payload_files(arch) | set(binaries.ATTACHED), 'Unexpected Actions payload files')
        texts = binaries.payload_evidence(revision, arch, source, lambda name: (inputs / name).read_bytes())
        require(all((inputs / name).read_bytes() == data for name, data in texts.items()), 'Different project texts')
    else:
        require(required <= names <= binaries.payload_files(arch) | set(binaries.ATTACHED), 'Unexpected payload files')
    stage.mkdir(mode=0o700)
    archive = inputs / f'immich-folder-watch-windows-{arch}.zip'
    files = stage / 'files'
    compiled, proof = programs(archive, files, revision, arch)
    support_data, guard = support_files(inputs, stage, revision, arch, compiled)
    hashes = {name: build.digest(files / name) for name in sorted(build.FILES)}
    digest = build.digest(archive)
    if 'windows-package.json' in names:
        pair = json.loads((inputs / 'windows-package.json').read_bytes())
        require(pair['revision'] == revision and pair['packageSha256'] == pair['repeatSha256'] == digest
                and pair['entries'] == {k: v for k, v in hashes.items() if k != 'SHA256SUMS'},
                'Different x64 package receipt')
    return dict(applicationTarget=candidate.APPLICATION_TARGETS[arch], archiveSha256=digest, files=hashes,
                componentsSha256=components(stage, arch), processGuard=guard, portableReview=proof,
                eventMessages=dict(name=build.EVENT_DLL, sha256=rust.digest(support_data[binaries.MESSAGE]),
                                   compilerSha256=rust.digest(support_data['message-resource/compiler.json']))), support_data
