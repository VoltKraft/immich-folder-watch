"""Export open Cargo evidence for human review. All outputs are private QA records."""
import argparse
import csv
import json
from pathlib import Path
import sys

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
OWNER = notices.ZBUS
SUPPLEMENT = 'qa-only-zbus-lockstep-0.5.2-acknowledgement.txt'


def compiler_roles(units, triple, keys):
    """Keep the two programs and every host and target unit distinct, including build scripts."""
    ext = '.exe' if triple.endswith(('-windows-msvc', '-windows-gnullvm')) else ''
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


def check_target(raw, target, expected, revision, required, texts):
    """Bind the complete notice inventory and the unresolved rows to the pinned worksheet."""
    require(sha(raw) == expected['noticesSha256'], 'Different notice archive for ' + target)
    files = notices.members(raw)
    require(sha(files['manifest.json']) == expected['manifestSha256']
            and sha(files['portable.spdx.json']) == expected['spdxSha256'],
            'Review changed notice content for ' + target)
    manifest = json.loads(files['manifest.json'], object_pairs_hook=excerpts.unique)
    require(manifest['revision'] == revision and manifest['platform'] == target, 'Different notice target')
    checked = notices.check_zbus(manifest['packages'], files, target, required, texts)
    require(expected.get('zbusAcknowledgement') == (checked if required else None),
            'Different worksheet acknowledgement for ' + target)
    rows = notices.cargo_rows(manifest, json.loads(files['portable.spdx.json'])['packages'])
    return (rows, manifest['notices']), manifest['packages'].keys()


def variants(report, index, roles, required=False):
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
                               qaOnlySupplement=SUPPLEMENT if key == OWNER and required is False else None, units=units))
    return result, sha(''.join(pairs).encode())


def collect(verified, worksheet, revision=REVISION, worksheet_sha256=WORKSHEET):
    raw = worksheet.read_bytes()
    require(revision != REVISION or worksheet_sha256 == WORKSHEET, 'Different historical worksheet pin')
    index = excerpts.index(raw, revision, worksheet_sha256)
    required = notices.zbus_required(revision)
    report = json.loads(raw)
    archive, used = notices.originals(verified, revision)
    source = notices.source_tar(archive('windows-x64-sources'))
    texts = notices.zbus_inputs(archive, source, required, projected=notices.projection_review(revision))
    records, roles, targets = {}, {}, {}
    for arch, machine in (('x64', 'x86_64'), ('arm64', 'aarch64')):
        _, elf, linux_notes = cargo.linux(archive, revision, arch, machine)
        pe, windows_notes = cargo.windows(archive, revision, arch, machine)
        for target, triple, units, data in (
                ('linux-' + arch, machine + '-unknown-linux-gnu', elf, linux_notes),
                ('windows-' + arch, pe['immich-folder-watch.exe']['target'], pe, windows_notes)):
            expected = report['targets'][target]
            records[target], keys = check_target(data, target, expected, revision, required, texts)
            roles[target] = compiler_roles(units, triple, keys)
            targets[target] = dict(triple=triple, noticesSha256=expected['noticesSha256'],
                                   spdxSha256=expected['spdxSha256'], **index['targets'][target])
            if required:
                targets[target]['zbusAcknowledgement'] = expected['zbusAcknowledgement']
    require(all(v == report['archives'][k] for k, v in used.items() if not k.startswith('windows-compiler-'))
            and all(used['windows-compiler-' + arch]['run'] == used['windows-payload-' + arch]['run']
                    for arch in ('x64', 'arm64')),
            'Different original archives')
    require(notices.worksheet(records) == report['openCargo'], 'Different target manifest rows')
    require(notices.review_sources(source, revision, records) == report['fileReview'], 'Different source review')
    rows, digest = variants(report, index, roles, required)
    extra = None if required is not False else dict(cargo=OWNER, archiveSha256=notices.ZBUS_CRATE, path='README.md',
                                      sourceSha256=notices.ZBUS_README, localFile=SUPPLEMENT,
                                      packaged=False, **notices.ZBUS_CREDIT)
    block = None if required is not False else texts[notices.ZBUS_CREDIT['sha256']]
    return dict(revision=revision, worksheetSha256=worksheet_sha256, archives=used, targets=targets,
                counts=dict(index['counts'], manifestVariants=len(rows)), keyTargetSha256=digest,
                qaOnlySupplement=extra, variants=rows), block


def export(output, ledger, block):
    output.mkdir(mode=0o700)
    if block is not None:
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
    parser.add_argument('--revision', default=REVISION)
    parser.add_argument('--worksheet-sha256', default=WORKSHEET)
    parser.add_argument('verified', type=Path)
    parser.add_argument('worksheet', type=Path)
    parser.add_argument('output', type=Path, help='New private QA directory')
    args = parser.parse_args()
    export(args.output, *collect(args.verified, args.worksheet, args.revision, args.worksheet_sha256))
