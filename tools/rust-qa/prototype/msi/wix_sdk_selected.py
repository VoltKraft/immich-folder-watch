"""Replay e2845a6c SDK inputs from selected texts and a separately acquired icon. Private only."""
import argparse
from contextlib import contextmanager
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
HELPERS = {
    'recipient_msi': '387916b2ef0f3353af63afe6c4e01b3bea7955cb122d045477e05376da5c3d40',
    'wix_sdk_offline': '8f2cc9bd7c2b608690acf7d5cec4c358a57f40b6c80c9fecacc1d04a713eddde',
    'wix_sources': 'c1982874f0ee19fdb19ccf48cd3d4228c163b4dade81c75642ebcf1d04862d1e',
}
UPSTREAM = '9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30'
TEXTS = '4177110fafde8b6c805b6243bb638d585350322a43b0a62e25642768fedaa162'
EDITED = '929fa953f707ce462f7a176fc30223f52a5788e303dc426b579002dbd60f726c'
# Independently computed over the original TAR members with only the six reviewed file edits.
EDITED_CONTENTS = '79687a62b536e2e2d8ff01867ca7c29a5bbccda535065cdd8c8d1cc814007b48'
NOTICE = '1e3f04dc8eeee0f139a152dfe12d2c06d4596121859a214a6ce023913b4961e3'
WINDOWS_MIT = 'c2cfccb812fe482101a8f04597dfc5a9991a6b2748266c47ac91b6a5aae15383'
ICON = '141e7f84586d0fcf987560ed5d5aa5985caa4316d63886998d9c4c807509ad58'
RESOURCE = 'eaa880aa657c889822aa74d0faefcd4c530bb3bc3de294c1f0c4ea8382559edc'
# Computed separately over the original 1,029 TAR members, including the historical binary resource.
CONTENTS = 'e10b5cbefeb07dcbcfa621f5500f363a43a341ccccc750b30dafa16a5e8c05a9'
PREFLIGHT = '645888d05a17e6f2f665b16afb34cd5c2052c5f5d4f2f281b098edaba65079ef'

# Only for the disconnected Linux comparison. Both reference assemblies
# are already in the Linux 10.0.401 SDK, separate from its runtime DLLs.
LINUX_REFS = {
    'Microsoft.Build.Framework.dll': 'ce746c4f60f8a01fd2203f9d46ac29d87fad8ba22d69fbaa38daa0f02342a971',
    'Microsoft.Build.Utilities.Core.dll': '5feeacde632534bcbe78808816ae25b886325b9228a8a933ef528c7a6176757f',
}
LINUX_REFERENCE_MAP = '9dbc62975646bc74bd69a890f4ec07a4f9e3c8aed2c759fdaf469cafa20976f8'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def checked(path, expected):
    require(path.is_file() and not path.is_symlink(), 'Expected regular ' + path.name)
    raw = path.read_bytes()
    require(digest(raw) == expected, 'Different ' + path.name)
    return raw


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True) + '\n').encode()


def check_contents(files, edited=False):
    hashes = {name: digest(raw) for name, raw in files.items()}
    compact = json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()
    expected = EDITED_CONTENTS if edited else CONTENTS
    require(len(files) == 1029 and digest(compact) == expected, 'Different historical or edited source files')


def text_archive(edited):
    return ('texts-edited.zip', EDITED) if edited else ('texts-originals.zip', TEXTS)


def selection(source, folder, edited=False):
    notice = checked(folder / 'SimpleJson.txt', NOTICE)
    filename, pin = text_archive(edited)
    with ZipFile(BytesIO(checked(folder / filename, pin))) as z:
        if edited:
            # The authenticated ZIP also carries the change record and three adaptations.
            # Keep them for review, outside the trees consumed by the historical compiler.
            require(z.read('notices/SimpleJson.txt') == notice, 'Different embedded SimpleJson notice')
            terms = folder.parent / 'source-notices'
            require(terms.is_dir() and not terms.is_symlink() and not terms.is_junction(), 'Missing source notices')
            for name in ('LICENSE.TXT', 'OSMFEULA.txt', 'SimpleJson.txt'):
                checked(terms / name, NOTICE if name == 'SimpleJson.txt' else digest(z.read(name)))
            require(checked(terms / 'windows-sys-MIT.txt', WINDOWS_MIT) == z.read('notices/windows-sys-MIT.txt'),
                    'Different embedded windows-sys notice')
            files = {k: z.read(k) for k in z.namelist() if k.startswith('src/') or k in ('LICENSE.TXT', 'OSMFEULA.txt')}
        else:
            files = {name: z.read(name) for name in z.namelist()}
    source.check_texts(files)
    count, table = source.error_table(files.pop(source.ERRORS + '.txt'))
    # Reproduce the old CRLF conversion only for byte comparison. Never load this resource.
    resource = table.replace(b'\n', b'\r\n')
    require(count == 396 and digest(resource) == RESOURCE, 'Different historical DTF messages')
    files[source.ERRORS + '.resources'] = resource
    files[source.ICON] = checked(folder / 'stub.ico', ICON)
    check_contents(files, edited)
    return files


def audit(source, original, files, root):
    """Operator only. Trace the historical selectors and compare every selected byte."""
    sdk = source.sdk
    layout = root / 'layout'
    sdk.stage(original, root, layout, binder=True)
    paths = source.input_paths(root, original, layout)
    prefix = 'wix-' + sdk.WIX_REVISION + '/'
    with tarfile.open(fileobj=BytesIO(checked(original, UPSTREAM)), mode='r:gz') as tree:
        total, matched = 0, set()
        for member in tree:
            if member.isfile():
                total += 1
                key = member.name.removeprefix(prefix)
                if key in paths:
                    require(key not in matched and tree.extractfile(member).read() == files[key],
                            'Different original member')
                    matched.add(key)
        require(matched == paths == files.keys(), 'Different original selection')
    return dict(upstreamSha256=UPSTREAM, originalFiles=total, omitted=total-len(paths),
                selectedPathsSha256=source.PATHS, contentsSha256=CONTENTS)


def write_subset(path, prefix, files):
    """Keep all original member names. Compression can vary between systems."""
    with path.open('xb') as output, gzip.GzipFile(filename='', mode='wb', fileobj=output, mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode='w', format=tarfile.GNU_FORMAT) as tree:
            for name, data in sorted(files.items()):
                item = tarfile.TarInfo(prefix + name)
                item.size = len(data)
                tree.addfile(item, BytesIO(data))
    raw = path.read_bytes()
    with tarfile.open(fileobj=BytesIO(raw), mode='r:gz') as tree:
        require(tree.getnames() == [prefix + k for k in sorted(files)] and
                all(tree.extractfile(prefix + k).read() == files[k] for k in sorted(files)),
                'Changed temporary source archive')
    return digest(raw)


@contextmanager
def subset_identity(sdk, value):
    """The new SDK receipt must identify its actual subset, including for the native readers."""
    require(sdk.WIX_SOURCE == sdk.front.WIX_SOURCE == sdk.native.SOURCE == UPSTREAM
            and sdk.burn.native is sdk.native and value != UPSTREAM, 'Unexpected source identity')
    try:
        sdk.WIX_SOURCE = sdk.front.WIX_SOURCE = sdk.native.SOURCE = value
        yield
    finally:
        sdk.WIX_SOURCE = sdk.front.WIX_SOURCE = sdk.native.SOURCE = UPSTREAM


def compare_preview(report, inputs, revision):
    require(report['files']['notices/SimpleJson.txt'] == NOTICE, 'Different SimpleJson notice')
    # Compare to the original preview excluding the one deliberately different transport hash.
    historical = dict(report, inputs=dict(inputs, **{'wix.tar.gz': UPSTREAM}), revision=revision,
                      sdkBuilt=False, productMsiBuilt=False, distributionApproved=False)
    require(digest(encode(historical)) == PREFLIGHT, 'Different historical SDK inputs')


def managed_linux(offline, sdk, root, inputs, windows, linux):
    """Select the SDK reference pair together. Preserve every output and layout pin."""
    framework = linux / 'sdk/10.0.401/ref'
    with patch.multiple(offline, FRAMEWORK=LINUX_REFS, CROSS_REFERENCES=LINUX_REFERENCE_MAP):
        return offline.cross_build(sdk, root, inputs, windows, linux, framework)


def replay(args, root, source, checks, provider, offline, files):
    sdk = checks.sdk
    if args.build:
        from offline_msi_private import check_guest
        check_guest()
    inputs = root / 'inputs'
    inputs.mkdir()
    support = {k + '.nupkg' for k in sdk.framework.PACKAGES} | {k + '.range' for k in sdk.SDK_TEXTS}
    require({p.name for p in args.inputs.iterdir()} == support | {'SimpleJson.txt', text_archive(args.edited)[0], 'stub.ico'},
            'Expected only the eleven selected inputs')
    for name in support:
        path = args.inputs / name
        require(path.is_file() and not path.is_symlink(), 'Expected a regular support file')
        shutil.copyfile(path, inputs / name)
    subset = write_subset(inputs / 'wix.tar.gz', 'wix-' + sdk.WIX_REVISION + '/', files)
    with subset_identity(sdk, subset):
        cache = offline.Inputs(sdk, inputs)
        with patch.object(sdk, 'urlopen', cache.open):
            report = offline.inspect(sdk, root, inputs, args.dotnet)
            compare_preview(report, cache.hashes, provider.REVISION)
            require(source.input_paths(root, inputs / 'wix.tar.gz', root / 'layout') == files.keys(),
                    'Different selector coverage')
            if args.managed_linux:
                report.update(managed_linux(offline, sdk, root, inputs, args.dotnet, args.managed_linux))
            elif args.managed:
                report.update(offline.cross_build(sdk, root, inputs, args.dotnet, *args.managed))
            if args.build:
                offline.compile_private(checks, cache, root, inputs / 'wix.tar.gz', args.dotnet, *args.build)
                receipt = json.loads((args.build[1] / 'sdk.json').read_bytes())
                require(receipt['sourceSha256'] == subset, 'Different effective source archive')
                report.update(sdkSha256=receipt['package']['sha256'])
    if args.edited:
        report.update(editedTextsSha256=EDITED, contentsSha256=EDITED_CONTENTS)
    else:
        report.update(originalTextsSha256=TEXTS, contentsSha256=CONTENTS)
    return dict(report, revision=provider.REVISION, inputs=cache.hashes, originalReferenceSha256=UPSTREAM,
                iconSha256=ICON,
                selectedPathsSha256=source.PATHS, historicalPreviewMatched=True, sdkBuilt=bool(args.build),
                productMsiBuilt=False, independentRecipient=False, distributionApproved=False)


def run(args):
    require(sys.flags.isolated and sys.dont_write_bytecode, 'Use python -IB')
    require(not (args.edited and args.audit), 'The original TAR audit requires the unedited selection')
    for name, pin in HELPERS.items():
        checked(HERE / (name + '.py'), pin)
    sys.path.insert(0, str(HERE))
    import recipient_msi as provider
    import wix_sdk_offline as offline
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        project = root / 'project'
        env = provider.restore(args.pack, project)
        base = project / provider.BASE
        checked(base / 'wix_sdk_build.py', offline.BUILDER)
        if args.managed or args.managed_linux:
            require(sys.platform == 'linux', 'Linux comparison required')
            patch = HERE / 'wix_sdk_linux.patch'
            checked(patch, offline.PATCH)
            subprocess.run(['git', 'apply', '--index', patch], cwd=project, env=env, check=True)
        sys.path.insert(0, str(base))
        import private_receipts as checks
        import wix_sources as source
        require(checks.candidate.ROOT == project and checks.sdk is source.sdk and
                Path(checks.sdk.__file__).parent == base and
                all(Path(sys.modules[k].__file__).parent == HERE for k in HELPERS), 'Different recipe origin')
        files = selection(source, args.inputs, args.edited)
        root = root / 'trial'
        root.mkdir()
        if args.audit:
            return audit(source, args.audit, files, root)
        require(args.dotnet, 'Provide the .NET root')
        return replay(args, root, source, checks, provider, offline, files)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack', type=Path)
    parser.add_argument('inputs', type=Path)
    parser.add_argument('dotnet', type=Path, nargs='?')
    parser.add_argument('--edited', action='store_true', help='Use only the separately pinned texts-edited.zip')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--audit', type=Path, metavar='OPERATOR_TAR')
    modes.add_argument('--managed-linux', type=Path, metavar='LINUX_DOTNET',
                       help='Use the two MSBuild reference assemblies from the Linux SDK')
    modes.add_argument('--managed', nargs=2, type=Path, metavar=('LINUX_DOTNET', 'FRAMEWORK'))
    modes.add_argument('--build', nargs=2, type=Path, metavar=('VS', 'NEW_OUTPUT'))
    sys.stdout.buffer.write(encode(run(parser.parse_args())))
