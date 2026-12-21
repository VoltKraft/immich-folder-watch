# Offline reconstruction of the product WiX SDK at e2845a6c

**The managed build reproduced 161 of the 179 SDK payload paths.**
This covers all 26 managed outputs and all five assembly checks in the
[two product records](candidate-e2845a6c.md). The remaining 18 paths
hold six native programs. Only the [Windows trial](#build-in-the-windows-vm)
can establish a complete SDK match. No product MSI is built by this
procedure. Use the [separate native comparison](windows-recipient-e2845a6c.md#repeat-native-binding-without-earlier-commits)
afterwards.

## What was compared

Both original MSI archives passed their [published hashes](candidate-e2845a6c.sha256).
The [receipt reader](../../tools/rust-qa/prototype/msi/private_receipts.py)
checked each SDK layout, source identity, synthetic binding, native tools
and host versions. We compared the hashes after the offline builds.
The isolated build environments had neither product archive, earlier
SDK receipts, producer checkout nor network. They ran on the same Cloud
service. We reused locally available NuGet files. Independent acquisition
by a recipient remains **untested**.

| Entry in the reduced SDK | Paths | Evidence |
| --- | ---: | --- |
| Original WiX files | 10 | Props, targets and upstream texts |
| .NET SDK inputs | 72 | 19 support DLLs at three locations, eleven .NET 6 DLLs and four versioned texts |
| NuGet inputs | 22 | Two DLLs at three locations and 16 notice or metadata files from six packages |
| Generated files | 9 | Expanded props, three redirected configurations, two runtime files and three project or attribution texts |
| Managed compilation | 48 | 25 different outputs in the layout. The 26th assembly is a compiler reference only |
| Native compilation | 18 | Three wixnative helpers at two locations each and three Burn stubs at four locations each. **Not built here** |

The [reader](../../tools/rust-qa/prototype/msi/wix_sdk_offline.py)
authenticates the original one-commit pack, nine source and support inputs
and the builder. It substitutes local reads for the six package URLs
and two exact notice ranges, with no fallback. The original checks of
the package bytes, ranges and four decompressed notices still apply.
The reader verifies the first 34 staged files, the 113 paths independent
of compilation, and source lists for 68 DUtil, six wixnative, 42 engine
and three stub units. The preview uses seven recorded binding redirects.
The managed build recalculates them from assembly metadata.

The first Linux control used an incorrect version for
`System.Runtime.CompilerServices.Unsafe`. The 113-path
comparison rejected all three resulting configurations. After matching
the Windows source order, Linux Roslyn reproduced 25 of 26 outputs.
Its built-in manifest has 479 bytes. The Windows version differs by
eleven CR bytes. The [Linux patch](../../tools/rust-qa/prototype/msi/wix_sdk_linux.patch)
selects Windows support files, sorts source lists as on Windows, writes
the three XML configurations with CRLF and passes the 490-byte Windows
manifest to the .NET 6 CLI compilation. The resulting `wix.dll` matches
`0d91adcb2093bd398aa0692122308e94a39771fce2608a2f54b9c9676c556e0c`.
All 170 .NET 6 references matched. Two of five external Framework
references came from MSBuild 17.3.2 instead of Visual Studio. Their
bytes differ. The resulting BuildTasks assembly matched. The observer
pins those two references separately and rejects other changes.

## Prepare private inputs

Use the [public one-commit pack](linux-public-e2845a6c.md#prepare-without-producer-access),
a verified LF observer checkout and a new directory outside both. Keep
the [original text selection and its exclusions](wix-operator-e2845a6c.md#what-the-text-selection-establishes)
for review. This procedure needs the complete upstream source TAR with
the original icon and DTF resource, even though neither enters the x64
direct CLI. No prepared WiX binary or license acceptance command is used.

**First check authority** under the [service and package terms](wix-nuget-e2845a6c.md#service-and-package-terms)
and [host terms](microsoft-operator-e2845a6c.md#hosted-use-and-local-reproduction).
Use the operator's authorized channel. Do not redistribute the input
folder. The six exact NuGet names and versions are in the list below.
The Linux managed check also needs `Microsoft.Build.Framework` and
`Microsoft.Build.Utilities.Core` 17.3.2 in the two lower-case files
below. Both NuSpecs state MIT and `requireLicenseAcceptance=true`.
These two references are specific to the Linux test. Neither is an
original product input. A matching file or a NuSpec flag cannot
establish the right to use a feed, supply tools or transfer the SDK.

For the Linux repeat use a disposable Debian 13 x64 account with Git,
Python 3.13, Bash, GNU coreutils, tar, unzip, the .NET runtime prerequisites
and 3 GiB of free space. Set `area` to the new private absolute directory
and `kit` to the prepared source directory. Use short paths without spaces.
From the verified observer root run

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
mkdir "$area/inputs"
cp "$kit/project.pack" "$area/"
cp "$m"/{recipient_msi.py,wix_sdk_offline.py,wix_sdk_linux.patch} "$area/"
cd "$area"
sha256sum --strict -c - <<'SUMS'
c9362f7900073ea3c9831a36e040575d1704c58735600c3a1982d3ae09d594ca  project.pack
387916b2ef0f3353af63afe6c4e01b3bea7955cb122d045477e05376da5c3d40  recipient_msi.py
8f2cc9bd7c2b608690acf7d5cec4c358a57f40b6c80c9fecacc1d04a713eddde  wix_sdk_offline.py
353a642c55b8bbf983b33af3b5bf3523f87ab98706a456df0aa60cd7c391dd17  wix_sdk_linux.patch
SUMS
```

Obtain the [WiX TAR](https://codeload.github.com/wixtoolset/wix/tar.gz/b3f340393117094a75ea8ced77f2357e4aa095e7)
as `inputs/wix.tar.gz` and place the six approved NuGet files inside
`inputs`. Obtain the official Windows x64 SDK archives for
[6.0.428](https://builds.dotnet.microsoft.com/dotnet/Sdk/6.0.428/dotnet-sdk-6.0.428-win-x64.zip)
and [10.0.401](https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.401/dotnet-sdk-10.0.401-win-x64.zip)
as `sdk6.zip` and `sdk10.zip`. For the managed check place the two
MSBuild packages beside those archives and obtain [Linux 10.0.401](https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.401/dotnet-sdk-10.0.401-linux-x64.tar.gz)
as `linux.tar.gz`. Compare [6.0](https://github.com/dotnet/core/blob/main/release-notes/6.0/releases.json)
and [10.0](https://github.com/dotnet/core/blob/main/release-notes/10.0/releases.json)
release metadata. Disconnect before processing the inputs.

```bash
sha512sum --strict -c - <<'SUMS'
c027cb47b264a13e529f8c7f3ba33ac91152b56749c8681fede1d6cd48723ae1e5f04a43bac1302ee81e35a5383f3e169654e5bb7c1d331dc11cce5a95052e32  sdk6.zip
24b670ad3d923bfcf47df6c3b034152398b42f6dbc388e10d783aee1cfb5e5817d399fc0ae2a12cfa822a55e61d34830ccb15c50ef6efee437ab874bb7c79430  sdk10.zip
SUMS
dd if=sdk6.zip of=inputs/6.0.428.range bs=1 skip=67438 count=16263 status=none conv=excl
dd if=sdk10.zip of=inputs/10.0.401.range bs=1 skip=61464 count=15882 status=none conv=excl
sha256sum --strict -c - <<'SUMS'
667b4847a66df46b3080192a02165d07fed5b0cfc50d5a2b63b5266411991f32  inputs/10.0.401.range
410822af03e132e351d238d5cdfaa65334679f7bd82f3226439e5f5d2b6c06a3  inputs/6.0.428.range
ffa0a5570a39f911399164d0581ffddef99b5e3dfbaa5f220e5ce22969bcf57c  inputs/microsoft.netframework.referenceassemblies.net472.1.0.3.nupkg
3eb87644f79bcffb3c0331dbdac3c7837265f2cdf58a7bfd93e431776f77c9ba  inputs/netstandard.library.2.0.3.nupkg
6c5ae1476bc513f1a027a78f0f61677ae787ea6ac7d81ee3ec0665d239854ab6  inputs/system.collections.immutable.6.0.1.nupkg
73d3250ca25f8fadd846f97b6eb44136ce7da25ae66cbf86d40ea84d2f32b447  inputs/system.io.filesystem.accesscontrol.5.0.0.nupkg
f4159fdd1c835e13938212d15f30cf5083d0fb797fdf094918ef691a78e767a8  inputs/system.reflection.metadata.6.0.2.nupkg
ac5a4f378ce03ca55644c6c0eb96b7b820281e12ed0a3dbc170d3e3b6d513017  inputs/system.text.encoding.codepages.6.0.1.nupkg
9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30  inputs/wix.tar.gz
SUMS
```

## Repeat the Linux managed comparison

In the same directory run

```bash
sha512sum --strict -c - <<'SUMS'
51c8b999af9e8dd9998c9edc5944e19a90788862068acd38694e098889054ce8c23d4f0c5cccfa16bf187d044562359e5ee69a9f8ad0bbe913ba90311fbce25b  linux.tar.gz
SUMS
sha256sum --strict -c - <<'SUMS'
c7f0afdb50eb097079a40d2604d6acb3f846ccca8b108e0c0c4b301c129b11dd  microsoft.build.framework.nupkg
44b29cfb0771d022b35b2d6408c305fe5c306493c8337be8b8b25f2c65860265  microsoft.build.utilities.core.nupkg
SUMS
set -euo pipefail
umask 077
mkdir windows linux framework
tar -xzf linux.tar.gz -C linux \
  ./dotnet ./LICENSE.txt ./ThirdPartyNotices.txt ./host/fxr/10.0.12/ \
  ./shared/Microsoft.NETCore.App/10.0.12/ ./sdk/10.0.401/Roslyn/bincore/ \
  ./packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0/
unzip -q sdk6.zip 'packs/Microsoft.NETCore.App.Ref/6.0.36/ref/net6.0/*.dll' \
  'sdk/6.0.428/NuGet.*.dll' 'sdk/6.0.428/Newtonsoft.Json.dll' \
  'sdk/6.0.428/System.Security.Cryptography.Pkcs.dll' \
  'sdk/6.0.428/System.Security.Cryptography.ProtectedData.dll' \
  'sdk/6.0.428/Microsoft.Build.Framework.dll' 'sdk/6.0.428/Microsoft.Build.Utilities.Core.dll' -d windows
unzip -q sdk10.zip 'sdk/10.0.401/Roslyn/bincore/Microsoft.CodeAnalysis.dll' \
  'sdk/10.0.401/Sdks/Microsoft.NET.Sdk/tools/net472/*.dll' -d windows
unzip -p microsoft.build.framework.nupkg lib/net472/Microsoft.Build.Framework.dll > framework/Microsoft.Build.Framework.dll
unzip -p microsoft.build.utilities.core.nupkg lib/net472/Microsoft.Build.Utilities.Core.dll > framework/Microsoft.Build.Utilities.Core.dll
python3.13 -IB wix_sdk_offline.py project.pack inputs windows > inputs.json
export DOTNET_ROOT="$PWD/linux" DOTNET_CLI_HOME="$PWD" DOTNET_NOLOGO=1
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
python3.13 -IB wix_sdk_offline.py project.pack inputs windows --managed linux framework > managed.json
sha256sum --strict -c - <<'SUMS'
645888d05a17e6f2f665b16afb34cd5c2052c5f5d4f2f281b098edaba65079ef  inputs.json
447fdbe12cee27ad5aa593aa99f786ed5cd395bbd5980c1c6fabc4a884d890b3  managed.json
SUMS
```

The two runs with full and minimal Linux host installations agreed. Roslyn
reported CS0108 once, CS1701 four times, SYSLIB0012 six times and
SYSLIB0021 eight times. Compare the report digests and keep the warnings.
Expect `sdkBuilt=false`, `productMsiBuilt=false` and
`distributionApproved=false`. The CLI and task assemblies were inspected
without running them. A comparison of 161 paths cannot validate the
missing native outputs or the normalized NuGet package.

## Build in the Windows VM

**Not run.** Use a licensed disposable [local Windows Server 2025 x64 VM](../../tools/rust-qa/windows-local/README.md)
with a standard account, short private NTFS paths, Git for Windows,
PowerShell 7.4+, Python 3.13 x64, .NET Framework 4.7.2 or newer,
.NET SDKs 6.0.428 and 10.0.401 in one x64 installation, MSBuild,
MSVC 14.52.37025 with x64 host tools for x86, x64 and ARM64, and Windows
SDK 10.0.26100.0 including MC and RC. The original host used Visual
Studio Enterprise 18.13.12503.80. Confirm the actual edition, installation,
tool availability and license separately. This route needs no original
`host.json`, private MSI archive or full Git history. The operator retains
those historical proofs independently.

Before disconnecting, provision your own authorized inputs. Use the
nine files under `inputs`, `project.pack` and the two verified Python
files. The Linux patch and MSBuild substitute packages are unnecessary.
Stage the [Windows Rust tools](../../tools/rust-qa/prototype/msi/offline-msi.md#disconnected-windows-x64-comparison)
for the later MSI comparison. Disable all guest adapters. In a fresh
PowerShell set `$area` to the verified directory and `$vs` to the exact
licensed installation root. Set `$env:TEMP` and `$env:TMP` to a short
empty directory owned by the test account.

```powershell
$ErrorActionPreference = 'Stop'
Set-Location $area
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE = '1'
$env:DOTNET_NOLOGO = '1'
$dotnet = Split-Path (Get-Command dotnet.exe).Source
if ((Get-FileHash wix_sdk_offline.py).Hash -ne '8f2cc9bd7c2b608690acf7d5cec4c358a57f40b6c80c9fecacc1d04a713eddde') { throw 'Wrong verifier' }
if (!(Test-Path "$vs\Common7\Tools\VsDevCmd.bat")) { throw 'Expected Visual Studio' }
py -3.13 -IB wix_sdk_offline.py project.pack inputs $dotnet > inputs.json
if ($LASTEXITCODE -or (Get-FileHash inputs.json).Hash -ne '645888d05a17e6f2f665b16afb34cd5c2052c5f5d4f2f281b098edaba65079ef') { throw 'Unexpected inputs' }
py -3.13 -IB wix_sdk_offline.py project.pack inputs $dotnet --build $vs sdk > local.json
if ($LASTEXITCODE) { throw 'Offline SDK compilation failed' }
$sdk = (Resolve-Path sdk/private.nupkg).Path
if ((Get-FileHash $sdk).Hash -ne '2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0') { throw 'Different SDK' }
```

Expect a fresh `sdk/sdk.json` with 179 entries and two normalized
packages matching the hash above. The two raw package hashes may vary.
The original builder checks 34 CLI files and two inert MSI bindings
per target. Never install those fixtures. The wrapper additionally checks
the native tool and version map, managed references, output hashes
and packer identity from both original jobs. Only after success use
`$sdk` for the [four-file product comparison](windows-recipient-e2845a6c.md#repeat-native-binding-without-earlier-commits).
Keep the private compiler in the VM. Retain the verified records, then
dispose of the VM. Stop if a tool is unavailable or a check fails.

For any intended transfer check [WiX source obligations](wix-operator-e2845a6c.md#two-different-source-obligations),
[Microsoft rights](microsoft-operator-e2845a6c.md), the omitted
configuration credit and [recipient access](source-duties-e2845a6c.md#check-the-route-available-to-the-recipient).
Rebuilding a file establishes neither authorization nor earlier delivery.
