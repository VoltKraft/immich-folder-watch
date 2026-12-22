# WiX sources and reconstruction from one Windows project commit

**Private rehearsal at `0ac609db06a9ffd9218b790a868fa2ee20fd678b`.**
The project pack and a fresh public text selection reproduced the
managed part of the reduced WiX 6.0.2 SDK without the upstream TAR,
an earlier project commit, a producer SDK or an MSI receipt in the
guest. No independent person, Windows compiler, SDK execution or
product binding took part. Keep RI-AC09 open.

For the [edited comparison](#edited-source-and-credit-comparison)
use its own commit, input ZIP and expected results. Keep the
historical package pins unchanged.

## Source and redistribution decisions

- For each authorized copy follow [MS-RL §3 and AGPL sections 1 and 6](wix-operator-e2845a6c.md#two-different-source-obligations).
  Supply the source of each distributed file containing WiX code with
  the complete MS-RL. Preserve credits, terms and third-party notices.
  The two historical installer conclusions remain scoped to those
  payloads. Compiling WiX independently under [WiX 6 §4](wix-operator-scope.md#wix-source-acquisition)
  does not settle past use of prebuilt SDKs, actions or extensions.
- Account for the modified generator when determining Corresponding
  Source. Keep actual modifications, inputs, build and installation
  scripts, dependency sources, relinking materials and instructions
  accessible beside the relevant program, under the applicable terms.
  Retain proof of availability and remedy any gaps for prior recipients.
  A list of URLs, checksums or a later successful Git fetch alone
  cannot establish [source delivery](source-duties-e2845a6c.md#check-the-route-available-to-the-recipient).
- The Git path below avoids selecting the four Merge DLLs and two
  validation databases in the full TAR. The diagnostic 193-file SDK
  uses five of them. The 179-file recipe uses none. The regular job
  still acquires the TAR. Keep it, the SDK and caches private. Compare
  [header material](wix-header-comments.md), DTF messages, artwork
  and all other original terms before any transfer. The unedited
  selection preserves the upstream comments and API definitions.
- The [Microsoft comparison](windows-project-recovery.md#verify-the-microsoft-and-wix-inputs)
  at this revision reproduced all eight windows-rs imports and both
  license texts. No complete Merge DLL or validation file matched
  any of the 3,650 Git paths. This test cannot exclude embedded or
  transformed code. Apply the MIT choice to those imports only.
  Check the [actual grant](wix-host-rights.md#which-rights-need-evidence)
  per operator, host, channel and date, including VM and automation
  rights. Record the applicable redist list, permitted files, notices,
  downstream terms and any indemnity separately. The reference ZIPs
  do not authorize copying Microsoft tools or binaries.

## Prepare a clean project and editable sources

Use an isolated Debian 13 x64 guest, Git 2.56.1, Python 3.12 or 3.13,
Bash, curl, coreutils, tar and Info-ZIP. Use fresh private directories,
no credentials or Git alternates and an independently trusted LF
checkout. Keep the producer outside the guest. For the simulation
replace `REVISION` in [the producer block](windows-project-recovery.md#check-the-initial-download)
with the full hash above. For an actual private candidate first
[authenticate and restore its download](../../tools/rust-qa/prototype/offline/candidate-project.md)
using its own revision. Set `PROJECT` to the absolute six-file
directory and `REVISION` independently. Use the packaged
[restore commands](../../tools/rust-qa/prototype/offline/candidate-project.md#restore-one-project-tree)
through the single-commit count check. Stay at the restored root.
The separate 486-input application fetch is unnecessary for this SDK.

```bash
set -euo pipefail
umask 077
test "$(git rev-parse HEAD)" = "$REVISION"
m=tools/rust-qa/prototype/msi
area=$(mktemp -d)
reader=$PWD/$m
route=selected
profile=linux-sdk
mkdir "$area/inputs"
python3 -IB "$m/wix_git_texts.py" texts "$area/inputs/texts-originals.zip" >"$area/git.json"
curl -q -fsSL --proto '=https' --proto-redir '=https' \
  https://raw.githubusercontent.com/dotnet/standard/18a36291e48808fa7ef2d00a764ceb1ec95645a5/LICENSE.TXT -o "$area/LICENSE.TXT"
```

The [Git checks](wix-selected-texts.md#acquire-selected-originals-directly-from-git)
require 1,025 distinct blobs for 1,028 paths. Stop if partial fetch
is unsupported or the inventory differs. For a source-only test
disconnect now and run just the following block. For compilation
first complete the connected preparation below. Use a new directory
for each independent trial.

```bash
texts=$area/texts
python3 -IB "$m/wix_candidate_sources.py" --original-texts \
  "$area/inputs/texts-originals.zip" "$area/LICENSE.TXT" "$texts" >"$area/texts.json"
(cd "$texts" && sha256sum --strict --quiet -c SHA256SUMS)
sha256sum "$texts/SHA256SUMS"
```

Expect SHA-256 `acc6e384e4a2f9cbd61426ff1cebbd31ae92fdc57d3c3de5445275260ac03c11`.
The 1,033 texts comprise the originals, three adaptations, SimpleJson
notice and README. Review the change descriptions alongside the
corresponding originals. Edit a separate copy. The build replays
the recorded edits and rejects unexpected differences. This source
check needs neither NuGet nor an icon. It verifies the 396 DTF
messages against the historical resource hash. The build reproduces
the old CRLF conversion for comparison only. Never load the damaged
resource. The credited XML restores a comment omitted by the regular
serializer. The report keeps both hashes. Leave the [corrected
bindings](recipient-notices-e2845a6c.md) separate.

Only on an authorized operator host with an existing pinned TAR and
NETStandard.Library 2.0.3 package, compare the alternative preparation.
Use absolute paths and copy only the verified text tree into this
control. Do not send the full TAR to recipients.

```bash
python3 -IB "$m/wix_candidate_sources.py" "$tarball" "$standard" "$area/control" >"$area/control.json"
diff -qr "$texts" "$area/control"
```

## Rebuild in a disconnected Linux guest

While connected check [tool and service terms](wix-sdk-selected.md#while-connected).
Set `media` to the absolute directory holding the authenticated
[SDK archives](wix-sdk-offline-e2845a6c.md#prepare-private-inputs)
`sdk6.zip`, `sdk10.zip` and `linux.tar.gz`. Use only the media links
there. Keep the current project, `area` and text selection. Skip the
historical pack, WiX TAR and separate MSBuild packages. Set `packages`
to a private directory with just the six authenticated NuGet packages.
For authorized acquisition use only the [six-package loop](wix-framework-probe.md#repeat-on-debian-13-x64)
from `for pair` through `done` with `downloads=$packages` and an
authorized full Linux SDK as `DOTNET_ROOT`. Verify signatures and
record revocation settings. Acquire the [icon](wix-burn-icon.md)
directly without checking out another project revision.

```bash
icon=$area/stub.ico
curl -q -fsSL --proto '=https' --proto-redir '=https' --max-time 120 \
  https://raw.githubusercontent.com/wixtoolset/wix/b3f340393117094a75ea8ced77f2357e4aa095e7/src/burn/stub/stub.ico -o "$icon"
echo "141e7f84586d0fcf987560ed5d5aa5985caa4316d63886998d9c4c807509ad58  $icon" | sha256sum --strict -c -
reader=$PWD/$m
route=selected
profile=linux-sdk
```

Run only the second [reference preparation block](wix-reference-terms.md#before-disconnection)
to fill `terms`. The current reader matches the recorded digest.
Disconnect, run the text preparation above, then run the following
block from the restored project root.

```bash
support=$area/support
mkdir "$support"
cp "$packages"/*.nupkg "$support/"
cp "$icon" "$support/stub.ico"
cp "$support"/*.nupkg "$area/inputs/"
cp "$texts/notices/SimpleJson.txt" "$area/inputs/"
cp LICENSE "$area/"
python3 -IB "$reader/wix_reference_terms.py" selected "$area"
for n in LICENSE.TXT OSMFEULA.txt; do cmp "$area/source-notices/$n" "$texts/$n"; done
cmp "$area/source-notices/SimpleJson.txt" "$texts/notices/SimpleJson.txt"
```

Verify and extract [both Windows licenses and notices](wix-reference-terms.md#windows-support-and-notices)
using the first shell block. Extract the SDK files with the first
[disconnected block](wix-sdk-selected.md#disconnected-linux-build).
Verify the [22-file reference ZIP](wix-reference-terms.md#after-disconnection)
before compilation. Keep the shell in `area`. The nine support files
stay separate from the editable texts and reference notices.

```bash
dd if="$media/sdk6.zip" of="$support/6.0.428.range" bs=1 skip=67438 count=16263 status=none conv=excl
dd if="$media/sdk10.zip" of="$support/10.0.401.range" bs=1 skip=61464 count=15882 status=none conv=excl
export DOTNET_ROOT="$area/linux" DOTNET_CLI_HOME=$(mktemp -d)
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_PROCESSOR_COUNT=3
export DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
args=("$REVISION" "$PROJECT" "$texts" "$support" "$area/windows")
python3 -IB "$reader/wix_candidate.py" "${args[@]}" >preview.json
python3 -IB "$reader/wix_candidate.py" "${args[@]}" --managed-linux "$area/linux" >managed.json 2>compiler.log
sha256sum preview.json managed.json
```

The [observer](../../tools/rust-qa/prototype/msi/wix_candidate.py)
validates the pack in a fresh repository, all 52 recipe pins, matching
observers, the builder command and comparison helpers. Only the
temporary Linux checkout gets the comparison patch. The comparison
revision `e2845a6c` identifies the reference preview. The input
revision, tree, pack, selection and actual subset TAR retain separate
identities. Compare the effective manifests if transport encoding varies.

| December 21 internal trial | SHA-256 |
| --- | --- |
| Simulated project pack | `fc79d6420e7b4f5645d4f74ceb69f48821e9c7af9a9721de23fb92e267cd69e7` |
| Temporary subset TAR | `02a3176573cd4d41a8b88b076c816540d913ab3209448f09027fd30471afadeb` |
| Preview, 113 paths | `4acf8f95c27cb1db07e583aab151b68dfe02570476851c55a399232f576f0402` |
| Managed report, 161 paths | `b407583221d9b1a610f07878499e097c5383af9463070443b55b5c7047d74898` |
| Operator import and project comparison | `06a63dd8f213c08b830d05e94dcaf10dbbbe15c91d913b46b4efe8a4a389a3bf` |

The isolated Cloud guest reused authenticated SDKs, packages, reference
texts and icon. The WiX texts and MIT grant were freshly fetched
without credentials. Both source preparations matched byte for byte.
Python 3.12 and 3.13 agreed on all 1,029 compiler inputs, 26 managed
outputs and five assembly checks. Retain the CS0108, CS1701, SYSLIB0012
and SYSLIB0021 warnings. No WiX runtime was tested.

## Recheck at the recovery commit

Repeat the [clean source preparation](#prepare-a-clean-project-and-editable-sources)
and [disconnected Linux build](#rebuild-in-a-disconnected-linux-guest)
with `REVISION=9694c2eead9b60617d5c173dcde8e5d5a954a7ba` and the
[matching six project files](linux-recovery-9694c2ee.md#recover-the-regular-inputs).
Use Python 3.13, the original text selection, the pinned icon, previously
authenticated packages and SDK media. Use [the source terms and both
reference profiles](wix-reference-terms.md) with the selected inputs.
Keep the historical and edited diagnostic routes separate.

The anonymous fetch recovered 1,025 distinct blobs for 1,028 WiX
files, plus the separate MIT text. The initial offline sandbox did
not expose the existing SDK volumes. A second fresh acquisition and
a read-only mount of the verified media succeeded. The source selection
checked 396 DTF messages, three adaptations and the notice restoration
in the selection only. Both profiles matched the earlier six packages.
The Windows profile checked 17 text records with no Linux references.
The Linux SDK profile checked 21 with two Linux references. Both
reports explicitly leave redistribution and independent access open.

```bash
sha256sum --strict -c - <<'SUMS'
3473392bacf3717e53f65958e5ea9c8868c5f8a0c9338c2e292c3087887a0179  preview.json
f4c6ac18a53054eabc41bc07867147fb358e8df57c30509fdec996d6dc2c71ab  managed.json
SUMS
```

Compared with the retained `0ac609db` Python 3.13 execution, only
the project pack, revision and tree fields differed in the managed
report. All 161 paths, 26 assembly outputs and five binding checks
matched. The four compiler warning categories above remained.
**Still unperformed** are the 18 additional native SDK paths, both
new MSI bindings, the actual recipient comparison and operator
approval. The regular job still downloads the full WiX TAR. Do not
transfer its Microsoft files or infer permission from this comparison.

## Verify the retained Windows notices

Use the current selected source route for the unedited 179-file
comparison. Keep the nine compiler inputs separate from the nine
retained files below. The [reader](../../tools/rust-qa/prototype/msi/wix_candidate_terms.py)
requires the latter before the native build, including when saving the
SDK for MSI binding. For an earlier revision use its own reader and
preserve the original report. The edited diagnostic has its own notice
set and cannot supply this comparison.

Prepare `area` on the authorized disconnected machine as described
[above](#rebuild-in-a-disconnected-linux-guest). Retain the project
`LICENSE`, the three selected [WiX notices](wix-reference-terms.md#source-notices-before-use)
and both original pairs of [Windows .NET texts](wix-reference-terms.md#windows-support-and-notices).
Use the six verified packages in `area/inputs` and the separate net472
MIT text. Generate the Windows profile in addition to any Linux profile.
Skip the first command only if the original Windows ZIP already exists.
Use a new private directory for each trial.

```bash
set -euo pipefail
umask 077
python3 -IB "$reader/wix_reference_terms.py" windows "$area"
retained="$area/retained"
mkdir "$retained"
mkdir "$retained/terms"
cp -R "$area"/{LICENSE,source-notices,reference-terms-windows.zip} "$retained/"
cp -R "$area/terms"/{6.0.428,10.0.401} "$retained/terms/"
(cd "$retained" && echo 'a7db1a43b643ca740672d7b1d702e8e162799ee1eb1be140ec1c2ef116debee3  reference-terms-windows.zip' | sha256sum --strict -c -)
```

To test before Windows binding, run the following in the same Linux
shell after completing the [managed prerequisites](#rebuild-in-a-disconnected-linux-guest).
Use fresh report paths. Check the two reports with the
[subset reader](recipient-inputs.md#wix-subset-and-build-record), using
`preview-notices.json` and `managed-notices.json` for the two inputs.
The additional field changes the report digests.

```bash
args=("$REVISION" "$PROJECT" "$texts" "$support" "$area/windows" --windows-notices "$retained")
python3 -IB "$reader/wix_candidate.py" "${args[@]}" > "$area/preview-notices.json"
python3 -IB "$reader/wix_candidate.py" "${args[@]}" --managed-linux "$area/linux" \
    > "$area/managed-notices.json" 2> "$area/managed-notices.log"
```

Require `windowsNotices` with the Windows ZIP digest, the net472 MIT
digest, the project license, three WiX notice digests and four Windows
SDK text digests. The reader compares NuSpec files, licenses and
third-party texts against the staged packages. It compares the four
original SDK documents to their compressed ranges. A machine's shared
SDK license directory may describe another installation. Both
`operatorRightsVerified` and `distributionApproved` must remain false.
Keep original [service and package evidence](wix-nuget-e2845a6c.md#service-and-package-terms)
and [host rights](wix-host-rights.md) separately. A missing text,
indirect path, wrong profile or altered original must stop the check.

On December 22, with the project at `75a2935c` and the new observer,
fresh Git originals, the separate MIT text, both Windows SDK archives
and the retained packages reproduced the expected notice set. Python
3.12 and 3.13 independently rejected each of 17 single-file changes
to the nine retained files, six packages and two ranges. No SDK or
installer was supplied to another party.

## Native comparison still required

**Not run.** Provision the [licensed disconnected Windows x64 VM](wix-sdk-offline-e2845a6c.md#build-in-the-windows-vm)
with a fresh standard account, Git, Python 3.13, PowerShell 7.4+ and
short private NTFS paths. Verify [Visual Studio](wix-vs-inputs.md#windows-guest)
and [Windows .NET](wix-dotnet-inputs.md#windows-guest), including
`$vs`, `$dotnet`, PATH and temp directories. Use the 18-file
`windows` reference profile and preserve the original notices.
Set `$revision`, `$project`, `$texts` and `$support` as above from
authorized inputs. Use only the VM prerequisites in the historical
guide. Here `$project` contains six files, `$texts` has 1,033 texts
plus `SHA256SUMS` without hard links, and `$support` contains the
six packages, two ranges and icon. Use absolute paths.
Start at the matching trusted LF checkout. Disable network adapters.
For a product containing the [recipient handoff](recipient-inputs.md)
use the following block. The Windows comparison requires its own
`texts-originals.zip` and verified icon as well as the editable texts.
Prepare the [retained notices](#verify-the-retained-windows-notices)
from authorized originals and set `$retained` to that directory inside
the guest. Preserve the files and both directories with original names
and line endings. Do not copy a tool installation into the guest.
Set `$originals` to the absolute path of that ZIP and `$work` to an
existing empty private directory outside the checkout and all inputs.
Set `$packSha256` and `$tree` independently from the authenticated
project listing and top-level tree in `projects.json`. Use PowerShell 7.4 or newer with Python 3.13.
Retain the SDK only within this disposable VM for the binding step.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE = '1'
$env:DOTNET_NOLOGO = '1'
$m = 'tools/rust-qa/prototype/msi'
if ($packSha256 -cnotmatch '^[a-f0-9]{64}$' -or
    (Get-FileHash (Join-Path $project 'project.pack')).Hash -ne $packSha256) { throw 'Different project' }
$pair = Join-Path $work 'pair'
$subset = Join-Path $work 'subset'
$sdk = Join-Path $work 'private.nupkg'
$native = Join-Path $work 'native.json'
$log = Join-Path $work 'native.log'
New-Item -ItemType Directory $pair | Out-Null
Copy-Item -LiteralPath $originals -Destination (Join-Path $pair 'texts-originals.zip')
Copy-Item -LiteralPath (Join-Path $support 'stub.ico') -Destination $pair
py -3.13 -IB "$m/wix_recipient_subset.py" $pair $subset
py -3.13 -IB "$m/wix_candidate.py" $revision $project $texts $support $dotnet `
    --windows-notices $retained --build $vs --save-private $sdk > $native 2> $log
if ($LASTEXITCODE) { throw 'WiX replay failed' }
$r = Get-Content -Raw $native | ConvertFrom-Json -AsHashtable
$s = $r.nativeReceipt
if (!$r.sdkBuilt -or !$r.historicalPreviewMatched -or $r.productMsiBuilt -or
    $r.revision -ne $revision -or $s.sourceSha256 -ne $r.inputs['wix.tar.gz'] -or
    $s.package.files.Count -ne 179 -or $s.binding.compilerFiles -ne 34 -or
    $r.sdkSha256 -ne '2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0') { throw 'Unexpected result' }
py -3.13 -IB "$m/wix_recipient_subset.py" --verify $pair $subset `
    --match native $native $revision $tree $packSha256 --sdk $sdk > (Join-Path $work 'matched.json')
if ($LASTEXITCODE) { throw 'Different SDK or source receipt' }
Get-FileHash $native, $log, $sdk
```

Require the same `windowsNotices` record in `native.json` and
`matched.json`. The subset reader and the returned binding check
reject missing or changed records. Keep the actual documents private.
Expect the remaining 18 native paths and repeated synthetic bindings
for x64 and ARM64. Never install fixtures. Require the exact SDK
digest before [binding the current product](candidate-project-receipts.md#disconnected-windows-x64-binding).
Keep the unmodified report, matching receipt, private tool records and
logs. Expect `comparisonMode=native`, `sdkBuilt=true` and
`productMsiBuilt=false` at this stage. Retain the absolute paths in
`$pair`, `$subset`, `$native` and `$sdk` until binding finishes.
Discard the disposable SDK and comparison TAR with the private VM after
testing. Do not send these files with the product. For an older control
use that revision's original command without `--save-private`.
The [historical procedure](wix-sdk-selected.md#local-windows-comparison)
uses a separate `e2845a6c` project pack and SDK build. Its
[recipient observer](recipient-record-e2845a6c.md) accepts only that
historical product. Record access, costs, failures, an actual source edit,
rebuild, installation and relinking for the [current delivery](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence).
Another interpreter on the same service cannot establish independent access.

## Edited source and credit comparison

**Private trial at `7808b73afe4b70c6ee47b541740e2371ae48487d`.**
Keep this alternative separate from the [original comparison](#prepare-a-clean-project-and-editable-sources).
The Windows build command and regular SDK pins are unchanged.
This reader checks the complete workflow file and the loaded
comparison helpers against the restored project. A matching file
cannot establish that any particular hosted run used it.

### Prepare only the edited ZIP for the build guest

Use a separate authorized preparation host with the same prerequisites
and the revision above. Follow [project and text acquisition](#prepare-a-clean-project-and-editable-sources)
through the Git and MIT downloads. Before disconnecting, acquire the
[pinned windows-sys 0.61.2 crate](wix-edited-texts.md#operator-preparation)
using only the first shell block there. Keep `crate` as an absolute
path. Disconnect and run these commands in the restored project.

```bash
python3 -IB "$m/wix_selected_texts.py" recover texts "$area/inputs/texts-originals.zip" \
  "$area/LICENSE.TXT" "$area/texts.zip" >"$area/selected.json"
python3 -IB "$m/wix_edited_texts.py" "$area/texts.zip" "$area/texts-edited.zip" \
  --windows-sys "$crate" >"$area/preparation.json"
echo "a52ddefb50d6e107ccd7151f66192afe91565e6f038a0f07593af03d7ffab136  $area/texts-edited.zip" | sha256sum --strict -c -
```

Keep both unedited ZIPs and the crate off the build guest. Preserve
the original licenses and change history on the preparation host.
The edited ZIP holds 1,033 texts, `selection.json` and `SHA256SUMS`.
The embedded historical product fields identify the original
comparison. Use the new observer report for the actual build.

### Check the edited sources offline

Use the same six-file project and separately trusted revision in a
fresh guest. Restore the project through the single-commit count
check. Start at its root. Set `edited` to the absolute path of the
authenticated edited ZIP.

```bash
set -euo pipefail
umask 077
test "$(git rev-parse HEAD)" = "$REVISION"
m=tools/rust-qa/prototype/msi
area=$(mktemp -d)
mkdir "$area/inputs"
```

Follow the [separate SDK and package preparation](#rebuild-in-a-disconnected-linux-guest)
through the icon check. Set `route=edited` before acquiring the
reference texts. Keep `profile=linux-sdk`. Disconnect. Skip the
original text and TAR steps. Replace the source staging block with
the following commands.

```bash
set -euo pipefail
umask 077
support=$area/support
mkdir "$support"
cp "$packages"/*.nupkg "$support/"
cp "$icon" "$support/stub.ico"
cp "$support"/*.nupkg "$area/inputs/"
cp "$edited" "$area/inputs/texts-edited.zip"
echo "a52ddefb50d6e107ccd7151f66192afe91565e6f038a0f07593af03d7ffab136  $area/inputs/texts-edited.zip" | sha256sum --strict -c -
unzip -p "$area/inputs/texts-edited.zip" notices/SimpleJson.txt >"$area/inputs/SimpleJson.txt"
cp LICENSE "$area/"
python3 -IB "$reader/wix_reference_terms.py" edited "$area"
sha256sum "$area/source-notices/"*
```

Keep the four notices including `windows-sys-MIT.txt`. Continue the
[offline procedure](#rebuild-in-a-disconnected-linux-guest) through
the four Windows notices, SDK extraction, reference ZIP checks, both
`dd` commands and environment exports. Replace the `args` assignment
and subsequent commands with the following.

```bash
args=("$REVISION" "$PROJECT" "$area/inputs/texts-edited.zip" "$support" "$area/windows" --edited)
python3 -IB "$reader/wix_candidate.py" "${args[@]}" >edited-preview.json
python3 -IB "$reader/wix_candidate.py" "${args[@]}" --managed-linux "$area/linux" >edited-managed.json 2>edited.log
sha256sum edited-preview.json edited-managed.json
```

The December 21 internal test used existing WiX Git texts, the MIT
text, SDKs and packages. Fresh public downloads of the crate, icon and
three Microsoft reference texts matched the local inputs. The guest
had no original WiX archive, producer package or network. Both Python
versions produced the same reports.

| Item | SHA-256 |
| --- | --- |
| Edited manifest | `d73641d882afc0d50c48ce9150268f5f8d531e43ee2ce3daf12b7e5eca90f208` |
| Temporary subset in this trial | `de5e5d2b863a6b1c7724f79aa1cad6c6b16100bcacd0b5e4a3810b5022d9e726` |
| Edited preview | `294b1d3bbe82debf8407b1af7afcd7a1d1dcb08526895c1428790ea472a96194` |
| Edited managed report | `538708ea982007e36bc63af03aea32cee7b0e261cf63b5736fe02772f4f1a258` |
| Credited 161-path layout | `4a80c574abbb5ce9ae8accaf53ce87d1d50b654a801abebaea424e1553791f24` |

The reader checks the seven source edits, all 40 generated declarations,
four source notices and 1,029 compiler inputs. It compares all 26
managed outputs and 161 paths before restoring the original comment
in all three Framework configurations with [the diagnostic helper](wix-sdk-notices.md).
The top-level `layout` and `layoutSha256` describe that initial
comparison. Only `editedDiagnostic` records the final credited files
and layout digest. The other 158 paths matched. The preview alone
cannot establish a compiled result. The historical DTF resource,
native tools and [artwork](wix-burn-icon.md) require separate review.
Keep the [MS-RL and MIT texts](wix-mask-review.md) with the edited
source. Do not substitute this ZIP for the original sources of earlier
deliveries or infer a right to redistribute the SDK.

The 161-path map contains complete matches for MS-RL, OSMFEULA
and SimpleJson. No whole-file digest matched the separate 1,141-byte
Microsoft MIT text. Retain all four source notices beside the
diagnostic. Do not rely on the SDK alone to convey that notice.
This comparison does not scan for embedded text or determine whether
a particular API declaration is independently protectable.

The [extra notice package](wix-candidate-trial.md) uses a separate
copy at a later revision. It adds the exact MIT file and verifies
every previous member. Its independent generator comparison changes
and restores one source line in temporary build trees.

### Edited native diagnostic

**Not run.** Use the [same isolated VM prerequisites](#native-comparison-still-required)
and `windows` reference profile. Retain the four edited source
notices. Use the authenticated ZIP path as `$edited`, keep the same
nine-file `$support` and run the following in a fresh directory
at the trusted checkout root with the same PowerShell environment.

```powershell
$ErrorActionPreference = 'Stop'
$m = 'tools/rust-qa/prototype/msi'
py -3.13 -IB "$m/wix_candidate.py" $revision $project $edited $support $dotnet --edited --build $vs > edited-native.json 2> edited-native.log
if ($LASTEXITCODE) { throw 'Edited diagnostic failed' }
$r = Get-Content -Raw edited-native.json | ConvertFrom-Json -AsHashtable
$s = $r.nativeReceipt
if (!$r.sdkBuilt -or $r.revision -ne $revision -or $r.productMsiBuilt -or
    $s.sourceSha256 -ne $r.inputs['wix.tar.gz'] -or $s.package.files.Count -ne 179 -or
    $s.binding.compilerFiles -ne 34 -or !$s.binding.synthetic -or $s.binding.installed -or
    $r.editedDiagnostic.configurations.Count -ne 3 -or $r.adaptations.creditInSelectionOnly -or
    $r.sdkSha256 -ne '3bd54f93524eca9a48793e134915d63092b9dcf343b82d5cb11cdd07096a85dc') { throw 'Unexpected edited result' }
Get-FileHash edited-native.json, edited-native.log
```

Require two identical synthetic builds per architecture, no fixture
installation and no SDK export. Keep the report and log only.
Verify actual recipient access, host rights and native product binding
separately. No new MSI or operator authorization follows from this test.
