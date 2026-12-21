# Historical WiX SDK from selected original files

**Linux managed comparison passed. Native compilation, MSI binding
and an independent recipient remain untested.** The [reader](../../tools/rust-qa/prototype/msi/wix_sdk_selected.py)
at `802b7a85` uses the original `e2845a6c` builder and only the
1,029 WiX files it reads. It keeps a distinct source archive digest.
The [full TAR procedure](wix-sdk-offline-e2845a6c.md) remains the
historical control. No product, build workflow or package pin changed.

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
- Acquire the original `stub.ico` separately under applicable terms.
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

Use a private LF checkout at `324dd26d` or a verified successor,
Linux x64, Bash, Git, GNU coreutils,
Python 3.12 or 3.13, unzip and a new work directory. Allow 3 GiB for
the Linux comparison. For a recipient use [direct Git acquisition](wix-selected-texts.md#acquire-selected-originals-directly-from-git)
with `profile=texts`. Set `stage` to that completed directory and
return to the observer root. The [operator preparation](wix-selected-texts.md#operator-preparation)
remains a separate alternative. Retain the complete notice. Use the
[verified one-commit project pack](linux-public-e2845a6c.md#prepare-without-producer-access)
in `kit`. In an authorized internal exercise set `support` to the
[eight supporting inputs](wix-sdk-offline-e2845a6c.md#prepare-private-inputs)
obtained on the receiving side. Use the six pinned NuGet packages and
two Windows .NET SDK notice ranges only. Omit the WiX TAR and its
checksum line there. Obtain and verify both complete Windows .NET SDK
ZIPs before extracting ranges. Set `icon` to a new private file path.

```bash
set -euo pipefail
umask 077
curl -fsSL 'https://raw.githubusercontent.com/wixtoolset/wix/b3f340393117094a75ea8ced77f2357e4aa095e7/src/burn/stub/stub.ico' -o "$icon"
echo "141e7f84586d0fcf987560ed5d5aa5985caa4316d63886998d9c4c807509ad58  $icon" | sha256sum --strict -c -
m=tools/rust-qa/prototype/msi
area=$(mktemp -d)
mkdir "$area/inputs"
cp "$kit/project.pack" LICENSE "$area/"
cp "$m"/{recipient_msi.py,wix_sources.py,wix_sdk_offline.py,wix_sdk_selected.py,wix_sdk_linux.patch} "$area/"
cp "$stage"/{texts-originals.zip,SimpleJson.txt} "$area/inputs/"
cp "$icon" "$area/inputs/stub.ico"
cp "$support"/*.nupkg "$support"/*.range "$area/inputs/"
echo "4cd04cac2cb32c6415f0c92005c5f75f24a181a6ad160a568c1a06b0b9af701b  $area/wix_sdk_selected.py" | sha256sum --strict -c -
python3 -IB -m unittest discover -s "$m" -p test_wix_sdk_selected.py
```

Only on the operator system, use `wix` for the original pinned TAR.
Run the following check on a separate private copy of the preparation.
Keep the TAR and operator records off the recipient host.

```bash
python3 -IB "$area/wix_sdk_selected.py" "$area/project.pack" "$area/inputs" --audit "$wix" > "$area/operator.json"
echo "24de1a425712f8556ec1e12a18fba4b2ce11ee18368c579f9b05309b512b762a  $area/operator.json" | sha256sum --strict -c -
```

## Disconnected Linux build

Use the [Linux extraction steps](wix-sdk-offline-e2845a6c.md#repeat-the-linux-managed-comparison)
through the second MSBuild DLL extraction. Set `windows`, `linux`
and `framework` to those absolute directories. Disconnect before
building. The Linux patch is applied inside the temporary checkout.

```bash
set -euo pipefail
umask 077
cd "$area"
export DOTNET_ROOT="$linux" DOTNET_CLI_HOME=$(mktemp -d)
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_PROCESSOR_COUNT=3
export DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
python3 -IB wix_sdk_selected.py project.pack inputs "$windows" > preview.json
python3 -IB wix_sdk_selected.py project.pack inputs "$windows" --managed "$linux" "$framework" > managed.json
sha256sum preview.json managed.json
```

On December 21 the [Git comparison](wix-selected-texts.md#acquire-selected-originals-directly-from-git)
repeated the managed build with both interpreters. The WiX text archive,
SimpleJson notice and icon came from fresh public inputs. The project
pack, six NuGet packages, two SDK ranges and host tools came from the
previously verified cache. Both preview and managed report hashes
matched the table below. The receiving build had no full WiX TAR.

Two network-isolated Cloud sessions produced the same reports with
Python 3.12 and 3.13. They shared inputs and a host. Both full Windows
SDK downloads matched release SHA-512. Against **each** historical
product SDK, all 113 preview entries, 26 managed outputs, five binding
groups and 161 of 179 layout paths matched. The remaining 18 paths are
six native programs. The same two MSBuild reference substitutes as in
the full TAR comparison were needed. Per managed build we observed
CS0108 once, CS1701 four times, SYSLIB0012 three times and SYSLIB0021
four times. No Windows program ran.

| Linux comparison | SHA-256 |
| --- | --- |
| Sorted compact JSON of original member names to SHA-256 | `e10b5cbefeb07dcbcfa621f5500f363a43a341ccccc750b30dafa16a5e8c05a9` |
| Temporary TAR.GZ | `02a3176573cd4d41a8b88b076c816540d913ab3209448f09027fd30471afadeb` |
| Preview | `a4612966511836c98668633cf14109e06abaf16773b844add88e7994965d4733` |
| Managed | `b293b483843f9123d40f1304a4501cfaa09e5b1127c6da92c855f38b53bd4b2c` |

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
Take only the eleven files under `inputs`, the pack, license and four
Python files. Omit the Linux patch. Set `$area` to that new directory,
`$vs` to the authorized Visual Studio root and `TEMP` and `TMP` to
an empty short NTFS directory. Use PowerShell 7.4+ with guest adapters
disabled. Verify the observer independently.

```powershell
$ErrorActionPreference = 'Stop'
Set-Location $area
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE = '1'
$env:DOTNET_NOLOGO = '1'
$dotnet = Split-Path (Get-Command dotnet.exe).Source
if ((Get-FileHash wix_sdk_selected.py).Hash -ne '4cd04cac2cb32c6415f0c92005c5f75f24a181a6ad160a568c1a06b0b9af701b') { throw 'Different observer' }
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
