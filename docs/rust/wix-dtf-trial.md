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
includes 396 messages. The [separate restoration](wix-dtf-history.md)
traces them to at least the WiX 3.0 RTM import and verifies the
regenerated resource. Review the actual grant. The [DTF lookup](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/dtf/WixToolset.Dtf.WindowsInstaller/InstallerUtils.cs#L80-L99)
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

## Acquire only the managed originals

**Passed internally at `fec68417`.** The [Git reader](wix-selected-texts.md#acquire-selected-originals-directly-from-git)
now supports a smaller selection through `wix_dtf_trial.py acquire`.
It checked the committed tree and exact path list before asking for
file contents. It requested 786 distinct file objects for 787 paths.
It omitted 3,833 paths including the message list, icon, test binaries
and native sources. The separate notice combines the original Outercurve
credit with the verified MIT permission and warranty text. Its digest
must agree with the historical notice before the ZIP is made available.

Use a private Linux x64 profile, Bash, Python 3.13, Git 2.56.1, tar,
GNU coreutils, curl, HTTPS access to GitHub and a filesystem supporting
hard links. Use the LF checkout at `5a0fa230ac6487bc82fe1d31db50b12019f5bb2d`.
Keep the project license and history of changes. No operator ZIP,
WiX TAR, original message file or previous compiler is needed for
this step. Confirm the terms for the [separate build prerequisites](#disconnected-linux-comparison)
and stage them before disconnecting.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
stage=$(mktemp -d)
mkdir "$stage/project"
echo "f76ab187df5b9ed2880fd47c99e4c63f20590db4d92390be501bb1d02d380b73  $m/wix-recipes.sha256" | sha256sum --strict -c -
sha256sum --strict --quiet -c "$m/wix-recipes.sha256"
(cd "$m" && sha256sum --strict -c -) <<'SUMS'
31edab253b10a6b3abb8b228791bf27dd858ad38343a7a5b13527d2d926ecc6c  wix_git_texts.py
0365c9707aae9753e381188548bea7489f8ef28ff2dd43887169b24c00b88359  wix_dtf_trial.py
bc5ea2bb1b3b819cbfdbfc4b3e1877c61b14010796e4835ccaeba6c10c3f05f8  wix_sdk_selected.py
SUMS
for test in git_texts dtf_trial; do
  python3.13 -IB -m unittest discover -s "$m" -p "test_wix_$test.py"
done
(cut -c67- "$m/wix-recipes.sha256"; printf '%s\n' "$m"/{wix_dtf_trial.py,wix_dtf_resources.cs,wix_sdk_notices.py,wix_sdk_offline.py,wix_sdk_linux.patch,wix_selected_texts.py,wix_git_texts.py,wix_sdk_selected.py}) | tar -cf - -T - | tar -C "$stage/project" -xf -
curl -qfsSL --proto '=https' --proto-redir '=https' https://raw.githubusercontent.com/dotnet/standard/18a36291e48808fa7ef2d00a764ceb1ec95645a5/LICENSE.TXT -o "$stage/LICENSE.TXT"
python3.13 -IB "$stage/project/$m/wix_dtf_trial.py" acquire "$stage/LICENSE.TXT" "$stage/managed.zip"
(cd "$stage" && sha256sum --strict -c -) <<'SUMS'
18647d26bc4c4d892a5fd29de1264d10906b3124cafa98313300ff300441c7f0  LICENSE.TXT
1e3f04dc8eeee0f139a152dfe12d2c06d4596121859a214a6ce023913b4961e3  SimpleJson.txt
754425a1acf925b20bcd9ad8f3575802c640b73689b2ba4164bcddff0d31be4b  managed.zip
SUMS
```

Expect seven Git tests, thirteen DTF tests and three matching hashes.
The two partial repository warnings are expected. Record any extra
objects or failed checks and stop. Disconnect and use `stage` for
the [first build](#disconnected-linux-comparison). Keep the separate
notice with the ZIP. The internal repeat used existing verified .NET,
MSBuild and NuGet inputs. It did not test outside access or Windows.

For the second build, acquire `cli-originals.zip` separately with
the [CLI profile](wix-selected-texts.md#acquire-selected-originals-directly-from-git)
and recover its own notice. Keep the two work directories apart.
The operator comparison below is optional when acquiring directly.

## Operator preparation

Use the LF observer checkout at `5a0fa230ac6487bc82fe1d31db50b12019f5bb2d`,
Bash, Git, Python 3.13, unzip, GNU tar and coreutils.
Keep the pinned WiX TAR (`wix`) and [original selection directory](wix-upstream-e2845a6c.md#run-disconnected)
(`both`) on the authorized operator machine. Use new private directories.
The selector obtains the path list and full SimpleJson notice from
`texts.zip`. Keep that notice beside either ZIP before moving it to
an authorized system, including the Windows guest. The selector reads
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
unzip -p "$both/cli.zip" notices/SimpleJson.txt | cmp - "$stage/SimpleJson.txt"
(cut -c67- "$m/wix-recipes.sha256"; printf '%s\n' "$m"/{wix_dtf_trial.py,wix_dtf_resources.cs,wix_sdk_notices.py,wix_sdk_offline.py,wix_sdk_linux.patch,wix_selected_texts.py,wix_sdk_selected.py}) | tar -cf - -T - | tar -C "$stage/project" -xf -
(cd "$stage" && sha256sum --strict -c -) <<'SUMS'
1e3f04dc8eeee0f139a152dfe12d2c06d4596121859a214a6ce023913b4961e3  SimpleJson.txt
754425a1acf925b20bcd9ad8f3575802c640b73689b2ba4164bcddff0d31be4b  managed.zip
0c4e37054eccc5e752fe4e984018d60950c9ad0dff1ff8c0e4c3d3a90321af30  cli-originals.zip
SUMS
```

Expect thirteen tests. Verify the project files independently against
the observer commit above. The two ZIPs still have their original
digests. `SimpleJson.cs` credits Outercurve and links to MIT. The
[additional file](wix-selected-texts.md#disconnected-recipient-check)
supplies the full notice. The managed build checks it before extraction
and refuses a missing, linked or altered notice. Keep the full checkout
off the Linux build systems. Recheck permission before any transfer.

## Disconnected Linux comparison

Use fresh Debian 13 x64 profiles with independently provisioned tools.
Start with `managed.zip`, `SimpleJson.txt` and a disposable copy of
`project/` in a new directory. Set `area` to that absolute directory
and `media` to the three .NET archives. Allow 3 GiB. Use only the
[authorized prerequisites](wix-sdk-selected.md#while-connected) for
the three archives and six NuGet packages. No original WiX TAR, icon,
installer message list, project pack or previous report is needed.

1. Place the six packages under `area/inputs`. From `area` run the
   [support checks](wix-sdk-selected.md#prepare-separate-inputs) from
   the Windows archive SHA-512 checks through the two `dd` commands
   and eight input hashes. Leave exactly eight files under `inputs/`.
2. Run the [Linux extraction](wix-sdk-selected.md#disconnected-linux-build)
   from the beginning of the shell block through the second `unzip`,
   including both reference assemblies. Stop before the SDK preview.
3. From `area` apply the patch once to the disposable copy. Capture
   the compiler diagnostics and reference digest with the report.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
export DOTNET_ROOT="$PWD/linux" DOTNET_CLI_HOME=$(mktemp -d)
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_PROCESSOR_COUNT=3
export DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
(cd project && git apply --no-index "$m/wix_sdk_linux.patch")
python3.13 -IB "project/$m/wix_dtf_trial.py" build_sdk managed.zip inputs windows linux > managed.json 2> managed.log
grep -Fx 'Linux SDK reference map SHA-256 9dbc62975646bc74bd69a890f4ec07a4f9e3c8aed2c759fdaf469cafa20976f8' managed.log
echo '83ac3d7f55739391b3857c462b4b585187ea9b306e5311111b84e0425605c2a1  managed.json' | sha256sum --strict -c -
```

Python 3.12 and 3.13 agreed. The managed compiler emitted CS0108 once,
CS1701 four times, SYSLIB0012 three times and SYSLIB0021 four times.
The Linux SDK pair replaces both separate 17.3.2 packages. The same
report digest covers both builds. The log distinguishes the reference
map actually checked. Neither pair replaces the original Windows
references for native qualification. All 25 unchanged outputs still
match. No SDK was packaged.

To repeat the earlier control on a fresh copy, use the [separate
MSBuild extraction](wix-sdk-offline-e2845a6c.md#repeat-the-linux-managed-comparison)
through creation of `framework/Microsoft.Build.Utilities.Core.dll`
instead of step 2. In step 3 use `build managed.zip inputs windows linux framework`
in place of `build_sdk managed.zip inputs windows linux`. Omit the
Linux SDK log check and require the same JSON hash.

For the second build start from an **unpatched** project copy,
`cli-originals.zip`, `SimpleJson.txt` and the [MIT text](wix-upstream-e2845a6c.md#prepare-on-linux-x64)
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
echo '1e3f04dc8eeee0f139a152dfe12d2c06d4596121859a214a6ce023913b4961e3  SimpleJson.txt' | sha256sum --strict -c -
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
Set `$area` to the directory containing `managed.zip`, `SimpleJson.txt`
and the eight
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
if ((Get-FileHash "$area/SimpleJson.txt").Hash -ne '1e3f04dc8eeee0f139a152dfe12d2c06d4596121859a214a6ce023913b4961e3') { throw 'Different SimpleJson notice' }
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
