# Private WiX 6.0.2 trial using NuGet support packages

**All 21 support DLLs in this alternative CLI came from individual
NuGet packages.** The Linux build did not require the 19 Windows SDK
copies or the Linux SDK's `tools/net472` folder. The two reference
packs, Linux Roslyn compiler and .NET metadata reader remain build
inputs. The [179-file SDK used for both MSIs](wix-operator-e2845a6c.md)
remains unchanged. No installer was bound or run with this compiler.

## What changed

| Source | Libraries | Compared to the original CLI |
| --- | ---: | --- |
| FileSystem.AccessControl 5.0.0 and Encoding.CodePages 6.0.1, net461 | 2 | Identical |
| .NET runtime and maintenance packages, net462 | 11 | Identical, including Immutable and Metadata 9.0.0 |
| Newtonsoft.Json 13.0.3, net45 | 1 | Different file despite the same version |
| NuGet.Client 7.9.0, net472 | 7 | Stable assemblies 7.9.0.83 replace 7.9.0.42413 |

The initial comparison with seven 7.9.0-rc.42413 packages reproduced
the managed WiX outputs but their strong-name signature fields were
empty. Keep these files out of execution and distribution. The stable
packages have populated fields. Field presence cannot authenticate an
assembly. Verify the actual runtime load separately. Package signature
verification covered all 23 final archives with offline revocation
checking. Online revocation status remains unverified.

The stable [NuGet.Client revision](https://github.com/NuGet/NuGet.Client/tree/977537e19c6be57fead1411e6cf05f936bf1baf4)
differs from the [source manifest](https://github.com/dotnet/dotnet/blob/e34a38d2ae1fc26406a317517196e55c68ff83ab/src/source-manifest.json)
entry `c269b982bdef148f92489ef4179cdc59094f652c`. Across the seven
`src/NuGet.Core/NuGet.*` component directories, all 991 non-XLF Git
blobs matched, including 946 C# files. 83 localization files differed.
The sorted non-XLF list of `blob-id  path` lines with LF had SHA-256
`1ac3e3e60af2f576045bddecaad4701ad91c06e5ce01f0dcecd7c2b25127f6d9`.
This comparison excludes build inputs outside those directories.

Of the eleven managed WiX outputs only `WixToolset.Core.ExtensionCache.dll`
changed. Its references include six of the seven stable NuGet assemblies.
Together with eight changed support DLLs, the restored configuration
credit and the LLVM-MinGW helper, this makes eleven differences in the
34-file compiler. All 32 assembly identities and static reference lists
are pinned for this variant. The seven redirects remain unchanged.
The [native diagnostics](wix-mingw-e2845a6c.md#what-was-compiled) and
Roslyn CS1701 remain. Check compression binding in the VM.

## Operator checks before use

- For the 14 MIT libraries retain the license and copyright notices.
  Preserve the two Newtonsoft.Json years in the package metadata and
  license. Keep the complete upstream license and third-party texts
  for each runtime version. The [offline reader](../../tools/rust-qa/prototype/msi/wix_nuget.py)
  ties each library to its package, source repository and commit.
- For the seven Apache-2.0 libraries retain the full terms, upstream
  [license](https://github.com/NuGet/NuGet.Client/blob/977537e19c6be57fead1411e6cf05f936bf1baf4/LICENSE.txt),
  metadata and [project notices](https://github.com/NuGet/NuGet.Client/blob/977537e19c6be57fead1411e6cf05f936bf1baf4/build/NOTICES.txt).
  The notice file covers a wider project. Retain applicable credits,
  identify any changed files and review trademark and patent conditions.
- Of the 21 support packages, five maintenance and seven NuGet packages flag
  `requireLicenseAcceptance`. Check the actual terms and operator
  authorization before deployment. No agreement, purchase or waiver
  was made. The private notice directory contains 41 texts plus
  `review.json` and no programs. Keep it separate from the application.
- The [reference pack and tool terms](wix-microsoft.md#windows-net-and-nuget),
  [WiX sources and MS-RL](wix-operator-e2845a6c.md#two-different-source-obligations),
  SimpleJson credit, [native dependencies](wix-mingw-e2845a6c.md#native-contributions-and-rights)
  and [earlier commercial use](wix-operator-e2845a6c.md#evidence-only-the-operator-can-supply)
  still need their own records. Supply recipients with the actual build
  sources and adaptations under the applicable terms. A substitute
  compiler cannot establish the rights to an earlier copy.

## Prepare private inputs

Use the [six-file WiX selection](source-duties-e2845a6c.md#prepare-the-reduced-trial-directories)
as `kit` and obtain [LLVM-MinGW](windows-notebook-e2845a6c.md#reproduce-the-isolated-compile)
as `llvm_archive`. Use absolute paths. For Debian 13 x64 use Bash,
Git, GNU utilities, tar, xz, Python 3.13 and the .NET SDK 10.0.401
with runtime 10.0.12 under `dotnet`. The [Linux x64 SDK](https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.401/dotnet-sdk-10.0.401-linux-x64.tar.gz)
had SHA-512 `51c8b999af9e8dd9998c9edc5944e19a90788862068acd38694e098889054ce8c23d4f0c5cccfa16bf187d044562359e5ee69a9f8ad0bbe913ba90311fbce25b`.
Allow 3 GiB of private temporary space. Use LF files at the observer
root. Acquire inputs only on an authorized preparation host. Each
recipient should obtain their own tools and packages. Keep this
experiment private.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
area=$(mktemp -d)
extra="$area/scripts"
support="$area/support"
downloads="$area/downloads"
mkdir "$extra" "$support" "$downloads"
cp "$m"/{wix_mingw.py,wix_mingw_cli.py,wix_nuget.py} "$extra/"
python3 -IB -m unittest discover -s "$m" -p test_wix_nuget.py
python3 -IB "$m/wix_nuget.py" inputs > "$area/inputs"
while read -r file url digest; do
  curl -fsSL --proto '=https' --proto-redir '=https' "$url" -o "$support/$file"
  echo "$digest  $support/$file" | sha256sum --strict -c -
done < "$area/inputs"
for pair in microsoft.netframework.referenceassemblies.net472/1.0.3 netstandard.library/2.0.3 \
  system.io.filesystem.accesscontrol/5.0.0 system.text.encoding.codepages/6.0.1; do
  file=${pair%/*}.${pair#*/}.nupkg
  curl -fsSL --proto '=https' --proto-redir '=https' "https://api.nuget.org/v3-flatcontainer/$pair/$file" -o "$downloads/$file"
done
(cd "$downloads" && sha256sum --strict -c -) <<'SUMS'
ffa0a5570a39f911399164d0581ffddef99b5e3dfbaa5f220e5ce22969bcf57c  microsoft.netframework.referenceassemblies.net472.1.0.3.nupkg
3eb87644f79bcffb3c0331dbdac3c7837265f2cdf58a7bfd93e431776f77c9ba  netstandard.library.2.0.3.nupkg
73d3250ca25f8fadd846f97b6eb44136ce7da25ae66cbf86d40ea84d2f32b447  system.io.filesystem.accesscontrol.5.0.0.nupkg
ac5a4f378ce03ca55644c6c0eb96b7b820281e12ed0a3dbc170d3e3b6d513017  system.text.encoding.codepages.6.0.1.nupkg
SUMS
export DOTNET_ROOT="$dotnet" DOTNET_CLI_HOME="$area" DOTNET_CLI_TELEMETRY_OPTOUT=1
export NUGET_CERT_REVOCATION_MODE=offline DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
"$dotnet/dotnet" nuget verify --all "$support"/*.nupkg "$downloads"/*.nupkg
```

## Disconnected Linux trial

On a separate, offline host repeat the [one-commit restore](wix-recipient-e2845a6c.md#restore-the-compiler-trial-without-an-observer-checkout)
through the `DOTNET_PROCESSOR_COUNT` export only. Omit the Windows
support directory and the older six-package trial. Use the absolute
`extra`, `support` and `downloads` paths from preparation and only
the three scripts listed here. Keep producer trees and caches unmounted.

```bash
set -euo pipefail
umask 077
cd "$work/project"
m=tools/rust-qa/prototype/msi
(cd "$extra" && sha256sum --strict -c -) <<'SUMS'
e3e5464ab910ba4bda1b944ddec5ff4ad6e94c56b4b387ddb0761683314d43f9  wix_mingw.py
ca34e7a1d15513b90927cc7bf9ad80bce8f240298b59515686f18280865882ef  wix_nuget.py
77c1edffd16c0617b3bbb1f66bdc331b1befea87bf02226a031677b083259908  wix_mingw_cli.py
SUMS
for name in wix_mingw.py wix_mingw_cli.py wix_nuget.py; do
  test ! -e "$m/$name"
  cp "$extra/$name" "$m/"
done
echo "7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be  $llvm_archive" | sha256sum --strict -c -
mkdir "$work/llvm"
tar -xJf "$llvm_archive" --strip-components=1 -C "$work/llvm"
python3.13 -IB "$m/wix_mingw.py" "$kit/cli.zip" "$work/llvm" --private-output "$work/native" > "$work/native.json"
python3.13 -IB "$m/wix_nuget.py" notices "$kit/cli.zip" "$support" "$downloads" "$work/notices"
python3.13 -IB "$m/wix_mingw_cli.py" "$kit/cli.zip" "$work/native/wixnative.exe" \
  "$downloads" "$dotnet" --nuget-support "$support" > "$work/combined.json"
(cd "$work" && sha256sum --strict -c -) <<'SUMS'
c4b3fea5f2a9caf2ee094457fb67c59d214f53b9d6a5c59d874f2351228763d5  native/wixnative.exe
5a52a91d3d7d5a189d281f24e474729f9cf4c285dc1512b38d9cce5999c18d62  native.json
06d40c7fcd022e599d93cef6e3cd9727dc037220cce305473966684e268d891e  notices/review.json
db50dbd92a9d809175b67e59402dc8644f2e44f0ba316d3b13a0fbed88d19e95  combined.json
SUMS
git diff --exit-code HEAD
```

The acquisition and rebuild commands passed. Both Python 3.12 and
3.13 produced these report hashes in an isolated
Linux build using the same native helper. The two older Immutable and
Metadata packages were absent and the SDK support folder was empty.
The [control using Windows inputs](wix-mingw-e2845a6c.md#repeat-from-the-one-commit-project)
still returned its earlier digest. No independent recipient access was tested.

## Windows binding still required

**Not run.** Use a fresh offline licensed Windows Server 2025 x64
VM with .NET Framework 4.8+, PowerShell 7.4+, x64 Python 3.13 and
the [Windows managed prerequisites](wix-recipient-e2845a6c.md#local-windows-x64-check-still-required).
Use a short private ASCII temp directory and a clean observer checkout.
Set `$zip` to the direct CLI selection, `$helper` to the private
LLVM-MinGW helper after hash verification, `$dotnet` to the authorized
Windows .NET SDK root and `$downloads` and `$support` to the four
packages and 26 additional inputs above. Use the same operator's
own material only. No application or MSI installation is involved.

```powershell
$ErrorActionPreference = 'Stop'
$m = 'tools/rust-qa/prototype/msi'
py -3.13 -IB -m unittest discover -s $m -p test_wix_nuget.py
if ($LASTEXITCODE) { throw 'Observer tests failed' }
$json = py -3.13 -IB "$m/wix_mingw_cli.py" $zip $helper $downloads $dotnet --nuget-support $support --bind-fixtures
if ($LASTEXITCODE) { throw 'Synthetic binding failed' }
$r = $json | ConvertFrom-Json -AsHashtable
if ($r.compilerSha256 -ne 'c2c0fbd8209d9100f76525610d7e324c8bd126084e14ef497f2aacc1b2f3332e' -or
    $r.supportReviewSha256 -ne '06d40c7fcd022e599d93cef6e3cd9727dc037220cce305473966684e268d891e' -or
    $r.cliFiles.Count -ne 34 -or $r.changed.Count -ne 11 -or !$r.wixExecuted -or
    $r.installed -or $r.distributionApproved) { throw 'Wrong compiler trial' }
foreach ($arch in 'x64','arm64') {
    $target = $r.targets[$arch]
    if (!$target.sha256 -or $target.sha256 -ne $target.repeatedSha256) { throw "Repeat failed for $arch" }
}
```

Require two identical inert bindings per target, successful database
and cabinet checks and unchanged compiler files. Preserve the logs
privately. Stop on missing modules, unexpected hashes or binding
errors. Complete the [four helper comparisons](wix-mingw-e2845a6c.md#compare-the-four-native-commands)
separately. A future switch still needs both product builds and the
[native x64 checks](candidate-e2845a6c.md#windows-x64). ARM64 remains
an experimental package target.
