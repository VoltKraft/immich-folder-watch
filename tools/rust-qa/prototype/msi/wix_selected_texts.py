"""Recreate the historical WiX text selections without the full TAR on the recipient machine."""
import argparse
import json
import os
from pathlib import Path
import sys
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_upstream as upstream
from inventory import require, sha, write

sdk, source, cli = upstream.sdk, upstream.source, upstream.cli
PROFILES = {
    'cli': (857, '0c4e37054eccc5e752fe4e984018d60950c9ad0dff1ff8c0e4c3d3a90321af30', cli.SELECTION),
    'texts': (1028, '4177110fafde8b6c805b6243bb638d585350322a43b0a62e25642768fedaa162', cli.TEXTS),
}
EXCLUDED = {
    source.ICON: '141e7f84586d0fcf987560ed5d5aa5985caa4316d63886998d9c4c807509ad58',
    source.ERRORS + '.resources': 'eaa880aa657c889822aa74d0faefcd4c530bb3bc3de294c1f0c4ea8382559edc',
}


def validate(files, profile):
    source.check_texts(files)
    require(all(k.startswith('src/') or k in ('LICENSE.TXT', 'OSMFEULA.txt') for k in files),
            'Expected only upstream texts')
    require((source.ERRORS + '.txt' in files) == (profile == 'texts'), 'Different error table selection')
    require(len(files) == PROFILES[profile][0], 'Different input count')


def prepare(profile, archive, selection, output):
    """Operator only. Use the known selection as a path list. Read every byte from the pinned TAR."""
    _, expected, final = PROFILES[profile]
    with ZipFile(sdk.original(selection, final)) as index:
        paths = {k for k in index.namelist() if k.startswith('src/') or k in ('LICENSE.TXT', 'OSMFEULA.txt')}
    with tarfile.open(fileobj=sdk.original(archive, sdk.WIX_SOURCE), mode='r:gz') as tree:
        files = upstream.originals(tree, paths)
    validate(files, profile)
    with TemporaryDirectory(dir=output.parent) as root:
        path = Path(root) / 'originals.zip'
        write(path, files)
        require(sha(path.read_bytes()) == expected, 'Different original texts')
        os.link(path, output)
    return dict(members=len(files), sha256=expected)


def adaptations(files, work, reference, mit):
    # The direct profile has neither SDK props nor a DTF message table.
    generator = work / sdk.text.GENERATOR
    sdk.put(generator, files[source.GENERATOR])
    sdk.text.prepare(work)
    config = work / 'wix.exe.config'
    sdk.put(config, files[source.CONFIG])
    redirects = reference['bindings']['newerLocalVersions']
    legacy = {'System.Collections.Immutable', 'System.Runtime.CompilerServices.Unsafe'}
    tokens = {name: dict(token='b03f5f7f11d50a3a' if name in legacy else 'cc7b13ffcd2ddd51') for name in redirects}
    sdk.apply_bindings(config, tokens, redirects)
    raw = config.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    require(len(redirects) == 7 and sha(raw) == reference['originalHost']['wix.exe.config'],
            'Different redirects')
    header, marker, _ = files[upstream.SIMPLE].partition(b'// VERSION:')
    require(marker and b'The Outercurve Foundation' in header, 'Missing SimpleJson attribution')
    body = mit[mit.index(b'Permission is hereby granted'):]
    return {'adapted/' + source.GENERATOR: generator.read_bytes(),
            'adapted/' + source.CONFIG: source.with_notice(files[source.CONFIG], raw),
            'notices/SimpleJson.txt': header + body.replace(b'\n', b'\r\n')}


def recover(profile, originals, license_file, output):
    _, expected, final = PROFILES[profile]
    with ZipFile(sdk.original(originals, expected)) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    validate(files, profile)
    reference = json.load(sdk.original(upstream.REFERENCE, upstream.PIN))
    mit = sdk.original(license_file, upstream.MIT).read()
    common = dict(revision=upstream.REVISION, sourceRevision=sdk.WIX_REVISION,
                  msiSha256=dict(x64=upstream.MSI, arm64=upstream.ARM64), distributionApproved=False)
    with TemporaryDirectory(dir=output.parent) as root:
        work = Path(root)
        files.update(adaptations(files, work, reference, mit))
        if profile == 'cli':
            key = 'direct.json'
            record = dict(common, **reference, originalSelectionSha256=cli.TEXTS, textFiles=len(files),
                          nativeFiles=len(cli.native_files(files)))
        else:
            key = 'selection.json'
            files['adapted/' + source.PROPS] = sdk.expand(files[source.PROPS])
            count, data = source.error_table(files[source.ERRORS + '.txt'])
            require(count == 396 and sha(data.replace(b'\n', b'\r\n')) == EXCLUDED[source.ERRORS + '.resources'],
                    'Different regenerated messages')
            record = dict(common, textFiles=len(files), sourceSha256=sdk.WIX_SOURCE, selectedPathsSha256=source.PATHS,
                          excluded=EXCLUDED, dtfMessages=count, regeneratedDtfSha256=sha(data), sdkSha256=upstream.SDK,
                          configNoticeRestoredInSelectionOnly=True, sdkRebuilt=False, operatorVerified=False)
        source.check_texts(files)
        path = work / 'result.zip'
        result = upstream.stage(files, key, record, path, final)
        os.link(path, output)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'recover'])
    parser.add_argument('profile', choices=PROFILES)
    parser.add_argument('input', type=Path, help='Original WiX TAR for prepare, selected originals ZIP for recover')
    parser.add_argument('reference', type=Path, help='Reviewed selection for prepare, MIT text for recover')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    run = prepare if args.action == 'prepare' else recover
    report = run(args.profile, args.input, args.reference, args.output)
    print(json.dumps(dict(report, action=args.action, profile=args.profile, distributionApproved=False,
                          independentRecipient=False, sdkBuilt=False), sort_keys=True))
