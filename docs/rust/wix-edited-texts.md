# WiX 6.0.2 with seven edited files before the build

**Linux comparison and both corrected [Windows diagnostics](wix-sdk-notices.md#results-at-195eb3f4)
passed. Independent receipt, disconnected historical SDK compilation
and product binding from this ZIP remain untested.**
Keep the original `e2845a6c` products, receipts and sources unchanged.
Use the LF checkout `195eb3f48435d1b28003a38d021a00258d9ab2ed` for
the additional readers. Use Linux x64, Bash, Python 3.12 or 3.13, GNU
coreutils, Git, Info-ZIP, tar and a private filesystem with hard links.

## Operator preparation

**Self-preparation is also possible.** If authorized to acquire and
process the original texts, the recipient can run this step on a separate
preparation host. Stage both LF checkouts before disconnecting. Use
`324dd26d` for the linked Git procedure, then switch to `195eb3f4`
for the edit. Keep the complete recipe list, including the files under
`platform-logs` and `windows-imports`. Preserve each checkout's license.
Record who obtained each input, the revision, URL, date and terms.
Keep both original ZIPs off the disconnected build guest. If only an
edited copy is authorized, obtain that exact copy through an authorized
channel and start at [Before disconnection](#before-disconnection).

Before disconnecting, fetch the existing Microsoft crate or use a
verified local copy. With a fresh private directory on the preparation
host run the following in Bash. Keep `crate` as an absolute path.

```bash
set -euo pipefail
umask 077
crate="$(mktemp -d)/windows-sys-0.61.2.crate"
curl -qfsSL --proto '=https' --proto-redir '=https' --max-time 120 \
  https://static.crates.io/crates/windows-sys/windows-sys-0.61.2.crate -o "$crate"
echo "ae137229bcbd6cdf0f7b80a31df61766145077ddf49416a728b02cb3921ff3fc  $crate" | sha256sum --strict -c -
export crate
```

Disconnect and finish recovery in the original Git procedure.
Set `texts` to the absolute path of
`texts.zip` from the [original Git procedure](wix-selected-texts.md#acquire-selected-originals-directly-from-git)
with `profile=texts`. Only the preparation step needs that archive. From the
verified checkout root run the [producer](../../tools/rust-qa/prototype/msi/wix_edited_texts.py)
offline.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
out=$(mktemp -d)
echo "1c4cdea2f957c260a0224ca4969cc0220332911d886b13bec1be1380670cf00e  $texts" | sha256sum --strict -c -
python3 -IB -m unittest discover -s "$m" -p test_wix_edited_texts.py
python3 -IB -m unittest discover -s "$m" -p wix_sdk_bindings_test.py
python3 -IB "$m/wix_edited_texts.py" "$texts" "$out/texts-edited.zip" --windows-sys "$crate" > "$out/preparation.json"
echo "a52ddefb50d6e107ccd7151f66192afe91565e6f038a0f07593af03d7ffab136  $out/texts-edited.zip" | sha256sum --strict -c -
printf '%s\n' "$out"
```

Both interpreters passed ten tests and reproduced the 1,035 entries.
On December 21 a [single-revision trial](wix-project-texts.md) fetched 52 project inputs,
the .NET MIT text, the crate and 1,028 WiX texts (1,025 distinct Git blobs) using
public HTTPS without an account. Offline recovery and editing matched
the ZIP above and `preparation.json` SHA-256
`47faea2f3ec8fcbb82a5c9f9cfef233c62eade85a71134dbc10c6efe26277c15`.
It required neither an operator archive nor the WiX TAR. This internal
rehearsal says nothing about a specific recipient's earlier access.

- Of 1,028 WiX texts, 1,021 remain identical. The [two header edits](wix-header-comments.md)
  remove 51 ordinary comments in PatchInterop.cs and three in locutil.cpp.
  The 49 distinct omitted comment bodies did not recur as complete
  trimmed `//` comments in the 1,032 texts checked. Attribution, line
  breaks, field names, MS-RL and OSMFEULA.txt remain.
- In LockPermissionsSymbol.cs omit 11 lines of the [access mask
  diagram and key](wix-mask-review.md) and all 29 table rows. Keep the
  attribution URL on line 36, XML delimiters and declarations. Record
  both sets of original line numbers. The ZIP at `3bec7a73` retains
  the diagram and needs its own checkout and separate assessment.
- [Regenerate 40 declarations](wix-mask-review.md#regenerate-the-remaining-definitions)
  in PatchInterop.cs, WixPatchSymbol.cs, locutil.cpp, dpiutil.h,
  path2utl.cpp and thmutil.cpp. Omit five XML summary lines in
  WixPatchSymbol.cs while preserving the XML delimiters. Preserve
  the MIT notice `notices/windows-sys-MIT.txt` and record the module,
  identifier and output line in `selection.json`. The earlier edit
  at `9d516c65` kept the original definitions. Use its own checkout
  for that ZIP and its receipts.
- Keep the three adapted texts (generator, properties, corrected
  configuration), SimpleJson notice, dated `selection.json` with line
  numbers and both file hashes, and `SHA256SUMS`. The historical build
  still applies its own adaptations. Review the [configuration
  history](wix-operator-e2845a6c.md) separately.
- The ZIP omits the icon and binary DTF resource. The temporary build
  uses a separately acquired icon and recreates the historical resource
  with its [invalid offsets](wix-sdk-selected.md#what-the-comparison-establishes).
  Never load it to validate messages. Compared with the original TAR,
  1,022 of 1,029 build paths have unchanged hashes. Seven have the recorded
  edits. The member map has SHA-256
  `172ee7cf1c6fdf5bbfd93c6baa3144db217f8fadb103359d855989b338724566`.

Keep these materials private. Any proposed delivery needs separate
review of [WiX source and reciprocal terms](wix-operator-e2845a6c.md#two-different-source-obligations),
credit and change notices, other header references and declarations,
DTF messages, [icon](wix-burn-icon.md), [Microsoft inputs and tool
rights](microsoft-operator-e2845a6c.md) and the actual channel. Retain
the project license and the source notices. A later edited selection
does not establish delivery of [matching product sources](source-duties-e2845a6c.md)
or settle earlier transfers of tools, unedited sources or binaries.

For a [direct Linux CLI comparison](wix-edited-cli.md), use a separate
857-text acquisition without the icon or installer message list.
The [hosted diagnostic](wix-sdk-notices.md#hosted-comment-comparison)
recreates this same ZIP from the complete TAR, a reference package and the crate.
It corrects the configuration credit. The [earlier Linux experiment](wix-mask-review.md)
also changed the DTF resource. Neither route is the offline product recipe.

## Before disconnection

For an authorized trial record who can obtain the exact edited ZIP,
where, when, under which terms and with what permissions. Stop if there
is no authorized source. Use a separate host. Set `edited` to the
absolute file path. No original selection, header files or WiX TAR
are needed there. Keep the original packages and records off that host.

1. Stage the [evidence readers](recipient-record-e2845a6c.md#stage-the-evidence-readers).
   Stage the [online product prerequisites](windows-installer-public-e2845a6c.md#prepare-and-repeat)
   in the product shell. Prepare the pack there **after** disconnection.
   Use its absolute `kit` path below. For an existing verified 26-file
   set, `kit="$inputs/kit"` also supplies that pack.
2. Use the [connected prerequisites](wix-sdk-selected.md#while-connected)
   for `media` and `support` only. Skip its Git fetch. The product
   shell already prepares the one-commit pack. In the separate SDK
   shell run the block below for the [original icon](wix-burn-icon.md).
3. In the [reference shell](wix-reference-terms.md#before-disconnection)
   use the printed `area` and the same `media`, `route=edited` and
   `profile=windows` or `profile=linux-sdk`. Stage guest diagnostics
   as specified in the [SDK supplement](recipient-sdk-e2845a6c.md#choose-the-actual-source-route).

```bash
set -euo pipefail
umask 077
work=$(mktemp -d)
area=$(mktemp -d)
curl -qfsSL --proto '=https' --proto-redir '=https' --max-time 120 \
  https://raw.githubusercontent.com/wixtoolset/wix/b3f340393117094a75ea8ced77f2357e4aa095e7/src/burn/stub/stub.ico -o "$work/stub.ico"
echo "141e7f84586d0fcf987560ed5d5aa5985caa4316d63886998d9c4c807509ad58  $work/stub.ico" | sha256sum --strict -c -
printf '%s\n' "$area"
```

## Prepare offline

Disconnect. Start at the verified new checkout root with the absolute
paths above. Keep the reference shell separate.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
test -s "$area/terms/framework-MIT.txt"
echo "a52ddefb50d6e107ccd7151f66192afe91565e6f038a0f07593af03d7ffab136  $edited" | sha256sum --strict -c -
echo "c9362f7900073ea3c9831a36e040575d1704c58735600c3a1982d3ae09d594ca  $kit/project.pack" | sha256sum --strict -c -
echo "141e7f84586d0fcf987560ed5d5aa5985caa4316d63886998d9c4c807509ad58  $work/stub.ico" | sha256sum --strict -c -
cp LICENSE "$kit/project.pack" "$m"/{recipient_msi.py,wix_sources.py,wix_sdk_offline.py,wix_sdk_selected.py,wix_sdk_linux.patch} "$area/"
echo "ebb390801d4aa3e99ad1a00621b7e5709234fa03351e6d5407bffbc478ceeb64  $area/wix_sdk_selected.py" | sha256sum --strict -c -
python3 -IB -m unittest discover -s "$m" -p test_wix_sdk_selected.py
cd "$area"
mkdir inputs
cp "$edited" inputs/texts-edited.zip
unzip -p inputs/texts-edited.zip notices/SimpleJson.txt > inputs/SimpleJson.txt
cp "$work/stub.ico" "$support"/*.nupkg inputs/
(cd "$media" && sha512sum --strict -c - <<'SUMS'
c027cb47b264a13e529f8c7f3ba33ac91152b56749c8681fede1d6cd48723ae1e5f04a43bac1302ee81e35a5383f3e169654e5bb7c1d331dc11cce5a95052e32  sdk6.zip
24b670ad3d923bfcf47df6c3b034152398b42f6dbc388e10d783aee1cfb5e5817d399fc0ae2a12cfa822a55e61d34830ccb15c50ef6efee437ab874bb7c79430  sdk10.zip
SUMS
)
dd if="$media/sdk6.zip" of=inputs/6.0.428.range bs=1 skip=67438 count=16263 status=none conv=excl
dd if="$media/sdk10.zip" of=inputs/10.0.401.range bs=1 skip=61464 count=15882 status=none conv=excl
sha256sum --strict -c - <<'SUMS'
667b4847a66df46b3080192a02165d07fed5b0cfc50d5a2b63b5266411991f32  inputs/10.0.401.range
410822af03e132e351d238d5cdfaa65334679f7bd82f3226439e5f5d2b6c06a3  inputs/6.0.428.range
ffa0a5570a39f911399164d0581ffddef99b5e3dfbaa5f220e5ce22969bcf57c  inputs/microsoft.netframework.referenceassemblies.net472.1.0.3.nupkg
3eb87644f79bcffb3c0331dbdac3c7837265f2cdf58a7bfd93e431776f77c9ba  inputs/netstandard.library.2.0.3.nupkg
6c5ae1476bc513f1a027a78f0f61677ae787ea6ac7d81ee3ec0665d239854ab6  inputs/system.collections.immutable.6.0.1.nupkg
73d3250ca25f8fadd846f97b6eb44136ce7da25ae66cbf86d40ea84d2f32b447  inputs/system.io.filesystem.accesscontrol.5.0.0.nupkg
f4159fdd1c835e13938212d15f30cf5083d0fb797fdf094918ef691a78e767a8  inputs/system.reflection.metadata.6.0.2.nupkg
ac5a4f378ce03ca55644c6c0eb96b7b820281e12ed0a3dbc170d3e3b6d513017  inputs/system.text.encoding.codepages.6.0.1.nupkg
SUMS
```

Expect nine tests and matching digests. In the reference shell run
[source notices](wix-reference-terms.md#source-notices-before-use)
and [Windows extraction](wix-reference-terms.md#windows-support-and-notices).
Keep all four source notices. For `windows` finish the [reference
check](wix-reference-terms.md#after-disconnection). Finish the product
[handoff](windows-installer-public-e2845a6c.md#verify-the-handoff-separately)
and [26-file set](recipient-record-e2845a6c.md#public-reconstruction-records)
before the [edited preflight](recipient-sdk-e2845a6c.md#read-the-inputs-on-linux).
Expect 26 public files and eleven SDK inputs.

For `linux-sdk` use the [managed extraction](wix-sdk-selected.md#disconnected-linux-build)
and reference check there. Keep the same environment exports and
replace only the preview and managed commands with the following.

```bash
python3 -IB wix_sdk_selected.py project.pack inputs windows --edited > preview.json
python3 -IB wix_sdk_selected.py project.pack inputs windows --edited --managed-linux linux > managed.json
sha256sum preview.json managed.json
```

On December 21 both Python versions matched the 113 preview entries,
26 managed outputs, five binding groups and 161 of 179 SDK paths in
isolated Linux builds without either original source archive. Compiler
warnings remained. The Linux run excludes six native programs at 18 paths.
Check the member map above if host compression changes the effective
TAR digest. Account for every difference.

| Local record | SHA-256 |
| --- | --- |
| Preview | `7a0f7d5d97445ae8b79448850991174425e562a9560c613f27c5668ea66171ad` |
| Managed comparison | `f225bd5ac7d8109168990e8ba9fc60de0bad2387eb8b5180d7269c1e5de41b08` |

For the earlier two-file edit only, the private reports in `IFW-3bec7a73-edited-checks.zip` have archive
SHA-256 `b76735cada4da6e6652195e3c954517b7d7ac97af72ed442e2b2f15a3f3d22e2`.
They contain no SDK, source archive or recipient attestation.

## Native build

**Disconnected historical SDK and MSI binding not run.** Use the [licensed disconnected VM and same prerequisites](wix-sdk-selected.md#local-windows-comparison)
with the edited inputs and reader. Perform the [guest checks and
preview](recipient-sdk-e2845a6c.md#capture-after-a-fresh-native-build)
with `$route = 'edited'`. Use the same PowerShell session and roots.

```powershell
$ErrorActionPreference = 'Stop'
Set-Location $area
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE = '1'
$env:DOTNET_NOLOGO = '1'
if ((Get-Command dotnet.exe -CommandType Application | Select-Object -First 1).Source -ne (Join-Path $dotnet 'dotnet.exe')) { throw 'Different x64 .NET root' }
if ((Get-FileHash wix_sdk_selected.py).Hash -ne 'ebb390801d4aa3e99ad1a00621b7e5709234fa03351e6d5407bffbc478ceeb64') { throw 'Different observer' }
py -3.13 -IB wix_sdk_selected.py project.pack inputs $dotnet --edited --build $vs sdk > edited.json
if ($LASTEXITCODE) { throw 'Subset SDK comparison failed' }
$r = Get-Content -Raw edited.json | ConvertFrom-Json -AsHashtable
$s = Get-Content -Raw sdk/sdk.json | ConvertFrom-Json -AsHashtable
$sdk = (Resolve-Path sdk/private.nupkg).Path
if (!$r.sdkBuilt -or !$r.historicalPreviewMatched -or $r.productMsiBuilt -or $r.distributionApproved -or
    $r.editedTextsSha256 -ne 'a52ddefb50d6e107ccd7151f66192afe91565e6f038a0f07593af03d7ffab136' -or
    $s.sourceSha256 -ne $r.inputs['wix.tar.gz'] -or $s.sourceSha256 -eq $r.originalReferenceSha256 -or
    $s.package.files.Count -ne 179 -or $s.binding.compilerFiles -ne 34 -or
    (Get-FileHash $sdk).Hash -ne '2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0') { throw 'Different SDK or provenance' }
Get-FileHash edited.json, sdk/sdk.json
```

Require both synthetic bindings, 179 files and 34 CLI files. Preserve
all logs and any failure. After a match perform the [separate product
binding and receipt capture](recipient-sdk-e2845a6c.md#capture-after-a-fresh-native-build)
and [operator verification](recipient-sdk-e2845a6c.md#operator-verification).
Keep the actual recipient's access and build evidence separate from
these controls.
