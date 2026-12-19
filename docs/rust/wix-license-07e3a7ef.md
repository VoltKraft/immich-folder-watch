# WiX and Windows installer review at 07e3a7ef

**The build operator's maintenance fee status is unresolved.** The
[private 0.2.2436 installers](candidate-artifacts.md#upload-stop-at-07e3a7ef)
use the project's Rust process guard. Neither contains the old WiX Util
custom action. The WiX binary agreement concerns the party obtaining
or using the precompiled tool. It gives no basis for charging the users
of these installers merely for installing Immich Folder Watch.

The [Framework probe](wix-framework-probe.md) compiled the 6.0.2
x64 and ARM64 managed executables from source. Both [C++ helpers](wix-framework-probe.md#observed-helper-builds)
also compiled twice. The separate [private SDK build](wix-sdk-build.md#windows-compilation-record)
packed and inspected both host layouts. The [synthetic MSI checks](wix-sdk-build.md#synthetic-msi-qualification)
passed for both targets. [Microsoft redistribution rights](wix-microsoft.md)
remain under review. See the [operator history](wix-operator-history.md)
and [subsequent private builds](wix-sdk-build.md#full-and-reduced-sdk-checks).
See the [comparison of WiX 5, 6 and 7](wix-alternatives.md) for other choices.

## Which terms apply

The [historical build workflow](https://github.com/VoltKraft/immich-folder-watch/blob/07e3a7efc245916cccf2236985b6cb91d56fd93c/.github/workflows/rust-candidate-windows.yaml)
downloaded the [WiX SDK 6.0.2 NuGet package](https://api.nuget.org/v3-flatcontainer/wixtoolset.sdk/6.0.2/wixtoolset.sdk.6.0.2.nupkg).
The [builder](../../tools/rust-qa/prototype/msi/candidate.py) runs
`tools/net472/<arch>/wix.exe` twice per architecture. Both original MSI
build records specify the same SDK digest. The SDK, NuGet
metadata and packaged agreement matched the [three recorded digests](../../tools/rust-qa/prototype/msi/inventory.md#wix-as-a-build-input).
The metadata requires acceptance. The agreement in the
package matches the file at the declared upstream commit after CRLF
normalization. A direct download also counts as access under the
[introductory terms](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt#L3-L10).

- **Operator decision.** [Sections 1 and 2](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt#L12-L30)
  exempt non-revenue-generating use and users paying separate support
  or maintenance fees to the maintainers. Record which basis covers the
  actual operator and use of these binaries, including the hosted builds.
  Otherwise confirm applicable payment terms with the maintainers and
  record compliance privately. A public repository, an AGPL declaration
  and a zero download price cannot establish that fact. The bundled
  README summarizes the condition more broadly than section 1. Clarify
  borderline revenue cases with the maintainers.
- **Alternative build.** [Sections 3 and 4](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt#L32-L49)
  permit independent compilation under the source license. Switching to
  a self-built tool would require a new pinned toolchain review, build and
  package comparison. This review used the original precompiled input.
- **Redistribution.** Section 4 permits redistribution of the upstream
  binary subject to the source license. [MS-RL section 3](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/LICENSE.TXT#L22-L28)
  requires source and the license for distributed files containing
  WiX code, plus preservation of notices. It permits independent terms
  for entirely original files containing no WiX code. The [offline MSI
  medium](../../tools/rust-qa/prototype/msi/offline_msi.py) copies the
  full SDK. Its NuGet archive names `OSMFEULA.txt` as its license file
  and contains no separate MS-RL text. Keep that medium private.
  Before distributing any such kit, supply the matching WiX sources,
  MS-RL and notices, and clear the other bundled build tools separately.

## Resolving the operator question

The shortest route for the current toolchain is to determine the basis
for the actual use. Section 1 has **no monetary threshold**. It refers
to generating revenue by the software. Section 2 does not state a
specific price. Assess the entity behind the hosted downloads and each
other party accessing the precompiled SDK, including private rebuilds.
A future switch cannot settle an earlier download.

| Fact established by the operator | Action |
| --- | --- |
| The use generates no revenue | Keep the reason, scope and applicable dates with the section 1 exemption. |
| The user already pays separate support or maintenance fees to the maintainers | Verify the coverage period and relevant user under the other section 1 exemption. |
| Revenue-generating use without that exemption | Establish the applicable terms and payment with the project under section 2. |
| Uncertain coverage, including indirect revenue | Seek written clarification from the maintainers before relying on an exemption. |

Keep contracts, receipts and financial details outside Git. A non-sensitive
outcome can identify the tool version, covered use and decision. The
checks below cannot establish anyone's financial or contractual status.
No operator decision, payment or contact with maintainers occurred here.

### Version-specific guidance and build history

FireGiant's [version table](https://docs.firegiant.com/wix/osmf/#available-eula-ids)
links WiX 6 to [OSMF v1.0](https://github.com/wixtoolset/wix/blob/v6.0.0/OSMFEULA.txt).
That file and the one in the pinned 6.0.2 source TAR have identical
SHA-256 `a992056365937ddea181a39c8204dfdc0ae664be356a00a0746df79d7b64283e`.
The US$10,000 annual threshold and `-acceptEula wix7` belong to WiX 7.
WiX 6 has no EULA ID. Absence of an acceptance prompt says nothing about
the access provision in the agreement.

The [operator FAQ](https://docs.firegiant.com/wix/osmf/faq/#we-use-wix-only-for-internal-tools-do-we-pay)
includes evaluation, free products supporting paid services and internal
tools supporting revenue. Apply section 1 to the actual activities.
For [client projects](https://docs.firegiant.com/wix/osmf/faq/#we-build-installers-for-a-client-who-pays)
check the client's coverage. [One organization](https://docs.firegiant.com/wix/osmf/faq/#do-we-pay-for-each-developer-build-machine-or-product)
can cover its developers, contractors on its projects, products and build
machines. [Installing a resulting MSI](https://docs.firegiant.com/wix/osmf/faq/#do-our-customers-pay-when-they-install-software-we-built-with-wix)
incurs no WiX fee.

If applicable, check [existing coverage](https://docs.firegiant.com/wix/osmf/#check-whether-your-organization-is-covered)
privately for the relevant periods, including WiX Developer Direct or
GitHub sponsorship. The [published rates](https://docs.firegiant.com/wix/osmf/faq/#how-much-is-the-fee)
use total employee count. At review, the three tiers (under 20, 20–100,
over 100) were US$10/40/60 per month through GitHub Sponsors or
US$120/480/720 per year through FireGiant. Verify the actual terms for
each period. The FAQ describes covering gaps **after** a first paid period.
It provides no general assurance that starting now covers all past access.

| Code or record | Scope to check |
| --- | --- |
| [Windows setup project](../../packaging/windows/ImmichFolderWatch.Setup.wixproj) | `0cfa0718` added SDK 6.0.2 and `f3522b4b` added Util 6.0.2 on 2026-03-07. The [CI](../../.github/workflows/ci.yaml) and [release](../../.github/workflows/release.yaml) definitions call [the build script](../../packaging/windows/build-msi.ps1). Check actual runs and local restores separately. |
| [Rust prototype](../../tools/rust-qa/prototype/msi/build.py) | `eae0fd1a` pinned the SDK digest on 2026-12-07. The earlier [Util action](../../tools/rust-qa/prototype/msi/linked-inputs.md) also raises distribution questions for the old MSI. |
| [Rust candidate](../../tools/rust-qa/prototype/msi/candidate.py) | `df5179f4` switched the private installer action to Rust on 2026-12-13. Both `07e3a7ef` receipts still identify the vendor SDK. Review the hosted SDK downloads and any local copies, including the dedicated offline MSI medium. |

These commit dates identify changes in build instructions. Only the
receipts establish the SDK digest for the two reviewed builds. Neither
Git history nor those receipts identify a payer, prove prior coverage
or establish the first or last use. No account or payment lookup was made.

## Independent compilation for future builds

Section 4 explicitly permits independent compilation. There is a concrete
path for both targets. The [publish project](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/publish_t.proj#L9-L25)
builds the .NET Framework 4.7.2 CLI for `win-x64` and `win-arm64` at
the paths the Rust builder expects. The [pack project](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/pack_t.proj)
includes the SDK. The following upstream bootstrap trial is **not run**.
The [successful direct compilation](wix-sdk-build.md) instead used
the source TAR and local compilers, bypassing upstream bootstrap.

1. Use a disposable Windows VM and a clean profile. The [WiX scripts](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/wix.cmd#L56-L73)
   delete caches under the user profile. Follow the [6.0.2 prerequisites](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/README.md#prerequisites),
   including VS 2022, v143 x86, x64 and ARM64, .NET 6, .NET Framework targeting
   packs and NuGet. Use the upstream Git history at the exact revision.
   The [version initializer](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/internal/SetBuildNumber/SomeVerInit.verproj)
   uses SomeVer 0.1.1 with a `v` tag prefix and an explicit restore source.
   A source TAR alone lacks the Git history.
2. Keep the [local build feed](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/nuget.config)
   and the [build order](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/build_all.cmd).
   Allow only reviewed external inputs. Reject downloads of WiX release
   binaries during bootstrap. Check the restore logs, generated version
   files and package hashes. Include DTF, API and Burn in the review.
   A local repack of the vendor SDK would still use vendor binaries.
3. In the VS developer command prompt, from that disposable WiX tree,
   run the following after checking the feed configuration. Require
   the exact Git revision, passing tests, a locally built SDK and both
   CLI paths. Keep the NuGet archive and executable hashes.

```bat
git rev-parse HEAD
git status --porcelain
devbuild.cmd release
dir build\artifacts\WixToolset.Sdk.*.nupkg
certutil -hashfile build\wix\Release\publish\WixToolset.Sdk\tools\net472\x64\wix.exe SHA256
certutil -hashfile build\wix\Release\publish\WixToolset.Sdk\tools\net472\arm64\wix.exe SHA256
```

4. [Compare locally packaged bytes](wix-framework-probe.md#pending-native-build-and-readback)
   and verify provenance from the build logs. Even local builds use the
   [SDK template](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Sdk/WixToolset.Sdk.nuspec)
   naming the binary agreement. The [build defaults](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/Directory.Build.props#L36-L49)
   distinguish development builds. A filename or EULA member alone
   cannot establish who compiled the tool.
5. For a qualified replacement, change the acquisition step and add a
   separately pinned SDK identity for new receipts. Retain the original
   pin for historical replay. The SDK digest contributes to the
   [MSI package UUID](../../tools/rust-qa/prototype/msi/candidate.py).
   Repeat both independent builds per target, MSI inventory and upgrade
   pair checks, plus Windows x64 native acceptance. No tool was
   substituted in the existing workflow.

### Managed source build on Linux

The [Linux probe](../../tools/rust-qa/prototype/msi/wix_source_probe.py)
compiled 710 unmodified C# files from the verified WiX source TAR into
ten managed libraries and the CLI. This demonstrates that the managed
compiler can start without a precompiled WiX SDK. It does **not** produce
the Windows SDK or an MSI. No package restore or vendor WiX executable
was used in this experiment.

Use Linux x64, Python 3.11+, Bash, the original private MSI ZIPs and
the local source TAR from the [offline check](#offline-sdk-and-source-check).
Set `sources` to the TAR and `DOTNET_ROOT` to the Linux .NET SDK root
with SDK 10.0.401, runtime and reference pack 10.0.12. Run from the
repository root with private temporary storage. The script verifies
the source archive and Roslyn digest before compilation, uses a disposable
home directory and removes its intermediates on exit.

```bash
set -euo pipefail
umask 077
area=artifacts/rust/prototype/07e3a7efc245916cccf2236985b6cb91d56fd93c/cloud-1219
qa=tools/rust-qa/prototype/msi
python3 -IB -m unittest discover -s "$qa" -p test_wix_source_probe.py
python3 -IB "$qa/wix_source_probe.py" "$sources" "$area/archives" "$DOTNET_ROOT" | sha256sum
```

Three runs in separate temporary directories reproduced report SHA-256
`321b54e12b7c381dd76ede27ba4584288ef1d7e07e02800e1c4d71fd2ca6644d`.
The four regression tests passed. The report hashes the compiled assemblies
and expanded templates. Generated WiX library IDs and timestamps vary.
The probe compares their compiled symbols.

- The diagnostic build uses Roslyn directly with .NET 10 reference
  assemblies and seven local NuGet assemblies from the .NET SDK. The
  [upstream versions](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/internal/SetBuildNumber/Directory.Packages.props.pp#L76-L80)
  for NuGet.Credentials, Protocol and Versioning are 6.12.1. The probe
  bypasses MSBuild and SomeVer and supplies a test-only version string,
  `6.0.2-ifw-test+b3f34039`. The 18 warnings cover six assembly version
  assumptions, a hidden member and eleven obsolete API uses. These builds
  are unsuitable for packaging.
- The CLI warned that only Windows is supported. It compiled a synthetic
  property into a WiX library for each architecture with the expected
  `x64` or `arm64` value. The [guarded template generator](../../tools/rust-qa/prototype/msi/candidate.py)
  reproduced both original WXS digests after CRLF conversion. Using the
  [WiX preprocessor API](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/test/WixToolsetTest.CoreIntegration/PreprocessorFixture.cs#L20-L40),
  both expanded XML documents matched independent substitutions of the
  original version, product ID and synthetic payload paths.
- **Both full templates failed at the next compiler stage on Linux.**
  Each produced two WIX0389 errors and eleven WIX0027 errors. The
  [path validator](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core/ExtensibilityServices/BundleValidator.cs#L153-L173)
  uses a Windows drive root. The [filename check](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core/Compiler.cs#L5108-L5115)
  sees backslashes as filename characters on Linux. The probe records
  this precise failure and stops on a change. It does not patch WiX
  or alter the installer sources to pass the check.
- Native Windows requires the [C++ project](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/wixnative/wixnative.vcxproj#L41-L68)
  with DUtil, crypt32, cabinet, msi and wintrust. Building the managed
  assembly named `WixToolset.Core.Native` leaves the separate
  [cabinet executable](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core.Native/Cabinet.cs#L53-L64)
  and [Windows Installer API](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core.Native/Msi/MsiInterop.cs#L58-L67)
  outside the managed build. The separate helper compilation passed.
  The full native SDK procedure above remains unexecuted.

### Prebuilt files in the upstream tree

Both [merge DLLs](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/Directory.Build.targets#L6-L16)
and the two [validation databases](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core.Native/WixToolset.Core.Native.csproj#L13-L17)
already exist in the source TAR. Each contains a Microsoft copyright
notice. Each target's SDK directory has the corresponding `mergemod.dll`,
`cubes/darice.cub` and `cubes/mergemod.cub` byte for byte. Treat their
redistribution terms separately. Self-compiling WiX does not rebuild
these files. The same issue applies to passing the full source TAR to
others. For the product keep the SDK and offline tool media separate.
Before any distribution, check that recipients can obtain the required
build tools and complete application sources under the applicable terms.

### Full upstream SDK build inputs

The [upstream publish project](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/publish_t.proj)
lists seven publish operations. These cover the .NET Framework CLI for
x86, x64 and ARM64, two .NET 6 CLI outputs and the
[MSBuild tasks](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.BuildTasks/WixToolset.BuildTasks.csproj)
for both frameworks. The tasks use `WixInternal.BaseBuildTasks.Sources`,
`WixToolset.Dtf.WindowsInstaller` and `Microsoft.Build.Tasks.Core`
(14.3.0 for .NET Framework, 15.7.179 otherwise). The
[SDK project](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Sdk/WixToolset.Sdk.csproj)
adds seven MSBuild files and writes five version fields to `wix.props`.
The Win32 merge DLL expands the set of prebuilt Microsoft inputs to
five distinct files. The [Visual Studio 2022 redistribution list](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution)
does not identify these DLLs or databases by name. No separate grant
for passing them on was established here.

The [source mapping](https://learn.microsoft.com/en-us/nuget/consume-packages/package-source-mapping#package-source-mapping-rules)
prefers the local `WixToolset.*` and `WixInternal.*` patterns over the
public wildcard. The bare ID `wix` misses both prefixes and cached
packages can bypass mapping entirely. Start with empty isolated caches,
including `NUGET_PACKAGES` and `NUGET_HTTP_CACHE_PATH`. Block the public
WiX inputs before restore. Review the explicit SomeVer restore, effective
NuGet settings, generated versions, logs and transitive dependencies.
A clean cache alone cannot establish independent compilation.

The [offline checker](../../tools/rust-qa/prototype/msi/wix_operator.py)
reads the pinned TAR and reports build declarations and five file digests.
It has no network or restore step. From the repository root on Linux,
use Bash, Python 3.11+, GNU coreutils and `sources` as defined below.

```bash
set -euo pipefail
qa=tools/rust-qa/prototype/msi
python3 -IB -m unittest discover -s "$qa" -p test_wix_operator.py
python3 -IB "$qa/wix_operator.py" "$sources" | sha256sum
```

Eight synthetic tests passed. The source report produced SHA-256
`c90d88f8105f858230827c8108b6914376084dac260c077a0b581fd7710ee692`.
The source and installer receipt check below also reproduced its digest
without opening the vendor SDK.

**Not run on a full Windows build.** After the isolated upstream build
and a consumer restore of the locally built `WixToolset.Sdk` on the same
host, use Python 3.11+ in that developer command prompt. Set `IFW` to the
repository root and `WIX_SOURCE_TAR` to the pinned TAR. Run from the
WiX source root while the original flat local feed and isolated NuGet
cache still exist.

```bat
python -IB "%IFW%\tools\rust-qa\prototype\msi\wix_operator.py" "%WIX_SOURCE_TAR%" --compare "%CD%\build\artifacts" "%NUGET_PACKAGES%"
```

Expect `matchingRestores` to include the SDK. For `wix`, `WixToolset.*`
and `WixInternal.*` each cached package must record the absolute local
feed in `.nupkg.metadata` and match its output bytes. The known upstream
SDK digest fails even if copied to that feed. This check covers retained
archives in the standard global packages layout. It cannot detect all
repacks, altered extracted files or erased downloads. It does not verify
a separate private SDK with a different package ID, qualify an MSI,
establish license rights or settle the operator question.

## Offline SDK and source check

Use Python 3.11+, Bash and GNU coreutils with the two original private
MSI ZIPs from the [candidate inputs](candidate-07e3a7ef-parity.md#prepare-the-private-inputs)
and a local copy of the [pinned source TAR](https://codeload.github.com/wixtoolset/wix/tar.gz/b3f340393117094a75ea8ced77f2357e4aa095e7).
Set `sources` to that file. Source SHA-256 must be
`9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30`.
The [checker](../../tools/rust-qa/prototype/msi/wix_license.py) uses the
original archive list, reads the embedded receipts and compares license
texts without downloading or executing WiX. For the optional full check
set `sdk` to an already available, authorized local SDK copy.

```bash
set -euo pipefail
area=artifacts/rust/prototype/07e3a7efc245916cccf2236985b6cb91d56fd93c/cloud-1219
qa=tools/rust-qa/prototype/msi
python3 -IB -m unittest discover -s "$qa" -p test_wix_license.py
python3 -IB "$qa/wix_license.py" "$area/archives" "$sources" | sha256sum
if [[ -n ${sdk:-} ]]; then
  python3 -IB "$qa/wix_license.py" "$area/archives" "$sources" --sdk "$sdk" | sha256sum
fi
```

Both comparisons passed on Linux, along with all six regression tests.
The source and receipt report had SHA-256
`765c741cfa8673b18dce1abaf2268fea77267ec117eabbcfe3cb2c54d093a743`.
The full report had SHA-256
`40c75045a5ef92eb9f2214893bcf94ea8c099bc29e23bffe26fb08b70234f8d3`.
Both report `operatorStatus` as `unverified`. The full check compared
187 SDK members, including 42 per selected CLI directory, with all
twelve installed file digests and the guard in each MSI companion.
No whole-file digest matched. This comparison does not address embedded
fragments or replace the [installer extraction](#repeat-the-readback).

## Readback of both installers

The only non-table streams were `prototype.cab`, `Binary.IfwProcessGuard`
and summary information. The generator is identified as WiX Toolset
6.0.2.0. Both custom action tables have a type 1 call to
`IfwObserveProcesses` from the embedded guard and a type 19 refusal with
a project message. Each File table lists twelve installed files. The
extracted guards match both independent build digests in each receipt.
The [older Util analysis](../../tools/rust-qa/prototype/msi/linked-inputs.md)
remains relevant to the historical packages only.

| Target | SHA-256 of SDK wix.exe | SHA-256 of embedded guard |
| --- | --- | --- |
| x64 | `049c4204a1a11e78ba9d4de0bbc840460cb4ace914f06623d845eff072337259` | `4eae4154cf01481a9766a5321586518693f133ecf2b3701dc359f282aa3200fe` |
| ARM64 | `91ce9e9cb9ad41e85ee31c9b3004b305ea86c9ad63ac9b6110f36eef55afc370` | `319efefa96d7f36e9f620988f704e0e9d21ef14410c565e6a3f4545cb0207b18` |

## Compiler receipts

Both original installer SPDX documents contain 17 file entries, seven
with `NOASSERTION`, and one unresolved package entry. Three of the seven
files are the [generated compiler receipts](../../tools/rust-qa/prototype/package.py).
For these exact six files, the technical review supports `NONE` for the
[SPDX 2.3 concluded license](https://spdx.github.io/spdx-spec/v2.3.1/file-information/#85-concluded-license-field)
on the same basis as the [checksum list](../../tools/rust-qa/prototype/msi/inventory.md#portable-documents-in-the-guarded-installer).
They contain factual build records with no separate license identified.
This assessment applies only to these bytes and says nothing about the
programs, dependencies or tools they describe.

The starter records contain hashes, tool versions, flags, the entry
point and import names. The editor records list 162 Cargo units each.
The worker records list 168 on x64 and 171 on ARM64. The fields describe
packages, targets, features, kinds and native library directives. The
only compiler banner is the Rust version and build metadata. There are
no bundled excerpts, diagnostics, license texts or source bodies in
these six JSON files. The bytes matched the original compiler outputs,
portable ZIP entries, MSI build records and SPDX file digests.

| Receipt | x64 SHA-256 | ARM64 SHA-256 |
| --- | --- | --- |
| Starter | `bc85414a8d403a994e2cc31bf341714a1aa5619114b6c8d47384dd6c0e0f37f2` | `e46ee93addb892853bdd3274ffa0728174cd5638e1da2c4b3953a65c62e67a81` |
| Editor | `5fb6bd0745f3ef98473b6a4119fe9aecb2d5678e782cf68eadeb9c1bc2eea0ec` | `0b997763e6a76ccec35b99902f11729a6f797fefc3c2b741e7bd39a78f41983f` |
| Worker | `191b51544bb41aff19dc51850d29ab0d7a39df3f66f23e4ba1fd39afff6354b5` | `b436662343e084a34d25439a3c181d1c99ca82955c6dc70e8a61d46b00e89e0e` |

The historical SPDX files remain unchanged. Bind any future generator
decision to verified inputs and recheck changed content. The three
executables and the notice ZIP in each installer still need their own
conclusions. Keep the [runtime and package review](cargo-notice-review-07e3a7ef.md)
open. This readback does not establish a right to distribute the whole
product or the offline toolchain.

## Repeat the readback

From the repository root use Bash, Python 3.11+, GNU coreutils and
msitools with the [authenticated and extracted inputs](candidate-07e3a7ef-parity.md#prepare-the-private-inputs).
Set `sdk` to the verified original SDK archive. Compare the output with
the tables above. No Windows program runs.

```bash
set -euo pipefail
area=artifacts/rust/prototype/07e3a7efc245916cccf2236985b6cb91d56fd93c/cloud-1219
for arch in x64 arm64; do
  dir="$area/private-rust-msi-$arch"
  if [[ $arch == arm64 ]]; then dir+=-experimental; fi
  (cd "$dir" && sha256sum --strict -c SHA256SUMS)
  msiinfo suminfo "$dir/prototype.msi"
  msiinfo streams "$dir/prototype.msi"
  msiinfo export "$dir/prototype.msi" CustomAction
  msiinfo export "$dir/prototype.msi" File
  msiinfo extract "$dir/prototype.msi" Binary.IfwProcessGuard | sha256sum
done
python3 -IB - "$area" "$sdk" <<'PY'
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

area = Path(sys.argv[1])
sdk = Path(sys.argv[2])
assert sha256(sdk.read_bytes()).hexdigest() == 'bbb8627d4914333b6b4b91e6d1fc94eea96e28349968550248d8da95cfe80ca0'
sources = {'Start-Immich-Folder-Watch': 'prototype-worker/launcher-compiler.json',
           'immich-folder-watch': 'prototype-desktop/compiler.json',
           'immich-folder-watch-worker': 'prototype-worker/build.json'}
for arch, suffix in [('x64', 'x64'), ('arm64', 'arm64-experimental')]:
    directory = area / ('private-rust-msi-' + suffix)
    receipt = json.loads((directory / 'build.json').read_bytes())
    assert receipt['sdkSha256'] == sha256(sdk.read_bytes()).hexdigest()
    with ZipFile(sdk) as archive:
        print(arch, 'wix.exe', sha256(archive.read('tools/net472/' + arch + '/wix.exe')).hexdigest())
    with ZipFile(directory / 'companion.zip') as archive:
        spdx = json.loads(archive.read('installer.spdx.json'))
    files = {Path(f['fileName']).name: f for f in spdx['files']}
    assert len(files) == 17 and sum(f['licenseConcluded'] == 'NOASSERTION' for f in files.values()) == 7
    payload = 'immich-folder-watch-windows-' + arch
    with ZipFile(area / ('windows-payload-' + arch) / (payload + '.zip')) as archive:
        for stem, path in sources.items():
            name = stem + '-compiler.json'
            data = archive.read(payload + '/' + name)
            assert data == (area / ('windows-compiler-' + arch) / path).read_bytes()
            digest = sha256(data).hexdigest()
            assert digest == receipt['files'][name]
            assert files[name]['licenseConcluded'] == 'NOASSERTION'
            assert {'algorithm': 'SHA256', 'checksumValue': digest} in files[name]['checksums']
            print(arch, name, digest, len(json.loads(data).get('compilerUnits', {}).get('units', [])))
PY
```
