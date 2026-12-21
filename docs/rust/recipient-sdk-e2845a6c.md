# Private SDK supplement for the x64 MSI recipient

**Both input profiles passed on Linux. The independent Windows rebuild
and capture have not run.** The [observer](../../tools/rust-qa/prototype/offline/recipient_sdk.py)
at `ef8ff37ae32b776c1f7874717be240f7c572526c` checks how the SDK
evidence fits the [26-file public MSI record](recipient-record-e2845a6c.md#public-reconstruction-records)
for `e2845a6c`. It neither builds nor installs programs. The public
record format is unchanged. Use a private supplement for a successful
comparison only. Preserve failures in the original record and logs.

## Choose the actual source route

Both routes target the historical 179-file SDK with the same normalized
package hash. The package hash alone cannot identify the inputs.
Use the same route at capture and review. Keep the two work areas
separate, and use only one for a given build.

| Route | SDK inputs below `area/inputs` | Preview in `area` | Build report in `area` |
| --- | --- | --- | --- |
| `whole` | [Full WiX TAR](wix-sdk-offline-e2845a6c.md#prepare-private-inputs), six packages and two ranges | `inputs.json` | `local.json` |
| `selected` | [Original texts, SimpleJson notice and separately acquired icon](wix-sdk-selected.md#prepare-separate-inputs), six packages and two ranges | `preview.json` | `selected.json` |

The SDK area and the public record directory both have a use for
`inputs.json`. Keep them apart. The SDK root contains `project.pack`,
`recipient_msi.py` and `wix_sdk_offline.py`. The selected route also
needs `wix_sources.py` and `wix_sdk_selected.py`. Retain licenses
alongside the preparation. Stage the [Microsoft reference texts](wix-reference-terms.md#before-disconnection)
before disconnecting. Verify their separate ZIP on the preparation
host. Use the separately verified SDK recipes for
the chosen route. Leave the 26 public files unchanged. Do not send
the full WiX TAR, SDK package, compiler tools, log or supplement to CI.

## Read the inputs on Linux

With Bash, GNU coreutils and Python 3.12 or 3.13 use the verified
LF observer checkout above. Use the matching `ef8ff37a` reader for
the selected route. Keep the original public preparation revision as documented in the [public record](recipient-record-e2845a6c.md).
Set `inputs` to the 26-file directory and `area` to a fresh SDK
preparation. Set `route` to `selected` or `whole`. Disconnect first.
For a Windows-only preflight use `profile=windows` in the separate
reference shell. Finish the following steps in order.

1. For `selected` complete [offline preparation](wix-sdk-selected.md#prepare-offline)
   using the two Windows ZIPs under `media`. For `whole` run [both
   offline blocks](wix-sdk-offline-e2845a6c.md#add-the-product-pack-offline)
   with those ZIPs under `area`. Include both byte ranges.
2. In the reference shell run the [Windows extraction](wix-reference-terms.md#windows-support-and-notices)
   and [reference check](wix-reference-terms.md#after-disconnection) once.
   No Linux SDK or additional MSBuild package is needed for this check.
   Keep the Windows notices and reference ZIP outside `inputs`.

For an already verified managed comparison, reuse its extracted
`windows` directory and corresponding reference ZIP instead. Keep the
historical preview separately before repeating the preview below.

Return to the observer root. Stage both readers with the project
license in a separate private directory. Preserve this directory and
the resulting preview. Leave the 26-file input set unchanged.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
windows="$area/windows"
readers=$(mktemp -d)
sha256sum --strict -c - <<'SUMS'
8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef  LICENSE
a40d095090efdd904e6a2672facf90f9afd8fd539209c682c7475cc9e3be0f32  tools/rust-qa/prototype/offline/recipient_sdk.py
1006881ad58f14c21bd2544e1ecec94ac0020655f7e91f42850b115e025bb1cd  tools/rust-qa/prototype/offline/recipient_record.py
SUMS
python3 -IB "$qa/test_recipient_sdk.py"
cp LICENSE "$qa"/{recipient_sdk,recipient_record}.py "$readers/"
case "$route" in
  whole) reader=wix_sdk_offline.py; preview=inputs.json ;;
  selected) reader=wix_sdk_selected.py; preview=preview.json ;;
  *) exit 2 ;;
esac
python3 -IB "$area/$reader" "$area/project.pack" "$area/inputs" "$windows" > "$area/$preview"
python3 -IB "$readers/recipient_sdk.py" preflight "$route" "$inputs" "$area" "$area/$preview"
```

Require 26 public files, nine or eleven SDK inputs, the corresponding
source digest and false flags for build, approval and independent
receipt. Compression can change the [selected archive digest](wix-sdk-selected.md#disconnected-linux-build).
Keep the value generated on each host. The original TAR always uses
SHA-256 `9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30`.

## Capture after a fresh native build

**Not run.** In the licensed disconnected Windows Server 2025 x64 VM
use a standard test account, PowerShell 7.4+ in the 7.x series and
Python 3.13 x64. Use short private absolute paths on NTFS. Follow the
[SDK host and compiler requirements](wix-sdk-offline-e2845a6c.md#build-in-the-windows-vm).
Provision the recipient's authorized tools separately, then disable
all adapters. Set `$proof` to the verified absolute path of
`recipient_sdk.py` beside the verified public reader and project license. Set `$area` and
`$inputs` as above, `$route` to the chosen value and `$dotnet` to
the Windows x64 .NET root. Generate the preview again in this VM.

```powershell
$ErrorActionPreference = 'Stop'
if ((Get-FileHash (Join-Path (Split-Path $proof) 'LICENSE')).Hash -ne '8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef') { throw 'Changed project license' }
if ((Get-FileHash $proof).Hash -ne 'a40d095090efdd904e6a2672facf90f9afd8fd539209c682c7475cc9e3be0f32') { throw 'Changed observer' }
Set-Location $area
switch ($route) {
    'whole' { $reader = 'wix_sdk_offline.py'; $preview = 'inputs.json' }
    'selected' { $reader = 'wix_sdk_selected.py'; $preview = 'preview.json' }
    default { throw 'Unknown SDK route' }
}
py -3.13 -IB $reader project.pack inputs $dotnet > $preview
if ($LASTEXITCODE) { throw 'SDK preview failed' }
py -3.13 -IB $proof preflight $route $inputs $area $preview
if ($LASTEXITCODE) { throw 'Different source or preparation' }
```

1. Run the [whole archive SDK build](wix-sdk-offline-e2845a6c.md#build-in-the-windows-vm)
   or [selected SDK build](wix-sdk-selected.md#local-windows-comparison).
   Keep the preview and actual output in the locations above. The
   `msiBuilt` flag in `sdk/sdk.json` covers synthetic fixtures only.
2. Use the new `sdk/private.nupkg` for [native MSI binding](windows-recipient-e2845a6c.md#repeat-native-binding-without-earlier-commits).
   Set `$private` to that working directory with the four handoff files
   and the resulting `linked` directory. Keep compiler diagnostics and
   both binding results. Leave the received installer outside the build.
3. Capture the [public MSI record](recipient-record-e2845a6c.md#public-reconstruction-records)
   from the actual received and rebuilt installers, using the original
   log. Retain `$record` and `$log`. Use a new private `$supplement`
   path outside all three directories. Record the two evidence hashes
   independently.

```powershell
py -3.13 -IB $proof observe $route $inputs $area $private $record $log $supplement
if ($LASTEXITCODE) { throw 'SDK or MSI evidence mismatch' }
Get-FileHash $record, $supplement
```

Capture checks the real SDK archive, both SDK reports, the native
handoff and both linked files. It requires the same effective source
in the preview and build. The linked receipt must be a separate
file from `private/build.json`, `inputs/binding/build.json` and
`inputs/out/historical-build.json` even though all bytes must match.
The earlier `27ec376e` observer checked only the first path. Repeat
capture with the corrected reader on the original filesystem when
possible. A copied directory or a digest alone cannot reveal whether
the originals shared a hard link. Only hashes,
profile information and status flags are written. Keep the SDK,
source files and originals inside the authorized environment.

## Operator verification

Use the authenticated inventory, original x64 MSI ZIP and separately
confirmed public record and log from the [operator procedure](recipient-record-e2845a6c.md#operator-host).
Use the verified observer above. Compare the actual supplement digest
against the recipient's confirmation before inspecting the result.

```bash
set -euo pipefail
qa=tools/rust-qa/prototype/offline
sha256sum "$record" "$supplement"
python3 -IB "$qa/recipient_sdk.py" check "$route" "$review/candidate-access.json" "$archive" "$record" "$log" "$supplement"
```

Require `fileHashesMatched` and `sdkReceiptMatched`. The operator
recreates the exact CRLF SDK receipt from the authenticated original
using the reported source archive digest and two raw NuGet pack hashes.
Every other field including native tools, managed references, synthetic
MSI results and package layout must match. Investigate an identical
receipt (`sameAsOriginalSdkReceipt=true`) for reuse. Different raw
hashes can also come from another historical build. Neither result
proves a new build. Compare the recipient's access, provenance, host
entitlements, commands, logs and material actually provided. Document
any correction privately on the [operator worksheet](candidate-access-e2845a6c.md#private-operator-worksheet).
Keep [source delivery](source-duties-e2845a6c.md) and redistribution
review open until the evidence supports a decision.

## Cloud controls

On December 21 the Windows-only preparation passed in a disconnected
Linux namespace with both Python versions. It used the original Windows
SDK ZIPs, six locally held packages, the historical TAR or previously
acquired Git objects and icon, and the existing public inputs. The
selected route rebuilt the one-commit pack. Both routes checked all four
Windows notice files and produced the same 18-file reference ZIP. Only
the 30 listed SDK DLLs were extracted for the preview. The Linux SDK and
MSBuild packages were absent. The 26 public inputs and nine or eleven
SDK inputs passed. All build, approval and independent receipt flags
remained false.

The corrected observer repeated both SDK preflights. Both Python
versions rejected hard links to all three original receipts for both
source routes in synthetic tests on Linux. No native NTFS run took place.
The [Git acquisition](wix-selected-texts.md#acquire-selected-originals-directly-from-git)
also reproduced the selected preview without the original TAR.

Both Python versions staged the same public profile using cached
inputs, previously reconstructed records and original program files.
All 486 inputs were present locally. The two isolated SDK previews and
the one-commit MSI recipe matched. The operator control used copies
of the original MSI. It detected the original SDK receipt and also
accepted a different historical build of that SDK. It rejected the
[corrected diagnostic reports](wix-sdk-notices.md#hosted-repeat-at-f88811dc)
and mixed routes. Nine synthetic tests exercised capture and verification.
No recipient, Windows SDK build from the selected files, native product
binding or transfer was observed. The private control ZIP
`IFW-27ec376e-sdk-record-controls.zip` has SHA-256
`4c13a7f6b3451084248abecfef49bc9637d0da943f5274ec005f5548d3b51ecf`.
