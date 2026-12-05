# SPDX inventories for the combined native development build

The combined RW-02 build produces one SPDX 2.3 JSON document per native target. Each document describes the development executable measured on that runner, the Cargo sources that actually compiled, the five embedded fonts and the audited native and protocol inputs. The generator runs offline with Python 3.11+ and Git. The SBOM uses the native source commit time for its reproducible timestamp. Its creation record identifies the generator, source-notice audit, Cargo-unit verifier, font reader and historical review pin by SHA-256. [Generator](../../tools/rust-qa/combined-profile/sbom.py) · [Native build evidence](rw02-combined-profile.md) · [SPDX package fields](https://spdx.github.io/spdx-spec/v2.3.1/package-information/)

The separate Windows x64 WARP measurement has its own compiler, source
and notice evidence. [Measured renderer dependencies at 3b488ca](rw02-gui-dependencies.md#windows-x64-warp-renderer-inputs-at-3b488ca).

## Generate and check

Run from the repository root with the native source commit available in Git.
The following commands generate the corrected Ubuntu x64 document from the
source-matched original ZIP. The first audit uses the local checked Cargo
archives and the three reconstructed GUI source directories. The optional
`--source-inventory PATH` accepts an already generated supplemental
`inventory.json` with the exact checked canonical digest. A native run
using the revised source inventory supplies it directly. [Native inputs](rw02-native-gui.md#native-follow-up-at-7517e3b) and [notice bundles](rw02-combined-notices.md).

```sh
revision=7517e3b6be84645bc0d40603750b003dd5792104
target=x86_64-unknown-linux-gnu
archive=artifacts/rust/hosted-desktop-storage/45047460092/linux-x64.zip
digest=afd05f889c75c40f2a1f3cebc9f413c9fc48c488160f1fa1f0f45bd68e0f8b6c
output=artifacts/rust/combined-profile/qualified-notices-7517e3b/first/linux-x64.spdx.json
python3 -B tools/rust-qa/combined-profile/sbom.py "$target" \
  --revision "$revision" --input "$archive" --archive-sha256 "$digest" --output "$output"
python3 -B tools/rust-qa/combined-profile/test_sbom.py --target "$target" \
  --revision "$revision" --input "$archive" --archive-sha256 "$digest" --document "$output"
```

For an existing native combined run directory containing `result.json`, pass that directory to `--input` and omit `--archive-sha256`. Both paths authenticate the same input schema and emit identical content. ZIP mode verifies the published digest before accessing the archive. Directory mode trusts the supplied runner receipt for the measured executable hash. Both modes verify every indexed output, the revision's source witnesses, the canonical source inventory, the target graph and the original notice files. The checker rebuilds the host/target compiler units and link directives from the original Cargo JSON log. [Combined source review](../../tools/rust-qa/combined-profile/review.json) · [Compiler verification](../../tools/rust-qa/combined-profile/units.py)

The stand-alone command `python3 -B tools/rust-qa/combined-profile/test_sbom.py` exercises seven small offline controls. Supplying a native input also exercises its package, build-role, link, font, license and platform assertions, both forms of inventory tampering, altered compiler-unit ownership, wrong source revision and wrong target. The optional `--schema PATH` on this test command uses the locally installed Python `jsonschema` validator and checks the schema file's SHA-256 first. The pinned official SPDX 2.3.1 schema digest is `4126dc29f15e92feec92e9622f4939131ad58b125d6f578aa93e980a6e6f3212`. [Test controls](../../tools/rust-qa/combined-profile/test_sbom.py) · [Official JSON schema](https://raw.githubusercontent.com/spdx/spdx-spec/v2.3.1/schemas/spdx-schema.json)

## Native x64 development builds at `9bada23`

The standalone assessment witnesses the `ifw-http` manifest and its sources for
its transport review. Its executable links its own transport. The SPDX and
notice generators verify the witnessed Git blobs and include precisely the
Cargo packages present in the native compiler log. A compiled `ifw-http`
receives the repository license and the hash of its own manifest. An unexpected
uncompiled first-party manifest stops report generation. [Graph selection](../../tools/rust-qa/combined-profile/graphs.py) · [Compiler checks](../../tools/rust-qa/combined-profile/test_sbom.py).

On Linux x64 and Windows x64, the original generator at
`9bada23ad51689aae294893df9334efcd113e498` refused the
`ifw-http` manifest. The corrected documents passed the pinned SPDX 2.3.1
schema and reproduced byte for byte with their notice ZIPs. Both standalone
receipts verify 159 Git sources, including the 17 transport witnesses.
The Linux receipt verifies 29 native outputs. The Windows receipt verifies 23.
The portable desktop and worker remain separate deliverables under the
[product acceptance criteria](acceptance.md).

| Native development build | Compiled Cargo packages | SPDX packages / relationships | Notice ZIP entries |
| --- | ---: | ---: | ---: |
| Linux x64 standalone combined | 338 | 447 / 1,067 | 1,805 |
| Windows x64 standalone combined | 250 | 258 / 615 | 1,517 |
| Windows x64 ordinary editor and combined | 255 | 294 / 692 | 1,537 |

The native Linux build ran the SQLite, YAML, drawing and transport tests,
the five legacy upload cases, Clippy and the offline relink. Its 403 compiler
units identified all 338 Cargo packages in both the SPDX and notice manifest.
Generating the SPDX document from the native directory and from its receipt ZIP
reproduced SHA-256 `b4cefeaa19296fbf12a03caeecff075a1d6fad3206b7cc0722e65415fc2d4052`.
The notice ZIP reproduced SHA-256 `cf3206a3699ef86d27802916e234f591d34d7a75ef34f9a93e0f2d3c7eceaa8e`.
The inputs and checked outputs are recorded in
`artifacts/rust/prototype/9bada23/component-reports/linux-x64/verified.json`.

The two Windows SPDX SHA-256 values are `6ce19ae93ed3368e09e4a8b65faeef90684cfd78ec0b88a60a97a36573674fc5`
and `594e3cca685da3ed419d1b55a29a0c9d35555a0e49c680f7fc54cfc819b4c2c6`, respectively.
The Windows input and output checks are retained in
`artifacts/rust/prototype/9bada23/windows-sbom/{inputs-verified,verified}.json`.
[Windows compiler archives](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47049156412).

## Evidence and interpretation

- A version-qualified Cargo entry represents a compiler input. Its comment records each observed target, kind and feature group and any build-script link directives. Explicit Cargo build dependencies and host-only components such as procedural macros use `BUILD_DEPENDENCY_OF`. Other Cargo edges describe normal dependencies. The document associates the executable with its source using `GENERATED_FROM`. Actual executable and installed-file contents require separate evidence. [SPDX relationships](https://spdx.github.io/spdx-spec/v2.3.1/relationships-between-SPDX-elements/)
- Unmodified registry sources carry their archive checksum and download location. Filtered base64 and the reconstructed egui, epaint and unicode-bidi entries identify the original archive and the actual compiler tree separately in `sourceInfo`. Each external package links its retained native and shader input paths to their hashes. These include build fixtures, tests and examples. Windows source entries retain the architecture-specific Microsoft import-library hash. The PE dependency observation identifies DLL names. Installed DLL bytes, modules loaded later and the separate import reconstruction have their own evidence. [Source filtering](rw02-yaml.md) · [Windows import reconstruction](rw02-windows-imports.md)
- The five font entries use `DATA_FILE_OF`, pinned font and OFL hashes, original copyright, version and trademark records. The build's drawing smoke and reviewed embedding functions establish the source path into the executable. The original runner retained its executable hash. It did not archive the executable for a new scan. SQLite's source ID, static-link directive and reviewed amalgamation establish its own SHA-256 and `blessing` entry alongside the MIT-licensed Rust bindings. [Font evidence](rw02-gui-dependencies.md) · [SQLite dedication](https://www.sqlite.org/copyright.html) · [SPDX blessing](https://spdx.org/licenses/blessing.html)
- Each external entry preserves the original Cargo declaration, the selected top-level license branch and the original and supplemental notice hashes. Legacy Cargo `/` alternatives have an SPDX `OR` expression. The concluded expressions retain applicable Chromium, tiny-skia, Unicode and Khronos terms. The SPIR-V grammar declares MIT and carries the Khronos standards advisory present in the supplemental license. Its full text matches `MIT-Khronos-old`. The ring entry retains the ISC and Apache grants and all six notices including BoringSSL, Fiat and embedded once_cell. The 996-byte inherited redistribution notice of granit-parser is a document-local `LicenseRef` with its exact original text, verified against the crate's `LICENSE` digest. Its four additional inherited notices remain identified individually. [GUI and native license review](rw02-gui-dependencies.md) · [Storage license review](rw02-storage-inputs.md) · [SPIR-V grammar declaration](https://github.com/KhronosGroup/SPIRV-Headers/blob/04f10f650d514df88b76d25e83db360142c7b174/include/spirv/unified1/spirv.core.grammar.json) · [SPDX Khronos license](https://spdx.org/licenses/MIT-Khronos-old.html) · [SPDX extracted licensing information](https://spdx.github.io/spdx-spec/v2.3.1/other-licensing-information-detected/)
- Each Linux document identifies 101 individual retained Wayland XML inputs. Their conclusions are 60 MIT, 18 LGPL-2.1-or-later, 12 HPND-sell-variant, ten MIT-CMU and one BSD-3-Clause. Three normalized bodies cover the 70 untagged embedded grants and match the official MIT and HPND templates. The historical Weston fullscreen-shell XML uses its separately authenticated COPYING notice. The source entry for wayland-client’s core XML identifies both generation calls in its crate. Tagged XMLs identify their full original REUSE text by path and digest. [Wayland source history](rw02-gui-dependencies.md#locked-assessment-and-additional-rights-holders) · [MIT matching template](https://github.com/spdx/license-list-data/blob/v3.29.0/template/MIT.template.txt) · [HPND matching template](https://github.com/spdx/license-list-data/blob/v3.29.0/template/HPND-sell-variant.template.txt)

## Corrected source-bound standalone documents

The native build at `7517e3b` authenticates the historical inventory. A
second pinned digest authenticates the newly qualified source records.
Packages with reviewed file-local attributions carry hashes, source paths
and exact byte ranges. Their aggregate `licenseConcluded` stays
`NOASSERTION` where a top-level selection would obscure possible per-file
terms. The inherited granit-parser LICENSE has its own source entry.
Ring also records its architecture table and generator-to-output map for
the individual target. The two XML macro calls, full REUSE references,
four target checks and all files in each matching notice archive were
checked separately. [Qualified source evidence](rw02-combined-notices.md).

| Target | SPDX packages | Relationships | Corrected SPDX SHA-256 |
| --- | ---: | ---: | --- |
| Linux x64 | 446 | 1,063 | `0a96a483f2a0f9ef0de29fe8cf2fc4239f912bd274e66b7b275f2cee57391a07` |
| Linux ARM64 | 445 | 1,063 | `ec6fe66801df44f4582c3e0055f2c109ebe13d069dc5037231e60c109705205e` |
| Windows x64 | 258 | 615 | `8b41e52cb0ee753826d7c9f829ebc18ddbf3e980b1bb701e7abf7e5073d58d09` |
| Windows ARM64 | 257 | 614 | `19259e747ed17fd541a1ea0813867e90372645f5a077e205a0deae91c4032a8c` |

All four passed the pinned SPDX 2.3.1 schema, SPDX reference checks and
target-specific readback. Historic checksums below still identify the
original documents, which missed the core XML, REUSE texts and file-local
source notices. The installed product package has a separate acceptance
gate. [Acceptance record](acceptance.md).

## Verified historical outputs

On 2026-11-22 all four complete a66e045 desktop ZIPs passed checksum validation. Each historical SBOM passed the official JSON schema, internal SPDX identifier and license reference checks, and the target-specific controls. Two independent CLI invocations produced byte-identical outputs on each target. Reusing the extracted native run directory reproduced each archived result. The retained files are under `artifacts/rust/combined-sbom/45034293002/`.

| Native target | Cargo packages | Units | Host-only packages | SPDX packages | Relationships | SPDX JSON SHA-256 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| x86_64-unknown-linux-gnu | 337 | 402 | 41 | 444 | 1,061 | `c426e12d5869033492b553de86a4403d1839a17a98a11a0575700c559fee32e9` |
| aarch64-unknown-linux-gnu | 336 | 401 | 41 | 443 | 1,061 | `8e6704eed05b62eb57404902437384808fb995aa531dad1f0e9c7e4bf4b063a8` |
| x86_64-pc-windows-msvc | 250 | 281 | 28 | 257 | 614 | `346dc11a475c10e49ac2a72d386d1a84fd8a1ecb241637000efec20f4d2232a0` |
| aarch64-pc-windows-msvc | 249 | 280 | 28 | 256 | 613 | `7602dd020bc501f1e40f0cdd7a878c31609737624e23e7edb2947377456ac959` |

The product packaging gate separately requires the exact built and installed product, its corresponding sources, bundled notices, relink materials and a package-level SBOM. [Rust acceptance record](acceptance.md)

## Inventories generated on all four native runners

At `7517e3b6be84645bc0d40603750b003dd5792104` each runner generated its
own SPDX document and included it with the compiler evidence. After download,
the published digest of each complete ZIP and every member CRC passed.
Local generation from each native receipt reproduced the uploaded document
byte-for-byte. All four passed the pinned SPDX 2.3.1 schema, compiler-unit,
notice, font and target checks, including the altered-inventory controls.
Each document is the `combined-profile/sboms/<target>.spdx.json` member of
its native archive. [Actions archives](rw02-native-gui.md#native-follow-up-at-7517e3b).

| Native target | Compiled Cargo packages | SPDX packages | Relationships | Uploaded and reproduced SPDX SHA-256 |
| --- | ---: | ---: | ---: | --- |
| Linux x64 | 337 | 444 | 1,061 | `1209cfbc5715bf233f9631f1b714efd9d7d5bc64eafeffb5deecd882e531c357` |
| Linux ARM64 | 336 | 443 | 1,061 | `1e6bda9e7e22d7ed344d06fd432f88797f7f9275c9b0f6a2085a734d2f62930c` |
| Windows x64 | 250 | 257 | 614 | `cf9c45d0692f00db34ad87ba55ffc8277d81334162414dd819c6c7df657a8519` |
| Windows ARM64 | 249 | 256 | 613 | `4e04407310d8a5ed0764214e65b695d323e7a6827620d451696741e0dc4cd3e8` |

## Fedora x64 AccessKit Unix source at f47753b

The Fedora x64 SPDX document for `f47753b` has SHA-256
`d873b8dd5f34105e78f685e25e77bf8a436a3b618b71e48fb0c293093650749d`.
Its 447 packages and 1,067 relationships passed the SPDX 2.3.1 schema.
All package license declarations, conclusions, extracted grants and
relationships matched the stock-source Fedora document at `a4d967d`.
The `accesskit_unix 0.24.1` package's `sourceInfo` identifies the
original registry archive and upstream revision, both before/after module
hashes, the patch, its source review and the reconstructor. It records the
actual release library and the rustc dependency file that named both
modified modules. The package uses `NOASSERTION` for the download location
of the modified source. The native verifier also checked the original
Git witnesses for the patch, review and reconstructor.
[Native compiler evidence](rw02-combined-profile.md#linux-accessibility-adapter-in-the-combined-profile) ·
[Original grants](rw02-combined-notices.md#accesskit-unix-attributions-on-fedora-x64)

## Font bytes in both ordinary Fedora x64 executables at 7caa663

The ordinary build produced two executables. Each contained exactly one
complete copy of every reviewed font file in its read-only `PT_LOAD`
segment at program header index 2. The table gives decimal byte offsets
from the start of each original ELF. The scan checked every readable,
non-writable load segment, restricted each search to its file-backed
bytes, and excluded any file range also mapped writable. It counted zero
missing fonts and zero duplicate copies across the ten image/font pairs.
[ELF verifier](../../tools/rust-qa/combined-profile/ordinary/elf_fonts.py)

| Original OFL-1.1 font | Bytes | ifw-combined-assessment offset | native-gui-assessment offset |
| --- | ---: | ---: | ---: |
| NotoSans-Regular.ttf | 569208 | 1137001 | 19638324 |
| NotoSansMono-Regular.ttf | 512836 | 1706218 | 20207541 |
| NotoSansArabic-Regular.ttf | 240456 | 2898476 | 2883737 |
| NotoSansCJKjp-Regular.otf | 16467736 | 3138932 | 3124193 |
| NotoSansSymbols2-Regular.ttf | 656852 | 2241605 | 2226866 |

The combined executable had SHA-256
`30e3f8ed1907181d89b39e0c42b5dd012171f13e0be521beaa49620fa71c967b`
and the editor had
`283448bf1f3764f57afd1c597f6eb82df7030b11ce843923bfde11b852af9020`.
Both matched the original `native.json`. The verifier reuses the SPDX
font reader to authenticate each original file, source URL and applicable
OFL notice against the reviewed inventory. The JSON report includes the
individual SHA-256 values of font and notice files plus every match in
each ELF. Its SHA-256 was
`6cb74428166223feb22b8e93c715ba18dad130163c9bc502ed181d9b2f3a4343`.
These offsets support the ten font-to-executable `DATA_FILE_OF` links.
The ordinary build's other compiled dependencies need separate
per-executable attribution. [Native build](rw02-combined-profile.md) ·
[Format and identity tests](../../tools/rust-qa/combined-profile/ordinary/test_elf_fonts.py)

Reproduce the inspection with the original offline font cache and
combined-profile inventory. The command reads both executables as files.

```sh
python3 -IB tools/rust-qa/combined-profile/ordinary/elf_fonts.py \
  artifacts/rust/combined-profile/ordinary-native-linux-x64-01 \
  --native-sha256 75ac38ddf79ba74831ac9bcaafa3247ab4cbad83add8da7c6aa0e5a9a95c42c5 \
  --inventory artifacts/rust/combined-profile/runs/windows-startup-source-review-01/inventory.json
```

## Ordinary Ubuntu editor and combined executable at 2980ed1

The [offline generator](../../tools/rust-qa/combined-profile/ordinary/sbom_ordinary.py) produced one SPDX 2.3 document and original notice bundle from each [native Ubuntu archive](rw02-combined-profile.md#native-ubuntu-source-archives-and-desktop-replay-at-2980ed1). The combined executable has 30 direct Cargo dependencies and its build reaches all 340 x64 or 339 ARM64 packages. The editor has eight direct dependencies and reaches 252 or 251 packages respectively, including its own crate in each count. All four ELFs contain the five reviewed fonts. Only the combined executables define SQLite and ring functions. The manifest distinguishes each ELF's interpreter and direct shared-library names. The original archives supply no installed system library bytes, runtime module trace or object-level map for all statically linked inputs. Both SPDX documents passed the pinned 2.3.1 schema and all notice member digests passed. Run the generator with the original ZIP, its published `--archive-sha256` and a fresh `--output` ZIP.

| Ubuntu native build | SPDX packages | SPDX SHA-256 | SPDX and notices ZIP SHA-256 |
| --- | ---: | --- | --- |
| x64 | 454 | `6e2fe0f31c8f512c0a77357ae1f97a4cf9521ecb2af8329b0b626f3b5d1aa7ba` | `fd7d9cc39b1333496f83e661403dd1cb56eb7fca62a4cf947ce3662cf123cc96` |
| ARM64 | 453 | `dab7ef95914a9d0f453e76201831aab7807dc37d7142b5aeb6937de031a3c5f3` | `02be00d7bcbb6996e5b37dcd7dbbaa133ce89ec0be1b29473be37e966aeebc93` |

## Ordinary Windows compiler outputs

The [Windows generator](../../tools/rust-qa/combined-profile/ordinary/windows/sbom_windows.py)
follows both binary targets in the original Cargo stream, verifies the
seven source-selection files and checks each image's PE imports and five
embedded fonts. It retains original notices for the reconstructed sources
and the target-specific additions. The import tables identify DLL names
and symbols requested by each PE. Runtime module versions and the final
static link map require separate evidence.

The native x64 build at `ecd4ed4` compiled 255 packages and 287 units.
The editor had six direct dependencies and 158 reachable Cargo packages,
including itself. The combined executable had 20 direct dependencies and
255 reachable packages. The two import tables requested 374 and 409
symbols respectively. The SPDX 2.3 document passed schema validation with
294 packages and 692 relationships. Two independent generations produced
the same 6,590,538-byte archive. Re-reading all 1,536 manifest entries
confirmed every SHA-256. [Original compiler and VM trial](rw02-combined-profile.md#two-native-windows-x64-programs-at-ecd4ed4).

| Target | SPDX document SHA-256 | Notice bundle SHA-256 |
| --- | --- | --- |
| Windows x64 | `fb217b8200a326096632c501c1ffb746b84a6987bdf0f0204566891a237b2d7c` | `d04911cb1346760cc450de303391a8fe9130745e73374b37c01ccfd69b764b0e` |
| Windows ARM64 | `039bf454f965219831a021dfdd1f8a21904d8b56327bec3936fc1b5f5e7f341b` | `273be27afbbbcfc0d9c0f42af43654666ef173982a66f81bc17fc4f58d41220c` |

The ARM64 compiler at `0bd198c` emitted 283 units from 251 packages. The
editor reached 154 packages and its import table requested 358 symbols.
The combined program reached 251 packages and requested 395 symbols.
All ten program/font pairs passed the PE check. Two generations produced
the same 6,466,817-byte ZIP, including the original ARM64 eframe and winit
notices. The document passed schema validation with 290 packages and 683
relationships. All 1,518 manifest entries matched their original bytes.
[Original ARM64 compiler and runtime evidence](rw02-combined-profile.md#two-native-windows-arm64-programs-at-0bd198c).

## Four native notice bundles at 0bd198c

For the [same-revision native comparison](rw02-combined-profile.md#four-native-targets-at-one-revision),
two offline generations reproduced each target's complete bundle byte for byte.
Every indexed member matched its digest, and all four SPDX documents passed
the pinned schema. The inventory includes the editor, combined assessment,
their Cargo dependencies and original notices, and all five embedded font
files per program. These are the inputs to the feasibility builds.

| Target | SPDX packages / relationships | Bundle SHA-256 |
| --- | ---: | --- |
| Windows x64 | 294 / 692 | `c66f11f08a2e783a59779b6d39142fdc76bfadefb59ef6375935c3b69cab9d15` |
| Windows ARM64 | 290 / 683 | `273be27afbbbcfc0d9c0f42af43654666ef173982a66f81bc17fc4f58d41220c` |
| Ubuntu x64 | 454 / 1094 | `a16fa690bcb37a1c93f6ed372572f68138603694b100979324b9daf9bff5183c` |
| Ubuntu ARM64 | 453 / 1094 | `806b567dd3b310d74f6edb6086301b02a5a9c1564ba169a7dda8b8343d79c1b8` |
