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
import wix_sdk_selected as pins
import wix_sources as source
import wix_sdk_offline as offline

sys.path.insert(0, str(HERE.parent / 'offline'))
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


def match(report, raw, revision, pack_sha256, sdk=None):
    """Match the effective TAR to a particular project and, for native runs, the saved binder."""
    record = json.loads(raw)
    pins.require(re.fullmatch('[a-f0-9]{40}', revision) and record['revision'] == revision
                 and re.fullmatch('[a-f0-9]{64}', pack_sha256) and record['projectPackSha256'] == pack_sha256,
                 'Different candidate revision or project pack')
    keys = ('originalReferenceSha256', 'originalTextsSha256', 'iconSha256', 'selectedPathsSha256', 'contentsSha256')
    pins.require('editedDiagnostic' not in record and record['historicalPreviewMatched'] is True
                 and all(record[k] == report[k] for k in keys)
                 and record['inputs']['wix.tar.gz'] == report['sourceSha256'],
                 'Different WiX comparison inputs')
    pins.require(record['sdkBuilt'] is (sdk is not None) and ('nativeReceipt' in record) == (sdk is not None),
                 'Supply the saved SDK for native comparisons only')
    result = dict(report, revision=revision, projectPackSha256=pack_sha256, comparisonSha256=pins.digest(raw))
    if sdk is not None:
        checks = source.private_receipts
        with pins.subset_identity(source.sdk, report['sourceSha256']):
            offline.verify_build(checks, record['nativeReceipt'])
        expected = checks.candidate.PRIVATE_SDK
        pins.require(record['sdkSha256'] == expected, 'Unexpected SDK digest')
        pins.checked(sdk, expected)
        result['verifiedSdkSha256'] = expected
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', type=Path, help='Directory with only texts-originals.zip and stub.ico')
    parser.add_argument('output', type=Path, help='Private directory for wix.tar.gz and receipt.json')
    parser.add_argument('--verify', action='store_true', help='Repeat the comparison against existing files')
    parser.add_argument('--match', nargs=3, metavar=('REPORT', 'REVISION', 'PACK_SHA256'),
                        help='Match an original candidate comparison during verification')
    parser.add_argument('--sdk', type=Path, help='Saved private.nupkg for a native comparison')
    args = parser.parse_args()
    if args.match and not args.verify or args.sdk and not args.match:
        parser.error('--match requires --verify and --sdk requires --match')
    os.umask(0o077)
    run = verify if args.verify else prepare
    checked = run(args.inputs, args.output)
    if args.match:
        path, revision, pack = args.match
        checked = match(checked, Path(path).read_bytes(), revision, pack, args.sdk)
    sys.stdout.buffer.write(pins.encode(checked))
