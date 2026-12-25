# Private SDK supplement for the x64 MSI recipient

**All three input profiles passed on Linux. The independent Windows rebuild
and capture have not run.** The [observer](../../tools/rust-qa/prototype/offline/recipient_sdk.py)
at `dde66eac9b3dce54a83cafb65c28d8f29a4632bc` checks how the SDK
evidence fits the [26-file public MSI record](recipient-record-e2845a6c.md#public-reconstruction-records)
for `e2845a6c`. It neither builds nor installs programs. The public
record format is unchanged. Use a private supplement for a successful
comparison only. Preserve failures in the original record and logs.

## Choose the actual source route

All three routes target the historical 179-file SDK with the same normalized
package hash. The package hash alone cannot identify the inputs.
Use the same route at capture and review. Keep the work areas
separate, and use only one for a given build.

| Route | SDK inputs below `area/inputs` | Preview in `area` | Build report in `area` |
| --- | --- | --- | --- |
| `whole` | [Full WiX TAR](wix-sdk-offline-e2845a6c.md#prepare-private-inputs), six packages and two ranges | `inputs.json` | `local.json` |
| `selected` | [Original texts, SimpleJson notice and separately acquired icon](wix-sdk-selected.md#prepare-separate-inputs), six packages and two ranges | `preview.json` | `selected.json` |
| `edited` | [Edited texts](wix-edited-texts.md#prepare-offline), SimpleJson notice, icon, six packages and two ranges | `preview.json` | `edited.json` |

The SDK area and the public record directory both have a use for
`inputs.json`. Keep them apart. The SDK root contains `project.pack`,
`recipient_msi.py` and `wix_sdk_offline.py`. The selected and edited routes also
need `wix_sources.py` and `wix_sdk_selected.py`. Retain licenses
alongside the preparation. Stage the [Microsoft reference texts](wix-reference-terms.md#before-disconnection)
before disconnecting. Stage the [.NET reader](wix-dotnet-inputs.md#linux-preparation)
and [Visual Studio reader](wix-vs-inputs.md#before-disconnection)
at the same time. Verify the reference texts in their separate ZIP on the preparation
host. Use the separately verified SDK recipes for
the chosen route. Leave the 26 public files unchanged. Do not send
the full WiX TAR, SDK package, compiler tools, log or supplement to CI.
For new trials stage all three Python files from `dde66eac` with the
project license. The previous `07ab0d00` text selection supplements
lack the member map and reconstruction script digests. Review old
records with their own version. The earlier pair
at `94aac32f` is for inspecting previous records without the
two host digests. Preserve those originals. A later attachment of
matching files cannot establish their presence at capture.

## Read the inputs on Linux

With Bash, GNU coreutils and Python 3.12 or 3.13 use the verified
[staged evidence readers](recipient-record-e2845a6c.md#stage-the-evidence-readers). Retain the
`ef8ff37a` SDK preparation scripts for the selected route. Keep the
original public preparation revision as documented in the [public record](recipient-record-e2845a6c.md).
Set `inputs` to the 26-file directory and `area` to a fresh SDK
preparation. Set `route` to `edited`, `selected` or `whole`. Disconnect first.
For a Windows-only preflight use `profile=windows` in the separate
reference shell. Finish the following steps in order.

1. For `edited` complete the [edited preparation](wix-edited-texts.md#prepare-offline).
   For `selected` complete [offline preparation](wix-sdk-selected.md#prepare-offline)
   using the two Windows ZIPs under `media`. For `whole` run [both
   offline blocks](wix-sdk-offline-e2845a6c.md#add-the-product-pack-offline)
   with those ZIPs under `area`. Include both byte ranges.
2. In the reference shell run the [source notice check](wix-reference-terms.md#source-notices-before-use),
   [Windows extraction](wix-reference-terms.md#windows-support-and-notices)
   and [reference check](wix-reference-terms.md#after-disconnection) once.
   No Linux SDK or additional MSBuild package is needed for this check.
   Keep the Windows notices and reference ZIP outside `inputs`.
   For a separate [comparison of installed SDK files](wix-dotnet-inputs.md#linux-preparation)
   prepare the diagnostic reader from its own pinned revision.

For an already verified managed comparison, reuse its extracted
`windows` directory and corresponding reference ZIP instead. Keep the
historical preview separately before repeating the preview below.
If the prior comparison predates the source notices, stage and verify
them before repeating. Retain the date when the texts were obtained.

Use the previously staged `readers` directory. Preserve the resulting
preview. Leave the 26-file input set unchanged.

```bash
set -euo pipefail
umask 077
windows="$area/windows"
(cd "$readers" && sha256sum --strict -c - <<'SUMS'
8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef  LICENSE
e39b8038c1c250d649031d2623036ba216363fbcdd29a9af4e2b0214feb6c589  recipient_sdk.py
d5041e5cdc3723dcfcf791d2f53c601f5e092e170f3d702840d5fd05aeff9f9a  recipient_subset.py
d8fd36e25a861864d73b4de635b09e3cbeef1c37d0e98894c754ebdcf2cbcfac  recipient_record.py
SUMS
)
options=()
case "$route" in
  edited) sdk_reader=wix_sdk_selected.py; preview=preview.json; pin=ebb390801d4aa3e99ad1a00621b7e5709234fa03351e6d5407bffbc478ceeb64; options=(--edited) ;;
  whole) sdk_reader=wix_sdk_offline.py; preview=inputs.json; pin=8f2cc9bd7c2b608690acf7d5cec4c358a57f40b6c80c9fecacc1d04a713eddde ;;
  selected) sdk_reader=wix_sdk_selected.py; preview=preview.json; pin=bc5ea2bb1b3b819cbfdbfc4b3e1877c61b14010796e4835ccaeba6c10c3f05f8 ;;
  *) exit 2 ;;
esac
echo "$pin  $area/$sdk_reader" | sha256sum --strict -c -
python3 -IB "$area/$sdk_reader" "$area/project.pack" "$area/inputs" "$windows" "${options[@]}" > "$area/$preview"
python3 -IB "$readers/recipient_sdk.py" preflight "$route" "$inputs" "$area" "$area/$preview"
```

Expect 26 public files, nine or eleven SDK inputs, the corresponding
source digest and false flags for build, approval and independent
receipt. Compression can change the [selected archive digest](wix-sdk-selected.md#disconnected-linux-build).
Keep the value generated on each host. Both subsets use a locally
compressed archive. Their source ZIP, reader, input map and preview
are distinct. A reported compressed digest alone cannot distinguish
them. Compare the actual prepared files and commands. The original TAR always uses
SHA-256 `9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30`.

## Reconstruct the source archive

For `selected` and `edited` use the same Python executable and
compression library for the preview, SDK build and capture. The
[standalone reader](../../tools/rust-qa/prototype/offline/recipient_subset.py)
uses only the standard library. It reads the pinned text ZIP and
icon again, recreates the 396 DTF entries without loading any
resource, and repeats the historical line ending conversion. It
compares the sorted path and digest map for all 1,029 files with
the selected or edited reference. It then builds the sorted GNU
TAR and gzip stream in memory. It never imports a staged recipe,
runs a compiler or exports that archive.

Both `preflight` and `observe` require this local digest to match
the preview. Capture also requires the same source digest in the
build report and SDK receipt. The supplement includes
`subsetContentsSha256` and `subsetReaderSha256`. On a difference
preserve the reports, compare the Python and zlib versions on the
two hosts and repeat on the original build host. Leave the reported
digest unchanged. The separate `whole` check uses the exact upstream
TAR pin. Never add that TAR to the two text kits.

## Capture after a fresh native build

**Not run.** In the licensed disconnected Windows Server 2025 x64 VM
use a standard test account, PowerShell 7.4+ in the 7.x series and
Python 3.13 x64. Use short private absolute paths on NTFS. Follow the
[SDK host and compiler requirements](wix-sdk-offline-e2845a6c.md#build-in-the-windows-vm).
Provision the recipient's authorized tools separately, then disable
all adapters. Keep the three working directories separate, with none
inside another. Keep the root project `LICENSE` and the three, four or six
files under `source-notices` beside the SDK inputs. Leave the Windows
support DLLs on the preparation host. Set `$proof` to the verified absolute path of
`recipient_sdk.py` beside `recipient_subset.py`, the public reader and project license. Set `$area` and
`$inputs` as above, `$route` to the chosen value and `$dotnet` to
the Windows x64 .NET root. [Check the temporary path and SDK files](wix-dotnet-inputs.md#windows-guest)
and [Visual Studio defaults](wix-vs-inputs.md#windows-guest)
before starting. Keep the same shell and roots for the preview and build.
Review any installation differences separately from the SDK receipt.

```powershell
$ErrorActionPreference = 'Stop'
if ((Get-FileHash (Join-Path (Split-Path $proof) 'LICENSE')).Hash -ne '8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef') { throw 'Changed project license' }
if ((Get-FileHash $proof).Hash -ne 'e39b8038c1c250d649031d2623036ba216363fbcdd29a9af4e2b0214feb6c589') { throw 'Changed observer' }
Set-Location $area
$options = @()
switch ($route) {
    'edited' { $reader = 'wix_sdk_selected.py'; $preview = 'preview.json'; $pin = 'ebb390801d4aa3e99ad1a00621b7e5709234fa03351e6d5407bffbc478ceeb64'; $options = @('--edited') }
    'whole' { $reader = 'wix_sdk_offline.py'; $preview = 'inputs.json'; $pin = '8f2cc9bd7c2b608690acf7d5cec4c358a57f40b6c80c9fecacc1d04a713eddde' }
    'selected' { $reader = 'wix_sdk_selected.py'; $preview = 'preview.json'; $pin = 'bc5ea2bb1b3b819cbfdbfc4b3e1877c61b14010796e4835ccaeba6c10c3f05f8' }
    default { throw 'Unknown SDK route' }
}
if ((Get-FileHash $reader).Hash -ne $pin) { throw 'Different SDK reader' }
if ((Get-Command dotnet.exe -CommandType Application | Select-Object -First 1).Source -ne (Join-Path $dotnet 'dotnet.exe')) { throw 'Different x64 .NET root' }
py -3.13 -IB $reader project.pack inputs $dotnet @options > $preview
if ($LASTEXITCODE) { throw 'SDK preview failed' }
py -3.13 -IB $proof preflight $route $inputs $area $preview
if ($LASTEXITCODE) { throw 'Different source or preparation' }
```

1. Run the [whole archive SDK build](wix-sdk-offline-e2845a6c.md#build-in-the-windows-vm)
   or the matching [selected](wix-sdk-selected.md#local-windows-comparison)
   or [edited build](wix-edited-texts.md#native-build).
   Keep the preview and actual output in the locations above. The
   `msiBuilt` flag in `sdk/sdk.json` covers synthetic fixtures only.
2. Use the new `sdk/private.nupkg` for [native MSI binding](windows-recipient-e2845a6c.md#repeat-native-binding-without-earlier-commits).
   Set `$private` to that working directory with the four handoff files
   and the resulting `linked` directory. Keep compiler diagnostics and
   both binding results. Leave the received installer outside the build.
3. Capture the [public MSI record](recipient-record-e2845a6c.md#public-reconstruction-records)
   from the actual received and rebuilt installers, using the original
   reviewed notes. Keep the complete local logs private. Use UTF-8
   text for `$log`, excluding tool inputs, receipts and program files.
   Keep `$record`, `$log`, `$report`, `$vsReport` and the new
   private `$supplement` outside all three working directories. Record the two evidence hashes
   independently.

```powershell
py -3.13 -IB $proof observe $route $inputs $area $private $record $log $supplement --dotnet-report $report --vs-report $vsReport
if ($LASTEXITCODE) { throw 'SDK or MSI evidence mismatch' }
if ((Get-FileHash -LiteralPath $report).Hash -ne '8d926b3e7c147f78e12fedccaafbc110890173d315093a5c98e0971d079e32bb') { throw 'Check the guest .NET report' }
if ((Get-FileHash -LiteralPath $vsReport).Hash -ne '1128ba1cba8ad6b8818abca35a35da4f7601dd4ca95cea3f0225d8ba9b892c56') { throw 'Check the guest compiler report' }
Get-FileHash -LiteralPath $record, $supplement, $report, $vsReport
```

Keep `$report` from the .NET check and `$vsReport` from the Visual
Studio check separate. Record the UTC time, host, tool origins,
applicable terms and all four hashes in the private evidence register.
The observer verifies both report files before writing the supplement.
It records their digests under `guestReportSha256`. Preserve both
files for review. The SDK preflight remains a separate input check. On the
Linux preparation host keep the [reference notices](wix-reference-terms.md#after-disconnection)
and verify them against the Windows profile before closing the trial.
Set `area` to the corresponding Linux SDK directory.

```bash
set -euo pipefail
echo "a7db1a43b643ca740672d7b1d702e8e162799ee1eb1be140ec1c2ef116debee3  $area/reference-terms-windows.zip" | sha256sum --strict -c -
```

An identical .NET report can be produced from the media. A hosted
receipt can yield the same Visual Studio report. Confirm the guest
commands and origin independently. Preserve differences for review.

Capture checks the project and source notice digests, the real SDK
archive, both SDK reports, the native
handoff and both linked files. It requires the same effective source
in the preview and build. The linked receipt must be a separate
file from `private/build.json`, `inputs/binding/build.json` and
`inputs/out/historical-build.json` even though all bytes must match.
The earlier `27ec376e` observer checked only the first path.
Use `ef8ff37a` to inspect older supplements without `sourceNoticeSha256`.
Their format cannot establish that these texts accompanied the build. Repeat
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
Set `report` and `vsReport` to the privately retained .NET and Visual
Studio JSON files. Check each digest against the recipient's own
register. Use the same evidence reader revision as at capture.

```bash
set -euo pipefail
qa=tools/rust-qa/prototype/offline
sha256sum "$record" "$supplement"
python3 -IB "$qa/recipient_sdk.py" check "$route" "$review/candidate-access.json" "$archive" "$record" "$log" "$supplement" \
    --dotnet-report "$report" --vs-report "$vsReport"
```

Require `fileHashesMatched`, `guestReportsMatched` and
`sdkReceiptMatched`. The file comparisons leave
`toolEntitlementVerified` false. Obtain the actual license and
tool provenance separately. Compare the effective archive with the
[original and edited subset references](wix-candidate-rebuild.md).
The reader rejects a known archive from another route even when
the same replacement is used throughout. A different compressor
can yield an unfamiliar subset digest. If
`sourceArchiveMatchesReference` is false, independently repeat
the selected or edited preparation with the recipient's compression
tools and verify the 1,029 inputs and effective digest before relying
on that result. The command above checks the evidence only and
returns `subsetReplayedLocally=false`.

For either text route, set `area` to the operator's own verified
SDK preparation with the matching recipes, source notices, pack and
eleven inputs. Use an isolated offline guest with the corresponding
compressor and run the stronger comparison below. No SDK package,
native tools or program execution are needed for this readback.
Use the operator's separately authenticated historical ZIP.

```bash
set -euo pipefail
case "$route" in selected|edited) ;; *) exit 2 ;; esac
python3 -IB "$qa/recipient_sdk.py" check "$route" "$review/candidate-access.json" "$archive" "$record" "$log" "$supplement" \
    --dotnet-report "$report" --vs-report "$vsReport" --replay-area "$area"
```

Require `subsetReplayedLocally=true`. This means the operator could
reproduce the claimed source archive. It cannot establish that the
recipient actually compiled from it. Check the recipient's commands,
tools, source rights and actual access separately. The operator
recreates the exact CRLF SDK receipt from the authenticated original
using the reported source archive digest and two raw NuGet pack hashes.
Every other field including native tools, managed references, synthetic
MSI results and package layout must match. Investigate an identical
receipt (`sameAsOriginalSdkReceipt=true`) for reuse. Also inspect
`originalRawPackMatches`. Each of the two booleans compares one reported
pack against **both** original hashes. A changed source archive alone
makes the complete receipt different. It does not change these comparisons.

For another previously authenticated whole-TAR receipt set `prior` to
its private `sdk.json` and append `--prior-sdk "$prior"` to the check.
Repeat the option for each additional receipt. `priorSdkComparisons`
reports the receipt digest and two match flags per reference, in order.
The check enforces the same historical recipe. Authenticate the origin
and digest of each control separately. Investigate any match, including
a single pack in either position. An empty list means no additional
controls were supplied. Neither matches nor differences prove how the
recipient produced a file. Compare the recipient's access, provenance, host
entitlements, commands, logs and material actually provided. Document
any correction privately on the [operator worksheet](candidate-access-e2845a6c.md#private-operator-worksheet).
Keep [source delivery](source-duties-e2845a6c.md) and redistribution
review open until the evidence supports a decision.

## Cloud controls

At `dde66eac` Python 3.12 and 3.13 verified the original inputs
and the edited inputs with their respective historical writers.
Each comparison used the complete selection and gzip levels 1, 6
and 9. Each route yielded three different archive hashes with a
single uncompressed TAR digest. Both ordinary defaults reproduced
the level 9 hashes. The corresponding compression settings matched
in the detached reader. A different compressor setting or an
unexplained digest prevented the comparison. The raw TAR SHA-256
values in this test were as follows.

| Route | Decompressed TAR |
| --- | --- |
| `selected` | `128a744a4fc8f1a216165f3fcf7d4ee9c26521011eaba28c3536c0634bca85d0` |
| `edited` | `d476b18efcc31ff10838d66fb2351c31ce4a9607b38df494f5aeecd6f69fc1cf` |

The operator CLI also repeated the previous 24 modeled receipt
comparisons. All 16 text selection cases used `--replay-area`.
The other eight used the historical TAR pin. No independent recipient
or Windows compilation was involved.

At `07ab0d00` both interpreter versions passed 34 record and
33 SDK tests. Each verified all three Linux preflights using the
26 public files and compared four original SDK receipts across three
modeled routes. Each of the 24 comparisons matched both raw packs
only to its own reference. The CLI refused missing or swapped tool
reports. The .NET controls came from the two media ZIPs, the Visual
Studio control from a hosted report. Three additional diagnostic
receipts including an 86,309-byte fixture and the public JSON inputs
were recognized as copied evidence in original and compact forms.
The controls did not use an independent recipient, installed
Microsoft tools, actual guest capture or a new linked MSI.

At `94aac32f` the two readers passed 31 and 28 tests respectively
under Python 3.12 and 3.13. Earlier capture could accept a previous
SDK receipt as trial notes unless the operator supplied that reference.
Changing JSON formatting also defeated exact guest report comparisons.
Both stages now check complete guest reports and historical SDK
receipts after JSON parsing within the existing 65,536-byte limit.
Both interpreters recognized all four archived SDK receipts, each
in original and compact form. All 24 modeled pack comparisons matched
only their respective reference. Review larger files, excerpts and
narratives manually. None of these checks authenticates the writer.

All three Linux preflights passed again with the updated reader.
The [edited preparation](wix-edited-texts.md#before-disconnection)
required only the icon alongside the existing pack, media and support
inputs. The separate [handoff](windows-installer-public-e2845a6c.md#verify-the-handoff-separately)
passed with the reader license beside the binding directory. The two
PowerShell report hash checks passed on Linux with media and hosted
controls and refused swapped files. Neither guest command was run.

At `195eb3f4` both Python versions repeated the Linux checks for
all three routes with 26 public files each. The whole TAR, original
selection and edited selection required 9, 11 and 11 SDK inputs and
6, 3 and 4 source notices respectively. The [Windows reports](wix-sdk-notices.md#results-at-195eb3f4)
passed their diagnostic checks and were refused as historical receipts.
[Anonymous acquisition](wix-project-texts.md) reproduced the edited
selection independently of the TAR in this Cloud. Across the three
routes and both interpreters all 24 simulated raw pack comparisons
matched only their own original records. The recipient's own
rebuild, native binding, installation and delivery record remain open.

At `0c4496bc` Python 3.12 and 3.13 each passed 26 SDK observer and
31 record tests. Both verified the documented offline preparations
for the whole, selected and edited routes with six, three and four
source notices respectively. The 24 modeled pack comparisons matched
only their own references. The edited route requires the exact Microsoft
MIT file both inside its source ZIP and beside the inputs. The observer
rejects the previous edited readers and stale previews as trial notes.
Inspect the actual files and provenance separately. No independent
Windows capture was performed.

At `9d516c65` Python 3.12 and 3.13 passed 24 SDK and 31 record tests
each. Both repeated all three preflights, including the new three-file
edit, with the same reference ZIP and respective source notices. Each
of the 24 modeled pack comparisons matched only its own reference.
The current observer rejects the previous edited preview as evidence.
It also rejects the two retired readers and the earlier edited preview
and build identities as trial notes. Keep the original reader and
input versions together for past records. Inspect all notes manually.
The separate [hosted diagnostics](wix-sdk-notices.md#hosted-comment-comparison)
are ineligible for historical product capture.

At `3bec7a73` both Python versions passed 22 SDK and 31 record tests.
All three documented Windows-only preparations passed offline with
cached inputs. All produced the same 18-file Microsoft reference ZIP
and verified the appropriate three or six source notices. Each of
four archived pairs of raw pack
hashes matched only its own reference across three routes and both
interpreters (24 modeled comparisons). The observer rejects complete
SDK previews, build reports and preflight summaries up to 64 KiB as
trial notes even when reserialized. Review larger files, excerpts and
other content manually. No recipient was involved.

At `d82eb6f6` both Python versions passed 15 SDK and 31 recipient
tests and repeated the 16 modeled comparisons below. The SDK reader
also rejects the exact .NET and Visual Studio diagnostic reports and
scripts as notes. The operator check compares the notes against every
receipt passed via `--prior-sdk`. Preserve the original notes and all
receipts separately. A modified copy may have a different hash, so a
person still needs to review the content.

With `04936479` both isolated Linux preflights verified the original
source notices. Both Python versions compared the x64 and ARM64 SDK
receipts from `6860e960` and `e2845a6c`. Across 16 controls each pair
matched only its own reference, including when the selected source
digest replaced the TAR digest in memory. These were modeled reports
using archived builds. No historical receipt was edited. The 13 SDK
tests include swapped and mixed packs, missing or changed terms,
overlapping roots and input files presented as trial notes. The
observer cannot establish a human review of a log.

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
