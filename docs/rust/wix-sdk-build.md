# Independent WiX 6.0.2 SDK compilation

This private experiment tests whether a future build can avoid the
vendor WiX binaries. It leaves the [existing operator question](wix-license-07e3a7ef.md#resolving-the-operator-question)
open for every earlier access. [Sections 3 and 4](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt#L32-L49)
describe the independent compilation route under the
[source license](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/LICENSE.TXT).
No agreement was accepted, no vendor WiX package was requested and no
candidate, installer or offline kit changed.

The [synthetic MSI qualification](#synthetic-msi-qualification) extends
the earlier compile-only diagnostic described below.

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

## Repeat the compilation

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
outputs. The new full 193-file build is **not run**. Use the
[fixture procedure](#synthetic-msi-qualification) for direct binding.
The [private workflow](../../.github/workflows/rust-wix-sdk-source.yaml)
now uses the reduced fixture variant on `rewrite/rust`.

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
    $r.package.id -ne 'Ifw.Private.WixSdk' -or $r.sdkExecuted -or
    $r.msiBuilt -or $r.signed) { throw 'Unexpected result' }
foreach ($arch in 'x86','x64','arm64') {
    if ($r.package.files["tools/net472/$arch/wixnative.exe"] -ne $r.native[$arch].helper.sha256 -or
        $r.package.files["tools/net6.0/$arch/burn.exe"] -ne $r.native[$arch].burnSha256) {
        throw "Unexpected native payload for $arch"
    }
}
```

## Installer inputs

The [guarded candidate builder](../../tools/rust-qa/prototype/msi/candidate.py)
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

[The currently pinned digest](../../tools/rust-qa/prototype/msi/build.py)
deliberately rejects a private SDK. A future transition would need a
separate reviewed identity in the compiler, inventory and offline paths.
The SDK digest participates in the package UUID. A self-built SDK cannot
be substituted while retaining the historical receipts.

## Synthetic MSI qualification

The [private workflow](../../.github/workflows/rust-wix-sdk-source.yaml)
now uses `--bind-fixtures`. The [binder](../../tools/rust-qa/prototype/msi/wix_sdk_bind.py)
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
previous build at `a5412015`. A separate Windows rebuild of the
normalized archive has **not run**.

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

**Not run** on the private SDK are MSBuild task loading, Burn execution,
ICE validation, binding a production payload, signing, installation,
repair, upgrade, process refusal and removal. Do not install fixtures.
The [candidate path](#installer-inputs) still expects the original vendor
digest. Before switching it, review the [remaining obligations](wix-microsoft.md),
bind the real package twice with a separate approved identity, inspect
the actual payload and repeat the [local Windows x64 tests](candidate-checks.md#repeat-the-private-msi-upgrade).
Never mix the new binder with a historical package receipt. ARM64 remains
experimental with package builds only.
