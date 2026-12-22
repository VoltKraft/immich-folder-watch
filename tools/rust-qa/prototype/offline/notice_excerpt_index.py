"""Index cited byte ranges in a pinned four-target notice_inventory.py --file-review report."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re


TARGETS = ('linux-arm64', 'linux-x64', 'windows-arm64', 'windows-x64')
SHADER = 'egui-wgpu v0.37.0'
SHADER_ROW = '4d5002157c07e2b9508ed696f1a93887569e2e5f1b77c6598406b0b8e0ef5902'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(value):
    require(isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value), 'Invalid SHA-256')
    return value


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), 'Duplicate worksheet key')
    return result


def group_files(groups, key, row):
    """Keep every source location, even when several occurrences share one shipped text."""
    cited = {}
    ranges = []
    for path, source in sorted(row['files'].items()):
        require(source['ranges'], 'Missing source ranges for ' + key)
        offsets = set()
        for span in sorted(source['ranges'], key=lambda item: item['start']):
            text = digest(span['sha256'])
            name = 'source-notices/' + text + '.txt'
            start, size = span['start'], span['bytes']
            require(type(start) is int and start >= 0 and start not in offsets
                    and type(size) is int and size > 0, 'Invalid or duplicate range for ' + key)
            offsets.add(start)
            cited[name] = text
            ranges.append(text)
            group = groups.setdefault(text, dict(notice=name, bytes=size, references=[]))
            require(group['bytes'] == size, 'Inconsistent size for ' + name)
            group['references'].append(dict(cargo=key, file=path, fileSha256=digest(source['sha256']), start=start))
    require(cited == {n: h for n, h in row['notices'].items() if n.startswith('source-notices/')},
            'Unmatched packaged excerpt for ' + key)
    return ranges


def check_shader(row, entry, targets):
    """Only the reviewed replacement shader has neither upstream ranges nor XML grants."""
    def fingerprint(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

    projection = dict(archiveSha256='a1377083903719a01aabeb8037ab9d74510e6a9d54ba69418edd12c17d246ab4',
                      reviewSha256='ea9d678a93fd0ae66c65649e4310186c5390a99829c360cb7cb925b788259ba2')
    # Pin all twelve compiler inputs and the replacement action, plus the five repository texts.
    require(row['files'] == row['grants'] == {} and row['selected'] == 'MIT'
            and entry.get('declared') == 'MIT OR Apache-2.0'
            and row.get('sourceProjection') == projection
            and row['archiveSha256'] == row['compilerTree'].get('originalSha256')
            and fingerprint(row['compilerTree']) == '421237d5ce7a633c2a872d4e66ebc4bcfea44b8b5be42ad6f267e45f3324dbb5'
            and fingerprint(row['notices']) == '340392c25288304ecd3199467d0fccc4335c71ae52fbf308c8ecd2fd6e31ea0c'
            and row['targets'] == dict.fromkeys(TARGETS)
            and entry['manifestRowSha256'] == dict.fromkeys(TARGETS, SHADER_ROW),
            'Different replacement shader evidence')
    for target in targets.values():
        changed = target['modifiedSources'].get(SHADER)
        require(isinstance(changed, dict) and changed.get('verifiedReconstruction') == projection,
                'Missing or different replacement shader reconstruction')


def index(raw, revision, sha256):
    """Verify the supplied report identity and cross-check its indexes without opening package files."""
    require(hashlib.sha256(raw).hexdigest() == sha256, 'Different worksheet SHA-256')
    report = json.loads(raw, object_pairs_hook=unique)
    require(re.fullmatch('[a-f0-9]{40}', revision) and report['revision'] == revision, 'Different revision')
    targets, opened, review = report['targets'], report['openCargo'], report.get('fileReview', {})
    require(set(targets) == set(TARGETS), 'Expected the four portable targets')
    require(opened and len(opened) == report['distinctOpenCargo'] and opened.keys() == review.keys(),
            'Missing or inconsistent file review')
    counts = Counter()
    groups, cargo, queue, protocols = {}, {}, [], []
    projections = []
    for key, row in sorted(review.items()):
        entry = opened[key]
        pins = entry['manifestRowSha256']
        projected = key == SHADER and (
            'sourceProjection' in row or SHADER_ROW in pins.values()
            or any(key in target['modifiedSources'] for target in targets.values()))
        if projected:
            check_shader(row, entry, targets)
        require(row['conclusion'] == 'NOASSERTION' and entry['selected'] == row['selected']
                and entry['archiveSha256'] == digest(row['archiveSha256'])
                and entry['notices'] == len(row['notices']) and entry['attributedSources'] == len(row['files'])
                and entry['protocolGrants'] == len(row['grants']) and (row['files'] or row['grants'] or projected),
                'Different open Cargo evidence for ' + key)
        require(pins and pins.keys() == row['targets'].keys() and pins.keys() <= targets.keys(),
                'Different target selection for ' + key)
        for target, pin in pins.items():
            digest(pin)
            counts[target] += 1
            changed = targets[target]['modifiedSources'].get(key)
            if changed is not None:
                require(changed['manifestRowSha256'] == pin and changed['compilerTree'] == row['compilerTree']
                        and changed['archiveSha256'] == row['archiveSha256']
                        and changed['licenseConcluded'] == row['conclusion'], 'Different modified source for ' + key)
        ranges = group_files(groups, key, row)
        cargo[key] = dict(archiveSha256=row['archiveSha256'], manifestRowSha256=pins,
                          files=len(row['files']), ranges=len(ranges), protocolGrants=len(row['grants']))
        if len(ranges) == 1:
            queue.append(dict(cargo=key, excerptSha256=ranges[0]))
        if projected:
            projections.append(key)
            cargo[key]['sourceProjection'] = row['sourceProjection']
        elif not ranges:
            protocols.append(key)

    manifests = {}
    for name, target in targets.items():
        require(counts[name] == target['openPackages']['Cargo'], 'Different target count for ' + name)
        manifests[name] = dict(manifestSha256=digest(target['manifestSha256']), openCargo=counts[name])
    shared = [g for g in groups.values() if len({r['cargo'] for r in g['references']}) > 1]
    summary = dict(openCargo=len(cargo), targetRows=counts.total(), files=sum(c['files'] for c in cargo.values()),
                   ranges=sum(c['ranges'] for c in cargo.values()), excerpts=len(groups),
                   sharedExcerpts=len(shared), cargoSharingExcerpts=len({r['cargo'] for g in shared for r in g['references']}),
                   singleRangeCargo=len(queue), protocolOnlyCargo=len(protocols))
    result = dict(revision=revision, worksheetSha256=sha256, counts=summary, targets=manifests, cargo=cargo,
                  excerpts=groups, singleRange=sorted(queue, key=lambda item: (item['excerptSha256'], item['cargo'])),
                  protocolOnly=protocols)
    if projections:
        summary['projectionOnlyCargo'] = len(projections)
        result['projectionOnly'] = projections
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True, help='Full package commit')
    parser.add_argument('--sha256', required=True, help='Expected SHA-256 of the file review, including its newline')
    parser.add_argument('worksheet', type=Path)
    args = parser.parse_args()
    print(json.dumps(index(args.worksheet.read_bytes(), args.revision, args.sha256), indent=2, sort_keys=True))
