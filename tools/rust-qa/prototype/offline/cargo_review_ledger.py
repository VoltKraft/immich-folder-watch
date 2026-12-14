"""Export open Cargo evidence for human review. All outputs are private QA records."""
import argparse
import csv
import json
from pathlib import Path
import sys
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import cargo_inventory as cargo
    import notice_excerpt_index as excerpts
    import notice_inventory as notices
    from notice_inventory import require, sha
finally:
    sys.path.pop(0)


REVISION = '01d419856ec34dfb4d6ad291c8882dbc5d7aa67f'
WORKSHEET = '89853a14a8440c7efb83141dba9134f853a15bea287c6da315a81416e87af39d'
OWNER = 'zbus-lockstep v0.5.2'
CRATE = '6998de05217a084b7578728a9443d04ea4cd80f2a0839b8d78770b76ccd45863'
README = '21ef5a9e6e9381577ae6308268332b9cdaf8350fa9ac1b606f23b63622f134b1'
START, END = 3471, 3599
CREDIT = '4d14bbd93697a0ce05dc70fe45e4e9e7a6b53ef1d7550c8c902a056648655873'
SUPPLEMENT = 'qa-only-zbus-lockstep-0.5.2-acknowledgement.txt'


def acknowledgement(source, review):
    """Keep the original README bytes separate from the packaged excerpts."""
    row = review[OWNER]
    original = row['files']['README.md']
    require(row['archiveSha256'] == CRATE and original['sha256'] == README
            and set(row['targets']) == {'linux-x64', 'linux-arm64'}
            and all(s['start'] >= END or s['start'] + s['bytes'] <= START for s in original['ranges']),
            'Review changed acknowledgement coverage')
    prefix = OWNER.replace(' v', '-')
    with tarfile.open(source, 'r:') as kit:
        items = [m for m in kit if Path(m.name).name == prefix + '.crate']
        require(len(items) == 1 and items[0].isfile() and items[0].size < 16 << 20, 'Expected one original crate')
        raw = kit.extractfile(items[0]).read()
    require(sha(raw) == CRATE, 'Different acknowledgement crate')
    data = notices.fiat.provenance.unpack(raw, prefix)['README.md']
    block = data[START:END]
    require(sha(data) == README and len(block) == END - START and sha(block) == CREDIT,
            'Different original README acknowledgement')
    return block


def compiler_roles(units, triple, keys):
    """Keep the two programs and every host and target unit distinct, including build scripts."""
    ext = '.exe' if triple.endswith('-windows-msvc') else ''
    programs = {'immich-folder-watch' + ext: 'desktop', 'immich-folder-watch-worker' + ext: 'worker'}
    require(units.keys() == programs.keys(), 'Expected desktop and worker compiler receipts')
    result = {}
    for binary, role in programs.items():
        record = units[binary]
        require(record['binary'] == binary and record['target'] == triple, 'Different compiler role or target')
        for unit in record['units']:
            key = unit['package']
            result.setdefault(key, {}).setdefault(role, []).append(unit)
    require(result.keys() == keys, 'Different compiler and notice package sets')
    return result


def check_target(raw, target, expected, block):
    """Bind the complete notice inventory and the unresolved rows to the pinned worksheet."""
    require(sha(raw) == expected['noticesSha256'], 'Different notice archive for ' + target)
    files = notices.members(raw)
    require(sha(files['manifest.json']) == expected['manifestSha256']
            and sha(files['portable.spdx.json']) == expected['spdxSha256']
            and not any(block in data for data in files.values()), 'Review changed notice content for ' + target)
    manifest = json.loads(files['manifest.json'], object_pairs_hook=excerpts.unique)
    require(manifest['revision'] == REVISION and manifest['platform'] == target, 'Different notice target')
    rows = notices.cargo_rows(manifest, json.loads(files['portable.spdx.json'])['packages'])
    return (rows, manifest['notices']), manifest['packages'].keys()


def variants(report, index, roles):
    """Group only identical manifest rows for the same key. Retain the target-dependent build evidence."""
    result, pairs = [], []
    for key, entry in sorted(index['cargo'].items()):
        record = report['openCargo'][key]
        groups = {}
        for target, pin in sorted(entry['manifestRowSha256'].items()):
            pairs.append(f'{key}  {target}  {pin}\n')
            groups.setdefault(pin, {})[target] = roles[target][key]
        for pin, units in sorted(groups.items()):
            result.append(dict(cargo=key, manifestRowSha256=pin, archiveSha256=entry['archiveSha256'],
                               declared=record['declared'], selected=record['selected'],
                               conclusion=report['fileReview'][key]['conclusion'], files=entry['files'],
                               ranges=entry['ranges'], protocolGrants=entry['protocolGrants'],
                               qaOnlySupplement=SUPPLEMENT if key == OWNER else None, units=units))
    return result, sha(''.join(pairs).encode())


def collect(verified, worksheet):
    raw = worksheet.read_bytes()
    index = excerpts.index(raw, REVISION, WORKSHEET)
    report = json.loads(raw)
    archive, used = notices.originals(verified, REVISION)
    source = notices.source_tar(archive('windows-x64-sources'))
    block = acknowledgement(source, report['fileReview'])
    records, roles, targets = {}, {}, {}
    for arch, machine in (('x64', 'x86_64'), ('arm64', 'aarch64')):
        _, elf, linux_notes = cargo.linux(archive, REVISION, arch, machine)
        pe, windows_notes = cargo.windows(archive, REVISION, arch, machine)
        for target, triple, units, data in (
                ('linux-' + arch, machine + '-unknown-linux-gnu', elf, linux_notes),
                ('windows-' + arch, machine + '-pc-windows-msvc', pe, windows_notes)):
            expected = report['targets'][target]
            records[target], keys = check_target(data, target, expected, block)
            roles[target] = compiler_roles(units, triple, keys)
            targets[target] = dict(triple=triple, noticesSha256=expected['noticesSha256'],
                                   spdxSha256=expected['spdxSha256'], **index['targets'][target])
    require(all(v == report['archives'][k] for k, v in used.items() if not k.startswith('windows-compiler-'))
            and all(used['windows-compiler-' + arch]['run'] == used['windows-payload-' + arch]['run']
                    for arch in ('x64', 'arm64')),
            'Different original archives')
    require(notices.worksheet(records) == report['openCargo'], 'Different target manifest rows')
    require(notices.review_sources(source, REVISION, records) == report['fileReview'], 'Different source review')
    rows, digest = variants(report, index, roles)
    extra = dict(cargo=OWNER, archiveSha256=CRATE, path='README.md', sourceSha256=README,
                 start=START, bytes=len(block), sha256=CREDIT, localFile=SUPPLEMENT, packaged=False)
    return dict(revision=REVISION, worksheetSha256=WORKSHEET, archives=used, targets=targets,
                counts=dict(index['counts'], manifestVariants=len(rows)), keyTargetSha256=digest,
                qaOnlySupplement=extra, variants=rows), block


def export(output, ledger, block):
    output.mkdir(mode=0o700)
    (output / SUPPLEMENT).write_bytes(block)
    with (output / 'review.tsv').open('x', encoding='utf-8', newline='') as stream:
        fields = ['cargo', 'manifestRowSha256', 'archiveSha256', 'declared', 'selected', 'conclusion',
                  'files', 'ranges', 'protocolGrants', 'qaOnlySupplement', *excerpts.TARGETS]
        table = csv.DictWriter(stream, fields, delimiter='\t', lineterminator='\n')
        table.writeheader()
        for record in ledger['variants']:
            row = record.copy()
            for target, roles in row.pop('units').items():
                row[target] = ','.join(sorted(roles))
            table.writerow(row)
    with (output / 'ledger.json').open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(ledger, stream, indent=2, sort_keys=True)
        stream.write('\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('verified', type=Path)
    parser.add_argument('worksheet', type=Path)
    parser.add_argument('output', type=Path, help='New private QA directory')
    args = parser.parse_args()
    export(args.output, *collect(args.verified, args.worksheet))
