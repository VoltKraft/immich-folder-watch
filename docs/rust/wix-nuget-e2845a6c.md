# Private WiX 6.0.2 trial using NuGet support packages

**All 21 support DLLs in this alternative CLI came from individual
NuGet packages.** The Linux build did not require the 19 Windows SDK
copies or the Linux SDK's `tools/net472` folder. The two reference
packs, Linux Roslyn compiler and .NET metadata reader remain build
inputs. The [179-file SDK used for both MSIs](wix-operator-e2845a6c.md)
remains unchanged. No installer was bound or run with this compiler.

The [direct .NET 10 experiment](wix-net10-e2845a6c.md) eliminates
these separately obtained packages at the cost of dropping extension
management and changing target frameworks. Keep both sets of earlier
acquisition records.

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
  authorization for the service and each package separately.
  The private notice directory contains 41 texts plus
  `review.json` and no programs. Keep it separate from the application.
- The [reference pack and tool terms](wix-microsoft.md#windows-net-and-nuget),
  [WiX sources and MS-RL](wix-operator-e2845a6c.md#two-different-source-obligations),
  SimpleJson credit, [native dependencies](wix-mingw-e2845a6c.md#native-contributions-and-rights)
  and [earlier commercial use](wix-operator-e2845a6c.md#evidence-only-the-operator-can-supply)
  still need their own records. Supply recipients with the actual build
  sources and adaptations under the applicable terms. A substitute
  compiler cannot establish the rights to an earlier copy.

## Service and package terms

**Check the acquisition route before accessing the service or using
the files.** The [NuGet.org terms](https://www.nuget.org/policies/Terms)
reviewed on December 21, 2026 say “Last Updated December 2026”.
Section 1 includes NuGet APIs and treats access or use as agreement.
Section 10(a) addresses authority to act for an entity. No explicit
acceptance event was recorded here. This cannot establish that no
agreement applies.

The last sentence of §2(e) includes NuGet in “Offering(s)”. Section 3
restricts importing, installing or using offerings published by
Microsoft, GitHub or affiliates to the in-scope products and services.
Section 1 names Visual Studio, Visual Studio Code, GitHub Codespaces,
Azure DevOps, Azure DevOps Server and successors. Standalone WiX
and GitHub Actions are not named there. The same section distinguishes
third-party offerings. Verify the actual publisher and governing
agreements for each acquisition. An author field alone cannot identify
the publisher. The 23 manifests name Microsoft 22 times and James
Newton-King once.

Record the entity, authority, access date, channel, applicable terms
at that date, publisher, build environment and intended use. Include
past hosted downloads and caches, both reference packs and the two
NuGet libraries in the original compiler. Determine whether the
restriction applies to this use and whether a separate grant covers it.
Obtain a documented determination before relying on the route. This
review establishes neither compliance nor a breach. An MIT or Apache
grant on code does not settle separate service conditions.

The [public dotnet feed](https://feeds.dev.azure.com/dnceng/public/_apis/packaging/feeds/dotnet-public?includeDeletedUpstreams=true&api-version=7.1)
appears in the [SDK configuration](https://github.com/dotnet/sdk/blob/v10.0.401/NuGet.config#L28).
Public read access and incomplete provenance data establish neither
direct publication nor permission for this use. Check the applicable
[Azure agreement](https://azure.microsoft.com/en-us/support/legal/)
and provenance before changing feeds. No feed change was made.

### The six original SDK packages

The six authenticated archives used by the [selected WiX
comparison](wix-sdk-selected.md#prepare-offline) all carry NuGet.org
repository signatures. The repository service index attribute
`1.3.6.1.4.1.311.84.2.1.1.1` identifies `https://api.nuget.org/v3/index.json`.
The package owner attribute `1.3.6.1.4.1.311.84.2.1.1.2` lists
`dotnetframework` and `Microsoft` in every case, and `aspnet` also
for CodePages. Five archives also have a Microsoft Corporation author
signature. NETStandard.Library 2.0.3 has only the repository signature.

Include **all six** in the §3 review, even the two reference packages
and two libraries replaced during assembly. These fields give stronger
evidence of association than an author string alone. They identify
neither the individual uploader nor the actual acquisition channel or
the agreement governing this use. Check applicability with the operator.
The [Linux SDK reference pair](wix-sdk-selected.md#disconnected-linux-build)
avoids two further package acquisitions. Earlier use of the separate
MSBuild packages still needs its own records.

Repeat after checking the file hashes and rights. Use Bash, OpenSSL
3, unzip and a full authorized Linux SDK 10.0.401 as `DOTNET_ROOT`
on a disconnected host with a new private home. Set `support` to
the absolute directory with exactly these six packages. This check
is separate from the minimal SDK extraction used to compile WiX.

```bash
set -euo pipefail
export NUGET_CERT_REVOCATION_MODE=offline DOTNET_CLI_TELEMETRY_OPTOUT=1
for f in "$support"/*.nupkg;do
  echo "${f##*/}"
  "$DOTNET_ROOT/dotnet" exec "$DOTNET_ROOT/sdk/10.0.401/NuGet.CommandLine.XPlat.dll" verify --all "$f"
  unzip -p "$f" .signature.p7s | openssl cms -inform DER -cmsout -print |
    grep -E '311\.84\.2\.1\.1\.[12]|(IA5STRING|UTF8STRING).*:(https://api\.nuget\.org/v3/index\.json|dotnetframework|Microsoft|aspnet)$'
done
```

The per-file NuGet checks succeeded on December 21 with offline
revocation policy. The OpenSSL step displays the signed attributes
for comparison. Expect the six service indexes, owner sets and
signature types above. No new packages were downloaded in this check.
Online revocation status remains unverified.

### Reference packs and client flags

The [offline inventory](../../tools/rust-qa/prototype/msi/wix_package_terms.py)
preserves each original manifest digest and distinguishes three cases.
The [NuSpec field](https://learn.microsoft.com/en-us/nuget/reference/nuspec#requirelicenseacceptance)
concerns a client prompt before installation. The
[reader](https://github.com/NuGet/NuGet.Client/blob/977537e19c6be57fead1411e6cf05f936bf1baf4/src/NuGet.Core/NuGet.Packaging/NuspecReader.cs#L563-L566)
defaults to false. Neither the flag nor signature verification proves
consent, a fee obligation or redistribution permission.

| Manifest value | Packages |
| --- | --- |
| true | Seven NuGet.Client libraries and System.Buffers, Memory, Numerics.Vectors, Runtime.CompilerServices.Unsafe and Threading.Tasks.Extensions |
| false | FileSystem.AccessControl and both reference packs |
| Absent | Eight other support packages |

- Microsoft.NETFramework.ReferenceAssemblies.net472 1.0.3 declares
  `developmentDependency=true`. Its NuSpec links to the repository
  license. No license text or SPDX expression is embedded. The
  [version history](https://github.com/microsoft/dotnet/blob/9dc8690a3a93e778b4039c60aa2830fd6a389bb6/releases/reference-assemblies/README.md#L89-L93)
  and [MIT license](https://github.com/Microsoft/dotnet/blob/9dc8690a3a93e778b4039c60aa2830fd6a389bb6/LICENSE)
  identify © 2019 Microsoft. The [publication-day text](https://github.com/Microsoft/dotnet/blob/c3f8c705db10eed874571cef29afb069447d3985/LICENSE)
  matched exactly. Retain that license and copyright if supplying
  covered material. Treat this as evidence for this reference package
  only. Check individual file notices before any transfer.
- NETStandard.Library 2.0.3 also links to its license. Its embedded
  [MIT text](https://github.com/dotnet/standard/blob/18a36291e48808fa7ef2d00a764ceb1ec95645a5/LICENSE.TXT)
  and [third-party notices](https://github.com/dotnet/standard/blob/18a36291e48808fa7ef2d00a764ceb1ec95645a5/THIRD-PARTY-NOTICES.TXT)
  matched after CRLF conversion to LF. The [opening paragraph](https://github.com/dotnet/standard/blob/18a36291e48808fa7ef2d00a764ceb1ec95645a5/THIRD-PARTY-NOTICES.TXT#L1-L10)
  places incorporated components under Microsoft .NET Library terms
  and describes the following upstream licenses as informational.
  Preserve both texts. Determine which components are present and
  reconcile the applicable terms before copying the pack. The separate
  MIT text alone cannot settle the whole archive.
- The build uses 19 of 237 Framework DLLs and one of 113 Standard
  DLLs as compile references. None of the 350 hashes matched a whole
  file in the product CLI or the two LLVM-MinGW variants. This check
  cannot exclude smaller contributions. Keep reference files out of
  the tool distribution. Document independent acquisition and rights.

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
experiment private. For the source and native steps alone use
the [upstream recipe](wix-upstream-e2845a6c.md) without any NuGet inputs.

For an already authorized offline set, point `support` at the 26
additional files listed by `wix_nuget.py inputs`, `downloads` at the
four files below and `framework_license` at the exact external
[MIT text](https://raw.githubusercontent.com/Microsoft/dotnet/9dc8690a3a93e778b4039c60aa2830fd6a389bb6/LICENSE).
The printed URLs identify the historical inputs. No download is
performed. Use dedicated directories containing only the expected files.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
area=$(mktemp -d)
extra="$area/scripts"
mkdir "$extra"
cp "$m"/{wix_mingw.py,wix_mingw_cli.py,wix_nuget.py} "$extra/"
python3 -IB -m unittest discover -s "$m" -p test_wix_nuget.py
python3 -IB "$m/wix_nuget.py" inputs > "$area/inputs"
while read -r file url digest; do
  echo "$digest  $support/$file" | sha256sum --strict -c -
done < "$area/inputs"
echo "d4610d405ef708b4af60529fcbe8e61ece6f8a3b9ed1988b6cd0274abd406f97  $framework_license" | sha256sum --strict -c -
(cd "$downloads" && sha256sum --strict -c -) <<'SUMS'
ffa0a5570a39f911399164d0581ffddef99b5e3dfbaa5f220e5ce22969bcf57c  microsoft.netframework.referenceassemblies.net472.1.0.3.nupkg
3eb87644f79bcffb3c0331dbdac3c7837265f2cdf58a7bfd93e431776f77c9ba  netstandard.library.2.0.3.nupkg
73d3250ca25f8fadd846f97b6eb44136ce7da25ae66cbf86d40ea84d2f32b447  system.io.filesystem.accesscontrol.5.0.0.nupkg
ac5a4f378ce03ca55644c6c0eb96b7b820281e12ed0a3dbc170d3e3b6d513017  system.text.encoding.codepages.6.0.1.nupkg
SUMS
python3 -IB "$m/wix_package_terms.py" "$support" "$downloads" "$framework_license" > "$area/terms.json"
echo "f42f02e96c22954e7b2a19e4176e7bc607a224108ab47fb9d10fcd188f2cbddb  $area/terms.json" | sha256sum --strict -c -
```

The optional `--trials` argument takes the previous Windows-support
and stable-support `combined.json` reports, in that order. With those
two additional inventories expect SHA-256
`da3d5cd433ab7878186754169a496fff73bb01542c6cb8ebaab6873ee3a51419`.
The offline metadata checks passed with both Python versions. After
confirming rights to the tools and packages, verify signatures separately
in the same shell.

```bash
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

The original acquisition and rebuild passed before the service review.
Both Python 3.12 and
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
