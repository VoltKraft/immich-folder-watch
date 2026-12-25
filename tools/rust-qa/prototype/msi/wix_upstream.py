"""Recover the SDK and CLI text selections from two pinned upstream inputs without any QA transfer."""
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
import wix_recipient as cli
from inventory import require, sha, write
from license_review import encode
from recipient_msi import MSI, REVISION

REFERENCE = Path(__file__).with_name('wix-cli-reference.json')
PIN = '2d8786aec24860d58b5fc29317bfb823eb98dfb35ddfb6dc91c5f6cc0cb9df90'
MIT = '18647d26bc4c4d892a5fd29de1264d10906b3124cafa98313300ff300441c7f0'
ARM64 = 'f6532d5bd863ea691d76dabb5a9a4016f84edd46b1908a7b844e675213c16c7c'
SIMPLE = 'src/api/wix/WixToolset.Data/Json/SimpleJson.cs'
SDK = '2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0'
sdk = cli.sdk
source = cli.source


def originals(tree, paths):
    """Read only traced source paths, including the two exclusions for hash comparison."""
    prefix = f'wix-{sdk.WIX_REVISION}/'
    files = {}
    for member in tree:
        if not member.name.startswith(prefix):
            continue
        name = member.name[len(prefix):]
        if name not in paths:
            continue
        require(member.isfile() and name not in files, 'Repeated or nonregular WiX input')
        files[name] = tree.extractfile(member).read()
    require(files.keys() == paths, 'Incomplete upstream inputs')
    return files


def supplement(files, license_text, reference, work):
    """Collect the staged edits and reapply seven redirects with the copyright prolog."""
    config = work / 'wix.exe.config'
    redirects = reference['bindings']['newerLocalVersions']
    legacy = {'System.Collections.Immutable', 'System.Runtime.CompilerServices.Unsafe'}
    tokens = {n: dict(token='b03f5f7f11d50a3a' if n in legacy else 'cc7b13ffcd2ddd51') for n in redirects}
    sdk.apply_bindings(config, tokens, redirects)
    raw = config.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    require(len(redirects) == 7 and sha(raw) == reference['originalHost']['wix.exe.config'],
            'Different original redirects')
    restored = source.with_notice(files[source.CONFIG], raw)
    require(sha(restored) == cli.CONFIG, 'Different CLI configuration credit')
    header, marker, _ = files[SIMPLE].partition(b'// VERSION:')
    require(marker and b'The Outercurve Foundation' in header, 'Missing SimpleJson attribution')
    body = license_text[license_text.index(b'Permission is hereby granted'):]
    return {'adapted/' + source.GENERATOR: (work / sdk.text.GENERATOR).read_bytes(),
            'adapted/' + source.PROPS: (work / 'layout/tools/wix.props').read_bytes(),
            'adapted/' + source.CONFIG: restored,
            'notices/SimpleJson.txt': header + body.replace(b'\n', b'\r\n')}


def stage(files, key, record, path, expected):
    """Check the complete archive and every member before exposing either selection."""
    entries = {**files, key: encode(record)}
    entries['SHA256SUMS'] = ''.join(f'{sha(v)}  {k}\n' for k, v in sorted(entries.items())).encode()
    write(path, entries)
    require(sha(path.read_bytes()) == expected, 'Different archive ' + path.name)
    with ZipFile(path) as z:
        require(z.namelist() == sorted(entries) and all(z.read(k) == v for k, v in entries.items()),
                'Different readback ' + path.name)
    return dict(members=len(entries), sha256=expected)


def recover(upstream, mit, output):
    reference = json.load(sdk.original(REFERENCE, PIN))
    require(sdk.binding.canonical(reference['originalHost']) == sdk.binding.BINDER, 'Different reference compiler')
    license_text = sdk.original(mit, MIT).read()
    with TemporaryDirectory(dir=output.parent) as temp:
        work = Path(temp)
        layout = work / 'layout'
        sdk.stage(upstream, work, layout, binder=True)
        paths = source.input_paths(work, upstream, layout) | {source.ERRORS + '.txt'}
        with tarfile.open(fileobj=sdk.original(upstream, sdk.WIX_SOURCE), mode='r:gz') as tree:
            files = originals(tree, paths)
        resource = source.ERRORS + '.resources'
        excluded = {name: sha(files.pop(name)) for name in (source.ICON, resource)}
        count, data = source.error_table(files[source.ERRORS + '.txt'])
        require(count == 396 and sha(data.replace(b'\n', b'\r\n')) == excluded[resource], 'Different DTF table')
        files.update(supplement(files, license_text, reference, work))
        source.check_texts(files)
        direct = {k: v for k, v in files.items() if cli.include(k)}
        native = cli.native_files(direct)
        require((len(files), len(direct), len(native)) == (1032, 860, 142), 'Unexpected source selection')
        common = dict(revision=REVISION, sourceRevision=sdk.WIX_REVISION, msiSha256=dict(x64=MSI, arm64=ARM64),
                      distributionApproved=False)
        full = dict(common, textFiles=len(files), sourceSha256=sdk.WIX_SOURCE, selectedPathsSha256=source.PATHS,
                    excluded=excluded, dtfMessages=count, regeneratedDtfSha256=sha(data), sdkSha256=SDK,
                    configNoticeRestoredInSelectionOnly=True, sdkRebuilt=False, operatorVerified=False)
        subset = dict(common, **reference, originalSelectionSha256=cli.TEXTS, textFiles=len(direct),
                      nativeFiles=len(native))
        texts = stage(files, 'selection.json', full, work / 'texts.zip', cli.TEXTS)
        selection = stage(direct, 'direct.json', subset, work / 'cli.zip', cli.SELECTION)
        output.mkdir(mode=0o700)
        for name in ('texts.zip', 'cli.zip'):
            os.link(work / name, output / name)
    return dict(sourceSha256=sdk.WIX_SOURCE, licenseSha256=MIT, referenceSha256=PIN,
                sdkTexts=texts, cliTexts=selection, operatorVerified=False, msiBuilt=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('upstream', 'mit', 'output'):
        parser.add_argument(key, type=Path)
    sys.stdout.buffer.write(encode(recover(**vars(parser.parse_args()))))
