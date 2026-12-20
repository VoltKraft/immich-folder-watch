"""Test whether two moxcms transfer tables or the pxfm archive survive the editor links."""
import argparse
import math
from pathlib import Path
import re
import struct
import subprocess
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from editor_terms import CONTROL_RECEIPTS, GUI, REVISION, ROOT, editor_link, section
from worker_portions import MACHINES, archive_objects
from license_review import checked, digest, encode, require

DEFAULTS = 'a0a14438a37e53ed4d97097149e66d78e33078b96c9f17788bb0a61e6babceff'
TABLES = {'pq': 'bcda04db26014ddbe7f7107cc118028f972565c061c8cdf75ae5d65da38d9206',
          'hlg': 'c21fee5ea03713f6e9c517114cc37b1a909d277a4a72cb4210cd625a7a17bd40'}
PROFILE = ('new_display_p3_pq', 'new_bt2020_pq', 'new_bt2020_hlg')


def tables():
    """Evaluate the two transfer functions independently, then check all words against moxcms."""
    words = {key: [] for key in TABLES}
    for i in range(4096):
        x = i / 4095
        t = x ** (1 / 78.84375)
        pq = (max(t - 3424/4096, 0) / (2413/128 - 2392/128*t)) ** (16384/2610)
        e = 0.96*x + 0.04
        hlg = e**2/3 if e <= .5 else (math.exp((e - .5599107295)*5.591816309728916) + .28466892)/12
        for key, value in [('pq', pq), ('hlg', hlg)]:
            words[key].append(min(65535, int(value*65535 + .5)))
    data = {k: struct.pack('<4096H', *v) for k, v in words.items()}
    require({k: digest(v) for k, v in data.items()} == TABLES, 'Different transfer functions')
    return data


def compare(image, original, link_map, symbols, data, force):
    offsets = {k: image.find(v) for k, v in data.items()}
    require(all(image.count(v) == int(force) for v in data.values()), 'Unexpected HDR table count')
    require(all((s in link_map) == force for s in symbols), 'Unexpected profile constructor')
    require((digest(image) == original) != force, 'Unexpected editor image')
    return dict(imageSha256=digest(image), tableOffsets=offsets if force else {})


def match_data(obj, linked, machine):
    arch, count, _, _, _, opt = struct.unpack_from('<HHIIIH', obj)
    require(arch == machine and not opt and 20 + 40*count <= len(obj), 'Invalid COFF header')
    sections = [struct.unpack_from('<8s6I2HI', obj, 20 + 40*i) for i in range(count)]
    row, = [r for r in sections if r[0].rstrip(b'\0') == b'.rdata' and r[3] == len(linked)]
    start = row[4]
    require(not row[7] and 20 + 40*count <= start <= len(obj) - len(linked), 'Relocated or truncated data')
    require(obj[start:start + len(linked)] == linked, 'Different pxfm data')
    return dict(bytes=len(linked), sha256=digest(linked))


def contributions(lib, label, image, target, link_map):
    address, pos, data = section(image, target)
    first = address - struct.unpack_from('<Q', image, struct.unpack_from('<I', image, 60)[0] + 48)[0]
    wanted = {}
    for line in link_map.splitlines():
        if 'pxfm-' not in line:
            continue
        rva, size, _, body = line.split()
        name, kind = body.split(':')
        if not int(size, 16):
            continue
        offset, length = int(rva, 16) - first, int(size, 16)
        require(name not in wanted and kind == '(.rdata)' and 0 <= offset <= len(data) - length,
                'Unexpected pxfm contribution')
        wanted[name] = offset, length
    require(len(wanted) == {'x64': 15, 'arm64': 16}[label], 'Different pxfm object count')
    result = {}
    for name, obj in archive_objects(lib, wanted).items():
        offset, length = wanted[name]
        result[name] = dict(fileOffset=pos + offset, **match_data(obj, data[offset:offset+length], MACHINES[label]))
    return result


def control(work, label, data, revision):
    with editor_link(work, label, revision) as (compiler, linker, root, files, args, binary):
        pxfm, = [p for p in files if Path(p).name.startswith('libpxfm-')]
        moxcms, = [p for p in files if Path(p).name.startswith('libmoxcms-')]
        lib = (root / moxcms).read_bytes()
        require(all(v in lib for v in data.values()), 'Missing transfer function in moxcms')
        symbols = []
        for name in PROFILE:
            symbol, = re.findall(rb'\.text\$(_R\w+' + name.encode() + rb')\x00', lib)
            symbols.append(symbol.decode())
        require(args.count(pxfm) == 1, 'Expected one pxfm input')
        results = {}
        for case, flags in [('original', args),
                            ('positive', args + ['-include:' + s for s in symbols])]:
            subprocess.run([linker, '-flavor', 'link', *flags], cwd=root, env={'LC_ALL': 'C'},
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            image = (root / binary).read_bytes()
            link_map = (root / 'replay.map').read_text()
            results[case] = compare(image, compiler['gnullvm']['replaySha256'], link_map, symbols, data,
                                    case == 'positive')
            if case == 'original':
                library = (root / pxfm).read_bytes()
                parts = contributions(library, label, image, compiler['target'], link_map)
        return dict(links=results, symbols=symbols, moxcmsSha256=digest(lib),
                    pxfmSha256=digest(library), pxfmData=parts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('builds', type=Path)
    parser.add_argument('--revision', choices=CONTROL_RECEIPTS, default=REVISION)
    args = parser.parse_args()
    checked(ROOT / GUI / 'moxcms-0.8.1/src/defaults.rs', DEFAULTS)
    data = tables()
    targets = {t: control(args.builds / ('build-' + t) / 'gnu-build', t, data, args.revision)
               for t in CONTROL_RECEIPTS[args.revision]}
    sys.stdout.buffer.write(encode(dict(revision=args.revision, targets=targets, defaultsSha256=DEFAULTS,
                                        tables=TABLES, distributionApproved=False)))
