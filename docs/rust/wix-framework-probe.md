# WiX 6.0.2 Framework source build

**The two managed Windows command-line programs compiled.** The
[private probe](../../tools/rust-qa/prototype/msi/wix_framework_probe.py)
targeted .NET Framework 4.7.2 on Linux x64 and checked PE32+ machine
types, CLR headers, target framework markers and the original embedded
manifest. It used the authenticated [6.0.2 source](wix-license-07e3a7ef.md#offline-sdk-and-source-check)
and no vendor WiX binaries. Section 4 of the [6.0.2 terms](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt#L38-L49)
allows independent compilation under the source license. No agreement
was accepted. [Earlier operator obligations](wix-license-07e3a7ef.md#resolving-the-operator-question)
remain unresolved.

| Program | Observed SHA-256 | Executed |
| --- | --- | --- |
| x64/wix.exe | `723e722730418028a07319f8bd2f25a3678a22e0f5cb81e55faa6f5f204b3ac7` | Mono on Linux x64 |
| arm64/wix.exe | `97850d71b41281f0f32b7cff57b949078adcea9fec20c287e6326ad40b3fdb47` | No |

The x64 process reported `6.0.2-ifw-test+b3f34039` and warned
that only Windows is supported. Both target arguments compiled the
architecture property and produced the exact [original XML expansions](wix-license-07e3a7ef.md#managed-source-build-on-linux).
On the two unmodified guarded templates, each compile failed with
eleven WIX0027 filename errors and two WIX0389 directory errors.
Mono path mapping (`MONO_IOMAP=all`) resolved the filename errors
but left both [drive-root checks](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core/ExtensibilityServices/BundleValidator.cs#L153-L173).

A separate temporary fixture substituted `.` for the two directory
names. All eleven payload backslashes remained in the input. The
compiler produced nine intermediate sections and 109 symbols per target.
These matched the [previous 6.0.2 fixture](wix-alternatives.md#why-avoid-a-downgrade)
after normalizing the absolute source name, those eleven separators
and the [Product alias for Package](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/api/wix/WixToolset.Data/SectionType.cs#L25-L29).
Never install the modified fixture. The probe deletes its working
directory and produces only a JSON report.

## What was compiled

- Roslyn compiled 710 original C# files. The [CLI](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/wix/wix.csproj)
  and eight libraries target net472. Core.Native, DTF Resources and
  an additional copy of Data target netstandard2.0. The CLI has the
  original app.config and [manifest](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/wix/wix.exe.manifest).
  The manifest says x86 even in these two PE32+ images. Verify actual
  startup under Windows. A separate observer checks preprocessing.
- The probe bypasses MSBuild and SomeVer. It uses a test version,
  generated target attributes and 16 pinned support libraries in the
  local .NET SDK, including newer NuGet assemblies than the [upstream
  6.12.1 inputs](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/internal/SetBuildNumber/Directory.Packages.props.pp#L76-L80).
  Roslyn reported CS1701 for System.IO.Compression 4.0 versus 4.2
  and CS1702 for System.Collections.Immutable 6.0.0.0 versus 6.0.0.1.
  The trial did not generate or verify binding redirects.
- The six pinned NuGet inputs are two reference packs and four System
  libraries. The [Framework metadata](https://api.nuget.org/v3-flatcontainer/microsoft.netframework.referenceassemblies.net472/1.0.3/microsoft.netframework.referenceassemblies.net472.nuspec)
  links to Microsoft's MIT text. NETStandard.Library includes an MIT
  text and the four System packages declare MIT. Review any proposed
  redistribution of these tools, Microsoft inputs and dependencies
  separately. Nothing from this trial was added to the product or kits.

## Repeat on Debian 13 x64

Use Bash, Python 3.13, the [original private archives and compiler](wix-license-07e3a7ef.md#managed-source-build-on-linux),
the same `sources` and `DOTNET_ROOT` variables and a disposable account.
Use a trusted Debian 13 Mono 6.12.0.199+dfsg-6 installation with
`mono-devel` and `mono-runtime-sgen`, including the 4.5 facades.
Set `mono_root` to `/` for that installed environment or to the
private extraction root containing `usr/bin/mono-sgen`. The Cloud
test extracted the required assemblies and runtime from signed Debian
13.8 package indexes without installing them. The program checks the
runtime binary digest. Verify system libraries through Debian separately.

In a fresh private directory set `downloads` to the folder containing
the six matching NUPKG files. The following optional acquisition uses
only Microsoft and .NET packages. Skip the download loop on a prepared
offline machine. Keep the .NET home private.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/msi
area=artifacts/rust/prototype/07e3a7efc245916cccf2236985b6cb91d56fd93c/cloud-1219
export DOTNET_CLI_HOME="$(mktemp -d)" DOTNET_CLI_TELEMETRY_OPTOUT=1
export DOTNET_GENERATE_ASPNET_CERTIFICATE=false NUGET_CERT_REVOCATION_MODE=offline
for pair in microsoft.netframework.referenceassemblies.net472/1.0.3 \
  netstandard.library/2.0.3 system.collections.immutable/6.0.1 \
  system.io.filesystem.accesscontrol/5.0.0 system.reflection.metadata/6.0.2 \
  system.text.encoding.codepages/6.0.1; do
  file=${pair%/*}.${pair#*/}.nupkg
  curl -fsSL "https://api.nuget.org/v3-flatcontainer/$pair/$file" -o "$downloads/$file"
  "$DOTNET_ROOT/dotnet" nuget verify --all "$downloads/$file"
done
python3.13 -IB -m unittest discover -s "$qa" -p 'wix_framework_probe_test.py'
python3.13 -IB "$qa/wix_framework_probe.py" "$sources" "$downloads" \
  "$DOTNET_ROOT" "$mono_root" "$area/archives" | sha256sum
```

NuGet verification passed with offline revocation checks. No online
revocation status was established. Five new controls passed. Require
the two original failures, matching fixture sections and report SHA-256
`97fecedb096194525f02ce98ff085704909b24a32474d04cc5c3c33399814299`.
This probe intentionally treats unexpected success on an unmodified
template as a change requiring investigation.

## Direct native helper compilation

The [compile-only workflow](../../.github/workflows/rust-wix-native-source.yaml)
and [Python driver](../../tools/rust-qa/prototype/msi/wix_native_probe.py)
use the same 6.0.2 source TAR as the managed probe. The SHA-256 must be
`9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30`.
The driver reads the two project files and stages 142 C++ source,
header and project files. DUtil contributes 68 unconditional compilation
units. The conditional SQL Server Compact source is excluded.
The helper contributes six units. No upstream build script, restore,
vendor WiX executable or generated helper runs in this check.

Use an isolated Windows developer machine with Visual Studio,
MSVC x64 and ARM64 build tools, Windows SDK and Python 3.11 or
later. Set `WIX_SOURCE` to the absolute path of the [original TAR](https://codeload.github.com/wixtoolset/wix/tar.gz/b3f340393117094a75ea8ced77f2357e4aa095e7).
In separate fresh VS developer command prompts at the repository root,
set `TARGET_ARCH` to `x64` and then `arm64` respectively. Use a new
private output directory. With `VSROOT` pointing to the VS installation
run the following for each target.

```bat
call "%VSROOT%\Common7\Tools\VsDevCmd.bat" -no_logo -host_arch=x64 -arch=%TARGET_ARCH%
if errorlevel 1 exit /b 1
python -IB tools\rust-qa\prototype\msi\wix_native_probe.py "%WIX_SOURCE%" %TARGET_ARCH% > "%TEMP%\ifw-native-%TARGET_ARCH%.json"
if errorlevel 1 exit /b 1
```

The two builds use independent scratch directories. Require equal SHA-256
values, a native PE32+ console image, machine 0x8664 or 0xaa64, no CLR
directory and all four command names. Keep the report and compiler logs.
The six negative and structural tests cover the source pin, project lists,
host and target selection, environment keys, PE checks and disagreement
between builds.
This is a direct toolchain experiment. It does not validate the complete
upstream build, packaging, Windows execution or an installer.

### Observed helper builds

[Run 50521409839](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50521409839)
at `c74ab0bdfbff188896f72d8a4242aa5bfb96b27e` compiled and linked
both helpers twice. The x64 host used MSVC 14.52.37025 and Windows
SDK 10.0.26100.0. Each pair was byte-identical. An earlier attempt
required Visual Studio 2022 and stopped during setup on the Visual
Studio 2026 image. The probe now selects the installed C++ tools and
records the actual versions and compiler digests.

| Target and private receipt | Bytes | Observed wixnative.exe SHA-256 |
| --- | ---: | --- |
| [x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50521409839/artifacts/17323431236) | 204288 | `88ea9573c965ea88c9476aea2da27fb34c7ebbf6e5e5f7852e7b7cf9c48b6db4` |
| [Experimental ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50521409839/artifacts/17323167941) | 209408 | `34f5a80476fafc76a39912993d0c4dd6fca158c92ffec3012ad77eb0487ac3c7` |

Both original Actions ZIPs matched their separate service digests.
Each contained only `native.json`. Both helpers were discarded after
reading the PE files. No helper was run. Save the two original ZIPs as
`x64.zip` and `arm64.zip` in a private directory named by `reports`.
On Linux with Python 3.11+ run this check. Expect both digests above.

```bash
python3 -IB - "$reports" <<'PYTHON'
import hashlib, json, sys
from pathlib import Path
from zipfile import ZipFile
root = Path(sys.argv[1])
pins = {
    'x64': ('33e133191128267fe99e8e94645a3127f42cc225763fcd5bc91515787e5874d1',
            '0x8664', 204288, '88ea9573c965ea88c9476aea2da27fb34c7ebbf6e5e5f7852e7b7cf9c48b6db4'),
    'arm64': ('8b06ff3c5f7abf963cfae9c326b199f57dfe03804a43851e01b7f8770be13c81',
              '0xaa64', 209408, '34f5a80476fafc76a39912993d0c4dd6fca158c92ffec3012ad77eb0487ac3c7'),
}
for arch, (digest, machine, size, helper) in pins.items():
    path = root / (arch + '.zip')
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    with ZipFile(path) as archive:
        assert archive.namelist() == ['native.json']
        data = json.loads(archive.read('native.json'))
    assert data['sourceRevision'] == 'b3f340393117094a75ea8ced77f2357e4aa095e7'
    assert data['sourceSha256'] == '9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30'
    assert data['target'] == arch and data['host'] == 'x64'
    assert data['compiled'] == {'dutil': 68, 'wixnative': 6}
    assert data['versions'] == {'VCToolsVersion': '14.52.37025', 'WindowsSDKVersion': '10.0.26100.0'}
    assert data['helper']['machine'] == machine and data['helper']['bytes'] == size
    assert data['helper']['sha256'] == data['repeatedSha256'] == helper
    assert not data['sdkBuilt'] and not data['msiBuilt']
    print(arch, helper)
PYTHON
```

## Pending native build and readback

The [independent SDK](wix-sdk-build.md) now includes the three native
targets. The following upstream build and installer readback remain
separate and unexecuted.

The [native project](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/wixnative/wixnative.vcxproj#L41-L68)
has six C++ sources and requires Windows SDK headers, crypt32, cabinet,
msi, wintrust and the [DUtil library](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/libs/dutil/WixToolset.DUtil/dutil.vcxproj).
The [native traversal](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/wixnative/wixnative_t.proj)
also builds x86. Include the v143 x86, x64 and ARM64 tools in the
[isolated VS 2022 procedure](wix-license-07e3a7ef.md#independent-compilation-for-future-builds).
The [restore mapping](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/nuget.config)
routes WixToolset.* and WixInternal.* to build/artifacts. Review all
other restore sources and caches. Reject vendor WiX binaries in the
bootstrap. Keep the logs proving local compiler provenance.

**Unexecuted.** After a successful local release build, use x64
PowerShell in the disposable WiX tree. Check both tools against the
[publication layout](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/Directory.Build.targets#L6-L16).
Require one local package, matching bytes and the original Git revision.
Keep the printed digests with the build logs.

```powershell
$ErrorActionPreference = 'Stop'
if ((git rev-parse HEAD) -ne 'b3f340393117094a75ea8ced77f2357e4aa095e7') { throw 'Wrong WiX source' }
$packages = @(Get-ChildItem build\artifacts\WixToolset.Sdk.*.nupkg)
if ($packages.Count -ne 1) { throw 'Expected one locally built SDK' }
$package = $packages[0].FullName
if ((Get-FileHash $package).Hash -eq 'bbb8627d4914333b6b4b91e6d1fc94eea96e28349968550248d8da95cfe80ca0') {
    throw 'Original vendor SDK'
}
$release = (Resolve-Path build\wix\Release).Path
$sdk = Join-Path $release 'publish\WixToolset.Sdk'
$extract = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::ExtractToDirectory($package, $extract)
Get-FileHash $package
foreach ($arch in 'x64','arm64') {
    foreach ($tool in 'wix.exe','wixnative.exe','WixToolset.Core.dll','WixToolset.Core.Native.dll') {
        $path = "tools\net472\$arch\$tool"
        $record = Get-FileHash (Join-Path $sdk $path)
        if ((Get-FileHash (Join-Path $extract $path)).Hash -ne $record.Hash) { throw "SDK mismatch $path" }
        if ($tool -eq 'wixnative.exe' -and (Get-FileHash (Join-Path $release "$arch\$tool")).Hash -ne $record.Hash) {
            throw "Native output mismatch $arch"
        }
        $record
    }
}
```

The PowerShell block parsed on Linux. With only the Git preflight
omitted, the file comparison passed on a synthetic package and rejected
a changed ARM64 helper. No actual Windows package was tested. Byte
comparisons alone cannot establish provenance. Follow with the
[unmodified template checks](wix-alternatives.md#pending-native-checks),
two independent MSI builds per architecture, inventory and upgrade
comparisons and Windows x64 acceptance. ARM64 is experimental with
build-only acceptance. Native linking was limited to the direct helper
probe. SDK packaging, installation, ARM64 execution and operator
qualification are unexecuted.
