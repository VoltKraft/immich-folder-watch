"""Read the SPDX ranges with spdx-tools and compare against actual MSI cabinet bytes on Linux."""
import argparse
from collections import Counter
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import original
from inventory import GUARD_STREAM, MESSAGE, stream, table
from license_review import EDITOR, NOTICES, PROJECT, STARTER, UNKNOWN, WORKER, archive, checked, digest, require
from paired_rights import CURRENT
from rebuild_imports import ROOT

SCHEMA = '4126dc29f15e92feec92e9622f4939131ad58b125d6f578aa93e980a6e6f3212'
DOCUMENTS = {
    'x64': 'bc66e5ec5b861fcf3309b1380d5454636b486ca2fe27219b7ac7f16431f658bf',
    'arm64': '2d55d6c6da5829cc111400fb4197cfeab0861eefa420479e664053a22f1f3ff5',
}
OBLIGATIONS = {
    'x64': '471c398007c5a1244cb0b8a710eb5c4c49f16eb0ac065084203d794cafac6710',
    'arm64': '1a176d20a535eb46eb4863fc85af9c4d97c58bd6703fb356183e655a9623d05b',
}
REVISIONS = {'6860e960': CURRENT, 'e2845a6c': 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'}
DECISIONS = {
    '6860e960': {'x64': 'a830047f4d3235379811b8310eb55320722b30b80ffdd6eefa19cd8386102ad6',
                 'arm64': '9e56a8c58c886adf82115dc7883f98cf71885a884e3d1618c0e79a1f3e000126'},
    'e2845a6c': {'x64': '11aae9c8d7898542c68293319abfa8268a7abd82d656be858c45dc775f16c3db',
                 'arm64': '701ca9c89faa436480df3aab21653ae61399d1591df84e1f80073619ba657489'},
}


def reviewed_input(path, arch, *, obligations=False, decisions=None):
    # Byte ranges alone do not authenticate the decisions or attribution.
    require(not (obligations and decisions), 'Select only one supplement')
    pins = DECISIONS[decisions] if decisions else OBLIGATIONS if obligations else DOCUMENTS
    return json.loads(checked(path, pins[arch]))


def file_terms(arch):
    """Reconstruct the reviewed sets independently of the supplement generator."""
    require(arch in ('x64', 'arm64'), 'Unexpected decision target')
    common = {PROJECT, 'MIT', 'Apache-2.0', '(Apache-2.0 WITH LLVM-exception)', 'BSD-2-Clause',
              'BSD-3-Clause', 'ISC', 'SunPro', 'LicenseRef-Sun-2004', 'Unicode-3.0', 'ZPL-2.1',
              'LicenseRef-MinGW-w64-pseudo-reloc'}
    formatting = {'LicenseRef-MinGW-w64-Marshall', 'SMLNJ'}
    programs = common | {'LicenseRef-MinGW-w64-PD'}
    if arch == 'x64':
        programs.update(formatting)
    graphics = {'0BSD', 'BSL-1.0', 'CC-BY-4.0', 'CC0-1.0', 'FTL', 'LicenseRef-HarfBuzz-Old-MIT',
                'LicenseRef-Pomax', 'LicenseRef-W3C-2023', 'NCSA', 'OFL-1.1', 'Unlicense', 'W3C-20150513', 'Zlib'}
    worker = {'ICU', 'LicenseRef-untrusted-0.9.0', 'LicenseRef-webpki-plural', 'blessing'}
    notices = common | formatting | graphics | worker | {
        'BSD-2-Clause-Views', 'CC-BY-3.0', 'IJG', 'LicenseRef-FSF-Verbatim', 'LicenseRef-Fossil-BSD2',
        'LicenseRef-GranitParserNotice-1af262e6647807eecaec988ecf2b783fb8fdbdecba396d582c1aab90615f6845',
        'LicenseRef-MinGW-Disclaimer-PD', 'LicenseRef-Private-Octopus', 'LicenseRef-RFC6125-Excerpt',
        'LicenseRef-RFC7230-Excerpt', 'LicenseRef-WHATWG-HTML-2009', 'LicenseRef-XCB-Protocol', 'libpng-2.0',
    }
    worker.add('LicenseRef-ring-public-domain')
    if arch == 'arm64':
        worker.add('LicenseRef-CryptoPP-public-domain')
    factual = {'REVISION.txt', 'SHA256SUMS'} | {n.removesuffix('.exe') + '-compiler.json'
                                               for n in (STARTER, EDITOR, WORKER)}
    return {**{n: {'NONE'} for n in factual}, **{n: {PROJECT} for n in (GUARD_STREAM, MESSAGE, STARTER, 'README.md')},
            'LICENSE': {'LicenseRef-FSF-Verbatim'}, EDITOR: programs | graphics, WORKER: programs | worker,
            NOTICES: notices}


def check_expression(expression, expected, scope):
    # These reviews select conjunctions only. Keep the LLVM exception attached to Apache.
    terms = (expression or '').split(' AND ')
    require(len(terms) == len(expected) and set(terms) == expected, 'Unexpected license terms for ' + scope)


def check_decisions(data, arch, contents):
    package, = data['packages']
    expected = file_terms(arch)
    ids = [r['relatedSpdxElement'] for r in data['relationships']
           if r['spdxElementId'] == package['SPDXID'] and r['relationshipType'] == 'CONTAINS']
    files = [f for f in data['files'] if f['SPDXID'] in ids]
    require(len(ids) == len(files) == len(expected) and set(ids) == {f['SPDXID'] for f in files}
            and {PurePosixPath(f['fileName']).name for f in files} == expected.keys() == contents.keys(),
            'Different MSI membership')
    require(all(f.get('licenseConcluded') not in (None, UNKNOWN) for f in data['files']),
            'Unresolved file decision')
    for row in files:
        name = PurePosixPath(row['fileName']).name
        require(dict(algorithm='SHA256', checksumValue=digest(contents[name])) in row['checksums'],
                'Different MSI contents for ' + name)
        check_expression(row['licenseConcluded'], expected[name], name)
    aggregate = set.union(*expected.values()) - {'NONE'}
    require(package['licenseDeclared'] == PROJECT, 'Different installer declaration')
    check_expression(package['licenseConcluded'], aggregate, 'installer')
    refs = data['hasExtractedLicensingInfos']
    required = {t for t in aggregate if t.startswith('LicenseRef-')}
    require(len(refs) == len(required) and {r['licenseId'] for r in refs if r['extractedText'].strip()} == required,
            'Missing or duplicate license reference')


def readback(doc, contents):
    names = {row.spdx_id: PurePosixPath(row.name).name for row in doc.files}
    last = {}
    counts = Counter()
    coverage = Counter()
    for part in sorted(doc.snippets, key=lambda x: (x.file_spdx_id, x.byte_range)):
        name = names[part.file_spdx_id]
        first, end = part.byte_range
        require(last.get(name, 0) < first <= end <= len(contents[name]), 'Invalid range in ' + name)
        last[name] = end
        raw = contents[name][first-1:end]
        require(part.comment == 'SHA-256 ' + digest(raw), 'Wrong cabinet slice for ' + part.name)
        if str(part.license_concluded) == UNKNOWN:
            require(name == NOTICES and len(part.license_info_in_snippet) == 1, 'Missing detected license')
            counts['detectedOnly'] += 1
        else:
            require(part.license_concluded is not None and str(part.license_concluded) != 'NONE', 'Missing grant')
            counts[name] += 1
            coverage[name] += len(raw)
    return counts, coverage


def verify(archives, directory, schema, *, obligations=False, decisions=None):
    import jsonschema
    from spdx_tools.spdx.parser.parse_anything import parse_file
    from spdx_tools.spdx.validation.document_validator import validate_full_spdx_document

    schema = json.loads(checked(schema, SCHEMA))
    revision = REVISIONS[decisions] if decisions else CURRENT
    manifest = ROOT / f'docs/rust/candidate-{revision[:8]}.sha256'
    pins = {k: v for v, k in (s.split() for s in manifest.read_text().splitlines())}
    for arch, label, detected in [('x64', 'x64', 445), ('arm64', 'arm64-experimental', 443)]:
        path = directory / (arch + '.spdx.json')
        data = reviewed_input(path, arch, obligations=obligations, decisions=decisions)
        notice_count, notice_size = 191, 123906
        if decisions:
            notice_count, notice_size = (1134, 1754489) if arch == 'x64' else (1133, 1754239)
        elif obligations:
            detected += 4
            notice_count, notice_size = (1126, 1699891) if arch == 'x64' else (1125, 1699641)
        jsonschema.validate(data, schema, format_checker=jsonschema.FormatChecker())
        doc = parse_file(str(path))
        errors = validate_full_spdx_document(doc)
        require(not errors, str(errors[:3]))
        with archive(original(archives, f'private-rust-msi-{label}-{revision}.zip', pins)) as product:
            raw = product.read('prototype.msi')
        package, = data['packages']
        require(dict(algorithm='SHA256', checksumValue=digest(raw)) in package['checksums']
                and (decisions or package['licenseConcluded'] == UNKNOWN), 'Unexpected MSI decision')
        with tempfile.TemporaryDirectory() as work:
            msi = Path(work)/'product.msi'
            msi.write_bytes(raw)
            cab = Path(work)/'prototype.cab'
            cab.write_bytes(stream(msi, cab.name))
            contents = {GUARD_STREAM: stream(msi, GUARD_STREAM)} if decisions else {}
            for row in table(msi, 'File', cwd=work):
                name = row['FileName'].rsplit('|', 1)[-1]
                if decisions or name in (EDITOR, WORKER, NOTICES):
                    require(name not in contents and re.fullmatch(r'[A-Za-z_][A-Za-z_0-9.]*', row['File']),
                            'Unexpected cabinet entry')
                    content = subprocess.check_output(['7z', 'x', '-so', '--', cab, row['File']])
                    if not decisions:
                        host, = [f for f in data['files'] if PurePosixPath(f['fileName']).name == name]
                        require(dict(algorithm='SHA256', checksumValue=digest(content)) in host['checksums']
                                and host['licenseConcluded'] == UNKNOWN, 'Different file or decision')
                    contents[name] = content
            if decisions:
                check_decisions(data, arch, contents)
            counts, sizes = readback(doc, contents)
        require(counts == {EDITOR: 19, WORKER: 23, NOTICES: notice_count, 'detectedOnly': detected}
                and sizes == {EDITOR: 18595896, WORKER: 246957, NOTICES: notice_size}, 'Different scope')
        print(arch, 'verified cabinet slices', sum(counts.values()), 'concluded', sum(counts.values())-detected)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archives', 'directory', 'schema'):
        parser.add_argument(name, type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--obligations', action='store_true', help='Check the separate obligations supplement')
    modes.add_argument('--decisions', choices=REVISIONS, help='Check all file and package conclusions for this build')
    args = parser.parse_args()
    verify(args.archives, args.directory, args.schema, obligations=args.obligations, decisions=args.decisions)
