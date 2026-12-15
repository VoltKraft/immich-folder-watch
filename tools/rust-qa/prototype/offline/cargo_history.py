"""Compare two pinned private Cargo worksheets with the existing 18 source identifications."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from notice_excerpt_index import TARGETS, index, require, unique
finally:
    sys.path.pop(0)


CONTROL = '982ec3a9725a353a7140da1e1c8948528c978d6e'
CANDIDATE = 'bb98cf11ca2b64e9f710f77fe8d7f1dbee013170'
WORKSHEETS = {
    CONTROL: 'ef154d8c2069529c44d7947170c4d0e2fd91c24b8e8124ede53ab79ba1154a64',
    CANDIDATE: 'ab4fdf9037246ca9fd323c5f8efd03424e4058534f0b939c9435b1c194cb57fc',
}
REVIEW = Path(__file__).resolve().parents[4]/'docs/rust/cargo-notice-review-982ec3a9.md'
TABLE_SHA = '6b3a3fbd0638647a8ee3d8b3a29726118f9f0ef82d77b7d6eb31566a23ede7e2'
ROW_SHA = '965adac9a43fbdd54fbb56829189ab7a450f4b4425bebfd6a8ad47c1dc6312ee'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source_decisions(text):
    """Read the specific review table. Never infer a decision from a manifest choice."""
    table = text.split('## Source decisions\n')
    require(len(table) == 2, 'Expected one source decision section')
    rows = [line for line in table[1].split('\n## ')[0].splitlines() if line.startswith('| [')]
    require(sha(('\n'.join(rows)+'\n').encode()) == TABLE_SHA, 'Changed source decision table')
    decisions = {}
    for line in rows:
        _, link, scope, expression, _, archive, _ = map(str.strip, line.split('|'))
        name, version = link[1:link.index(']')].split()
        key = name+' v'+version
        require(key not in decisions and scope in ('Linux', 'All four'), 'Ambiguous source decision')
        targets = [t for t in TARGETS if scope == 'All four' or t.startswith('linux-')]
        decisions[key] = dict(sourceLicense=expression, archiveSha256=archive.strip('`'), targets=targets)
    return decisions


def read_worksheet(path, revision):
    """Verify the exact file review and its internal cross-references, including excerpt paths."""
    raw = path.read_bytes()
    index(raw, revision, WORKSHEETS[revision])
    return json.loads(raw, object_pairs_hook=unique)


def checked_row(key, decision, report):
    """Match the historical identification to the same unmodified source and target roles."""
    record, review = report['openCargo'][key], report['fileReview'][key]
    tree, pins = review['compilerTree'], record['manifestRowSha256']
    require(record['archiveSha256'] == review['archiveSha256'] == tree['originalSha256'] == decision['archiveSha256']
            and not tree['transformations'] and not review['grants']
            and record['selected'] == record['declared'] == review['selected'] == decision['sourceLicense']
            and sorted(pins) == sorted(review['targets']) == decision['targets'] and len(set(pins.values())) == 1
            and review['conclusion'] == 'NOASSERTION', 'Changed reviewed source or scope for '+key)
    return dict(**decision, manifestRowSha256=next(iter(pins.values())),
                compilerTreeSha256=tree['compilerTreeSha256'], sourceFiles=tree['files'],
                noticeOccurrences=len(review['notices'])*len(pins), conclusion=review['conclusion'])


def without(record, *fields):
    return {k: v for k, v in record.items() if k not in fields}


def additions(key, earlier, later):
    """Require preservation of the old source, protocol and notice evidence before listing additions."""
    old, new = earlier['fileReview'][key], later['fileReview'][key]
    old_row, new_row = earlier['openCargo'][key], later['openCargo'][key]
    variable = ('manifestRowSha256', 'notices', 'attributedSources')
    require(without(old_row, *variable) == without(new_row, *variable)
            and without(old, 'notices', 'files') == without(new, 'notices', 'files')
            and old['notices'].items() <= new['notices'].items()
            and old['files'].keys() <= new['files'].keys(), 'Changed original Cargo evidence for '+key)
    ranges = []
    for path, source in sorted(new['files'].items()):
        before = old['files'].get(path)
        if before is not None:
            require(without(source, 'ranges') == without(before, 'ranges')
                    and all(span in source['ranges'] for span in before['ranges']),
                    'Changed source file or removed range for '+key)
        for span in source['ranges']:
            if before is None or span not in before['ranges']:
                ranges.append(dict(file=path, fileSha256=source['sha256'], **span))
    notices = {p: d for p, d in new['notices'].items() if p not in old['notices']}
    direct = {p: d for p, d in notices.items() if not p.startswith('source-notices/')}
    targets = sorted(new['targets'])
    require((ranges or direct) and all(old_row['manifestRowSha256'][t] != new_row['manifestRowSha256'][t]
                                       for t in targets), 'Unexplained manifest change for '+key)
    category = 'both' if direct and ranges else 'direct' if direct else 'ranges'
    return dict(category=category, targets=targets, directNotices=direct, addedRanges=ranges,
                newSourcePaths=sorted(new['files'].keys()-old['files'].keys()),
                addedExcerptNotices=len(notices)-len(direct))


def compare(earlier, later, decisions):
    """Separate the reviewed rows from the inventory delta. Do not assign new SPDX conclusions."""
    keys = earlier['openCargo'].keys()
    require(keys == later['openCargo'].keys() and decisions.keys() <= keys, 'Different Cargo key set')
    reviewed, changed = {}, {}
    for key in sorted(keys):
        same = all(earlier[col][key] == later[col][key] for col in ('openCargo', 'fileReview'))
        if key in decisions:
            require(same, 'Original review no longer matches '+key)
            reviewed[key] = checked_row(key, decisions[key], later)
        elif not same:
            changed[key] = additions(key, earlier, later)
    digest = sha(''.join(f"{key}  {r['manifestRowSha256']}\n" for key, r in reviewed.items()).encode())
    require(digest == ROW_SHA, 'Different historical manifest rows')
    counts = dict(openCargo=len(keys), unchanged=len(keys)-len(changed), changed=len(changed),
                  changedTargetRows=sum(len(r['targets']) for r in changed.values()),
                  categories=Counter(r['category'] for r in changed.values()),
                  newSourcePaths=sum(len(r['newSourcePaths']) for r in changed.values()),
                  addedRanges=sum(len(r['addedRanges']) for r in changed.values()),
                  addedExcerptNotices=sum(r['addedExcerptNotices'] for r in changed.values()),
                  addedDirectNotices=sum(len(r['directNotices']) for r in changed.values()),
                  reviewedKeys=len(reviewed), reviewedSourceFiles=sum(r['sourceFiles'] for r in reviewed.values()),
                  reviewedTargetRows=sum(len(r['targets']) for r in reviewed.values()),
                  reviewedNoticeOccurrences=sum(r['noticeOccurrences'] for r in reviewed.values()))
    return dict(control=CONTROL, candidate=CANDIDATE, worksheetSha256=WORKSHEETS, sourceTableSha256=TABLE_SHA,
                reviewedRowsSha256=digest, counts=counts, sourceIdentifications=reviewed, additions=changed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('control', type=Path, help='982ec3a9 notice-files-01.json')
    parser.add_argument('candidate', type=Path, help='bb98cf11 notice-files-01.json')
    parser.add_argument('output', type=Path, help='New private JSON file')
    args = parser.parse_args()
    result = compare(read_worksheet(args.control, CONTROL), read_worksheet(args.candidate, CANDIDATE),
                     source_decisions(REVIEW.read_text(encoding='utf-8')))
    with args.output.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write('\n')
