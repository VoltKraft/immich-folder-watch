"""Whole, non-relocated data sections in the pinned x64 UCRT comparison."""
from collections import defaultdict
from pathlib import PureWindowsPath
import struct

from inventory import require, sha
from linked_inputs import string, uint, ushort


def fixups(image):
    """Return all eight bytes of each x64 DIR64 loader fixup, ignoring ABSOLUTE padding."""
    pe = uint(image, 60)
    optional = pe+24
    require(ushort(image, pe+4) == 0x8664 and ushort(image, optional) == 0x20b
            and uint(image, optional+108) >= 6, 'Expected PE32+ base relocation directory')
    rva, size = struct.unpack_from('<II', image, optional+112+5*8)
    first = optional+ushort(image, pe+20)
    sections = range(first, first+40*ushort(image, pe+6), 40)
    header, = [h for h in sections if image[h:h+8] == b'.reloc\0\0']
    relative = rva-uint(image, header+12)
    pos = uint(image, header+20)+relative
    end = pos+size
    require(size and relative >= 0 and relative+size <= uint(image, header+16)
            and end <= len(image), 'Invalid PE base relocation directory')
    affected = set()
    while pos < end:
        page, length = struct.unpack_from('<II', image, pos)
        require(length >= 8 and length % 4 == 0 and pos+length <= end, 'Invalid PE relocation block')
        for value, in struct.iter_unpack('<H', image[pos+8:pos+length]):
            kind = value >> 12
            require(kind in (0, 10), 'Unexpected PE base relocation type')
            if kind:
                address = page+(value & 0xfff)
                affected.update(range(address, address+8))
        pos += length
    return affected


def data_sections(obj):
    """Group by unmodified bytes before filtering names, flags or relocation counts."""
    require(ushort(obj, 0) == 0x8664 and ushort(obj, 16) == 0, 'Expected plain x64 COFF')
    strings = uint(obj, 8)+18*uint(obj, 12)
    index = defaultdict(list)
    for i in range(ushort(obj, 2)):
        header = 20+40*i
        size, raw = struct.unpack_from('<II', obj, header+16)
        flags = uint(obj, header+36)
        if not raw or not size or flags & 0x20:
            continue
        require(raw+size <= len(obj), 'Truncated COFF data')
        name = obj[header:header+8].rstrip(b'\0').decode('ascii')
        if name.startswith('/'):
            name = string(obj, strings+int(name[1:]))
        index[obj[raw:raw+size]].append((i+1, name, flags, ushort(obj, header+32)))
    return index


class Comparison:
    def __init__(self, image, archive):
        self.image = image
        self.archive = archive
        self.fixups = fixups(image)
        self.cache = {}
        self.used = set()
        self.matches = defaultdict(list)

    def match(self, member, sections, header, name, offset, size, flags):
        rva = uint(sections, header+12)+offset
        raw = uint(sections, header+20)+offset
        require(raw+size <= len(self.image), 'Truncated PE data')
        data = self.image[raw:raw+size]
        if not any(data) or not self.fixups.isdisjoint(range(rva, rva+size)):
            return False
        if member not in self.cache:
            self.cache[member] = data_sections(self.archive[member])
        choices = self.cache[member].get(data, ())
        if len(choices) != 1:
            return False
        index, label, characteristics, count = choices[0]
        # The pinned DBI records have exactly one additional bit set.
        if (count or name != label or not characteristics & 0x40
                or characteristics & 0x2000 or flags != (characteristics | 0x2000)):
            return False
        require((member, index) not in self.used, 'UCRT data section attributed twice')
        self.used.add((member, index))
        self.matches[name].append(dict(member=PureWindowsPath(member).name, section=index,
                                       offset=offset, size=size, sha256=sha(data)))
        return True
