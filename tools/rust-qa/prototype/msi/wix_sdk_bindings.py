"""Generate eight WiX compatibility constants from the MIT option of windows-sys 0.61.2."""
from io import BytesIO
import re
import tarfile

from inventory import require, sha
from wix_header_trial import PATCH, RANGES
from wix_mask_review import DUTIL

URL = 'https://static.crates.io/crates/windows-sys/windows-sys-0.61.2.crate'
CRATE = 'ae137229bcbd6cdf0f7b80a31df61766145077ddf49416a728b02cb3921ff3fc'
MIT = 'c2cfccb812fe482101a8f04597dfc5a9991a6b2748266c47ac91b6a5aae15383'
NOTICE = 'notices/windows-sys-MIT.txt'
DPI = DUTIL + 'inc/dpiutil.h'
PATH = DUTIL + 'path2utl.cpp'
THEME = DUTIL + 'thmutil.cpp'
ORIGINAL = {
    PATCH: RANGES[PATCH][4],
    DPI: '3c989e940e6053caf445842e3995af179c4c96984817acd8be2ce5e156611980',
    PATH: 'bc450f215879e03f0b180e511bb406a7cdeb12b4bde607b62ee3c26408c6619e',
    THEME: '0f87659277811d596ff6291a7ec446d4bd228066ce11174e4109fb2b09c48cfb',
}
EDITED = {
    PATCH: '29a85e920f4c273a468d92ab4cd1e5e4db18a43e328ca6f594c7ddbd9b3b447f',
    DPI: '3f32975b2618afa98ef28fd1b0159b132df8178ccb1985a598e58439cb0ed990',
    PATH: 'd112ca96758247bda3e1c7becc2b3a165084faea3de1f28d6000f51f5698cd72',
    THEME: '5434761a17535a026e38678f8dd99f16f9b064aa9f3e11b8449c58f38e106d5e',
}
# The WiX line, public Rust identifier and matching module. No SDK header input.
SITES = {
    PATCH: [(18, 'FACILITY_WIN32', 'System/Diagnostics/Debug')],
    DPI: [(11, 'WM_DPICHANGED', 'UI/WindowsAndMessaging'),
          (14, 'USER_DEFAULT_SCREEN_DPI', 'UI/WindowsAndMessaging')],
    PATH: [(35, 'PATHCCH_ALLOW_LONG_PATHS', 'UI/Shell')],
    THEME: [(27, 'BS_COMMANDLINK', 'UI/Controls'), (31, 'BCM_SETNOTE', 'UI/Controls'),
            (35, 'BCM_SETSHIELD', 'UI/Controls'), (39, 'LWS_NOPREFIX', 'UI/Controls')],
}


def inputs(raw):
    require(sha(raw) == CRATE, 'Different windows-sys archive')
    modules = {module for sites in SITES.values() for _, _, module in sites}
    prefix = 'windows-sys-0.61.2/'
    with tarfile.open(fileobj=BytesIO(raw), mode='r:gz') as tree:
        license_text = tree.extractfile(prefix + 'license-mit').read()
        require(sha(license_text) == MIT, 'Different windows-sys notice')
        return license_text, {key: tree.extractfile(prefix + 'src/Windows/Win32/' + key + '/mod.rs').read()
                              for key in sorted(modules)}


def declaration(module, name):
    hits = re.findall(rb'^pub const ' + name.encode('ascii') + rb': \w+ = ([0-9]+)[iu]32;$', module, re.M)
    require(len(hits) == 1, 'Expected one windows-sys value for ' + name)
    value = int(hits[0])
    if name == 'FACILITY_WIN32':
        require(value <= 65535, 'Out of range facility')
        return f'        internal const ushort {name} = (ushort){value}U;'
    # Keep the C++ long suffix of the style flag and the existing guards at the Vista target.
    literal = str(value) + ('L' if name == 'BS_COMMANDLINK' else '')
    return f'#define {name} ({literal})'


def regenerate(files, changes, raw):
    license_text, modules = inputs(raw)
    require(NOTICE not in files, 'Existing windows-sys notice')
    for path, sites in SITES.items():
        # PatchInterop has already passed the separate removal of 51 comments.
        before = RANGES[PATCH][5] if path == PATCH else ORIGINAL[path]
        require(sha(files[path]) == before, 'Unexpected source for bindings')
        lines = files[path].split(b'\n')
        for line, name, module in sites:
            lines[line - 1] = declaration(modules[module], name).encode('ascii')
        result = b'\n'.join(lines)
        require(sha(result) == EDITED[path], 'Different regenerated WiX source')
        files[path] = result
        changes.setdefault(path, dict(originalSha256=ORIGINAL[path])).update(
            editedSha256=EDITED[path], generated=[dict(line=n, name=k, module=m) for n, k, m in sites])
    files[NOTICE] = license_text
