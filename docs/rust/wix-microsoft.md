# Microsoft inputs to the private WiX 6.0.2 build

**For the guarded MSI, keep the binder on the build machine.** Use the
34 files selected by the [private fixture binder](../../tools/rust-qa/prototype/msi/wix_sdk_bind.py)
on the x64 host. Keep both target architectures. A compiler can build an
ARM64 MSI without executing the ARM64 CLI. The historical vendor mode in the
[candidate builder](../../tools/rust-qa/prototype/msi/candidate.py)
still requires its historical SDK identity and matching host directory.
The [private workflow](wix-sdk-build.md#full-and-reduced-sdk-checks)
uses the separate source-built mode. This review grants no permission
to distribute the SDK or republish the WiX source TAR. It also leaves [prior vendor use](wix-license-07e3a7ef.md#resolving-the-operator-question)
open.

For a future direct build the [native cross-build](wix-mingw-e2845a6c.md)
removes the need for MSVC and the Windows SDK for `wixnative.exe`.
The [separate managed trial](wix-nuget-e2845a6c.md) also replaces
the 19 Windows SDK copies with NuGet inputs. The [direct .NET 10
trial](wix-net10-e2845a6c.md) also avoids those packages. It still
requires an authorized .NET SDK. The [30 reproduced runtime objects](wix-runtime-e2845a6c.md)
belong to the alternative helper. The nine `libmsvcrt.a` members
matched MinGW sources. This says nothing about rights to supply
Windows system DLLs or earlier Microsoft tools. Windows behavior
and the two product links remain untested. No operator
entitlement, original compiler qualification or product digest changed.

## What the installer actually uses

The [guarded templates](../../tools/rust-qa/prototype/msi/candidate.py)
each contain one `Package`, two fragments and an embedded cabinet.
The command calls `wix.exe build` directly. Reassess the following
selection if the template, extensions or command change.

| Component | Evidence and action |
| --- | --- |
| `mergemod.dll` | The two calls to `MsmInterop.GetMsmMerge` in [file extraction](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core.WindowsInstaller/Bind/ExtractMergeModuleFilesCommand.cs#L59) and [module merging](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core.WindowsInstaller/Bind/MergeModulesCommand.cs#L71) depend on [merge symbols](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core.WindowsInstaller/Bind/BindDatabaseCommand.cs#L285-L297) and [the resulting flag](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core.WindowsInstaller/Bind/BindDatabaseCommand.cs#L506-L512). Neither template merges an MSM. Omit all copies. |
| `darice.cub`, `mergemod.cub` | The separate [validation subcommand](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core.WindowsInstaller/CommandLine/ValidateSubcommand.cs#L60-L103) selects these for MSI and MSM respectively. Omit both. No ICE validation is claimed. If needed, perform it separately with authorized validation tools on Windows. |
| Native `burn.exe` stubs | Only [bundle creation](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core.Burn/Bundles/CreateBundleExeCommand.cs#L54-L57) copies a stub. The full diagnostic builds three and places twelve copies in the staging tree. Exclude all from the binder. |
| `wixnative.exe` | [Cabinet creation](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core.Native/Cabinet.cs#L53-L64) invokes `smartcab`. Keep the helper for the host, together with `wix.exe` and its binding redirects in `wix.exe.config`. |
| 31 DLLs | Keep ten WiX libraries and 21 support libraries. [Startup](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/wix/Program.cs#L48-L52) registers the installer and bundle backends, extension cache and converter. This includes `WixToolset.Core.Burn.dll` even when excluding every native stub. The inventory is a conservative set. No test establishes that every DLL loads on each invocation. |

The full SDK probes additional build paths. A dedicated direct binder can
exclude the MSBuild targets, task assemblies, .NET 6 host and unused CLI
architectures at execution time. Its package builder can still need them
during SDK qualification. In particular the [original full build](wix-sdk-build.md)
had 14 entries for the merge DLLs and cubes across host directories.
These represented five distinct byte sequences.

## Windows SDK and Visual Studio rights

The [Windows SDK terms](https://aka.ms/WinSDKLicenseURL)
([Microsoft RTF](https://download.microsoft.com/download/0/F/F/0FF2B061-47DD-4F55-89B6-FD1D8C44F14D/sdk_license.rtf),
SHA-256 `dd07eb178e00c6bba4148457fc00ff77cd4887eb521d504186fe59c9ec8bbe62`)
cover development for Microsoft operating systems and specified build
services in sections 1(a) and 1(c). Check the terms supplied with the
actual toolchain, including separate component agreements under 1(d).
These rights assume a licensed installation. No operator entitlement
was verified here.

- Microsoft calls [Mergemod.dll a freely distributed merge tool](https://learn.microsoft.com/en-us/windows/win32/msi/merge-modules)
  and identifies [Orca and Msival2 as sources of the cubes](https://learn.microsoft.com/en-us/windows/win32/msi/using-internal-consistency-evaluators).
  These statements explain how developers can obtain them. They do not
  specify terms for bundling arbitrary copies with an independent toolkit.
  In the WiX archive the Win32, x64 and ARM64 merge DLLs carry version
  `5.0.19041.1`. Both cubes contain Microsoft copyright text and version
  `5.0.22621.755`, including `msiice15.dll` in Darice and `shrice15.dll`
  in Mergemod. The source TAR also has a fourth, unused ARM32 merge DLL.
  The [stream comparison](wix-cub.md) identified all seven x86 DLLs
  and six VBScript entries. Keep separate evidence for the database
  files, the DLLs and the four distinct scripts.
- Section 2(a) points to accompanying REDIST.TXT files and the
  [online Windows SDK list](https://learn.microsoft.com/en-us/legal/windows-sdk/redist)
  updated 2024-10-21. Neither that list, the [Windows SDK Utilities list](https://go.microsoft.com/fwlink/?LinkId=524839)
  nor Microsoft's [2019](https://learn.microsoft.com/en-us/visualstudio/releases/2019/redistribution),
  [2022](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution)
  and [2026](https://learn.microsoft.com/en-us/visualstudio/releases/2026/redistribution)
  Visual Studio lists identified the merge DLL or either cube by name.
  The VC runtime merge modules are different files. No matching
  version-specific grant for the archived assets was established.
  An older or separately supplied license could change this conclusion.
  Avoid relying on MS-RL for third-party binaries.
- The Windows SDK list expressly includes unmodified `.lib` files under
  `Windows Kits\10\Lib\<version>\um` and `ucrt` for released SDKs and the
  listed architectures. For distribution, section 2(a)(ii) limits these
  to linked results. Also check significant functionality, setup integrity,
  downstream terms, copyright, indemnity and the restrictions in 2(a)(iii),
  including platform and source licensing. A raw library, compiler or SDK
  cache needs its own basis. The [Rust guard](../../tools/rust-qa/prototype/msi/process-guard.md#build-and-verification)
  links only the `kernel32.lib` and `msi.lib` import libraries with
  `/nodefaultlib`. Keep its review separate from the WiX toolchain.
- The [native helper](../../tools/rust-qa/prototype/msi/wix_native_probe.py)
  and [Burn](../../tools/rust-qa/prototype/msi/wix_burn.py) use `/MT`.
  [Microsoft's CRT tables](https://learn.microsoft.com/en-us/cpp/c-runtime-library/crt-library-features?view=msvc-170)
  identify static `libcmt.lib`, `libvcruntime.lib` and `libucrt.lib`.
  The first two come from the VC toolset, the UCRT from the Windows SDK.
  A DLL import inventory misses linked code. Preserve linker maps and
  `/VERBOSE:LIB` output on any future tool distribution review. The
  [runtime DLL list](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files?view=msvc-170)
  alone cannot settle static VC rights. None of these helper programs is
  an installed file of the guarded MSI.

Verify the actual Visual Studio edition and use. The [Community](https://visualstudio.microsoft.com/license-terms/vs2022-ga-community/)
and [Professional/Enterprise](https://visualstudio.microsoft.com/license-terms/vs2022-ga-proenterprise/)
terms address build devices and distributable code separately. The
[2022](https://visualstudio.microsoft.com/license-terms/vs2022-ga-diagnosticbuildtools/)
and [2026](https://visualstudio.microsoft.com/license-terms/vs2026-ga-diagnostic-buildtools/)
Build Tools terms allow a narrow route without a Visual Studio product
license for third-party OSI-licensed C++ dependencies reasonably required
to build an application. They limit development and testing under that
route to necessary minor modifications. See also [Microsoft's explanation](https://devblogs.microsoft.com/cppblog/updates-to-visual-studio-build-tools-license-for-c-and-cpp-open-source-projects/).
Do not assume it covers every optional SDK experiment, every host or
the complete Burn build. Check the actual build device rights, including
the terms applicable to hosted use. Keep the SDK and compiler tools off
any public rebuild medium pending a separate review.

## Windows .NET and NuGet

The [direct .NET 10 compiler](wix-net10-e2845a6c.md) now avoids
the Framework support set entirely. For earlier builds there is
additional evidence for a single Standard reference. In the verified
Linux SDK 10.0.401 archive, `sdk/10.0.401/ref/netstandard.dll`
matched the 1,319,560-byte reference in NETStandard.Library 2.0.3
(SHA-256 `1799854d01a89d141fecc4c4548b01e51fa57118c9b18eac66a752f3bbe98c02`).
Its embedded commit identifies the [2.0.3 project](https://github.com/dotnet/standard/blob/18a36291e48808fa7ef2d00a764ceb1ec95645a5/netstandard/pkg/NETStandard.Library.pkgproj#L6-L21).
The 17 explicitly included [reference sources](https://github.com/dotnet/standard/blob/18a36291e48808fa7ef2d00a764ceb1ec95645a5/netstandard/ref/netstandard.csproj#L26-L42)
all carry MIT headers. This supports the source attribution for this
file. The [additional terms](wix-nuget-e2845a6c.md#reference-packs-and-client-flags)
on incorporated material and the rest of the package still require
review before any transfer.

The [Microsoft .NET SDK 10.0.401](https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.401/dotnet-sdk-10.0.401-win-x64.zip)
and [6.0.428](https://builds.dotnet.microsoft.com/dotnet/Sdk/6.0.428/dotnet-sdk-6.0.428-win-x64.zip)
Windows x64 ZIPs contain identical `LICENSE.txt` files. Both carry
**Microsoft .NET Library** terms. Keep these with the Windows files.
The Linux SDK has a different root license. Microsoft describes .NET as
[free to use](https://dotnet.microsoft.com/en-us/platform/free). The
Windows agreement separately addresses distribution.

The [Windows license information](https://github.com/dotnet/core/blob/339df96078b227ee6ffb0d296fd9da173cc5a5ee/license-information-windows.md#L3-L27)
for the [10.0.12 release](https://github.com/dotnet/core/blob/339df96078b227ee6ffb0d296fd9da173cc5a5ee/release-notes/10.0/10.0.12/10.0.12.md)
lists specific exceptions and describes other files as MIT.
None of the 19 support DLLs is among the named exceptions. That page
expressly describes itself as informational. Reconcile it with the
license shipped in the ZIP and third-party terms for the actual files
before providing SDK copies. Review the [NuGet service conditions](wix-nuget-e2845a6c.md#service-and-package-terms)
separately for package inputs.

| Windows archive member | SHA-256 |
| --- | --- |
| Both `LICENSE.txt` | `7f6839a61ce892b79c6549e2dc5a81fdbd240a0b260f8881216b45b7fda8b45d` |
| 10.0.401 `ThirdPartyNotices.txt` | `deb4427a295e1ed474b0d81c5a0d972c1b550b9a715cda939cdfa9236b1b418f` |
| 6.0.428 `ThirdPartyNotices.txt` | `d5db0ed54363e40717ae09e746dec99ad5b09223cc1273bb870703176dd226b7` |

For a recipient rebuilding the SDK, read the actual Windows terms
before use. Use constitutes acceptance. Section 1(a) permits any
number of installations for designing, developing and testing
“your programs”. Record whose program is being developed or tested,
which organization holds the rights and whether the recipient's
independent reproduction is covered. Confirm a separate basis where
needed. Check data processing under §2 and destination, user and end
use under §7. Under §1(b) notices for included third-party programs
licensed by Microsoft may be informational only. The notices
identify, among others, [NuGet.Client](https://github.com/NuGet/NuGet.Client/blob/dev/LICENSE.txt)
under Apache-2.0 and [Json.NET](https://github.com/JamesNK/Newtonsoft.Json/blob/13.0.3/LICENSE.md)
under MIT. The references in those notices do not identify a complete
license chain for every copied DLL. Preserve the applicable terms for
the actual binaries. Before relying on section 3(a) to distribute object
code, check that it forms part of a program with significant primary
functionality, downstream protections, copyright and indemnity obligations.
Review the restrictions on notices, branding, unlawful use and applying
an excluded license to the source of distributable code. Do not assign
the project license to these tools.

Subject to applicable law and separate grants, §4 restricts publication
for copying, rental, lending, transfers to third parties and commercial
software hosting. Section 5 allows one backup for reinstallation only.
Neither this permission nor the conditional §3(a) object-code grant
establishes permission to mirror the SDK, provide a preloaded VM or
supply the QA cache. Check prior providers, retained copies and their
purpose, including images, snapshots and compiler discs. Use the
recipient's independently authorized tools on its own preparation and
offline systems. Preserve the acquisition record and terms separately
from the software.

Keep both [full ZIP hashes](wix-sdk-selected.md#prepare-offline), the
three distinct text hashes above and the actual installed versions.
The [SDK supplement](recipient-sdk-e2845a6c.md) records the two notice
ranges and tests the resulting build. It cannot prove the original
acquisition channel or authenticate every installed file. The
[separate SDK comparison](wix-dotnet-inputs.md) checks the shared
host and eight versioned directories against the Windows ZIPs. Local use
under these clauses alone identifies no obligation to offer the .NET
SDK sources. Resolve [WiX and application source delivery](wix-operator-e2845a6c.md#two-different-source-obligations)
separately. Supply the actual modifications, build and installation
scripts and required sources through an authorized route.

The [SDK compilation](../../tools/rust-qa/prototype/msi/wix_sdk_build.py)
uses different sources for the following sets. The audit reports each
DLL name and digest.

| Origin | Evidence against the private package |
| --- | --- |
| `sdk/10.0.401/Sdks/Microsoft.NET.Sdk/tools/net472` | All 19 copied support DLLs matched the official Windows ZIP. Seven are NuGet libraries. Others include Json.NET, Immutable, Metadata and Pipelines. |
| `sdk/6.0.428` | All eleven .NET 6 support DLLs matched the Windows ZIP, including eight NuGet libraries, Json.NET, Pkcs and ProtectedData. This set stays outside the direct Framework binder. |
| `Microsoft.NETFramework.ReferenceAssemblies.net472` 1.0.3 and `NETStandard.Library` 2.0.3 | Reference inputs only. The [reference pack evidence](wix-nuget-e2845a6c.md#reference-packs-and-client-flags) covers both MIT texts and the additional Microsoft .NET Library terms cited by the Standard notices. None of the 350 reference DLLs matched a complete file in any of the three CLIs. |
| `System.IO.FileSystem.AccessControl` 5.0.0 and `System.Text.Encoding.CodePages` 6.0.1 | Both `lib/net461` DLLs matched all three Framework host folders. Both archives declare MIT and supply license and third-party texts. These two complete the 21 support DLLs. |
| `System.Collections.Immutable` 6.0.1 and `System.Reflection.Metadata` 6.0.2 | Both declare MIT. Their `lib/net461` hashes matched **none** of the three host copies. The builder replaces those inputs with assemblies from the 10.0.401 SDK. Retaining these NuGet notices alone would miss the replacement files. |

In `64a865c5` and `1b1ac79d` the shared installation root supplied the
expected license but a notice file with SHA-256
`387f2a4d457d0885d65589c117dab1bb9f36f2b8e0dfdcf807855078b05f5450`.
It matched neither official Windows ZIP. This establishes a file
difference. It cannot identify the originating SDK. The fixture build
from `ff60a7f7` selects both versioned paths independently. The earlier
full diagnostic is historical evidence only. From `a5412015` the
builder also enforces both notice sets in the compile-only mode and
checks the reviewed template before each fixture compilation. It rejects
a changed binding record before returning a successful receipt.

## Repeat the offline check

Use Python 3.11+, Bash and GNU coreutils in an isolated profile. Set
`nuget` to the directory of the [six authenticated support packages](wix-framework-probe.md#repeat-on-debian-13-x64).
Set `receipt` to the unmodified `sdk.json` from the
[private 64a865c5 run](wix-sdk-build.md) or one of the recorded fixture
runs. Use its independently recorded `expected` digest. From the
repository root run the following without loading any WiX program.

```bash
set -euo pipefail
qa=tools/rust-qa/prototype/msi
python3 -IB -m unittest discover -s "$qa" -p wix_microsoft_test.py
python3 -IB "$qa/wix_microsoft.py" "$receipt" "$nuget" --sha256 "$expected" | sha256sum
```

Optionally use existing local Windows x64 .NET SDK ZIPs from the links
above. The [checker](../../tools/rust-qa/prototype/msi/wix_microsoft.py)
compares the specified members to the receipt and source license pins.
It does not authenticate unrelated ZIP members.

```bash
python3 -IB "$qa/wix_microsoft.py" "$receipt" "$nuget" --sha256 "$expected" \
  --win10 "$win10" --win6 "$win6" | sha256sum
```

Five regression tests passed on Linux. For the extended check the
official Windows ZIPs were read by HTTP range, retaining only the
relevant members in local ZIP subsets. The 30 selected DLLs plus four
texts were checked directly. No complete Microsoft SDK was downloaded,
installed or executed for this comparison.

| Receipt | `expected` SHA-256 | Base report SHA-256 | Extended report SHA-256 |
| --- | --- | --- | --- |
| `64a865c5` | `90bde8826232d2240f7e10164ae86b43d03fad1aed74f1100ef61699109ad43a` | `6fa59ce7024c5a4407e361f94cd9cfd53143effd4f0c62c609ca97e2b994f897` | `71d9d8d5a4be70cdb5c6ab002fea16cd54e0bd421a5348c459df3fd8616a0a37` |
| `1b1ac79d` | `281ca0cd1ea4488d0dd715a6d0a23956137ef553ceca94c5340aa4e035ede7b9` | `967ee60fe718271fcee34da7396bfbe1c9e5f10f04d4242dc59babbd0ab5bc61` | `f55a3a86a81a58ca21899112a513ff7f2ddb3ad050385719d63d652dcc005867` |
| [`ff60a7f7`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50529315764) | `6ecc1118e11ec7fcc2a4d7dabc89cd96b1b67ded8a1357a58dcf9cac9856f222` | `66c76c8408d870b307e88c1a5d7205e5990aac934adc7b00d14eef5632cc3e18` | `c33bab32011c89152ce49ff81cf1f108562bb54fc414e7eafd037e4a15252cf4` |
| [`a5412015`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50531250021) | `c39268c75b7e3fc98b8961e9439b8d90148ed961c8daa204c649d3a963b3ef26` | `15d0be1d818c0caa3ca882485459689827101637cb20f16d516840cde20953e3` | `9257af73d88b5a28c19144f7bdb20417ce2fd40b1c79dbc6d0fa3ac66ed2a2c9` |
| [`13ff2f92`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50531935779) | `9b6dccbf2d22e8137d1ed3b8dfb8999e65a893d1b330358823139a5ee8076b40` | `4d02b9d7b2d1324d6cc48300dce8d583a5870df4e56866f257f53052d63f3a12` | `89bfe0c1343cc73c6563556b60c07ba8642b2519be220c1cba7b1641e232526d` |
| [`32715e72`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50533003639) full | `6c5206eea57d23e0d7fa5ecf8b31d904666f4779656099f8a54e9178f06005e8` | `7c4cda7a0cfcb898f182b1753be563a0792201108582d16fb7438f0bcbee4d0f` | `be8d573f2d13a256ef1d0f36aeb9c6ad88416e17d9ba95066af38a8ba5222b42` |
| [`32715e72`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50533003639) fixture | `cd461e68c5ce118d8415948959c8e0d7b09e51530d15550e31b36bc3533433a7` | `e7af308d1f8a8a11954c391fc95da03292527000582de9dd984a5da93f01ad56` | `7e0282b1adceeedf4d0d8463221c7ba0978f7f70e5921a6656ab97e249b2c2ec` |
| [`63e61fd1`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50533273273) full | `2507c935fa8c7a9d349927141e85325c399b391f5f5c62204c239b3bddec5a2f` | `f2907cc0fae7b68be7c110cd0907ea90d9f277e5ea0db58a8bb1f3a75a99a368` | `e91f27c814a9a5d3d6995010a38e3352ec5b55e83bfb75ffd2b77db55486930c` |
| [`63e61fd1`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50533273273) fixture | `f6d2716bd5108bbf5e3a735d340974b1542da205da01d412cb7e3f98edf6cd14` | `3ea126e514527a5aac44d44a72d669f3d3257c7f0d80df51b9fae5fb623ff5c2` | `204dcd6ab6b0bbeca2fb8d01fe7df91b5bb928334901e1a075080dc9711f9ae6` |

Both new full and both new fixture receipts passed the extended offline
check. Compare the [host and tool versions](wix-host-rights.md) separately.
The full receipts contain five distinct merge and validation
assets. The fixture receipts must contain none. With fixture evidence the
checker also recomputes the digest of the 34 x64 CLI files and requires
the same MSI digest across two synthetic builds **per target**. In all
fixture runs the x64 compiler set produced the same
SHA-256
`bd135c4886493bde562374afea559c5d19fbe5fd5d7dcfccb1d9622926bfa903`.
Both versioned notice sets from `ff60a7f7` onward matched their Windows ZIPs.
The fixture is inert. Production payload binding, ICE validation, install,
repair, upgrade, removal and native ARM64 execution were **not tested**
by this check. ARM64 acceptance remains build-only.

To repeat the Microsoft file identification on Linux use GNU tar and
binutils with `sources` set to the [pinned WiX source TAR](wix-license-07e3a7ef.md#offline-sdk-and-source-check).
This reads version and module strings without extracting tools to disk.
Expect four DLLs at `5.0.19041.1` and the two cube versions given above.

```bash
set -euo pipefail
c=b3f340393117094a75ea8ced77f2357e4aa095e7
echo "9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30  $sources" | sha256sum -c -
for item in wixnative/{Win32,x64,ARM64,ARM}/mergemod.dll WixToolset.Core.Native/cubes/{darice,mergemod}.cub; do
  printf '%s\n' "$item"
  tar -xOzf "$sources" "wix-$c/src/wix/$item" | strings -el |
    grep -iE '^(5\.0\.[0-9.]+|msiice15\.dll|shrice15\.dll)$' | sort -u
done
```
