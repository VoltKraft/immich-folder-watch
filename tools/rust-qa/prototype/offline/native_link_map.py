"""Index the files and retained input sections of byte-verified native_link.py replays."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

from native_link import PROGRAMS, write_json
from rebuild import ARCHIVE, digest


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


def cargo_inputs(folder, name):
    artifacts, native, roots = {}, [], []
    for line in (folder / 'cargo.jsonl').read_text().splitlines():
        item = json.loads(line)
        if item['reason'] == 'compiler-artifact':
            for file in item['filenames']:
                artifacts[file.lstrip('/')] = item['package_id']
            if item.get('executable') and item['target']['name'] == name:
                roots.append(item['package_id'])
        if item['reason'] == 'build-script-executed':
            for lib in item['linked_libs']:
                if lib.startswith('static='):
                    # Check the build script's actual search paths and locate the archive it produced.
                    candidates = [Path(p.removeprefix('native=/build/')) / ('lib' + lib[7:] + '.a')
                                  for p in item['linked_paths'] if p.startswith('native=/build/')]
                    native.append((item['package_id'], lib, candidates))
    root, = roots
    return artifacts, native, root


def member_names(path):
    return subprocess.check_output(['ar', 't', path], text=True).splitlines()


def hash_members(path, names, members):
    occurrences = Counter(names)
    hashes = {}
    for member in sorted(members):
        if occurrences[member] != 1:
            raise ValueError(f'Missing or ambiguous member in {path.name}: {member}')
        with subprocess.Popen(['ar', 'p', path, member], stdout=subprocess.PIPE) as process:
            hashes[member] = hashlib.file_digest(process.stdout, 'sha256').hexdigest()
            if process.wait():
                raise ValueError('Cannot read ' + member)
    return hashes


def analyze(folder, cache, program, role, proof):
    for file, sha in proof['outputs'].items():
        if digest(folder / file) != sha:
            raise ValueError('Changed link evidence: ' + file)
    archive_sizes, selected = extraction_records(folder)
    with (folder / 'link.map').open() as stream:
        sections = retained_sections(stream)
    artifacts, native, root = cargo_inputs(folder, program)
    entries, from_package = {}, defaultdict(dict)
    synthetic = sections.pop('<internal>', {})
    with tarfile.open(folder / 'final-link.tar') as tar, tempfile.TemporaryDirectory() as temp:
        for entry in tar:
            if not entry.isfile():
                continue
            prefix, path = entry.name.split('/', 1)
            if prefix != 'final-link' or path in entries:
                raise ValueError('Unexpected LLD reproducer entry: ' + entry.name)
            if path in ('response.txt', 'version.txt'):
                if hashlib.file_digest(tar.extractfile(entry), 'sha256').hexdigest() != proof['outputs'][path]:
                    raise ValueError('Different LLD control file: ' + path)
                continue
            with tar.extractfile(entry) as stream:
                sha = hashlib.file_digest(stream, 'sha256').hexdigest()
            info = entries[path] = {'sha256': sha, 'size': entry.size}
            if path in artifacts:
                info.update(kind='cargo-artifact', packageId=artifacts[path])
            elif path.startswith('build/'):
                package = PROGRAMS[role][0]
                parts = Path(path).parts
                if (len(parts) < 8 or parts[2:5] != ('release', 'build', package) or parts[6] != 'out' or
                        not (path.endswith('.rcgu.o') or path.endswith('/symbols.o'))):
                    raise ValueError('Unidentified product link input: ' + path)
                info.update(kind='final-rustc-object', packageId=root)
            elif path.startswith('toolchain/'):
                info['kind'] = 'rust-sysroot'
            elif path.startswith(('usr/', 'lib/', 'lib64/')):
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
    if sections or archive_sizes.keys() - entries.keys():
        raise ValueError('Map input or archive not found in the LLD reproducer: ' +
                         str(list(sections)[:2] or (archive_sizes.keys() - entries.keys())))
    providers = []
    for package, lib, candidates in native:
        matches = [p for p in candidates if (cache / p).is_file()]
        if len(matches) != 1:
            raise ValueError(f'Static build-script archive not uniquely resolved: {package} {lib}')
        archive = matches[0]
        names = member_names(cache / archive)
        selected_names = from_package[package].keys() & set(names)
        linked = {}
        for member, sha in hash_members(cache / archive, names, selected_names).items():
            expected, retained = from_package[package][member]
            if expected != sha:
                raise ValueError('Different native build-script object in final Rlib: ' + member)
            linked[member] = dict(sha256=sha, retained=retained)
        providers.append(dict(packageId=package, library=lib, path=archive.as_posix(),
                              sha256=digest(cache / archive), archiveMemberCount=len(names), matchedExtractions=linked))
    return dict(preStripSha256=proof['preStripSha256'], shippedSha256=proof['shippedSha256'],
                inputs=entries, nativeBuildScripts=providers, linkerSynthetic=synthetic)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', required=True, type=Path)
    parser.add_argument('--build-dir', required=True, type=Path)
    args = parser.parse_args()
    evidence = args.evidence.resolve()
    build = args.build_dir.resolve()
    if evidence.is_relative_to(build):
        parser.error('Choose evidence outside the original build')
    result = json.loads((evidence / 'result.json').read_bytes())
    original = json.loads((build / 'result.json').read_bytes())
    package = build / 'linux-x64'
    if (result['revision'] != original['revision'] or result['archiveSha256'] != digest(package / ARCHIVE)
            or result['compilerReceiptSha256'] != digest(package / 'compiler.json')):
        raise ValueError('The selected build differs from the native link capture')
    summary = {}
    for role, (_, program) in PROGRAMS.items():
        if program not in result['programs']:
            continue
        folder = evidence / program
        proof = result['programs'][program]
        if proof['shippedSha256'] != digest(package / program):
            raise ValueError('The selected ELF differs from the captured program: ' + program)
        record = analyze(folder, build / 'cargo-target' / role, program, role, proof)
        index = folder / 'object-index.json'
        write_json(index, record)
        inputs = record['inputs'].values()
        members = [member for item in inputs for member in item.get('extracted', {}).values()]
        text_sections = sum(member['retained'].get('textSections', 0) for member in members)
        text_sections += sum(item.get('retained', {}).get('textSections', 0) for item in inputs)
        summary[program] = dict(shippedSha256=proof['shippedSha256'], objectIndexSha256=digest(index),
                                inputs=len(inputs), archives=sum('extracted' in i for i in inputs),
                                extractedObjects=len(members),
                                extractedObjectsWithRetainedSections=sum(bool(m['retained']) for m in members),
                                objectTextSections=text_sections,
                                nativeLibraries={r['library']: len(r['matchedExtractions'])
                                                 for r in record['nativeBuildScripts']})
    write_json(evidence / 'object-index.json', dict(archiveSha256=result['archiveSha256'], revision=result['revision'],
                                                    captureSha256=digest(evidence / 'result.json'), programs=summary))


if __name__ == '__main__':
    main()
