"""Source attribution and rounding substitutions for the reviewed pxfm 0.1.30 archive."""

from hashlib import sha256
import json
from pathlib import Path

NAME = 'pxfm-0.1.30'
UPSTREAM = 'd55d956fa96f5ec02be2e13af0e20391a5aa83d6a074e3ad368959d0fab299ea'
DERIVED = 'c1fdf0405839e4a9d0e4f2fa9f977254615780b9ff88535f1cfa290db0d70189'
ORIGINAL_TREE = '5cadc695fe98e5c13dbc68b34ab64353dd127c823f5d9ac012072881135d3d60'
PROJECTED_TREE = '9f06f85a38f3a1b14cf7412a5e773ec4cae32934da048a60fe20a09391aeb5e5'
NOTICE = Path(__file__).resolve().parents[4] / 'rust/audit/notices/pxfm-credits.txt'
CREDITS = 'e34eb34dd9f9c7c5d76fa45443a39a89b209a22d0201aa26007d1e1fb4fec8e8'
APPENDIX = b'\n\n## Attribution added by Immich Folder Watch on 2026-12-19\n\n```text\n'
PREFIX = (b'/* Modified for Immich Folder Watch on 2026-12-19 to credit math adaptations '
          b'in pxfm, including LLVM libc and CORE-MATH. See pxfm-credits.txt. */ ')


def tree(files):
    hashes = {path: sha256(data).hexdigest() for path, data in files.items()}
    encoded = json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()
    return sha256(encoded).hexdigest()


def credits():
    data = NOTICE.read_text(encoding='utf-8').encode()
    if sha256(data).hexdigest() != CREDITS:
        raise ValueError('Different pxfm credits')
    return data


# Replace only the seven bodies corresponding to LGPL-licensed glibc routines.
# The separate SunPro ceil, ceilf, floorf, rint and rintf routines are retained.
ROUNDING = {
    'floor': ('floor',),
    'round': ('round', 'roundf'),
    'round_ties_even': ('round_ties_even', 'roundf_ties_even'),
    'trunc': ('trunc',),
    'truncf': ('truncf',),
}


def replace_rounding(files):
    for module, names in ROUNDING.items():
        path = f'src/rounding/{module}.rs'
        data = files[path]
        for name in names:
            start = data.index(f'pub const fn {name}('.encode())
            left = data.index(b'{', start) + 1
            right = data.index(b'\n}', left)
            method = module.removesuffix('f')
            data = data[:left] + f'\n    if x.is_nan() {{ x + x }} else {{ x.{method}() }}'.encode() + data[right:]
        files[path] = data


def project(files):
    """Mark the Rust files, replace seven rounding functions and append the notices."""
    if tree(files) != ORIGINAL_TREE:
        raise ValueError('Unexpected original pxfm tree')
    reviewed = files.copy()
    replace_rounding(reviewed)
    projected = {path: PREFIX + data if path.endswith('.rs') else data
                 for path, data in reviewed.items()}
    projected['README.md'] += APPENDIX + credits() + b'```\n'
    if tree(projected) != PROJECTED_TREE:
        raise ValueError('Unexpected projected pxfm tree')
    files.update(projected)
    return files
