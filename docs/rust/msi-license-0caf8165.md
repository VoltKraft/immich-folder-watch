# File and package licenses for both 0.2.2495 installers

**Three file conclusions and the package conclusion remain open per MSI.**
Use the supplemental SPDX documents with the two original companions
from [0caf8165](candidate-artifacts.md#source-built-installer-at-0caf8165).
The original companion still has seven open files. This review changes
no MSI, portable ZIP, installed file, source kit or workflow-generated
companion. It applies only to the six authenticated input archives below.
The [later text review](#supplemental-findings-for-the-three-open-files)
adds two authenticated reports and three worksheets. RI-AC09 remains open.

See [the LLVM-MinGW product review](msi-llvm-review.md) for the
successor. Keep its file hashes and license results separate.

## Decisions for the seven files

| Installed file | Supplemental conclusion | Basis |
| --- | --- | --- |
| `Start-Immich-Folder-Watch-compiler.json` | `NONE` | Entry point, imports, version lines, code generation settings and hashes of the source, linker, import libraries and executable |
| `immich-folder-watch-compiler.json` | `NONE` | Toolchain and build facts, source paths and hashes, Cargo features and 162 compiler units on each target |
| `immich-folder-watch-worker-compiler.json` | `NONE` | Same kinds of build facts, including the native linker requests for SQLite and ring, 168 x64 and 171 ARM64 units |
| `Start-Immich-Folder-Watch.exe` | `AGPL-3.0-only` | Project declaration, exact source and independently reproduced image. Keep the Rust MIT permission and attribution. |
| `immich-folder-watch.exe` | `NOASSERTION` | Application sources declared AGPL. The license of the linked editor requires the Rust, native and CRT findings below. |
| `immich-folder-watch-worker.exe` | `NOASSERTION` | Review retained native objects, including SQLite and ring, alongside Rust and CRT inputs. A build directive alone cannot identify retained code. |
| `third-party-notices.zip` | `NOASSERTION` | Different permissions for source, excerpts, patches, credits, license documents and SPDX metadata |

The three [compiler receipts](../../tools/rust-qa/prototype/portable_units.py)
on each architecture contain only machine-generated facts. We checked
the actual JSON including the complete `rustc -vV` output, feature names,
[remapped paths and linker flags](../../tools/rust-qa/prototype/windows_codegen.py).
They contain no source excerpts, license grants or copyright statements.
Under [SPDX 2.3.1 sections 8.5–8.7](https://spdx.github.io/spdx-spec/v2.3.1/file-information/#85-concluded-license-field)
we found no separate license for these exact files. Each receipt has
`licenseInfoInFiles=["NONE"]` and documents only its matching EXE.
A different build, an added diagnostic or a copied code sample needs
a fresh check. Do not apply this decision to other JSON files.

The [independent Linux build](../../tools/rust-qa/prototype/msi/rebuild-imports.md)
reproduced the exact starter and guard on each target from a single
project object and generated import libraries. The control changed only
the expected import hints. Both original notice ZIPs contain the exact
Rust MIT text. The guard keeps its existing conclusion. Preserve the
[original SDK use record](wix-host-rights.md#what-may-leave-the-build-machine)
for both programs. No evidence from these links transfers to the editor
or worker.

### The mixed archive

| Target | All members | Hashes checked against `manifest.json` | Cargo entries | Original portable SPDX packages |
| --- | ---: | ---: | ---: | ---: |
| x64 | 1,639 | 1,636 | 258 | 303 |
| Experimental ARM64 | 1,636 | 1,633 | 257 | 302 |

The other three members are `NOTICE.txt`, `manifest.json` and
`portable.spdx.json`. The latter matched the companion byte for byte.
Both ZIP digests matched the extracted cabinet files. The review
records **186 identical member and text matches** per architecture.

- Four files contain the FSF's permission to copy a license verbatim.
  One is the repository's AGPL text. The others include GPLv2 texts.
  Copying a license text does not select that license for the program.
- 43 contain the [ISC permission](https://spdx.org/licenses/ISC.html)
  as used in [ring](cargo-math-resolution.md#ring-grant-scope), including
  its warranty disclaimer with “THE AUTHOR” as subject. 138 contain the
  [SQLite blessing](https://spdx.org/licenses/blessing.html), including
  [the amalgamation header](cargo-native-followup.md#sqlite-bindings-and-the-fossil-import).
  The comparison normalizes whitespace and the respective comment markers.
- One Granit Parser license matches the entire extracted licensing text
  in the portable SPDX document and its hash-based identifier.

These counts identify texts present in a member. An excerpt can have
multiple source owners. For a complete determination map each member,
including the hyper-util patch and compiled lists of credits, to the
rights for copying that material. Preserve notices and modification
records, verify their installed copies and distinguish the right to
reproduce a license text from the right to distribute source governed
by it. The SPDX data license `CC0-1.0` covers the SPDX data only.
The [regular source worksheet](cargo-regular-2.md) and its zero open
source decisions have a different scope.

## Installer package

The [repository declaration](../../README.md#license), the portable
package and all three application entries in its
[SPDX generator](../../tools/rust-qa/prototype/portable_sbom.py)
declare `AGPL-3.0-only`. The installer includes that payload, the
project message resource and the project guard. The supplemental
`licenseDeclared` records this author's declaration for the project.
The original MSI document left both package fields open.

Under [SPDX sections 7.13–7.16](https://spdx.github.io/spdx-spec/v2.3.1/package-information/#713-concluded-license-field)
we retain `licenseConcluded=NOASSERTION` for the whole installer.
The original list of two licenses in `licenseInfoFromFiles` is
incomplete given the contents of the notice archive. The supplemental
document intentionally withholds a complete list using `NOASSERTION`.
Evidence for individual files and the selected matches remain available.
No change to an SPDX field supplies a redistribution grant.

The [hosted x64 reference links](wix-host-rights.md#hosted-x64-sections-at-0caf8165)
reproduced both application images and both receipts byte for byte.
They establish static VC contributions in both images. They also
identify the retained native SQLite and ring objects in the worker.
Apply these findings only to the matching x64 images.

Before any distribution resolve the three outstanding rows, the
[VC and SDK grants](wix-host-rights.md#crt-evidence-for-the-two-msis),
[host and operator obligations](wix-operator-history.md#private-decision-record),
installed notices and recipient source rebuild. Preserve AGPL source
and modification rights. Keep any distribution on hold if applicable
downstream conditions conflict. The build operator's own rights and
obligations need a separate private record.

## Repeat the supplemental review

Start with the [verified transfer and offline cabinet check](candidate-0caf8165.md#check-the-product-without-installing-it)
and run the [starter and guard comparison](../../tools/rust-qa/prototype/msi/rebuild-imports.md#repeat-the-comparison)
using the same `area` and `results`. Use a new output directory.
[The reviewer](../../tools/rust-qa/prototype/msi/license_review.py)
checks both original `windows-compiler`, `windows-payload` and
`private-rust-msi` archives against the
[immutable digest list](candidate-0caf8165.sha256) before using their
contents. It also checks the independent rebuild report. Keep
`portable.spdx.json` in the corresponding original companion for each
external document reference.

```bash
set -euo pipefail
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p test_license_review.py
python3.13 -IB "$m/license_review.py" "$area/archives" "$results/imports.json" "$results/licenses"
sha256sum "$results/licenses/"*.json
```

| Output | SHA-256 |
| --- | --- |
| `x64.spdx.json` | `71593f1806eef64dc94fdb9bf3bdbd394cf494e58ebe9534416d237453c14013` |
| `arm64.spdx.json` | `a67a3c42ee4023aa25b4e2d66e3333595d8f2eedcc0c871578be2b5d3f797c08` |
| `x64.review.json` | `b203729e167c196e1849cb1254a3d2f6813155082021b3126e28db2a08cbec8f` |
| `arm64.review.json` | `0352d3ff8fb8f7bf6f87834d10e58f72ab5f0ae23ab3ded5fd048b77abf4944b` |

Both runs agreed. Each supplemental SPDX document has its own namespace
and the fixed review timestamp. Both passed the [SPDX 2.3.1 JSON schema](https://github.com/spdx/spdx-spec/blob/v2.3.1/schemas/spdx-schema.json).
All 17 file names, IDs and checksums, the MSI digest, verification code
and external reference matched the original for that architecture.
Expect eight project conclusions, one FSF document permission, five
`NONE` and three `NOASSERTION` files per document.

**Not run locally.** Follow the [x64 compiler check](wix-host-rights.md#local-link-check-for-0caf8165)
and the [Windows and GNOME acceptance guide](candidate-0caf8165.md).
Verify all twelve installed files and both credits on Windows after
upgrade and repair. Keep ARM64 experimental with build-only acceptance.

## Supplemental findings for the three open files

The [embedded text scan](msi-embedded-terms.md) and [notice archive
trace](msi-notice-terms.md) now support a second, separately named
SPDX document for each installer. The original documents and the
first review reproduce unchanged. Apply the following distinctions
to both architectures.

| Item | Established | What would permit a conclusion |
| --- | --- | --- |
| Editor | Five embedded Noto fonts declare OFL-1.1 in the program bytes. The new `licenseInfoInFiles` records this observation. | Account for the remaining linked code, including the CRT, and meet the font and code obligations together. |
| Worker | The license words in the RFC 7932 dictionary confer no permission. The x64 reference also identifies native SQLite and ring sections. | Review the actual linked terms for both native libraries, the Rust target and CRT. Keep `licenseInfoInFiles` unspecified. |
| Notice ZIP | All 1,639 x64 and 1,636 ARM64 entries have an origin or a generated role. Twenty shared excerpts on each target have different source decisions across their owners. | Determine the grant for each portion. Preserve verbatim text where required, including IETF quotations. Verify patch, data and documentation rights and the copies after repair. |
| MSI | The project declaration is AGPL-3.0-only. The ZIP is a separate installed file. The editor and worker each contain linked code. | Establish which parts form one work, document the independent material, and satisfy the corresponding source and redistribution conditions for each part. |

Under [AGPL sections 1, 5 and 6](../../LICENSE), independent documentation
can be part of an aggregate if it meets the separateness and rights
conditions. Apply verbatim copying permissions to their own texts.
Preserve recipients' rights in the covered programs. Document the
basis for treating each linked contribution as covered, independently
permitted or within a specific exception. Check if a System Library
can be separated when considering the corresponding source obligation.
Record where recipients obtain the exact source, changes and build
scripts. Resolve any incompatible terms or replace the affected input
before transfer. A blanket AND of all source selections would impose
terms on unrelated material. A project-only conclusion would overlook
the outstanding rights in the linked images.

The [replacement trial](windows-gnullvm.md) demonstrates a different
link path for future builds. It cannot change the contents or rights
of these MSIs. Keep all three file conclusions and the package
conclusion at `NOASSERTION` per target. The remaining operator review
also applies regardless of the SPDX field values.

### Recreate the additional observations

Complete the first review above. Run the [program comparison](msi-embedded-terms.md#repeat-the-comparison)
and [archive comparison](msi-notice-terms.md#offline-replay) in the same
shell. Keep the two JSON reports and all three worksheet inputs.
The reviewer pins both report hashes and checks MSI, SPDX file IDs
for the images and all three file digests before adding observations.

```bash
set -euo pipefail
cp "$out/terms.json" "$results/terms.json"
python3.13 -IB "$m/license_review.py" "$area/archives" "$results/imports.json" \
  "$results/observed" --evidence "$results"
(cd "$results/observed" && sha256sum --strict -c - <<'SHA'
48706ba5e730cd4a335c36a792b48119f26b61861ef2582ac3324b0888bd11e9  x64.spdx.json
3c0959af1acbe72c7a72a90dd98be5296f94810bfcfeaebfeb10d465a7b58d0a  x64.review.json
a3ac8f9c841fbb129a2413095f04b049b5c18a87d550f8df9840a7f31289489e  arm64.spdx.json
0985ae061f5441668f3e89cc4976f122fc778e932634044e46f196b0e3ff7613  arm64.review.json
SHA
)
```

Two runs agreed. Both documents passed the SPDX 2.3.1 JSON schema.
All original checksums, file IDs, verification codes and external
references matched. No file or package conclusion changed.
