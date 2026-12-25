"""Reconstruct the notice containers and resolve generated records and Rust credit blocks at 6860e960."""
import argparse
from collections import defaultdict
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from zipfile import ZipFile, ZipInfo

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from application_licenses import HEADERS
from archive_rights import payload
from embedded_terms import font_names, fonts
from license_review import EDITOR, NOTICES, PROJECT, archive, digest, encode, require
from notice_collections import runtime
from notice_delta import GENERATED, RUNTIME
from notice_documents import GRANIT, font_notices, indexes
from paired_rights import CURRENT
from rebuild_imports import ROOT

# One-based positions in the pinned credit collection. The choice for a port
# and the terms of a verbatim document need not have the same scope.
BLOCKS = {
    'Rust copyright statement and MIT selection': [1],
    'complete Apache-2.0 alternative or required text': [2, 10, 15, 24],
    'MIT notices with the corresponding inputs': [3, 11, 12, 13, 16, 17, 18, 19, 21, 25, 27],
    'Rust index attributions including Unicode and LLVM': [4],
    'Unicode-3.0': [5],
    'compiler-builtins combined MIT and Apache-2.0 WITH LLVM-exception': [6],
    'libm MIT with separate file obligations': [7],
    'compiler-rt contributor list and original MIT and NCSA terms': [8, 9],
    '0BSD': [14],
    'memchr dual offer and Unlicense alternative': [20, 22],
    'miniz_oxide combined notice and zlib alternative': [23, 26],
    'probestack Rust header with both alternatives': [28],
    'SunPro including SunSoft variant': [29, 30, 32, 37],
    'CORE-MATH MIT and port credit': [31, 36],
    'LicenseRef-Sun-2004': [33, 38, 39],
    'Schultz BSD-2-Clause': [34, 35],
    'original memchr attribution with Rust MIT text': [40],
    'Crossbeam MIT': [41],
    'rust-dwarf Apache-2.0': [42],
}


def blocks(credit):
    # runtime() checks the full member, each block digest and all 96 path keys.
    sources = runtime(credit)['sources']
    choices = {n: title for title, numbers in BLOCKS.items() for n in numbers}
    grouped = defaultdict(list)
    for path, sha in sources.items():
        grouped[sha].append(path)
    require(set(choices) == set(range(1, len(grouped) + 1)) and len(choices) == sum(map(len, BLOCKS.values())),
            'Unreviewed or duplicate block')
    return [dict(number=i, sha256=sha, paths=paths, retain=choices[i])
            for i, (sha, paths) in enumerate(grouped.items(), 1)]


def rebuild(files):
    """Use a fresh central directory and no input order, timestamps or opaque ZIP fields."""
    out = BytesIO()
    with ZipFile(out, 'w') as package:
        for name in sorted(files):
            info = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            package.writestr(info, files[name])
    return out.getvalue()


def origins(manifest, files):
    owners = defaultdict(list)
    for scope in ('packages', 'nativeComponents'):
        for name, row in manifest[scope].items():
            for path in row['notices']:
                owners[path].append(name)
    for name, row in manifest['fonts'].items():
        owners[row['notice']].append(name)
    owned = set(owners)
    guide = files['NOTICE.txt'].decode()
    for path in re.findall(r'^repository/[^\n]+$', guide, re.M):
        owners[path.removesuffix('.')].append('guide')
    index = manifest['additionalSourceCredits']['path']
    require(index in guide, 'Missing credit index')
    owners[index].append('credit index')
    require(owners.keys() == files.keys() - GENERATED, 'Unaccounted member or uninstalled reference')
    return dict(linked=len(owned), furtherPaths=sorted(owners.keys() - owned),
                sharedPaths=sum(len(v) > 1 for v in owners.values()), linksSha256=digest(encode(owners)))


def granit(files, manifest, document):
    row = manifest['packages']['granit-parser v2.2.0']
    sha = digest(files[GRANIT])
    ref = 'LicenseRef-GranitParserNotice-' + sha
    expected = dict(licenseId=ref, name='GranitParserNotice', extractedText=files[GRANIT].decode())
    require(row['extractedLicenses'] == {ref: expected} and row['reviewedTopLevelLicense'] == 'MIT'
            and document['hasExtractedLicensingInfos'] == [expected], 'Different embedded Granit terms')
    source, = [p for p in document['packages'] if p['name'] == GRANIT]
    require(source['licenseConcluded'] == ref
            and source['checksums'] == [dict(algorithm='SHA256', checksumValue=sha)],
            'Different Granit notice record')
    return ref


def embedded(image, arch, manifest, document, files):
    positions = {k: image.find(bytes.fromhex(value)) for k, value in HEADERS.items()}
    located = fonts(image, arch, document['packages'], positions=positions)
    records = manifest['fonts']
    font_notices(files, records)
    for key, match in located.items():
        data = image[match['offset']:match['offset'] + match['size']]
        names = font_names(SimpleNamespace(name=key, read_bytes=lambda: data))
        record = records[key]
        require(record['assetSha256'] == match['sha256'] and names['0'] == [record['copyright']]
                and names['7'] == record['trademark'] and names['5'] == [record['version']],
                'Changed original copyright, mark or version')
    return {k: {field: v[field] for field in ('copyright', 'trademark', 'notice', 'assetSha256')}
            for k, v in records.items()}


def metadata(raw, arch, image):
    with archive(raw) as z:
        files = {name: z.read(name) for name in z.namelist()}
    require(raw == rebuild(files), 'Different ZIP structure or order')
    manifest = json.loads(files['manifest.json'])
    document = json.loads(files['portable.spdx.json'])
    for name, obj in [('manifest.json', manifest), ('portable.spdx.json', document)]:
        expected = (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + '\n').encode()
        require(files[name] == expected, 'Unexpected metadata formatting or duplicate key')
    require(manifest['revision'] == CURRENT and manifest['platform'] == 'windows-' + arch
            and manifest['notices'] == {k: digest(v) for k, v in files.items() if k not in GENERATED}
            and document['spdxVersion'] == 'SPDX-2.3' and document['dataLicense'] == 'CC0-1.0',
            'Unexpected archive or data license')
    context = indexes(files, manifest['packages'])['granit']
    return dict(noticesSha256=digest(raw), members=len(files), containerBytes=len(raw)-sum(map(len, files.values())),
                arrangement=origins(manifest, files), projectMaterial=PROJECT, spdxMetadata=document['dataLicense'],
                granitReference=granit(files, manifest, document), retainGranit=context['retain'],
                fontRecords=embedded(image, arch, manifest, document, files), runtimeBlocks=blocks(files[RUNTIME]))


def review(archives):
    pins = {k: v for v, k in (s.split() for s in (ROOT / 'docs/rust/candidate-6860e960.sha256').read_text().splitlines())}
    result = {}
    for arch in ('x64', 'arm64'):
        portable, facts = payload(archives, CURRENT, pins, arch)
        with archive(portable) as package:
            root = 'immich-folder-watch-windows-' + arch + '/'
            image = package.read(root + EDITOR)
            raw = package.read(root + NOTICES)
        result[arch] = dict(msiSha256=facts['msiSha256'], imageSha256=digest(image), **metadata(raw, arch, image))
    return dict(revision=CURRENT, distributionApproved=False, targets=result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    sys.stdout.buffer.write(encode(review(parser.parse_args().archives)))
