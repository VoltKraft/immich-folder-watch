# LLVM-MinGW installer license review

Use this review with the [private packages](candidate-af03720d.md) at
`af03720db80a6bea63d3183c8def3a8851b4f468`. **Distribution is not approved.**
The original companions for MSI 0.2.2505 declare the project license as
`AGPL-3.0-only`. Per MSI, nine of twelve installed file conclusions are
resolved. Three files and the package retain `NOASSERTION`. Check the
installer-only guard and source evidence separately from the twelve
files. The [older review](msi-license-0caf8165.md) belongs to 0.2.2495.

## What changed in the packages

- The [starter](../../tools/rust-qa/prototype/msi/rebuild-imports.md#starter-for-llvm-mingw-packages)
  checks both sibling applications. The two images matched independent
  builds with generated imports. Retain the Rust MIT notice with the
  project grant. The three compiler JSON files per target contain
  checked build facts. Only those records use `NONE` on this basis.
- The [Linux links](windows-gnullvm.md) replaced the previous Visual C++
  startup inputs. The x64 editor and worker also passed an independent
  full rebuild including the fixed-path copy of the shared tray icon.
  No Windows runtime installer or system DLL accompanies the programs.
  The two 4,096-byte starters, message DLL, guard and WiX construction
  retain independent host and SDK evidence.
- The cabinet comparison reproduced both companions. The application
  hashes match the respective compiler and portable files. Retain each
  original companion unchanged. See [product hashes](candidate-artifacts.md#llvm-mingw-at-af03720d)
  and the [checked build recipe](../../tools/rust-qa/prototype/msi/inventory.md).

## Per-file findings

The [observer](../../tools/rust-qa/prototype/msi/llvm_review.py)
compares both original installers, their SPDX and installed file
records, portable programs and the independently produced reports below.
It distinguishes packages compiled only for the host, only for the
target, and for both. The counts include first-party packages. Cargo
units identify possible contributions. Dead code elimination, inlining,
build scripts and generated code affect the retained material.

| Program | Target only | Host only | Both | Cargo source conclusions open, same order |
| --- | ---: | ---: | ---: | --- |
| arm64 editor | 110 | 14 | 18 | 80 / 10 / 15 |
| arm64 worker | 113 | 20 | 17 | 86 / 15 / 13 |
| x64 editor | 110 | 14 | 18 | 80 / 10 / 15 |
| x64 worker | 112 | 20 | 16 | 86 / 15 / 13 |

**Editor.** Each image contains five identifiable Noto fonts with OFL-1.1
notices and one exact [project tray PNG](../../packaging/flatpak/icons/512x512/apps/io.github.voltkraft.immich-folder-watch.png).
The installer inventory checks the original font slices against the portable font
inventory. The separate observer checks the PNG against its SHA-256 and
records the byte offset. Retain the font terms and attribution alongside
the project license. No ring or SQLite native object appeared in the
editor's retained object list. This does not resolve other Rust, graphics
and data contributions.

**Worker.** The license words in the [RFC 7932 dictionary](msi-embedded-terms.md)
do not license the program. Both links retain the SQLite amalgamation.
The x64 link lists 24 ring objects and ARM64 lists 20. The observer
records the exact member hashes, unique source candidates and generator
names for the selected architecture. It requires byte identity for
all twelve preassembled x64 inputs. For compiled C and ARM64 assembly a filename
match alone cannot establish source identity. Require independent
object rebuilds and keep the original and additional source notices.
Do not infer that every file in an upstream archive was linked.

**Shared runtime.** The [CRT and unwind checks](mingw-rights.md)
recreated 34 x64 and 26 ARM64 distinct MinGW objects and five LLVM
unwind objects per architecture. The workers used 31 and 23 of the
respective MinGW sets. Omitting the GCC header preserved every affected
object. Keep the installed MinGW, Lucent, Keith Marshall, ZPL, LLVM and
windows-rs notices, including the public-domain statements. The
[standard library comparison](windows-rust-std.md) covers 20 of the
28 available Rust target libraries for each link. The Rust source tree
identifies the in-tree windows-link replacement under MIT or Apache-2.0.
Keep the MIT attribution. The [historical compiler-rt evidence](windows-rust-std.md#trace-the-compiler-rt-credits)
preserves both date ranges and the six listed contributors.

The two Rust supplements are **external private evidence**. Each existing
notice ZIP contains 82 of 94 reviewed texts or excerpts literally. The
twelve differences include alternate forms and credits absent under the
specific dependency's name. Review the [individual differences](windows-rust-std.md#evidence-and-limits)
and carry the required credits in the next package before external use.
A separately saved report does not prove delivery to an installed user.

For the twelve differences, `attributionSearch` checks ten specific
dated copyright lines independently of their comment delimiters.
Both archives contain the 2017 Rust Project Developers line and the two
Alexei Sibidanov lines. Neither has a literal match for the other seven
forms. These are the memchr, Crossbeam, rust-dwarf, compiler-rt, addr2line,
object and 1991–2024 Unicode lines. Preserve the exact forms, associated
grants and alternate dates from the supplements. This text search
cannot identify equivalent wording or decide whether a portion survived
in a particular image.

**Notice ZIP.** The [comparison](msi-notice-terms.md#llvm-mingw-candidates)
covers 1,647 x64 and 1,644 ARM64 members, including 1,130 and 1,129
source excerpts respectively. Both archives preserve five verbatim FSF
documents. Twenty mixed credit files contain 193 quotations and 21
credit sections. Keep the applicable attributions, links, restrictions
on modifying specific texts, and the separate SPDX data license.
The optional quotation of IETF Trust provisions in
`native-supplement.md` still lacks a verified copying grant. For a
subsequent build replace only that quotation with a reference to
[the 2009 terms](https://trustee.ietf.org/wp-content/uploads/IETF-TLP-4.pdf)
§3.c–d and a project summary. Keep the RFC credits and full §4.c BSD
notice. Recheck all affected archive and source hashes. Never edit
a completed installer or its companion in place.

## Package decision and operator checks

Keep the declared license for project code. A decision for the package
requires accounting for the unresolved materials in all three files,
documenting the chosen rights and delivering the applicable notices and
corresponding sources with reproducible build instructions. Confirm
the [recipient and local checks](candidate-af03720d.md) on the exact
version. Re-evaluate the package conclusion after those checks.
`CC0-1.0` for SPDX metadata cannot cover the bundled third-party works.

[Host agreements](wix-host-rights.md#llvm-mingw-packages), the
[WiX source build](wix-sdk-build.md#product-binding) and [earlier use of
vendor binaries](wix-operator-history.md) are separate operator matters.
Collect the applicable agreements, assignments and build-device records
privately. Keep the previous runtime installer out of the clean VM.
No operator entitlement, vendor exemption or settlement is inferred
from a successful build.

## Reproduce the comparison

Use an isolated Linux x64 host with Python 3.13 and the verified
[transfer](candidate-af03720d.md#verify-the-transfer). Complete the
[cabinet comparison](candidate-af03720d.md#check-the-product-without-installing-it)
first. Use the observer checkout with the full package history. Follow
the linked steps for [MinGW](mingw-rights.md#reproduce-the-retained-crt-objects),
[LLVM](mingw-rights.md), [Rust including REUSE](windows-rust-std.md#reproduce-the-private-comparison),
[compiler-rt](windows-rust-std.md#reproduce-the-contributor-supplement)
and [notice collections with the TLP transcript](msi-notice-terms.md#repeat-with-the-actual-pair).
Use both compiler archives with the full product revision. Place
`crt.json`, `unwind.json`, `delta.json` and the four Rust report and
supplement files together under `reports`. Use the original private
evidence for comparison only. Check every digest before use.

```bash
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p test_llvm_review.py
python3.13 -IB "$m/llvm_review.py" "$area/archives" "$revision" "$reports" > "$results/review.json"
sha256sum "$results/review.json"
jq -e '.distributionApproved == false and (.targets | length) == 2 and
  all(.targets[]; (.openFiles | length) == 3 and .licenseDeclared == "AGPL-3.0-only"
  and .licenseConcluded == "NOASSERTION")' "$results/review.json"
```

Expect five passing regression tests, the [recorded review hash](candidate-artifacts.md#llvm-mingw-at-af03720d)
and `true`. Stop on any mismatch. The report binds the separate
observations to the same images. It cannot replace independent cabinet
extraction, compilation or inspection of the license texts.
