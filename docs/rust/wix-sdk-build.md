# Independent WiX 6.0.2 SDK compilation

The [private Windows workflow](../../.github/workflows/rust-candidate-windows.yaml)
builds the compiler directly from WiX sources. It leaves the [existing operator question](wix-license-07e3a7ef.md#resolving-the-operator-question)
open for every earlier access. [Sections 3 and 4](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt#L32-L49)
describe the independent compilation route under the
[source license](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/LICENSE.TXT).
These builds requested no vendor WiX package and accepted no agreement.
The full SDK stays in the compile-only job. Only the reduced package
can provide the 34 files used to bind an MSI.

The [synthetic MSI qualification](#synthetic-msi-qualification) extends
the earlier compile-only diagnostic described below.
Use the [current notice-preserving diagnostic](wix-sdk-notices.md)
for both new SDK checks. The commands below refer to the historical builder.

## Private database generator

The [source transformation](../../tools/rust-qa/prototype/msi/wix_sdk_text.py)
preserves the original license header and changes one assignment in
`GenerateDatabaseCommand.cs` before compiling the two host families.
The upstream archive is unchanged. The [Linux control](msi-rights-35097ab0.md#alternative-tested-before-database-creation)
and the Windows SDK use the same generator, SHA-256
`53d3398cb0d43bb597f7cdb1630f43ae87f15d2263e743ba36c4642ac9a21e01`.
The private template sets the project summary comment explicitly.
Keep the upstream MS-RL license, notices, source and transformation.
Do not distribute the SDK or install the fixtures.

The [compile-only run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50639602786)
measured both archives before allowing the changed compiler to run.
Only the four copies of WixToolset.Core.WindowsInstaller.dll changed
in each layout. All native helpers, Burn stubs and notices matched the
original records. Earlier figures below apply to the unmodified generator.

| Input | SHA-256 for the modified generator |
| --- | --- |
| Full SDK, 193 files | `6eba8d43887792533dc4bd3963e4dd4ccfe8c79baab3ce305318ef8ddb81ffb3` |
| Reduced SDK, 179 files | `2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0` |
| CLI inventory, 34 files | `a4f739ab7144cf1c420dcf3d2c377ea992fedfb72f0abb6b535bd537c5bb6b94` |

The [second run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50640304195)
at `0e3c3fb4` reproduced both archives. Verify the SHA-256 of the
[full JSON archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50640304195/artifacts/17371284940)
(`7c105b5c3a456adc4def7232137bd26a40794c259b5bb5c926fd19151bb08ba3`)
and [fixture JSON archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50640304195/artifacts/17371509445)
(`38b5d7113d6f9f6fc06ab8c3674a7eaff17021e2d919f85a50bf2d6aa4cbfb88`).
Use the [layout comparison](#full-and-reduced-sdk-checks) at the current
observer revision with those two archives. Expect SHA-256
`02a87105857d9c020543fdbf85867b43b87cebff270ea1fcc56506be49d83d74`.
Use the corresponding historical checkout for earlier receipts.

The reduced compiler produced matching fixture pairs on Windows x64.
The x64 MSI digest was `83f52cab79792cf0070011c7e7b321328fffa24cb4a3e0975036743d1cbccc45`
and ARM64 was `41e3a638c762ffe1d71dc08e5c285e6be1cdaf2eb329550327fbd62028b86714`.
Native readback confirmed 106 distinct keys, zero descriptions and the
project comment. Both fixture cabinets, guard bytes, upgrade rules and
transaction order matched the original controls. All new product builds
require the binding report digest
`8978f65ed337ed0b9b7bef8a88fdc8aecd7ebd9e9f0430effab0329be2973268`.
The [regular database check](wix-readback.md) also compares the
remaining nine columns and the full summary value in each product.

The [regular 0.2.2518 builds](candidate-artifacts.md#wix-database-at-6860e960)
used this generator. Both product SDK records match the fixture
compiler and binding evidence. The two native links per architecture
matched and both independent companion reconstructions agreed. See the
[database and string comparison](wix-readback.md#account-for-the-retained-strings).
Use the [current transfer commands](candidate-6860e960.md#check-the-product-without-installing-it)
for this pair. Keep the historical SDK and product digests below with
their original checkouts.

## What the diagnostic builds

The [builder](../../tools/rust-qa/prototype/msi/wix_sdk_build.py) selects
files from the [upstream source](https://github.com/wixtoolset/wix/tree/b3f340393117094a75ea8ced77f2357e4aa095e7)
after checking the complete TAR. It follows the two host layouts in
[publish_t.proj](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/publish_t.proj).
It uses Roslyn, MSVC and the Windows SDK directly. This avoids executing
the upstream [bootstrap projects](wix-license-07e3a7ef.md#full-upstream-sdk-build-inputs).

| Output | Evidence |
| --- | --- |
| 26 managed compilation results | Four .NET Standard 2.0 assemblies including DTF and the Data reference for Core.Native, ten .NET 6 assemblies, twelve .NET Framework 4.7.2 assemblies including the three CLI architectures. Both host families include BuildTasks and compile the two BaseBuildTasks source files. |
| Three native helpers | [DUtil and wixnative](../../tools/rust-qa/prototype/msi/wix_native_probe.py) use 68 and six C++ units per architecture. The x86 PE32 check uses the 32-bit CLR directory offset. |
| Three Burn stubs | [Burn](../../tools/rust-qa/prototype/msi/wix_burn.py) uses 42 engine and three stub units, message resources, manifest and icon. The inspector checks the architecture, native GUI subsystem, empty `.wixburn` data and private version resources. |
| Private NuGet package | `Ifw.Private.WixSdk` version `6.0.2-ifw-test` uses type `MSBuildSdk`. The builder reads all payload members back, compares the complete name and SHA-256 map with the staging tree, then removes both copies. Only a JSON receipt can leave the build job. |

The SDK props use all five upstream version fields. Private changes include
version constants, assembly attributes, Burn resources, runtime metadata,
package identity, matching build target filename and diagnostic notes.
The original MS-RL, vendor agreement, vendor README and original nuspec
template remain under `upstream/` for comparison. The private manifest
does not represent the vendor package. It makes no blanket license claim.

The [six pinned support archives](../../tools/rust-qa/prototype/msi/wix_framework_probe.py)
supply reference and support assemblies. The remaining managed references
come from the two Microsoft SDKs and local Visual Studio. The Windows
Roslyn and .NET Framework support digests were checked separately against
the [Windows SDK ZIP](https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.401/dotnet-sdk-10.0.401-win-x64.zip).
These inputs differ from the upstream package graph. The source archive
also supplies three Microsoft `mergemod.dll` files and two validation
cubes to the full layout. The [Microsoft review](wix-microsoft.md)
explains their omission from the fixture variant.
The diagnostic preserves the [SimpleJson](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/api/wix/WixToolset.Data/Json/SimpleJson.cs)
Outercurve notice and MIT grant, .NET notices, individual NuGet metadata
and available package license texts. This inventory does not establish
redistribution rights. Keep all tools private.

## Managed assembly checks

The [PE metadata reader](../../tools/rust-qa/prototype/msi/wix_sdk_refs.cs)
uses `PEReader` without loading WiX. For each of five directories the
builder compares local assembly names, public key tokens and versions.
It fails on a missing dependency outside the framework or MSBuild, a token
mismatch or a request for a newer local assembly than the one present.
Framework and MSBuild names are checked against the target reference
inventories. Dynamic loads and native entry points need separate testing.

The initial support set lacked Pipelines and selected an Immutable
assembly older than the NuGet libraries requested. The revised set uses
the SDK's Pipelines, Immutable and Reflection.Metadata together. It adds
seven binding redirects per Framework CLI while preserving the original
runtime switches. System.ValueTuple comes from .NET Framework. The
[4.6.1 package](https://api.nuget.org/v3-flatcontainer/system.valuetuple/4.6.1/system.valuetuple.4.6.1.nupkg)
explicitly removes that redirect on Framework 4.7.1 and later in
`build/net471/System.ValueTuple.targets`. The package was inspected
separately and has no role in the build. The .NET 6 layout adds the
Windows SDK's Pkcs and ProtectedData assemblies for the NuGet libraries.

On Linux x64, direct compilation succeeded for all 26 managed outputs.
The static comparison covered 24 assemblies for .NET 6, two shared
Framework assemblies and 32 assemblies per Framework CLI. All 173 files
in the temporary managed-only package matched after `dotnet pack --no-build`.
This separate Linux run used the .NET 6.0.428 Linux references, Pkcs and
ProtectedData from the [Windows .NET 6 SDK ZIP](https://builds.dotnet.microsoft.com/dotnet/Sdk/6.0.428/dotnet-sdk-6.0.428-win-x64.zip)
and `lib/net472` from Microsoft.Build.Framework and
Microsoft.Build.Utilities.Core 17.3.2 in place of Visual Studio. It
excluded the native helpers and Burn stubs. The Windows run added
18 files, six helper locations and twelve Burn locations.

## Windows compilation record

The [first Windows build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50525137686)
at `5606584a` reached the end of all three native builds. It failed before
packaging because the Python loop variable for the six support archives
hid the package function. The [fix](https://github.com/VoltKraft/immich-folder-watch/commit/64a865c5)
separates those names and adds a regression test. The failed run
provides no SDK package evidence.

The [Windows x64 run at 64a865c5](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50525799355)
succeeded. The temporary package contained all 191 expected payload files.
The downloaded receipt confirmed 26 managed outputs, five assembly checks,
three matching pairs of native helpers and Burn stubs and the required
installer files for all three architectures. The SDK was never executed.

| Evidence | SHA-256 |
| --- | --- |
| Actions ZIP 17324902024 | `18f68874fb062ff4cb6f304a31c227ce3d6998a7893c7028598fe1316bd175c3` |
| sdk.json | `90bde8826232d2240f7e10164ae86b43d03fad1aed74f1100ef61699109ad43a` |
| Temporary package, reported before deletion | `c44eef5ee036ff810b11a02e0d8b75a03930a20ba9b390d03acbf1d51e130361` |

These hashes document one build. The package digest is unsuitable as a
replacement for the vendor pin without separate qualification.

## Full and reduced SDK checks

The [compile workflow](../../.github/workflows/rust-wix-sdk-source.yaml)
built both layouts on separate Windows x64 machines at each revision.
Each job compiled from the pinned source, packed twice, compared every
member and deleted the packages. Only `sdk.json` and `host.json` were
retained. [Host evidence and use rights](wix-host-rights.md) cover the
compiler and SDK versions. [Operator history](wix-operator-history.md)
covers earlier access to precompiled tools.

| Run | Layout | Actions ZIP SHA-256 | sdk.json SHA-256 |
| --- | --- | --- | --- |
| [`32715e72`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50533003639) | full | `e909db1c0246eae5d396b9dba809f1c70bd67b15333ca51c30ca4011aa3b480e` | `6c5206eea57d23e0d7fa5ecf8b31d904666f4779656099f8a54e9178f06005e8` |
| [`32715e72`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50533003639) | fixture | `7d75e848371952b62b9bb8980a13ecac5166bd6a2cb05e362c6ace6fad10edda` | `cd461e68c5ce118d8415948959c8e0d7b09e51530d15550e31b36bc3533433a7` |
| [`63e61fd1`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50533273273) | full | `3678e2a7c4970607b6d7f5c39a5b7e00bb28fc5a32f4fb6b1b76f56f95423173` | `2507c935fa8c7a9d349927141e85325c399b391f5f5c62204c239b3bddec5a2f` |
| [`63e61fd1`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50533273273) | fixture | `6ba83b43ce6a7487cbf7cc95fd08f0bbe83be9af4b349ba61ecb3264e7866ac4` | `f6d2716bd5108bbf5e3a735d340974b1542da205da01d412cb7e3f98edf6cd14` |

Both independent Windows builds matched on the following **normalized**
private package digests. The raw ZIP metadata can vary.

| Use | Payload entries | SHA-256 |
| --- | --- | --- |
| Compile only | 193 | `115611b8934461bf42fafa78528f916ca054441ba25a202a7d2bda6764b910d4` |
| Direct compiler and fixture qualification | 179 | `e34cf0f5c7b5d8f9e48558d4e7145a3faf42698dc822e4dc392685cc82448938` |

The [layout pins](../../tools/rust-qa/prototype/msi/wix_sdk_build.py)
were set **before** the full build. Start with the 179 names and hashes
at `13ff2f92`. Replace `tools/net6.0/wix.deps.json` with its full version
at `64a865c5` and add the 14 MergeMod and ICE entries from that build.
The canonical hashes of the sorted compact JSON maps are
`0870d05648f74d28ad3046b9b37838991ff943aed2217112523b78f61f877374`
for the reduced layout and
`8b6ca4d460dddc23021686a02f5e6579a2e29bbe12344a91a6dbbe9bf55669ed`
for the full layout. All entries matched. Both variants produced the
same 26 managed compilation results, five reference checks, three native
helpers and three Burn stubs. The .NET Standard Data assembly is a
compiler reference only. The other 25 managed outputs are present.

To repeat on Linux with Python 3.11+, authenticate both Actions ZIPs
from one row pair and extract each in a fresh directory. Set `full`
and `fixture` to those directories. At the repository root run

```bash
set -euo pipefail
m=tools/rust-qa/prototype/msi
python3 -IB -m unittest discover -s "$m" -p test_private_receipts.py
python3 -IB "$m/private_receipts.py" "$full/sdk.json" "$fixture/sdk.json" | sha256sum
```

Both comparisons returned SHA-256
`7cc2d81ecc1fcb540f590d24a688a470bc6968736a81ed1a74e5e2c41b13d0d1`.
Repeat the [Microsoft input check](wix-microsoft.md#repeat-the-offline-check)
with the pinned receipt hashes. No WiX executable is needed. The full
SDK remains compile-only. Its 14 additional assets were never executed
or staged in the product compiler directory.

## Product binding

The first product trial at [63e61fd1](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50533273268)
linked the experimental ARM64 package twice with SHA-256
`170235cf7f9d76b0c5c8c93e885821e7381aafb662d8863fe64371ab46c5804a`.
The original ARM64 payload and link ZIPs also passed an isolated
inventory run at that commit. Hosted inventory stopped on an unreviewed
inventory script digest. The [follow-up](https://github.com/VoltKraft/immich-folder-watch/commit/2f369c871b2b08ba44f860e656ce582a72183ddf)
registered the reviewed recipe without changing SPDX conclusions.

Both early Windows x64 trials stopped before linking. Native checkouts
of `kit-keysym.rs` and `kit_samples.py` used CRLF. Recreating those
bytes yielded exactly the two differing hashes in the worker receipt.
[0caf8165](https://github.com/VoltKraft/immich-folder-watch/commit/0caf81653c615fa148419f7e68d19b46aa8a39ba)
pins LF and checks the checkout policy of all worker input files before
both platform builds. The byte comparison remains mandatory.

Use the [paired product record](candidate-artifacts.md#source-built-installer-at-0caf8165)
and [offline procedure](candidate-0caf8165.md#check-the-product-without-installing-it)
for the current result. The host checks cover the actual edition and
target tool versions. [Operator eligibility](wix-host-rights.md) remains
a separate question.

## Repeat the compilation

For product `e2845a6c` use the [offline reduced SDK procedure](wix-sdk-offline-e2845a6c.md).
The commands below the source hash check and the fixture comparison
below describe the earlier unmodified generator. Use their historical
versions and receipts together. Current [generator pins](#private-database-generator)
differ.

Use a fresh disposable Windows x64 VM with Python 3.11 or newer,
PowerShell 7, both .NET SDKs 6.0.428 and 10.0.401 in the same x64
installation, Visual Studio with MSBuild and MSVC x64 host tools for
x86, x64 and ARM64, and the Windows SDK including MC and RC. The older SDK
provides .NET 6 references. Run only the compiler and package checks.
Allow the pinned source TAR, the six NuGet support downloads and byte
ranges from both official .NET SDK ZIPs. Since `a5412015` the full
compile-only layout also requires both versioned notice sets. Cloud
staging verified 48 source and notice files for the full layout and 34
for the fixture layout before compilation. These counts exclude compiler
outputs. The full 193-file build passed twice. Use the
[fixture procedure](#synthetic-msi-qualification) for direct binding.
The [private workflow](../../.github/workflows/rust-wix-sdk-source.yaml)
checks both variants separately on `rewrite/rust`.

```powershell
$ErrorActionPreference = 'Stop'
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE = '1'
$env:DOTNET_NOLOGO = '1'
$qa = 'tools/rust-qa/prototype/msi'
python -IB -m unittest discover -s $qa -p 'wix_*test.py'
if ($LASTEXITCODE) { throw 'WiX diagnostic controls failed' }
$finder = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$vs = & $finder -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vs) { throw 'Visual Studio missing' }
$dotnet = Split-Path (Get-Command dotnet.exe).Source
$tar = Join-Path $env:TEMP 'wix-b3f34039.tar.gz'
Invoke-WebRequest 'https://codeload.github.com/wixtoolset/wix/tar.gz/b3f340393117094a75ea8ced77f2357e4aa095e7' -OutFile $tar
if ((Get-FileHash $tar).Hash -ne '9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30') { throw 'Source mismatch' }
$receipt = Join-Path $env:TEMP 'ifw-sdk.json'
python -IB "$qa/wix_sdk_build.py" $tar $dotnet $vs > $receipt
if ($LASTEXITCODE) { throw 'SDK build failed' }
$r = Get-Content $receipt -Raw | ConvertFrom-Json -AsHashtable
if ($r.managed.assemblies.Count -ne 26 -or $r.native.Count -ne 3 -or
    $r.managed.bindings.Count -ne 5 -or $r.package.files.Count -ne 193 -or
    $r.package.sha256 -ne '115611b8934461bf42fafa78528f916ca054441ba25a202a7d2bda6764b910d4' -or
    $r.package.sha256 -ne $r.package.repeatedSha256 -or $r.package.id -ne 'Ifw.Private.WixSdk' -or $r.sdkExecuted -or
    $r.msiBuilt -or $r.signed) { throw 'Unexpected result' }
foreach ($arch in 'x86','x64','arm64') {
    if ($r.package.files["tools/net472/$arch/wixnative.exe"] -ne $r.native[$arch].helper.sha256 -or
        $r.package.files["tools/net6.0/$arch/burn.exe"] -ne $r.native[$arch].burnSha256) {
        throw "Unexpected native payload for $arch"
    }
}
```

## Installer inputs

The original vendor path in the [guarded candidate builder](../../tools/rust-qa/prototype/msi/candidate.py)
extracts only `tools/net472/<arch>/`. The two relevant host folders
contain `wix.exe`, `wix.exe.config`, the managed CLI libraries,
`wixnative.exe`, `mergemod.dll` and both validation cubes as specified by
[the native asset targets](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/Directory.Build.targets).
For AccessControl and CodePages, the selected `lib/net461` files match
their `runtimes/win/lib/net461` counterparts byte for byte. The current
template supplies its own process guard and event message DLL. It
requires neither the historical WiX Util extension nor any Burn bundle.

To verify those SDK inputs in the receipt without running a WiX binary,
continue in the same PowerShell session.

```powershell
foreach ($arch in 'x64','arm64') {
    $base = "tools/net472/$arch"
    foreach ($item in 'wix.exe','wix.exe.config','WixToolset.Core.WindowsInstaller.dll',
             'WixToolset.Core.Native.dll','mergemod.dll','cubes/darice.cub','cubes/mergemod.cub') {
        if ($r.package.files["$base/$item"] -notmatch '^[0-9a-f]{64}$') { throw "Missing $base/$item" }
    }
    if ($r.package.files["$base/wix.exe"] -ne $r.managed.assemblies["net472/$arch/wix.exe"].sha256) {
        throw "Different managed CLI for $arch"
    }
}
```

The [original pin](../../tools/rust-qa/prototype/msi/build.py) remains
for historical receipts. From `63e61fd1` the candidate workflow explicitly
selects `--private`. That mode requires the normalized reduced SDK and
the reviewed x64 CLI digest. It verifies the native guard before each
pair of links. The SDK digest and source compiler identity enter the
MSI package UUID. The product and upgrade families remain independent
of compiler selection. The [offline replay](../../tools/rust-qa/prototype/msi/offline-msi.md#offline-check-with-the-source-built-sdk)
uses an independently provided SDK and a fresh guard. Keep vendor
packages, full SDKs and private binder inputs separate.

## Synthetic MSI qualification

The fixture job in the [private workflow](../../.github/workflows/rust-wix-sdk-source.yaml)
uses `--bind-fixtures`. The [binder](../../tools/rust-qa/prototype/msi/wix_sdk_bind.py)
runs the independently built x64 CLI on Windows x64. No precompiled
WiX package is used. It reads the 34 files back from the private package
and verifies their hashes again after compilation. Since the second run it
requires the first run's compiler digest **before execution**. No
fixture run stages MergeMod or the ICE databases. No Burn stubs enter the CLI
directory. See [Microsoft inputs and operator checks](wix-microsoft.md)
before any use beyond the private exercise.

| Run | SDK payload | Actions ZIP SHA-256 |
| --- | --- | --- |
| [1b1ac79d](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50528629730) | 177 files, shared .NET notices | `fbf281c9d5d69f50c8e1439ba64a288741d6518b93c21ff24108fc765c94dbad` |
| [ff60a7f7](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50529315764) | 179 files, both versioned .NET notices | `9bd26f99461876718af18a72b66d87665f6c2d3125c07fe362429ce04569635e` |
| [a5412015](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50531250021) | 179 files, enforced template, notices and binding | `128a8b1a4c7e5d32d4eff096300cfc93c5da941105eef6250b8c189c0a195552` |
| [13ff2f92](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50531935779) | 179 files, two normalized packages | `cb3f3dc17ebaf8cdf97081e8a4f5ae8a6bc97c3c46dc6bb2f1ce431f71651f21` |

All four Windows builds produced identical managed, native and binding
records. The package changed when the two shared notices were replaced
with four version-specific texts. The [offline inspection](wix-microsoft.md)
checks the full binding record against SHA-256
`30ebca6211046c2e8319ac251d5b6fb6057ebb92ced48bd9e2e532ad2379baf3`
over sorted, compact JSON without a final newline. This catches two
identical but incorrect results as well as a failed repeat.

The 179 payload entries at `ff60a7f7` and `a5412015` were identical.
The temporary NuGet archives had different hashes,
`5f9126d36eb2e9eb8fce2a0277116433a25b67aa7e85be3182c5c050823dd160`
and `b93b2da942284a778d25d612c97633f164c1ac04bd08a74e9155ceda8250fad9`.
Neither archive was retained. A separate .NET 10.0.401 Linux control
with three inert members reproduced ZIP timestamp drift even after
fixing input times. Four generated metadata entries differed in time.
Their contents were identical. This isolates a source of variation
without assuming it was the only one on Windows.

From `13ff2f92` two NuGet pack invocations use separate output directories
with one compiled layout. Each raw package is checked before rewriting
the unsigned private ZIP in sorted order with stored entries, fixed
permissions and a fixed timestamp. All members, including the four
NuGet metadata files, are compared individually with the raw package.
A change to the content or final archive fails the build. Four Linux
controls with varying input times gave one stable archive digest.
Only the normalized package supplies the binder. This check is separate
from rebuilding the compiler and is never applied to a vendor package.

On Windows at `13ff2f92` the two raw digests differed. Both normalized
packages had SHA-256
`e34cf0f5c7b5d8f9e48558d4e7145a3faf42698dc822e4dc392685cc82448938`.
All 179 payload hashes and the entire binding record matched the
previous build at `a5412015`. The [independent rebuilds](#full-and-reduced-sdk-checks)
confirmed that digest.

Each build uses the unchanged guarded WXS generator and **inert text**
for the twelve installed files and the guard. Synthetic product IDs,
a package code derived from the exact inputs, version `0.2.1234`,
fixed timestamps and a separate directory for each attempt keep the
test repeatable. A read-only Windows Installer database check verifies
the creator `WiX Dev Build (6.0.2.0)`, platform and package identities,
three upgrade rules, launch conditions, action registration, UI and
execution order, guard stream, cabinet and all twelve decompressed files.
Only the JSON receipt is retained.

For a local repeat use the licensed disposable x64 environment and
PowerShell setup from [the compilation procedure](#repeat-the-compilation)
**through the source hash check**. Use PowerShell 7.4 or newer for native
output redirection. Also allow byte ranges from the two
`builds.dotnet.microsoft.com` Windows SDK ZIPs. Start on a fresh VM
without production profiles, media or credentials.

```powershell
$receipt = Join-Path $env:TEMP 'ifw-bind.json'
python -IB "$qa/wix_sdk_build.py" $tar $dotnet $vs --bind-fixtures > $receipt
if ($LASTEXITCODE) { throw 'Private MSI qualification failed' }
$r = Get-Content $receipt -Raw | ConvertFrom-Json -AsHashtable
$b = $r.binding
if ($r.package.sha256 -ne 'e34cf0f5c7b5d8f9e48558d4e7145a3faf42698dc822e4dc392685cc82448938' -or
    $r.package.sha256 -ne $r.package.repeatedSha256 -or
    $r.package.rawPackSha256.Count -ne 2) { throw 'Private SDK repeat failed' }
if (!$r.sdkExecuted -or !$r.msiBuilt -or $r.signed -or !$b.synthetic -or $b.installed -or
    $r.package.files.Count -ne 179 -or $b.compilerFiles -ne 34 -or
    $b.compilerSha256 -ne 'bd135c4886493bde562374afea559c5d19fbe5fd5d7dcfccb1d9622926bfa903') {
    throw 'Unexpected tools or execution'
}
$expected = @{
    x64 = '0c3ad6f955364bfaf4f69b76b0a8577c13d2205ab69fe27674c38c7f367fc740'
    arm64 = '4c65cb1b42f63ed53e10db1d8b452eae1bd95aab5655258c0c82cbf6fd59a01e'
}
foreach ($arch in $expected.Keys) {
    $target = $b.targets[$arch]
    if ($target.sha256 -ne $expected[$arch] -or $target.repeatedSha256 -ne $target.sha256 -or
        $target.tables.files -ne 12 -or $target.tables.upgrades -ne 3) { throw "Review $arch" }
}
```

**Not run** by the fixture checks are MSBuild task loading, Burn execution,
ICE validation, binding a production payload, signing, installation,
repair, upgrade, process refusal and removal. Do not install fixtures.
The [product build](../../tools/rust-qa/prototype/msi/README.md#compile-a-current-x64-and-experimental-arm64-pair)
runs separately. Use the [local Windows x64 tests](candidate-checks.md#repeat-the-private-msi-upgrade)
for a verified product pair. ARM64 remains experimental with package
builds only.
