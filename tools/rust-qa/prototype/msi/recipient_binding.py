"""Cross-check a returned Windows binding record without moving the private SDK to the observer."""
import json
import os
from pathlib import Path
import re
import subprocess

import wix_recipient_subset as wix
from wix_sdk_selected import checked, digest, encode, require

ROOT = Path(__file__).resolve().parents[4]
PORTABLE = 'immich-folder-watch-windows-x64.zip'
SUPPORT = ('message-resource/ImmichFolderWatchMessages.dll', 'message-resource/compiler.json',
           'process-guard/process-guard.dll', 'process-guard/compiler.json')


def tool(revision, name):
    """Use the authenticated product tree even from a newer observer checkout."""
    path = revision + ':tools/rust-qa/prototype/msi/' + name
    raw = subprocess.check_output(['git', '--no-replace-objects', 'cat-file', 'blob', path], cwd=ROOT,
                                  env=dict(os.environ, GIT_ALLOW_PROTOCOL='', GIT_NO_LAZY_FETCH='1'))
    return digest(raw)


def local_inputs(portable, binary, build):
    """Compare the original five local inputs with the producer records and each other."""
    folder = portable.parent
    require(portable.name == PORTABLE and not folder.is_symlink() and not folder.is_junction(),
            'Expected the original local portable path')
    expected = {name: binary['supportFiles'][name] for name in SUPPORT}
    groups = ('message-resource', 'process-guard')
    require({path.name for path in folder.iterdir()} == {*groups, PORTABLE}, 'Unexpected local inputs')
    for name in groups:
        path = folder / name
        require(path.is_dir() and not path.is_symlink() and not path.is_junction(), 'Different support directory')
        require({name + '/' + p.name for p in path.iterdir()} == {k for k in SUPPORT if k.startswith(name + '/')},
                'Unexpected support files')
    files = {path: checked(folder / path, pin) for path, pin in expected.items()}
    messages = build['eventMessages']
    guard = build['processGuard']
    require(expected[SUPPORT[0]] == messages['sha256'] and expected[SUPPORT[1]] == messages['compilerSha256']
            and expected[SUPPORT[2]] == guard['sha256'] == guard['repeatedSha256']
            and encode(json.loads(files[SUPPORT[3]])) == encode(guard), 'Different local support records')
    return expected | {PORTABLE: build['archiveSha256']}


def verify(projects, report_sha256, build, linked, portable, native, recipient_sha256, subset_sha256):
    """Called after recipient_outputs has matched the tree, portable ZIP, MSI and build.json."""
    require(re.fullmatch('[a-f0-9]{64}', subset_sha256), 'Invalid WiX subset SHA-256')
    raw = checked(linked / 'recipient.json', recipient_sha256)
    bound = json.loads(raw)
    require(isinstance(bound, dict) and bound.get('rebuilt') is True and bound.get('usedLocalInputs') is True
            and isinstance(bound.get('wixComparison'), dict), 'Expected a native binding from local inputs')
    native_raw = checked(Path(native), bound['wixComparison'].get('comparisonSha256'))
    revision, tree = projects['revision'], projects['tree']
    pack = projects['sources']['windows-project-sources']['sha256']['project.pack']
    row = projects['installers']['x64']
    binary = projects['windowsBinaries']['x64']
    require(row['sourceId'] == binary['sourceId'] and binary['files'] == build['files']
            and row['version'] == build['version'] and build['builderSha256'] == tool(revision, 'candidate.py')
            and row['sdkSha256'] == build['sdkSha256'] == wix.source.private_receipts.candidate.PRIVATE_SDK,
            'Different authenticated binding inputs')
    inputs = local_inputs(portable, binary, build)
    comparison = wix.check_record(wix.receipt(subset_sha256), native_raw, 'native', revision, tree, pack)
    # This field records the Windows check. The observer never receives the SDK.
    comparison['verifiedSdkSha256'] = row['sdkSha256']
    expected = dict(revision=revision, tree=tree, projectPackSha256=pack, version=row['version'],
                    reportSha256=report_sha256, recipeMatched=True, rebuilt=True, usedLocalInputs=True,
                    localInputs=inputs, packageCode=build['packageCode'], builderSha256=build['builderSha256'],
                    versionProviderSha256=tool(revision, 'recipient_candidate.py'), expectedMsiSha256=row['msiSha256'],
                    msiSha256=row['msiSha256'], buildSha256=row['buildSha256'], wixComparison=comparison,
                    independentRecipient=False, distributionApproved=False)
    require(raw == encode(expected), 'Different recipient binding record')
    return dict(bindingRecordMatched=True, recipientSha256=recipient_sha256, nativeSha256=digest(native_raw),
                subsetSha256=subset_sha256, localInputs=inputs, sdkBytesCheckedByObserver=False)
