"""Prepare and verify the editable WiX 6.0.2 inputs for the private 179-file SDK."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import sys
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_git_texts
import wix_sdk_selected as pins
import wix_selected_texts as selected
from inventory import require, sha
from wix_selected_texts import sdk, source as paths, upstream

LICENSE = Path(__file__).with_name('WiX-6.0.2-LICENSE.txt')
STANDARD = sdk.framework.PACKAGES[paths.STANDARD]
MANIFEST = 'acc6e384e4a2f9cbd61426ff1cebbd31ae92fdc57d3c3de5445275260ac03c11'
README = f'''# WiX 6.0.2 sources for the private 179-file SDK

The originals come from wixtoolset/wix at {sdk.WIX_REVISION}.
Keep LICENSE.TXT (Microsoft Reciprocal License, MS-RL), OSMFEULA.txt
and notices/SimpleJson.txt with the source. Provide recipients of each
distributed file containing WiX code its source and the full MS-RL.
Keep WiX source and adaptations under MS-RL and preserve all notices.
Check third-party terms separately, including Microsoft header material,
DTF messages, artwork, support libraries and licensed build tools.
This private check grants no distribution permission or host rights.

## Changes by Immich Folder Watch

Compare each file in adapted/ with the same path outside that directory.

- GenerateDatabaseCommand.cs sets validation descriptions to null.
- wix.props expands the five WiX version placeholders for 6.0.2.
- app.config adds seven assembly redirects and restores the upstream
  XML license comment. This review copy differs from the generated
  wix.exe.config in the regular SDK, which omits that comment.

## Separate inputs

Keep the matching project and tools/rust-qa/prototype/msi build scripts.
The regular wix_sdk_build.py --bind-fixtures recipe uses the pinned
original TAR and applies its own changes. The text tree excludes binaries.
Acquire src/burn/stub/stub.ico separately from the same upstream revision
under applicable terms. Its SHA-256 is {pins.ICON}.
Errors.txt supplies 396 DTF messages. For comparison only, reproduce
Errors.resources with wix_sources.error_table and the original LF to CRLF
conversion. This preserves invalid offsets. Do not load that resource.

Building also requires the six NuGet packages in wix_framework_probe.py,
Windows .NET SDKs 6.0.428 and 10.0.401 with their notices, Visual Studio
with MSBuild and C++ tools for x86, x64 and ARM64, and the Windows SDK.
Verify SHA256SUMS before editing a separate working copy. These checks
do not establish a successful build, installation or recipient access.
'''.encode()


def originals(raw):
    """Check all regular compiler inputs, keeping the two binary resources in memory only."""
    prefix = 'wix-' + sdk.WIX_REVISION + '/'
    with tarfile.open(fileobj=BytesIO(raw), mode='r:gz') as archive:
        names = {m.name[len(prefix):] for m in archive.getmembers() if m.name.startswith(prefix)}
        wanted = {name for name in names if wix_git_texts.wanted(name, 'texts')}
        files = upstream.originals(archive, wanted | selected.EXCLUDED.keys())
    binaries = {name: files.pop(name) for name in selected.EXCLUDED}
    selected.validate(files, 'texts')
    require(files['LICENSE.TXT'] == pins.checked(LICENSE, paths.MS_RL), 'Different WiX license')
    inputs = files.copy()
    count, data = paths.error_table(inputs.pop(paths.ERRORS + '.txt'))
    require(count == 396 and data.replace(b'\n', b'\r\n') == binaries[paths.ERRORS + '.resources'],
            'Different DTF resource')
    pins.check_contents(inputs | binaries)
    return files


def selected_originals(raw):
    """Use only the authenticated public Git selection. No icon or binary table required."""
    with ZipFile(BytesIO(raw)) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    selected.validate(files, 'texts')
    require(files['LICENSE.TXT'] == pins.checked(LICENSE, paths.MS_RL), 'Different WiX license')
    count, data = paths.error_table(files[paths.ERRORS + '.txt'])
    require(count == 396 and sha(data.replace(b'\n', b'\r\n')) == pins.RESOURCE, 'Different DTF messages')
    return files


def supplements(files, mit, work):
    require(sha(mit) == upstream.MIT, 'Different MIT text')
    reference = json.loads(pins.checked(upstream.REFERENCE, upstream.PIN))
    changes = selected.adaptations(files, work, reference, mit)
    changes['adapted/' + paths.PROPS] = sdk.expand(files[paths.PROPS])
    require(sha(changes['adapted/' + paths.CONFIG]) == selected.cli.CONFIG
            and sha(changes['notices/SimpleJson.txt']) == pins.NOTICE, 'Different configuration or notice')
    return changes


def manifest(files):
    return ''.join(f'{sha(data)}  {name}\n' for name, data in sorted(files.items())).encode()


def verify(output: Path) -> dict[str, bytes]:
    """Read back exactly the original tree, without following links or trusting a local manifest."""
    def regular(path):
        require(not path.is_symlink() and path.is_file() and path.stat().st_nlink == 1,
                'Expected a single regular file ' + path.name)
        return path.read_bytes()

    require(output.is_dir() and not output.is_symlink() and not output.is_junction(), 'Expected a private directory')
    sums = regular(output / 'SHA256SUMS')
    require(sha(sums) == MANIFEST, 'Different WiX source manifest')
    expected = {line[66:] for line in sums.decode().splitlines()}
    directories = {p.as_posix() for name in expected for p in Path(name).parents}
    files = {}
    for entry in output.rglob('*'):
        name = entry.relative_to(output).as_posix()
        require(not entry.is_symlink() and not entry.is_junction(), 'Linked WiX entry')
        if entry.is_dir():
            require(name in directories, 'Unexpected WiX directory')
        elif name != 'SHA256SUMS':
            require(name in expected, 'Unexpected WiX file')
            files[name] = regular(entry)
    require(manifest(files) == sums, 'Missing or changed WiX source')
    return files


def prepare(source: Path, standard: Path, output: Path, *, original_texts=False) -> dict:
    require(not output.exists() and not output.is_symlink(), 'Use a new private directory')
    if original_texts:
        source_pin, standard_pin = pins.TEXTS, upstream.MIT
        files = selected_originals(pins.checked(source, source_pin))
        mit = pins.checked(standard, standard_pin)
    else:
        source_pin, standard_pin = sdk.WIX_SOURCE, STANDARD
        files = originals(pins.checked(source, source_pin))
        with ZipFile(BytesIO(pins.checked(standard, standard_pin))) as package:
            mit = package.read('LICENSE.TXT').replace(b'\r\n', b'\n')
    with TemporaryDirectory(dir=output.parent) as temp:
        root = Path(temp)
        changes = supplements(files, mit, root)
        payload = files | changes | {'README.md': README}
        paths.check_texts(payload)
        sums = manifest(payload)
        require(sha(sums) == MANIFEST, 'Different WiX source selection')
        stage = root / 'texts'
        stage.mkdir(mode=0o700)
        for name, data in payload.items():
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        (stage / 'SHA256SUMS').write_bytes(sums)
        verify(stage)
        stage.rename(output)
    return dict(originalTexts=len(files), adaptations=3, dtfMessages=396,
                sourceProfile='texts' if original_texts else 'tar', iconChecked=not original_texts,
                checkedInputs=len(files) if original_texts else len(files) + 1,
                manifestSha256=MANIFEST, sourceSha256=source_pin, standardSha256=standard_pin,
                contentsSha256=None if original_texts else pins.CONTENTS, generatorSha256=sdk.text.MODIFIED,
                configNoticeRestoredInSelectionOnly=True, sdkBuilt=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-texts', action='store_true',
                        help='Use texts-originals.zip and dotnet/standard LICENSE.TXT instead of the TAR and NuGet package')
    for name in ('source', 'standard', 'output'):
        parser.add_argument(name, type=Path)
    print(json.dumps(prepare(**vars(parser.parse_args())), indent=2, sort_keys=True))
