"""Recreate MSVC Job Notebook notices from the prepared GUI cache without fetching inputs."""
import json
from pathlib import Path
import sys
import tomllib

from notebook_receipt import WINDOWS_LOCK

QA = Path(__file__).resolve().parents[2]
ROOT = QA.parents[1]
PROFILE = QA / 'combined-profile'
_path = sys.path.copy()
try:
    sys.path[:0] = [str(PROFILE), str(QA / 'windows-imports'), str(QA / 'prototype')]
    import licenses
    import notices
    import source_notices
    from graphs import fingerprint
    from gui.startup import vendor
    from inputs import LIBRARY, WINDOWS_X64
    from gnullvm_notices import LICENSES
    from sources import kit_sources, source_profile
finally:
    sys.path[:] = _path

# Independent comparison against the 0caf8165 native MSVC notice archive.
# The 137 dependencies include four first-party libraries, excluding the executable.
MAPPING = '269cf85536397d51fd60515b3a32f0e7e357066a94f9d756ab3dda87f55ad541'
FILES = 'ec1c4c9653c1c5a2d2625adc031ed98768c494649cb77d99198a82f5e0d9102b'
LOCAL = {'desktop-lifecycle', 'desktop-platform-log', 'desktop-tray', 'safe-fs'}


def _package(item, caches, text, credit):
    name, version = item['name'], item['version']
    if name in LOCAL:
        # Unlike the upstream notices, the project LICENSE may have native checkout EOLs.
        return {'repository/LICENSE': (ROOT / 'LICENSE').read_bytes().replace(b'\r\n', b'\n')}
    prefix = name + '-' + version
    if name == WINDOWS_X64.crate:
        # Both ABIs share the two windows-rs texts. Verify the MSVC import library separately.
        library = 'lib/' + LIBRARY
        wanted = {**LICENSES, library: WINDOWS_X64.library_sha256}
        members = notices.crate_members(prefix, item['checksum'], wanted, caches)
        del members[f'crates/{prefix}/{library}']
        return members
    row = dict(name=name, version=version, notices={}, archiveSha256=item.get('checksum'))
    supplements = set(licenses.supplements(name))
    if name in licenses.UPSTREAM_NOTICES:
        supplements.update(licenses.UPSTREAM_NOTICES[name][4])
    if prefix in kit_sources.PINS:
        row['sourceProjection'] = dict(archiveSha256=kit_sources.DERIVED[prefix])
        supplements.update((licenses.KIT_NOTICE, licenses.KIT_REVIEW))
        if name in licenses.KIT_CREDITS:
            supplements.add(licenses.KIT_CREDITS[name])
    if name in text['trees']:
        row.update(reconstructedSource=True, compilerTree=text['trees'][name])
        if name == 'unicode-bidi':
            supplements.update(p for p in text['noticeFiles'] if p.startswith('rust/audit/notices/unicode-bidi-')
                               or p.endswith(('/ucd-readme.txt', '/Unicode-LICENSE.txt')))
    source_notices.inspect_package(row, caches, credit)
    attrs = row.get('sourceAttributions', {})
    if row.get('reconstructedSource'):
        members = {}
        for path, spans in attrs.items():
            data = (source_profile.SOURCES / name / path).read_bytes()
            members.update(source_notices.excerpt_members(spans, data))
    else:
        members = notices.crate_members(prefix, item['checksum'], row['notices'], caches, attrs,
                                        row.get('sourceProjection'))
    for path in supplements:
        members['repository/' + path] = (ROOT / path).read_bytes()
    return members


def collect(packages: set[str], caches: list[Path]) -> tuple[dict[str, list[str]], dict[str, bytes]]:
    """Supply non-root compiler package keys and directories containing the verified .crate files."""
    lock = (QA / 'desktop-consumer/Cargo.lock').read_bytes()
    notices.require(notices.sha(lock) == WINDOWS_LOCK, 'Different Notebook lockfile')
    locked = {p['name'] + ' v' + p['version']: p for p in tomllib.loads(lock.decode())['package']}
    notices.require(len(packages) == 137 and packages <= locked.keys() and 'job-notebook v0.0.0' not in packages
                    and 'windows_x86_64_msvc v0.52.6' in packages, 'Expected the MSVC x64 Notebook libraries')
    source_profile.validate()
    credits = json.loads((PROFILE / 'source-credits.json').read_bytes())
    text = json.loads((ROOT / 'rust/audit/gui-text-inputs.json').read_bytes())
    mapping, files = {}, {}
    for key in sorted(packages):
        members = _package(locked[key], caches, text, credits.get(key))
        mapping[key] = sorted(members)
        for path, data in members.items():
            notices.require(files.setdefault(path, data) == data, 'Conflicting Notebook notice ' + path)
    notices.require(fingerprint(mapping) == MAPPING, 'Different MSVC Notebook notice owners')
    notices.require(fingerprint({k: notices.sha(v) for k, v in files.items()}) == FILES,
                    'Different MSVC Notebook notices')
    return mapping, files
