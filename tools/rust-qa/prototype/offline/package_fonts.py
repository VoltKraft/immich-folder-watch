"""Locate the five reviewed font originals in a private x64 Flatpak and MSI."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tarfile
import tempfile
from zipfile import ZipFile

QA = Path(__file__).resolve().parents[2]
ROOT = QA.parents[1]
# Use the binary readers, not the historical development executables or their receipts.
search = sys.path[:]
try:
    sys.path[:0] = [str(QA / path) for path in ('prototype/msi', 'prototype/flatpak',
                                                'combined-profile/ordinary/windows')]
    sys.path.insert(0, str(QA/'prototype'))
    from package import application_target
    import inventory as msi
    import verify_inventory as flatpak
    from verify_inventory import members, require, sha
    import pe_fonts
    import elf_fonts
finally:
    sys.path[:] = search

DESKTOP = flatpak.DESKTOP
NOTICE = flatpak.NOTICE
WINDOWS = 'windows-x64'
LINUX = 'linux-x64'
TARGET = 'x86_64-pc-windows-msvc'
PROGRAMS = {LINUX: flatpak.PROGRAMS, WINDOWS: (DESKTOP + '.exe', DESKTOP + '-worker.exe',
                                               'Start-Immich-Folder-Watch.exe')}
BASE = {'NotoSans-Regular.ttf', 'NotoSansMono-Regular.ttf'}
EXTRA = {'NotoSansArabic-Regular.ttf', 'NotoSansCJKjp-Regular.otf', 'NotoSansSymbols2-Regular.ttf'}


def originals(revision, supplied=None):
    def blob(path):
        return subprocess.check_output(['git', '--no-replace-objects', '-C', ROOT, 'show', revision + ':' + path],
                                       env=dict(PATH='/usr/bin:/bin', GIT_CONFIG_NOSYSTEM='1',
                                                GIT_CONFIG_GLOBAL='/dev/null', GIT_NO_LAZY_FETCH='1',
                                                GIT_ALLOW_PROTOCOL=''), timeout=30)

    gui = json.loads(blob('rust/audit/gui-inputs.json'))['files']
    base = {Path(r['path']).name: r for r in gui if r['path'].endswith(('.ttf', '.otf'))}
    text = json.loads(blob('rust/audit/gui-text-inputs.json'))
    require(base.keys() == BASE and text['fonts'].keys() == EXTRA, 'Review changed font set')
    read_names = runpy.run_path(str(QA / 'font-coverage/inputs.py'))['font_names']
    fonts, records, notices = {}, {}, {}
    with tempfile.TemporaryDirectory(prefix='ifw-fonts-', dir='/tmp') as tmp:
        for name, row in (base | text['fonts']).items():
            if name in BASE:
                require(row['path'] == 'assets/fonts/' + name, 'Unexpected base font path')
                data = blob('rust/' + row['path'])
            else:
                data = (QA/'gui/artifacts/fonts'/name).read_bytes() if supplied is None else supplied[name]
                require(len(data) == row['bytes'], 'Incorrect fallback size ' + name)
            require(sha(data) == row['sha256'], 'Incorrect original ' + name)
            fonts[name] = data
            # Decode the exact authenticated bytes, never a later read of a cache path.
            path = Path(tmp)/name
            path.write_bytes(data)
            names = read_names(path)
            if name in EXTRA:
                require((names['0'], names['5'], names['7']) ==
                        (row['copyright'], [row['version']], row['trademark']), 'Font metadata differs ' + name)
            notice = 'rust/assets/fonts/' + ('OFL-CJK-1.1.txt' if name.endswith('.otf') else 'OFL-1.1.txt')
            raw = blob(notice)
            require(row.get('notice', 'OFL-1.1.txt') == Path(notice).name
                    and sha(raw) == text['noticeFiles'][notice], 'Changed original notice ' + name)
            notices['repository/' + notice] = raw
            records[name] = dict(assetSha256=sha(data), source=row['source'] if name in BASE else row['url'],
                                 notice='repository/' + notice, license='OFL-1.1', version='\n'.join(names['5']),
                                 copyright='\n'.join(names['0']), trademark=names['7'])
    return fonts, records, notices


def locate(platform, files, fonts):
    desktop, *others = PROGRAMS[platform]
    for name in others:
        require(not any(raw in files[name] for raw in fonts.values()), 'Unexpected font in ' + name)
    image = files[desktop]
    if platform == WINDOWS:
        return pe_fonts.locate(image, pe_fonts.MACHINES[TARGET], fonts)
    segments = elf_fonts.load_segments(image, flatpak.TARGET)
    result = {}
    for name, raw in fonts.items():
        hits = elf_fonts.occurrences(image, raw, segments)
        require(len(hits) == 1 and len(hits[0]['loadSegments']) == 1
                and image.find(raw) == hits[0]['fileOffset'] and image.find(raw, hits[0]['fileOffset'] + 1) == -1,
                'Expected one complete font in one read-only load segment ' + name)
        result[name] = hits[0]
    return result


def checksum(digest):
    return dict(algorithm='SHA256', checksumValue=digest)


def check_fonts(manifest, doc, nested, records, notices, desktop_id):
    require(manifest['fonts'] == records, 'Original font metadata differs')
    for path, raw in notices.items():
        require(nested.get(path) == raw and manifest['notices'].get(path) == sha(raw),
                'Different original notice ' + path)
    rows = [p for p in doc['packages'] if p['SPDXID'].startswith('SPDXRef-Font-')
            or p['name'].lower().endswith(('.ttf', '.otf'))]
    require(len(rows) == len(records) and {p['name'] for p in rows} == records.keys(), 'Unexpected SPDX fonts')
    for row in rows:
        name = row['name']
        record = records[name]
        ref = elf_fonts.sbom.ident('Font', name)
        require(row['SPDXID'] == ref and row['checksums'] == [checksum(record['assetSha256'])]
                and row['sourceInfo'] == record['source'] and row['versionInfo'] == record['version']
                and row['copyrightText'] == record['copyright']
                and row['licenseConcluded'] == row['licenseDeclared'] == record['license'],
                'SPDX font source differs ' + name)
        edges = [(e['spdxElementId'], e['relationshipType'], e['relatedSpdxElement']) for e in doc['relationships']
                 if ref in (e['spdxElementId'], e['relatedSpdxElement'])]
        require(edges == [(desktop_id, 'CONTAINS', ref)], 'Wrong SPDX font owner ' + name)


def inspect(platform, files, revision, inputs):
    fonts, records, notices = inputs
    nested = members(files[NOTICE])
    manifest = json.loads(nested['manifest.json'])
    raw = nested['portable.spdx.json']
    doc = json.loads(raw)
    namespace = doc.pop('documentNamespace')
    body = (json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    title = f'{DESKTOP}-{platform}-{revision}'
    require(manifest['platform'] == platform and manifest['revision'] == revision and doc['name'] == title
            and doc['documentDescribes'] == ['SPDXRef-PortablePackage'] and doc['spdxVersion'] == 'SPDX-2.3'
            and namespace == f'https://github.com/VoltKraft/immich-folder-watch/spdx/{title}-{sha(body)}',
            'Unexpected portable SPDX identity')
    rows = doc['packages']
    require(len({p['SPDXID'] for p in rows}) == len(rows), 'Duplicate SPDX identity')
    programs = PROGRAMS[platform]
    apps = [p for p in rows if p['primaryPackagePurpose'] == 'APPLICATION']
    require(len(apps) == len(programs) and {p['name'] for p in apps} == manifest['programs'].keys() == set(programs),
            'Wrong program set')
    target = application_target(platform, revision)
    for app in apps:
        name = app['name']
        program = manifest['programs'][name]
        receipt = Path(name).stem + '-compiler.json' if platform == WINDOWS else 'compiler.json'
        compiler = json.loads(files[receipt])
        if platform == WINDOWS:
            digest = compiler['executableSha256' if name == programs[0] else 'sha256'].lower()
        else:
            digest = compiler['executables'][name]['sha256']
        edge = dict(spdxElementId='SPDXRef-PortablePackage', relationshipType='CONTAINS',
                    relatedSpdxElement=app['SPDXID'])
        expected = TARGET if platform == WINDOWS and name == programs[2] else target
        require(compiler['target'] == expected
                and compiler['revision'] == revision == app['versionInfo'] and app['packageFileName'] == name
                and program['compilerReceipt'] == receipt and program['compilerReceiptSha256'] == sha(files[receipt])
                and digest == sha(files[name]) == program['sha256'] and app['checksums'] == [checksum(digest)]
                and doc['relationships'].count(edge) == 1
                and app['SPDXID'] == elf_fonts.sbom.ident('Executable', name), 'Wrong inventoried image ' + name)
    check_fonts(manifest, doc, nested, records, notices, elf_fonts.sbom.ident('Executable', programs[0]))
    return dict(programs={n: sha(files[n]) for n in programs}, matches=locate(platform, files, fonts),
                noticesSha256=sha(files[NOTICE]), spdxSha256=sha(raw), namespace=namespace)


def check_companion(doc, result, installed):
    require(doc['externalDocumentRefs'] == [dict(externalDocumentId='DocumentRef-Portable',
            checksum=checksum(result['spdxSha256']), spdxDocument=result['namespace'])]
            and dict(spdxElementId='SPDXRef-Installer', relationshipType='GENERATED_FROM',
                     relatedSpdxElement='DocumentRef-Portable:SPDXRef-PortablePackage') in doc['relationships'],
            'MSI companion refers to a different portable SPDX')
    for name in (*PROGRAMS[WINDOWS], NOTICE):
        source = installed[name]
        path = './' + source['directory'] + '/' + name
        matching = [f for f in doc['files'] if f['fileName'] == path]
        require(len(matching) == 1 and matching[0]['checksums'] == msi.checksums(source['sha256'], source['sha1'])
                and dict(spdxElementId='SPDXRef-Installer', relationshipType='CONTAINS',
                         relatedSpdxElement=matching[0]['SPDXID']) in doc['relationships'],
                'MSI file attribution changed ' + name)


def windows(original, revision, inputs):
    payload = original('windows-payload-x64')
    installer = original('private-rust-msi-x64')
    facts = json.loads(installer['build.json'])
    portable = payload[DESKTOP + '-' + WINDOWS + '.zip']
    package = json.loads(payload['windows-package.json'])
    image = installer['prototype.msi']
    require(facts['architecture'] == 'x64' and facts['target'] == TARGET and facts['experimental'] is False
            and facts.get('applicationTarget', TARGET) == application_target(WINDOWS, revision)
            and facts['revision'] == package['revision'] == revision
            and facts['sha256'] == facts['repeatedSha256'] == sha(image)
            and facts['archiveSha256'] == package['packageSha256'] == package['repeatSha256'] == sha(portable),
            'MSI and portable inputs disagree')
    prefix = DESKTOP + '-' + WINDOWS + '/'
    packed = members(portable)
    require(all(path.startswith(prefix) for path in packed), 'Unexpected Windows archive prefix')
    files = {path.removeprefix(prefix): data for path, data in packed.items()}
    digests = {name: sha(data) for name, data in files.items()}
    require(digests == facts['files'] and package['entries'] == {n: h for n, h in digests.items() if n != 'SHA256SUMS'}
            and {n for n in files if n.lower().endswith('.exe')} == set(PROGRAMS[WINDOWS]), 'Wrong MSI payload')
    digests[msi.MESSAGE] = sha(payload['message-resource/' + msi.MESSAGE])
    with tempfile.TemporaryDirectory(prefix='ifw-font-msi-', dir='/tmp') as tmp:
        path = Path(tmp)/'prototype.msi'
        path.write_bytes(image)
        installed = msi.cabinet_files(path, digests, msi.product_directory(path, facts))
    result = inspect(WINDOWS, files, revision, inputs)
    companion = members(installer['companion.zip'])
    inventory = json.loads(companion['inventory.json'])
    require(inventory['revision'] == revision and inventory['installed'] == installed
            and inventory['msiSha256'] == sha(image) and inventory['portableSha256'] == sha(portable)
            and package['inventory'] == dict(sha256=result['spdxSha256'], boundPrograms=result['programs'])
            and sha(companion['portable.spdx.json']) == result['spdxSha256'],
            'MSI companion differs from installed inventory')
    check_companion(json.loads(companion['installer.spdx.json']), result, installed)
    return dict(result, msiSha256=sha(image), companionSha256=sha(installer['companion.zip']),
                portableSha256=sha(portable))


def authenticated(path, checksums):
    raw = path.read_bytes()
    digest = sha(raw)
    require([line for line in checksums if line.endswith('  ' + path.name)] == [digest + '  ' + path.name],
            'Unexpected Actions archive ' + path.name)
    return digest, members(raw)


def imported(verified, expected, revision):
    """Use only the original full import, independently authenticated outside the download directory."""
    saved = sys.path[:]
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import candidate_receipt
        import recipient_outputs
    finally:
        sys.path[:] = saved
    raw = recipient_outputs.checked(verified, expected)
    records = json.loads(raw, object_pairs_hook=recipient_outputs.unique)
    require(candidate_receipt.complete(records, revision) and candidate_receipt.PROJECT in records,
            'Expected the complete current candidate')
    checksums = []
    for kind, row in records.items():
        name = f'{kind}-{revision}.zip'
        require(row['archive'] == name and re.fullmatch('[a-f0-9]{64}', row['sha256']), 'Different archive identity')
        checksums.append(row['sha256'] + '  ' + name)
    manifest = ROOT / 'docs/rust' / f'candidate-{revision[:8]}.sha256'
    if manifest.exists():
        require(sorted(manifest.read_text().splitlines()) == sorted(checksums), 'Different repository manifest')
    return checksums


def delivered_fonts(source):
    """Read the three fallback files without installing fonts or extracting other inputs."""
    prefix = 'artifacts/rust/gui-source-inputs/'
    names = {prefix + name for name in EXTRA}
    result = {}
    with tarfile.open(fileobj=source, mode='r|') as inputs:
        for item in inputs:
            if item.name in names:
                name = item.name.removeprefix(prefix)
                require(name not in result and item.isfile() and 0 < item.size <= 20 << 20,
                        'Unexpected fallback font entry')
                result[name] = inputs.extractfile(item).read()
    require(result.keys() == EXTRA, 'Incomplete source fonts')
    return result


def current_linux(original):
    portable = original('rust-portable-x86_64')
    flat = original('rust-flatpak-x86_64')
    name, bundle = flatpak.PORTABLE + '.tar.gz', DESKTOP + '.flatpak'
    require(portable.keys() == {name, 'SOURCE.txt'} and flat.keys() == {bundle, 'build.json', 'SOURCE.txt'}
            and portable['SOURCE.txt'] == flat['SOURCE.txt'] and portable['SOURCE.txt'],
            'Unexpected Linux source attachments')
    return portable[name], flat['build.json'], flat[bundle]


def verify(archives, revision, verified=None, verified_sha256=None):
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected the full product revision')
    if revision in flatpak.PINS['OUTPUTS']:
        require(verified is None and verified_sha256 is None, 'Use the historical replay pins')
        pin = flatpak.PINS['INPUTS'][revision]
        manifest = (ROOT / 'docs/rust' / pin.manifest).read_bytes()
        checksums = manifest.decode().splitlines()
        provenance = dict(checksumManifestSha256=sha(manifest))
    else:
        require(verified and verified_sha256, 'Supply verified.json and its authenticated SHA-256')
        checksums = imported(verified, verified_sha256, revision)
        provenance = dict(verifiedSha256=verified_sha256)
    sources = {}

    def original(kind):
        name = f'{kind}-{revision}.zip'
        sources[name], contents = authenticated(archives/name, checksums)
        return contents

    if verified is None:
        inputs = originals(revision)
        tree = flatpak.verify(archives, revision)
        tar = original('rust-portable-x86_64')[flatpak.PORTABLE + '.tar.gz']
        bundle = original('rust-flatpak-x86_64')[DESKTOP + '.flatpak']
    else:
        name = f'rust-linux-inputs-x86_64-{revision}.zip'
        with (archives / name).open('rb') as stream:
            sources[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
            require(sources[name] + '  ' + name in checksums, 'Different Linux font source ZIP')
            stream.seek(0)
            with ZipFile(stream) as archive:
                require(archive.namelist().count('candidate/originals.tar') == 1, 'Expected one source TAR')
                with archive.open('candidate/originals.tar') as source:
                    inputs = originals(revision, delivered_fonts(source))
        tar, receipt, bundle = current_linux(original)
        tree = flatpak.verify_payload(revision, tar, receipt, bundle, reject_critical=True)
    require(tree['portableSha256'] == sha(tar) and tree['bundleSha256'] == sha(bundle), 'Different Flatpak inputs')
    linux = inspect(LINUX, flatpak.unpack_portable(tar), revision, inputs)
    windows_result = windows(original, revision, inputs)
    fonts, records, notices = inputs
    return dict(revision=revision, archives=sources, **provenance,
                originals={name: dict(row, bytes=len(fonts[name]), noticeSha256=sha(notices[row['notice']]))
                           for name, row in records.items()},
                linux=dict(linux, ostreeCommit=tree['commit'], bundleSha256=sha(bundle), portableSha256=sha(tar)),
                windows=windows_result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--verified', type=Path, help='verified.json from the full current import')
    parser.add_argument('--verified-sha256', help='Separately authenticated verified.json SHA-256')
    parser.add_argument('archives', type=Path, help='Original x64 program ZIPs and, for new imports, the Linux input ZIP')
    args = parser.parse_args()
    print(json.dumps(verify(**vars(args)), indent=2, sort_keys=True))
