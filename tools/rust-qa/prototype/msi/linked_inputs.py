"""Reproduce the two WiX 6.0.2 action DLL observations in linked-inputs.md."""
import argparse
from collections import Counter, defaultdict
import io
import json
from pathlib import Path, PureWindowsPath
import re
import struct
import tarfile
import zipfile

from inventory import ACTION_IMAGES, ACTION_STREAMS, WIX_REVISION, build, require, sha, stream, wix_inputs

ARTIFACTS = '6171eb9e604f344aa7c4a6924e2d22eee49cc1217cc326b532eef29154f88cc1'
ACTIONS = {'WixCheckRebootRequired': 'CheckReboot.obj',
           'WixCloseApplications': 'CloseApps.obj', 'WixCloseApplicationsDeferred': 'CloseApps.obj'}


def uint(data, pos):
    return struct.unpack_from('<I', data, pos)[0]


def ushort(data, pos):
    return struct.unpack_from('<H', data, pos)[0]


def string(data, pos):
    return data[pos:data.index(0, pos)].decode('ascii')


def pdb_streams(pdb):
    # MSF 7.0. Only called for the two PDBs in the digest-pinned upstream ZIP.
    block, _, _, size, _, page = struct.unpack_from('<6I', pdb, 32)

    def read(length, index, pos):
        count = (length + block - 1) // block
        blocks = struct.unpack_from(f'<{count}I', index, pos)
        return b''.join(pdb[i*block:(i+1)*block] for i in blocks)[:length], pos + count*4

    directory, _ = read(size, pdb, page*block)
    count = uint(directory, 0)
    pos = 4 + 4*count
    for length in struct.unpack_from(f'<{count}I', directory, 4):
        data, pos = read(0 if length == 0xffffffff else length, directory, pos)
        yield data


def codeview_records(data, start, end):
    while start < end:
        length, kind = struct.unpack_from('<HH', data, start)
        following = start + 2 + length
        require(length >= 2 and following <= end, 'Invalid CodeView record size')
        yield kind, data[start:following]
        start = following


def public_functions(streams):
    symbols = streams[ushort(streams[3], 20)]
    names = defaultdict(set)
    for kind, record in codeview_records(symbols, 0, len(symbols)):
        if kind == 0x110e:  # S_PUB32
            flags, offset, section = struct.unpack_from('<IIH', record, 4)
            if section == 1 and flags & 2:  # CV_PUBSYMFLAGS_FUNCTION
                names[offset].add(string(record, 14))
    return names


def local_initializers(data, end):
    # The pinned MSVC objects use a decorated function name for these
    # file-local initializers. Limit the mapping to regutil.obj's globals.
    for kind, record in codeview_records(data, 4, end):
        if kind == 0x110f:  # S_LPROC32
            offset, section = struct.unpack_from('<IH', record, 32)
            match = re.fullmatch(r"`dynamic initializer for '(vpfnReg[A-Za-z0-9_]+)''", string(record, 39))
            if section == 1 and match:
                yield offset, uint(record, 16), '??__E' + match[1] + '@@YAXXZ'


def modules_and_files(streams):
    dbi = streams[3]
    names, = [s for s in streams if s.startswith(bytes.fromhex('feeffeef'))]
    modules, files, external = [], {}, {}
    local = defaultdict(set)
    offset = 64
    while offset < 64 + uint(dbi, 24):
        name = string(dbi, offset+64)
        obj = string(dbi, offset+65+len(name))
        modules.append((name, obj))
        index, symbols, c11, c13 = struct.unpack_from('<HIII', dbi, offset+34)
        offset = (offset+66+len(name)+len(obj)+3) & ~3
        if PureWindowsPath(name).name == 'regutil.obj':
            for off, length, symbol in local_initializers(streams[index], symbols):
                local[name, off, length].add(symbol)
        pos = symbols + c11
        while pos < symbols + c11 + c13:
            data = streams[index]
            kind, size = struct.unpack_from('<II', data, pos)
            end = pos+8+size
            if kind == 0xf4:  # CodeView DEBUG_S_FILECHKSMS
                cursor = pos+8
                while cursor < end:
                    path, length, algorithm = struct.unpack_from('<IBB', data, cursor)
                    filename = string(names, 12+path).replace('\\', '/').lower()
                    require((algorithm, length) in ((3, 32), (0, 0)), 'Unexpected checksum type')
                    digest = data[cursor+6:cursor+6+length].hex()
                    if '/wix/wix/src/' in filename or '/.nuget/packages/wixtoolset.' in filename:
                        require(files.setdefault(filename, digest) == digest, 'Conflicting WiX checksums')
                    elif digest:
                        external.setdefault(filename, set()).add(digest)
                    cursor = (cursor+6+length+3) & ~3
            pos = (end+3) & ~3
    # A relative path in a Microsoft module can denote different source versions.
    return modules, files, {PureWindowsPath(p).name: sorted(d) for p, d in external.items() if len(d) > 1}, local


def check_exports(image, streams, modules, machine, local):
    info, dbi = streams[1], streams[3]
    pe = uint(image, 60)
    start = pe+24+ushort(image, pe+20)
    debug = 64 + sum(uint(dbi, i) for i in (24, 28, 32, 36, 40, 52))
    sections = streams[ushort(dbi, debug+10)]
    require(ushort(image, pe+4) == ushort(dbi, 58) == machine and
            image.count(b'RSDS'+info[12:28]+info[8:12]) == 1 and
            image[start:start+40*ushort(image, pe+6)] == sections, 'PDB and action DLL differ')
    table = 64 + uint(dbi, 24)
    require(uint(dbi, table) == 0xf12eba2d, 'Unexpected section contribution format')
    contributions = list(struct.iter_unpack('<H2xIIIH2xII', dbi[table+4:table+uint(dbi, 28)]))

    def locate(rva):
        for i in range(0, len(sections), 40):
            base, size, raw = struct.unpack_from('<III', sections, i+12)
            if base <= rva < base+size:
                return i//40+1, rva-base, raw+rva-base
        raise ValueError('Unmapped RVA')

    exports = locate(uint(image, pe+24+112))[2]
    count, functions, names, ordinals = struct.unpack_from('<4I', image, exports+24)
    found = {}
    for i in range(count):
        name = string(image, locate(uint(image, locate(names)[2]+4*i))[2])
        if name in ACTIONS:
            index = ushort(image, locate(ordinals)[2]+2*i)
            section, address, _ = locate(uint(image, locate(functions)[2]+4*index))
            module, = [m for s, off, size, _, m, _, _ in contributions
                       if section == s and off <= address < off+size]
            found[name] = PureWindowsPath(modules[module][0]).name
    require(found == ACTIONS, 'Unexpected action entry points')
    require(sections[:6] == b'.text\0', 'Unexpected code section')
    public = public_functions(streams)
    code = {}
    for section, off, size, _, module, _, _ in contributions:
        if section == 1:
            raw = uint(sections, 20)+off
            member = modules[module][0]
            names = public[off] | local.get((member, off, size), set())
            code.setdefault(member, []).append((image[raw:raw+size], off, names))
    return len(contributions), code


def coff_functions(obj):
    # In the plain COFF objects of these libraries, section numbers start
    # at one. Skip auxiliary records and labels inside the function body.
    start, count = struct.unpack_from('<II', obj, 8)
    strings = start + 18*count
    names = defaultdict(set)
    index = 0
    while index < count:
        pos = start + 18*index
        offset, section, kind, storage, aux = struct.unpack_from('<IhHBB', obj, pos+8)
        if section > 0 and offset == 0 and kind == 0x20 and storage in (2, 3):
            if uint(obj, pos) == 0:
                name = string(obj, strings+uint(obj, pos+4))
            else:
                name = obj[pos:pos+8].partition(b'\0')[0].decode('ascii')
            names[section].add(name)
        index += 1 + aux
    require(index == count, 'Invalid COFF auxiliary record count')
    return names


def select_section(matches, names, functions, used, member):
    require(matches, 'Unmatched DLL code from '+PureWindowsPath(member).name)
    if len(matches) > 1:
        matches = [index for index in matches if functions.get(index, set()) & names]
    require(len(matches) == 1, 'Expected one matching COFF section in '+PureWindowsPath(member).name)
    section, = matches
    require(section not in used, 'COFF section attributed twice')
    used.add(section)
    return section


def compare_code(archive, code, machine):
    """Match .text in this pinned COFF library, excluding four bytes per relocation."""
    pos, coverage = 8, Counter()
    resolutions = []
    require(archive.startswith(b'!<arch>\n'), 'Invalid COFF library')
    while pos < len(archive):
        name = archive[pos:pos+16].strip()
        length = int(archive[pos+48:pos+58])
        obj = archive[pos+60:pos+60+length]
        pos += 60+length+length%2
        if name == b'//':
            names = obj
        elif name != b'/':
            member = string(names, int(name[1:]))
            if member not in code:
                continue
            require(ushort(obj, 0) == machine, 'Different COFF machine')
            functions = coff_functions(obj)
            used = set()
            for linked, offset, names_at_start in code.pop(member):
                matches = {}
                for i in range(ushort(obj, 2)):
                    header = 20+40*i
                    size, raw, start = struct.unpack_from('<III', obj, header+16)
                    if size != len(linked) or obj[header:header+5] != b'.text':
                        continue
                    data = bytearray(obj[raw:raw+size])
                    count = ushort(obj, header+32)
                    for off, _, kind in struct.iter_unpack('<IIH', obj[start:start+10*count]):
                        allowed = (3, 4, 5, 8, 11) if machine == 0x8664 else (3, 4, 6, 7, 10, 11)
                        require(kind in allowed and off+4 <= size, 'Unexpected code relocation')
                        data[off:off+4] = linked[off:off+4]
                    if data == linked:
                        matches[i+1] = size-4*count
                selected = select_section(matches, names_at_start, functions, used, member)
                if len(matches) > 1:
                    resolutions.append(dict(member=PureWindowsPath(member).name, textOffset=offset,
                                            candidates=sorted(matches), selected=selected,
                                            functions=sorted(functions[selected] & names_at_start)))
                coverage.update(contributions=1,
                                comparedBytes=matches[selected], textBytes=len(linked))
    require(not code and coverage['contributions'] > 0, 'Missing COFF members')
    return dict(coverage, resolvedBySymbol=len(resolutions), symbolMatches=resolutions)


def check_sources(artifacts, arch, image, modules, files, sources, terms, code):
    checked = {}
    for path, digest in files.items():
        if '/wix/wix/src/' in path:
            checked[path.split('/wix/wix/')[1]] = digest
    libraries = {}
    for package in ('DUtil', 'WcaUtil', 'Util.wixext'):
        name = 'WixToolset.'+package
        with zipfile.ZipFile(io.BytesIO(artifacts.read(name+'.6.0.2.nupkg'))) as nuget:
            require(WIX_REVISION.encode() in nuget.read(name+'.nuspec') and
                    nuget.read('OSMFEULA.txt') == terms, 'Different WiX revision or binary terms')
            if package == 'Util.wixext':
                with zipfile.ZipFile(io.BytesIO(nuget.read('wixext6/'+name+'.dll'))) as extension:
                    require(extension.read(ACTION_IMAGES[arch.lower()]) == image, 'Different release action DLL')
                continue
            lib = package.lower()
            archive = nuget.read(f'build/native/v14/{arch}/{lib}.lib')
            members = {obj: code.get(obj, []) for obj, origin in modules
                       if PureWindowsPath(origin).name.lower() == lib+'.lib'}
            coverage = compare_code(archive, members, ushort(image, uint(image, 60)+4))
            libraries[lib] = dict(sha256=sha(archive), **coverage)
            for path, digest in files.items():
                if f'/.nuget/packages/{name.lower()}/6.0.2/' in path:
                    header = path.split('/')[-1]
                    require(sha(nuget.read('build/native/include/'+header)) == digest, 'Header differs')
                    key = f'src/libs/{lib}/{name.lower()}/inc/{header}'
                    require(checked.setdefault(key, digest) == digest, 'Conflicting header copies')
    require(len(checked) == 130, 'Unexpected WiX source set')
    with tarfile.open(sources, 'r:gz') as tar:
        for member in tar:
            path = member.name.partition('/')[2].lower()
            if path in checked:
                data = tar.extractfile(member).read().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
                require(sha(data) == checked.pop(path), 'Different source '+path)
    require(not checked, 'Missing source files')
    return libraries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('util', 'sources', 'artifacts'):
        parser.add_argument(name, type=Path)
    for arch in ACTION_STREAMS:
        parser.add_argument('--'+arch, type=Path, help='Also compare this MSI stream')
    args = parser.parse_args()
    require(build.digest(args.artifacts) == ARTIFACTS, 'Unexpected WiX release ZIP')
    with zipfile.ZipFile(args.artifacts) as artifacts, zipfile.ZipFile(
            io.BytesIO(artifacts.read('wix-pdbs.1.0.0.zip'))) as symbols:
        for arch, machine in [('x64', 0x8664), ('ARM64', 0xaa64)]:
            target = arch.lower()
            image, material = wix_inputs(args.util, args.sources, target)
            msi = getattr(args, target)
            if msi:
                require(stream(msi, ACTION_STREAMS[target]) == image, 'Different MSI action DLL')
            pdb = symbols.read(arch+'/utilca.pdb')
            streams = list(pdb_streams(pdb))
            modules, files, conflicts, local = modules_and_files(streams)
            contributions, code = check_exports(image, streams, modules, machine, local)
            libraries = check_sources(artifacts, arch, image, modules, files, args.sources,
                                      material['wix/OSMFEULA.txt'], code)
            counts = Counter(PureWindowsPath(lib).name.lower() for _, lib in modules if lib.lower().endswith('.lib'))
            print(json.dumps(dict(architecture=target, dllSha256=sha(image), pdbSha256=sha(pdb),
                                  msiSha256=build.digest(msi) if msi else None, contributions=contributions,
                                  wixLibraries=libraries, libraryModules=counts,
                                  unresolvedChecksums=conflicts), sort_keys=True))


if __name__ == '__main__':
    main()
