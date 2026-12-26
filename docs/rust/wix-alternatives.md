# WiX options for a future Windows build

**Keep the private 6.0.2 receipts and operator review separate.** A
different tool cannot settle the terms of past downloads. The
[project brief](../project.md#windows-tooling-for-the-first-rust-release)
now selects the [Rust packaging route](windows-tooling-review.md) before
the first Rust publication. The older WiX options below are historical.
One option was an [independent 6.0.2 build](wix-license-07e3a7ef.md#independent-compilation-for-future-builds)
if an operator could not document a basis for using the vendor binary.
That route still needs a native build and a maintenance plan. No SDK,
workflow, package or release decision changed in this comparison.

## A different threshold in 7.0.1

The [7.0.1 NuGet metadata](https://api.nuget.org/v3-flatcontainer/wixtoolset.sdk/7.0.1/wixtoolset.sdk.nuspec)
names the [binary agreement](https://github.com/wixtoolset/wix/blob/642f1a0f7c857ffa4fc9fa3f9d1433aab895dd29/OSMFEULA.txt#L12-L24)
at the declared source revision. Section 1 applies the fee when both
conditions hold. The user uses WiX in revenue-generating activities
and has annual gross revenue of at least US$10,000. It explicitly
exempts users below that threshold and users paying separate support
or maintenance fees to the maintainers. Check the actual operator's
annual gross revenue and activity, including hosted builds. Keep
the decision private. **The [6.0.2 agreement](wix-license-07e3a7ef.md#resolving-the-operator-question)
does not contain that threshold.** No financial facts were assumed.

Section 4 allows independent compilation under the source terms.
The [CLI](https://github.com/wixtoolset/wix/blob/642f1a0f7c857ffa4fc9fa3f9d1433aab895dd29/src/wix/WixToolset.Core/CommandLine/CommandLine.cs#L274-L279)
nevertheless checks consent on build commands. A private managed source
build identified itself as `7.0.1-ifw-test+642f1a0f` and refused
the test build with `WIX7015`. No acceptance flag, saved consent or
vendor 7.x executable was used. Resolve the meaning of that prompt
for a self-build before selecting 7.x. For vendor use establish the
operator's basis before access, then verify the exact package agreement.
The [publish recipe](https://github.com/wixtoolset/wix/blob/642f1a0f7c857ffa4fc9fa3f9d1433aab895dd29/src/wix/publish_t.proj#L8-L24)
retains both net472 paths. The other tool set targets net8.0.

## Why avoid a downgrade

The signed [5.0.2 SDK](https://api.nuget.org/v3-flatcontainer/wixtoolset.sdk/5.0.2/wixtoolset.sdk.5.0.2.nupkg)
and its [source manifest](https://github.com/wixtoolset/wix/blob/aa65968c419420d32e3e1b647aea0082f5ca5b78/src/wix/WixToolset.Sdk/WixToolset.Sdk.nuspec)
declare MS-RL and set `requireLicenseAcceptance` to false. The SDK
has no OSMFEULA.txt. [MS-RL §§2–3](https://github.com/wixtoolset/wix/blob/aa65968c419420d32e3e1b647aea0082f5ca5b78/LICENSE.TXT)
grant royalty-free rights and require matching source, terms and
notices when distributing files containing WiX code. Both net472
directories also contain Microsoft merge and validation inputs matching
the source archive. Their redistribution needs separate review.
[Community support ended on February 6, 2026](https://www.firegiant.com/services/wix-extended-support/).
Retain 5.0.2 as a private compatibility comparison only.

On Linux the managed SDK 5.0.2 CLI and self-built 6.0.2 CLI compiled
the architecture sample and expanded both authenticated guarded
templates identically. Each original template then produced eleven
WIX0027 and two WIX0389 path errors on both CLIs. A separate disposable
fixture replaced eleven payload separators with slashes and both
directory names with `.`. **Never install this fixture.** It only
tests intermediate compilation. Each architecture produced 109 symbols
in nine sections, including twelve files and the process guard.
All matched after excluding the generated library ID and separately
checking the expected package layout change. [5.0.2](https://github.com/wixtoolset/wix/blob/aa65968c419420d32e3e1b647aea0082f5ca5b78/src/api/wix/WixToolset.Data/Symbols/WixPackageSymbol.cs)
sets the per-machine attribute bit. [6.0.2](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/api/wix/WixToolset.Data/Symbols/WixPackageSymbol.cs)
records scope and major upgrade separately. The comparison did not
test binding, cabinet generation or Windows Installer behavior.

## Repeat the private probes

Use the [Linux prerequisites](wix-license-07e3a7ef.md#managed-source-build-on-linux)
and the same synthetic-only environment. Set `sdk5` to the original
5.0.2 NUPKG above, `sources` to the 6.0.2 TAR and `source5` and
`source7` to the [5.0.2](https://codeload.github.com/wixtoolset/wix/tar.gz/aa65968c419420d32e3e1b647aea0082f5ca5b78)
and [7.0.1](https://codeload.github.com/wixtoolset/wix/tar.gz/642f1a0f7c857ffa4fc9fa3f9d1433aab895dd29)
TAR files. The [probe](../../tools/rust-qa/prototype/msi/wix_alternative.py)
checks archive digests before staging. The 7.0.1 test only needs
that source archive and the local .NET SDK.

```bash
set -euo pipefail
umask 077
area=artifacts/rust/prototype/07e3a7efc245916cccf2236985b6cb91d56fd93c/cloud-1219
qa=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$qa" -p 'wix_alternative_test.py'
python3.13 -IB "$qa/wix_alternative.py" seven "$source7" "$DOTNET_ROOT" | sha256sum
NUGET_CERT_REVOCATION_MODE=offline "$DOTNET_ROOT/dotnet" nuget verify --all \
  --certificate-fingerprint 0DB368BC1A5A9E19CC9E036B490B7C4A4D3DFB941C0781B4F22F218BE0B54986 "$sdk5"
python3.13 -IB "$qa/wix_alternative.py" compare "$sdk5" "$source5" "$sources" \
  "$area/archives" "$DOTNET_ROOT" | sha256sum
```

All five regression tests passed. NuGet verification passed with the
author fingerprint and offline revocation mode. No online revocation
status was established. The comparison reproduced SHA-256
`96e5f1650d7e238c7a2b3c4910aa3d1e8acbb1c04842548e6d9298d9652d1ac4`.
The separate 7.0.1 probe compiled 713 C# files with 18 warnings and
confirmed refusal for both target arguments on Linux x64. Its report
SHA-256 was
`085accbd4efeacc458954b4b5218ff3c1b9bcb5b3343b4a55d68c5d5c6f0b5d9`.

## Pending native checks

In a disposable x64 Windows VM follow the [native SDK build steps](wix-license-07e3a7ef.md#independent-compilation-for-future-builds).
For any authorized replacement SDK, set `$sdk` to the reviewed
extracted SDK directory and `$trial` to a fresh directory containing
`x64` and `arm64` subdirectories. In each directory stage its authenticated
original `build.json`. The [generator](../../tools/rust-qa/prototype/msi/candidate.py)
creates `complete-successor.wxs`. Use the architecture's
native Windows build host with .NET Framework 4.7.2 or later.
From the review checkout use PowerShell with Python 3.11 or later.
Set `$arch` to `x64` or `arm64` and use full paths. Require fresh
directories. Generate only the test input here. The old authenticated
receipt identifies the template, never a new MSI.

```powershell
$ErrorActionPreference = 'Stop'
$dir = Join-Path $trial $arch
py -3 -IB -c "import sys,pathlib; sys.path.insert(0,'tools/rust-qa/prototype/msi'); import candidate; candidate.source(pathlib.Path(sys.argv[1]),sys.argv[2],guarded=True)" $dir $arch
if ($LASTEXITCODE -ne 0) { throw 'Template generation failed' }
Set-Location $dir
$r = Get-Content -Raw build.json | ConvertFrom-Json
if ($r.architecture -ne $arch -or (Get-FileHash complete-successor.wxs).Hash -ne $r.templateSha256) {
    throw 'Wrong guarded template'
}
& (Join-Path $sdk "tools\net472\$arch\wix.exe") build -arch $arch -pdbtype none `
    -d ProcessGuard=process-guard.dll -d EventMessages=ImmichFolderWatchMessages.dll `
    -d Payload=files -d "Version=$($r.version)" -d "ProductCode=$($r.productCode)" `
    -o bin\check.wixlib complete-successor.wxs
if ($LASTEXITCODE -ne 0) { throw 'Review compiler diagnostics' }
Get-FileHash bin\check.wixlib
```

Expect a library without Linux path errors. Stop if consent is unresolved.
Qualifying a replacement still requires separate receipt pins, repeated
MSI builds and [inventory checks](../../tools/rust-qa/prototype/msi/inventory.md)
for both architectures and native x64 acceptance. ARM64 remains experimental
and build-only. None of those Windows checks ran here.
