"""Compare the portable notices, installer evidence and open SPDX records on all four targets."""
import argparse
from collections import Counter
import hashlib
import io
from itertools import combinations
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
from zipfile import ZipFile

PROJECTED_WORKER_TAR = 'e7f21ed6164a0a1d59cfa78f251ce838ed14a858a36bfbb92726ba850c270c43'

search = sys.path[:]
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import candidate_receipt
    import kit_base64
    import kit_fixtures
    import fiat_sources as fiat
    import package_fonts as fonts
    import zbus_removal as removed
    from package_fonts import flatpak, members, msi, require, sha, NOTICE
    # product_directory uses the experimental upgrade family from the current MSI driver.
    sys.path.insert(0, str(fonts.QA/'prototype/msi'))
    import candidate
    sys.path.insert(0, str(fonts.QA/'prototype'))
    import gnullvm_notices as native
    sys.path.insert(0, str(fonts.QA))
    import kit_sources as kit_source
    from native_provenance import NINE_CREDITS, NINE_INVENTORY, BEFORE_FIXTURES
    from native_provenance import FIRST_CREDITS, FIRST_INVENTORY, projection_review
    from native_provenance import PROJECTED_CREDITS, PROJECTED_INVENTORY, PROJECTED_CACHE, projected_sources
finally:
    sys.path[:] = search

RING = 'ring v0.17.14'
AUTHORS = 'repository/' + fiat.AUTHORS
UNKNOWN = 'NOASSERTION'
# Independent of the package generator. Four dependencies occur only on Linux.
LINUX_ONLY = {'fastrand v2.5.0', 'wl-clipboard-rs v0.9.5',
              'wayland-scanner v0.31.11', 'xkbcommon-dl v0.4.2'}
SHARED_MIT = '23f18e03dc49df91622fe2a76176497404e46ced8a715d9d2b67a7446571cca3'
PORT_NOTICES = {
    'fastrand v2.5.0': {
        'StackOverflow-credit': 'f14768feb6f9718bc996b64cf74d4616bc5ef2bb9c3181f46b22f26e71a464a0',
    },
    'renderdoc-sys v1.1.0': {
        'RenderDoc-header': '1410e9b8095eb672d8999a5bd8cc8f60512d90ce7d325c289d4629ac38ee00f8',
    },
    'skrifa v0.44.0': {
        'FreeType-FTL.TXT': '08c135755dd589039470f1fdbb400daaabaaa50d0b366d19cebff4d22986baa1',
        'FreeType-GPLv2.TXT': 'c4120c6752c910c299e3bd9cb3a46ff262c268303ca2069b61f92f10a5656c18',
        'FreeType-LICENSE.TXT': '2e3bbb7d7c5c396368dd0853a790ec29ce5b8647163dde42a0493fb0d6556b2b',
        'FreeType-ftcalc-header': 'ff65c1261169323df839fcf50947f202d99a27f10c241497cecb8d498e45e738',
    },
    'wl-clipboard-rs v0.9.5': {
        'wl-clipboard-header': '05be744c90dabf2c29564f71d17c98cc9c30f9910d60b6ff199ee547666c6c6d',
    },
    'tinystr v0.8.5': {'earlier-tinystr-MIT': SHARED_MIT},
    'tracing-core v0.1.36': {
        'once_cell-MIT': SHARED_MIT,
        'once_cell-credit': 'b1fd612ac88ce639f8eb64fe91078f35bd7826bd4abf9ad6eb6b339adb7a252a'},
    'wayland-scanner v0.31.11': {
        'syn-MIT': SHARED_MIT,
        'syn-credit': 'ecbccd5e438a06b7493e7615ac9d8eada97cfe5a5f288753b7147eb5e927c4c5'},
    'xkbcommon-dl v0.4.2': {
        'libxkbcommon-header': 'c380681f5f27fa42b14f41feaab3c7afee541365e5ba1c640752d7877a027246'},
    'simd-adler32 v0.3.10': {
        'Chromium-header': '08a959077fe4d731c9571891fe49d3f6adc2b3581ead46a2f5752520bd97d645',
        'Chromium-BSD': '368cca1106be99d39ecd32a38d8305585d802a475effb66380b91ffc9bcf709b'},
    'tower v0.5.3': {
        'finagle-LICENSE': 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30',
        'finagle-NOTICE': '834671219aab8f95be5f5dfd6db3891a6b256c133c68bd065c417e1f358d4086'},
    'winit v0.30.13': {'softbuffer-MIT': '0463bfa47d6d763d8c824333efb0e6d6df3946c13c3b077c78ed9f23ca50d0f2'},
    'zmij v1.0.23': {'vitaut-MIT': 'a69b36adb8d116376bcd580772fa45f08fffecc17833cb9822532f4e4f5ec372'},
    'cfg_aliases v0.2.2': {'Tectonic-header': '9b91ad9c3919a71788ecd6f56a7376b46f34790c2f6d5b7be9f08c73e8854582'},
}


def check_ports(revision, packages, notices, platform):
    """Compare the upstream texts and their Cargo owners against the candidate's Git tree."""
    paths = {'rust/audit/notices/' + key.replace(' v', '-') + '-' + suffix: (key, digest)
             for key, texts in PORT_NOTICES.items() for suffix, digest in texts.items()}
    git = ['git', '--no-replace-objects', '-C', fonts.ROOT]
    env = dict(PATH='/usr/bin:/bin', GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='',
               GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1')
    entries = subprocess.check_output([*git, 'ls-tree', '-z', revision, '--', *paths], env=env, timeout=30)
    tree = {path: meta for meta, path in (entry.split('\t', 1) for entry in entries.decode().split('\0') if entry)}
    checked = {}
    for path, (key, expected) in paths.items():
        member = 'repository/' + path
        owners = [name for name, row in packages.items() if member in row['notices']]
        if key in LINUX_ONLY and platform.startswith('windows-'):
            require(key not in packages and not owners and member not in notices,
                    'Unexpected Linux upstream notice or Cargo owner on ' + platform)
            continue
        if path not in tree:
            require(not owners and member not in notices, 'Unexpected upstream notice ' + path)
            continue
        require(tree[path].startswith('100644 blob '), 'Unexpected upstream notice mode ' + path)
        original = subprocess.check_output([*git, 'cat-file', 'blob', revision + ':' + path], env=env, timeout=30)
        require(sha(original) == expected and notices.get(member) == original, 'Missing or changed upstream notice ' + path)
        require(owners == [key], 'Wrong upstream notice owner for ' + path)
        checked.setdefault(key, {})[member] = expected
    return checked


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def originals(verified, revision):
    """Bind the local Actions receipt to the independent archive list and each consumed ZIP."""
    records = json.loads(verified.read_bytes())
    listing = fonts.ROOT/'docs/rust'/f'candidate-{revision[:8]}.sha256'
    if not listing.exists():
        listing = verified.parent/'checks/archives.sha256'
    lines = listing.read_text().splitlines()
    require(candidate_receipt.complete(records, revision)
            and all(row['archive'] == f'{kind}-{revision}.zip' for kind, row in records.items())
            and sorted(lines) == sorted(
        r['sha256'] + '  ' + r['archive'] for r in records.values()), 'Incomplete or inconsistent Actions list')
    used = {}

    def archive(kind):
        row = records[kind]
        name = f'{kind}-{revision}.zip'
        path = verified.parent/'archives'/name
        require(row['archive'] == name and digest(path) == row['sha256'], 'Different Actions archive ' + name)
        used[kind] = dict(run=row['run'], id=row['id'], sha256=row['sha256'])
        return path

    return archive, used


def source_tar(archive):
    """Use the authenticated extracted source TAR without loading the complete kit in memory."""
    name = 'windows-x64-sources.tar'
    path = archive.parent.parent/'windows-x64-sources'/name
    with ZipFile(archive) as source:
        require(source.namelist().count('SHA256SUMS') == 1, 'Ambiguous source list')
        lines = source.read('SHA256SUMS').decode().splitlines()
        require([line for line in lines if line.endswith('  ' + name)] == [digest(path) + '  ' + name],
                'Unexpected source TAR')
    return path


CREDITS = 'tools/rust-qa/combined-profile/source-credits.json'
HALF = 'half v2.7.1'
HALF_ARCHIVE = '6ea2d84b969582b4b1864a92dc5d27cd2b77b622a8d79306834f1be5ba20d84b'
HALF_DEP5 = 'd3824f88d34cd8a6eb4b015e7cd209eb0a06e159501bc5760c7b0e465cbb7ec4'
LINUX_CREDITS = {'async-process v2.5.0', 'calloop v0.14.5', 'event-listener v5.4.2',
                 'event-listener-strategy v0.5.4', 'petgraph v0.8.3', 'polling v3.11.0',
                 'rustix v0.38.44', 'rustix v1.1.6', 'thiserror v1.0.69',
                 'wl-clipboard-rs v0.9.5', 'x11rb v0.13.2', 'x11rb-protocol v0.13.2'}


def reviewed_credits(revision):
    """Earlier candidates predate the separate review of unmarked author comments."""
    git = ['git', '--no-replace-objects', '-C', fonts.ROOT]
    env = dict(PATH='/usr/bin:/bin', GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='',
               GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1')
    entry = subprocess.check_output([*git, 'ls-tree', '-z', revision, '--', CREDITS], env=env, timeout=30)
    if not entry:
        return {}
    require(entry.startswith(b'100644 blob '), 'Unexpected source credit mode')
    data = subprocess.check_output([*git, 'cat-file', 'blob', revision + ':' + CREDITS], env=env, timeout=30)
    require(sha(data) in fiat.provenance.CREDIT_REVIEWS, 'Review changed source credit inventory')
    return json.loads(data)


def credit_digest(credits):
    return sha((json.dumps(credits, sort_keys=True, indent=2) + '\n').encode())


ZBUS = 'zbus-lockstep v0.5.2'
ZBUS_CRATE = '6998de05217a084b7578728a9443d04ea4cd80f2a0839b8d78770b76ccd45863'
ZBUS_README = '21ef5a9e6e9381577ae6308268332b9cdaf8350fa9ac1b606f23b63622f134b1'
ZBUS_CREDIT = dict(start=3471, bytes=128, sha256='4d14bbd93697a0ce05dc70fe45e4e9e7a6b53ef1d7550c8c902a056648655873')
ZBUS_TERMS = dict(start=3600, bytes=16, sha256='579f07a4267021af0812b4c5cd898ed6cf2cd36d826aef049341a7a09240eeaf')
AFTER_ZBUS = '36f93a56003df7e337c46da1eb42380d399de156ad90d58baf70527cd558cfcb'
ZBUS_REVIEWS = {
    '41bda19222f6e779b8d2652201bd6423debfef50db18ec93a1e20f296b16c187',
    '1fa82a8a66869ec52d0fe7e22b4ee4dec18452fcfd5673754fa7911562626489',
}
# The six reviewed profiles from the introduction of the separate Fiat AUTHORS file through 01d41985.
BEFORE_ZBUS = {
    '8d35781a2bc409ae32a92d266cb343ac69d78a7a382f16a916a345f3ce986f45',
    '5599ace77dfe7120564d6b51cd331255035f7c7d9c5147f31d656d2bd2354c5b',
    'abb7fc580da680e74eab6c54a059f3cba9bc7659d314bb9fcedfa539c0999e7e',
    'a254a18ba386200175401cdefa5d7b2802aeb6c9d1f3f1fe8cdf01b1ce2419b8',
    '755a01da81e6709a6e8770d3501db13e1e217d46dca725d762723ce3edb8c727',
    'd968b3a5d5408662079a9b9f7e24f1b600f17a53cce675f36d977fb7e6e15c6b',
}


def zbus_required(revision):
    """Choose from the candidate's reviewed inventory, never from the observed notice bytes."""
    path = 'tools/rust-qa/combined-profile/review.json'
    profile = json.loads(fiat.provenance.git('cat-file', 'blob', revision + ':' + path))['inventorySha256']
    if profile in (AFTER_ZBUS, FIRST_INVENTORY, NINE_INVENTORY, BEFORE_FIXTURES, PROJECTED_INVENTORY):
        return None  # No owner, README excerpt or QA supplement.
    require(profile in ZBUS_REVIEWS or profile in BEFORE_ZBUS, 'Review changed zbus-lockstep coverage')
    return profile in ZBUS_REVIEWS


def zbus_original(source):
    prefix = ZBUS.replace(' v', '-')
    with tarfile.open(source, 'r:') as kit:
        items = [m for m in kit if Path(m.name).name == prefix + '.crate']
        require(len(items) == 1 and items[0].isfile() and items[0].size < 16 << 20, 'Expected one original crate')
        raw = kit.extractfile(items[0]).read()
    require(sha(raw) == ZBUS_CRATE, 'Different acknowledgement crate')
    data = fiat.provenance.unpack(raw, prefix)['README.md']
    require(sha(data) == ZBUS_README, 'Different zbus-lockstep README')
    texts = {}
    for spec in (ZBUS_CREDIT, ZBUS_TERMS):
        begin = spec['start']
        block = data[begin:begin + spec['bytes']]
        require(len(block) == spec['bytes'] and sha(block) == spec['sha256'], 'Different README excerpt')
        texts[spec['sha256']] = block
    return texts


FIRST_PROJECTIONS = {kit_source.NAME, kit_source.MATH, kit_source.XML}
FIRST_REVIEW = '8d01c19268063cf13ea112353231f8029072c71248e6a6e193e7f43b62c1e1a7'
NINE_PROJECTIONS = FIRST_PROJECTIONS | {
    kit_source.EGUI, kit_source.FONT, kit_source.MEMCHR, kit_source.ZEROCOPY, kit_source.XKEYSYM, kit_source.X11RB,
}
NINE_REVIEW = 'fbcabe6a802d8b34233e269639a22148db39d7814a7ca900faafbf4312b15f33'
NINE_VENDORS = {
    'desktop-vendor.tar': '4bd8ae1d54ff0fe3d48e45b3939dac6beac974785a4890628344c9ea478969ba',
    'worker-vendor.tar': 'e7f21ed6164a0a1d59cfa78f251ce838ed14a858a36bfbb92726ba850c270c43',
}
FIRST_VENDORS = {
    'desktop-vendor.tar': 'b124419c0288501c5b668fd8b98767c2697bacfd70ec3cb3762aef1357cbc531',
    'worker-vendor.tar': '76b4a17cc9891187e8462f7868a554c20d6c64ddd8f0d0924f1b78c0b2ef6e6b',
}


def review_digest(review):
    if review == NINE_CREDITS:
        return NINE_REVIEW
    return FIRST_REVIEW if review == FIRST_CREDITS else sha(kit_source.REVIEW.read_bytes())


def projection_keys(review):
    if review == NINE_CREDITS:
        return NINE_PROJECTIONS
    if review == FIRST_CREDITS:
        return FIRST_PROJECTIONS
    if review is True or review == PROJECTED_CREDITS:
        return kit_source.PINS.keys()
    return set()


def check_retired_inputs(kit, windows=False, *, projected=False, filtered_base64=False, filtered_fixtures=False):
    """Check all staged originals and the exact Windows compiler trees, including unused host crates."""
    vendors = {'desktop-vendor.tar': removed.VENDOR_TAR,
               'worker-vendor.tar': '4ae43d7f64c8e3ccb0f098dd647f26348d7805e92d2cecd36048792eba82b594'}
    retired = {ZBUS_CRATE, '10da05367f3a7b7553c8cdf8fa91aee6b64afebe32b51c95177957efc47ca3a0',
               'd1586c021a01ca0a9216dcd874e546382e156a5cbab5fab6cb5f10087e22682a'}
    expected = {}
    if projected:
        vendors = {'desktop-vendor.tar': removed.PROJECTED_TAR, 'worker-vendor.tar': PROJECTED_WORKER_TAR}
        if projected == FIRST_CREDITS:
            vendors = FIRST_VENDORS.copy()
        elif projected == NINE_CREDITS:
            vendors = NINE_VENDORS.copy()
        retired.update(kit_source.PINS[k] for k in projection_keys(projected))
        cache = 'inputs/artifacts/rust/assessment-cache/registry/cache/reviewed/' if windows else PROJECTED_CACHE
        expected = {cache + key + '.crate': value for key, value in kit_source.DERIVED.items()
                    if key in projection_keys(projected)}
    if filtered_base64:
        require(projected, 'Expected projected compiler inputs')
        retired.add(kit_base64.ORIGINAL)
        expected[cache + kit_base64.FILE] = kit_base64.FILTERED
    if filtered_fixtures:
        require(filtered_base64, 'Expected filtered base64 before fixture exclusions')
        retired.update(kit_fixtures.ORIGINALS.values())
        expected.update({cache + key: digest for key, digest in kit_fixtures.REDUCED.items()})
        vendors['desktop-vendor.tar'] = kit_fixtures.VENDOR
    atspi = []
    for item in kit:
        removed.check_path(item.name)
        require(item.isfile() or item.isdir(), 'Unexpected source kit entry')
        if windows and item.name.endswith('-vendor.tar'):
            require(item.name in vendors and item.isfile() and hashlib.file_digest(kit.extractfile(item), 'sha256').hexdigest()
                    == vendors.pop(item.name), 'Unexpected compiler vendor TAR')
        elif item.name.endswith('.crate') or (projected and item.isfile() and item.size < 32 << 20):
            require(item.isfile() and item.size < 32 << 20, 'Unexpected source archive')
            digest = sha(kit.extractfile(item).read())
            require(digest not in retired, 'Retired source archive')
            prefix = Path(item.name).name.removesuffix('.crate')
            if filtered_base64 and (prefix == kit_base64.NAME or digest == kit_base64.FILTERED):
                require(expected.pop(item.name, None) == digest, 'Different filtered base64 archive')
            elif filtered_fixtures and (Path(item.name).name in kit_fixtures.ORIGINALS
                                        or digest in kit_fixtures.REDUCED.values()):
                require(expected.pop(item.name, None) == digest, 'Different filtered fixture archive')
            elif prefix in kit_source.PINS or digest in kit_source.DERIVED.values():
                require((projected and expected.pop(item.name, None) == digest)
                        or (prefix not in projection_keys(projected) and kit_source.PINS.get(prefix) == digest),
                        'Unexpected projected source archive ' + item.name)
            if Path(item.name).name == removed.ATSPI + '.crate':
                atspi.append(digest)
    require(not expected, 'Missing projected source archive')
    require(atspi == [removed.ATSPI_CRATE] and (not windows or not vendors), 'Incomplete AT-SPI source kit')


def filtered_kit(revision):
    return bool(fiat.provenance.git('ls-tree', '--name-only', revision, '--', kit_base64.MARKER))


def check_base64(packages, notices):
    """Match the two preserved grants and both changes to the original YAML source review."""
    raw = (kit_base64.QA / 'yaml/inputs.json').read_bytes()
    require(sha(raw) == kit_base64.YAML['YAML_REVIEW'], 'Changed base64 review')
    review, = (r for r in json.loads(raw)['packages'] if r['name'] == 'base64')
    row = packages.get('base64 v0.23.1', {})
    expected = {'crates/' + kit_base64.NAME + '/' + n['path']: n['sha256'] for n in review['notices']}
    require(row.get('archiveSha256') == review['archive_sha256'] == kit_base64.ORIGINAL
            and row.get('compilerTree') == dict(originalSha256=kit_base64.ORIGINAL, files=38,
                                               compilerTreeSha256=review['filtered_tree_sha256'],
                                               transformations=review['source_filter'])
            and row.get('licenseConcluded') == row.get('reviewedTopLevelLicense') == review['license_selected']
            and row.get('licenseDeclared') == review['license_declared']
            and row.get('notices') == sorted(expected)
            and all(name in notices and sha(notices[name]) == digest for name, digest in expected.items()),
            'Different base64 compiler inputs or notices')


def check_fixture_notices(packages, notices):
    """The selected program includes libloading. WASI stays outside all four targets."""
    name = 'libloading-0.8.9.crate'
    row = packages.get('libloading v0.8.9', {})
    license_path = 'crates/libloading-0.8.9/LICENSE'
    changes = dict(modified='2026-12-22', archiveSha256=kit_fixtures.REDUCED[name],
                   removedTestFiles=kit_fixtures.REMOVALS['libloading-0.8.9'])
    require('wit-bindgen v0.57.1' not in packages and 'retainedNativeInputs' not in row
            and row.get('verifiedReconstruction') == changes
            and row.get('archiveSha256') == kit_fixtures.ORIGINALS[name]
            and row.get('compilerTree') == dict(originalSha256=kit_fixtures.ORIGINALS[name], files=23,
                compilerTreeSha256='6c13fa02604e1b5f908a9aedef22bc0a67e9764266c5ff23f150f54f286c96f6', transformations=[])
            and row.get('licenseDeclared') == row.get('licenseConcluded') == row.get('reviewedTopLevelLicense') == 'ISC'
            and row.get('notices') == [license_path]
            and sha(notices.get(license_path, b'')) == 'b29f8b01452350c20dd1af16ef83b598fea3053578ccc1c7a0ef40e57be2620f',
            'Different libloading source selection or ISC notice')


def zbus_inputs(archive, source, required, *, projected=False, filtered_base64=False, filtered_fixtures=False):
    if required is not None:
        return zbus_original(source)
    with tarfile.open(source, 'r:') as kit:
        check_retired_inputs(kit, windows=True, projected=projected, filtered_base64=filtered_base64, filtered_fixtures=filtered_fixtures)
    for label in ('x86_64', 'aarch64-experimental'):
        with ZipFile(archive('rust-linux-inputs-' + label)) as kit:
            require(kit.namelist().count('candidate/originals.tar') == 1, 'Expected one source TAR')
            with kit.open('candidate/originals.tar') as raw, tarfile.open(fileobj=raw, mode='r|') as inputs:
                check_retired_inputs(inputs, projected=projected, filtered_base64=filtered_base64, filtered_fixtures=filtered_fixtures)
    return {}


def check_retired_notices(packages, files, linux):
    require(not {key.split(' v')[0] for key in packages} & removed.REMOVED, 'Retired compiler dependency')
    for path in files:
        removed.check_path(path)
    require('source-notices/' + ZBUS_CREDIT['sha256'] + '.txt' not in files
            and not any(len(data) == ZBUS_CREDIT['bytes'] and sha(data) == ZBUS_CREDIT['sha256']
                        for data in files.values()),
            'Retired zbus-lockstep acknowledgement')
    key = 'atspi-common v0.13.0'
    require((key in packages) == linux, 'Unexpected AT-SPI target')
    if linux:
        row = packages[key]
        review_path = 'repository/tools/rust-qa/gui/flatpak-accessibility/atspi-review.json'
        grant = 'crates/' + removed.ATSPI + '/LICENSE-MIT.txt'
        require({review_path, grant} <= set(row['notices']) and row['archiveSha256'] == removed.ATSPI_CRATE
                and sha(files[grant]) == removed.ATSPI_MIT and row['licenseConcluded'] == 'MIT'
                and sha(files[review_path]) == '987a8150ab6cd2957c521070fd1f55d17be4604cc7c64c458101a3536088ceca',
                'Different AT-SPI source or license')
        review = json.loads(files[review_path])
        changes = [dict(path=n, **change) for n, change in sorted(review['files'].items())]
        require(row.get('verifiedReconstruction') == review
                and row['compilerTree'] == dict(files=57, compilerTreeSha256=removed.ATSPI_TREE,
                                                originalSha256=removed.ATSPI_CRATE, transformations=changes),
                'Different AT-SPI compiler tree')


def check_zbus(packages, files, platform, required, texts):
    """Check original bytes and ownership, including the intentional historical negative control."""
    linux = platform.startswith('linux-')
    if required is None:
        return check_retired_notices(packages, files, linux)
    credit = ZBUS_CREDIT['sha256']
    path = 'source-notices/' + credit + '.txt'
    expected = linux and required
    owners = [k for k, row in packages.items() if path in row['notices']]
    occurrences = [name for name, data in files.items() if texts[credit] in data]
    require((ZBUS in packages) == linux and owners == ([ZBUS] if expected else [])
            and occurrences == ([path] if expected else [])
            and files.get(path) == (texts[credit] if expected else None), 'Different acknowledgement on ' + platform)
    if linux:
        row = packages[ZBUS]
        terms = ZBUS_TERMS['sha256']
        label = 'source-notices/' + terms + '.txt'
        ranges = [ZBUS_CREDIT, ZBUS_TERMS] if required else [ZBUS_TERMS]
        require(row['archiveSha256'] == ZBUS_CRATE and not row.get('verifiedReconstruction')
                and not row['compilerTree'].get('transformations') and row['licenseConcluded'] == UNKNOWN
                and row['sourceAttributions']['README.md'] == dict(sha256=ZBUS_README, ranges=ranges)
                and label in row['notices'] and files.get(label) == texts[terms], 'Different zbus-lockstep evidence')
    return dict(cargo=ZBUS, archiveSha256=ZBUS_CRATE, path='README.md', sourceSha256=ZBUS_README,
                ownerPresent=linux, packaged=expected, **ZBUS_CREDIT)


def check_reuse(packages, notices):
    name = 'crates/half-2.7.1/.reuse/dep5'
    row = packages.get(HALF, {})
    require(row.get('archiveSha256') == HALF_ARCHIVE and name in row['notices']
            and sha(notices.get(name, b'')) == HALF_DEP5, 'Different half REUSE attribution')
    return HALF_DEP5


def original_inputs(source, credits):
    """Read ring and the credited comments directly from the authenticated source kit."""
    keys = credits.keys() | {RING}
    review = credit_digest(credits)
    if review in fiat.provenance.REUSE_CREDIT_REVIEWS:
        keys.add(HALF)
    wanted = {key.replace(' v', '-') + '.crate': key for key in keys}
    found, excerpts = set(), {}
    ring = None
    with tarfile.open(source, 'r:') as kit:
        for item in kit:
            name = Path(item.name).name
            if name not in wanted:
                continue
            key = wanted[name]
            require(key not in found and item.isfile() and item.size < 16 << 20, 'Unexpected source input ' + key)
            found.add(key)
            raw = kit.extractfile(item).read()
            checksum = sha(raw)
            if key == RING:
                require(checksum == fiat.CRATES[fiat.RING]['checksum'], 'Different original ring archive')
            if key in credits:
                prefix = name.removesuffix('.crate')
                expected = credits[key]['archiveSha256']
                if prefix in projection_keys(review):
                    require(expected == kit_source.PINS[prefix], 'Different upstream credit archive ' + key)
                    expected = kit_source.DERIVED[prefix]
                require(checksum == expected, 'Different source credit archive ' + key)
            files = fiat.provenance.unpack(raw, name.removesuffix('.crate'))
            if key == RING:
                ring = files
            if key == HALF:
                require(checksum == HALF_ARCHIVE and sha(files.get('.reuse/dep5', b'')) == HALF_DEP5,
                        'Different original half attribution')
            for path, spec in credits.get(key, {}).get('files', {}).items():
                require(path in files and sha(files[path]) == spec['sha256'], 'Different credit source ' + path)
                data = files[path]
                previous = 0
                for span in spec['ranges']:
                    start = span['start']
                    end = start + span['bytes']
                    block = data[start:end]
                    require(previous <= start < end <= len(data) and sha(block) == span['sha256'],
                            'Wrong original credit range ' + path)
                    excerpts[span['sha256']] = block
                    previous = end
    require(found == keys and ring is not None, 'Missing original credit or ring archive')
    return ring, excerpts


# The combined compiler hashes the sorted file map with a trailing LF.
# The separate kit review hashes the map without the LF.
PROJECTED_TREES = {
    kit_source.VELLO: (42, 'ad81fd97d027d43e6f8751c81631c860373b3362678dcb91f630615737f0a940'),
    kit_source.PXFM: (266, '92cb1a6f9b05a19b993dba7c91feeb459ad2ccdbce58d2cfd4fb8f421402459c'),
    kit_source.EGUI: (12, 'f23fa1b8edb5cd37c0c2637e4b7b750786c5fddd3371e5f694b5e271eace1178'),
    kit_source.MEMCHR: (58, '4f704cb1c73de469a8ae823984dcb74a24632bbb975cbc44b638205d37d28e36'),
    kit_source.FONT: (197, '985619cdc61652ce665ab3e144520790cef62da755ad8ae08609388f20ced043'),
    kit_source.X11RB: (84, '346b0fa1b45429978867048acec6985a34397ae9493659670bfadb1aadcd1cfb'),
    kit_source.XKEYSYM: (17, 'ad1e4e55e1bf3b649875c5da774a0e8ecc7248dbd228555899bce9c239e430e3'),
    kit_source.ZEROCOPY: (409, '923f125cd00e5f134d0991d81ac3b0aec7696ce18d6ec519e641f620d1487e99'),
    kit_source.NAME: (444, 'cc53911861fafc3c64dc68a9b28748c9ede0d165d2a17459616bee688b9195d7'),
    kit_source.MATH: (155, '8a8a404c7defe19d03a5e3457912953c7e96800b94950c7d87bd6fb2a99c25d6'),
    kit_source.XML: (43, '89ea755e595c9f3a01b3d78abadcbeac749ea759261c49db16f2a23af6a4db9c'),
}
KIT_REVIEW = 'tools/rust-qa/kit-sources.json'
KIT_NOTICE = 'rust/audit/notices/reduced-sources.md'


def projected_archive(prefix, row, review=True):
    files, tree = PROJECTED_TREES[prefix]
    review_hash = review_digest(review)
    receipt = dict(archiveSha256=kit_source.DERIVED[prefix], reviewSha256=review_hash)
    require(row['archiveSha256'] == kit_source.PINS[prefix]
            and row.get('sourceProjection') == row.get('verifiedReconstruction') == receipt
            and row['compilerTree'] == dict(files=files, compilerTreeSha256=tree,
                originalSha256=kit_source.PINS[prefix], transformations=kit_source.changes(prefix)),
            'Different projected compiler receipt ' + prefix)
    return receipt['archiveSha256']


def check_projections(packages, notices, platform, revision, projected):
    owners = set()
    if projected:
        for prefix in projection_keys(projected):
            if prefix in (kit_source.XML, kit_source.X11RB, kit_source.XKEYSYM) and platform.startswith('windows-'):
                continue
            key = ' v'.join(prefix.rsplit('-', 1))
            require(key in packages, 'Missing projected compiler package ' + key)
            projected_archive(prefix, packages[key], projected)
            owners.add(key)
    require({k for k, row in packages.items() if 'sourceProjection' in row} == owners,
            'Unexpected projection owners on ' + platform)
    checks = {KIT_REVIEW: owners, KIT_NOTICE: owners}
    for path, crates in {
        'xkeysym-credits.txt': {'xkeysym v0.2.1'},
        'x11rb-credits.txt': {'x11rb v0.13.2'},
        'pxfm-credits.txt': {'pxfm v0.1.30'},
        'vello-credits.txt': {'vello_common v0.2.0'},
        'samples-8.md': {'egui-wgpu v0.37.0', 'read-fonts v0.41.0'},
    }.items():
        checks['rust/audit/notices/' + path] = owners & crates
    if kit_source.X11RB in projection_keys(projected):
        tutorial = 'e64ed232132ff9d7ceaa43d9d24c6367b567108875ebd4948c7c5e66da1ab931'
        require('source-notices/' + tutorial + '.txt' not in notices
                and all(sha(data) != tutorial for data in notices.values() if len(data) == 296),
                'Retired X11 tutorial excerpt')
    for path, intended in checks.items():
        member = 'repository/' + path
        require({k for k, row in packages.items() if member in row['notices']} == intended,
                'Wrong projection notice owner for ' + path)
        if intended:
            raw = fiat.provenance.git('cat-file', 'blob', revision + ':' + path)
            require(notices.get(member) == raw and (path != KIT_REVIEW or sha(raw) == review_digest(projected)),
                    'Different source projection notice ' + path)
        else:
            require(member not in notices, 'Unexpected source projection notice ' + path)


def check_credits(credits, excerpts, packages, notices, platform):
    """A stored excerpt may belong to several Cargo rows or recur within one source file."""
    review = credit_digest(credits)
    expected, actual = Counter(), Counter()
    owners = credits.keys() - (LINUX_CREDITS if platform.startswith('windows-') else set())
    require((packages.keys() & credits.keys()) == owners, 'Different source credit owners on ' + platform)
    for key in owners:
        row = packages[key]
        require(row.get('archiveSha256') == credits[key]['archiveSha256'], 'Different source credit package ' + key)
        prefix = key.replace(' v', '-')
        if prefix in projection_keys(review):
            projected_archive(prefix, row, review)
        else:
            require(not row.get('verifiedReconstruction') and not row['compilerTree'].get('transformations')
                    and 'sourceProjection' not in row, 'Different source credit package ' + key)
        for path, spec in credits[key]['files'].items():
            for span in spec['ranges']:
                expected[key, path, spec['sha256'], span['start'], span['bytes'], span['sha256']] += 1
    for key, row in packages.items():
        for path, spec in row.get('sourceAttributions', {}).items():
            for span in spec['ranges']:
                if span['sha256'] in excerpts:
                    actual[key, path, spec['sha256'], span['start'], span['bytes'], span['sha256']] += 1
    require(actual == expected, 'Wrong source credit range or owner on ' + platform)
    # check_texts already binds each manifest row's member list to its attribution hashes.
    selected = {record[-1] for record in expected}
    for digest, block in excerpts.items():
        path = 'source-notices/' + digest + '.txt'
        if digest in selected:
            require(notices.get(path) == block, 'Different source credit bytes on ' + platform)
        else:
            require(path not in notices, 'Unexpected source credit bytes on ' + platform)
    return dict(inventorySha256=review, owners=len(owners), files=sum(len(credits[k]['files']) for k in owners),
                ranges=expected.total(), excerpts=len(selected))


def check_ring(files, row, notices, doc, revision, target):
    """Reconstruct the target selection and verify original and supplemental attributions separately."""
    rule = fiat.provenance.source_notices
    inputs = {path: sha(data) for path, data in files.items() if Path(path).suffix.lower() in rule.RING_INPUT_SUFFIXES}
    # ring's reviewed assembly recipe is selected by OS and CPU for both Windows ABIs.
    selection = rule.ring_targets(files['build.rs'], inputs)[target.replace('-gnullvm', '-msvc')]
    require(row['ringSourceInputs'] == inputs and row['ringTargetSelection'] == selection,
            'Wrong target-specific ring inputs for ' + target)
    metadata = fiat.metadata(fiat.RING, files, row, doc)
    evidence = fiat.notice_set(fiat.RING, files, row, notices, revision)
    grant = files[fiat.FIAT]
    require(b'AUTHORS file' in grant and AUTHORS in row['notices'] and sha(notices[AUTHORS]) == fiat.AUTHORS_SHA256,
            'Expected the separate Fiat attribution')
    return dict(crateSha256=metadata['crateSha256'], licenseSha256=sha(grant),
                crateAuthors=[p for p in sorted(files) if 'authors' in p.lower()],
                authorsSha256=sha(notices[AUTHORS]), authorsBytes=len(notices[AUTHORS]),
                generatedInputs=len(selection['generatedFrom']), attributedFiles=evidence['attributedFiles'])


def check_native(manifest, notices, doc, target, revision):
    """Match the Windows runtime texts to Git, and the static and import edges to the programs."""
    rows = [p for p in doc['packages'] if p['SPDXID'].startswith('SPDXRef-Native-')]
    if not target.endswith('-gnullvm'):
        require(not rows and 'nativeComponents' not in manifest, 'Unexpected Windows runtime inventory')
        return
    prefix = 'crates/' + native.crate_name(target) + '-0.52.6/'
    originals = {prefix + name: notices[prefix + name] for name in native.LICENSES}
    expected = native.add(originals, target, lambda p: fiat.provenance.git('cat-file', 'blob', revision + ':' + p))
    require(manifest.get('nativeComponents') == expected and len(rows) == len(expected)
            and all(notices.get(p) == data for p, data in originals.items()), 'Different Windows runtime notices')
    ident = fonts.elf_fonts.sbom.ident
    desktop, worker, _ = fonts.PROGRAMS[fonts.WINDOWS]
    edges = Counter()
    for name, info in expected.items():
        ref = ident('Native', name)
        row, = [p for p in rows if p['SPDXID'] == ref]
        require(row['name'] == name and row['licenseConcluded'] == info['licenseConcluded']
                and row['versionInfo'] == info['version'] and row['sourceInfo'] == info['source'],
                'Different native source or terms for ' + name)
        for exe in (desktop, worker):
            image = ident('Executable', exe)
            if name != 'windows-rs':
                edges[image, 'STATIC_LINK', ref] += 1
            elif exe == desktop or target.startswith('aarch64-'):
                edges[ref, 'BUILD_DEPENDENCY_OF', image] += 1
    actual = Counter((e['spdxElementId'], e['relationshipType'], e['relatedSpdxElement'])
                     for e in doc['relationships'] if e['spdxElementId'].startswith('SPDXRef-Native-')
                     or e['relatedSpdxElement'].startswith('SPDXRef-Native-'))
    require(edges == actual, 'Different Windows runtime relationships')


def check_texts(key, row, notices):
    """Tie each cited excerpt and Wayland grant to its retained text in this package."""
    names = set(row['notices'])
    require(names and len(names) == len(row['notices']) and names <= notices.keys(), 'Missing notice for ' + key)
    spans = {block['sha256'] for source in row.get('sourceAttributions', {}).values() for block in source['ranges']}
    excerpts = {f'source-notices/{digest}.txt': digest for digest in spans}
    require(excerpts == {p: notices[p] for p in names if p.startswith('source-notices/')},
            'Unmatched source excerpts for ' + key)
    grants = row.get('protocolGrants', {})
    require(grants.keys() == set(row.get('protocolXml', []))
            and all(xml in names and grant['text'] in names for xml, grant in grants.items()),
            'Unmatched protocol grant for ' + key)


def check_projected_shader(row, notices, review):
    """The replacement WGSL has a separate grant instead of an upstream attribution range."""
    projected_archive(kit_source.EGUI, row, review)
    change, = kit_source.changes(kit_source.EGUI)
    shaders = {change['path']: change['filtered_sha256'],
               'src/texture_copy.wgsl': 'b5f7873cceca89e13932ce8d32e487feed2124f414e9959fc7dbe4a5d33939c6'}
    grants = {
        'repository/rust/audit/notices/egui-MIT': '95ca92f5f8ea5231f1580b3a2a799e8260af3114b900e1def5355a7f44bcf60c',
        'repository/rust/audit/notices/samples-8.md': 'ee5142242b3f70b03753303010de1c4f620a01aa28fed4e75be3ce05d3c9932e',
    }
    require(row.get('reviewedTopLevelLicense') == 'MIT' and row.get('retainedShaderInputs') == shaders
            and not row.get('sourceAttributions') and not row.get('protocolGrants')
            and all(name in row['notices'] and notices.get(name) == digest for name, digest in grants.items()),
            'Unexpected projected shader or license evidence')


def cargo_rows(manifest, packages, *, review=True):
    """Match every Cargo identity and distinguish unmodified archives from private compiler trees."""
    cargo = [p for p in packages if p['SPDXID'].startswith('SPDXRef-Cargo-')]
    indexed = {p['name'] + ' v' + p['versionInfo']: p for p in cargo}
    require(len(cargo) == len(indexed) and indexed.keys() == manifest['packages'].keys(), 'Different Cargo identities')
    unresolved = {}
    for key, row in manifest['packages'].items():
        package = indexed[key]
        check_texts(key, row, manifest['notices'])
        require(all(package[f] == row[f] for f in ('licenseDeclared', 'licenseConcluded', 'sourceInfo')),
                'Different SPDX declaration for ' + key)
        if 'archiveSha256' in row:
            tree = row['compilerTree']
            private = tree.get('transformations') or row.get('verifiedReconstruction')
            expected = [] if private else msi.checksums(row['archiveSha256'])
            require(package.get('checksums', []) == expected
                    and package['downloadLocation'] == (UNKNOWN if private else row['upstreamArchive']),
                    'Inconsistent upstream or modified source for ' + key)
        if package['licenseConcluded'] == UNKNOWN:
            if key == 'egui-wgpu v0.37.0' and row.get('sourceProjection'):
                check_projected_shader(row, manifest['notices'], review)
            else:
                require(row.get('reviewedTopLevelLicense') and row.get('compilerTree') and row.get('archiveSha256')
                        and (row.get('sourceAttributions') or row.get('protocolGrants')),
                        'Missing open Cargo evidence for ' + key)
            unresolved[key] = row
    return unresolved


def manifest_row_sha256(row):
    """Hash the complete portable manifest record, including fields omitted from the worksheet."""
    return sha(json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode())


def modified_sources(packages):
    """Keep both forms of compiler source changes for each target, regardless of SPDX conclusion."""
    result = {}
    for key, row in packages.items():
        tree = row.get('compilerTree', {})
        # portable_notices.source_record embeds the reconstruction receipt in SPDX sourceInfo.
        # The GUI records have this receipt but no compilerTree.transformations list.
        _, marker, payload = row['sourceInfo'].partition(' with reviewed changes; ')
        if marker or 'verifiedReconstruction' in row:
            receipt = row.get('verifiedReconstruction')
            require(marker and isinstance(receipt, dict) and receipt
                    and payload == json.dumps(receipt, sort_keys=True, separators=(',', ':')),
                    'Different reconstruction in SPDX sourceInfo for ' + key)
        if not marker and not tree.get('transformations'):
            continue
        require(tree and row.get('archiveSha256')
                and tree.get('originalSha256', row['archiveSha256']) == row['archiveSha256'],
                'Different modified source archive for ' + key)
        evidence = dict(archiveSha256=row['archiveSha256'], compilerTree=tree,
                        licenseConcluded=row['licenseConcluded'], manifestRowSha256=manifest_row_sha256(row))
        if marker:
            evidence['verifiedReconstruction'] = row['verifiedReconstruction']
        result[key] = evidence
    return result


def inspect(raw, platform, revision, target, files, credits, excerpts, zbus):
    notices = members(raw)
    manifest_raw = notices['manifest.json']
    manifest = json.loads(manifest_raw)
    required, texts = zbus
    acknowledgement = check_zbus(manifest['packages'], notices, platform, required, texts)
    del notices['manifest.json']
    spdx = notices.pop('portable.spdx.json')
    doc = json.loads(spdx)
    title = flatpak.DESKTOP + '-' + platform
    require(notices.pop('NOTICE.txt').startswith(f'{title} at {revision}\n\n'.encode())
            and manifest['platform'] == platform and manifest['revision'] == revision
            and manifest['notices'] == {path: sha(data) for path, data in notices.items()},
            'Unexpected notice identity or digest for ' + platform)
    namespace = doc.pop('documentNamespace')
    body = (json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    name = f'{title}-{revision}'
    require(doc['name'] == name and doc['spdxVersion'] == 'SPDX-2.3'
            and doc['documentDescribes'] == ['SPDXRef-PortablePackage']
            and namespace == f'https://github.com/VoltKraft/immich-folder-watch/spdx/{name}-{sha(body)}',
            'Unexpected portable SPDX identity')
    fonts.elf_fonts.sbom.validate_references(doc)
    check_native(manifest, notices, doc, target, revision)
    review = projection_review(revision)
    rows = cargo_rows(manifest, doc['packages'], review=review)
    if filtered_kit(revision):
        check_base64(manifest['packages'], notices)
    if fiat.provenance.git('ls-tree', '--name-only', revision, '--', kit_fixtures.MARKER):
        check_fixture_notices(manifest['packages'], notices)
    check_projections(manifest['packages'], notices, platform, revision, review)
    ports = check_ports(revision, manifest['packages'], notices, platform)
    opened = Counter(p['SPDXID'].split('-')[1] for p in doc['packages'] if p['licenseConcluded'] == UNKNOWN)
    ring = check_ring(files, rows[RING], notices, doc, revision, target)
    summary = dict(noticesSha256=sha(raw), manifestSha256=sha(manifest_raw), spdxSha256=sha(spdx),
                   namespace=namespace, notices=len(notices), openPackages=opened, totalOpen=sum(opened.values()),
                   cargoPackages=len(manifest['packages']), ring=ring,
                   modifiedSources=modified_sources(manifest['packages']),
                   sourceAttributions=sum('sourceAttributions' in r for r in rows.values()),
                   protocolGrants=sum('protocolGrants' in r for r in rows.values()))
    if ports:
        summary['upstreamNotices'] = ports
    if required:
        summary['zbusAcknowledgement'] = acknowledgement
    if credits:
        summary['sourceCredits'] = check_credits(credits, excerpts, manifest['packages'], notices, platform)
        if summary['sourceCredits']['inventorySha256'] in fiat.provenance.REUSE_CREDIT_REVIEWS:
            summary['halfDep5Sha256'] = check_reuse(manifest['packages'], notices)
    return summary, (rows, manifest['notices'])


def compare(left, right):
    """Return differences between unresolved Cargo rows, rejecting unexplained evidence drift."""
    a, left_hashes = left
    b, right_hashes = right
    shared = a.keys() & b.keys()
    changes = {}
    for key in sorted(shared):
        fields = sorted(f for f in a[key].keys() | b[key].keys() if a[key].get(f) != b[key].get(f))
        require(not fields or (key == RING and fields == ['ringTargetSelection']), 'Different shared row ' + key)
        if fields:
            changes[key] = fields
        require(all(left_hashes[p] == right_hashes[p] for p in a[key]['notices']), 'Different shared notice ' + key)
    return dict(shared=len(shared), distinct=len(a.keys() | b.keys()), differences=changes,
                leftOnly=sorted(a.keys() - shared), rightOnly=sorted(b.keys() - shared))


def linux(archive, revision, arch, files, credits, excerpts, zbus):
    machine = 'x86_64' if arch == 'x64' else 'aarch64'
    suffix = machine if arch == 'x64' else machine + '-experimental'
    platform = 'linux-' + arch
    prefix = flatpak.DESKTOP + '-' + platform
    with ZipFile(archive('rust-portable-' + suffix)) as source:
        packed = source.read(prefix + '.tar.gz')
    with tarfile.open(fileobj=io.BytesIO(packed), mode='r:gz') as tar:
        item, = [m for m in tar if m.name == prefix + '/' + NOTICE]
        require(item.isfile() and item.size < 32 << 20, 'Unexpected portable notice member')
        raw = tar.extractfile(item).read()
    original = archive('rust-flatpak-' + suffix)
    bundle = original.parent.parent/('rust-flatpak-' + suffix)/(flatpak.DESKTOP + '.flatpak')
    with ZipFile(original) as source:
        facts = json.loads(source.read('build.json'))
    ref = f'app/{flatpak.APP}/{machine}/master'
    path = f'share/licenses/{flatpak.APP}/{NOTICE}'
    require(facts['ref'] == ref and facts['experimental'] is (arch != 'x64') and facts['revision'] == revision
            and facts['portableSha256'] == sha(packed) and facts['bundleSha256'] == digest(bundle)
            and facts['files'][path] == sha(raw), 'Different Flatpak receipt or portable notices')
    with tempfile.TemporaryDirectory(prefix='ifw-notices-', dir='/tmp') as tmp:
        env = dict(PATH='/usr/bin:/bin', LC_ALL='C', HOME=tmp, TMPDIR=tmp, XDG_RUNTIME_DIR=tmp,
                   FLATPAK_USER_DIR=tmp + '/user', FLATPAK_SYSTEM_DIR=tmp + '/system', FLATPAK_CONFIG_DIR=tmp + '/config')

        def run(*cmd):
            return subprocess.check_output(cmd, cwd=tmp, env=env, timeout=90)

        run('ostree', '--repo=repo', 'init', '--mode=archive')
        run('flatpak', 'build-import-bundle', '--no-update-summary', 'repo', bundle.resolve())
        require(run('ostree', '--repo=repo', 'rev-parse', ref).decode().strip() == facts['commit']
                and run('ostree', '--repo=repo', 'cat', ref, '/files/' + path) == raw,
                'Different Flatpak commit or installed notice archive')
    summary, common = inspect(raw, platform, revision, machine + '-unknown-linux-gnu', files, credits, excerpts, zbus)
    return dict(summary, portableSha256=sha(packed), bundleSha256=facts['bundleSha256'],
                experimental=facts['experimental'], commit=facts['commit']), common


# The pre-bind WiX variant adds the database check to verify_candidate.
# It retains the LLVM payload proofs and the nine reviewed file conclusions.
LLVM_MSI = {
    # Revision-qualified SPDX creators retain both LLVM application proofs.
    '5025700af759edcb80c703f617054a3ca0d165d608ee66de684b2382bdcee97b',
    '526f1a4bcc6fb4e7e3e01b9bc2166ba59afc479cb37aebc79cb2921d75008f90',
    '67f388ccdcbe3bd40b0c704c69f02ff137fc0590190f9bafee9bbd51157056f2',
}
PRE_DOCUMENT_REVIEW = 'ddebb1f8a463b4f15ee1e1e5607a3b80d85ac676a954e92f5cc4febfa2ec6ba2'
# The second revision shares the upgrade table checker with the fixture binder.
# The third verifies the compiler identity and creator for the private SDK.
# All three use the same installed-document evidence and SPDX decisions.
DOCUMENT_REVIEWS = {
    '870a78e191a687392539b8c5bedb1a19b1bf776bd1d223e9c1eda08bfb375ed7',
    '76ced956a04361cf3ad64185497d5ecab1a9c1967ec626d2a4d0fa7421dd8a7e',
    'c5b52635479a95b7eec6b235ce3d9e2a8ea6ad03e2b74a88268a741b7f27b36a',
}


def installer_licenses(installer, installed, revision, arch, evidence):
    """Choose the expected decisions from the candidate's generator, independently of its report."""
    path = 'tools/rust-qa/prototype/msi/inventory.py'
    recipe = sha(fiat.provenance.git('cat-file', 'blob', revision + ':' + path))
    require(recipe in {PRE_DOCUMENT_REVIEW, *LLVM_MSI, *DOCUMENT_REVIEWS}, 'Review changed MSI license inventory')
    expected = dict.fromkeys(msi.build.FILES, UNKNOWN)
    if recipe != PRE_DOCUMENT_REVIEW:
        documents = msi.portable_documents(revision, arch, installed)
        require(all(evidence.get(k) == v for k, v in documents.items()), 'Different MSI document evidence')
        expected.update({'LICENSE': 'LicenseRef-FSF-Verbatim', 'README.md': 'AGPL-3.0-only',
                         'REVISION.txt': 'NONE', 'SHA256SUMS': 'NONE'})
        text = fiat.provenance.git('cat-file', 'blob', revision + ':LICENSE')
        grants = installer.get('hasExtractedLicensingInfos', [])
        require(sha(text) == installed['LICENSE']['sha256'] and len(grants) == 1
                and grants[0]['licenseId'] == expected['LICENSE']
                and grants[0]['extractedText'] == evidence['documentGrant'] == '\n'.join(text.decode().splitlines()[4:6]),
                'Different FSF copying permission')
    if recipe in LLVM_MSI:
        proof = evidence.get('applications', {})
        package, = installer['packages']
        programs = {stem + '.exe' for stem in msi.build.EXES}
        records = {stem + '-compiler.json' for stem in msi.build.EXES}
        require(proof.get('target') == candidate.APPLICATION_TARGETS[arch]
                and proof.get('sha256') == {n: installed[n]['sha256'] for n in programs | records | {NOTICE}}
                and package.get('licenseDeclared') == 'AGPL-3.0-only'
                and package.get('licenseInfoFromFiles') == [UNKNOWN], 'Different MSI application evidence')
        expected.update(dict.fromkeys(records, 'NONE'))
        expected['Start-Immich-Folder-Watch.exe'] = 'AGPL-3.0-only'
    expected[msi.MESSAGE] = 'AGPL-3.0-only'
    rows = {r['fileName']: r for r in installer['files']}
    require(len(rows) == len(installer['files']) and expected.keys() == installed.keys(),
            'Unexpected MSI file inventory')
    for name, decision in expected.items():
        file = installed[name]
        path = './' + file['directory'] + '/' + name
        require(path in rows and rows[path]['licenseConcluded'] == decision
                and rows[path]['checksums'] == msi.checksums(file['sha256'], file['sha1']),
                'Different MSI file conclusion or digest for ' + name)
    opened = sum(row['licenseConcluded'] == UNKNOWN for row in rows.values())
    require(opened == list(expected.values()).count(UNKNOWN) and len(installer['packages']) == 1
            and installer['packages'][0]['licenseConcluded'] == UNKNOWN, 'Review changed MSI license conclusions')
    return opened


def windows(archive, revision, arch, files, credits, excerpts, zbus):
    suffix = arch if arch == 'x64' else arch + '-experimental'
    platform = 'windows-' + arch
    name = flatpak.DESKTOP + '-' + platform
    with ZipFile(archive('windows-payload-' + arch)) as source:
        packed = source.read(name + '.zip')
        message = sha(source.read('message-resource/' + msi.MESSAGE))
    original = archive('private-rust-msi-' + suffix)
    image = original.parent.parent/('private-rust-msi-' + suffix)/'prototype.msi'
    with ZipFile(original) as source:
        facts = json.loads(source.read('build.json'))
        companion = members(source.read('companion.zip'))
    target = fonts.application_target(platform, revision)
    require(facts['revision'] == revision and facts['architecture'] == arch and facts['experimental'] is (arch != 'x64')
            and facts.get('applicationTarget', facts['target']) == target
            and facts['target'] == candidate.TARGETS[arch] and facts['archiveSha256'] == sha(packed)
            and facts['sha256'] == facts['repeatedSha256'] == digest(image), 'Different MSI receipt')
    hashes, spdx = msi.portable_members(io.BytesIO(packed), facts)
    with ZipFile(io.BytesIO(packed)) as payload:
        raw = payload.read(name + '/' + NOTICE)
    require(spdx == companion['portable.spdx.json'], 'Different portable SPDX in MSI companion')
    installed = msi.cabinet_files(image, hashes | {msi.MESSAGE: message}, msi.product_directory(image, facts))
    inventory = json.loads(companion['inventory.json'])
    require(inventory['revision'] == revision and inventory['installed'] == installed
            and inventory['msiSha256'] == facts['sha256'] and inventory['portableSha256'] == sha(packed),
            'Different MSI inventory')
    summary, common = inspect(raw, platform, revision, target, files, credits, excerpts, zbus)
    installer = json.loads(companion['installer.spdx.json'])
    fonts.check_companion(installer, summary, installed)
    opened = installer_licenses(installer, installed, revision, arch, inventory['projectLicenseEvidence'])
    return dict(summary, portableSha256=sha(packed), msiSha256=facts['sha256'], experimental=facts['experimental'],
                installerSpdxSha256=sha(companion['installer.spdx.json']), installerFiles=len(installer['files']),
                openInstallerFiles=opened, openInstallerPackages=sum(
                    p['licenseConcluded'] == UNKNOWN for p in installer['packages'])), common


def worksheet(records):
    """Index the open rows for review while preserving each platform's actual inputs."""
    result = {}
    for platform, (rows, _) in records.items():
        for key, row in rows.items():
            record = result.setdefault(key, dict(archiveSha256=row['archiveSha256'],
                declared=row['licenseDeclared'], selected=row['reviewedTopLevelLicense'],
                notices=len(row['notices']), attributedSources=len(row.get('sourceAttributions', {})),
                protocolGrants=len(row.get('protocolGrants', {})), manifestRowSha256={}))
            record['manifestRowSha256'][platform] = manifest_row_sha256(row)
    return result


def review_sources(source, revision, records):
    """Trace every unresolved package to the original archive and each packaged fragment."""
    rows = {}
    hashes = {}
    for platform, (packages, notices) in records.items():
        for key, row in packages.items():
            entry = rows.setdefault(key, dict(archiveSha256=row['archiveSha256'], compilerTree=row['compilerTree'],
                selected=row['reviewedTopLevelLicense'], conclusion=row['licenseConcluded'],
                grants=row.get('protocolGrants', {}), notices={}, files={}, targets={}))
            entry['targets'][platform] = row.get('ringTargetSelection')
            for name in row['notices']:
                require(hashes.setdefault(name, notices[name]) == notices[name], 'Conflicting notice ' + name)
                entry['notices'][name] = notices[name]
    # The misc Wayland protocol refers to a license file supplied by the Plasma crate.
    # Resolve all paths against their actual source crate, independently of the referring row.
    original = {key.replace(' v', '-'): key for key in rows}
    require(len(original) == len(rows), 'Ambiguous crate names')
    projected = projection_review(revision) if original.keys() & kit_source.PINS.keys() else None
    members_by_crate = {prefix: {} for prefix in original}
    for path, digest_value in hashes.items():
        if path.startswith('crates/'):
            _, prefix, filename = path.split('/', 2)
            require(prefix in original, 'Unresolved crate notice ' + path)
            members_by_crate[prefix][filename] = digest_value
        elif path.startswith('repository/'):
            text = subprocess.check_output(['git', 'show', revision + ':' + path.removeprefix('repository/')],
                                           cwd=fonts.ROOT)
            require(sha(text) == digest_value, 'Different repository notice ' + path)
        else:
            require(path.startswith('source-notices/'), 'Unknown notice origin ' + path)
    found = set()
    with tarfile.open(source, 'r:') as kit:
        for member in kit:
            name = Path(member.name).name
            prefix = name.removesuffix('.crate')
            if not name.endswith('.crate') or prefix not in original:
                continue
            key = original[prefix]
            require(key not in found and member.isfile() and member.size < 32 << 20, 'Ambiguous input ' + key)
            found.add(key)
            raw = kit.extractfile(member).read()
            row = next(packages[key] for packages, _ in records.values() if key in packages)
            expected = rows[key]['archiveSha256']
            if prefix in projection_keys(projected):
                expected = projected_archive(prefix, row, projected)
                rows[key]['sourceProjection'] = row['sourceProjection']
            require(sha(raw) == expected, 'Different original crate ' + key)
            rows[key]['files'] = check_fragments(raw, prefix, members_by_crate[prefix],
                                                  row.get('sourceAttributions', {}), hashes)
    require(found == rows.keys(), 'Original source archives missing')
    return rows


def check_fragments(raw, prefix, direct, sources, hashes):
    """Check selected regular files in memory. Treat SPDX strings as observations, including examples."""
    wanted = direct.keys() | sources.keys()
    seen = set()
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r|gz') as archive:
        for member in archive:
            if not member.name.startswith(prefix + '/'):
                continue
            name = member.name[len(prefix) + 1:]
            if name not in wanted:
                continue
            require(name not in seen and member.isfile() and member.size <= 32 << 20,
                    'Unexpected source member ' + name)
            seen.add(name)
            content = archive.extractfile(member).read()
            if name in direct:
                require(sha(content) == direct[name], 'Different direct notice ' + name)
            if name in sources:
                excerpts = fiat.provenance.source_notices.excerpt_members(sources[name], content)
                require(excerpts and all(hashes[path] == sha(data) for path, data in excerpts.items()),
                        'Different packaged source excerpt ' + name)
                markers = {match.decode('utf-8', 'replace').strip() for data in excerpts.values()
                           for match in re.findall(rb'SPDX-License-Identifier:[ \t]*([^\r\n]+)', data)}
                files[name] = dict(sources[name], observedSpdxLines=sorted(markers))
    require(seen == wanted, 'Missing original notice or attributed source in ' + prefix)
    return files


def verify(verified, revision, *, file_review=False):
    """Read one authenticated local candidate set without installing or executing its programs."""
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected the full candidate revision')
    archive, used = originals(verified, revision)
    source = source_tar(archive('windows-x64-sources'))
    credits = reviewed_credits(revision)
    projected = projection_review(revision)
    supplied = credit_digest(credits)
    require(projected == (supplied if projection_keys(supplied) else None), 'Mixed credit and compiler inventories')
    files, excerpts = original_inputs(source, credits)
    required = zbus_required(revision)
    filtered = filtered_kit(revision)
    require(not filtered or required is None, 'Unexpected historical validation dependencies')
    fixtures = bool(fiat.provenance.git('ls-tree', '--name-only', revision, '--', kit_fixtures.MARKER))
    zbus = required, zbus_inputs(archive, source, required, projected=projected, filtered_base64=filtered,
                                 filtered_fixtures=fixtures)
    results, records = {}, {}
    for platform, reader in [('linux', linux), ('windows', windows)]:
        for arch in ['x64', 'arm64']:
            key = platform + '-' + arch
            results[key], records[key] = reader(archive, revision, arch, files, credits, excerpts, zbus)
    for linux_archive in (True, False):
        require(len({r['run'] for kind, r in used.items() if kind.startswith('rust-') == linux_archive}) == 1,
                'Mixed Actions runs for one operating system')
    comparisons = {a + '/' + b: compare(records[a], records[b]) for a, b in combinations(records, 2)}
    rows = worksheet(records)
    result = dict(revision=revision, archives=used, targets=results, comparisons=comparisons,
                  distinctOpenCargo=len(rows), openCargo=rows)
    if file_review:
        result['fileReview'] = review_sources(source, revision, records)
    if required is False:
        print('Verified historical absence of zbus-lockstep acknowledgement on all four targets', file=sys.stderr)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('verified', type=Path, help='Local verified.json beside archives and extracted packages')
    parser.add_argument('--file-review', action='store_true', help='Verify attributed files in the original crates')
    args = parser.parse_args()
    print(json.dumps(verify(args.verified, args.revision, file_review=args.file_review), indent=2, sort_keys=True))
