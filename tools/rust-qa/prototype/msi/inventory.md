# Files and sources in the Windows test installers

Run the [candidate inventory](inventory.py) on Linux with Python 3.11 or
later, `msiinfo` from msitools and 7-Zip. Use the full Git checkout at the
exact native build revision. Keep the original portable ZIP beside the
directory `message-resource` containing `compiler.json` and
`ImmichFolderWatchMessages.dll`. The verifier reconstructs the generated
WiX XML with Windows CRLF bytes before computing its hash and package UUID.
It checks the platform, product, cabinet, installation destinations and
transaction order. Existing products must be removed after
`InstallInitialize` and before `InstallFinalize`.

## First-party process guard

For a private MSI with a `processGuard` record in `build.json`, use the
corresponding x64 or experimental ARM64 payload and the following command
from the repository root.

```sh
python3 -B tools/rust-qa/prototype/msi/inventory.py \
  "$msi" "$build_receipt" "$portable_zip" "$new_companion_zip" \
  --event-compiler "$message_compiler_json" --process-guard
python3 -B -m unittest discover -s tools/rust-qa/prototype/msi -p 'test_inventory.py'
```

The only `Binary` row must contain `Binary.IfwProcessGuard`. The verifier
compares its bytes with both native DLL digests and applies the
[PE checks](process_guard.py) for the recorded architecture. It checks the
[Rust source](process_guard.rs) and builder against the corresponding Git
blobs. The immediate type 1 action `ObservePrototype` calls
`IfwObserveProcesses` under `Installed OR WIX_UPGRADE_DETECTED`.
The type 19 error `RefuseActivePrototype` must follow under
`(Installed OR WIX_UPGRADE_DETECTED) AND IfwPrototypeOpen`, before
`InstallValidate`. The verifier rejects extra custom actions, alternate
sequences for either action and unexpected embedded streams.

The verifier reads the compiled `Upgrade` rows independently of the WiX XML.
Only earlier versions in the candidate's own upgrade family may populate
`WIX_UPGRADE_DETECTED` for removal. Newer versions and the other architecture
must use their separate detection-only properties. All three properties
must start unset and appear in `SecureCustomProperties` so interactive
installation can carry the UI search results into the elevated transaction.
In both the UI and execute sequences, `FindRelatedProducts` must run
unconditionally before `LaunchConditions`. The latter checks for a newer
installed version and prevents a fresh installation beside the other
architecture. Both actions must precede `ExecuteAction` in the UI sequence
and `ObservePrototype` in the execute sequence, including for a silent upgrade.

The compiled `ProductLanguage` must match the upgrade search language
`1033`. The verifier also requires `MSIRESTARTMANAGERCONTROL` to equal
`DisableShutdown`. This checks the package setting for Restart Manager.
The [process snapshot](process-guard.md) cannot prevent a later launch.
The [inventory tests](test_inventory.py) replace or omit these properties,
insert conflicting duplicates and disable or omit individual steps in
the UI and execute sequences. Each change must prevent companion creation.
Run the focused checks from this directory with
`python3 -B -m unittest test_inventory test_process_guard test_candidate`.

The companion includes both source files under `project/` and the nested
build receipt as `project/process-guard.json`. The SPDX document identifies
the first-party guard and these files as `AGPL-3.0-only`. Only the installed
files and the embedded DLL contribute to the installer verification code.
The event message DLL is a separate installed resource. Inventory checks
alone cannot prove that a live worker blocks an upgrade on Windows.

### Scope of the first-party license evidence

For new companions with a Rust process guard, `projectLicenseEvidence` in
`inventory.json` records the [repository declaration](../../../../README.md#license)
from the exact product revision. The verifier checks the declaration and
compares the Git blob for [LICENSE](../../../../LICENSE) with the installed
text and its reviewed SHA-256. A changed declaration or license text
requires review before generating the companion.

The [message source](../../platform-logs/Messages.mc) contains no license
header. Its file conclusion uses the repository declaration and the exact
source hash. The [native resource check](../../platform-logs/build_message_dll.py)
requires one non-executable resource section, a single message table,
no imports and no entry point. The verifier also binds the installed bytes
to the native compiler receipt and the matching architecture's reviewed DLL.
The [original payloads at b97c7ae0](../../../../docs/rust/candidate-artifacts.md#background-startup-control-at-b97c7ae0)
provide these SHA-256 values.

| Input | SHA-256 |
|---|---|
| `Messages.mc` | `98e6addd39ecf7b92874f11df2950f0b398a43f6ec919a7cc41502ce0a256d5e` |
| x64 resource DLL | `1570b4fb61b2e627c206789240e999ca5ec71793af364b0447265e36aae0eb54` |
| Experimental ARM64 resource DLL | `6e9ef97d7e2f595d319e0e607472ef5a3d805e401c6a3dd5523f1e10b349f82e` |

With these inputs the two message files and the four guard entries have
`AGPL-3.0-only` conclusions. A different resource image cannot inherit the
source conclusion.

### Portable documents in the guarded installer

The verifier reconstructs four additional files for each architecture.
Compare `projectLicenseEvidence.documentSha256` with the cabinet hashes in
`inventory.json` and the file records in `installer.spdx.json`. These
[SPDX 2.3 file conclusions](https://spdx.github.io/spdx-spec/v2.3.1/file-information/#85-concluded-license-field)
require the exact bytes below.

| File | Conclusion | Evidence |
|---|---|---|
| `README.md` | `AGPL-3.0-only` | The [project guide](../../../../docs/rust/prototype.md) at the compiler revision, with repository links resolved to that same commit and the experimental paragraph only on ARM64. The repository declaration covers this project-authored guide. |
| `LICENSE` | `LicenseRef-FSF-Verbatim` | The FSF permits verbatim copies of the [license document](../../../../LICENSE#L4-L6) and disallows changes to it. The exact permission appears in `hasExtractedLicensingInfos`. The AGPL terms in the document govern the application. |
| `REVISION.txt` | `NONE` | The complete Git object ID and a line feed. |
| `SHA256SUMS` | `NONE` | The ten other portable file names in sorted order, their actual SHA-256 digests and line feeds. The separate message DLL and embedded guard are outside the portable ZIP. |

The two machine-generated lists contain only facts with no separate
license. This conclusion covers neither the files they identify nor a
list containing added text. A stale guide, a modified license, a different
commit or a missing checksum prevents companion creation.

### LLVM-MinGW application records

For a new private candidate, `build.json` must identify the editor and
worker by `applicationTarget` (`x86_64-pc-windows-gnullvm` or
`aarch64-pc-windows-gnullvm`). The native starter, guard and event DLL
retain the corresponding `*-pc-windows-msvc` in `target`. The
[candidate builder](candidate.py) verifies the two application receipts,
their PE import tables, replay hashes and [pinned link inputs](../gnullvm-inputs.json).
The starter must match the [independent build](rebuild-imports.md) using
only generated Kernel32 and User32 imports. No Visual C++ prompt or
Shell32 import belongs to that starter.

After checking the actual cabinet, [application_licenses.py](application_licenses.py)
records seven installed digests under `projectLicenseEvidence.applications`.
It rechecks the Git starter source, the Rust MIT attribution and permission,
the format of the three generated compiler records and the native notices
against the portable SPDX. The starter receives `AGPL-3.0-only`. The
three compiler records receive `NONE` as generated facts, each associated
with its executable by `DOCUMENTATION_OF`. The installer declares
`AGPL-3.0-only` for the project. Its overall conclusion and complete list
of licenses found in files remain `NOASSERTION`.

For the [paired 35097ab0 review](../../../../docs/rust/msi-llvm-review.md)
keep the original three open file records. Recheck the cabinet before
running the additional observers. Check the indexed
[division notice](../../../../docs/rust/windows-division-notice.txt)
in both x64 copies. Keep the separate file with the older x64 pair.
The [package check](installer_terms.py) verifies the twelve installed
files, non-installed guard and four companion-only records separately.

| Installed file | Evidence to retain |
|---|---|
| `immich-folder-watch.exe` | Five original Noto fonts and their `OFL-1.1` notices, project icon, both exact MIT shaders, Windows inputs and selected runtime terms. Review the retained graphics and font processing contributions. |
| `immich-folder-watch-worker.exe` | Complete RFC 7932 dictionary and offset, SQLite and ring member comparisons, Rust and native terms. The dictionary words grant no permission. Review generated bindings and the exact terms of linked code. |
| `third-party-notices.zip` | Original hashes and all 96 runtime source associations. Check the IETF Trust reference and full ABNF grant. Keep member decisions distinct from rights in the templates, explanatory texts and complete collection. |

Run these checks at the exact candidate revision on Linux, using the
private payload and linked directories downloaded from the same run.
The commands reconstruct each companion and compare the complete ZIP
before checking its open records. Set `artifacts` to the parent of the
extracted artifact directories. Keep ARM64 experimental. See the
[verified digests](../../../../docs/rust/candidate-artifacts.md#division-credits-at-35097ab0)
for the current pair.

```sh
set -eu
: "${artifacts:?set artifacts to the extracted run directory}"
work=$(mktemp -d)
for arch in x64 arm64; do
  suffix=$arch
  if [ "$arch" = arm64 ]; then suffix=arm64-experimental; fi
  payload="$artifacts/windows-payload-$arch"
  linked="$artifacts/private-rust-msi-$suffix"
  python3 -B tools/rust-qa/prototype/msi/inventory.py \
    "$linked/prototype.msi" "$linked/build.json" \
    "$payload/immich-folder-watch-windows-$arch.zip" "$work/$arch.zip" \
    --event-compiler "$payload/message-resource/compiler.json" --process-guard
  cmp "$work/$arch.zip" "$linked/companion.zip"
  unzip -p "$work/$arch.zip" installer.spdx.json | jq -e '
    (.files | length) == 17 and
    ([.files[] | select(.licenseConcluded == "NOASSERTION")] | length) == 3 and
    .packages[0].licenseDeclared == "AGPL-3.0-only" and
    .packages[0].licenseConcluded == "NOASSERTION"'
done
```

Run the [four-target notice comparison](../offline/notice-inventory.md)
on the authenticated package set. The verifier chooses the review by
the SHA-256 of [inventory.py](inventory.py) at the package commit.
Review changes before updating [notice_inventory.py](../offline/notice_inventory.py).

```sh
python3 -B -m unittest discover -s tools/rust-qa/prototype/msi
python3 -B -m unittest discover -s tools/rust-qa/prototype/offline -p test_notice_inventory.py
```

### Earlier MSVC installers

Use the original revision's candidate builder and inventory script to
reproduce an archived companion. At `0caf8165` the original companions
report seven open files and one open installer package. The separate
[supplemental review](../../../../docs/rust/msi-license-0caf8165.md)
reduces the open files to three using the original binaries. Neither
review transfers a grant to a replacement binary. Older packages such
as the excluded `56a25007` have eleven open file records. The historical
WiX Util comparison below retains its original conclusions.

### WiX as a build input

The [Windows workflow](../../../../.github/workflows/rust-candidate-windows.yaml)
builds the [private compiler](../../../../docs/rust/wix-sdk-build.md#full-and-reduced-sdk-checks)
from source. Historical runs through `07e3a7ef` used the precompiled
[WiX SDK 6.0.2](https://api.nuget.org/v3-flatcontainer/wixtoolset.sdk/6.0.2/wixtoolset.sdk.6.0.2.nupkg).
The following readback used the SDK pinned by [build.py](build.py) at
`e9e9e457`. To repeat with a local copy, set `wix` to that NuGet archive.

```bash
set -euo pipefail
sha256sum "$wix"
unzip -p "$wix" WixToolset.Sdk.nuspec | sha256sum
unzip -p "$wix" OSMFEULA.txt | sha256sum
```

| Input | SHA-256 |
|---|---|
| SDK archive | `bbb8627d4914333b6b4b91e6d1fc94eea96e28349968550248d8da95cfe80ca0` |
| NuGet metadata | `7e20e5d50f2bab8443c92c11429c247ea7e935d8c216d3d1def6c32f9f52cbaf` |
| Binary agreement | `d7383eccaa4f11f856ce5767864315265f164f85f03e50a5be8cf1e7da302996` |

The metadata requires license acceptance. The packaged agreement matches
[the upstream agreement](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt)
at the declared source commit after conversion to CRLF. Sections 1–2 exempt
non-revenue-generating use and users paying separate support or maintenance
fees to the maintainers. The archive cannot establish the operator's fee
status. Sections 3–4 retain the [MS-RL terms](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/LICENSE.TXT)
for WiX code. Under section 3 of MS-RL, distributing files containing
WiX code requires their sources, the license and preservation of notices.

The guarded MSI embeds the Rust action and excludes the WiX Util DLL.
The [offline build medium](offline-msi.md#prepare-on-linux) contains the SDK
itself. Keep it private. Do not infer permission to redistribute that medium
or the older Util installers from the current product inventory.

### Private pair at 77569b9f

The local comparison used the final MSI, linked output and payload archives
for each architecture from [run 49057694082](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49057694082)
at `77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e`. All six archive SHA-256
values matched the retained Actions digest record. Both final 0.2.1948
packages contained the original linked MSI and build receipt byte for byte.

| Target | MSI SHA-256 | Embedded guard SHA-256 |
|---|---|---|
| x64 | `dddad1ebb502ba5a7a04de39d2ae3803ab03faa85c19eb9f78692c53c6523cf7` | `4eae4154cf01481a9766a5321586518693f133ecf2b3701dc359f282aa3200fe` |
| ARM64 experimental | `b85edb400992eabaf9dc41aee18b0df794b5297f827efb64f018abefd67055fb` | `319efefa96d7f36e9f620988f704e0e9d21ef14410c565e6a3f4545cb0207b18` |

Reading the Compound streams and tables directly with Python `olefile`
identified one 2,560-byte `Binary.IfwProcessGuard` per MSI. The only other
non-table streams were the cabinet and summary information. The two custom
actions matched the guard and refusal above. Both packages searched for
related products at sequence 25 before launch conditions at 100, UI
execution at 1300 and process observation at 1398. The refusal at 1399
preceded validation at 1400. Removal at 1501 followed initialization at 1500.
The additional table checks passed on both archived packages. Both had
`ProductLanguage=1033` and `MSIRESTARTMANAGERCONTROL=DisableShutdown`.
The condition was empty for `ExecuteAction` in `InstallUISequence` and for
`InstallValidate`, `InstallInitialize`, `RemoveExistingProducts` and
`InstallFinalize` in `InstallExecuteSequence`. `InstallFinalize` ran at 6600.
The comparison used the decoded Compound tables and verified the embedded
guard and companion inputs against each original build receipt.

The [independent Linux x64 link](process-guard.md#independent-x64-link-on-linux)
reproduced the exact x64 DLL using the pinned compiler and SDK inputs.

All 12 cabinet members extracted with 7-Zip matched their inventory hashes,
the 11 portable inputs and the native message resource. The portable SPDX
documents matched the installed notices. Both installer SPDX documents
matched the regenerated manifests. Neither installer carried a WiX Util
action and neither companion listed the former WiX source package. The
WiX SDK remains a build input. In each installer SPDX document the package
and 13 of the 17 file entries retain `NOASSERTION` for `licenseConcluded`.
These cover the installed files and the message source. This comparison
does not determine their license terms, establish object provenance for
the portable executables or reproduce the complete installer independently.

## Earlier installers with the WiX Util extension

The [linked-input comparison](linked-inputs.md) traces the historical
installer DLL to the WiX build and identifies unresolved library and
licensing evidence. This includes the private 0.2.1932 packages. Their
ARM64 custom action is `Binary.Wix4UtilCA_A64` from `wix-ir/utilca.dll`.
The x64 action is `Binary.Wix4UtilCA_X64` from `wix-ir/utilca.dll-1`.
Both are in the same pinned Util extension. The [WiX library comparison](linked-inputs.md)
covers both architectures. The UCRT comparison below covers x64 only.

The MSI contains the portable programs and a WiX custom-action DLL. Windows
Installer runs that DLL from the MSI's `Binary` table when checking for active
applications. On packages with the Rust event source, the cabinet also contains
`ImmichFolderWatchMessages.dll`. The two DLLs serve different purposes and
come from different source trees.

Run the following command on Linux with Python 3.11 or later, `msiinfo`
(msitools), 7-Zip, this Git checkout and the original native build inputs.
Use the `prototype.msi` and `build.json` exported together by the local
Windows guest. The current portable ZIP includes `portable.spdx.json`.

```sh
python3 -B tools/rust-qa/prototype/msi/inventory.py \
  "$msi" "$build_receipt" "$portable_zip" "$wix_util_nupkg" \
  "$wix_source_tar_gz" "$new_companion_zip" --event-compiler "$message_compiler_json"
```

Supply the original `WixToolset.Util.wixext` 6.0.2 NuGet package and the
upstream source archive with SHA-256
`9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30`.
The original Windows message-resource compiler supplied its own `compiler.json`
beside the DLL. Omit `--event-compiler` for an installer without that DLL
whose portable ZIP already contains its SPDX. Earlier private installers
through `585aef44` have no portable SPDX. Their cabinet and custom-action
bytes can be compared separately. [Pinned WiX source archive](https://codeload.github.com/wixtoolset/wix/tar.gz/b3f340393117094a75ea8ced77f2357e4aa095e7)

The verifier opens the MSI database, resolves the File table through its
components and directories, and reads every original from the embedded cabinet.
It checks the size, SHA-256 and exact member set. It also reads the installer
stream for the selected architecture, compares it byte for byte with the image in the
NuGet extension and records the invoked entry points.

The resulting ZIP is a detached companion to that exact MSI. It contains
`installer.spdx.json`, the original portable SPDX, WiX's source archive,
license and binary package terms, and the per-file record `inventory.json`.
For an MSI with the event provider it also includes the original message
source and compiler receipt. The installer SPDX identifies the portable
inventory by its document namespace and checksum. The source SPDX declaration
for WiX follows its pinned repository license. The final linked-library and
distribution review of the custom-action DLL remains open.
[WiX license](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/LICENSE.TXT)

## Linked inputs in the 6.0.2 custom action

The original WiX release includes `x64/utilca.pdb` inside the nested
`wix-pdbs.1.0.0.zip` in `artifacts.zip`. Its SHA-256 is
`838a7576af8a2330eefd3c3da8e0d1f9f19c7e360d29ac9eb834d75cc445ea2e`.
The PDB identifier and age match the CodeView record in the actual MSI stream,
and all seven section headers match the DLL. The three actions recorded in the
MSI resolve to code in `CheckReboot.obj` and `CloseApps.obj`.
[WiX 6.0.2 release](https://github.com/wixtoolset/wix/releases/tag/v6.0.2)

The PDB identifies WcaUtil, DUtil, the static MSVC and Universal CRT libraries
and SDK inputs used by the WiX build (MSVC 14.44.35207, SDK 10.0.26100.0).
Its source checksums match 130 files in the original WiX source archive after
conversion to Windows line endings. Of the 4,573 section contributions, 4,501
lie entirely in file-backed bytes, 71 describe zero-initialized memory, and
one spans their boundary. The linker also contributed debug metadata to
`.rdata`. The package inventory retains the per-file
license conclusion `NOASSERTION` pending the review of the linked inputs.
See `artifacts/rust/prototype/cb1668f/checks/wix-util-symbols/verified.json`
(SHA-256 `d09ffa10d2c7e3200c73e6f3203c112bcf256a72b1d700172babc895a820746e`).

## Compare the x64 UCRT and count outstanding data

Run the [read-only comparison](ucrt_inputs.py) with the Util NuGet package,
the x64 PDB above and `sdk/Lib/10.0.26100.0/ucrt/x64/libucrt.lib` from the
private `6dc7046` Windows build kit. It checks all three SHA-256 values
and the action image before comparing the PDB and COFF sections.

```sh
python3 -B tools/rust-qa/prototype/msi/ucrt_inputs.py \
  "$wix_util_nupkg" "$x64_utilca_pdb" "$x64_libucrt_lib"
python3 -B -m unittest discover -s tools/rust-qa/prototype/msi -p 'test_*inputs.py'
```

The local library has SHA-256
`c3a20426b5142bfd0848468a3b95c47440759f0391ef2764e5020672811803cb`.
The original code comparison before the additional alias and data
checks produced a JSON line including LF with SHA-256
`96771f9bb1ac7bcd98168cdcee705c5c31ec079d09cbbc216865948c69f477f2`.
The extended comparison with the same three inputs produced SHA-256
`1cbb997ecb253f12ca17bc23d74cab4ba0c2e4be981873a280ae12b37b059773`.
All 161 member paths matched. Of 357 UCRT code contributions, 284 matched
by bytes and 61 required a function symbol to resolve a tie. The
[CodeView comparison](ucrt_codeview.py) resolved six more using the
procedure name, scope and size in the owning PDB module. Both COFF debug
relocations for that procedure must identify the same function at the
start of a matching code section. See `resolvedByCodeView` for the six
choices. The comparison covered 63,977 of the 70,529 bytes in the 351
matches, excluding four bytes per code relocation.

Five addresses still have multiple matching procedures. For each address,
`equivalentCandidates` compares the original, unmasked code and every
COFF relocation record across **all** byte candidates in the same object.
Every candidate has the same code and relocation table as its peers.
The linked DLL matches 254 of the 270 bytes outside the four relocation
fields. These observations remain separate from the 351 unique matches.

| Text offset | Code bytes | Byte candidates | Scoped procedures | Relocations per candidate |
| ---: | ---: | ---: | ---: | ---: |
| 192204 | 182 | 8 | 2 | 2 |
| 198956 | 65 | 2 | 2 | 2 |
| 199696 | 3 | 5 | 5 | 0 |
| 245648 | 10 | 2 | 2 | 0 |
| 245664 | 10 | 2 | 2 | 0 |

For each address, `matchingLineBlocks` checks the same set of scoped
procedure names and the same source paths and line records, including
duplicate blocks. Sorting or taking the first record cannot establish
which section supplied the linked bytes. At 192204 the two source file
hashes differ despite the matching line records. The other four addresses
have matching source file hashes. All five remain in `unresolvedText`.

At offset 188916, `output.obj` has a 1,397-byte contribution. The same
procedure in local COFF section 1530 has 1,408 bytes. Both line tables
reference `minkernel/crts/ucrt/inc/corecrt_internal_stdio_output.h` with
49 entries each. The PDB records compiler backend `19.38.33140.100` and
the local object records `19.38.33145.100`. Their SHA-256 checksums for
that header also differ. See `lineFiles` in the unresolved record. These
differences establish that the build inputs differ. They do not isolate
the cause of the size change.

The [x64 data comparison](ucrt_data.py) found 539 complete UCRT
`.rdata` contributions covering 19,020 bytes and 18 `.data` contributions
covering 1,869 bytes. Each PDB range lies entirely in the file and matches
exactly one whole non-code COFF section in the named library member.
The section names agree and the PDB flags have only the additional
`0x2000` bit. The check excludes all-zero sections, COFF relocations,
PE loader fixups touching the range and repeated use of a section.
`ucrtDataMatches` records the member, section number, offset in the DLL
section, length and SHA-256. These are byte comparisons with the local
library. The exact inputs of the WiX build remain unconfirmed.

The remaining PDB counts appear in `unverifiedData`. Zero-filled memory
has no corresponding bytes in the file.

| Library | Section | Contributions | File bytes | Zero-filled bytes |
| --- | --- | ---: | ---: | ---: |
| DUtil | `.rdata` | 354 | 13,475 | 0 |
| DUtil | `.data` | 9 | 4 | 552 |
| WcaUtil | `.rdata` | 165 | 5,752 | 0 |
| WcaUtil | `.data` | 9 | 40 | 4,133 |
| UCRT | `.rdata` | 155 | 11,968 | 0 |
| UCRT | `.data` | 46 | 520 | 2,403 |
| UCRT | `.fptable` | 1 | 256 | 0 |

A successful run reports the open matches in `unresolvedText`. Exact
Microsoft inputs, relocation values, data and redistribution terms still
require review. The installer action retains `NOASSERTION`.
