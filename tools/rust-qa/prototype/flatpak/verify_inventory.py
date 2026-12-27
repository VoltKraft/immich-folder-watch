"""Audit an archived or rebuilt x64 Flatpak and its portable inputs without installation."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import runpy
import subprocess
import sys
import tarfile
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[4]
PINS = runpy.run_path(str(ROOT / 'tools/tests/linux_replay_pins.py'))
# Private builds have no Actions run, outer ZIP or service receipt.
LOCAL_OUTPUTS = {
    '55eead6822509b025979cf925052a50540d51928': (
        'cda7e99958a3f368952fcaa8c76f840131a8df6e4d39db553680849ed6e2d02a',
        '86b15ce8456c415ec9ce179b4798575a55acef9116d062942a43b02a29655ebd',
        '7b62c54ccea099f4ad49da845bb574e05df45c52cdb4502ed4d5b1e89400b4d9'),
    '239ac522b75e520faef213caf4c8eb60f67006d4': (
        '4568d3db1499fa158cc40fa754a79b794909a539683853a0215f12acd31eeab7',
        '4c0d17fd05ff5f035cebbda1bffbf0889cd31955a4ae0f5516ccb46751562380',
        '217532269f1acd85da573096998321f55778cedea2c7c99e479ca17eb2757eea'),
}
APP = 'io.github.voltkraft.immich-folder-watch'
REF = f'app/{APP}/x86_64/master'
TARGET = 'x86_64-unknown-linux-gnu'
DESKTOP = 'immich-folder-watch'
PROGRAMS = (DESKTOP, DESKTOP + '-worker')
PORTABLE = DESKTOP + '-linux-x64'
NOTICE = 'third-party-notices.zip'
POLICY = {
    'Application': dict(name=APP, runtime='org.freedesktop.Platform/x86_64/26.08',
                        sdk='org.freedesktop.Sdk/x86_64/26.08', command=DESKTOP),
    'Context': dict(shared='ipc;network;', sockets='wayland;x11;', devices='dri;'),
    'Session Bus Policy': {'org.kde.StatusNotifierWatcher': 'talk'},
}
METADATA = '\n'.join(f'[{section}]\n' + ''.join(f'{k}={v}\n' for k, v in values.items())
                     for section, values in POLICY.items()).encode()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def members(raw):
    """Read in memory only, retaining the distinction between absent and duplicate paths."""
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        rows = archive.infolist()
        require(len(rows) <= 4096 and sum(row.file_size for row in rows) <= 96 << 20, 'ZIP limit exceeded')
        result = {}
        for row in rows:
            name = row.filename
            path = PurePosixPath(name)
            require(name not in result and name == str(path) and not path.is_absolute()
                    and '..' not in path.parts and '\\' not in name and not row.is_dir()
                    and (row.external_attr >> 16) & 0o170000 in (0, 0o100000), 'Unexpected ZIP entry ' + name)
            result[name] = archive.read(row)
        return result


def pinned(revision, tar, receipt, bundle):
    expected = LOCAL_OUTPUTS[revision] if revision in LOCAL_OUTPUTS else PINS['OUTPUTS'][revision]
    require(tuple(map(sha, (tar, receipt, bundle))) == expected,
            'The portable, receipt or Flatpak differs from the independent replay pins')
    return tar, receipt, bundle


def inputs(archives, revision):
    require(revision not in LOCAL_OUTPUTS, 'Local build requires --rebuilt')
    pin = PINS['INPUTS'][revision]
    rows = (ROOT / 'docs/rust' / pin.manifest).read_text().splitlines()

    def original(kind, names):
        filename = f'rust-{kind}-x86_64-{revision}.zip'
        raw = (archives / filename).read_bytes()
        require([line for line in rows if line.endswith('  ' + filename)] == [sha(raw) + '  ' + filename],
                'Unexpected Actions archive ' + filename)
        files = members(raw)
        require(files.keys() == names, 'Unexpected archive contents ' + filename)
        return files

    bundle = DESKTOP + '.flatpak'
    portable = PORTABLE + '.tar.gz'
    packed = original('flatpak', {'build.json', bundle})
    tar = original('portable', {portable})[portable]
    return pinned(revision, tar, packed['build.json'], packed[bundle])


def unpack_portable(raw):
    expected = {*PROGRAMS, NOTICE, 'LICENSE', 'README.md', 'compiler.json', 'REVISION.txt', 'SHA256SUMS'}
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r|gz') as archive:
        for entry in archive:
            if entry.isdir() and entry.name == PORTABLE:
                continue
            name = entry.name.removeprefix(PORTABLE + '/')
            require(entry.isreg() and name in expected and entry.name == PORTABLE + '/' + name
                    and name not in files and entry.mode == (0o755 if name in PROGRAMS else 0o644),
                    'Unexpected portable entry ' + entry.name)
            files[name] = archive.extractfile(entry).read()
    require(files.keys() == expected, 'Incomplete portable payload')
    sums = ''.join(f'{sha(files[k])}  {k}\n' for k in sorted(expected - {'SHA256SUMS'}))
    require(files['SHA256SUMS'] == sums.encode(), 'Portable member digests differ')
    return files


def expected_files(files, blob):
    desktop = blob(f'packaging/flatpak/{APP}.desktop')
    require(desktop.count(b'\nExec=immich-folder-watch %U\n') == 1
            and desktop.count(b'\nStartupWMClass=immich-folder-watch\n') == 1, 'Review desktop entry changes')
    desktop = desktop.replace(b'\nExec=immich-folder-watch %U\n', b'\nExec=immich-folder-watch\n')
    desktop = desktop.replace(b'\nStartupWMClass=immich-folder-watch\n', f'\nStartupWMClass={APP}\n'.encode())
    exports = {f'share/applications/{APP}.desktop': desktop}
    for size, ext in [('scalable', 'svg'), ('512x512', 'png')]:
        icon = f'{size}/apps/{APP}.{ext}'
        exports['share/icons/hicolor/' + icon] = blob('packaging/flatpak/icons/' + icon)
    expected = {'/metadata': METADATA, **{'/files/bin/' + name: files[name] for name in PROGRAMS}}
    for name in ['LICENSE', NOTICE, 'REVISION.txt', 'compiler.json']:
        folder = 'licenses' if name in ('LICENSE', NOTICE) else 'doc'
        expected[f'/files/share/{folder}/{APP}/{name}'] = files[name]
    nested = members(files[NOTICE])
    if 'repository/rust/audit/notices/reconstructed-supplement.md' in nested:
        guide = nested['NOTICE.txt']
        lgpl = nested['crates/wayland-protocols-plasma-0.3.12/plasma-wayland-protocols/LICENSES/LGPL-2.1-or-later.txt']
        gpl = nested['repository/tools/rust-qa/storage-faults/windows-image/COPYING.dosfstools']
        require(b'KWin blur' in guide and b'LGPL-2.1-or-later' in guide and b'ports-supplement.md' in guide
                and sha(lgpl) == '1ccf09bf2f598308df4bed9cd8e9657dc5cd0973d2800318f2e241486e2edf3f'
                and sha(gpl) == '8ceb4b9ee5adedde47b31e975c1d90c73ad27b6b165a1dcd80c7c545eb65b903',
                'Different installed license evidence')
        directory = f'/files/share/licenses/{APP}/'
        expected[directory + 'NOTICE.txt'] = guide
        expected[directory + 'LGPL-2.1-or-later.txt'] = lgpl
        expected[directory + 'GPL-3.0.txt'] = gpl
    for prefix in ('/files/', '/export/'):
        expected.update({prefix + name: data for name, data in exports.items()})
    return expected


def check_tree(listing, read, expected):
    """Compare every OSTree path including directories, xattrs and exported copies."""
    entries = {}
    for path, data in expected.items():
        entries[path] = ('-00755' if path.startswith('/files/bin/') else '-00644', len(data))
        for parent in PurePosixPath(path).parents:
            entries[str(parent)] = ('d00755', 0)
    for line in listing.splitlines():
        # OSTree ls -X prints the GVariant type annotation for an empty xattr list.
        match = re.fullmatch(r'(\S+) 0 0 +(\d+) \{ @a\(ayay\) \[\] \} (/.*)', line)
        require(match, 'Unexpected OSTree attributes or owner')
        mode, size, path = match.groups()
        require(entries.pop(path, None) == (mode, int(size)), 'Unexpected member or mode ' + path)
    require(not entries, 'Missing OSTree entries')
    for path, data in expected.items():
        require(read(path) == data, 'Different OSTree contents ' + path)
    return {path: sha(data) for path, data in sorted(expected.items())}


def verify_notices(files, revision, compiler):
    nested = members(files[NOTICE])
    manifest = json.loads(nested.pop('manifest.json'))
    raw = nested.pop('portable.spdx.json')
    doc = json.loads(raw)
    require(nested.pop('NOTICE.txt').startswith(f'{PORTABLE} at {revision}\n\n'.encode())
            and manifest['platform'] == 'linux-x64' and manifest['revision'] == revision,
            'Wrong notice platform or revision')
    require(nested and manifest['notices'] == {k: sha(v) for k, v in nested.items()},
            'Nested notice digests differ')
    for package in manifest['packages'].values():
        require(package['notices'] and set(package['notices']) <= nested.keys(), 'Missing package attribution')
    # The producer hashes the canonical JSON before appending its namespace.
    namespace = doc.pop('documentNamespace')
    body = (json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    name = f'{PORTABLE}-{revision}'
    require(doc['spdxVersion'] == 'SPDX-2.3' and doc['name'] == name
            and namespace == f'https://github.com/VoltKraft/immich-folder-watch/spdx/{name}-{sha(body)}',
            'Unexpected SPDX identity or digest')
    packages = {p['SPDXID']: p for p in doc['packages']}
    edges = {(e['spdxElementId'], e['relationshipType'], e['relatedSpdxElement']) for e in doc['relationships']}
    root = 'SPDXRef-PortablePackage'
    require(len(packages) == len(doc['packages']) and doc['documentDescribes'] == [root]
            and packages[root]['versionInfo'] == revision
            and all(a in packages and b in packages for a, _, b in edges), 'Unresolved SPDX graph')
    images = {p['name']: p for p in packages.values() if p['primaryPackagePurpose'] == 'APPLICATION'}
    require(images.keys() == manifest['programs'].keys() == compiler['executables'].keys() == set(PROGRAMS),
            'Wrong program set')
    cargo = {p['name'] + ' v' + p['versionInfo']: p for p in packages.values()
             if p['SPDXID'].startswith('SPDXRef-Cargo-')}
    require(cargo.keys() == manifest['packages'].keys(), 'Unexpected SPDX Cargo inventory')
    for key, package in cargo.items():
        record = manifest['packages'][key]
        require(all(package[field] == record[field] for field in ('licenseDeclared', 'licenseConcluded', 'sourceInfo')),
                'SPDX source and notice manifest disagree for ' + key)
    compiled = set()
    for name, image in images.items():
        record = manifest['programs'][name]
        executable = files[name]
        units = compiler['compilerUnits'][name]
        roles = {}
        for unit in units['units']:
            roles.setdefault(unit['package'], set()).update(unit['compiledFor'])
        compiled.update(roles)
        require(record['cargo'] == {k: sorted(v) for k, v in roles.items()}
                and record['rootPackage'] == units['rootPackage'] and units['target'] == TARGET
                and units['binary'] == name and record['nativeBuildDirectives'] == units['nativeBuildDirectives']
                and record['imports'] == sorted(compiler['runtime'][name]['needed']), 'Compiler inputs differ for ' + name)
        related = {(a, relation, b) for a, relation, b in edges if image['SPDXID'] in (a, b)}
        linked = {packages[b]['name'] for a, relation, b in related if relation == 'DYNAMIC_LINK'}
        built = {a for a, relation, b in related if relation == 'BUILD_DEPENDENCY_OF'}
        require(linked == set(record['imports']) and units['rootPackage'] in roles
                and (image['SPDXID'], 'GENERATED_FROM', cargo[units['rootPackage']]['SPDXID']) in related
                and built == {cargo[k]['SPDXID'] for k in roles if k != units['rootPackage']},
                'SPDX program dependencies differ for ' + name)
        digest = sha(executable)
        require(executable[:7] == b'\x7fELF\x02\x01\x01' and executable[18:20] == b'\x3e\x00'
                and compiler['executables'][name] == {'mode': '0o755', 'sha256': digest}
                and record['sha256'] == digest and record['compilerReceipt'] == 'compiler.json'
                and record['compilerReceiptSha256'] == sha(files['compiler.json'])
                and image['versionInfo'] == revision and image['packageFileName'] == name
                and image['checksums'] == [{'algorithm': 'SHA256', 'checksumValue': digest}]
                and (root, 'CONTAINS', image['SPDXID']) in edges, 'Executable evidence differs for ' + name)
    require(compiled == manifest['packages'].keys(), 'Unmatched Cargo package')
    for font, record in manifest['fonts'].items():
        require(record['notice'] in nested and any(
            (images[DESKTOP]['SPDXID'], 'CONTAINS', p['SPDXID']) in edges and p['name'] == font
            and p['checksums'] == [{'algorithm': 'SHA256', 'checksumValue': record['assetSha256']}]
            for p in packages.values()), 'Font evidence differs for ' + font)
    return dict(spdxSha256=sha(raw), namespace=namespace, originalNotices=len(nested),
                cargoPackages=len(compiled), fonts=len(manifest['fonts']), spdxPackages=len(packages))


def verify(archives, revision, *, rebuilt=False):
    if rebuilt:
        paths = (archives / PINS[key] for key in ('ARCHIVE', 'RECEIPT', 'BUNDLE'))
        payload = pinned(revision, *(path.read_bytes() for path in paths))
        return verify_payload(revision, *payload, reject_critical=True)
    return verify_payload(revision, *inputs(archives, revision))


def import_bundle(work, env, *, reject_critical):
    cmd = ('flatpak', 'build-import-bundle', '--no-update-summary', 'repo', 'original.flatpak')
    if not reject_critical:
        subprocess.check_output(cmd, cwd=work, env=env, timeout=90)
        return
    try:
        result = subprocess.run(cmd, cwd=work, env=env, timeout=90, capture_output=True)
    except subprocess.TimeoutExpired as exc:
        sys.stderr.buffer.write(exc.stderr or b'')
        raise
    sys.stderr.buffer.write(result.stderr)
    result.check_returncode()
    require(not re.search(rb'\bCRITICAL\b', result.stderr), 'Flatpak import reported a CRITICAL diagnostic')


def verify_payload(revision, tar, receipt, bundle, *, reject_critical=False):
    """Check local build bytes or authenticated Actions members. The caller establishes provenance."""
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected full source revision')
    facts = json.loads(receipt)
    files = unpack_portable(tar)
    with tempfile.TemporaryDirectory(prefix='ifw-flatpak-audit-', dir='/tmp') as tmp:
        work = Path(tmp)
        env = dict(PATH='/usr/bin:/bin', LC_ALL='C', HOME=tmp, TMPDIR=tmp, XDG_RUNTIME_DIR=tmp,
                   FLATPAK_USER_DIR=tmp + '/user', FLATPAK_SYSTEM_DIR=tmp + '/system', FLATPAK_CONFIG_DIR=tmp + '/config',
                   GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null', GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='')

        def run(*cmd):
            return subprocess.check_output(cmd, cwd=work, env=env, timeout=90)

        def blob(path):
            return run('git', '--no-replace-objects', '-C', ROOT, 'show', revision + ':' + path)

        def ostree(*args):
            return run('ostree', '--repo=repo', *args)

        require(facts['ref'] == REF and facts['experimental'] is False and facts['revision'] == revision
                and facts['builderSha256'] == sha(blob('tools/rust-qa/prototype/flatpak/build.py'))
                and facts['portableSha256'] == sha(tar) and facts['bundleSha256'] == sha(bundle)
                and facts['bundleBytes'] == len(bundle) and facts['metadata'] == POLICY
                and facts['metadataSha256'] == sha(METADATA), 'Unexpected build receipt or runtime policy')
        compiler = json.loads(files['compiler.json'])
        require(files['LICENSE'] == blob('LICENSE') and files['REVISION.txt'] == (revision + '\n').encode()
                and compiler['revision'] == revision and compiler['profile'] == 'release' and compiler['target'] == TARGET
                and compiler['locks'] == {k: sha(blob('rust/' + k)) for k in ('Cargo.lock', 'desktop/Cargo.lock')},
                'Unexpected portable source or compiler record')
        expected = expected_files(files, blob)
        (work/'original.flatpak').write_bytes(bundle)
        ostree('init', '--mode=archive')
        import_bundle(work, env, reject_critical=reject_critical)
        require(ostree('refs').decode().splitlines() == [REF]
                and ostree('rev-parse', REF).decode().strip() == facts['commit'], 'Unexpected imported ref or commit')
        ostree('fsck', '--quiet')
        tree = check_tree(ostree('ls', '-R', '-X', REF).decode(), lambda p: ostree('cat', REF, p), expected)
        require(facts['files'] == {p[7:]: digest for p, digest in tree.items() if p.startswith('/files/')},
                'Imported file hashes differ from the build receipt')
        for name in PROGRAMS:
            (work/name).write_bytes(files[name])
            dynamic = run('readelf', '-d', name).decode()
            needed = sorted(re.findall(r'\(NEEDED\).*?\[([^\]]+)\]', dynamic))
            require(needed and needed == sorted(compiler['runtime'][name]['needed']), 'Different ELF imports for ' + name)
        notices = verify_notices(files, revision, compiler)
        return dict(revision=revision, ref=REF, commit=facts['commit'], bundleSha256=sha(bundle),
                    portableSha256=sha(tar), receiptSha256=sha(receipt), metadata=POLICY, files=tree, notices=notices)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path, help='Directory with both original Actions ZIPs or rebuilt outputs')
    parser.add_argument('--revision', required=True, choices=(*PINS['OUTPUTS'], *LOCAL_OUTPUTS))
    parser.add_argument('--rebuilt', action='store_true',
                        help='Read portable/ and flatpak/ directly and reject CRITICAL import diagnostics')
    args = parser.parse_args()
    print(json.dumps(verify(args.archives, args.revision, rebuilt=args.rebuilt), indent=2, sort_keys=True))
