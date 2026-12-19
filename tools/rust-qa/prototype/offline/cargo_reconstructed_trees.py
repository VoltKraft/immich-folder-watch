"""Rebuild the five transformed Cargo trees from the selected candidate's source kit."""
import argparse
import json
import os
from pathlib import Path
import sys
import tarfile
from tempfile import TemporaryDirectory

search = sys.path[:]
try:
    here = Path(__file__).resolve().parent
    sys.path[:0] = [str(here), str(here.parents[1] / 'combined-profile')]
    import cargo_remaining_trees as audit
    from sources import accesskit_source, hyper_util_source, source_profile, yaml_prepare
finally:
    sys.path[:] = search


REPORTS = {
    audit.STOP: '3161892f5bd4db71b16e092a175fcdfda596d872ac7edd43340dd76c12f57463',
    audit.RECHECK: '09a0bad134d5b1243351934c3e4dfe0340318af36213575864d545b30fa2f9f1',
    audit.GRANT: '20f3bf0996f3f1cfcf8572dc5eee7e28261f64ba4d25876f3309d82a051aeec7',
    audit.REVISION: '76b92d8c4f81de7a116c7c7823fbf4196c219d1f380744af5cbb477210e575b3',
    audit.DISCONNECT: 'bb37e7dcaba172c8e7c4aae5e7e47a323e0923926a647d565beb7373f3bf07f3',
    audit.SESSION: '6eb10a5dce676a9bf4716efe47acbc0afc4506994442e4be3a327b6f04774856',
}
ACCESS = 'accesskit_unix v0.24.1'


def stage(kit, cache, expected):
    """Copy only named, pinned inputs into a fresh flat directory."""
    cache.mkdir()
    seen = set()
    with tarfile.open(kit, 'r:') as tar:
        for member in tar:
            if member.name not in expected:
                continue
            name = Path(member.name).name
            audit.require(name not in seen and member.isfile() and member.size < 32 << 20,
                          'Ambiguous or invalid input ' + name)
            raw = tar.extractfile(member).read()
            audit.require(audit.sha(raw) == expected[member.name], 'Different input ' + name)
            (cache / name).write_bytes(raw)
            seen.add(name)
    audit.require(len(seen) == len(expected), 'Missing reconstruction input')


def rebuild(cache, work, approved, rows):
    def archive(key):
        return cache / Path(rows[key]['archiveMember']).name

    files, changes = accesskit_source.registry_files(archive(ACCESS), rows[ACCESS]['archiveSha256'])
    hashes = {name: audit.sha(data) for name, data in files.items()}
    hyper = hyper_util_source.reconstruct(archive(audit.HYPER), work / 'hyper-util')
    trees = {
        ACCESS: dict(files=len(files), originalSha256=rows[ACCESS]['archiveSha256'],
                     compilerTreeSha256=audit.sha(yaml_prepare.canonical(hashes)), transformations=changes),
        audit.HYPER: dict(files=hyper['fileCount'], originalSha256=hyper['archiveSha256'],
                          compilerTreeSha256=hyper['treeSha256'],
                          transformations=[dict(path=k, **v) for k, v in sorted(hyper['changes'].items())]),
    }
    text = work / 'text'
    text.mkdir()
    previous = source_profile.CACHE
    locale = os.environ.get('LC_ALL')
    try:
        source_profile.CACHE = cache
        # The upstream generator uses fileinput with the locale encoding for BidiBrackets.txt.
        if sys.platform.startswith('linux'):
            os.environ['LC_ALL'] = 'C.UTF-8'
        source_profile.construct(text, work, approved)
    finally:
        source_profile.CACHE = previous
        if locale is None:
            os.environ.pop('LC_ALL', None)
        else:
            os.environ['LC_ALL'] = locale
    for key in audit.GUI:
        trees[key] = source_profile.tree_info(text / key.split()[0])
    for key, tree in trees.items():
        audit.require(tree == rows[key]['compilerTree'], 'Different reconstructed tree for ' + key)
    return trees


def verify(verified, report, revision=audit.REVISION):
    audit.require(revision in REPORTS, 'Unreviewed candidate revision')
    raw = report.read_bytes()
    audit.require(audit.sha(raw) == REPORTS[revision], 'Different remaining tree report')
    pins = audit.check_inputs(verified, revision)
    evidence = json.loads(raw)
    audit.require(evidence['revision'] == revision and evidence['worksheetSha256'] == pins.worksheet,
                  'Different candidate or worksheet in tree report')
    records = evidence['sources']
    notices = audit.ledger.notices
    archive, used = notices.originals(verified, revision)
    kit = notices.source_tar(archive('windows-x64-sources'))
    audit.require(used['windows-x64-sources'] == evidence['archives']['windows-x64-sources'],
                  'Different candidate source kit')
    profile = audit.native.git('cat-file', 'blob', revision + ':rust/audit/gui-text-inputs.json')
    approved = json.loads(profile)
    expected = {records[key]['archiveMember']: records[key]['archiveSha256'] for key in audit.GUI | audit.PATCHED}
    for name, original in approved['originals'].items():
        path = 'inputs/artifacts/rust/gui-source-inputs/' + name
        audit.require(expected.setdefault(path, original['sha256']) == original['sha256'],
                      'Different original in GUI review')
    with TemporaryDirectory() as scratch:
        work = Path(scratch)
        stage(kit, work / 'inputs', expected)
        trees = rebuild(work / 'inputs', work, approved, records)
    return dict(revision=revision, reportSha256=REPORTS[revision], archives=used, inputs=expected,
                compilerTrees=trees, files=sum(t['files'] for t in trees.values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', choices=REPORTS, default=audit.REVISION)
    parser.add_argument('verified', type=Path)
    parser.add_argument('report', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.verified, args.report, args.revision), sort_keys=True, indent=2))
