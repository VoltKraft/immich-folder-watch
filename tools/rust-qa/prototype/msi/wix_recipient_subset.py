"""Reconstruct the private WiX comparison TAR offline from the original text ZIP and stub icon."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import wix_candidate_sources as editable
import wix_candidate_terms as documents
import wix_project_texts as recipes
import wix_sdk_selected as pins
import wix_sources as source
import wix_sdk_offline as offline

sys.path.insert(0, str(HERE.parent / 'offline'))
import recipient_sdk
import recipient_subset as observer
sys.path.pop(0)


def directory(folder, names):
    pins.require(folder.is_dir() and not folder.is_symlink() and not folder.is_junction()
                 and {p.name for p in folder.iterdir()} == set(names), 'Unexpected WiX directory contents')
    for entry in folder.iterdir():
        pins.require(entry.is_file() and not entry.is_symlink() and entry.stat().st_nlink == 1,
                     'Expected a single regular WiX file')


def inputs(folder):
    expected = {'texts-originals.zip': pins.TEXTS, 'stub.ico': pins.ICON}
    directory(folder, expected)
    files = observer.source_files('selected', folder, expected)
    pins.check_contents(files)
    pins.require(pins.digest(files[source.ERRORS + '.resources']) == pins.RESOURCE, 'Different DTF resource')
    trace = ''.join(observer.PREFIX + name + '\n' for name in sorted(files))
    pins.require(observer.PREFIX == 'wix-' + source.sdk.WIX_REVISION + '/'
                 and pins.digest(trace.encode()) == source.PATHS, 'Different WiX compiler paths')
    return files


def receipt(digest):
    pins.require(digest != pins.UPSTREAM, 'The subset must have its own archive digest')
    return dict(sourceRevision=source.sdk.WIX_REVISION, originalReferenceSha256=pins.UPSTREAM,
                originalTextsSha256=pins.TEXTS, iconSha256=pins.ICON, resourceSha256=pins.RESOURCE,
                selectedPathsSha256=source.PATHS, contentsSha256=pins.CONTENTS, files=1029,
                sourceSha256=digest, sdkBuilt=False, productMsiBuilt=False,
                independentRecipient=False, distributionApproved=False)


def verify(folder, output):
    """Regenerate from the two authenticated inputs before trusting either output."""
    directory(output, {'wix.tar.gz', 'receipt.json'})
    expected = observer.compressed_digest(inputs(folder))
    pins.checked(output / 'wix.tar.gz', expected)
    report = receipt(expected)
    pins.require((output / 'receipt.json').read_bytes() == pins.encode(report), 'Different WiX subset receipt')
    return report


def prepare(folder, output):
    pins.require(not output.exists() and not output.is_symlink(), 'Use a new private output directory')
    files = inputs(folder)
    with TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / 'subset'
        stage.mkdir(mode=0o700)
        digest = pins.write_subset(stage / 'wix.tar.gz', observer.PREFIX, files)
        (stage / 'receipt.json').write_bytes(pins.encode(receipt(digest)))
        report = verify(folder, stage)
        stage.rename(output)
    return report


# Common to the original, unedited replays at 3fd136ff and 8d59f015.
ADAPTATIONS = '5f60c35c2a96c62de04a8ab7ceb9c1ab8a5cd994c27a8d33e84fecbe914ec0a5'
LINUX_MANAGED = 'a707f5ffdd10fd49d6c3d8e567a2053c9ac202c1d4efd4a3a005fd9be160e22b'
MODES = {'preview': set(), 'managed': {'managed', 'layout', 'layoutSha256', 'patchSha256'},
         'native': {'nativeReceipt', 'sdkSha256'}}


def match(report, raw, mode, revision, tree, pack_sha256, sdk=None):
    """Match the original report to a specific project, comparison mode and effective TAR."""
    pins.require(mode in MODES and (mode == 'native') == (sdk is not None),
                 'Supply the saved SDK for native comparisons only')
    result = check_record(report, raw, mode, revision, tree, pack_sha256)
    if mode == 'native':
        expected = source.private_receipts.candidate.PRIVATE_SDK
        pins.checked(sdk, expected)
        result['verifiedSdkSha256'] = expected
    return result


def check_record(report, raw, mode, revision, tree, pack_sha256):
    """Check the report alone. Only match() checks the saved SDK on the authorized host."""
    pins.require(mode in MODES, 'Unknown comparison mode')
    record = json.loads(raw)
    pins.require(re.fullmatch('[a-f0-9]{40}', revision) and re.fullmatch('[a-f0-9]{40}', tree)
                 and re.fullmatch('[a-f0-9]{64}', pack_sha256), 'Invalid project identity')
    identity = dict(revision=revision, tree=tree, projectPackSha256=pack_sha256)
    keys = ('originalReferenceSha256', 'originalTextsSha256', 'iconSha256', 'selectedPathsSha256', 'contentsSha256')
    expected = dict(identity, **{k: report[k] for k in keys}, historicalPreviewMatched=True,
                    recipeManifestSha256=recipes.MANIFEST, sourceManifestSha256=editable.MANIFEST,
                    sdkBuilt=mode == 'native', independentRecipient=False, productMsiBuilt=False,
                    distributionApproved=False)
    if mode == 'native' or 'windowsNotices' in record:
        pins.require('windowsNotices' in record and pins.encode(record['windowsNotices']) == pins.encode(documents.expected()),
                     'Different or missing Windows notice record')
        expected['windowsNotices'] = record['windowsNotices']
    preview = {'files', 'nativeUnits', 'stagedSha256', 'suppliedSha256'}
    fields = preview | expected.keys() | {'adaptations', 'inputs', 'comparisonRevision'} | MODES[mode]
    canonical = source.sdk.binding.canonical
    pins.require(raw == pins.encode(record) and set(record) == fields
                 and pins.encode({k: record[k] for k in expected}) == pins.encode(expected)
                 and canonical(record['adaptations']) == ADAPTATIONS
                 and record['inputs']['wix.tar.gz'] == report['sourceSha256'],
                 'Different WiX comparison inputs or mode')
    pins.compare_preview({k: record[k] for k in preview}, record['inputs'], record['comparisonRevision'])
    result = dict(report, **identity, comparisonSha256=pins.digest(raw), comparisonMode=mode,
                  sdkBuilt=record['sdkBuilt'])
    if 'windowsNotices' in record:
        result['windowsNotices'] = record['windowsNotices']
    if mode == 'managed':
        pins.require(record['layoutSha256'] == canonical(record['layout']) == offline.LAYOUT
                     and record['patchSha256'] == offline.PATCH and canonical(record['managed']) == LINUX_MANAGED,
                     'Different Linux managed comparison')
    if mode == 'native':
        native = record['nativeReceipt']
        # The nested object is serialized with LF. The SDK reader expects Windows receipt bytes.
        recipient_sdk.sdk_record(pins.encode(native).replace(b'\n', b'\r\n'), report['sourceSha256'])
        checks = source.private_receipts
        with pins.subset_identity(source.sdk, report['sourceSha256']):
            offline.verify_build(checks, native)
        expected_sdk = checks.candidate.PRIVATE_SDK
        pins.require(record['sdkSha256'] == expected_sdk, 'Unexpected SDK digest')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', type=Path, help='Directory with only texts-originals.zip and stub.ico')
    parser.add_argument('output', type=Path, help='Private directory for wix.tar.gz and receipt.json')
    parser.add_argument('--verify', action='store_true', help='Repeat the comparison against existing files')
    parser.add_argument('--match', nargs=5, metavar=('MODE', 'REPORT', 'REVISION', 'TREE', 'PACK_SHA256'),
                        help='Verify the original preview, managed or native comparison')
    parser.add_argument('--sdk', type=Path, help='Saved private.nupkg for a native comparison')
    args = parser.parse_args()
    if args.match and not args.verify or args.sdk and not args.match:
        parser.error('--match requires --verify and --sdk requires --match')
    os.umask(0o077)
    run = verify if args.verify else prepare
    checked = run(args.inputs, args.output)
    if args.match:
        mode, path, revision, tree, pack = args.match
        checked = match(checked, Path(path).read_bytes(), mode, revision, tree, pack, args.sdk)
    sys.stdout.buffer.write(pins.encode(checked))
