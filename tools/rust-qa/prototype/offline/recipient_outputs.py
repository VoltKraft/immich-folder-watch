"""Compare x64 files to an authenticated candidate report. This does not attest who built them."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
INSTALLER_ONLY = 'windows-x64-installer-only'
TAR = 'portable/immich-folder-watch-linux-x64.tar.gz'
BUNDLE = 'flatpak/immich-folder-watch.flatpak'
BUILD = 'flatpak/build.json'
NOTEBOOK = 'job-notebook'
COMPILER = 'consumer-compiler.json'
PORTABLE = 'immich-folder-watch-windows-x64.zip'
MSI = 'prototype.msi'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), 'Repeated report field')
    return data


def checked(path, expected):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size, 'Expected a nonempty regular file')
    raw = path.read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    require(actual == expected, f'Different {path.name}, got SHA-256 {actual}')
    return raw


def check_tree(revision, tree):
    actual = subprocess.check_output(['git', '--no-replace-objects', 'rev-parse', '--verify', revision + '^{tree}'],
                                     cwd=ROOT, text=True, env=dict(os.environ, GIT_ALLOW_PROTOCOL='',
                                                                 GIT_NO_LAZY_FETCH='1')).strip()
    require(actual == tree, 'Different project tree')


def check_linux(revision, tree, root, hashes):
    # Check all five files before importing the authenticated bundle. Use those same bytes.
    files = {key: checked(root / ('portable/' + key if key in (NOTEBOOK, COMPILER) else key), hashes[key])
             for key in (TAR, BUILD, BUNDLE, NOTEBOOK, COMPILER)}
    compiler = json.loads(files[COMPILER], object_pairs_hook=unique)
    require(compiler['revision'] == revision and compiler['target'] == 'x86_64-unknown-linux-gnu'
            and compiler['executableSha256'] == hashes[NOTEBOOK], 'Different Notebook identity')
    check_tree(revision, tree)
    verify = runpy.run_path(str(Path(__file__).resolve().parent.parent / 'flatpak/verify_inventory.py'))
    return verify['verify_payload'](revision, files[TAR], files[BUILD], files[BUNDLE], reject_critical=True)


def compare(revision, report, report_sha256, linux=None, portable=None, linked=None, binding=None):
    if binding is not None:
        require(linked and portable, 'Binding records require both --portable and --linked')
    require(linux or portable or linked, 'Select at least one set of results')
    data = json.loads(checked(report, report_sha256), object_pairs_hook=unique)
    require(re.fullmatch('[a-f0-9]{40}', revision) and data['revision'] == revision
            and re.fullmatch('[a-f0-9]{40}', data['tree']), 'Different candidate revision or invalid tree')
    products, receipts = {}, {}
    result = dict(revision=revision, tree=data['tree'], reportSha256=report_sha256, products=products,
                  receipts=receipts, independentRecipientVerified=False, accessVerified=False, distributionApproved=False)
    if 'scope' in data:
        require(data['scope'] == INSTALLER_ONLY and data.get('fullCandidateVerified') is False and not linux,
                'Expected a Windows x64 installer comparison only')
        result.update(scope=INSTALLER_ONLY, fullCandidateVerified=False)
    if portable or linked:
        row = data.get('installers', {}).get('x64', {})
        require('portableSha256' in row, 'Repeat the current private import with the updated reader')
        require(row['revision'] == revision and row['sourceId'] == data['sources']['windows-project-sources']['id'],
                'Different Windows project')
        if portable:
            checked(portable, row['portableSha256'])
            products[PORTABLE] = row['portableSha256']
        if linked:
            checked(linked / MSI, row['msiSha256'])
            build = json.loads(checked(linked / 'build.json', row['buildSha256']), object_pairs_hook=unique)
            require(build['revision'] == revision and build['architecture'] == 'x64' and build['experimental'] is False
                    and build['sha256'] == build['repeatedSha256'] == row['msiSha256']
                    and build['archiveSha256'] == row['portableSha256'], 'Different x64 MSI build')
            products[MSI] = row['msiSha256']
            receipts['windows/build.json'] = row['buildSha256']
            if binding is not None:
                check_tree(revision, data['tree'])
                saved = sys.path[:]
                try:
                    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'msi'))
                    import recipient_binding
                    result['binding'] = recipient_binding.verify(data, report_sha256, build, linked, portable, *binding)
                finally:
                    sys.path[:] = saved
    if linux:
        hashes = data['sources']['rust-linux-inputs-x86_64']['sha256']
        require(COMPILER in hashes, 'Repeat the candidate import with --notebook-report')
        result['linuxInventory'] = check_linux(revision, data['tree'], linux, hashes)
        products.update({Path(k).name: hashes[k] for k in (TAR, BUNDLE, NOTEBOOK)})
        receipts.update({key: hashes[key] for key in (BUILD, COMPILER)})
    result['allFiveFilesMatched'] = len(products) == 5
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('report', type=Path, help='projects.json or x64-only installer-inputs.json')
    parser.add_argument('--report-sha256', required=True, help='Separately authenticated report SHA-256')
    parser.add_argument('--linux', type=Path, help='Linux results root with portable/ and flatpak/')
    parser.add_argument('--portable', type=Path, help='Inner Windows portable ZIP')
    parser.add_argument('--linked', type=Path, help='Directory with prototype.msi and build.json')
    parser.add_argument('--binding', nargs=3, metavar=('NATIVE_JSON', 'RECIPIENT_SHA256', 'SUBSET_SHA256'),
                        help='Also verify the returned binding record against local inputs and the native WiX report')
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        parser.error('Use python -IB')
    print(json.dumps(compare(**vars(parser.parse_args())), indent=2, sort_keys=True))
