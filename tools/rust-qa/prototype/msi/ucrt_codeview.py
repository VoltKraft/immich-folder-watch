"""Procedure and source records for the pinned x64 UCRT objects with unresolved matches."""
from collections import Counter, defaultdict
import struct

from inventory import require
from linked_inputs import codeview_records, string, uint, ushort


def subsections(data, start, end):
    while start < end:
        kind, size = struct.unpack_from('<II', data, start)
        begin = start+8
        require(begin+size <= end, 'Truncated C13 subsection')
        yield kind, begin, data[begin:begin+size]
        start = (begin+size+3) & ~3


def pdb_modules(streams, members):
    """Keep procedure symbols scoped to the PDB module owning each contribution."""
    dbi = streams[3]
    names, = [s[12:] for s in streams if s.startswith(bytes.fromhex('feeffeef'))]
    found = {}
    pos = 64
    while pos < 64+uint(dbi, 24):
        member = string(dbi, pos+64)
        library = string(dbi, pos+65+len(member))
        index, symbols, c11, c13 = struct.unpack_from('<HIII', dbi, pos+34)
        pos = (pos+66+len(member)+len(library)+3) & ~3
        if member in members:
            require(member not in found, 'Duplicate UCRT module')
            data = streams[index]
            found[member] = data[4:symbols], data[symbols+c11:symbols+c11+c13], names
    return found


def target(obj, relocations, pos):
    # The unlinked CodeView address is a section relative offset followed
    # by its section number. Both relocations must refer to the same symbol.
    index, kind = relocations[pos]
    require(kind == 11 and relocations.get(pos+4) == (index, 10), 'Unpaired SECREL and SECTION')
    require(index < uint(obj, 12), 'Invalid CodeView relocation symbol')
    sym = uint(obj, 8)+18*index
    section = ushort(obj, sym+12)
    require(0 < section <= ushort(obj, 2) and uint(obj, sym+8) == 0 and ushort(obj, sym+14) == 0x20,
            'Expected COFF function at section start')
    return section


class Evidence:
    def __init__(self):
        self.procedures = defaultdict(set)
        self.lines = defaultdict(list)
        self.compilers = []
        self.checksums = []
        self.names = []

    def records(self, data, base=0, resolve=None):
        for kind, record in codeview_records(data, 0, len(data)):
            if kind == 0x113c:  # S_COMPILE3
                self.compilers.append('.'.join(map(str, struct.unpack_from('<4H', record, 18))))
            if resolve and kind in (0x1146, 0x1147):  # S_LPROC32_ID, S_GPROC32_ID
                require(record[32:38] == bytes(6), 'Unexpected procedure addend')
                address = resolve(base+32), uint(record, 16)
                self.procedures[address].add((kind == 0x1147, string(record, 39)))
            if not resolve and kind in (0x110f, 0x1110) and ushort(record, 36) == 1:
                address = uint(record, 32), uint(record, 16)
                self.procedures[address].add((kind == 0x1110, string(record, 39)))
            base += len(record)

    def c13(self, data, start=0, resolve=None):
        for kind, pos, blob in subsections(data, start, len(data)):
            if kind == 0xf1 and resolve:  # DEBUG_S_SYMBOLS
                self.records(blob, pos, resolve)
            elif kind == 0xf2:  # DEBUG_S_LINES
                if resolve:
                    require(blob[:6] == bytes(6), 'Unexpected line table addend')
                    address = resolve(pos)
                elif ushort(blob, 4) == 1:
                    address = uint(blob, 0)
                else:
                    continue
                self.lines[address, uint(blob, 8)].append(blob)
            elif kind == 0xf3:
                self.names.append(blob)
            elif kind == 0xf4:
                self.checksums.append(blob)

    def location(self, address, size):
        # The one size mismatch in these inputs has a single file block.
        lines, = self.lines[address, size]
        return self.line_file(lines)

    def line_file(self, lines):
        index, count, length = struct.unpack_from('<III', lines, 12)
        require(ushort(lines, 6) == 0 and len(lines) == 12+length and length == 12+8*count and count > 0,
                'Expected one line table file')
        files, = self.checksums
        names, = self.names
        compiler, = self.compilers
        require(files[index+4:index+6] == bytes([32, 3]) and index+38 <= len(files),
                'Expected SHA-256 line file')
        return dict(backend=compiler, lineEntries=count, path=string(names, uint(files, index)),
                    sha256=files[index+6:index+38].hex())


def read(module, obj):
    symbols, c13, names = module
    pdb, coff = Evidence(), Evidence()
    pdb.names.append(names)
    pdb.records(symbols)
    pdb.c13(c13)
    for i in range(ushort(obj, 2)):
        header = 20+40*i
        if obj[header:header+8] != b'.debug$S':
            continue
        size, raw, start = struct.unpack_from('<III', obj, header+16)
        count = ushort(obj, header+32)
        rows = struct.iter_unpack('<IIH', obj[start:start+10*count])
        relocations = {pos: (index, kind) for pos, index, kind in rows}
        require(len(relocations) == count and uint(obj, raw) == 4 and raw+size <= len(obj),
                'Invalid COFF CodeView section')
        coff.c13(obj[raw:raw+size], 4, lambda pos: target(obj, relocations, pos))
    return pdb, coff


def candidates(pdb, coff, offset, size, matches):
    names = pdb.procedures[offset, size]
    return {section: sorted(name for _, name in common)
            for section in matches if (common := names & coff.procedures[section, size])}


def alias_lines(pdb, coff, offset, size, sections):
    """Compare all line blocks as a multiset. Their order cannot select a procedure."""
    procedures = pdb.procedures[offset, size]
    names = [coff.procedures[index, size] for index in sections]
    if (len(sections) != len(procedures) or any(len(group) != 1 for group in names)
            or set().union(*names) != procedures):
        return None
    linked = pdb.lines[offset, size]
    original = [coff.lines[index, size] for index in sections]
    if len(linked) != len(sections) or any(len(group) != 1 for group in original):
        return None
    # The first 16 bytes contain the address, flags, code length and local
    # file index. Address and length were checked when grouping the records.
    # Compare resolved paths and all line pairs independently of file hashes.
    def rows(source, blocks):
        return Counter((source.line_file(block)['path'], block[16:]) for block in blocks)

    local = [group[0] for group in original]
    if rows(pdb, linked) != rows(coff, local):
        return None
    return dict(blocks=len(linked), pdbFiles=sorted({pdb.line_file(b)['sha256'] for b in linked}),
                coffFiles=sorted({coff.line_file(b)['sha256'] for b in local}))
