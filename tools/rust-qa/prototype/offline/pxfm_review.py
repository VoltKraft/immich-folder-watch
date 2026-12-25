"""Offline cross-checks for the pxfm source and binary attribution."""

import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import pxfm
finally:
    sys.path.pop(0)


# Relative filenames and SHA-256 values use the same encoding as kit_sources.
INPUTS = {
    '2025-09-30': (90, '35c8fcf282dd370f0c650fa79ba1128141d019be305af3e4c54bb9b83d02cc80'),
    '2026-07-02': (90, 'a0aabfce40a67a0b861554bc95e185a15126b8781c59c8523730933efa887027'),
    'erydanos': (5, 'e3cc06981c297d9273675537d6f1f92cacc1627c72035123b8731100604ed876'),
    'glibc': (196, '4c7b5cff0ab894491165f2bd8b9c5e4e4dfbe47acda8f4bb5e742abba309bcd3'),
    'incbeta': (1, '70e82310a5bd37fd50f72a77e22f2ac904c782328440884139a27ca247eed926'),
    'libm': (4, 'a82bdc1c412851ab286a599d905d3a61ca36e4bc2a5e220df2f3e285513e3653'),
    'llvm': (257, '6d4ba0b4fea77d99a41320cc7636e89c7d753a4019e6986beb811c3e5e484f32'),
    'openlibm': (1, '00a77b60f1442effbb6b9090810bcc0f56a90504d917da057bc53c6a9598649e'),
    'sleef': (2, '37d0170064ce3292c2b254829b2c44f3a691a86ccdb78e05958ad25e3f7ac997'),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_crate(path, digest):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == digest, 'Unexpected pxfm archive digest')
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as archive:
        for member in archive:
            require(member.isfile() and member.name.startswith(pxfm.NAME + '/'),
                    'Unexpected pxfm member')
            name = member.name.split('/', 1)[1]
            require(name not in files, 'Duplicate pxfm member')
            files[name] = archive.extractfile(member).read()
    return files


def check_projection(original, projected, credits):
    require(original.keys() == projected.keys(), 'Changed pxfm membership')
    require(sha256(credits).hexdigest() == pxfm.CREDITS, 'Unexpected pxfm notice')
    headers = set()
    changed = set()
    methods = {
        b'floor': b'floor', b'round': b'round', b'roundf': b'round',
        b'trunc': b'trunc', b'truncf': b'trunc',
        b'round_ties_even': b'round_ties_even', b'roundf_ties_even': b'round_ties_even',
    }

    def expected_function(match):
        name = match[2]
        if name not in methods:
            return match[0]
        changed.add(name)
        return match[1] + b'\n    if x.is_nan() { x + x } else { x.' + methods[name] + b'() }'

    for path, data in original.items():
        expected = data
        if path.endswith('.rs'):
            require(data.startswith(b'/*\n * // Copyright (c) Radzivon Bartoshyk '),
                    'Missing BSD header in ' + path)
            headers.add(data.splitlines()[1].removeprefix(b' * // '))
            expected = pxfm.PREFIX + data
            if path.startswith('src/rounding/'):
                expected = re.sub(rb'(pub const fn (\w+)\(x: f\d+\) -> f\d+ \{)(.*?)(?=\n})',
                                  expected_function, expected, flags=re.DOTALL)
        elif path == 'README.md':
            expected += pxfm.APPENDIX + credits + b'```\n'
        require(projected[path] == expected, 'Unexpected pxfm content in ' + path)
    require(changed == set(methods), 'Missing rounding substitution')
    require(len(headers) == 5 and all(h in credits for h in headers)
            and original['LICENSE.md'] in credits, 'Missing BSD credit')
    require(sum(name.endswith('.rs') for name in original) == 259,
            'Unexpected number of pxfm sources')


def check_core(content, credits):
    # The notice groups repeated permissions but keeps each dated credit.
    header = content.split(b'Copyright', 1)[1].split(b'This file is part', 1)
    credit = b'Copyright' + header[0].rstrip()
    permission = b'This file is part' + header[1].split(b'*/', 1)[0].rstrip()
    require(credit in credits and permission in credits, 'Missing CORE-MATH notice')
    return permission


def check_upstream(root, original, credits):
    sources = {}
    for group, (count, digest) in INPUTS.items():
        folder = root / group
        require(folder.is_dir() and not folder.is_symlink(), 'Missing source group ' + group)
        group_files = {}
        for file in folder.rglob('*'):
            require(not file.is_symlink(), 'Unexpected source link')
            if file.is_file():
                group_files[file.relative_to(folder).as_posix()] = file.read_bytes()
        require(len(group_files) == count and pxfm.tree(group_files) == digest,
                'Unexpected source group ' + group)
        sources.update({group + '/' + name: data for name, data in group_files.items()})

    permissions = set()
    for path, data in sources.items():
        if path.startswith('20'):
            permissions.add(check_core(data, credits))
        elif path.startswith('llvm/libc/src/'):
            header = b'\n'.join(data.splitlines()[2:5])
            require(b'Apache-2.0 WITH LLVM-exception' in header and header in credits,
                    'Missing LLVM header')
        elif 'LICENSE' in path:
            require(data in credits, 'Missing ' + path)
    for folder, retained, replaced in (
        ('dbl-64', ('ceil', 'rint'), ('floor', 'round', 'roundeven', 'trunc')),
        ('flt-32', ('ceilf', 'floorf', 'rintf'), ('roundf', 'roundevenf', 'truncf')),
    ):
        for routine in retained:
            data = sources[f'glibc/{folder}/s_{routine}.c']
            offset = data.index(b'/*\n * ===')
            require(data[offset:data.index(b'*/', offset) + 2] in credits,
                    'Missing SunPro notice')
        for routine in replaced:
            data = sources[f'glibc/{folder}/s_{routine}.c']
            require(b'GNU Lesser General Public' in data, 'Unexpected rounding terms')
    require(len(permissions) == 2, 'Expected both CORE-MATH disclaimer variants')
    require(sources['erydanos/LICENSE-BSD.md'] == original['LICENSE.md'], 'BSD texts differ')
    for path, stop in (
        ('incbeta/incbeta.c', b'\n\n'),
        ('sleef/src/libm/sleefsimdsp.c', b'\n\n'),
        ('libm/src/math/exp2f.rs', b'\n\n'),
        ('libm/src/math/lgamma_r.rs', b'/* lgamma_r('),
        ('erydanos/src/exp.rs', b'\n\n'),
    ):
        require(sources[path].split(stop, 1)[0] in credits, 'Missing attribution for ' + path)
    return sources


def long_lines(data):
    lines = {b''.join(line.strip(b'/* \t').split()) for line in data.splitlines()}
    return {line for line in lines if len(line) >= 20}


def comparisons(original, sources):
    rust = {p[4:]: long_lines(data.split(b' */', 1)[1])
            for p, data in original.items() if p.endswith('.rs')}
    pairs = []
    for path in sorted(sources):
        if not path.endswith(('.c', '.cpp', '.h', '.rs')):
            continue
        donor = long_lines(sources[path])
        for name in sorted(rust):
            common = len(donor & rust[name])
            if common >= 3:
                pairs.append((name, path, common))
    comments = set(re.findall(rb'/\*.*?\*/', sources['incbeta/incbeta.c']))
    for name in ('betainc.rs', 'betaincf.rs'):
        data = original['src/gamma/' + name]
        require(sum(comment in data for comment in comments) == 9,
                'Unexpected incomplete beta overlap')
    return pairs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--projected', type=Path, help='Also verify a delivered .crate')
    parser.add_argument('--sources', type=Path, help='Also verify the pinned numerical sources')
    parser.add_argument('--pairs', action='store_true', help='Include the individual comparisons')
    args = parser.parse_args()
    if args.pairs and not args.sources:
        parser.error('--pairs requires --sources')
    original = read_crate(args.archive, pxfm.UPSTREAM)
    projected = pxfm.project(original.copy())
    credits = pxfm.credits()
    check_projection(original, projected, credits)
    if args.projected:
        check_projection(original, read_crate(args.projected, pxfm.DERIVED), credits)
    report = dict(archive=pxfm.UPSTREAM, projectedTree=pxfm.tree(projected),
                  credits=pxfm.CREDITS, verifiedDeliveredArchive=bool(args.projected),
                  verifiedUpstreamFiles=0)
    if args.sources:
        sources = check_upstream(args.sources, original, credits)
        pairs = comparisons(original, sources)
        report.update(verifiedUpstreamFiles=len(sources), pairs=len(pairs),
                      matchingRustFiles=len({row[0] for row in pairs}))
        if args.pairs:
            report['comparisons'] = pairs
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
