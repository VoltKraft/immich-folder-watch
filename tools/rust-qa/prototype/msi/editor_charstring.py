"""Trace the read-fonts CharString evaluator and operand stack to FreeType."""
from collections import Counter
import io
import re
import struct
import tarfile

from editor_rights import INPUTS, READ_FONTS_KIT
from editor_terms import GUI, NOTICES_DIR, ROOT
from license_review import checked, digest, encode, require

REVISION = '80a507a6b8e3d2906ad2c8ba69329bd2fb2a85ef'
CREDITS = {
    'psintrp.c': '58c55d882921abe62e8dbbf185f300b4ad7f274f28d66208c00badc48da30fc5',
    'pshints.c': 'f10b7c4ad6fec38f82a3783ed381232dfc323f89f3bb0e85eb2e05d2fc2698b1',
    'psft.c': 'e4026258a1fbcd2ab8b6d8f34d7f70e462b6dc732329f5827ee668aa464edc5e',
    'psobjs.c': '58951263af9bda5542c4305d06fc1bbf3614838f2a44b4f008e680cb01020dc5',
    'cffgload.c': 'b0c42461ae8b5597138b651122b29043394d75cca6b284272bef7340cbec3c8d',
}
# Reviewed against the instruction boundaries of the two installed executables.
CALLS = {
    'x64': '4c951dc0cd6469933504faf8c21d948ea448ab7178162c1aff38aff8aa744773',
    'arm64': '40a3cd412dc08fedfbb0c9f3cf19f660947dc9dcbec3ba64f3dd330651529d22',
}
KIT = 'read-fonts-0.41.0'
PATH = KIT + '/src/ps/cs.rs'


def sources(path, folder):
    with tarfile.open(fileobj=io.BytesIO(checked(path, INPUTS['read-fonts.crate'])), mode='r:gz') as package:
        rust = package.extractfile(PATH).read()
        stack = package.extractfile(KIT + '/' + STACK).read()
    require(rust == (ROOT / GUI / PATH).read_bytes(), 'Different CharString evaluator')
    references = {}
    pattern = r'freetype/-/blob/(\w+)/src/(?:cff|psaux)/(\w+\.c)#L(\d+)'
    donors = {name: checked(folder / name, value).decode() for name, value in CREDITS.items()}
    for line, text in enumerate(rust.decode().splitlines(), 1):
        for revision, name, loc in re.findall(pattern, text):
            require(revision == REVISION and 0 < int(loc) <= len(donors[name].splitlines()),
                    'Different FreeType interpreter reference')
            references.setdefault(name, []).append([line, int(loc)])
    require(references.keys() == donors.keys() and sum(map(len, references.values())) == 33,
            'Incomplete CharString references')
    donors.update({name: checked(folder / name, sha).decode() for name, sha in STACK_INPUTS.items()})
    record = stack_inputs(stack, (ROOT / GUI / KIT / STACK).read_bytes(), donors)
    return dict(revision=REVISION, files=CREDITS, sourceSha256=digest(rust), references=references,
                stackProjection=record, stackInputs=STACK_INPUTS, parserRevision=PARSER_REVISION), donors


def credit(name, source, notice):
    header = re.sub(r'^ \* ?', '', source.split('*/')[0], flags=re.M)
    line = re.search(r'Copyright .*?(?:Incorporated\.|Lemberg\.)', header, re.S)
    require(line and any(' '.join(line.group().split()) in s and '`' + name + '`' in s
                         for s in notice.splitlines()), 'Missing CharString copyright')
    if 'Adobe Systems Incorporated' in header:
        grant = header.split('This software,', 1)
        require(len(grant) == 2 and 'patent litigation' in grant[1] and 'shall terminate' in grant[1]
                and ('This software,' + grant[1]).strip() in notice, 'Different Adobe terms')
    else:
        require('FreeType project' in header and 'LICENSE.TXT' in header, 'Missing FreeType reference')


def grants(notices, manifest, donors, prior, projection):
    entry = manifest['packages']['read-fonts v0.41.0']
    require([t for t in entry['compilerTree']['transformations'] if t['path'] == STACK] == [projection]
            and entry['archiveSha256'] == INPUTS['read-fonts.crate']
            and entry['sourceProjection']['archiveSha256'] == READ_FONTS_KIT
            and all(t['path'] != 'src/ps/cs.rs' for t in entry['compilerTree']['transformations']),
            'Different projected CharString source')
    samples = notices.read(NOTICES_DIR + 'samples-8.md')
    require(digest(samples) == prior['samples-8.md'] and digest(notices.read('crates/' + KIT + '/LICENSE-MIT'))
            == INPUTS['updated-LICENSE-MIT'], 'Different read-fonts terms')
    for name, content in donors.items():
        credit(name, content, samples.decode())


def calls(code, arch, start, end):
    """Direct relative CALL or BL candidates, restricted below to exact named evaluator targets."""
    if arch == 'x64':
        for m in re.finditer(rb'\xe8', code[start:end - 4]):
            pos = start + m.start()
            yield pos, pos + 5 + struct.unpack_from('<i', code, pos + 1)[0]
    else:
        for pos in range(start, end - 3, 4):
            op, = struct.unpack_from('<I', code, pos)
            if op >> 26 == 0x25:
                yield pos, pos + (((op & 0x3ffffff) ^ 0x2000000) - 0x2000000) * 4


def trace(code, arch, offset, symbols):
    groups = {}
    pattern = r'evaluate_impl|evaluate_operator|handle_[a-z_]+|emit_line|ensure_open|emit_curvesKj[36]'
    for key, pos in symbols:
        if '_10read_fonts2ps2cs' in key and '9Evaluator' in key:
            name = re.search(pattern, key)
            require(name and pos not in groups, 'Unknown or aliased evaluator symbol')
            groups[pos] = name.group()
    require(len(groups) == 88, 'Different evaluator count')
    addresses = sorted({pos for _, pos in symbols})
    limits = dict(zip(addresses[:-1], addresses[1:], strict=True))
    traces, counts = [], Counter()
    for pos, name in sorted(groups.items()):
        if name not in ('evaluate_impl', 'evaluate_operator'):
            continue
        targets = [(site + offset, dest + offset, groups[dest])
                   for site, dest in calls(code, arch, pos, limits[pos]) if dest in groups]
        counts[name] += 1
        found = {row[2] for row in targets}
        if name == 'evaluate_impl':
            require(found == {'evaluate_operator'} and len(targets) == 1, 'Missing CharString dispatch')
        else:
            require(found - {'ensure_open'} == {'emit_curvesKj3', 'emit_curvesKj6', 'emit_line', 'evaluate_impl',
                                                'handle_flex', 'handle_mm_blend', 'handle_seac'},
                    'Different CharString operator calls')
        traces.append([pos + offset, name, targets])
    require(counts == {'evaluate_impl': 12, 'evaluate_operator': 12}, 'Different CharString instantiations')
    require(digest(encode(traces)) == CALLS[arch], 'Different reviewed CharString branches')
    return dict(methods=len(groups), calls=sum(len(row[2]) for row in traces),
                traceSha256=digest(encode(traces)), traces=traces)


STACK = 'src/ps/cff/stack.rs'
PARSER_REVISION = '57617782464411201ce7bbc93b086c1b4d7d84a5'
STACK_INPUTS = {
    'psstack.c': '2fe67d2f9c0ce1398fa17d536d7129a328118a770b7e7a64ad1f4edd63d4526a',
    'cffparse.c': '92de8d327cdacbc509010ba88e9b1ddeaa8f3ec421d564612d957d15519e9b2c',
}
# LLVM 19 comparison from the named symbol up to the next distinct text address.
STACK_CODE = {
    'x64': {'3div': '535072276bed9a941467926700babfe9aeac8c2c8eed5a7bc04bbbbac936973a',
            '22apply_delta_prefix_sum': 'd3a7e7d5e9eacad5002ae7e99dab9be76d63cc20a4a4e3c61e08e9e6ad5ccf89'},
    'arm64': {'3div': '6fb9e5d34ee361d803577b99e4b0b77bfac2c4ad07e827f7c841745062470a41',
              '22apply_delta_prefix_sum': '4546d7b32f338009337b0d91b59393824b5ba2ff2bd3bc980fac1c7e6700ed58'},
}


def stack_inputs(original, filtered, donors):
    lines = filtered.decode().splitlines()
    before = original.decode().splitlines()
    changed = [i for i, pair in enumerate(zip(before, lines, strict=True), 1) if pair[0] != pair[1]]
    require(changed == [8, 9, 240, 241] and all(not lines[i-1] or lines[i-1].lstrip().startswith('///')
                                                for i in changed), 'Unreviewed source change')
    pattern = r'freetype/-/blob/(\w+)/src/(?:cff|psaux)/(\w+\.c)#L(\d+)'
    refs = [(i, rev, k, int(n)) for i, line in enumerate(lines, 1) for rev, k, n in re.findall(pattern, line)]
    require(refs == [(137, REVISION, 'psstack.c', 143), (143, REVISION, 'psstack.c', 145),
                     (156, REVISION, 'psstack.c', 193), (244, PARSER_REVISION, 'cffparse.c', 1431),
                     (350, REVISION, 'psintrp.c', 1594)], 'Changed operand stack references')
    require(all(n <= len(donors[k].splitlines()) for _, _, k, n in refs), 'Missing stack reference')
    return dict(original_sha256=digest(original), filtered_sha256=digest(filtered), action='replace', path=STACK)


def stack_code(text, arch, base, symbols):
    positions = sorted({n for _, n in symbols})
    result = {}
    for suffix, expected in STACK_CODE[arch].items():
        start, = [n for key, n in symbols if '_10read_fonts2ps3cff5stack' in key and key.endswith('5Stack' + suffix)]
        end = positions[positions.index(start) + 1]
        require(digest(text[start:end]) == expected, 'Changed stack implementation ' + suffix)
        result[suffix] = dict(offset=base+start, bytes=end-start, sha256=expected)
    return result
