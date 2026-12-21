# Historical WiX SDK from selected original files

**Linux managed comparison passed. Native compilation, MSI binding
and an independent recipient remain untested.** The [reader](../../tools/rust-qa/prototype/msi/wix_sdk_selected.py)
at `802b7a85` uses the original `e2845a6c` builder and only the
1,029 WiX files it reads. It keeps a distinct source archive digest.
The [full TAR procedure](wix-sdk-offline-e2845a6c.md) remains the
historical control. No product, build workflow or package pin changed.

For a separate trial with three files edited before acquisition by the
build host, see [edited sources](wix-edited-texts.md). Use the original
reader pinned below for the unchanged `selected` profile.

## What the comparison establishes

The operator checked every selected path and byte against the pinned
WiX 6.0.2 archive. Of 4,620 regular files, 3,591 are absent from the
recreated build archive. This excludes both [validation databases](wix-cub.md),
the [old installers and actions](wix-util-downloads.md) and the
[debug runtime fixture](wix-burn-fixtures.md). This reduces the files
needed on a new build host. It cannot settle prior transfers of those
files or the right to distribute the remaining inputs.

- Start from 1,028 unchanged original texts. Use `Errors.txt` to
  regenerate the 396-message resource with the original CRLF conversion.
  Use the resulting 31,461 bytes only to reproduce the old assembly.
  The [known invalid offsets](wix-operator-e2845a6c.md#what-the-text-selection-establishes)
  remain. Do not load it to check message lookup. The [empty resource
  trial](wix-dtf-trial.md) addresses a different question.
- Acquire the [original `stub.ico`](wix-burn-icon.md) separately under applicable terms.
  The public file at the exact WiX revision matched the TAR. Neither
  its availability nor a digest establishes redistribution rights.
  Preserve original credits, changes, the complete MS-RL, SimpleJson
  notice, acquisition evidence and the [operator decisions](wix-operator-e2845a6c.md).
  Verify rights to the icon, DTF messages, [Microsoft inputs](wix-microsoft.md)
  and host tools before any transfer.
- The recipient builds a temporary TAR from 1,027 remaining originals,
  the regenerated resource and the icon. All member digests are pinned
  together. The three archive readers use the actual subset hash for
  this process. The archived project and scripts retain their original
  pins. Compare the two source hashes separately. Never edit receipts
  to make the input ZIP or TAR appear identical to another archive.

## Prepare separate inputs

Use the LF observer checkout `ef8ff37ae32b776c1f7874717be240f7c572526c`,
a new Linux x64 profile, Git 2.56.1, Python 3.12 or 3.13, Bash,
curl, tar, GNU coreutils, Info-ZIP, .NET runtime prerequisites and
3 GiB free. Use short private absolute paths. Keep the same shell.
The following prepares just the WiX comparison. The [product
reconstruction](linux-public-e2845a6c.md#prepare-without-producer-access)
still requires its own dependency set.

### While connected

First verify [Windows SDK use rights](wix-microsoft.md#windows-net-and-nuget)
and [service and package terms](wix-nuget-e2845a6c.md#service-and-package-terms).
Keep the recipient's own provisioned tools separate from the operator's
files. Record channel, identity, authority, dates, location and actual
terms. Only proceed through an authorized route.

- Set `media` to the absolute directory containing both [official
  Windows archives](wix-sdk-offline-e2845a6c.md#prepare-private-inputs)
  named `sdk6.zip` and `sdk10.zip`. Add `linux.tar.gz` only for the
  managed comparison. Compare versions and SHA-512 with the release
  metadata. Retain the notices.
- Set `support` to a separate directory of six authenticated `.nupkg`
  files. For an authorized NuGet.org acquisition use only the
  [six-package loop](wix-framework-probe.md#repeat-on-debian-13-x64)
  with `downloads=$support` and the full Linux SDK as `DOTNET_ROOT`.
  The two separate MSBuild 17.3.2 packages are unnecessary here.
  Do not fetch the WiX TAR or copy the operator's build media.
- Start in the observer root. Fetch just the product commit and icon.

```bash
set -euo pipefail
umask 077
observer=$PWD
work=$(mktemp -d)
sdk_area=$(mktemp -d)
printf '%s\n' "$sdk_area"
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0
product=e2845a6cfe4b4f342c2170cfa41317ab2933a243
git init --quiet --template= -b rewrite/rust "$work/project"
git -C "$work/project" -c credential.helper= -c http.extraHeader= -c http.followRedirects=false fetch \
  --no-tags --no-recurse-submodules --depth=1 https://github.com/VoltKraft/immich-folder-watch.git "$product"
test "$(git -C "$work/project" rev-parse FETCH_HEAD)" = "$product"
curl -fsSL --proto '=https' --proto-redir '=https' \
  https://raw.githubusercontent.com/wixtoolset/wix/b3f340393117094a75ea8ced77f2357e4aa095e7/src/burn/stub/stub.ico -o "$work/stub.ico"
profile=texts
```

In a separate reference shell set `area` to the printed absolute path
of `sdk_area`. Set `route=selected` and use the same absolute `media`.
Set `profile=windows` for the Windows route alone or `profile=linux-sdk`
for the managed comparison. Run [both connected blocks](wix-reference-terms.md#before-disconnection)
there before disconnecting. Keep that shell open.

In the original shell run the [two public Git blocks](wix-selected-texts.md#acquire-selected-originals-directly-from-git)
for `profile=texts`. **Disconnect between them** after acquiring the
1,028 originals and MIT terms. The second block reconstructs the adapted
sources and SimpleJson notice. Remain offline. Leave `area` pointing
at the completed text directory.

### Prepare offline

Reproduce the [one-commit packing order](../../tools/rust-qa/prototype/offline/kit.py).
Stop on any mismatch. The new `area` is the SDK directory. Keep the
object list there for comparison. Only the eleven files below `inputs`
go into the source selection. The observer checks their names and bytes.

```bash
set -euo pipefail
umask 077
stage=$area
area=$sdk_area
test -s "$area/terms/framework-MIT.txt"
cd "$work/project"
git fsck --full --no-dangling "$product"
{
  echo "$product"
  git rev-parse "$product^{tree}"
  git ls-tree -r -t --format='%(objectname)' "$product"
} | LC_ALL=C sort -u > "$area/objects"
test "$(wc -l < "$area/objects")" = 3581
git pack-objects --stdout --threads=1 --window=10 --depth=50 --compression=6 \
  --no-reuse-delta --no-reuse-object < "$area/objects" > "$area/project.pack"
echo "c9362f7900073ea3c9831a36e040575d1704c58735600c3a1982d3ae09d594ca  $area/project.pack" | sha256sum --strict -c -
echo "141e7f84586d0fcf987560ed5d5aa5985caa4316d63886998d9c4c807509ad58  $work/stub.ico" | sha256sum --strict -c -
cd "$observer"
m=tools/rust-qa/prototype/msi
cp LICENSE "$m"/{recipient_msi.py,wix_sources.py,wix_sdk_offline.py,wix_sdk_selected.py,wix_sdk_linux.patch} "$area/"
echo "bc5ea2bb1b3b819cbfdbfc4b3e1877c61b14010796e4835ccaeba6c10c3f05f8  $area/wix_sdk_selected.py" | sha256sum --strict -c -
python3 -IB -m unittest discover -s "$m" -p test_wix_sdk_selected.py
cd "$area"
mkdir inputs
cp "$stage"/{texts-originals.zip,SimpleJson.txt} "$work/stub.ico" "$support"/*.nupkg inputs/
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

In the reference shell [stage the source notices](wix-reference-terms.md#source-notices-before-use)
and then [verify the Windows media and notices](wix-reference-terms.md#windows-support-and-notices).
For `windows` also extract the support DLLs there, verify the reference
ZIP and continue directly to the [recipient preview](recipient-sdk-e2845a6c.md#read-the-inputs-on-linux).
Skip the managed comparison.

Use the [six-package signature check](wix-nuget-e2845a6c.md#the-six-original-sdk-packages)
with the full Linux SDK outside this build if available.

Only on the operator system, use `wix` for the original pinned TAR.
Run the following check on a separate private copy of the preparation.
Keep the TAR and operator records off the recipient host.

```bash
python3 -IB "$area/wix_sdk_selected.py" "$area/project.pack" "$area/inputs" --audit "$wix" > "$area/operator.json"
echo "24de1a425712f8556ec1e12a18fba4b2ce11ee18368c579f9b05309b512b762a  $area/operator.json" | sha256sum --strict -c -
```

## Disconnected Linux build

Run the following from the same disconnected shell. The Linux patch is
applied inside a temporary checkout. `--managed-linux` reads both MSBuild
reference assemblies from the Linux SDK and verifies the entire
reference map. A missing file or mixed pair fails. This option cannot
be combined with a native build or the original `--managed` option.

```bash
set -euo pipefail
umask 077
cd "$area"
(cd "$media" && sha512sum --strict -c - <<'SUMS'
51c8b999af9e8dd9998c9edc5944e19a90788862068acd38694e098889054ce8c23d4f0c5cccfa16bf187d044562359e5ee69a9f8ad0bbe913ba90311fbce25b  linux.tar.gz
SUMS
)
mkdir windows linux
tar -xzf "$media/linux.tar.gz" -C linux \
  ./dotnet ./LICENSE.txt ./ThirdPartyNotices.txt ./host/fxr/10.0.12/ \
  ./shared/Microsoft.NETCore.App/10.0.12/ ./sdk/10.0.401/Roslyn/bincore/ \
  ./sdk/10.0.401/ref/Microsoft.Build.{Framework,Utilities.Core}.dll \
  ./packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0/
unzip -q "$media/sdk6.zip" 'packs/Microsoft.NETCore.App.Ref/6.0.36/ref/net6.0/*.dll' \
  'sdk/6.0.428/NuGet.*.dll' 'sdk/6.0.428/Newtonsoft.Json.dll' \
  'sdk/6.0.428/System.Security.Cryptography.Pkcs.dll' \
  'sdk/6.0.428/System.Security.Cryptography.ProtectedData.dll' \
  'sdk/6.0.428/Microsoft.Build.Framework.dll' 'sdk/6.0.428/Microsoft.Build.Utilities.Core.dll' -d windows
unzip -q "$media/sdk10.zip" 'sdk/10.0.401/Roslyn/bincore/Microsoft.CodeAnalysis.dll' \
  'sdk/10.0.401/Sdks/Microsoft.NET.Sdk/tools/net472/*.dll' -d windows
```

In the separate reference shell [verify the reference ZIP](wix-reference-terms.md#after-disconnection).
Require the recorded digest before resuming in the SDK shell.

```bash
export DOTNET_ROOT="$area/linux" DOTNET_CLI_HOME=$(mktemp -d)
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_PROCESSOR_COUNT=3
export DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
python3 -IB wix_sdk_selected.py project.pack inputs windows > preview.json
python3 -IB wix_sdk_selected.py project.pack inputs windows --managed-linux linux > managed.json
sha256sum preview.json managed.json
```

The December 21 trial at `ef8ff37a` fetched the project commit, icon,
WiX texts and MIT terms anonymously. The three complete .NET archives
and six packages were available locally and authenticated again.
Both isolated builds used temporary filesystems, only the listed SDK
extractions and no network. Python 3.12 and 3.13 reproduced the pack
and both reports. Compared with the original `--managed` report only
the two `managed.references.net472` MSBuild digests changed. All 26
managed outputs, five binding groups and 161 paths matched. No
Windows program ran. Recipient access to the six packages and tools
remains unverified.

For the historical comparison use the [two MSBuild 17.3.2
references](wix-sdk-offline-e2845a6c.md#repeat-the-linux-managed-comparison)
in a separate directory. Set `framework` to the absolute directory
with the two extracted DLLs. Replace `--managed-linux linux` with
`--managed linux "$framework"` and retain the separate report.
The original Python 3.13 comparison was repeated after the change.

The [earlier Git comparison](wix-selected-texts.md#acquire-selected-originals-directly-from-git)
used a cached project pack and separate MSBuild packages. Both
Linux methods matched all 113 preview entries and 161 of 179 layout
paths against **each** historical SDK. The remaining 18 paths are
six native programs. Both methods reported CS0108 once, CS1701 four
times, SYSLIB0012 three times and SYSLIB0021 four times per build.

| Linux comparison | SHA-256 |
| --- | --- |
| Sorted compact JSON of original member names to SHA-256 | `e10b5cbefeb07dcbcfa621f5500f363a43a341ccccc750b30dafa16a5e8c05a9` |
| Temporary TAR.GZ | `02a3176573cd4d41a8b88b076c816540d913ab3209448f09027fd30471afadeb` |
| Preview | `a4612966511836c98668633cf14109e06abaf16773b844add88e7994965d4733` |
| Managed with Linux 10.0.401 references | `5258cc501324fab8e84ab7c631681f98a352420167a12315cd4a3353581fdf80` |
| Managed with separate 17.3.2 references | `b293b483843f9123d40f1304a4501cfaa09e5b1127c6da92c855f38b53bd4b2c` |

Compression can change the temporary archive hash. If report hashes
differ, compare all fields including the content pin and account for
any variation in `inputs["wix.tar.gz"]`. Stop on any unexplained change.

Keep the [private SDK supplement](recipient-sdk-e2845a6c.md)
separate from the 26 public files. Use the `selected` route and
generate `preview.json` in the same guest before the following build.

## Local Windows comparison

**Not run.** Use the [licensed disconnected Windows Server 2025 x64 VM](wix-sdk-offline-e2845a6c.md#build-in-the-windows-vm)
with the same VS, MSVC, Windows SDK, .NET and Python versions, external
tool entitlement and private short paths. Use a fresh standard account.
Provision the eleven files under `inputs`, the pack, license and four
Python files under the same authority. Keep `source-notices` beside
`inputs` and retain the Microsoft notices separately. Omit the
Linux patch. Set `$area` to that new directory,
`$vs` to the authorized Visual Studio root. Follow the
[.NET comparison](wix-dotnet-inputs.md#windows-guest) and
[Visual Studio comparison](wix-vs-inputs.md#windows-guest) once
in the same shell before the preview and build.
Keep `$dotnet` and the same short case-insensitive NTFS directory for
`TMPDIR`, `TEMP` and `TMP`. Use PowerShell 7.4+ with guest adapters
disabled. Verify the observer independently.

```powershell
$ErrorActionPreference = 'Stop'
Set-Location $area
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE = '1'
$env:DOTNET_NOLOGO = '1'
if ((Get-Command dotnet.exe -CommandType Application | Select-Object -First 1).Source -ne (Join-Path $dotnet 'dotnet.exe')) { throw 'Different x64 .NET root' }
if ((Get-FileHash wix_sdk_selected.py).Hash -ne 'bc5ea2bb1b3b819cbfdbfc4b3e1877c61b14010796e4835ccaeba6c10c3f05f8') { throw 'Different observer' }
py -3.13 -IB wix_sdk_selected.py project.pack inputs $dotnet --build $vs sdk > selected.json
if ($LASTEXITCODE) { throw 'Subset SDK comparison failed' }
$r = Get-Content -Raw selected.json | ConvertFrom-Json -AsHashtable
$s = Get-Content -Raw sdk/sdk.json | ConvertFrom-Json -AsHashtable
$sdk = (Resolve-Path sdk/private.nupkg).Path
if (!$r.sdkBuilt -or !$r.historicalPreviewMatched -or $r.productMsiBuilt -or $r.distributionApproved -or
    $s.sourceSha256 -ne $r.inputs['wix.tar.gz'] -or $s.sourceSha256 -eq $r.originalReferenceSha256 -or
    $s.package.files.Count -ne 179 -or $s.binding.compilerFiles -ne 34 -or
    (Get-FileHash $sdk).Hash -ne '2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0') { throw 'Different SDK or provenance' }
Get-FileHash selected.json, sdk/sdk.json
```

Expect the same 179-file package, 34-file compiler and repeated inert
bindings for both targets. Preserve the effective input digest and both
reports with the log. Test any subsequent [native MSI comparison](windows-recipient-e2845a6c.md#repeat-native-binding-without-earlier-commits)
separately. The historical product receipt identifies upstream provenance.
Record the actual source selection and compiler trial alongside it.
Keep tools private. Neither an independent build nor delivery to earlier
recipients can be inferred from this rehearsal.
