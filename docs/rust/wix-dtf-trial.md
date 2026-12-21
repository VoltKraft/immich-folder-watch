# WiX reconstruction without the DTF message catalog

**Two internal builds at `7934b24d` reproduced the same 33 x64 CLI
files.** Neither receiving environment needed the full WiX TAR, the
Burn icon or either DTF installer message file. The original compiler
recipe and all four `e2845a6c` products remain unchanged.

| Disconnected Linux x64 trial | Evidence | Limit |
| --- | --- | --- |
| 787 original texts | 773 C# files and 14 other inputs. All 26 managed outputs built. Only `WixToolset.Dtf.WindowsInstaller.dll` changed. The other 25 outputs and five reference checks matched. | 159 of the original 161 managed layout paths matched before restoring the three configuration credits. No native tools built here. |
| 857 original texts | Recreated the [direct selection](wix-selected-texts.md) and built the [34-file alternative](wix-mingw-e2845a6c.md) with LLVM-MinGW and Windows .NET support files. | This omits DTF WindowsInstaller and BuildTasks entirely. Its native helper differs from the historical MSVC build. |
| Cross-check | The 32 managed files and the credited configuration agreed across the two builds. | The comparison excludes only `wixnative.exe` in the direct compiler. Windows execution, fixture and product binding for this combination are **untested**. |

## Why keep an empty resource

The [historical configuration](wix-operator-e2845a6c.md#what-the-text-selection-establishes)
includes 396 messages of unresolved provenance. The [DTF lookup](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/dtf/WixToolset.Dtf.WindowsInstaller/InstallerUtils.cs#L80-L99)
calls `ResourceManager.GetString` before trying `msimsg.dll`. Removing
the manifest entirely risks a missing-manifest exception. The
[trial](../../tools/rust-qa/prototype/msi/wix_dtf_trial.py) generates a
valid 180-byte table from empty input. The [metadata reader](../../tools/rust-qa/prototype/msi/wix_dtf_resources.cs)
verified the single embedded manifest name, the exact bytes, zero
entries and absent lookups for `2864` and `0000` without loading DTF.
The same assembly was placed in both host directories. The
[signing targets](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Sdk/tools/WixToolset.Signing.targets#L120-L136)
use `GetCabList` for cabinet signing. The unsigned direct binder does
not use these tasks. A system lookup can return different text or null.

**Operator decision still required.** Keep the historical resource,
its provenance, the actual generator changes and earlier distribution
evidence private. A changed DTF assembly cannot reproduce that historical
SDK byte for byte. Check the [two source obligations](wix-operator-e2845a6c.md#two-different-source-obligations)
and any prior disclosures separately. Retain the original MS-RL, all
notices, the empty-table recipe and editable changes for the alternative.
The 787 texts cover only the managed build. The 857 texts cover the
direct compiler. Neither set alone supplies all application sources or
establishes that recipients could obtain them. Keep the .NET SDKs,
NuGet files, MSBuild and any compiled tools out of a source transfer
pending their own permissions. This control confers no right to supply
the raw archive, including [historical debug code](wix-burn-fixtures.md).
No independent recipient or historical corrective delivery was observed.

## Operator preparation

Use the LF observer checkout, Bash, Git, Python 3.13, GNU tar and coreutils.
Keep the pinned WiX TAR (`wix`) and [original selection directory](wix-upstream-e2845a6c.md#run-disconnected)
(`both`) on the authorized operator machine. Use new private directories.
The selector obtains only the path list from `texts.zip`. It reads
the source bytes from the verified WiX TAR. The test below prepares
both alternatives for **separate** internal trials.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
stage=$(mktemp -d)
mkdir "$stage/project"
echo "f76ab187df5b9ed2880fd47c99e4c63f20590db4d92390be501bb1d02d380b73  $m/wix-recipes.sha256" | sha256sum --strict -c -
sha256sum --strict -c "$m/wix-recipes.sha256"
python3.13 -IB -m unittest discover -s "$m" -p test_wix_dtf_trial.py
python3.13 -IB "$m/wix_dtf_trial.py" prepare "$wix" "$both/texts.zip" "$stage/managed.zip"
python3.13 -IB "$m/wix_selected_texts.py" prepare cli "$wix" "$both/cli.zip" "$stage/cli-originals.zip"
(cut -c67- "$m/wix-recipes.sha256"; printf '%s\n' "$m"/{wix_dtf_trial.py,wix_dtf_resources.cs,wix_sdk_notices.py,wix_sdk_offline.py,wix_sdk_linux.patch,wix_selected_texts.py}) | tar -cf - -T - | tar -C "$stage/project" -xf -
(cd "$stage" && sha256sum --strict -c -) <<'SUMS'
754425a1acf925b20bcd9ad8f3575802c640b73689b2ba4164bcddff0d31be4b  managed.zip
0c4e37054eccc5e752fe4e984018d60950c9ad0dff1ff8c0e4c3d3a90321af30  cli-originals.zip
SUMS
```

Expect nine tests. Verify the recipe files independently against
`7934b24d` before use. Keep the observer tree off the Linux build
systems. Recheck permission before any transfer.

## Disconnected Linux comparison

Use fresh Debian 13 x64 profiles with independently provisioned tools.
Follow the [support input checks](wix-sdk-offline-e2845a6c.md#prepare-private-inputs)
for the Windows SDK ZIPs, six NuGet packages and two notice ranges.
Omit the WiX TAR, object pack, prior ZIPs, receipts and the TAR checksum
line. Keep only the six packages and the two ranges under `inputs/`.
Use [the Linux extraction commands](wix-sdk-offline-e2845a6c.md#repeat-the-linux-managed-comparison)
through the creation of `framework/Microsoft.Build.Utilities.Core.dll`.
This requires the same Linux .NET 10.0.401 compiler, both MSBuild 17.3.2
reference packages and verified Windows supporting files. Allow 3 GiB.
Start with `managed.zip` and a disposable copy of `project/`. Apply
the Linux patch only to this copy.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
export DOTNET_ROOT="$PWD/linux" DOTNET_CLI_HOME=$(mktemp -d)
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_PROCESSOR_COUNT=3
export DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
(cd project && git apply --no-index "$m/wix_sdk_linux.patch")
python3.13 -IB "project/$m/wix_dtf_trial.py" build managed.zip inputs windows linux framework > managed.json
echo '83ac3d7f55739391b3857c462b4b585187ea9b306e5311111b84e0425605c2a1  managed.json' | sha256sum --strict -c -
```

Python 3.12 and 3.13 agreed. The managed compiler emitted CS0108 once,
CS1701 four times, SYSLIB0012 three times and SYSLIB0021 four times.
The two external MSBuild references differ from the Windows originals.
All 25 unchanged outputs still match. No SDK was packaged.

For the second build start from an **unpatched** project copy,
`cli-originals.zip` and the [MIT text](wix-upstream-e2845a6c.md#prepare-on-linux-x64)
as `LICENSE.TXT`. Use the [LLVM-MinGW input](wix-upstream-e2845a6c.md#run-disconnected)
as `llvm.tar.xz`. Set `dotnet` to the full Linux 10.0.401 installation,
`downloads` to the directory of six pinned packages and `support` to
the Windows 10.0.401 `Sdks/Microsoft.NET.Sdk/tools/net472` directory.
Use absolute paths and a new working directory containing the specified
inputs. No 6.0 SDK, DTF error catalog or other build report is needed.

```bash
set -euo pipefail
umask 077
m=project/tools/rust-qa/prototype/msi
export DOTNET_ROOT="$dotnet" DOTNET_CLI_HOME=$(mktemp -d)
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_PROCESSOR_COUNT=3
export DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
echo '7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be  llvm.tar.xz' | sha256sum --strict -c -
python3.13 -IB "$m/wix_selected_texts.py" recover cli cli-originals.zip LICENSE.TXT cli.zip
mkdir llvm
tar -xJf llvm.tar.xz --strip-components=1 -C llvm
python3.13 -IB "$m/wix_mingw.py" cli.zip "$PWD/llvm" --private-output "$PWD/native" > native.json
cmp native.json native/receipt.json
python3.13 -IB "$m/wix_mingw_cli.py" cli.zip "$PWD/native/wixnative.exe" "$downloads" "$dotnet" "$support" > direct.json
echo '092be6f7ed767cc1edb7e604df085ea894f7a693be39dfbdebce9e9f7fdb3b53  direct.json' | sha256sum --strict -c -
```

The direct trial emitted six native warnings and CS1701 once. On the
operator system, compare the two completed reports from the LF checkout.

```bash
python3 -IB tools/rust-qa/prototype/msi/wix_dtf_trial.py compare_direct managed.json direct.json
```

Expect `matched=33` and `excluded=wixnative.exe`. Both report hashes
must match. Retain the independent host, access, build and relink
records [separately](recipient-record-e2845a6c.md). The internal
`IFW-7934b24d-wix-dtf-review.zip` contains the reports and test counts
only. Its SHA-256 is
`a61bc77912ef375e873582e7b1a579e76940acb8399df6e65ad6f67503ef4f7c`.

For the [direct MSI comparison](recipient-direct-e2845a6c.md)
keep the entire private `native` directory and `cli.zip`. Both
retained terms files and all 143 source and project texts are checked
before the managed compiler is built.

## Local Windows test still required

**Not run.** Use the [licensed disposable Windows Server 2025 x64 VM](wix-sdk-offline-e2845a6c.md#build-in-the-windows-vm),
including both .NET SDKs, the specified Visual Studio MSBuild version,
Windows PowerShell 5.1 and PowerShell 7.4 or later in the 7.x series.
Use a standard account with short private NTFS temp paths, all adapters
down and a verified LF checkout at the observer revision without the
Linux patch. The local checkout supplies the offline guest guard and
[PowerShell check](../../tools/rust-qa/prototype/msi/wix_dtf_guest.ps1).
Set `$area` to the directory containing `managed.zip` and the eight
files under `inputs`, and `$vs` to the licensed Visual Studio root.
No installation, signing, credential or production profile is needed.

```powershell
$ErrorActionPreference = 'Stop'
$env:DOTNET_NOLOGO = '1'
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE = '1'
$dotnet = Split-Path (Get-Command dotnet.exe).Source
$pwsh = (Get-Command pwsh.exe).Source
$m = 'tools/rust-qa/prototype/msi'
py -3.13 -IB "$m/wix_dtf_trial.py" guest "$area/managed.zip" "$area/inputs" $dotnet $vs $pwsh > "$area/guest.json"
if ($LASTEXITCODE) { throw 'DTF guest comparison failed' }
Get-Content "$area/guest.json" -Raw | ConvertFrom-Json | Select-Object -ExpandProperty windowsLookups
```

Expect two verified DTF copies, one for each tool directory. Each shell
compares six German and English lookups against the system module,
including missing keys, and must reject a synthetic one-byte database
with a readable InstallerException. A missing system message can yield
null. Preserve availability counts and investigate absent or misleading
messages before adopting this alternative. The test exercises the
library through the two PowerShell runtimes. Actual MSBuild behavior,
the [native helper and fixture checks](wix-mingw-e2845a6c.md#local-windows-x64-check-still-required)
and [product binding](recipient-notices-e2845a6c.md) remain separate.
