"""Find complete crate notices byte-identical to seven recorded repository references."""
import argparse
from collections import Counter
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile

search = sys.path[:]
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import notice_excerpt_index as excerpts
    import notice_inventory as notices
    from notice_inventory import require, sha
finally:
    sys.path[:] = search


# Pin the two historical reference inventories, including their original file digests.
GUI = 'rust/audit/gui-inputs.json'
TEXT = 'rust/audit/gui-text-inputs.json'
CATALOGS = {GUI: 'a913568323bae8a52a4da6390dccbef1610973f92f14a6f0ea6f68f0a005c3de',
            TEXT: 'dba61d4baf7dbe2059e8acd560b99ea305f19e997eb0445d884f3e67d59449eb'}
REFERENCES = ('rust/audit/notices/accesskit-MIT', 'rust/audit/notices/accesskit-Apache-2.0',
              'rust/audit/notices/egui-Apache-2.0', 'rust/audit/notices/rspirv-Apache-2.0',
              'rust/audit/notices/unicode-bidi-LICENSE-APACHE', 'rust/audit/notices/unicode-bidi-LICENSE-MIT',
              'tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt')


def references(revision):
    """Use the package commit's original Git blobs, independent of working-tree edits."""
    def blob(path, expected):
        content = subprocess.check_output(['git', '--no-lazy-fetch', '--no-replace-objects', 'cat-file', 'blob',
                                           revision + ':' + path], cwd=notices.fonts.ROOT)
        require(sha(content) == expected, 'Changed reference input ' + path)
        return content

    catalogs = {k: json.loads(blob(k, v)) for k, v in CATALOGS.items()}
    files = {'rust/' + r['path']: r['sha256'] for r in catalogs[GUI]['files']}
    for name, digest in catalogs[TEXT]['noticeFiles'].items():
        require(files.setdefault(name, digest) == digest, 'Conflicting reference catalogs')
    result = {files[path]: (path, blob(path, files[path])) for path in REFERENCES}
    require(len(result) == len(REFERENCES), 'Ambiguous reference bytes')
    return result


def candidates(review, refs):
    """Use the supplying crate, excluding supplemental files and excerpt hashes."""
    result = {}
    for key, row in review.items():
        prefix = key.replace(' v', '-')
        files = {path.removeprefix('crates/'): h for path, h in row['notices'].items()
                 if path.startswith('crates/' + prefix + '/') and h in refs}
        if files:
            name = prefix + '.crate'
            require(name not in result, 'Ambiguous crate prefix')
            result[name] = (key, files)
    return result


def compare_crate(raw, expected, files, refs):
    """Compare entire members in memory. Whitespace, line endings and attributions are significant."""
    require(sha(raw) == expected, 'Original crate digest differs')
    found = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r|gz') as crate:
        for member in crate:
            if member.name not in files:
                continue
            digest = files[member.name]
            path, reference = refs[digest]
            require(member.name not in found and member.isfile() and member.size == len(reference),
                    'Ambiguous or altered notice ' + member.name)
            require(crate.extractfile(member).read() == reference, 'Different notice bytes ' + member.name)
            found[member.name] = dict(reference=path, sha256=digest, bytes=member.size)
    require(found.keys() == files.keys(), 'Missing original notice')
    return found


def match(source, review, index, refs):
    """Attach the verified original member and per-target source records to each match."""
    selected = candidates(review, refs)
    queue = {item['cargo']: item['excerptSha256'] for item in index['singleRange']}
    matches = {}
    with tarfile.open(source, 'r:') as kit:
        for member in kit:
            name = Path(member.name).name
            if name not in selected:
                continue
            key, files = selected[name]
            require(key not in matches and member.isfile() and member.size < 32 << 20, 'Ambiguous crate ' + name)
            row = index['cargo'][key]
            found = compare_crate(kit.extractfile(member).read(), row['archiveSha256'], files, refs)
            matches[key] = dict(archiveMember=member.name, archiveSha256=row['archiveSha256'],
                                manifestRowSha256=row['manifestRowSha256'], notices=found,
                                citedRanges=row['ranges'], singleRangeSha256=queue.get(key))
    require(len(matches) == len(selected), 'Missing original crate')
    totals = Counter(item['reference'] for row in matches.values() for item in row['notices'].values())
    counts = dict(cargo=len(matches), files=totals.total(), filesByReference=totals,
                  targetRows=sum(len(row['manifestRowSha256']) for row in matches.values()),
                  singleRangeCargo=len(queue.keys() & matches.keys()))
    return dict(counts=counts, matches=matches)


def verify(verified, worksheet, revision, digest):
    """Bind the byte comparison to the exact worksheet, source kit and reference inventories."""
    raw = worksheet.read_bytes()
    index = excerpts.index(raw, revision, digest)
    report = json.loads(raw)
    archive, used = notices.originals(verified, revision)
    source = archive('windows-x64-sources')
    require(used['windows-x64-sources'] == report['archives']['windows-x64-sources'], 'Different source record')
    refs = references(revision)
    result = match(notices.source_tar(source), report['fileReview'], index, refs)
    return dict(revision=revision, worksheetSha256=digest, source=used['windows-x64-sources'],
                excerptIndexSha256=sha((json.dumps(index, indent=2, sort_keys=True) + '\n').encode()),
                targets=index['targets'], catalogs=CATALOGS, references={p: h for h, (p, _) in refs.items()}, **result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--sha256', required=True, help='Recorded SHA-256 of the file review')
    parser.add_argument('verified', type=Path)
    parser.add_argument('worksheet', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.verified, args.worksheet, args.revision, args.sha256), indent=2, sort_keys=True))
