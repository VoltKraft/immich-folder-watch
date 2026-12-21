# WiX sources and reconstruction from one Windows project commit

**Private rehearsal at `0ac609db06a9ffd9218b790a868fa2ee20fd678b`.**
The project pack and a fresh public text selection reproduced the
managed part of the reduced WiX 6.0.2 SDK without the upstream TAR,
an earlier project commit, a producer SDK or an MSI receipt in the
guest. No independent person, Windows compiler, SDK execution or
product binding took part. Keep RI-AC09 open.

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
Obtain the two original Windows .NET SDK ZIPs and Linux SDK TAR under
`media`, the six authenticated NuGet packages alone under `packages`
and the separate `stub.ico` from the linked instructions. Set `icon`
to its absolute path. Use the [reference preparation](wix-reference-terms.md#before-disconnection)
for `selected` and `linux-sdk` in the same `area`. The current reader
matches the recorded digest. Use its second shell block to fill
`terms`. Disconnect, run the text preparation above, then run the
following block from the restored project root.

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

## Native comparison still required

**Not run.** Provision the [licensed disconnected Windows x64 VM](wix-sdk-offline-e2845a6c.md#build-in-the-windows-vm)
with a fresh standard account, Git, Python 3.13, PowerShell 7.4+ and
short private NTFS paths. Verify [Visual Studio](wix-vs-inputs.md#windows-guest)
and [Windows .NET](wix-dotnet-inputs.md#windows-guest), including
`$vs`, `$dotnet`, PATH and temp directories. Use the 18-file
`windows` reference profile and preserve the original notices.
Set `$revision`, `$project`, `$texts` and `$support` as above from
authorized inputs. Start at the matching trusted LF checkout. Disable
network adapters and retain only the report and log from this check.

```powershell
$ErrorActionPreference = 'Stop'
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE = '1'
$env:DOTNET_NOLOGO = '1'
$m = 'tools/rust-qa/prototype/msi'
py -3.13 -IB "$m/wix_candidate.py" $revision $project $texts $support $dotnet --build $vs > native.json 2> native.log
if ($LASTEXITCODE) { throw 'WiX replay failed' }
$r = Get-Content -Raw native.json | ConvertFrom-Json -AsHashtable
$s = $r.nativeReceipt
if (!$r.sdkBuilt -or !$r.historicalPreviewMatched -or $r.productMsiBuilt -or
    $r.revision -ne $revision -or $s.sourceSha256 -ne $r.inputs['wix.tar.gz'] -or
    $s.package.files.Count -ne 179 -or $s.binding.compilerFiles -ne 34 -or
    $r.sdkSha256 -ne '2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0') { throw 'Unexpected result' }
Get-FileHash native.json, native.log
```

Expect the remaining 18 native paths and repeated synthetic bindings
for x64 and ARM64. Never install fixtures. Perform [product binding](windows-recipient-e2845a6c.md#repeat-native-binding-without-earlier-commits)
separately for the original product. Record access, costs, failures,
an actual source edit, rebuild, installation and relinking through
the [recipient procedure](recipient-record-e2845a6c.md). A second
interpreter on the same service cannot establish independent access.
