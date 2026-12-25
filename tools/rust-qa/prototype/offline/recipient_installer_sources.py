"""Check actual x64 source inputs against the two-download recipe in a disconnected observer."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sys
import tarfile
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
from recipient_installer import INSTALLER_ONLY, PROJECT, digest, listed, project, require, unique
from recipient_outputs import checked, check_tree

saved = sys.path[:]
try:
    sys.path[:0] = [str(HERE / 'windows'), str(HERE.parent / 'msi')]
    import git_imports
    import recipient_imports as imports
    import recipient_candidate
    from recipient_wix_texts import verify_wix
finally:
    sys.path[:] = saved

REBUILT = '218a5f939c6202934640aaede95d9d012e6a499a1ffa9b9b35979499a2ee55ea'


def restore(revision, listing, listing_sha256, archives, early):
    """Allow the recipient to start from the project ZIP before compiling any input."""
    source = listed(revision, listing, listing_sha256)[PROJECT]
    project.restore(archives / source['archive'], revision, source, early)


def microsoft(bundle, rebuilt, downloads, records):
    """Compare editable sources and both notices with the three independently regenerated libraries."""
    data = checked(bundle, imports.SELECTION)
    result = json.loads(checked(rebuilt, REBUILT), object_pairs_hook=unique)
    require(result['sourceTarSha256'] == imports.SELECTION and result['rebuilt'] == imports.EXPECTED,
            'Different import reconstruction')
    notices = ('license-mit', 'license-apache-2.0')
    with tarfile.open(fileobj=BytesIO(data), mode='r:') as source:
        manifest = source.extractfile('source-sha256.txt').read()
        hashes = {item.name: digest(source.extractfile(item).read()) for item in source
                  if item.name != 'source-sha256.txt'}
    require(digest(imports.inputs.manifest(hashes)) == git_imports.CONTENTS
            and digest(manifest) == imports.inputs.SOURCE_DIGEST
            and manifest == imports.inputs.manifest({n: v for n, v in hashes.items() if n not in git_imports.GNU}),
            'Different windows-rs source files or manifest')
    for target, pin in result['rebuilt'].items():
        crate = f'windows_{target}-0.52.6'
        name = crate + '.crate'
        expected, = [v[1] for path, v in records.items() if Path(path).name == name]
        with tarfile.open(fileobj=BytesIO(checked(downloads / name, expected)), mode='r:gz') as package:
            def read(path):
                return package.extractfile(crate + '/' + path).read()

            provenance = json.loads(read('.cargo_vcs_info.json'), object_pairs_hook=unique)
            require(provenance == dict(git=dict(sha1=imports.inputs.REVISION), path_in_vcs='crates/targets/' + target)
                    and all(digest(read(n)) == hashes[n] for n in notices)
                    and digest(read(imports.library(target))) == pin, 'Different import library or notice for ' + target)
    return dict(sourceFiles=len(hashes), revision=imports.inputs.REVISION, sourceTarSha256=imports.SELECTION,
                notices={n: hashes[n] for n in notices}, rebuildRecordSha256=REBUILT,
                libraries=result['rebuilt'], signatures=result['signatures'])


def verify(revision, early, downloads, bundle, rebuilt, wix, handoff, report_sha256):
    require(re.fullmatch('[a-f0-9]{40}', revision) and not handoff.is_symlink() and not downloads.is_symlink()
            and downloads.is_dir(), 'Use a full revision and regular input directories')
    report = handoff / 'installer-inputs.json'
    data = json.loads(checked(report, report_sha256), object_pairs_hook=unique)
    require(data.get('scope') == INSTALLER_ONLY and data.get('fullCandidateVerified') is False,
            'Expected a two-download installer report')
    tree, pack, row, facts = recipient_candidate.authenticate(
        report, report_sha256, revision, handoff / 'build.json', None, local_inputs=True)
    check_tree(revision, tree)
    checked(handoff / 'project.pack', pack)
    checked(early / 'project.pack', pack)
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        project.check_pack(early / 'project.pack', revision, work / 'repository')
        records = project.inspect(early, revision, repository=work / "repository")
        changed = project.inputs.reconstruct(downloads, records, work, work / 'reduced.tar')
    windows = microsoft(bundle, rebuilt, downloads, records)
    texts = verify_wix(wix, facts['sourceBinder'])
    return dict(revision=revision, tree=tree, reportSha256=report_sha256, projectPackSha256=pack,
                buildSha256=row['buildSha256'], expectedMsiSha256=row['msiSha256'],
                projectInputs=len(records), planSha256=project.PLAN, projectedFiles=changed,
                reducedTarSha256=project.inputs.fixtures.REDUCED, windowsRs=windows, wix=texts,
                accessVerified=False, independentRecipientVerified=False, nativeBuildVerified=False,
                completeSourceDeliveryVerified=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='mode', required=True)
    first = commands.add_parser('restore', help='Restore only the authenticated project ZIP before local builds')
    first.add_argument('revision')
    for field in ('listing', 'archives', 'early'):
        first.add_argument(field, type=Path)
    first.add_argument('--listing-sha256', required=True)
    check = commands.add_parser('verify', help='Read back the project, dependency cache and both source selections')
    check.add_argument('revision')
    for field in ('early', 'downloads', 'bundle', 'rebuilt', 'wix', 'handoff'):
        check.add_argument(field, type=Path)
    check.add_argument('--report-sha256', required=True)
    args = vars(parser.parse_args())
    os.umask(0o077)
    if args.pop('mode') == 'restore':
        restore(**args)
    else:
        print(json.dumps(verify(**args), sort_keys=True, indent=2))
