"""Generate 40 WiX compatibility constants from the MIT option of windows-sys 0.61.2."""
from io import BytesIO
import re
import tarfile

from inventory import require, sha
from wix_header_trial import LOCALE, PATCH, RANGES
from wix_mask_review import DUTIL

URL = 'https://static.crates.io/crates/windows-sys/windows-sys-0.61.2.crate'
CRATE = 'ae137229bcbd6cdf0f7b80a31df61766145077ddf49416a728b02cb3921ff3fc'
MIT = 'c2cfccb812fe482101a8f04597dfc5a9991a6b2748266c47ac91b6a5aae15383'
NOTICE = 'notices/windows-sys-MIT.txt'
SYMBOL = 'src/api/wix/WixToolset.Data/Symbols/WixPatchSymbol.cs'
SUMMARIES = (35, 42, 47, 52, 57)
DPI = DUTIL + 'inc/dpiutil.h'
PATH = DUTIL + 'path2utl.cpp'
THEME = DUTIL + 'thmutil.cpp'
ORIGINAL = {
    SYMBOL: '76f5f46df9bec24a18d494a2bd2bcdfd8ae538d6fd47b12f61c4170df0fa409d',
    LOCALE: RANGES[LOCALE][4],
    PATCH: RANGES[PATCH][4],
    DPI: '3c989e940e6053caf445842e3995af179c4c96984817acd8be2ce5e156611980',
    PATH: 'bc450f215879e03f0b180e511bb406a7cdeb12b4bde607b62ee3c26408c6619e',
    THEME: '0f87659277811d596ff6291a7ec446d4bd228066ce11174e4109fb2b09c48cfb',
}
EDITED = {
    SYMBOL: 'b4d36bab21420a8fbf4cffbcb2ddc1a4b4efd3e4045448e3f4d9ba8d4007a7b9',
    LOCALE: '73ba8368eaebb237965c471229f8af5a74c379de3d544b799bb308ca735d2279',
    PATCH: '734a06ec8300acc322896dcbcb586eb8d162960654d8d1245516f36777619ba2',
    DPI: '3f32975b2618afa98ef28fd1b0159b132df8178ccb1985a598e58439cb0ed990',
    PATH: 'd112ca96758247bda3e1c7becc2b3a165084faea3de1f28d6000f51f5698cd72',
    THEME: '5434761a17535a026e38678f8dd99f16f9b064aa9f3e11b8449c58f38e106d5e',
}
# The WiX line, local identifier and corresponding Rust module. No SDK header input.
INSTALLER = 'System/ApplicationInstallationAndServicing'
# Keep WiX's spellings for compatibility with its existing references and assembly metadata.
ALIASES = {
    'PATCH_OPTION_USE_LXZ_B': 'PATCH_OPTION_USE_LZX_B',
    'ERROR_PATCH_IMAGEHLP_FALURE': 'ERROR_PATCH_IMAGEHLP_FAILURE',
    'PatchSymbolNoImagehlp': 'PATCH_SYMBOL_NO_IMAGEHLP',
    'PatchSymbolNoFailures': 'PATCH_SYMBOL_NO_FAILURES',
    'PatchSymbolUndecoratedToo': 'PATCH_SYMBOL_UNDECORATED_TOO',
    'PatchSymbolReserved': 'PATCH_SYMBOL_RESERVED1',
}
SITES = {
    SYMBOL: [(44, 'PatchSymbolNoImagehlp', INSTALLER), (49, 'PatchSymbolNoFailures', INSTALLER),
             (54, 'PatchSymbolUndecoratedToo', INSTALLER), (59, 'PatchSymbolReserved', INSTALLER)],
    LOCALE: [(46, 'MUI_LANGUAGE_ID', 'Globalization'), (49, 'MUI_MERGE_USER_FALLBACK', 'Globalization'),
             (52, 'MUI_MERGE_SYSTEM_FALLBACK', 'Globalization')],
    PATCH: [
        (18, 'FACILITY_WIN32', 'System/Diagnostics/Debug'),
        (305, 'PATCH_OPTION_USE_BEST', INSTALLER),
        (307, 'PATCH_OPTION_USE_LZX_BEST', INSTALLER),
        (308, 'PATCH_OPTION_USE_LZX_A', INSTALLER),
        (309, 'PATCH_OPTION_USE_LXZ_B', INSTALLER),
        (310, 'PATCH_OPTION_USE_LZX_LARGE', INSTALLER),
        (312, 'PATCH_OPTION_NO_BINDFIX', INSTALLER),
        (313, 'PATCH_OPTION_NO_LOCKFIX', INSTALLER),
        (314, 'PATCH_OPTION_NO_REBASE', INSTALLER),
        (315, 'PATCH_OPTION_FAIL_IF_SAME_FILE', INSTALLER),
        (316, 'PATCH_OPTION_FAIL_IF_BIGGER', INSTALLER),
        (317, 'PATCH_OPTION_NO_CHECKSUM', INSTALLER),
        (318, 'PATCH_OPTION_NO_RESTIMEFIX', INSTALLER),
        (319, 'PATCH_OPTION_NO_TIMESTAMP', INSTALLER),
        (320, 'PATCH_OPTION_SIGNATURE_MD5', INSTALLER),
        (321, 'PATCH_OPTION_INTERLEAVE_FILES', INSTALLER),
        (322, 'PATCH_OPTION_RESERVED1', INSTALLER),
        (324, 'PATCH_OPTION_VALID_FLAGS', INSTALLER),
        (330, 'PATCH_TRANSFORM_PE_RESOURCE_2', INSTALLER),
        (331, 'PATCH_TRANSFORM_PE_IRELOC_2', INSTALLER),
        (337, 'ERROR_PATCH_ENCODE_FAILURE', INSTALLER),
        (338, 'ERROR_PATCH_INVALID_OPTIONS', INSTALLER),
        (339, 'ERROR_PATCH_SAME_FILE', INSTALLER),
        (340, 'ERROR_PATCH_RETAIN_RANGES_DIFFER', INSTALLER),
        (341, 'ERROR_PATCH_BIGGER_THAN_COMPRESSED', INSTALLER),
        (342, 'ERROR_PATCH_IMAGEHLP_FALURE', INSTALLER),
    ],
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
    public = ALIASES.get(name, name)
    hits = re.findall(rb'^pub const ' + re.escape(public.encode('ascii')) + rb': (\w+) = ([0-9]+)([iu]32);$', module, re.M)
    require(len(hits) == 1, 'Expected one windows-sys value for ' + public)
    kind, literal, suffix = hits[0]
    value = int(literal)
    require(value < (1 << (31 if suffix == b'i32' else 32)), 'Out of range binding')
    if public.startswith(('PATCH_', 'ERROR_PATCH_', 'MUI_')):
        require(kind == suffix == b'u32', 'Expected unsigned Windows constant')
        if name.startswith('PatchSymbol'):
            return f'        {name} = {value}U,'
        if not name.startswith('MUI_'):
            return f'        internal const uint {name} = {value}U;'
    if name == 'FACILITY_WIN32':
        require(value <= 65535, 'Out of range facility')
        return f'        internal const ushort {name} = (ushort){value}U;'
    # Keep the C++ long suffix of the style flag and the existing guards at the Vista target.
    literal = str(value) + ('L' if name == 'BS_COMMANDLINK' else '')
    return f'#define {name} ({literal})'


def omit_summaries(lines):
    for line in SUMMARIES:
        prefix, sep, body = lines[line - 1].partition(b'/// ')
        require(sep and body.strip() and b'<' not in body and not prefix.strip(), 'Expected XML commentary')
        lines[line - 1] = prefix + b'///'


def check_original(row, name, result, path):
    macro = path == LOCALE
    prefix = r'#define ' if macro else r'        internal const uint '
    tail = r' +0x([A-F0-9]+)' if macro else r' = 0x([A-F0-9]{8});'
    if path == SYMBOL:
        prefix, tail = r'        ', r' = 0x([A-F0-9]{8}),'
    match = re.fullmatch(prefix + re.escape(name) + tail, row.decode('ascii'))
    require(match is not None, 'Different original declaration for ' + name)
    value = int(match[1], 16)
    expected = f'#define {name} ({value})' if macro else f'        internal const uint {name} = {value}U;'
    if path == SYMBOL:
        expected = f'        {name} = {value}U,'
    require(result == expected, 'Different API value for ' + name)


def regenerate(files, changes, raw):
    license_text, modules = inputs(raw)
    require(NOTICE not in files, 'Existing windows-sys notice')
    for path, sites in SITES.items():
        # The comment edit precedes regeneration in both attributed ranges.
        before = RANGES[path][5] if path in RANGES else ORIGINAL[path]
        require(sha(files[path]) == before, 'Unexpected source for bindings')
        lines = files[path].split(b'\n')
        if path == SYMBOL:
            omit_summaries(lines)
        for line, name, module in sites:
            result = declaration(modules[module], name)
            if path == LOCALE or module == INSTALLER:
                check_original(lines[line - 1], name, result, path)
            lines[line - 1] = result.encode('ascii')
        result = b'\n'.join(lines)
        require(sha(result) == EDITED[path], 'Different regenerated WiX source')
        files[path] = result
        changes.setdefault(path, dict(originalSha256=ORIGINAL[path])).update(
            editedSha256=EDITED[path], generated=[dict(line=n, name=ALIASES.get(k, k), module=m) for n, k, m in sites])
        if path == SYMBOL:
            changes[path]['removedSummaryLines'] = list(SUMMARIES)
    files[NOTICE] = license_text
