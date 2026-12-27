"""Prepare an x64-only recipe comparison from two original Actions ZIPs and locally built files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate_msi_source as msi
from candidate_msi_source import PROJECT, digest, require, unique
from candidate_packs import archive
import candidate_project as project
import candidate_receipt as receipt
from recipient_outputs import INSTALLER_ONLY, PORTABLE

FINAL = 'private-rust-msi-x64'


def selected(revision, listing):
    """Use the complete Windows listing, but only consume the two requested downloads."""
    entries = listing['artifacts']
    require(type(listing['total_count']) is int and listing['total_count'] == len(entries) == len(receipt.WINDOWS)
            and {e['name'] for e in entries} == {name + '-' + revision for name in receipt.WINDOWS},
            'Expected the complete Windows listing')
    run = entries[0]['workflow_run']['id']
    require(type(run) is int and run > 0, 'Invalid run')
    seen, downloads, times = set(), {}, {}
    for entry in entries:
        workflow = entry['workflow_run']
        index = entry['id']
        require(workflow['head_sha'] == revision and workflow['head_branch'] == 'rewrite/rust'
                and all(type(workflow[k]) is int and workflow[k] == receipt.REPOSITORY
                        for k in ('repository_id', 'head_repository_id'))
                and type(workflow['id']) is int and workflow['id'] == run
                and type(index) is int and index > 0 and index not in seen, 'Different workflow or repeated artifact')
        seen.add(index)
        kind = entry['name'].removesuffix('-' + revision)
        if kind not in (PROJECT, FINAL):
            continue
        times[kind] = receipt.interval(entry)
        size = entry['size_in_bytes']
        require(type(size) is int and size > 0 and type(entry['expired']) is bool
                and re.fullmatch('sha256:[a-f0-9]{64}', entry['digest']), 'Invalid download metadata')
        downloads[kind] = dict(id=index, run=run, archive=entry['name'] + '.zip', bytes=size,
                               sha256=entry['digest'][7:], expired=entry['expired'],
                               created=entry['created_at'], expires=entry['expires_at'])
    start, end = times[PROJECT]
    created, expires = times[FINAL]
    require(start <= created and expires < end, 'Installer outside project retention window')
    return downloads


def listed(revision, listing, listing_sha256):
    require(re.fullmatch('[a-f0-9]{40}', revision) and PROJECT in receipt.expected_names(revision),
            'Use a full revision with the early Windows project')
    require(listing.is_file() and not listing.is_symlink(), 'Use a regular listing')
    raw = listing.read_bytes()
    require(digest(raw) == listing_sha256, 'Different Windows listing')
    return selected(revision, json.loads(raw, object_pairs_hook=unique))


def prepare(revision, listing, listing_sha256, archives, local_inputs, output, first_parent_count=None):
    downloads = listed(revision, listing, listing_sha256)
    require(not output.exists() and not output.is_symlink(), 'Use a fresh destination')
    guard = local_inputs / 'process-guard' / msi.GUARD
    portable = local_inputs / PORTABLE
    require(not local_inputs.is_symlink() and not guard.parent.is_symlink()
            and all(path.is_file() and not path.is_symlink() for path in (guard, portable)),
            'Use regular local files')
    source, final = downloads[PROJECT], downloads[FINAL]
    path = archives / final['archive']
    require(path.is_file() and not path.is_symlink() and path.stat().st_size == final['bytes'],
            'Different installer ZIP or byte count')
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        early = Path(tmp) / 'early'
        project.restore(archives / source['archive'], revision, source, early)
        result = Path(tmp) / 'result'
        result.mkdir(mode=0o700)
        with archive(archives, final) as last:
            row, facts, record = msi.final_download(last, revision, 'x64', source, (early / 'LICENSE').read_bytes(),
                                                    guard.read_bytes(), portable.read_bytes(),
                                                    first_parent_count=first_parent_count)
            (result / 'build.json').write_bytes(last.read('build.json'))
        support = {'process-guard/' + msi.GUARD: facts['processGuard']['sha256'],
                   'process-guard/compiler.json': record,
                   'message-resource/' + msi.MESSAGE: facts['eventMessages']['sha256'],
                   'message-resource/compiler.json': facts['eventMessages']['compilerSha256']}
        binary = dict(sourceId=source['id'], files=facts['files'], supportFiles=support)
        with msi.spdx_modules():
            from recipient_binding import local_inputs as check_local_inputs
            check_local_inputs(portable, binary, facts)
        pack = result / 'project.pack'
        (early / pack.name).rename(pack)
        with pack.open('rb') as stream:
            pin = hashlib.file_digest(stream, 'sha256').hexdigest()
        inputs = dict(id=source['id'], run=source['run'], sha256={pack.name: pin})
        tree = msi.git('rev-parse', revision + '^{tree}').decode('ascii').strip()
        report = dict(scope=INSTALLER_ONLY, revision=revision, tree=tree, listingSha256=listing_sha256,
                      firstParentCount=int(row['version'][4:]), historyCountVerified=first_parent_count is None,
                      downloads=downloads, sources={PROJECT: inputs}, installers=dict(x64=row),
                      windowsBinaries=dict(x64=binary), fullCandidateVerified=False, accessVerified=False,
                      independentRecipientVerified=False, distributionApproved=False)
        encoded = (json.dumps(report, indent=2, sort_keys=True) + '\n').encode()
        (result / 'installer-inputs.json').write_bytes(encoded)
        result.rename(output)
    return digest(encoded)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    for name in ('listing', 'archives', 'local_inputs', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--listing-sha256', required=True, help='Independently authenticated Windows listing SHA-256')
    parser.add_argument('--first-parent-count', type=int,
                        help='Only in a one-commit checkout. Authenticate this count separately from both ZIPs.')
    args = parser.parse_args()
    os.umask(0o077)
    print(prepare(**vars(args)) + '  installer-inputs.json')
