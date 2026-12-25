"""Match ring's two direct Fiat ELF inputs to the worker and check both native crates' notice sets."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tomllib

search = sys.path[:]
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import linked_objects
    import native_provenance as provenance
    from native_provenance import CORE, FIAT, RING, SQLITE, WORKER, portable, require, sha
finally:
    sys.path[:] = search

OBJDUMP = Path('/usr/bin/objdump')
AUTHORS = 'rust/audit/notices/ring-0.17.14-fiat-AUTHORS'
AUTHORS_SHA256 = 'ad74c036a6afaedc418fed65f171c877c2f74a4c70938a03930aa11c98a20508'
CRATES = {
    RING: dict(version='0.17.14', checksum='a4689e6c2294d81e88dc6261c768b63bc4fcdb852be6d1352498b114f61383b7'),
    SQLITE: dict(version='0.40.0', checksum='b06e69070b7e12262b0cd90832f0a7396f142a2b330181255562decf9f0c6215'),
}
# Entry signatures in the stripped x64 controls. Validate every subsequent
# instruction through ret, including the entry bytes used for selection.
ENTRIES = {
    'fiat_curve25519_adx_mul': bytes.fromhex('f30f1efa 55 4889e5 4889d0 488b5618'),
    'fiat_curve25519_adx_square': bytes.fromhex('f30f1efa 55 4889e5 488b16 c462fbf65608'),
}
NATIVE_NOTICES = {
    RING: {'LICENSE', 'LICENSE-BoringSSL', 'LICENSE-other-bits', FIAT,
           'src/polyfill/once_cell/LICENSE-APACHE', 'src/polyfill/once_cell/LICENSE-MIT'},
    SQLITE: {'LICENSE'},
}


def fiat_authors(revision, notices):
    """Derive the supplemental notice requirement from the package tree, even on a newer checkout."""
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected the original package revision')
    git = ['git', '--no-replace-objects', '-C', portable.ROOT]
    env = dict(PATH='/usr/bin:/bin', GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='',
               GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1')
    entry = subprocess.check_output([*git, 'ls-tree', '-z', revision, '--', AUTHORS], env=env, timeout=30)
    member = 'repository/' + AUTHORS
    if not entry:
        require(member not in notices, 'Unexpected Fiat AUTHORS for the original package revision')
        return {}
    require(entry == f'100644 blob b67f8f97c1585893b44d009ee717b341f79d4ead\t{AUTHORS}\0'.encode(),
            'Unexpected Fiat AUTHORS blob or mode')
    data = subprocess.check_output([*git, 'cat-file', 'blob', revision + ':' + AUTHORS], env=env, timeout=30)
    require(len(data) == 648 and sha(data) == AUTHORS_SHA256, 'Changed Fiat AUTHORS source')
    return {member: data}


def notice_set(package, files, record, notices, revision):
    """Reconstruct the complete per-crate attribution map, including headers and unlinked sources."""
    rule = provenance.source_notices
    prefix = f"crates/{package}-{CRATES[package]['version']}/"
    complete, ranges = set(), {}
    pending = {}
    if package == RING:
        credits = provenance.source_credits(revision)
        if credits:
            source = credits[f"{package} v{CRATES[package]['version']}"]
            require(source['archiveSha256'] == CRATES[package]['checksum'], 'Wrong archive for ring credits')
            pending = source['files'].copy()
    for path, data in files.items():
        relative = PurePosixPath(path)
        if rule.audit.notice_path(relative):
            complete.add(path)
        elif relative.suffix.lower() in rule.SOURCE_SUFFIXES:
            rule.note_source(ranges, path, data, pending.pop(path, None))
    require(not pending, 'Unmatched source credits for ' + package)
    require(complete == NATIVE_NOTICES[package] and ranges == record['sourceAttributions'],
            'Changed notice or source range selection for ' + package)
    complete.add('build.rs' if package == RING else 'sqlite3/sqlite3.h')
    originals = {prefix + name: files[name] for name in complete}
    if package == RING:
        originals.update(fiat_authors(revision, notices))
    excerpts = {}
    for path, row in ranges.items():
        excerpts.update(rule.excerpt_members(row, files[path]))
    expected = originals | excerpts
    require(sorted(record['notices']) == sorted(expected)
            and all(notices.get(k) == v for k, v in expected.items()), 'Incomplete package notices for ' + package)
    return dict(wholeFiles={name: sha(raw) for name, raw in originals.items()}, excerptFiles=len(excerpts),
                attributedFiles=len(ranges), sourceRanges=sum(len(v['ranges']) for v in ranges.values()))


def metadata(package, files, record, spdx):
    declared = [tomllib.loads(files[path].decode())['package'] for path in ('Cargo.toml', 'Cargo.toml.orig')]
    version = CRATES[package]['version']
    row, = [r for r in spdx['packages'] if r['name'] == package and r['versionInfo'] == version]
    require(all((d['name'], d['version'], d['license'], d['repository']) ==
                (package, version, record['licenseDeclared'], declared[0]['repository']) for d in declared)
            and row['licenseDeclared'] == record['licenseDeclared']
            and record['licenseConcluded'] == row['licenseConcluded'] == 'NOASSERTION',
            'Changed Cargo or SPDX declarations for ' + package)
    vcs = json.loads(files['.cargo_vcs_info.json'])
    require(re.fullmatch('[a-f0-9]{40}', vcs['git']['sha1']), 'Invalid crate VCS metadata')
    require(record['archiveSha256'] == CRATES[package]['checksum'], 'Review changed archive ' + package)
    return dict(crateSha256=record['archiveSha256'], repository=declared[0]['repository'],
                declaredLicense=row['licenseDeclared'], concludedLicense=row['licenseConcluded'],
                crateVcsInfo=vcs, vcsInfoSha256=sha(files['.cargo_vcs_info.json']))


def source_lines(name, raw):
    text = raw.decode('ascii')
    require(text.count('.cfi_startproc') == text.count('.cfi_endproc') == 1
            and f'.type {name}, @function\n.hidden {name}\n.global {name}\n{name}:\n#endif' in text
            and f'.size {name}, .-{name}' in text, 'Unexpected ELF source boundaries ' + name)
    body = text.split('.cfi_startproc')[1].split('.cfi_endproc')[0]
    lines = [line.strip() for line in body.splitlines() if line.strip() and not line.startswith('.cfi_')]
    require(lines[:2] == ['_CET_ENDBR', 'push rbp'] and lines[-2:] == ['pop rbp', 'ret'],
            'Unexpected function body ' + name)
    return lines


def canonical(line):
    """Only normalize the syntax differences observed in the two pinned originals."""
    terms = line.split(maxsplit=1)
    if len(terms) == 1:
        return 'endbr64' if line == '_CET_ENDBR' else line
    op, operands = terms
    operands = operands.replace('QWORD PTR ', '').replace(' ', '').replace('+0x0]', ']')
    if op == 'lea':
        operands = operands.replace('*1]', ']')
    if op == 'mov' and operands in ('rdx,-0x2', 'r12,-0x3'):
        register, number = operands.split(',')
        operands = register + ',' + hex(int(number, 16) % (1 << 64))
    return ('setb' if op == 'setc' else op) + ' ' + operands


def match(code, original, disassembly):
    """Require a single contiguous sequence covering all selected bytes in order."""
    decoded = []
    position = 0
    for line in disassembly.splitlines():
        if '\t' not in line:
            continue
        address, raw, instruction = line.split('\t')
        data = bytes.fromhex(raw)
        require(address.strip() == f'{position:x}:' and data and code[position:position + len(data)] == data,
                'Disassembly gap or altered bytes')
        position += len(data)
        decoded.append(canonical(instruction.strip()))
    require(position == len(code) and decoded == [canonical(line) for line in original],
            'Incomplete or different Fiat instructions')
    return len(decoded)


def disassemble(code):
    # GNU objdump reads a private byte range. The worker itself is never executed.
    fd = os.memfd_create('fiat-text')
    try:
        require(os.write(fd, code) == len(code), 'Incomplete function image')
        return subprocess.check_output([OBJDUMP, '-D', '-b', 'binary', '-m', 'i386:x86-64', '-M', 'intel',
                                        '--insn-width=15', f'/proc/self/fd/{fd}'], pass_fds=(fd,), text=True,
                                       env={'LC_ALL': 'C', 'DEBUGINFOD_URLS': ''}, timeout=15)
    finally:
        os.close(fd)


def function(text, base, name, raw, member, hosted):
    prefix = ENTRIES[name]
    require(text.count(prefix) == 1, 'Expected one Fiat function entry ' + name)
    start = text.index(prefix)
    size = member['textBytes']
    require(member['extracted'] is True and member['textSections'] == 1 and len(prefix) <= size <= 4096
            and start + size <= len(text) and member['source']['sha256'] == sha(raw), 'Wrong linked Fiat source')
    require(hosted['sha256'] == member['objectSha256'] and hosted['source'] == member['source']
            and hosted['text'] == dict(textBytes=size, textSections=1, identicalBytes=size),
            'Expected one relocation-free Fiat text section')
    code = text[start:start + size]
    count = match(code, source_lines(name, raw), disassemble(code))
    return dict(source=member['source'], objectSha256=member['objectSha256'], offsetInText=start,
                virtualAddress=base + start, instructions=count, textBytes=size, textSha256=sha(code))


def fiat(files, members, worker, hosted):
    base, text = linked_objects.unique(((vma, data) for _, section, vma, data, _ in
                                        linked_objects.elf_sections(worker, 3) if section == '.text'), 'worker text')
    paths = {f'third_party/fiat/asm/{name}.S': name for name in ENTRIES}
    selected = {k: m for k, m in members.items() if m['source']['path'].startswith('third_party/fiat/')}
    require(len(selected) == 2 and {m['source']['path'] for m in selected.values()} == paths.keys(),
            'Unexpected Fiat compilation units')
    functions = {}
    for key, item in selected.items():
        path = item['source']['path']
        name = paths[path]
        require(item['attributionPaths'] == [f"crates/ring-{CRATES[RING]['version']}/{FIAT}"]
                and f'#define {name} ring_core_0_17_14__{name}'.encode()
                in files['pregenerated/ring_core_generated/prefix_symbols_asm.h'].splitlines()
                and ('// ' + path).encode() in files['crypto/curve25519/internal.h'].splitlines()
                and name.encode() + b'(out, x' in files['third_party/fiat/curve25519_64_adx.h'],
                'Fiat attribution or symbol references differ ' + name)
        functions[name] = function(text, base, name, files[path], item, hosted[key])
    first, second = sorted(functions.values(), key=lambda row: row['offsetInText'])
    require(first['offsetInText'] + first['textBytes'] <= second['offsetInText'], 'Overlapping Fiat functions')
    return dict(functions=functions, licenseSha256=sha(files[FIAT]),
                licenseMentionsAuthorsFile=b'AUTHORS file' in files[FIAT],
                authorFilesInCrate=sorted(p for p in files if PurePosixPath(p).name.upper().startswith('AUTHORS')),
                fiatFiles={p: sha(data) for p, data in files.items() if p.startswith('third_party/fiat/')})


def verify(archives, revision, link_archive, link_sha256):
    receipt = provenance.verify(archives, revision, link_archive, link_sha256)
    capture = portable.members(provenance.authenticated(link_archive, link_sha256, 1 << 20))
    hosted = json.loads(capture['link/linked-objects.json'])['packages'][RING]['libraries'][CORE]['members']
    crates, kit = provenance.source_archives(archives, revision, capture['SHA256SUMS'], CRATES)
    tar, _, _ = portable.inputs(archives, revision)
    payload = portable.unpack_portable(tar)
    require(kit == receipt['sourceKit'] and sha(tar) == receipt['archiveSha256']
            and sha(payload[WORKER]) == receipt['workerSha256']
            and sha(payload[portable.NOTICE]) == receipt['noticesSha256'], 'Different linked package')
    notices = portable.members(payload[portable.NOTICE])
    manifest = json.loads(notices['manifest.json'])
    spdx = json.loads(notices['portable.spdx.json'])
    packages = {}
    for name, raw in crates.items():
        version = CRATES[name]['version']
        record = manifest['packages'][f'{name} v{version}']
        files = provenance.unpack(raw, f'{name}-{version}')
        packages[name] = dict(metadata(name, files, record, spdx),
                              notices=notice_set(name, files, record, notices, revision))
        if name == RING:
            members = receipt['packages'][name]['libraries'][CORE]['members']
            packages[name]['fiat'] = fiat(files, members, payload[WORKER], hosted)
    return dict(revision=revision, target=receipt['target'], linkArchiveSha256=link_sha256, sourceKit=kit,
                workerSha256=receipt['workerSha256'], noticesSha256=receipt['noticesSha256'],
                portableSha256=sha(tar), objdumpSha256=sha(OBJDUMP.read_bytes()), packages=packages)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', choices=portable.PINS['OUTPUTS'], required=True)
    parser.add_argument('--link-archive', type=Path, required=True)
    parser.add_argument('--link-sha256', required=True)
    parser.add_argument('archives', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.archives, args.revision, args.link_archive, args.link_sha256), indent=2, sort_keys=True))
