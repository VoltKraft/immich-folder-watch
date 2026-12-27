# Private .NET 10 WiX trial for e2845a6c

**A separate WiX 6.0.2 compiler built without a NuGet feed, packages,
Windows SDK libraries or a vendor WiX binary.** It compiled both
unaltered project templates to intermediate libraries on Linux with
inert inputs and a Linux path adaptation. No MSI was bound or installed.
The original 179-file SDK, 34-file product compiler, diagnostic 193-file
SDK and both product MSIs remain unchanged.

## Inputs and obligations

The [recipe](../../tools/rust-qa/prototype/msi/wix_net10.py) removes
the unused extension cache project and its two registrations in
[Program.cs](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/wix/Program.cs).
Extension management is unavailable. All ten remaining assemblies
target .NET 10 directly. Roslyn reads 167 reference DLLs from the SDK.
The metadata check requires the measured assembly identities and
references. The 12-file layout contains ten managed WiX DLLs, a runtime
configuration and the [alternative native helper](wix-mingw-e2845a6c.md).
It needs a separately provisioned x64 .NET 10.0.12 runtime.
The previous [23 packages](wix-nuget-e2845a6c.md#service-and-package-terms)
are absent. Earlier acquisitions and rights remain separate.

- **WiX.** Keep the upstream selection, license, notices and source
  for the actual adapted files. The managed ZIP contains 703 selected
  C# inputs including changes to `Program.cs` and the database generator,
  two generated C# files, MS-RL, the upstream binary agreement for
  reference and the SimpleJson notice. The Linux diagnostic adds two
  edited C# copies under `linux-diagnostic/`. Keep the unmodified
  versions, recipe, build information and all [native sources and
  credits](wix-mingw-e2845a6c.md#native-contributions-and-rights) as well.
  Apply the [WiX source and project source obligations](wix-operator-e2845a6c.md#two-different-source-obligations)
  separately. An independently compiled tool does not settle past vendor use.
- **Microsoft.** The authenticated [Linux SDK](https://github.com/dotnet/core/blob/339df96078b227ee6ffb0d296fd9da173cc5a5ee/release-notes/10.0/releases.json#L279-L284)
  contains the MIT license and third-party notices with SHA-256
  `cfc21f5e8bd655ae997eec916138b707b1d290b83272c02a95c9f821b8c87310` and
  `2dc8f8c5a39401e928b5784ab564eb8b3ceb99ead3df8f260e0cab7e0bbecc7a`.
  Keep both and the [platform information](https://github.com/dotnet/core/blob/339df96078b227ee6ffb0d296fd9da173cc5a5ee/license-information.md#L20-L40).
  Use the reduced extraction only for this local test. Keep SDK,
  reference files and runtime out of any proposed tool transfer.
  Check the recipient's [Windows SDK and runtime terms](wix-microsoft.md#windows-net-and-nuget)
  before provisioning. No general Microsoft redistribution right follows.
- **Source delivery.** Supply the exact build and installation inputs
  for the corresponding work through an authorized route. The recipe
  belongs with this alternative only. This test neither supplies earlier
  recipients with the original sources nor settles the [past access
  windows](source-duties-e2845a6c.md#who-could-obtain-a-copy).

A [runtime source check](wix-runtime-e2845a6c.md) reproduced all
30 non-WiX objects in the alternative helper twice. For the 703
compiled C# paths, 699 carry the same MS-RL header. SimpleJson carries
the Outercurve credit and a separate MIT notice. Three lack individual
headers under `src/` in the original tree.

- `api/wix/WixToolset.Data/IntermediateLevels.cs`
- `api/wix/WixToolset.Data/WindowsInstaller/IntermediateLevels.cs`
- `wix/WixToolset.Core.WindowsInstaller/Decompile/Names.cs`

The [project MS-RL text](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/LICENSE.TXT)
was the only ancestor license found for these paths. Use this as
project-level evidence for the three files and preserve the originals.
No individual copyright has been inferred.

The Linux-only path check now takes its two diagnostic lines from
the verified [original validator](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core/ExtensibilityServices/BundleValidator.cs#L170-L171)
during the private build. Preserve the complete license with covered
sources. Review the [earlier recipe](wix-operator-e2845a6c.md#source-copies-in-build-instructions)
separately. With 42 project files, the earlier CLI selection, native
helper and installed Linux SDK, both disconnected Python runs reproduced
the managed ZIP and report hashes below.

## Anonymous rehearsal

On December 21, 2026, a separate agent in the same Cloud retrieved
the [a37a165f instructions](https://github.com/VoltKraft/immich-folder-watch/blob/a37a165f2d8576b2e7eff5d9d5733efa1ed4ffd5/docs/rust/wix-net10-e2845a6c.md),
both source lists and all 41 files plus four original inputs through
the normal proxy without authentication. The disconnected trial used
a fresh home and no producer cache. Both earlier selections, the helper,
the managed ZIP, all 2,604 checksum rows and the 12-file compiler
inventory verified. It did not cover the later runtime check, actual
product builds or access from outside this Cloud.

A second anonymous check at `a0f72018` retrieved 49 project files
including the 38 listed files, their manifest, four .NET 10 additions
and six DTF additions. All 503,664 bytes matched Git. With those copies,
a previously fetched public CLI source set, the verified helper and
local SDK inputs, Python 3.13 reproduced the two hashes below and the
[managed DTF report](wix-dtf-trial.md#disconnected-linux-comparison).
The DTF check used operator-prepared originals. The later direct Git
check used the updated reader. Neither run involved an outside recipient.

## Repeat from original inputs

Use a private Linux x64 workspace with at least 3 GiB free, Python 3.13,
Bash and GNU tools. Use the [upstream preparation](wix-upstream-e2845a6c.md#prepare-on-linux-x64)
including LLVM-MinGW. Obtain the [official Linux tarball](https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.401/dotnet-sdk-10.0.401-linux-x64.tar.gz)
as `$area/dotnet.tar.gz`. Use the LF review checkout at
`a0f72018629f01a3ab9e16b16ce88c2e10cc02bf` throughout. Add four
files to the 38 already checked. The first preparation ends in
`$area`. Return to the review checkout before this block, keeping
`$area` set. Do this before disconnecting.

```bash
set -euo pipefail
m=tools/rust-qa/prototype/msi
(cd "$m" && sha256sum --strict -c -) <<'SUMS'
4debdbc7cc6825e89cd502dce01fce026b081102dd42c3fe8dd8282068c0c008  wix_net10.py
dfdf2048787635215a6baf3b9d461dee89a2904d246787258a44f072a98d4786  WiX-6.0.2-LICENSE.txt
f0f8c0742f5bfa41c5f0ed593a5006e945f7bdfa6bc4b3ff67d8bc0e897ed229  Prototype.wxs
f85f13fd4c46430cb9adcb869a561bc79c077737827ba3fc0704f03adb5f683f  NativeEventLog.wxs
SUMS
cp "$m"/{wix_net10.py,Prototype.wxs,NativeEventLog.wxs,WiX-6.0.2-LICENSE.txt} "$area/project/$m/"
cd "$area"
```

Run [both offline steps](wix-upstream-e2845a6c.md#run-disconnected)
including the helper. Keep the same working directory and shell.
The following extraction deliberately omits the package tools.

```bash
echo "51c8b999af9e8dd9998c9edc5944e19a90788862068acd38694e098889054ce8c23d4f0c5cccfa16bf187d044562359e5ee69a9f8ad0bbe913ba90311fbce25b  dotnet.tar.gz" | sha512sum --strict -c -
mkdir dotnet
tar -xzf dotnet.tar.gz -C dotnet \
  ./dotnet ./LICENSE.txt ./ThirdPartyNotices.txt ./host/fxr/10.0.12/ \
  ./shared/Microsoft.NETCore.App/10.0.12/ ./sdk/10.0.401/Roslyn/bincore/ \
  ./packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0/
test -z "$(find dotnet \( -iname '*.nupkg' -o -iname 'NuGet*.dll' -o -name net472 \) -print -quit)"
find dotnet -type f | wc -l
export DOTNET_ROOT="$PWD/dotnet" DOTNET_CLI_HOME="$HOME" DOTNET_CLI_TELEMETRY_OPTOUT=1
export DOTNET_NOLOGO=1 DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1 DOTNET_PROCESSOR_COUNT=2
python3.13 -IB "$m/wix_net10.py" both/cli.zip native/wixnative.exe dotnet --private-sources managed.zip > net10.json
sha256sum --strict -c - <<'SUMS'
2676e68db707a6f58f5aed69ffcf0bf1d6633ce3a6a75725c78d5d969b555dcc  managed.zip
1011f821416a723684bc2b5f1c8b2b75a96bad0aad5995a61cf69670ae520b24  net10.json
SUMS
python3.13 -IB - <<'PY'
from zipfile import ZipFile
from hashlib import sha256
with ZipFile('managed.zip') as archive:
    rows = archive.read('SHA256SUMS').decode().splitlines()
    assert len(rows) == 710 and len(archive.namelist()) == 711
    for row in rows:
        digest, name = row.split('  ', 1)
        assert sha256(archive.read(name)).hexdigest() == digest
print('710 source entries verified')
PY
```

Expect 521 extracted SDK files. Both this layout and a clean full SDK
extraction gave the same results. The CLI SHA-256 over the canonical
file inventory was `09d8109002777f84fab9513f92bfa3edbe5e72495b0f4a10f169a32f4ad64fb5`.
Roslyn reported CS0108 once and SYSLIB0012, 0051, 0021 and 0057 four,
one, four and two times respectively. Retain the [native warnings](wix-mingw-e2845a6c.md#what-was-compiled)
and account for WiX's unsupported Linux host warning.

The control produced two WIX0389 and eleven WIX0027 errors per target.
The Linux test alone recompiles `WixToolset.Core.dll` with two changes.
It handles backslashes when extracting a filename and checks the two
single-component directory names under a synthetic POSIX root.
It rejects parent traversal, nested names with either separator and
a drive prefix. The file inventory in `cliFiles` describes the initial
compiler. `diagnosticCoreSha256` identifies the sole replacement.
Each template produced 109 symbols twice, including 12 File entries,
three Upgrade entries, two CustomAction entries, the process guard
and its sequencing. The normalized hashes remove only the random
library ID and verified source paths. They cover the remaining fields
and line numbers. The Linux trial never invokes the Windows helper.

For a second Linux trial, [rebuild from these texts and change the
compiler](wix-edit-e2845a6c.md) without the original helper or ZIPs.
The VM controls below still use the original verified inputs.

## Windows x64 still required

**Not run.** Use the owner's disposable, disconnected and licensed
Windows Server 2025 x64 VM with Python 3.13 x64, PowerShell 7.4+,
a short private ASCII temp path, a clean observer checkout and the
authorized [Windows x64 SDK 10.0.401](https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.401/dotnet-sdk-10.0.401-win-x64.zip)
with .NET 10.0.12. Verify the SDK archive against SHA-512
`24b670ad3d923bfcf47df6c3b034152398b42f6dbc388e10d783aee1cfb5e5817d399fc0ae2a12cfa822a55e61d34830ccb15c50ef6efee437ab874bb7c79430`.
The static ZIP comparison found all 167 Windows reference files
byte-identical to Linux. The platform compilers differ and have separate
pins. Use absolute paths for `$sdkZip` (the original Windows archive),
`$dotnet` (its verified extracted root), `$zip`
(`both/cli.zip`), `$helper` (`native/wixnative.exe`) and `$out`
(a new directory). Use only the operator's own verified inputs.
No Visual Studio, separate Windows development kit or NuGet restore
is requested by this experiment. Keep the machine offline.

```powershell
$ErrorActionPreference = 'Stop'
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE = '1'
$env:DOTNET_NOLOGO = '1'
$m = 'tools/rust-qa/prototype/msi'
if ((Get-FileHash -LiteralPath $sdkZip -Algorithm SHA512).Hash -ne
    '24b670ad3d923bfcf47df6c3b034152398b42f6dbc388e10d783aee1cfb5e5817d399fc0ae2a12cfa822a55e61d34830ccb15c50ef6efee437ab874bb7c79430') {
    throw 'Wrong Windows SDK archive'
}
$env:DOTNET_ROOT = $dotnet
New-Item -ItemType Directory -Path $out | Out-Null
$env:DOTNET_CLI_HOME = $out
py -3.13 -IB -m unittest discover -s $m -p test_wix_net10.py
if ($LASTEXITCODE) { throw 'Observer tests failed' }
foreach ($step in 'library','binding') {
    $options = @()
    if ($step -eq 'binding') { $options += '--bind-fixtures' }
    $json = py -3.13 -IB "$m/wix_net10.py" $zip $helper $dotnet --private-sources "$out/$step.zip" @options
    if ($LASTEXITCODE) { throw "Compiler trial failed at $step" }
    if ((Get-FileHash -LiteralPath "$out/$step.zip" -Algorithm SHA256).Hash -ne
        'edb59e4eb15cdba1d486a10f0d4caf31302e5c3fad02659352e2b35846dcca3d') {
        throw 'Changed Windows source ZIP'
    }
    $r = $json | ConvertFrom-Json -AsHashtable
    if ($r.compilerSha256 -ne '09d8109002777f84fab9513f92bfa3edbe5e72495b0f4a10f169a32f4ad64fb5' -or
        $r.cliFiles.Count -ne 12 -or $r.diagnosticCoreSha256 -or $r.texts -ne 708 -or
        $r.installed -or $r.distributionApproved -or $r.msiBound -ne ($step -eq 'binding')) {
        throw 'Unexpected compiler, sources or execution'
    }
    foreach ($arch in 'x64','arm64') {
        $a = $r.targets[$arch]
        if (!$a.sha256 -or $a.sha256 -ne $a.repeatedSha256) { throw "Repeat failed for $arch" }
    }
    $json | Set-Content -Encoding utf8 "$out/$step.json"
}
```

Stop on any difference. The Windows build omits both Linux path changes.
Require matching library symbols first, then two identical synthetic
bindings per target with database, guard and cabinet checks. Never
install these fixtures. Repeat the [four native command checks](wix-mingw-e2845a6c.md#compare-the-four-native-commands)
and inspect actual module loading before considering a switch.
Any adoption requires new product build evidence and [native x64
acceptance](candidate-e2845a6c.md). ARM64 remains experimental.
