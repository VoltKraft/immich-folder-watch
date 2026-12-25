"""Offline Windows binding comparison. Only reads the two original source ZIPs and windows-sys."""
import argparse
import ctypes as c
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import tarfile
from zipfile import ZipFile

PINS = {
    'cli-originals.zip': '0c4e37054eccc5e752fe4e984018d60950c9ad0dff1ff8c0e4c3d3a90321af30',
    'texts-originals.zip': '4177110fafde8b6c805b6243bb638d585350322a43b0a62e25642768fedaa162',
    'windows-sys-0.61.2.crate': 'ae137229bcbd6cdf0f7b80a31df61766145077ddf49416a728b02cb3921ff3fc'}
BURN = 'src/wix/WixToolset.Core.Burn/Bundles/BurnCommon.cs'
PACKAGE = 'src/wix/WixToolset.Core/Compiler_Package.cs'
SOURCES = {BURN: 'ecc3b2d6c76c035e7135b6e06c6b56be1b078cae6ac09e1ea85ef34b32aed499',
           PACKAGE: '4862f6c196d01fcb0ee244a32d9be8b37f9f094ce07bd94d7b54ec69c6d81796'}
MIT = 'c2cfccb812fe482101a8f04597dfc5a9991a6b2748266c47ac91b6a5aae15383'


def checked(raw, expected):
    if sha256(raw).hexdigest() != expected:
        raise ValueError('Different input for ' + expected)
    return raw


def modules(raw):
    base = 'windows-sys-0.61.2/'
    with tarfile.open(fileobj=BytesIO(raw), mode='r:gz') as archive:
        checked(archive.extractfile(base + 'license-mit').read(), MIT)
        return {k: archive.extractfile(base + 'src/Windows/Win32/' + k + '/mod.rs').read().decode()
                for k in ('System/SystemServices', 'System/Diagnostics/Debug',
                          'System/SystemInformation', 'Storage/FileSystem')}


def layout(text):
    # Fixed-width integers, Rust repr(C) structs/unions and their declared packing.
    types = {'u8': c.c_uint8, 'u16': c.c_uint16, 'u32': c.c_uint32, 'u64': c.c_uint64, 'i32': c.c_int32}
    for name, kind in re.findall(r'^pub type (IMAGE_\w+) = ([ui]\d+);$', text, re.M):
        if kind in types:
            types[name] = types[kind]
    for name in ('DOS_HEADER', 'FILE_HEADER', 'DATA_DIRECTORY', 'SECTION_HEADER_0', 'SECTION_HEADER',
                 'OPTIONAL_HEADER32', 'OPTIONAL_HEADER64', 'NT_HEADERS32', 'NT_HEADERS64'):
        tag = 'IMAGE_' + name
        pat = (r'#\[repr\(C(?:, packed\((\d+)\))?\)\]\n(?:#\[[^\n]+\]\n)*'
               r'pub (struct|union) ' + tag + r' \{\n([^}]+)\}')
        (packing, kind, body), = re.findall(pat, text)
        fields = []
        for line in body.splitlines():
            field, typ = re.fullmatch(r'    pub (\w+): (.+),', line).groups()
            base, count = typ.strip('[]').split('; ') if typ.startswith('[') else (typ, None)
            elem = types[base.split('::')[-1]]
            fields.append((field, elem * int(count) if count else elem))
        attrs = {'_fields_': fields}
        if packing:
            attrs['_pack_'] = int(packing)
        types[tag] = type(tag, (c.Structure if kind == 'struct' else c.Union,), attrs)
    d, f, s = (types['IMAGE_' + v] for v in ('DOS_HEADER', 'FILE_HEADER', 'SECTION_HEADER'))
    step = c.sizeof(types['IMAGE_DATA_DIRECTORY'])
    values = dict(DOS_HEADER_SIZE=c.sizeof(d), DOS_HEADER_OFFSET_MAGIC=d.e_magic.offset,
                  DOS_HEADER_OFFSET_NTHEADER=d.e_lfanew.offset, SECTION_HEADER_SIZE=c.sizeof(s),
                  SECTION_HEADER_OFFSET_NAME=s.Name.offset, DATA_DIRECTORY_SIZE=step,
                  SECTION_HEADER_OFFSET_VIRTUALSIZE=s.Misc.offset + types['IMAGE_SECTION_HEADER_0'].VirtualSize.offset,
                  SECTION_HEADER_OFFSET_SIZEOFRAWDATA=s.SizeOfRawData.offset,
                  SECTION_HEADER_OFFSET_POINTERTORAWDATA=s.PointerToRawData.offset)
    both = []
    for width in ('32', '64'):
        nt, opt = types['IMAGE_NT_HEADERS' + width], types['IMAGE_OPTIONAL_HEADER' + width]
        off = nt.FileHeader.offset
        security, = re.findall(r'pub const IMAGE_DIRECTORY_ENTRY_SECURITY: \w+ = (\d+)u16;', text)
        both.append(dict(NT_HEADER_SIZE=nt.OptionalHeader.offset, NT_HEADER_OFFSET_SIGNATURE=nt.Signature.offset,
                         NT_HEADER_OFFSET_MACHINE=off + f.Machine.offset,
                         NT_HEADER_OFFSET_NUMBEROFSECTIONS=off + f.NumberOfSections.offset,
                         NT_HEADER_OFFSET_SIZEOFOPTIONALHEADER=off + f.SizeOfOptionalHeader.offset,
                         OPTIONAL_OFFSET_CHECKSUM=opt.CheckSum.offset,
                         OPTIONAL_NEGATIVE_OFFSET_CERTIFICATETABLE=c.sizeof(opt) - opt.DataDirectory.offset - step * int(security)))
    if both[0] != both[1]:
        raise ValueError('Different PE32 and PE32+ layouts at selected offsets')
    return {'IMAGE_' + key: value for key, value in (values | both[0]).items()}


def report(directory, crate):
    inputs = {k: checked((directory / k if k.endswith('.zip') else crate).read_bytes(), digest)
              for k, digest in PINS.items()}
    for key in ('cli-originals.zip', 'texts-originals.zip'):
        with ZipFile(BytesIO(inputs[key])) as z:
            burn, package = [checked(z.read(k), v).decode().splitlines() for k, v in SOURCES.items()]
    return compare(burn, package, modules(inputs['windows-sys-0.61.2.crate']))


def compare(burn, package, mods):
    offsets = layout('\n'.join(mods.values()))
    refs = {}
    for module, raw in mods.items():
        for i, line in enumerate(raw.splitlines(), 1):
            m = re.fullmatch(r'pub const (IMAGE_\w+|FILE_ALL_ACCESS|SPECIFIC_RIGHTS_ALL): \w+ = (\d+)u(?:16|32);', line)
            if m:
                if m[1] in refs:
                    raise ValueError('Ambiguous binding ' + m[1])
                refs[m[1]] = dict(module=module, line=i, value=int(m[2]))
    values, lines = {}, {}
    for i, line in enumerate(burn[29:85], 30):
        m = re.match(r'\s*(?:public|protected) const (?:uint|ushort|ulong) (IMAGE_\w+) = ([^;]+);', line)
        if m:
            lines[m[1]] = i
            if i not in (43, 44):
                values[m[1]] = int(m[2], 0)
    # Evaluate only the known two expressions from the exact WiX file.
    values['IMAGE_OPTIONAL_OFFSET_CHECKSUM'] = 4 * 16
    values['IMAGE_OPTIONAL_NEGATIVE_OFFSET_CERTIFICATETABLE'] = values['IMAGE_DATA_DIRECTORY_SIZE'] * (
        values['IMAGE_NUMBEROF_DIRECTORY_ENTRIES'] - values['IMAGE_DIRECTORY_ENTRY_SECURITY'])
    direct, derived, absent = {}, {}, {}
    for k, v in values.items():
        if k in refs:
            direct[k] = dict(wixLine=lines[k], **refs[k])
            expected = refs[k]['value']
        elif k in offsets:
            derived[k] = dict(wixLine=lines[k], value=offsets[k])
            expected = offsets[k]
        elif k == 'IMAGE_SECTION_WIXBURN_NAME':
            expected = int.from_bytes(b'.wixburn', 'little')
        else:
            absent[k] = dict(wixLine=lines[k], value=v)
            continue
        if v != expected:
            raise ValueError('Different value for ' + k)
    if (len(values), len(direct), len(derived), len(absent)) != (47, 25, 16, 5):
        raise ValueError('Unexpected selection')
    masks = check_masks(package, refs)
    return dict(inputs=PINS, sources=SOURCES, mitSha256=MIT, sameName=direct, layout=derived,
                wixSection=values['IMAGE_SECTION_WIXBURN_NAME'], unavailableInComparedModules=absent,
                masks=masks, distributionApproved=False, buildPerformed=False)


def check_masks(package, refs):
    masks = {}
    for number, name in [(1117, 'FILE_ALL_ACCESS'), (1121, 'SPECIFIC_RIGHTS_ALL')]:
        line, code = package[number - 1:number + 1]
        comment = int(re.search(name + r' for value (0x[0-9A-F]+)', line)[1], 16)
        bits = [int(i) for i in re.findall(r'bits\[(\d+)\]', code)]
        if (len(bits) != len(set(bits)) or not code.endswith('= true;')
                or sum(1 << i for i in bits) != comment or comment != refs[name]['value']):
            raise ValueError('Different bit selection ' + name)
        masks[name] = dict(wixLine=number, bits=bits, **refs[name])
    return masks


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('crate', type=Path)
    print(json.dumps(report(**vars(parser.parse_args())), sort_keys=True, indent=2))
