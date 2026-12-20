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
from inventory import stream, table
from license_review import EDITOR, NOTICES, UNKNOWN, WORKER, archive, checked, digest, require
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


def reviewed_input(path, arch, *, obligations=False):
    # Byte ranges alone do not authenticate the decisions or attribution.
    return json.loads(checked(path, (OBLIGATIONS if obligations else DOCUMENTS)[arch]))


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


def verify(archives, directory, schema, *, obligations=False):
    import jsonschema
    from spdx_tools.spdx.parser.parse_anything import parse_file
    from spdx_tools.spdx.validation.document_validator import validate_full_spdx_document

    schema = json.loads(checked(schema, SCHEMA))
    pins = {k: v for v, k in (s.split() for s in (ROOT / 'docs/rust/candidate-6860e960.sha256').read_text().splitlines())}
    for arch, label, detected in [('x64', 'x64', 445), ('arm64', 'arm64-experimental', 443)]:
        path = directory / (arch + '.spdx.json')
        data = reviewed_input(path, arch, obligations=obligations)
        notice_count, notice_size = 191, 123906
        if obligations:
            detected += 4
            notice_count, notice_size = (1126, 1699891) if arch == 'x64' else (1125, 1699641)
        jsonschema.validate(data, schema, format_checker=jsonschema.FormatChecker())
        doc = parse_file(str(path))
        errors = validate_full_spdx_document(doc)
        require(not errors, str(errors[:3]))
        with archive(original(archives, f'private-rust-msi-{label}-{CURRENT}.zip', pins)) as product:
            raw = product.read('prototype.msi')
        package, = data['packages']
        require(dict(algorithm='SHA256', checksumValue=digest(raw)) in package['checksums']
                and package['licenseConcluded'] == UNKNOWN, 'Unexpected MSI decision')
        with tempfile.TemporaryDirectory() as work:
            msi = Path(work)/'product.msi'
            msi.write_bytes(raw)
            cab = Path(work)/'prototype.cab'
            cab.write_bytes(stream(msi, cab.name))
            contents = {}
            for row in table(msi, 'File', cwd=work):
                name = row['FileName'].rsplit('|', 1)[-1]
                if name in (EDITOR, WORKER, NOTICES):
                    require(name not in contents and re.fullmatch(r'[A-Za-z_][A-Za-z_0-9.]*', row['File']),
                            'Unexpected cabinet entry')
                    content = subprocess.check_output(['7z', 'x', '-so', '--', cab, row['File']])
                    host, = [f for f in data['files'] if PurePosixPath(f['fileName']).name == name]
                    require(dict(algorithm='SHA256', checksumValue=digest(content)) in host['checksums']
                            and host['licenseConcluded'] == UNKNOWN, 'Different file or decision')
                    contents[name] = content
            counts, sizes = readback(doc, contents)
        require(counts == {EDITOR: 19, WORKER: 23, NOTICES: notice_count, 'detectedOnly': detected}
                and sizes == {EDITOR: 18595896, WORKER: 246957, NOTICES: notice_size}, 'Different scope')
        print(arch, 'verified cabinet slices', sum(counts.values()), 'concluded', sum(counts.values())-detected)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archives', 'directory', 'schema'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--obligations', action='store_true', help='Check the separate obligations supplement')
    args = parser.parse_args()
    verify(args.archives, args.directory, args.schema, obligations=args.obligations)
