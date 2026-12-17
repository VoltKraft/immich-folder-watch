"""Index byte-verified native_link.py and hosted_link.py replays."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile

from native_link import PROGRAMS, write_json
from rebuild import ARCHIVE, TARGET, digest


OUTPUTS = {'archive-stats.tsv', 'cargo.jsonl', 'final-link.tar', 'link.map',
           'response.txt', 'version.txt', 'why-extract.tsv'}


def relative_name(name):
    """Keep the original LLD spelling. Never collapse an absolute path or a parent traversal."""
    relative = Path(name)
    if (not relative.parts or relative.is_absolute() or '..' in relative.parts
            or relative.as_posix() != name or '\x00' in name):
        raise ValueError('Unsafe linker input path: ' + name)
    return relative


def under(root, name):
    # Cargo emits absolute paths. LLD removes exactly one leading slash.
    prefix = root.as_posix() + '/'
    if not name.startswith(prefix):
        raise ValueError('Cargo path is outside the selected target: ' + name)
    return relative_name(name[len(prefix):])


def checked_file(root, name):
    """Only descend through real directories inside the explicitly selected tree."""
    relative = relative_name(str(name))
    path = root
    for part in relative.parts:
        path /= part
        mode = path.lstat().st_mode
        if not (stat.S_ISREG(mode) if path == root / relative else stat.S_ISDIR(mode)):
            raise ValueError('Unexpected file type or symlink: ' + str(path))
    return path


def checked_directory(root):
    root = Path(root).absolute()
    if not stat.S_ISDIR(root.lstat().st_mode) or root.resolve(strict=True) != root:
        raise ValueError('Expected an ordinary, absolute directory: ' + str(root))
    return root


def tsv(path):
    with path.open(encoding='utf-8') as stream:
        return list(csv.DictReader(stream, delimiter='\t'))


def archive_member(name):
    archive, sep, member = name.lstrip('/').rpartition('(')
    if not sep or not member.endswith(')'):
        raise ValueError(f'Expected an archive member in the linker record: {name}')
    return archive, member[:-1]


def extraction_records(folder):
    members = defaultdict(set)
    for row in tsv(folder / 'why-extract.tsv'):
        archive, member = archive_member(row['extracted'])
        if member in members[archive]:
            raise ValueError(f'Duplicate extraction: {archive}({member})')
        members[archive].add(member)
    stats, counts = {}, Counter()
    for row in tsv(folder / 'archive-stats.tsv'):
        archive = row['archive'].lstrip('/')
        size = int(row['members'])
        if archive in stats and stats[archive] != size:
            raise ValueError(f'Inconsistent archive size: {archive}')
        stats[archive] = size
        # The link command may name the same archive more than once.
        counts[archive] += int(row['extracted'])
    if members.keys() - stats.keys():
        raise ValueError('Missing extraction statistics')
    for archive in stats:
        if counts[archive] != len(members[archive]):
            raise ValueError(f'Inconsistent extraction records: {archive}')
    return stats, members


def retained_sections(lines):
    columns = re.compile(r'^\s*[0-9a-f]+\s+[0-9a-f]+\s+([0-9a-f]+)\s+\d+( +)(.*)$')
    if next(lines).split() != ['VMA', 'LMA', 'Size', 'Align', 'Out', 'In', 'Symbol']:
        raise ValueError('Unexpected LLD map header')
    sections = defaultdict(Counter)
    output = None
    for line in lines:
        match = columns.fullmatch(line.rstrip('\n'))
        if not match:
            raise ValueError('Unexpected LLD map row: ' + line)
        size, indent, label = match.groups()
        if len(indent) == 1:
            output = label
        elif len(indent) == 9:
            origin, sep, section = label.rpartition(':(')
            if not (output and sep and section.endswith(')')):
                raise ValueError('Unexpected LLD input-section row: ' + label)
            counters = sections[origin.lstrip('/')]
            counters['sections'] += 1
            if output == '.text':
                counters['textSections'] += 1
                counters['textBytes'] += int(size, 16)
        elif len(indent) != 17:
            raise ValueError('Unexpected LLD map columns: ' + line)
    return sections


def cargo_inputs(folder, name, target=Path('/build')):
    artifacts, native, roots = {}, [], []
    messages = [json.loads(line) for line in (folder / 'cargo.jsonl').read_text().splitlines()]
    if not messages or messages[-1] != {'reason': 'build-finished', 'success': True}:
        raise ValueError('Missing successful Cargo completion')
    for item in messages:
        if item['reason'] == 'compiler-artifact':
            for file in item['filenames']:
                under(target, file)
                key = file.removeprefix('/')
                if key in artifacts:
                    raise ValueError('Ambiguous Cargo artifact: ' + file)
                artifacts[key] = item['package_id']
            if item.get('executable'):
                if (item['target']['name'] != name or item['target']['kind'] != ['bin']
                        or item['executable'] != str(target / TARGET / 'release' / name)
                        or item['executable'] not in item['filenames']):
                    raise ValueError('Unexpected Cargo executable')
                roots.append(item['package_id'])
        if item['reason'] == 'build-script-executed':
            for lib in item['linked_libs']:
                if lib.startswith('static='):
                    if not re.fullmatch(r'static=[A-Za-z0-9_+.-]+', lib):
                        raise ValueError('Invalid native library name: ' + lib)
                    output = under(target, item['out_dir'])
                    searches = [under(target, p[7:]) for p in item['linked_paths'] if p.startswith('native=')]
                    if (searches != [output] or output.parts[:3] != (TARGET, 'release', 'build')
                            or output.name != 'out'):
                        raise ValueError('Unexpected static build-script search directory')
                    native.append((item['package_id'], lib, output / ('lib' + lib[7:] + '.a')))
    if len(roots) != 1:
        raise ValueError('Expected exactly one Cargo executable')
    root, = roots
    return artifacts, native, root


def member_names(path):
    # A thin archive can make GNU ar read a member from outside the approved tree.
    with path.open('rb') as stream:
        if stream.read(8) != b'!<arch>\n':
            raise ValueError('Expected a self-contained archive: ' + path.name)
    return subprocess.check_output(['ar', 't', path], text=True).splitlines()


def hash_members(path, names, members):
    occurrences = Counter(names)
    hashes = {}
    for member in sorted(members):
        if (not member or member.startswith(('@', '-')) or '/' in member
                or occurrences[member] != 1):
            raise ValueError(f'Missing or ambiguous member in {path.name}: {member}')
        with subprocess.Popen(['ar', 'p', path, member], stdout=subprocess.PIPE) as process:
            hashes[member] = hashlib.file_digest(process.stdout, 'sha256').hexdigest()
            if process.wait():
                raise ValueError('Cannot read ' + member)
    return hashes


def target_rlibs(artifacts, entries, target):
    """Distinguish target builds, LLD inputs, extracted members and retained sections."""
    prefix = (target / TARGET / 'release').as_posix().lstrip('/') + '/'
    registry = 'registry+https://github.com/rust-lang/crates.io-index#'
    rows = []
    for path, package in sorted(artifacts.items()):
        if not path.startswith(prefix) or not path.endswith('.rlib'):
            continue
        # Local package IDs and compiler paths can contain the runner's workspace.
        row = dict(library=Path(path).name, packageIdSha256=hashlib.sha256(package.encode()).hexdigest(),
                   linkerInput=path in entries)
        if package.startswith(registry):
            row['registryPackage'] = package.removeprefix(registry)
        if path in entries:
            info = entries[path]
            if info['kind'] != 'cargo-artifact' or info['packageId'] != package or 'extracted' not in info:
                raise ValueError('Missing Cargo archive statistics for ' + path)
            members = list(info['extracted'].values())
            counts = Counter()
            for member in members:
                counts.update(member['retained'])
            row.update(sha256=info['sha256'], members=info['archiveMemberCount'], extracted=len(members),
                       retained=sum(bool(m['retained']) for m in members),
                       sections=counts['sections'], textSections=counts['textSections'], textBytes=counts['textBytes'])
        rows.append(row)
    return rows


def analyze(folder, cache, program, role, proof, *, target=Path('/build'), toolchain=Path('/toolchain')):
    folder, cache = checked_directory(folder), checked_directory(cache)
    if set(proof['outputs']) != OUTPUTS:
        raise ValueError('Missing or unexpected link evidence')
    for file, sha in proof['outputs'].items():
        if digest(checked_file(folder, file)) != sha:
            raise ValueError('Changed link evidence: ' + file)
    archive_sizes, selected = extraction_records(folder)
    with (folder / 'link.map').open() as stream:
        sections = retained_sections(stream)
    artifacts, native, root = cargo_inputs(folder, program, target)
    cargo_prefix = target.as_posix().removeprefix('/') + '/'
    sysroot = toolchain / 'lib/rustlib' / TARGET / 'lib'
    sysroot_prefix = sysroot.as_posix().removeprefix('/') + '/'
    entries, from_package = {}, defaultdict(dict)
    synthetic = sections.pop('<internal>', {})
    controls = set()
    with tarfile.open(folder / 'final-link.tar') as tar, tempfile.TemporaryDirectory() as temp:
        for entry in tar:
            if entry.isdir():
                continue
            prefix, path = entry.name.split('/', 1)
            relative_name(path)
            if not entry.isfile() or prefix != 'final-link' or path in entries or path in controls:
                raise ValueError('Unexpected LLD reproducer entry: ' + entry.name)
            if path in ('response.txt', 'version.txt'):
                if hashlib.file_digest(tar.extractfile(entry), 'sha256').hexdigest() != proof['outputs'][path]:
                    raise ValueError('Different LLD control file: ' + path)
                controls.add(path)
                continue
            with tar.extractfile(entry) as stream:
                sha = hashlib.file_digest(stream, 'sha256').hexdigest()
            info = entries[path] = {'sha256': sha, 'size': entry.size}
            if path in artifacts:
                # The reproducer names absolute Cargo locations relative to its own root.
                if digest(checked_file(cache, path.removeprefix(cargo_prefix))) != sha:
                    raise ValueError('Different Cargo artifact in the LLD reproducer: ' + path)
                info.update(kind='cargo-artifact', packageId=artifacts[path])
            elif path.startswith(cargo_prefix):
                package = PROGRAMS[role][0]
                parts = Path(path.removeprefix(cargo_prefix)).parts
                if (len(parts) < 7 or parts[:4] != (TARGET, 'release', 'build', package) or parts[5] != 'out' or
                        not (path.endswith('.rcgu.o') or path.endswith('/symbols.o'))):
                    raise ValueError('Unidentified product link input: ' + path)
                info.update(kind='final-rustc-object', packageId=root)
            elif path.startswith(sysroot_prefix):
                info['kind'] = 'rust-sysroot'
            elif path.startswith(('usr/lib/', 'lib/', 'lib64/')):
                info['kind'] = 'ubuntu-system-input'
            else:
                raise ValueError('Unexpected link input: ' + path)
            if path not in archive_sizes:
                info['retained'] = sections.pop(path, {})
                continue
            info['archiveMemberCount'] = archive_sizes[path]
            # Read member bytes from the actual linker reproducer, including the Rust sysroot and CRT.
            copy = Path(temp) / 'archive'
            with tar.extractfile(entry) as src, copy.open('wb') as dest:
                shutil.copyfileobj(src, dest)
            names = member_names(copy)
            if len(names) != archive_sizes[path]:
                raise ValueError('LLD archive size differs from the members read by GNU ar: ' + path)
            hashes = hash_members(copy, names, selected[path])
            info['extracted'] = {}
            for member, object_sha in hashes.items():
                retained = sections.pop(f'{path}({member})', {})
                info['extracted'][member] = dict(sha256=object_sha, retained=retained)
                if path in artifacts:
                    providers = from_package[artifacts[path]]
                    if member in providers:
                        raise ValueError(f'Ambiguous member in Cargo artifacts for {artifacts[path]}: {member}')
                    providers[member] = (object_sha, retained)
    if controls != {'response.txt', 'version.txt'}:
        raise ValueError('Missing LLD control file')
    if sections or archive_sizes.keys() - entries.keys():
        raise ValueError('Map input or archive not found in the LLD reproducer: ' +
                         str(list(sections)[:2] or (archive_sizes.keys() - entries.keys())))
    providers = []
    for package, lib, archive in native:
        local = checked_file(cache, archive)
        names = member_names(local)
        selected_names = from_package[package].keys() & set(names)
        linked = {}
        for member, sha in hash_members(local, names, selected_names).items():
            expected, retained = from_package[package][member]
            if expected != sha:
                raise ValueError('Different native build-script object in final Rlib: ' + member)
            linked[member] = dict(sha256=sha, retained=retained)
        providers.append(dict(packageId=package, library=lib, path=archive.as_posix(),
                              sha256=digest(local), archiveMemberCount=len(names), matchedExtractions=linked))
    return dict(preStripSha256=proof['preStripSha256'], shippedSha256=proof['shippedSha256'],
                inputs=entries, nativeBuildScripts=providers, linkerSynthetic=synthetic,
                targetRlibs=target_rlibs(artifacts, entries, target))


def publish(index, data):
    # Never truncate an input through a pre-existing link at the output name.
    with tempfile.TemporaryDirectory(dir=index.parent) as temp:
        staged = Path(temp) / index.name
        write_json(staged, data)
        staged.replace(index)


def index_programs(evidence, target_dir, package, result, *, hosted_toolchain=None):
    summary = {}
    for role, (_, program) in PROGRAMS.items():
        if program not in result['programs']:
            continue
        folder = evidence / program
        proof = result['programs'][program]
        if proof['shippedSha256'] != digest(checked_file(package, program)):
            raise ValueError('The selected ELF differs from the captured program: ' + program)
        cache = checked_directory(target_dir / role)
        options = {}
        if hosted_toolchain is not None:
            options.update(target=cache, toolchain=hosted_toolchain)
            image = checked_file(cache, Path(TARGET) / 'release' / program)
            if digest(image) != proof['preStripSha256']:
                raise ValueError('Changed pre-strip executable: ' + program)
        record = analyze(folder, cache, program, role, proof, **options)
        index = folder / 'object-index.json'
        publish(index, record)
        inputs = record['inputs'].values()
        members = [member for item in inputs for member in item.get('extracted', {}).values()]
        text_sections = sum(member['retained'].get('textSections', 0) for member in members)
        text_sections += sum(item.get('retained', {}).get('textSections', 0) for item in inputs)
        summary[program] = dict(shippedSha256=proof['shippedSha256'], objectIndexSha256=digest(index),
                                targetRlibs=record['targetRlibs'],
                                inputs=len(inputs), archives=sum('extracted' in i for i in inputs),
                                extractedObjects=len(members),
                                extractedObjectsWithRetainedSections=sum(bool(m['retained']) for m in members),
                                objectTextSections=text_sections,
                                nativeLibraries={r['library']: len(r['matchedExtractions'])
                                                 for r in record['nativeBuildScripts']})
    result_index = dict(archiveSha256=result['archiveSha256'], revision=result['revision'],
                        captureSha256=digest(evidence / 'result.json'), programs=summary)
    publish(evidence / 'object-index.json', result_index)
    return result_index


def index_hosted(evidence, target_dir, toolchain, package):
    """Index the actual role roots used by build_linux.py on the hosted Ubuntu runner."""
    evidence, target_dir, toolchain, package = map(checked_directory, (evidence, target_dir, toolchain, package))
    if any(evidence.is_relative_to(p) for p in (target_dir, toolchain, package)):
        raise ValueError('Choose evidence outside the original build')
    result = json.loads(checked_file(evidence, 'result.json').read_bytes())
    archive = checked_file(package, ARCHIVE)
    receipt = checked_file(package, 'compiler.json')
    compiler = json.loads(receipt.read_bytes())
    names = {name for _, name in PROGRAMS.values()}
    if (result['archiveSha256'] != digest(archive) or result['compilerReceiptSha256'] != digest(receipt)
            or result['revision'] != compiler['revision'] or result['target'] != TARGET or compiler['target'] != TARGET
            or names != result['programs'].keys() or names != compiler['executables'].keys()):
        raise ValueError('Different package or compiler receipt for the hosted capture')
    expected = {'compiler.json': result['compilerReceiptSha256']}
    linker_sha = digest(checked_file(toolchain, Path('lib/rustlib') / TARGET / 'bin/rust-lld'))
    for program, proof in result['programs'].items():
        if (proof['shippedSha256'] != compiler['executables'][program]['sha256']
                or proof['linkerSha256'] != linker_sha):
            raise ValueError('Unexpected linker or shipped program: ' + program)
        expected[program] = proof['shippedSha256']
    packed = {}
    with tarfile.open(archive, 'r|gz') as bundle:
        for item in bundle:
            name = item.name.removeprefix(ARCHIVE.removesuffix('.tar.gz') + '/')
            if name in expected:
                if name == item.name or name in packed or not item.isfile():
                    raise ValueError('Unexpected package member: ' + name)
                with bundle.extractfile(item) as stream:
                    packed[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    if packed != expected:
        raise ValueError('Different compiler receipt or shipped programs inside the package')
    return index_programs(evidence, target_dir, package, result, hosted_toolchain=toolchain)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', required=True, type=Path)
    roots = parser.add_mutually_exclusive_group(required=True)
    roots.add_argument('--build-dir', type=Path)
    roots.add_argument('--target-root', type=Path, help='Hosted build target directory containing both role directories')
    parser.add_argument('--toolchain', type=Path)
    parser.add_argument('--package', type=Path, help='Hosted portable output containing the archive and compiler receipt')
    args = parser.parse_args()
    if args.target_root:
        if not (args.toolchain and args.package):
            parser.error('Supply the hosted --toolchain and --package directories')
        index_hosted(args.evidence, args.target_root, args.toolchain, args.package)
        return
    if args.toolchain or args.package:
        parser.error('Use --toolchain and --package only with --target-root')
    evidence = checked_directory(args.evidence)
    build = checked_directory(args.build_dir)
    if evidence.is_relative_to(build):
        parser.error('Choose evidence outside the original build')
    result = json.loads(checked_file(evidence, 'result.json').read_bytes())
    original = json.loads(checked_file(build, 'result.json').read_bytes())
    package = checked_directory(build / 'linux-x64')
    if (result['revision'] != original['revision'] or result['archiveSha256'] != digest(checked_file(package, ARCHIVE))
            or result['compilerReceiptSha256'] != digest(checked_file(package, 'compiler.json'))):
        raise ValueError('The selected build differs from the native link capture')
    index_programs(evidence, checked_directory(build / 'cargo-target'), package, result)


if __name__ == '__main__':
    main()
