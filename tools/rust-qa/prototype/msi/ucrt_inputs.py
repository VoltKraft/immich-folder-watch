"""Compare a pinned x64 UCRT library with WiX Util 6.0.2 and count outstanding data contributions."""
import argparse
from collections import Counter, defaultdict
import io
import json
from pathlib import Path, PureWindowsPath
import struct
import zipfile

import linked_inputs as linked
import ucrt_codeview as cv
import ucrt_data
from inventory import ACTION_IMAGES, build, require, sha


PDB = '838a7576af8a2330eefd3c3da8e0d1f9f19c7e360d29ac9eb834d75cc445ea2e'
DLL = '54febbd1f0a3875df16a4b88621cc0a10729b3c94b9a68639aab27d36fe39381'
UCRT = 'c3a20426b5142bfd0848468a3b95c47440759f0391ef2764e5020672811803cb'


def pinned(path, digest):
    data = path.read_bytes()
    require(sha(data) == digest, 'Unexpected SHA-256 for '+path.name)
    return data


def objects(archive, wanted):
    """Keep the PDB's full object paths for matching, including any archive long names."""
    require(archive.startswith(b'!<arch>\n'), 'Invalid COFF library')
    names = b''
    found = {}
    pos = 8
    while pos < len(archive):
        name = archive[pos:pos+16].strip()
        size = int(archive[pos+48:pos+58])
        require(archive[pos+58:pos+60] == b'`\n' and pos+60+size <= len(archive),
                'Invalid COFF member')
        start = pos+60
        pos = start+size+size%2
        if name == b'//':
            names = archive[start:start+size]
        elif name != b'/':
            if name.startswith(b'/'):
                member = linked.string(names, int(name[1:]))
            else:
                member = name.rstrip(b'/').decode('ascii')
            if member in wanted:
                require(member not in found, 'Duplicate COFF member')
                found[member] = archive[start:start+size]
    require(found.keys() == wanted.keys(), 'Missing UCRT member')
    return found


def text_sections(obj):
    require(linked.ushort(obj, 0) == 0x8664 and linked.ushort(obj, 16) == 0, 'Expected plain x64 COFF')
    for i in range(linked.ushort(obj, 2)):
        header = 20+40*i
        # IMAGE_SCN_CNT_CODE also covers long names stored as /offset in this archive.
        if not linked.uint(obj, header+36) & 0x20:
            continue
        size, raw, start = struct.unpack_from('<III', obj, header+16)
        count = linked.ushort(obj, header+32)
        require(raw+size <= len(obj) and start+10*count <= len(obj), 'Truncated COFF code or relocations')
        offsets = []
        for off, _, kind in struct.iter_unpack('<IIH', obj[start:start+10*count]):
            # AMD64 ADDR32NB, REL32, REL32_1 and REL32_4 all patch a four-byte field.
            require(kind in (3, 4, 5, 8) and off+4 <= size, 'Unexpected UCRT code relocation')
            offsets.append(off)
        offsets.sort()
        require(all(a+4 <= b for a, b in zip(offsets, offsets[1:])), 'Overlapping relocations')
        yield i+1, obj[raw:raw+size], offsets


def equivalent_sections(obj, sections, matches):
    """Require the original bytes and complete relocation records of every candidate."""
    if len(matches) < 2:
        return None
    copies = set()
    for index, data, _ in sections:
        if index in matches:
            header = 20+40*(index-1)
            start = linked.uint(obj, header+24)
            count = linked.ushort(obj, header+32)
            copies.add((data, obj[start:start+10*count]))
    if len(copies) != 1:
        return None
    (data, relocations), = copies
    return dict(codeSha256=sha(data), relocationTableSha256=sha(relocations),
                relocationCount=len(relocations)//10, comparedBytes=len(data)-4*(len(relocations)//10))


def compare_member(member, obj, contributions, counts, unresolved, module=None, resolved=None):
    functions = linked.coff_functions(obj)
    sections = list(text_sections(obj))
    used = set()
    debug = None
    for image, offset, names in contributions:
        counts.update(contributions=1, textBytes=len(image))
        matches = {}
        named = []
        for index, data, offsets in sections:
            if functions.get(index, set()) & names:
                named.append(dict(section=index, size=len(data)))
            if len(data) != len(image):
                continue
            candidate = bytearray(data)
            for off in offsets:
                candidate[off:off+4] = image[off:off+4]
            if candidate == image:
                matches[index] = len(data)-4*len(offsets)
        choices = list(matches)
        method = 'byBytes'
        evidence = {}
        if len(choices) > 1:
            choices = [s['section'] for s in named if s['section'] in matches]
            method = 'bySymbol'
        if len(choices) != 1 and module:
            if debug is None:
                debug = cv.read(module, obj)
            pdb, coff = debug
            if matches:
                candidates = cv.candidates(pdb, coff, offset, len(image), matches)
                evidence['codeViewSections'] = candidates
                if len(candidates) > 1:
                    same = equivalent_sections(obj, sections, matches)
                    if same:
                        evidence['equivalentCandidates'] = same
                    lines = cv.alias_lines(pdb, coff, offset, len(image), candidates)
                    if lines:
                        evidence['matchingLineBlocks'] = lines
                if len(candidates) == 1 and len(pdb.procedures[offset, len(image)]) == 1:
                    section, = candidates
                    require(not named or section in choices, 'Conflicting UCRT procedure identity')
                    choices = [section]
                    method = 'byCodeView'
                    resolved.append(dict(member=PureWindowsPath(member).name, textOffset=offset,
                                         candidates=sorted(matches), **evidence))
            elif len(named) == 1 and named[0]['size'] != len(image):
                section, size = named[0]['section'], named[0]['size']
                require(pdb.procedures[offset, len(image)] & coff.procedures[section, size],
                        'Different CodeView procedures for size discrepancy')
                evidence['lineFiles'] = dict(pdb=pdb.location(offset, len(image)),
                                             coff=coff.location(section, size))
        if len(choices) != 1:
            reason = 'ambiguous' if matches else 'missing'
            counts[reason] += 1
            unresolved.append(dict(member=PureWindowsPath(member).name, textOffset=offset,
                                   size=len(image), reason=reason, candidates=sorted(matches),
                                   functions=sorted(names), sameSymbolSections=named, **evidence))
            continue
        selected, = choices
        require(selected not in used, 'UCRT section attributed twice')
        used.add(selected)
        counts[method] += 1
        counts.update(matchedBytes=len(image), comparedBytes=matches[selected])


def outstanding_data(streams, modules, comparison=None):
    """Only subtract complete byte matches. A PE virtual tail never has file bytes."""
    dbi = streams[3]
    debug = 64 + sum(linked.uint(dbi, i) for i in (24, 28, 32, 36, 40, 52))
    sections = streams[linked.ushort(dbi, debug+10)]
    table = 64 + linked.uint(dbi, 24)
    require(linked.uint(dbi, table) == 0xf12eba2d, 'Unexpected PDB contribution format')
    rows = struct.iter_unpack('<H2xIIIH2xII', dbi[table+4:table+linked.uint(dbi, 28)])
    result = defaultdict(lambda: defaultdict(Counter))
    for section, offset, size, flags, module, _, _ in rows:
        lib = PureWindowsPath(modules[module][1]).name.lower()
        if lib not in ('dutil.lib', 'wcautil.lib', 'libucrt.lib') or section == 1:
            continue
        header = (section-1)*40
        name = sections[header:header+8].rstrip(b'\0').decode('ascii')
        require(name in ('.rdata', '.data', '.fptable') and offset+size <= linked.uint(sections, header+8),
                'Unexpected data contribution')
        backed = min(size, max(0, linked.uint(sections, header+16)-offset))
        if comparison and lib == 'libucrt.lib' and backed == size:
            if comparison.match(modules[module][0], sections, header, name, offset, size, flags):
                continue
        result[lib][name].update(contributions=1, size=size, fileBytes=backed, zeroFillBytes=size-backed)
    return result


def inspect(util, pdb, ucrt):
    with zipfile.ZipFile(io.BytesIO(pinned(util, build.UTIL))) as package:
        extension = package.read('wixext6/WixToolset.Util.wixext.dll')
    with zipfile.ZipFile(io.BytesIO(extension)) as embedded:
        image = embedded.read(ACTION_IMAGES['x64'])
    require(sha(image) == DLL, 'Unexpected WiX action image')
    streams = list(linked.pdb_streams(pinned(pdb, PDB)))
    modules, _, _, local = linked.modules_and_files(streams)
    total, code = linked.check_exports(image, streams, modules, 0x8664, local)
    members = {obj: code.get(obj, []) for obj, origin in modules
               if PureWindowsPath(origin).name.lower() == 'libucrt.lib'}
    archive = objects(pinned(ucrt, UCRT), members)
    counts = Counter(members=len(members))
    debug = cv.pdb_modules(streams, members)
    unresolved, resolved = [], []
    for member, contributions in members.items():
        if contributions:
            compare_member(member, archive[member], contributions, counts, unresolved, debug[member], resolved)
    require(counts['contributions'] > 0, 'Missing UCRT code')
    comparison = ucrt_data.Comparison(image, archive)
    remaining = outstanding_data(streams, modules, comparison)
    return dict(architecture='x64', licenseConcluded='NOASSERTION', relocationValuesVerified=False,
                sha256=dict(utilNuget=build.UTIL, actionDll=DLL, pdb=PDB, libucrt=UCRT),
                pdbContributions=total, ucrtText=counts, unresolvedText=unresolved, resolvedByCodeView=resolved,
                unverifiedData=remaining, ucrtDataMatches=comparison.matches)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('util', 'pdb', 'libucrt'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.util, args.pdb, args.libucrt), sort_keys=True))
