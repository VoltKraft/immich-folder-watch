"""Generate separate private SPDX 2.3 review documents for the unchanged 6860e960 pair."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import original, payload
from installer_terms import checksum, partition
from license_review import EDITOR, NOTICES, PROJECT, UNKNOWN, WORKER, archive, checked, digest, encode, require
from notice_delta import RUNTIME
from paired_rights import CURRENT
from rebuild_imports import ROOT

REPORTS = {
    'arrangement': '3571cae0c5cf39b0913f8f87b41574ab30fbddf4f43aeb218fe0c174aec29ad1',
    'credits': 'bd7c29b69fe5524db365ed847b2e4be7c1769ed199369b76f26770e35149d60d',
    'donors': '14f4816ad09aaec92399316b593ebd934a93562f368607e83bd3c1887ed08c20',
    'editor': '3ade8241c7908436c8c2f27ce9b4ec44f9219604780bef79b2d4c756b07b5d43',
    'layout': '866cc22dd6f19b513b93e493d8c92b75917b3db3f9b2fbd7cb1d86ec59c76dd0',
    'worker': '5fbcf43efb0514cc1b91583abceb2da4e0602f772d321157aadd4c8ff098d1aa',
}
CREATOR = 'Tool: IFW-MSI-rights-supplement-1.0'
PNG = 'repository/rust/audit/notices/data-supplement.md'


def same_product(proofs, inventory):
    images = inventory['installed']
    for name in REPORTS:
        record = proofs[name]
        require(record['msiSha256'] == inventory['msiSha256'], 'Different MSI for ' + name)
        if name != 'layout':
            require(record['noticesSha256'] == images[NOTICES]['sha256'], 'Different notice archive')
        if name in ('editor', 'worker', 'credits', 'donors'):
            require(record['licenseConcluded'] == UNKNOWN, 'Changed file conclusion')
    require(proofs['editor']['imageSha256'] == proofs['arrangement']['imageSha256'] == images[EDITOR]['sha256']
            and proofs['worker']['workerSha256'] == images[WORKER]['sha256'], 'Different application evidence')


def credit_text(proofs, notices):
    # SPDX 2.3 sections 7.17 and 8.8 permit partial text. Use only actual
    # attributions. The dictionary in the worker is not copyright evidence.
    records = proofs['arrangement']['fontRecords']
    fonts = sorted({row['copyright'] for row in records.values()})
    require(len(records) == 5 and len(fonts) == 3, 'Changed embedded credits')
    extra = {PNG: ['Copyright (c) 2017 Sean Barrett'],
             RUNTIME: ['Copyright (c) The Rust Project Contributors',
                       '// Copyright 2015 Andrew Gallant, bluss and Nicolas Koch',
                       '// Copyright (c) 2019 The Crossbeam Project Developers']}
    for path, lines in extra.items():
        require(set(lines) <= set(notices.read(path).decode().splitlines()), 'Missing credit in ' + path)
    return '\n'.join(fonts), '\n'.join(fonts + extra[PNG] + extra[RUNTIME])


def apply_review(document, rows, proofs, font_text, notice_text):
    package, = document['packages']
    require(package['licenseDeclared'] == PROJECT and package['licenseConcluded'] == UNKNOWN
            and checksum(package, 'SHA256') == proofs['layout']['msiSha256'], 'Different package')
    editor = proofs['editor']['outlineSymbols']
    worker = proofs['worker']
    rows[EDITOR].update(copyrightText=font_text, licenseComments=(
        'AGPL-3.0-only for the combined program. Partial copyright text from the five embedded OFL-1.1 fonts. '
        'Preserve MIT and BSD-3-Clause for the identified blends, MIT and FTL including applicable Adobe '
        f'patent conditions for outline ports. {editor["charstring"]["calls"]} CharString calls checked. '
        'These terms also cover the reviewed CFF stack adaptations. No exhaustive expression for inlined code.'))
    rows[WORKER].update(licenseComments=(
        'AGPL-3.0-only for the combined program. Retain the component grants including Google MIT and Dropbox '
        f'BSD-3-Clause for the decoder. {len(worker["indirect"])} linked inputs lack direct Cargo text. '
        'Retention of individual encoding_rs, simdutf8 and sync_wrapper portions is unresolved. '
        'Dictionary words identify no program copyright holder.'))
    rows[NOTICES].update(copyrightText=notice_text, licenseComments=(
        'Partial credits from the font records, PNG donor notice and Rust runtime compilation. '
        'Keep AGPL-3.0-only for original project writing, CC0-1.0 for SPDX metadata and the complete '
        'Granit and inherited notices. Preserve the separate terms for excerpts, license texts and marks. '
        'No complete expression for these distinct reproduction permissions is asserted.'))
    package.update(copyrightText=notice_text, licenseComments=(
        'Partial third-party credits from the packaged notice archive. AGPL-3.0-only covers original project '
        'packaging and the process guard. The mechanical key ordering, repeated field constraints and '
        'formatting do not establish another grant. Keep component conditions for both programs and the '
        'independent notices. No complete aggregate conclusion or distribution approval.'))


def supplement(archives, arch, pins, proofs, created):
    portable, facts = payload(archives, CURRENT, pins, arch)
    same_product(proofs, facts)
    label = arch if arch == 'x64' else 'arm64-experimental'
    with archive(original(archives, f'private-rust-msi-{label}-{CURRENT}.zip', pins)) as product:
        with archive(product.read('companion.zip')) as companion:
            source = companion.read('installer.spdx.json')
            portable_spdx = companion.read('portable.spdx.json')
    document = json.loads(source)
    rows, _ = partition(document, facts['installed'], facts['installerAction']['sha256'])
    reference, = document['externalDocumentRefs']
    with archive(portable) as package:
        with archive(package.read('immich-folder-watch-windows-' + arch + '/' + NOTICES)) as z:
            require(z.read('portable.spdx.json') == portable_spdx
                    and reference['checksum'] == dict(algorithm='SHA256', checksumValue=digest(portable_spdx))
                    and reference['spdxDocument'] == json.loads(portable_spdx)['documentNamespace'],
                    'Different external SPDX document')
            apply_review(document, rows, proofs, *credit_text(proofs, z))
    document['name'] += '-private-rights-review'
    document['creationInfo'] = dict(created=created, creators=[CREATOR],
                                    comment=f'Private analysis of installer.spdx.json SHA-256 {digest(source)}. '
                                            f'Six review inputs indexed by SHA-256 {digest(encode(REPORTS))}.')
    document['documentNamespace'] += '-review-' + digest(encode(document))
    return encode(document)


def review(archives, reports, created):
    parsed = datetime.strptime(created, '%Y-%m-%dT%H:%M:%SZ')
    require(parsed.isoformat(timespec='seconds') + 'Z' == created, 'Noncanonical SPDX timestamp')
    pins = {k: v for v, k in (s.split() for s in (ROOT / 'docs/rust/candidate-6860e960.sha256').read_text().splitlines())}
    inputs = {k: json.loads(checked(reports / (k + '.json'), v)) for k, v in REPORTS.items()}
    require(all(v['revision'] == CURRENT and v['distributionApproved'] is False
                and set(v['targets']) == {'x64', 'arm64'} for v in inputs.values()), 'Different review scope')
    return {arch: supplement(archives, arch, pins, {k: v['targets'][arch] for k, v in inputs.items()}, created)
            for arch in ('x64', 'arm64')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archives', 'reports', 'destination'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--created', required=True, help='UTC review timestamp for reproducible replay')
    args = parser.parse_args()
    outputs = review(args.archives, args.reports, args.created)
    args.destination.mkdir()
    for arch, data in outputs.items():
        (args.destination / (arch + '.spdx.json')).write_bytes(data)
