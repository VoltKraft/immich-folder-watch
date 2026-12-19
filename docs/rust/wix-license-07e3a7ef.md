# WiX and Windows installer review at 07e3a7ef

**The build operator's maintenance fee status is unresolved.** The
[private 0.2.2436 installers](candidate-artifacts.md#upload-stop-at-07e3a7ef)
use the project's Rust process guard. Neither contains the old WiX Util
custom action. The WiX binary agreement concerns the party obtaining
or using the precompiled tool. It gives no basis for charging the users
of these installers merely for installing Immich Folder Watch.

## Which terms apply

The [build workflow](../../.github/workflows/rust-candidate-windows.yaml)
downloads the [WiX SDK 6.0.2 NuGet package](https://api.nuget.org/v3-flatcontainer/wixtoolset.sdk/6.0.2/wixtoolset.sdk.6.0.2.nupkg).
The [builder](../../tools/rust-qa/prototype/msi/candidate.py) runs
`tools/net472/<arch>/wix.exe` twice per architecture. Both original MSI
build records specify the same SDK digest. The SDK, NuGet
metadata and packaged agreement matched the [three recorded digests](../../tools/rust-qa/prototype/msi/inventory.md#wix-as-a-build-input).
The metadata requires acceptance. The agreement in the
package matches the file at the declared upstream commit after CRLF
normalization. A direct download also counts as access under the
[introductory terms](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt#L3-L10).

- **Operator decision.** [Sections 1 and 2](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt#L12-L30)
  exempt non-revenue-generating use and users paying separate support
  or maintenance fees to the maintainers. Record which basis covers the
  actual operator and use of these binaries, including the hosted builds.
  Otherwise confirm applicable payment terms with the maintainers and
  record compliance privately. A public repository, an AGPL declaration
  and a zero download price cannot establish that fact. The bundled
  README summarizes the condition more broadly than section 1. Clarify
  borderline revenue cases with the maintainers.
- **Alternative build.** [Sections 3 and 4](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt#L32-L49)
  permit independent compilation under the source license. Switching to
  a self-built tool would require a new pinned toolchain review, build and
  package comparison. This review used the original precompiled input.
- **Redistribution.** Section 4 permits redistribution of the upstream
  binary subject to the source license. [MS-RL section 3](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/LICENSE.TXT#L22-L28)
  requires source and the license for distributed files containing
  WiX code, plus preservation of notices. It permits independent terms
  for entirely original files containing no WiX code. The [offline MSI
  medium](../../tools/rust-qa/prototype/msi/offline_msi.py) copies the
  full SDK. Its NuGet archive names `OSMFEULA.txt` as its license file
  and contains no separate MS-RL text. Keep that medium private.
  Before distributing any such kit, supply the matching WiX sources,
  MS-RL and notices, and clear the other bundled build tools separately.

## Readback of both installers

The only non-table streams were `prototype.cab`, `Binary.IfwProcessGuard`
and summary information. The generator is identified as WiX Toolset
6.0.2.0. Both custom action tables have a type 1 call to
`IfwObserveProcesses` from the embedded guard and a type 19 refusal with
a project message. Each File table lists twelve installed files. The
extracted guards match both independent build digests in each receipt.
The [older Util analysis](../../tools/rust-qa/prototype/msi/linked-inputs.md)
remains relevant to the historical packages only.

| Target | SHA-256 of SDK wix.exe | SHA-256 of embedded guard |
| --- | --- | --- |
| x64 | `049c4204a1a11e78ba9d4de0bbc840460cb4ace914f06623d845eff072337259` | `4eae4154cf01481a9766a5321586518693f133ecf2b3701dc359f282aa3200fe` |
| ARM64 | `91ce9e9cb9ad41e85ee31c9b3004b305ea86c9ad63ac9b6110f36eef55afc370` | `319efefa96d7f36e9f620988f704e0e9d21ef14410c565e6a3f4545cb0207b18` |

## Compiler receipts

Both original installer SPDX documents contain 17 file entries, seven
with `NOASSERTION`, and one unresolved package entry. Three of the seven
files are the [generated compiler receipts](../../tools/rust-qa/prototype/package.py).
For these exact six files, the technical review supports `NONE` for the
[SPDX 2.3 concluded license](https://spdx.github.io/spdx-spec/v2.3.1/file-information/#85-concluded-license-field)
on the same basis as the [checksum list](../../tools/rust-qa/prototype/msi/inventory.md#portable-documents-in-the-guarded-installer).
They contain factual build records with no separate license identified.
This assessment applies only to these bytes and says nothing about the
programs, dependencies or tools they describe.

The starter records contain hashes, tool versions, flags, the entry
point and import names. The editor records list 162 Cargo units each.
The worker records list 168 on x64 and 171 on ARM64. The fields describe
packages, targets, features, kinds and native library directives. The
only compiler banner is the Rust version and build metadata. There are
no bundled excerpts, diagnostics, license texts or source bodies in
these six JSON files. The bytes matched the original compiler outputs,
portable ZIP entries, MSI build records and SPDX file digests.

| Receipt | x64 SHA-256 | ARM64 SHA-256 |
| --- | --- | --- |
| Starter | `bc85414a8d403a994e2cc31bf341714a1aa5619114b6c8d47384dd6c0e0f37f2` | `e46ee93addb892853bdd3274ffa0728174cd5638e1da2c4b3953a65c62e67a81` |
| Editor | `5fb6bd0745f3ef98473b6a4119fe9aecb2d5678e782cf68eadeb9c1bc2eea0ec` | `0b997763e6a76ccec35b99902f11729a6f797fefc3c2b741e7bd39a78f41983f` |
| Worker | `191b51544bb41aff19dc51850d29ab0d7a39df3f66f23e4ba1fd39afff6354b5` | `b436662343e084a34d25439a3c181d1c99ca82955c6dc70e8a61d46b00e89e0e` |

The historical SPDX files remain unchanged. Bind any future generator
decision to verified inputs and recheck changed content. The three
executables and the notice ZIP in each installer still need their own
conclusions. Keep the [runtime and package review](cargo-notice-review-07e3a7ef.md)
open. This readback does not establish a right to distribute the whole
product or the offline toolchain.

## Repeat the readback

From the repository root use Bash, Python 3.11+, GNU coreutils and
msitools with the [authenticated and extracted inputs](candidate-07e3a7ef-parity.md#prepare-the-private-inputs).
Set `sdk` to the verified original SDK archive. Compare the output with
the tables above. No Windows program runs.

```bash
set -euo pipefail
area=artifacts/rust/prototype/07e3a7efc245916cccf2236985b6cb91d56fd93c/cloud-1219
for arch in x64 arm64; do
  dir="$area/private-rust-msi-$arch"
  if [[ $arch == arm64 ]]; then dir+=-experimental; fi
  (cd "$dir" && sha256sum --strict -c SHA256SUMS)
  msiinfo suminfo "$dir/prototype.msi"
  msiinfo streams "$dir/prototype.msi"
  msiinfo export "$dir/prototype.msi" CustomAction
  msiinfo export "$dir/prototype.msi" File
  msiinfo extract "$dir/prototype.msi" Binary.IfwProcessGuard | sha256sum
done
python3 -IB - "$area" "$sdk" <<'PY'
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

area = Path(sys.argv[1])
sdk = Path(sys.argv[2])
assert sha256(sdk.read_bytes()).hexdigest() == 'bbb8627d4914333b6b4b91e6d1fc94eea96e28349968550248d8da95cfe80ca0'
sources = {'Start-Immich-Folder-Watch': 'prototype-worker/launcher-compiler.json',
           'immich-folder-watch': 'prototype-desktop/compiler.json',
           'immich-folder-watch-worker': 'prototype-worker/build.json'}
for arch, suffix in [('x64', 'x64'), ('arm64', 'arm64-experimental')]:
    directory = area / ('private-rust-msi-' + suffix)
    receipt = json.loads((directory / 'build.json').read_bytes())
    assert receipt['sdkSha256'] == sha256(sdk.read_bytes()).hexdigest()
    with ZipFile(sdk) as archive:
        print(arch, 'wix.exe', sha256(archive.read('tools/net472/' + arch + '/wix.exe')).hexdigest())
    with ZipFile(directory / 'companion.zip') as archive:
        spdx = json.loads(archive.read('installer.spdx.json'))
    files = {Path(f['fileName']).name: f for f in spdx['files']}
    assert len(files) == 17 and sum(f['licenseConcluded'] == 'NOASSERTION' for f in files.values()) == 7
    payload = 'immich-folder-watch-windows-' + arch
    with ZipFile(area / ('windows-payload-' + arch) / (payload + '.zip')) as archive:
        for stem, path in sources.items():
            name = stem + '-compiler.json'
            data = archive.read(payload + '/' + name)
            assert data == (area / ('windows-compiler-' + arch) / path).read_bytes()
            digest = sha256(data).hexdigest()
            assert digest == receipt['files'][name]
            assert files[name]['licenseConcluded'] == 'NOASSERTION'
            assert {'algorithm': 'SHA256', 'checksumValue': digest} in files[name]['checksums']
            print(arch, name, digest, len(json.loads(data).get('compilerUnits', {}).get('units', [])))
PY
```
