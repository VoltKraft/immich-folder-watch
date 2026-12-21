# Direct WiX compiler reconstruction at e2845a6c

**All 32 managed x64 CLI files matched the compiler used for both
0.2.2526 MSIs.** This Linux cross-build used the exact Windows .NET SDK
support files. It restored the original attribution to the CLI configuration
and omitted two disputed resources. The [LLVM-MinGW alternative](wix-mingw-e2845a6c.md)
now builds all 34 files. It changes the native helper and configuration.
The exact MSVC helper rebuild, execution and binding remain untested
for this direct selection. The [179-file SDK](wix-sdk-build.md#product-binding)
and [operator review](wix-operator-e2845a6c.md) still govern the candidate.

Use the [upstream recipe](wix-upstream-e2845a6c.md) for the two source
ZIPs and alternative native helper without an existing producer kit.
Check [acquisition rights](wix-nuget-e2845a6c.md#service-and-package-terms)
before obtaining packages for either managed build.
For a separate build without any Windows SDK support DLLs use the
[NuGet procedure](wix-nuget-e2845a6c.md#disconnected-linux-trial).
Its compiler differs in eleven files.

## Which files the direct compiler needs

The [selector](../../tools/rust-qa/prototype/msi/wix_recipient.py) verifies
both MSI receipts and the [1,032 original and adapted texts](wix-operator-e2845a6c.md#what-the-text-selection-establishes).
Its new private ZIP keeps 860 texts plus a receipt and checksum list.

- 710 original C# files cover the direct CLI, including managed Core.Burn
  and Dtf.Resources. The original database generator and its [single
  change](wix-sdk-build.md#private-database-generator) are both available.
  Building the CLI directly avoids the MSBuild tasks, Dtf.WindowsInstaller
  and all 396 messages in the DTF installer error table.
- 142 native files include DUtil and wixnative. Both project source
  lists parsed with 68 and six unconditional compilation units. The native
  Burn engine and stub, including its icon, are absent. The direct MSI
  builder uses no bundle, merge module or ICE database.
- Eight files cover MS-RL, the historical binary terms, SimpleJson
  attribution and MIT text, upstream build properties, the application
  manifest, original and adapted CLI configurations and the adapted
  generator. The revised writer restores the full upstream prolog
  with its copyright and license before checking all seven redirects.
  The new configuration SHA-256 is
  `2cc078dd1a2ea157fa74dc618ef618a43aa0b3bf7ccf4902cd2a36b1f16c07a3`.

The ZIP contains no compiler, library binary, full upstream TAR or SDK.
Retain MS-RL for the WiX files and keep the independent project scripts
and [support prerequisites](wix-microsoft.md#windows-net-and-nuget) separate.
A recipient also needs the observer checkout with the build scripts,
authorized local tools, the product inputs and the [remaining build and
installation material](source-duties-e2845a6c.md). This trial establishes
no third-party delivery, redistribution permission or resolution of past
operator obligations. Keep the ZIP private.

## Repeat the offline checks on Linux x64

Use Bash, unzip, coreutils and Python 3.12 or 3.13 at the observer root.
Complete the [original selection](wix-operator-e2845a6c.md#repeat-offline)
first, keeping `transfer` and `work` from that check. Provision the Linux
.NET SDK 10.0.401 with runtime 10.0.12 in `dotnet` and place the [six
pinned NuGet packages](../../tools/rust-qa/prototype/msi/wix_framework_probe.py#L22-L29)
under `downloads` as lowercase `<id>.<version>.nupkg` files. Set
`windows_support` to `sdk/10.0.401/Sdks/Microsoft.NET.Sdk/tools/net472`
from a separately authorized Windows x64 .NET SDK 10.0.401. The reader
needs 19 DLLs from that directory. It verifies each against the original
Windows receipt before use.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p test_wix_recipient.py
python3.13 -IB "$m/wix_recipient.py" select "$transfer" "$work/text.zip" "$work/cli.zip" > "$work/selection.json"
echo "e52099d7133a925ddc0265bb5a6331b2c5f8a57d08f1f7ae63d5373fb36fa4da  $work/cli.zip" | sha256sum --strict -c -
unzip -q "$work/cli.zip" -d "$work/check-cli"
(cd "$work/check-cli" && sha256sum --strict --quiet -c SHA256SUMS)
```

The trial reads only the new ZIP, local toolchain and observer scripts.
It discards all target binaries. Only the metadata reader runs under
.NET. Use a disposable working area and keep the source ZIP and reports
separate from any package or upload.

```bash
set -euo pipefail
export DOTNET_ROOT="$dotnet" DOTNET_CLI_HOME="$work" DOTNET_CLI_TELEMETRY_OPTOUT=1
export DOTNET_NOLOGO=1 DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1 DOTNET_PROCESSOR_COUNT=2
python3.13 -IB "$m/wix_recipient.py" trial "$work/cli.zip" "$downloads" "$dotnet" \
  --windows-support "$windows_support" > "$work/windows.json"
python3.13 -IB "$m/wix_recipient.py" trial "$work/cli.zip" "$downloads" "$dotnet" > "$work/linux.json"
echo "429bd99eba2b319bf736e468890859e2eaac71049c44f9acf3d9caeef23b39e3  $work/windows.json" | sha256sum --strict -c -
echo "9a97535252e714f5fb3421da53eea2362d60e101c91944a9e7c00ca10777d2e4  $work/linux.json" | sha256sum --strict -c -
```

Both Python versions passed the five portable tests and produced the
same ZIP. Its 861 checksum entries passed readback. The Windows support
trial produced identical JSON on both interpreters. The Linux SDK alone
produced byte-identical copies of all 11 managed
WiX outputs and 13 of the 21 support DLLs. Its seven NuGet libraries and
Newtonsoft.Json differ. With the Windows support directory all 32 matched.
Both reports list the restored configuration separately and omit
`wixnative.exe`. The 32 assemblies' names, versions, tokens and static
references matched the original metadata digest in both cases. The
first check incorrectly limited external names to the compiler input
list, missing System.IdentityModel referenced by NuGet.Protocol. The
checker now reads the complete pinned Framework 4.7.2 reference list.
Roslyn still reported CS1701 for System.IO.Compression. Check runtime
loading on the native host.

## Restore the compiler trial without an observer checkout

[Prepare the three trials](source-duties-e2845a6c.md#separate-the-three-x64-trials)
on the producer. On the separate Linux host use Bash, Git, Python 3.13,
the compiler prerequisites above, a fresh private directory and no
network. Set `kit` to the absolute path of the copied `wix-x64` directory. Set `dotnet`,
`windows_support` and `downloads` to the provisioned absolute paths.
Do not install the compiler under test. Authenticate the inputs before
running any scripts.

```bash
set -euo pipefail
umask 077
(cd "$kit" && sha256sum --strict --check -) <<'SUMS'
387916b2ef0f3353af63afe6c4e01b3bea7955cb122d045477e05376da5c3d40  recipient_msi.py
8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef  LICENSE
dfdfa673953cd2cf33655c0e8ae85ab73af9521a7c943483274d6b125c0030dd  wix_recipient.py
c1982874f0ee19fdb19ccf48cd3d4228c163b4dade81c75642ebcf1d04862d1e  wix_sources.py
c9362f7900073ea3c9831a36e040575d1704c58735600c3a1982d3ae09d594ca  project.pack
e52099d7133a925ddc0265bb5a6331b2c5f8a57d08f1f7ae63d5373fb36fa4da  cli.zip
SUMS
work=$(mktemp -d)
python3.13 -IB - "$kit" "$work/project" <<'PYTHON'
from pathlib import Path
import runpy, shutil, sys
kit, project = map(Path, sys.argv[1:])
msi = runpy.run_path(str(kit / 'recipient_msi.py'))
msi['restore'](kit / 'project.pack', project)
for name in ('wix_recipient.py', 'wix_sources.py', 'recipient_msi.py'):
    dest = project / msi['BASE'] / name
    assert not dest.exists()
    shutil.copyfile(kit / name, dest)
PYTHON
cd "$work/project"
git status --short
export DOTNET_ROOT="$dotnet" DOTNET_CLI_HOME="$work" DOTNET_CLI_TELEMETRY_OPTOUT=1
export DOTNET_NOLOGO=1 DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1 DOTNET_PROCESSOR_COUNT=2
m=tools/rust-qa/prototype/msi
python3.13 -IB "$m/wix_recipient.py" trial "$kit/cli.zip" "$downloads" "$dotnet" \
  --windows-support "$windows_support" > "$work/windows.json"
echo "429bd99eba2b319bf736e468890859e2eaac71049c44f9acf3d9caeef23b39e3  $work/windows.json" | sha256sum --strict -c -
git diff --exit-code HEAD
```

Expect three untracked Python files and a clean tracked tree. The
original `installer_terms.py` predates the named-import revision
constant. The source selector now reads that revision from the same
`recipient_msi.py` that restores the project. No replacement of a tracked
builder is required. In a disconnected Linux namespace the three scripts,
authenticated pack and CLI ZIP reproduced the Windows support report
with Python 3.12 and 3.13. The Linux-only comparison above also matched
on 3.13. Only the tool directories and system prerequisites were
available alongside those inputs. CS1701 persisted. Neither the host
tools nor their license rights form part of the six-file selection.

## Local Windows x64 check still required

**Not run.** On a disposable x64 Windows VM use the same verified ZIP,
observer and NuGet files with a licensed Visual Studio x64 developer
PowerShell, x64 target, MSVC 14.52.37025, Windows SDK 10.0.26100.0,
Python 3.13 and the Windows x64 .NET SDK and runtime above. Disconnect
the VM after provisioning. Set `$zip`, `$downloads` and `$dotnet` to the ZIP
path, package directory and .NET root.

```powershell
$ErrorActionPreference = 'Stop'
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$script = 'tools/rust-qa/prototype/msi/wix_recipient.py'
$result = py -3.13 -IB $script trial $zip $downloads $dotnet
if ($LASTEXITCODE) { throw 'WiX CLI rebuild failed' }
$report = $result | ConvertFrom-Json
if ($report.missing.Count -or ($report.changed -join ',') -ne 'wix.exe.config' -or
    @($report.cliFiles.psobject.Properties).Count -ne 34) { throw 'Unexpected direct compiler files' }
```

Expect all 33 executable or library digests, including the native helper,
to match. The restored header is the only allowed difference. This check
deletes the temporary compiler. Before adopting this variant qualify its
changed compiler digest, repeat [synthetic binding](wix-sdk-build.md#synthetic-msi-qualification)
and repeat the [original product checks](candidate-e2845a6c.md#windows-x64)
for any new packages. No candidate pin has been changed.
