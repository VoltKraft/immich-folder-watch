# Installed notice archives at 0caf8165

**Keep `third-party-notices.zip` at `licenseConcluded=NOASSERTION`
in both [MSI reviews](msi-license-0caf8165.md).** Every member now
has a traceable origin or generated role. Copying the material in the
archive requires a separate assessment of the rights in each part.
The report leaves the original archives and SPDX records intact.
RI-AC09 remains open. Keep both packages private.

## What the archive contains

The [offline checker](../../tools/rust-qa/prototype/msi/notice_terms.py)
matches each original MSI and its companion inventory to the
[previous cabinet check](candidate-0caf8165.md#check-the-product-without-installing-it)
and to the exact portable copy. These are the installed ZIP hashes.

| Target | SHA-256 |
| --- | --- |
| Windows x64 | `9e5abdd23b1036744e0c8b7f12c98fde46a6405ce6ce49c341429ad796eee344` |
| Windows ARM64 experimental | `f5830cfa313f358097efd905a2e7a5b09f91ae5b871dbe4632de4d2d527e5004` |

| Verified material | x64 | ARM64 |
| --- | ---: | ---: |
| Whole files from Cargo archives | 449 | 447 |
| Distinct excerpts from source files | 1,130 | 1,129 |
| Files matched to Git objects at the candidate revision | 57 | 57 |
| Guide, manifest and portable SPDX | 3 | 3 |
| Total members | 1,639 | 1,636 |
| Source byte ranges behind the excerpts | 2,492 | 2,491 |
| Packages linked to their selected texts | 258 | 257 |

For both targets the Windows x64 source kit contains each required
crate, including the architecture-specific imports. The checker
compares the archive digest, whole source file and exact byte range.
It uses the delivered projection for each modified crate. It records
each origin of identical bytes. On each target 81 excerpts have multiple
package associations. For 20 of them the source decisions differ.

The source decisions comprise 11 project entries, 54 existing third-party
conclusions, 186 or 185 [historical decisions](cargo-notice-review-07e3a7ef.md),
six [regular decisions](cargo-regular-2.md) and the [reduced libm
decision](cargo-math-resolution.md#libm-remains-open-for-the-original-archive).
The [libc selection](cargo-libc-resolution.md) is tied to the reduced
archive as well. The report keeps the initial conclusion, top-level
selection, terms in the source review and project additions separate.
It preserves local reference names from the earlier reviews. These
are worksheet entries. An SPDX document using a local license reference
would also need its exact extracted licensing information.

## Copying obligations and limits

- **Code.** Preserve MIT for the upstream context in the [CONNECT
  patch](cargo-reconstructed-review.md#source-decisions), both Sean
  McArthur credits and AGPL-3.0-only for the project's changes. The
  checker reapplied the delivered patch to the pinned original in a
  temporary directory, verified all three modified files and reproduced
  the full tree recorded by both manifests.
- **Shared excerpts.** The 769 bytes beginning at offset zero in
  `rustls-webpki/src/end_entity.rs` with digest prefix `baf9e2a52` also
  occur in untrusted. Keep Brian Smith's copyright, permission and
  plural disclaimer. The [webpki](cargo-ports-followup.md#dns-test-provenance-in-rustls-webpki)
  and [untrusted](cargo-license-decisions.md) grants allow copying with
  both notices. Ten members carry this plural wording. The 43 matches
  for the singular ISC text exclude them.
- **Data and documentation.** Keep the Unicode-3.0 grant and credits
  for the 5,322-byte [IDNA test data](cargo-license-decisions.md)
  excerpt and the 4,606-byte [DoNotEmit](cargo-data-followup.md#fonts-and-shaping)
  excerpt. Both start at byte zero. The 40,845 bytes at offset 2,293
  in `encoding_rs/src/lib.rs` are documentation. A file named by a
  digest can contain substantial prose. Check its actual text against
  the applicable source and attribution records before redistribution.
- **IETF excerpts.** Both ZIPs contain the five lines of RFC 7230
  prose and four ABNF lines at `2e0724214…`, plus the RFC 6125
  parenthetical at `32f149eec…`. Preserve the wording and the IETF
  and RFC attributions in the [native supplement](../../rust/audit/notices/native-supplement.md)
  and [ports follow-up](../../rust/audit/notices/ports-followup.md).
  The [http review](cargo-native-review.md) records the limited prose
  permission as `LicenseRef-IETF-TLP-4-Excerpt` and the separate
  three-clause grant for ABNF. The [webpki review](cargo-ports-followup.md#dns-test-provenance-in-rustls-webpki)
  uses `LicenseRef-IETF-TLP-4-excerpt` for the other quotation.
  Keep the case distinct and apply neither excerpt permission to edits.
- **Collections.** Apart from direct Cargo entries the guide references
  15 more repository files and the credit index with 31 package links.
  The font records identify two OFL notices for five fonts.
  Preserve third-party text inside
  the credits under its own terms. Keep all four FSF license copies
  verbatim. The guide and generated manifest include project material.
  The manifest also reproduces Granit Parser's terms. The portable
  SPDX data license CC0-1.0 covers the SPDX data only.

The checker found 630 and 628 text matches in 623 and 621 members.
These include 231 and 230 MIT permission and disclaimer matches,
175 and 174 Apache-2.0 texts through section 9, and the [earlier
matches](msi-license-0caf8165.md). It normalizes whitespace, allows the
specific bytemuck inclusion clause and accepts the missing final period
in Windows MIT texts. Less common grants use complete reference files
from the authenticated inputs. The report separately preserves 43
SPDX header lines per target. Two quoted search patterns are excluded.

The remaining review concerns which permissions cover the actual
excerpts, project prose and embedded material in the compiled notices.
For example, the shared header `7fd770eff…` offers Apache-2.0 or MIT.
One of its originating packages also has W3C terms for other material.
Combining every source decision with AND would transfer unrelated
conditions to that header. An empty match list also cannot establish
`NONE`. Record copying permissions and required notices by portion,
check that all texts and change records accompany the installed bytes,
then reassess the archive and the installer together.

## Offline replay

On Linux x64 use Python 3.13, Git with the original revision available
locally, and GNU coreutils. Run from the current `rewrite/rust` root.
Set `transfer` to the [private transfer](candidate-0caf8165.md#verify-the-transfer)
or its extracted `archives` directory. Supply the [historical
summary.json](cargo-notice-review-07e3a7ef.md#offline-replay) as
`history`, the [regular decisions.json](cargo-regular-2.md#reproduce-the-review)
as `regular` and the [0caf8165 notices.json](candidate-0caf8165.md#check-the-product-without-installing-it)
as `inventory`. All three JSON inputs and all five original ZIPs are
checked against pinned SHA-256 values before use.

```bash
set -euo pipefail
m=tools/rust-qa/prototype/msi
out=$(mktemp -d)
python3.13 -IB -m unittest discover -s "$m" -p test_notice_terms.py
python3.13 -IB "$m/notice_terms.py" "$transfer" "$history" "$regular" "$inventory" > "$out/terms.json"
echo "5d0f044a3870fa05871f481dfbb8071d96d3644cf3d1b2cea6d5d99656704426  $out/terms.json" | sha256sum --strict --check -
```

All seven portable tests passed. Two runs against the original transfer
produced identical reports. No Windows program was executed. The
[local x64 installation check](candidate-0caf8165.md#windows-x64)
remains unrun here. Compare the installed ZIP to the x64 hash above
using `Get-FileHash -Algorithm SHA256 -LiteralPath $noticeZip` with
`$noticeZip` set to the installed file. Stop on any mismatch.

## LLVM-MinGW candidates

Use the [comparison](../../tools/rust-qa/prototype/msi/notice_delta.py)
and its [source-specific checks](../../tools/rust-qa/prototype/msi/notice_portions.py)
after the [MSI inventory and cabinet checks](../../tools/rust-qa/prototype/msi/inventory.md#llvm-mingw-application-records).
This is a copying worksheet for the installed ZIP. Both archive and
installer conclusions remain `NOASSERTION`. It grants no distribution
approval. A treatment names the source permission or the notice to
retain with a particular passage. It does not license the underlying
program, or replace a donor's terms inside a passage.

### Evidence and scope

The initial check used two synthetic portable fixtures identifying
`dc28bf17`. It did not build, inspect or install a new MSI. Use the
actual product revision and authenticated pair below for acceptance.
Both [af03720d installers](msi-llvm-review.md) passed this comparison
twice with the same report. Their native installation remains pending.

| ZIP member class at `af03720d` | x64 | ARM64 experimental |
| --- | ---: | ---: |
| Identical source excerpts with a copying or retention record | 1,130 | 1,129 |
| Identical whole Cargo files | 447 | 445 |
| Original Git files retained unchanged | 57 | 57 |
| Replacement windows-rs texts | 2 | 2 |
| New repository texts for the native inputs | 8 | 8 |
| Regenerated guide, manifest and SPDX | 3 | 3 |
| Total | 1,647 | 1,644 |

The program checks each excerpt against the authenticated `terms.json`
and preserves its package associations. To match the source ranges it
compares the platform, fonts, credit index and complete Cargo rows
against the original manifest. For this comparison only, remove the
single architecture-specific Windows import crate and restore the
project rows' Git revision to `0caf8165`. The two profile pins are the
SHA-256 of those four fields serialized by Python
`json.dumps(..., sort_keys=True).encode()` using the original keys
`platform`, `fonts`, `additionalSourceCredits` and `packages`. A changed
compiler projection, source notice or excerpt fails the comparison.
The replacement crate has independent archive, tree, import-library
and notice [pins](../../tools/rust-qa/prototype/gnullvm_notices.py).
For `af03720d` the guide adds only its reviewed Windows paragraph and
new revision. A successor must also list the runtime credit file once,
immediately after `ports-17.md`. Starting at `35097ab0` the x64
guide also lists the [division notice](windows-division-notice.txt)
once, immediately after the runtime credits. ARM64 omits this notice.

- [The native supplement](../../rust/audit/notices/native-supplement.md)
  replaces the voluntary Trust quotation with a reference and an original
  summary. This changes one of the 57 original Git documents.
- [The Windows Rust runtime credits](windows-rust-std.md#windows-runtime-credit-file)
  add one document. The separately indexed `documents.runtimeCredits`
  checks its full digest, all **42** quoted blocks and the **96** source
  names. The source check matched all 94 entries in the authenticated
  Rust supplement plus the two compiler-rt files. Retain the notices for
  both date ranges and the full historical MIT grant.
- The [35097ab0 readback](msi-llvm-review.md#division-credits-at-35097ab0)
  verified both original cabinets, embedded guards and portable copies.
  The two runs reproduced **1,649 x64 and 1,645 ARM64** entries.
  Compared with `af03720d`, 1,643 and 1,640 members were unchanged.
  The x64 comparison recorded one more file and four more spans
  than the [previous pair](candidate-c77a5a00.md).
- The [c77a5a00 readback](msi-llvm-review.md) confirmed **1,648 x64 and 1,645 ARM64**
  entries in the original paired installers.
  In-memory synthetic comparisons on both architectures reproduced
  these counts and all previous source-excerpt decisions. The historical
  profiles reproduced the collection and excerpt records from the
  archived `af03720d` report. The synthetic review did not install or
  inspect any successor MSI.

### Decisions on portions

- For 406 or 405 excerpts the prior source review selected MIT alone.
  Another 16 come from multiple sources with different overall decisions.
  The actual shared text is licensing prose, a header or README material
  covered by the MIT choice of every origin. Preserve each origin's MIT
  notice. In particular `7fd770eff…` is the dual-choice header alone.
  The four other shared cases with differing decisions are two literal
  identifiers, the dedication referring to the test code **below** the
  comment and Brian Smith's plural disclaimer. Retain all four verbatim.
- For the 186 entries marked `MIT-primary` preserve the primary MIT
  grant and review the indicated additional credits by portion.
  This includes attribution for copied examples and project changes.
  The [Stack Overflow adaptations](../../rust/audit/notices/ports-resolution.md)
  retain their authors, links, license versions and change descriptions.
  No MIT selection supersedes ShareAlike obligations on an adaptation.
  Keep the original [Contributor Covenant and conduct credits](../../rust/audit/notices/portable-source-credits.md).
- For `encoding_rs`, the 40,845-byte documentation passage includes
  its own availability paragraph. Choose MIT for the Mozilla text and
  preserve `COPYRIGHT`. Keep the BSD grant for the WHATWG data and
  label material with its original names. The second test dedication
  also points to code outside the comment. The 65 Unicode entries
  include 42 ICU test headers and the two 2024 data excerpts.
  Preserve the Unicode notice and credits. The two IETF passages retain
  their distinct terms and supporting credits as described above.
  The W3C keyboard and cursor passages refer to the full matching
  permission copied from their own files.
- Keep all 137 direct SQLite dedications and the 26 other passages
  from the amalgamation or header with `sqlite3.h` and the
  [Fossil and fpfmt notices](../../rust/audit/notices/native-followup.md#sqlite).
  For ring, retain 36 ISC headers, plus the same-source header records
  for 51 Apache and 15 ISC passages. The single comment repeated in
  three generated assembly files is tied to the same bytes in the Perl
  generator. Keep the slice MIT permission and the separate neon2
  credit. Apply the [public-domain statements](../../rust/audit/notices/math-resolution.md)
  only to their named inputs. Keep the additional ARM notice.
- For libm, preserve nine SunPro notices, three Sun 2004 grants and
  both Schultz headers. The 47 single-line origin comments identify
  paths. They cannot establish rights for the implementations.
  The projected pxfm and vello_common README excerpts include fragments
  of terms. Each fragment has a corresponding full text in the credit
  files. Retain both complete credit files, the source change notices,
  the upstream terms and AGPL-3.0-only for the project's own additions.

### Decisions still needed for the ZIP

Keep both sides of the CONNECT patch's authorship, the ISC header in
`ring/build.rs` and SQLite's dedication in the full header. Preserve all
original license files, including unselected alternatives. Winit's
`ATTRIBUTION.md` names a modified keyboard image. Its CC BY-SA notice
does not apply to every other notice in the ZIP.

The new pair preserves **five** verbatim FSF license documents.
The extra one is the LGPL 2.1 text referenced for Wine headers in the
MinGW runtime collection. This establishes permission to copy that
document unchanged. It does not establish that LGPL code was linked.
Preserve the complete LLVM exceptions, both LLVM license files including
older grants, four MinGW upstream files and the MinGW credits. Review
the [native contributions and conditions](mingw-rights.md) separately.

### Reproduction of the 20 mixed credit files

The [collection check](../../tools/rust-qa/prototype/msi/notice_collections.py)
covers the 17 Markdown documents in [the notice directory](../../rust/audit/notices)
and three plain text credit files. The Rust runtime file has its own
source index outside this set. Only the native supplement changes within
the 20 documents relative to `af03720d`. Run the package comparison below
to bind all credits to a new pair. The incomplete x64 `e21ffcf5` build is excluded.

The checker preserves every introduction, link and change record in the
document hashes. It indexes **192** fenced quotations (**167** distinct
byte strings including final line endings) and **21** plain text sections
by inclusive line range, subject and SHA-256. The historical profile has
193 quotations and 168 distinct texts. Thirteen quotations match digests
printed in the texts. The subjects identify material to retain. Apply the project's AGPL-3.0-only terms to its original
commentary and modifications only. Preserve the following material with
the relevant copies even when the code described is absent on Windows.

| Document in `rust/audit/notices` | Reproduction decision for the collected material |
| --- | --- |
| `data-17.md` | Retain CC0 legal code, the IANA registry scope, HarfBuzz author list and grants, Microsoft MIT terms, Unicode permission, rendering grants and two algorithm dedications. |
| `data-followup.md` | Keep palette and change credits with the W3C terms, complete IJG README, XCB terms and original XML filenames, FreeType, Adobe and HarfBuzz notices. |
| `data-resolution.md` | Keep the Apache text with cu2qu changes, Vello and Skia grants, Pomax credit and free-access link, Microsoft terms, HLSL attribution, CC BY legal code and DXC historical terms. Do not claim authorship of Pomax's work. Retain the free source location for paid access. |
| `data-supplement.md` | Retain the separate Unicode and ICU notices, Little CMS, stb and libpng terms, and full W3C 2023 text with the adaptation descriptions. |
| `dictionary-followup.md` | Lines 42–58 give Wiktionary authorship, version, history, CC BY-SA 4.0 links and changes. The translation list is outside that credit. The separate WHATWG 2009 quotation expressly permits document reproduction. |
| `libc-resolution.md`, `reduced-sources.md` | No fenced reproductions. Keep the project's account of removals, citations and upstream rights. References to excluded helpers or policies do not put those files into the ZIP. |
| `math-resolution.md` | Preserve both public-domain statements and identify the respective sources. |
| `native-followup.md` | Keep each Rust and Rand credit, SQLite donor terms including the separate Fossil and Go grants, both Sun notices and the ARM three-condition grant. |
| `native-supplement.md` | Retain Rust and Apache notices, the complete W3C 2015 terms and request-target attribution. Keep the Trust citation and full BSD text as described below. |
| `portable-source-credits.md` | Preserve the archive index, donor permissions, conduct-policy attribution, links and changes (lines 447–472), rustix choice and both W3C texts. |
| `ports-17.md` | Preserve the encoding_rs choice and credits, YAML terms and Chromium notice. Refer to the reduced-source record for obsolete partial-review comments. |
| `ports-followup.md`, `ports-resolution.md` | Keep Crypto++, terminal, Boost, WebKit and test donors, the RFC 6125 legend, clipboard, parser and graph grants and separate Stack Overflow attribution. |
| `ports-supplement.md` | Keep Rust, signal, SIMD, translation and keyboard credits, zlib changes, Apache contributors and the referenced full GPL and Apache copies. |
| `reconstructed-supplement.md` | Retain all four donor MIT grants with their hashes and adaptations. Only the project's modifications to the CONNECT patch use AGPL-3.0-only. |
| `samples-8.md` | Keep the Adobe glyph-list conditions, original FreeType credits and patent clauses, both FTL editions, W3C 2023 permission, changes and donor MIT grants. |
| `pxfm-credits.txt` | Preserve the 2026-12-19 change record, five dated BSD credits, Zlib, Sun, libm and overlapping BSD notices, Boost statement, CORE-MATH author and revision table with both permission variants, and LLVM libc file with exceptions and historical terms. |
| `vello-credits.txt` | Retain dated AGPL modifications, Vello, Fearless SIMD, Kurbo and blurrr credits and MIT grants, plus both separate tiny-skia and Skia BSD conditions and disclaimers. |
| `mingw-w64-credits.txt` | Keep startup and pseudo-relocation dedications, Marshall terms and all four Lucent date variants with warranty disclaimers. Reproduce the Lucent notices in supporting documentation and respect the advertising restriction. Retain the companion runtime files. |

**Copies and attribution.** The [Creative Commons policy on legal text](https://creativecommons.org/policies/)
expressly dedicates the legal code of the licenses and of CC0 itself
under CC0. This covers `data-17.md:17–137` and
`data-resolution.md:530–924`. Preserve the trademark caveat. The HLSL
source credit remains CC BY 4.0. Preserve author, title, source URL,
license and changes. Do not extend the dedication to adaptations or data.

Both historical archives match **31 of 40** package hashes listed in
`portable-source-credits.md`. Nine index rows refer to other packages.
All three Stack Overflow source excerpts in the ZIP consist of URLs
with comment markers. Retain the barjak and Timmmm CC BY-SA 3.0 and
fsinisi90 CC BY-SA 4.0 credits for the respective adaptations. The link
comments do not contain the answers. The cross-target fastrand reference
at `data-17.md:510–517` points to a [repository credit](../../rust/audit/notices/fastrand-2.5.0-StackOverflow-credit)
absent in the Windows ZIP. The Windows manifest contains no fastrand.
The checker stops on its introduction, a craigster0 excerpt, changed
package references or a link excerpt containing additional material.
Keep the credit with source kits that do include fastrand.

**Unaltered documents.** The copy at `data-followup.md:161–541` matches
the [IJG README](cargo-data-followup.md#image). Lines 150–156 give the
binary acknowledgement and changes. Retain the README in source copies
and check vendor responsibility, warranty handling and advertising
before distribution. The [first FreeType edition](cargo-notice-freetype.md)
matches `samples-8.md:248–416`. The [second](cargo-data-followup.md)
appears identically there at 422–590 and in `data-followup.md:1438–1606`.
The two URLs differ between editions. Keep both versions unaltered in
the corresponding sources. Keep the Team credit at
`data-followup.md:1116–1117` in binary documentation, respect the
advertising restriction and retain the limited Adobe patent conditions.

**Trust reference and BSD notice.** The [IETF 2009 terms](https://trustee.ietf.org/wp-content/uploads/IETF-TLP-4.pdf)
§3.c.iii cover the attributed unchanged [RFC 7230 prose](cargo-native-review.md)
and [RFC 6125 parenthetical](cargo-ports-followup.md). The
[Trust FAQ](https://trustee.ietf.org/about/faq/) calls for reproduction
of the applicable BSD text or legend for the ABNF code component.
The checker confirms the full §4.c text at `native-supplement.md:298–323`
with year 2014, allowing page layout in the Trust transcript. The RFC
attribution through line 285 and everything from the ABNF introduction
onward match the previous file byte for byte. The new text at lines
286–292 cites the effective date, version and exact clauses. The file's
SHA-256 is `0b941eb4ca6a7058b557598a8aa4682bfbcf65c3f5dbbd775460daa15119c419`.

The historical file at `af03720d` reproduces the §3.c–d text at lines
292–329 and the §4.c text at 336–361. [RFC 5378 §1.f](https://www.rfc-editor.org/rfc/rfc5378#section-1)
defines IETF Documents as RFCs and Internet-Drafts. The Trust's PDF
does not establish that it is itself such a document or a covered
contribution. The new summary eliminates the need to rely on permission
for that optional quotation. This change does not clear historical copies.
No request was sent.

The [manifest and portable SPDX](../../tools/rust-qa/prototype/portable_sbom.py)
repeat the original Granit grant. The guide includes project prose.
CC0-1.0 applies to the SPDX data. A ZIP-level expression still needs to
account for these separate materials, the limited RFC excerpt rights
and the terms attached to the runtime texts. Keep the ZIP and MSI private.

### Repeat the source check

Use Python 3.13, curl, Poppler `pdftotext`, GNU coreutils and Bash.
The first command sequence retrieves only the public Trust document.
For offline replay supply the same verified PDF as `$out/tlp.pdf`.

```bash
set -euo pipefail
m=tools/rust-qa/prototype/msi
out=$(mktemp -d)
curl -fsSL https://trustee.ietf.org/wp-content/uploads/IETF-TLP-4.pdf -o "$out/tlp.pdf"
echo "7aa394e8d525ee3815c8b01ce84f4d83de8affe302143a228f8d5101867a3594  $out/tlp.pdf" | sha256sum --strict --check -
tlp=$out/tlp.txt
pdftotext -layout "$out/tlp.pdf" "$tlp"
python3.13 -IB -m unittest discover -s "$m" -p test_notice_collections.py
python3.13 -IB "$m/notice_collections.py" "$tlp" > "$out/collections.json"
echo "0c33dbb85519a248278e4ea3aa3be3da13a35a2f6f61d856f6b63a72fe47f95e  $out/collections.json" | sha256sum --strict --check -
```

This passed for the checkout. The report says `checkoutOnly: true`.
Retain `$tlp` for the package comparison. Stop on changed text or digest.

### Repeat with the actual pair

Use Linux with Python 3.13, `jq` and the completed cabinet checks.
Set `terms` to the verified `terms.json` from the offline replay above.
Set `artifacts` to the parent of the two extracted `windows-payload-*`
and two `private-rust-msi-*` directories. Use the current observer and set
`revision` to the full product hash from the verified transfer. Set `tlp` to the checked transcript.

```bash
set -euo pipefail
m=tools/rust-qa/prototype/msi
out=$(mktemp -d)
python3.13 -IB -m unittest discover -s "$m" -p test_notice_delta.py
for pass in 1 2; do
  python3.13 -IB "$m/notice_delta.py" "$revision" "$terms" "$artifacts" --tlp "$tlp" > "$out/$pass.json"
done
cmp "$out/1.json" "$out/2.json"
jq -e --arg rev "$revision" '
  ($rev == "af03720db80a6bea63d3183c8def3a8851b4f468") as $old
  | .revision == $rev and .synthetic == false and .distributionApproved == false
  and .targets.arm64.documents.divisionCredits == null
  and (if $old then .targets.x64.members == 1647 and .targets.arm64.members == 1644
         and .targets.x64.documents.divisionCredits == null
       elif $rev == "c77a5a00379ad3899d7860458a85ad81f07f77d2" then
         .targets.x64.members == 1648 and .targets.arm64.members == 1645
         and .targets.x64.documents.divisionCredits == null
       else .targets.x64.members == 1649 and .targets.arm64.members == 1645
         and .targets.x64.documents.divisionCredits.path == "repository/docs/rust/windows-division-notice.txt"
         and .targets.x64.documents.divisionCredits.sha256 == "98f5cf62d06475ed574207a73c0abafd645e37dcec46eb810b25d6ad1c71465c"
       end)
  and (.targets.x64.excerpts | length) == 1130 and (.targets.arm64.excerpts | length) == 1129
  and all(.targets[]; (.msiSha256 | length) == 64 and .licenseConcluded == "NOASSERTION"
    and (.documents.verbatimFSF | length) == 5 and (.documents.combinedCredits | length) == 20
    and (if $old then .documents.collections.quotations == 193
         and .documents.collections.uniqueQuotations == 168 and .documents.runtimeCredits == null
         else .documents.collections.quotations == 192 and .documents.collections.uniqueQuotations == 167
         and .documents.runtimeCredits.uniqueTexts == 42 and (.documents.runtimeCredits.sources | length) == 96
         and .documents.updatedNotice.sha256 == "0b941eb4ca6a7058b557598a8aa4682bfbcf65c3f5dbbd775460daa15119c419" end)
    and (.documents.references.present | length) == 31 and (.documents.references.linkOnly | length) == 3)
  and .targets.x64.documents.collections == .targets.arm64.documents.collections' "$out/1.json"
jq '.targets.x64.documents.combinedCredits' "$out/1.json"
```

The check binds the supplied MSI digest, build receipt, installed notice
hash and companion SPDX to the portable files. Stop if any digest differs.
For a synthetic replay use `--synthetic` and pass `$example` instead of
`$artifacts`. This mode reads only `$example/{x64,arm64}/result`, allows
historical fixtures with the original supplement and guide, rejects
mixed profiles and records no MSI hash. It cannot satisfy the product
check. Native Windows x64 installation remains untested here.

### SPDX File decision for the installed ZIP

**Retain `licenseConcluded=NOASSERTION` for the archive.** This is a
reviewed decision under [SPDX 2.3 §8.5](https://spdx.github.io/spdx-spec/v2.3.1/file-information/#85-concluded-license-field).
There are demonstrable grants inside the file. `NONE` would mean no
license is available. Sections 8.6 and 8.7 distinguish detected license
information from the terms governing the file. Keep the list of detected
terms in the worksheet while it is partial. The [observer](../../tools/rust-qa/prototype/msi/notice_composition.py)
copies the installed File record into `proposedFile`, verifies SHA-1 and
SHA-256 and adds a reason under `licenseComments`. It leaves both
companions unchanged. This JSON is supporting evidence, not a new SPDX
document or distribution approval.

The [AND operator](https://spdx.github.io/spdx-spec/v2.3.1/SPDX-license-expressions/#d43-conjunctive-and-operator)
can express simultaneous obligations once the applicable grants are
identified. A union of the license names visible in this ZIP would
include unselected alternatives, tests, third-party images and support
code absent from the archive. The project declaration covers original
project contributions. CC0-1.0 covers the SPDX data. Neither establishes
the terms of all quoted material.

**Initial member decisions.** The earlier report recorded 23 whole-member selections
on each architecture. These cover the project's guide (AGPL-3.0-only),
the CONNECT patch (MIT AND AGPL-3.0-only), the SQLite header
(`blessing`), ring's build script (ISC), five FSF license documents
(`LicenseRef-FSF-Verbatim`) and fourteen documents offering an MIT
choice. Each MIT choice requires the corresponding Cargo package's
permission notice. Keep the FSF texts as received, including both GPLv2
editions. The address and Library/Lesser references differ between them.
The copying permission matches in all five, allowing for line wrapping.

The [original text scan](#copying-obligations-and-limits) found no
selected match in **41 whole Cargo files** per architecture. The observer
assigns each a subject from the authenticated worksheet and checks the
full digest. The following counts are per package archive.

| Count | Text identified | Treatment |
| ---: | --- | --- |
| 14 | Ten COPYRIGHT files, two COPYING files, half's DEP5 and typenum's choice | Select MIT for these documents. Preserve all options. Keep the separate WHATWG, Unicode and test credits for the actual data. |
| 8 | Apache terms in adler2, three Fontations packages, two getrandom versions, rand and rand_core | Preserve all operative clauses. Compare the variants below. |
| 3 | Apache source headers for guillotiere, ring's Fiat input and shlex | Keep the headers and accompanying complete terms. |
| 11 | Six Zlib texts, two Unlicense copies, two Fuchsia BSD-2-Clause copies and one 0BSD text | Preserve the alternatives with all notices, including the Zlib source conditions. |
| 5 | Tectonic credit, once_cell permission, author list, image attribution and ring index | Preserve the donor grants and credits. The winit attribution identifies a CC BY-SA image. It contains no copy of that image. |

**Apache wording.** The [ASF permits reuse](https://www.apache.org/foundation/license-faq.html#mod-license)
of the unchanged license and explains cosmetic changes. The observer
compares sections 1–9 through the end marker with the
[ASF original](https://www.apache.org/licenses/LICENSE-2.0.txt), present
byte for byte in ten files including `encoding_rs-0.8.44/LICENSE-APACHE`
(SHA-256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`).
It counts repeated blocks within files separately. The successor fixtures
contain 194 occurrences in 186 x64 members and 193 in 185 ARM64 members.
Of these, 189 or 188 match after whitespace and HTTPS normalization.
Two point directly to the license URL. Three omit the clause markers
(a)–(d) in section 4 while retaining the wording of all four conditions.
No source text is normalized in the packages. Additional exceptions,
attributions and support notices outside the matched range remain
separate. In particular `ring-0.17.14/LICENSE-BoringSSL` includes the
Go and Chromium BSD terms after the Apache text.

**RFC excerpts.** For the new profile the observer checks the following
inclusive lines inside the digest-named text members, including comment
markers and line endings. The line numbers refer to the uncompressed
members, not byte offsets into the compressed ZIP.

| Prefix under `source-notices/` | Lines | Selected permission |
| --- | ---: | --- |
| `2e07242141d` | 6–10 | `LicenseRef-RFC7230-Excerpt` for the attributed unchanged prose |
| `2e07242141d` | 13–16 | BSD-3-Clause for the ABNF, including non-endorsement |
| `32f149eec64` | 3–4 | `LicenseRef-RFC6125-Excerpt` for the attributed unchanged parenthetical |

[SPDX §10.2](https://spdx.github.io/spdx-spec/v2.3.1/other-licensing-information-detected/#102-extracted-text-field)
shows how to represent an actual short reference when that is all the
file contains. The worksheet uses distinct local names for the two RFCs
and copies the precise references from the supplements into
`extractedReferences`, with links to the Trust terms. Keep the full
provisions available for review. The references confer no permission
to edit the quoted prose. The old profile omits the optional Trust
quotation from the observer output and leaves its separate question open.

### Complete documents in the LLVM-MinGW archives

The [document comparison](../../tools/rust-qa/prototype/msi/notice_documents.py)
accounts for every member alongside the earlier excerpt and generated
file checks. It puts every complete Cargo and repository file into one
retention group. The new report extends the earlier 23 selections to
**40** on each architecture. A group describes the copy to retain.
Only `selectedMembers` gives a whole-member license decision. Retain
each donor grant even if another license was chosen for the containing
package.

| Further decisions per architecture | Selection and scope |
| --- | --- |
| 3 | AGPL-3.0-only for the project's account of the [libc changes](../../rust/audit/notices/libc-resolution.md), [reduced sources](../../rust/audit/notices/reduced-sources.md) and arrangement of the [kit records](../../tools/rust-qa/kit-sources.json). This does not claim copyright in individual checksums. |
| 6 | MIT for the linebender_resource_handle AUTHORS, the [Tectonic header](cargo-notice-review-982ec3a9.md#two-additional-multi-range-checks) and cfg_aliases NOTICES, the earlier unicode-bidi AUTHORS and COPYRIGHT and the tracing-core once_cell credit. Keep both Tectonic and Katharos attributions and both tracing-core and once_cell grants. |
| 3 | Apache-2.0 for winit's attribution document, the [Fiat authors](rw02-combined-notices.md#fiat-authors-for-ring-01714) and Finagle's NOTICE. Preserve the Thrift attribution. The winit grant covers the descriptive text. The linked CC BY-SA keyboard graphic is absent. |
| 3 | FTL for the [FreeType overview, ftcalc header and FTL.TXT](cargo-notice-freetype.md#original-notices). Section 0 includes original documentation. Section 2 requires the license document unchanged, preservation of original copyright, recorded changes and the binary acknowledgement. The GPL alternative itself still has its verbatim-copy permission. |
| 1 | BSD-3-Clause for the 2017 Chromium header with simd-adler32. Keep its Google LLC condition separate from AccessKit's Google Inc. condition. |
| 1 | Unicode-3.0 for the UCD 16.0.0 readme accompanying the data files. Preserve the Unicode notice and marks. [Unicode License v3](https://www.unicode.org/license.txt) includes associated documentation. The [terms of use](https://www.unicode.org/copyright.html) treat standards and chart publications separately. |

**Package context.** The 499-byte [ring index](cargo-math-resolution.md#ring-grant-scope)
belongs to the [original Cargo package](https://static.crates.io/crates/ring/ring-0.17.14.crate).
The publisher explicitly listed the index and its four referenced files
in `package.include`. [Cargo's license field](https://doc.rust-lang.org/cargo/reference/manifest.html#the-license-and-license-file-fields)
describes the package. Keep the index unchanged with the Apache-2.0 AND
ISC package and all four documents. The index distinguishes ISC for
new code, file-specific terms for BoringSSL and two options for
once_cell. It supplies no separate choice for adapting the index itself.
For Granit retain the inherited and current notices, including both
licenses for each earlier contributor and Bourumir Wyngs' credit.
The observer checks both sets of four against the respective package's
own notice list. An unrelated archive member with a similar grant fails.

| Whole Cargo files by treatment | x64 | ARM64 |
| --- | ---: | ---: |
| Selected files outside the composites | 19 | 19 |
| Composite documents including the Tectonic notice | 9 | 9 |
| Apache bodies and separate header-only files | 173 + 3 | 172 + 3 |
| MIT bodies | 200 | 199 |
| Unicode bodies including 18 with additional IBM credit | 20 | 20 |
| ISC templates and two distinct plural disclaimers | 4 + 2 | 4 + 2 |
| BSD-3-Clause, BSD-2-Clause, 0BSD | 6 + 2 + 1 | 6 + 2 + 1 |
| Zlib, Unlicense and Boost | 7 + 2 + 1 | 7 + 2 + 1 |
| **Total** | **449** | **447** |

**Template controls.** Preserve all source bytes. Comparisons normalize
only the differences described here and the Apache comparison above.

- Of the standalone MIT copies, 182 or 181 have the standard body,
  15 omit the final period, two bytemuck copies explicitly retain the
  next paragraph and one once_cell text uses singular AUTHOR. Preserve
  every original credit, including separate authors for copies without
  a leading copyright. Ten repository copies also match the standard
  body, removing the C comment wrapper for RenderDoc.
- [ISC grants permission to reuse the license wording](https://www.isc.org/licenses/).
  The four matched bodies replace ISC as warranty subject with THE
  AUTHOR. The observer compares the complete body after whitespace,
  quotation and subject normalization. The publisher's permission is
  external evidence. The software grants still require the copyright
  and permission notices. Preserve the separate plural disclaimers
  of webpki and untrusted in their original forms.
- Both [Boost texts](https://www.boost.org/LICENSE_1_0.txt) match
  byte for byte. Preserve them in full. The object-only exception
  cannot excuse removing notices from documents. The two
  [Unlicense copies](https://unlicense.org/UNLICENSE) match after
  replacing HTTP with HTTPS. The 39 lines of Unicode terms agree
  with the publisher's version after accounting for the copyright
  periods. Keep the extra ICU and IBM credit at lines 41–46.
- The [CC0 legal code](https://creativecommons.org/publicdomain/zero/1.0/legalcode.txt)
  matches exactly. For [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode.txt)
  only the introductions and trailing whitespace differ. Two tabs
  correspond to four spaces each, an underscore in the considerations
  heading corresponds to a space and the publisher adds a blank line.
  The observer verifies both complete texts by digest. Apply CC0-1.0
  to those two legal texts alone under the policy above.
- The two [SIL OFL copies](https://openfontlicense.org/documents/OFL.txt)
  match from the license title onwards after folding whitespace and
  normalizing quotation marks. Keep each file with the copyright
  records of its fonts in the manifest, including Adobe's CJK credit.
  [OFL FAQ §§1.10 and 8.4](https://openfontlicense.org/ofl-faq/)
  distinguish supplying the full OFL with a font from reusing SIL's
  copyrighted wording in a different license.

**Composite documents.** In addition to the 20 credit files, the
observer records 50 consecutive spans in 12 documents. It records
four more in the [embedded x64 division notice](windows-division-notice.txt)
when present. The original `c77a5a00` and `af03720d` ZIPs have no
such entry. Each span includes original whitespace and final line
endings. Keep the project introduction with the 2018 Apache credit,
the 2013 source BSD conditions and the 2014 article BSD conditions.

- Preserve both atomic-waker grants, the Tectonic introduction and MIT
  notice, and each of the three MIT and two Apache copies in type-map.
  In libm retain the MIT grant, Apache contributor terms and remaining
  notice. Lines 228–256 match dpi's libm lines 23–51 exactly. Retain
  the musl, CORE-MATH and individual authors' credits.
- Keep the two package indexes above. In ring's `LICENSE-BoringSSL`
  retain the Apache body and both BSD-3-Clause texts. The
  [original support appendix](https://github.com/google/boringssl/commit/72bc2328b104dde7a60d0b513c5ea95e73d5ca18)
  survives unchanged in the [Apache-2.0 revision](https://github.com/google/boringssl/commit/33d1049b1f730d2725bb09b2256fd5fe4c46b17e)
  and the entire latter file matches ring's copy. Apply the project's
  Apache terms to the introductions at lines 205–211 and 241–245.
  The references to tests and build infrastructure do not establish
  inclusion of Go or Chromium software in a Windows executable.
- Keep each LLVM exception with the full Apache text. Preserve the
  third-party guidance and historical Illinois notices, plus libunwind's
  alternative MIT text. The MinGW runtime file has 12 spans. Keep ZPL,
  getopt, gdtoa, both Sun, musl and Wine conditions and the original
  [runtime credits](mingw-rights.md). The
  [packaging instructions](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/COPYING.MinGW-w64/COPYING.MinGW-w64.txt#L4-L21)
  explicitly allow copying the [complete file](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/COPYING.MinGW-w64-runtime/COPYING.MinGW-w64-runtime.txt)
  into a binary package. This covers keeping the commentary at lines
  209–221 in that context. It grants no BSD permission for Cephes code.

### Donor passages in the primary MIT set

The `MIT-primary` treatment names the containing package's choice.
The extended comparison fixes the set of 186 excerpt names and
records three more specific decisions in `donorExcerpts` on each
architecture. Preserve the original delta and apply these decisions
to the identified passages. Offsets below count bytes from zero
in the named donor source. Notice line numbers start at one.

| Prefix | Comparison and treatment |
| --- | --- |
| `d71cf1f002d` | All 2,319 bytes of the trie explanation from read-fonts' `scripts/gen_agl.py` match FreeType's `glnames.py` starting at byte 93,220. Select FTL. Preserve the [original terms](https://github.com/freetype/freetype/blob/80a507a6b8e3d2906ad2c8ba69329bd2fb2a85ef/docs/FTL.TXT) in [samples-8.md](../../rust/audit/notices/samples-8.md#freetype) lines 248–416 and the copyright, change and binary credits at lines 133–147. |
| `d45973124e8` | All 49 bytes of the input line in url's test data match web-platform-tests' `urltestdata.json` starting at byte 46,766. Retain the complete BSD-3-Clause grant at [portable-source-credits.md](../../rust/audit/notices/portable-source-credits.md#web-platform-tests) lines 260–270. |
| `e8c837bd79b` | Lines 5 and 6 of the 446-byte comment in read-fonts' `src/ps/encoding.rs` reproduce two Adobe mappings after removal of indentation and the Rust comment prefix. The 21 and 15 bytes occur at offsets 50,161 and 64,833 in `glyphlist.txt`. Select MIT AND BSD-3-Clause for the comment and mappings together. Keep Adobe's terms in [samples-8.md](../../rust/audit/notices/samples-8.md) lines 97–130. |

A fourth check **retains the MIT choice**. The entire 97-byte
`ccbfba72d4c` line in [read-fonts](https://github.com/googlefonts/fontations/blob/cd4aaef57887dd1d8a5875e38c406843e66c9cab/read-fonts/src/tables/post.rs#L103)
also appears in the [original 2022 table](https://github.com/googlefonts/fontations/blob/100dc09b0d1d5cc36bc838514058d0b42c092fa3/font-tables/src/tables/post.rs#L155)
under the [original dual license](https://github.com/googlefonts/fontations/blob/100dc09b0d1d5cc36bc838514058d0b42c092fa3/font-tables/Cargo.toml#L5).
[Apple's Format 1 table](https://developer.apple.com/fonts/TrueType-Reference-Manual/RM06/Chap6post.html)
fixes the eight names at indices 137–144. The full sequence of 258 names
agrees with both linked Fontations revisions. [OpenType](https://learn.microsoft.com/en-us/typography/opentype/spec/post#version-10)
requires the same ordering. FreeType's `glnames.py` lines 93 and 96
contain those names in different formatting. Standard order alone
gives no reason to extend FreeType's license to the Rust line.
Similarly a URL in a comment cannot by itself establish copying an
answer from the linked page. These positive comparisons cannot establish
sole authorship of the other 182 excerpts.

**Boundary of the decision.** Several licenses require shipping their
texts intact. Permission to modify a license template independently is
not a prerequisite for doing so. The remaining question is which terms
apply to all material in the installed ZIP, including donor excerpts
and the combined documents. For example OFL §2 requires retaining the
font notice, while SIL reserves rights in the license wording itself.
A final SPDX expression may combine several grants. It must distinguish
permissions covering the included texts from those governing software
described by them. Preserve the required notices and `NOASSERTION`
for the archive pending that mapping. A catch-all LicenseRef would
obscure missing evidence. SPDX §10.2 requires the actual text or a
short reference found in the material.

### Selected excerpts and composite terms at 35097ab0

The [supplemental comparison](../../tools/rust-qa/prototype/msi/archive_portions.py)
preserves both [original installers](candidate-artifacts.md#division-credits-at-35097ab0)
and the existing composition report. For the 186 `MIT-primary` members
on each architecture, the manifests agree on all **193 package
associations and 324 source ranges in 44 crates**. The Windows source
kit supplied the actual files. For libm and read-fonts the comparison
used the projected archives. The matching ARM64 manifest identifies
those same sources. This check covers the text in the installed ZIP,
including comments in tests. It cannot establish which code was linked.

Keep the [three specific donor decisions](#donor-passages-in-the-primary-mit-set)
above. Each of the remaining 183 has a complete MIT body associated
with each of its owners. There are 42 distinct permission files.
The reviewer selected MIT for **43 additional excerpts** per target.
These are separate from the 40 complete documents. The other 140 are
listed in `otherPrimaryExcerpts` and [reviewed below](#decisions-for-all-186-primary-excerpts). Preserve
all additional credits for the containing software.

| Passages | Evidence and scope of the MIT choice |
| --- | --- |
| 19 SPDX headers | Each names MIT directly or offers it as an alternative. Keep all original options and copyright lines, including the MIT-only libm headers. |
| 21 dual-license headers | Select the express MIT option for the header passages. Where multiple authors or packages share text, retain all associated notices. |
| `5395155e` | The 2013 Google header in brotli-decompressor's `src/context.rs` expressly states MIT. Retain the [Google permission](../../tools/rust-qa/workspace-http/notices/google-brotli-LICENSE). Keep Dropbox's BSD-3-Clause for the distinct material covered by it. |
| `1f2348b2` | [AccessKit](https://static.crates.io/crates/accesskit/accesskit-0.25.2.crate) reproduces the [Kurbo](https://static.crates.io/crates/kurbo/kurbo-0.13.1.crate) vector description. The 279-byte passage starts at offset 18,970 in `src/geometry.rs`. Its third and fourth lines match exactly. Restoring the two rustdoc links in the last line reproduces the entire 207-byte paragraph at offset 375 in `src/vec2.rs`. Keep both MIT grants, the separate 2018 Kurbo header at offset 222 in AccessKit and the original Kurbo attribution. |
| `ced9c843` | The final three lines of the 295-byte image comment reproduce the license heading and 2018 Guillaume Gomez attribution after removing Rust comment prefixes. [The full grant](../../rust/audit/notices/data-followup.md#documentation-macro) at lines 93–113 matches the entire [doc-comment 0.3.3](https://static.crates.io/crates/doc-comment/doc-comment-0.3.3.crate) LICENSE file. Keep both image and doc-comment permissions with the macro. |

**Mixed documents.** The extra comparison locates 71 occurrences of
the complete MIT permission and disclaimer in 65 fenced quotations
and five plain text sections. It collapses whitespace and permits the
missing final period when locating a body. This leaves surrounding
text and additional copying conditions in place. In particular,
retain the explicit following-paragraph condition in the
[bytemuck credit](../../rust/audit/notices/native-followup.md)
and the keyboard credits in [ports-supplement.md](../../rust/audit/notices/ports-supplement.md).

For [the XCB texts](../../rust/audit/notices/data-followup.md#licenseref-xcb-protocol)
the report traces the 20 quotations to all 32 original XML files and
the two separate COPYING files. Preserve the [joint record](cargo-data-followup.md#x11rb-protocol)
with the individual filename associations. Four XML files refer to
the common grant on lines 558–587. Keep the references and that text
together. The `composite.xml` quotation contains **three** grants.

- Lines 622–644 retain Josh Triplett's permission, warranty disclaimer
  and restriction on using author or institution names for promotion.
- Lines 646–665 require Oracle's notice including the next paragraph.
  Retain the entire disclaimer.
- Lines 667–685 retain Keith Packard's grant. Preserve the copyright
  in every copy, both notices in supporting documentation and the
  restriction on advertising and publicity.

The [separate utility COPYING](https://github.com/Airblader/xcb-util-xrm/blob/a17de570ab18bfd8b7b9bf23af9e0bb2249d02c9/COPYING)
matches lines 1087–1109 byte for byte. It ends with a restriction on
using the authors' and institutions' names for advertising and promotion.
Retain that paragraph with Ingo Bürk's 2016 notice. A standard MIT text
alone would omit this condition. The Windows archives contain these
credits even though the X11 backend is absent from both Windows editors.

### Decisions for all 186 primary excerpts

For the remaining **140 passages** the [decision list](../../tools/rust-qa/prototype/msi/msi_disposition.py)
selects MIT for the actual prose, comments and identifiers. It resolves
each abbreviated hash uniquely against the authenticated member list.
The review covered 29 Markdown passages, 29 other passages of at least
400 bytes and 82 shorter ones. Neither length nor a URL determined
the choice. Keep the complete grants from all associated owners.

- `bd4d3a65` quotes an earlier [arboard README](https://static.crates.io/crates/arboard/arboard-0.1.0.crate).
  Folding whitespace yields 180 bytes at offset 929 in version 0.1.0.
  Its manifest permits MIT. The entire historical grant occurs at byte
  17,019 in [ports-followup.md](../../rust/audit/notices/ports-followup.md).
  Preserve both current and historical notices including the 2017
  Weinstock credit.
- For `c94f001d` read “both” with the explicit alternative in
  `rand-0.10.4/COPYRIGHT`. Select MIT. Keep Unicode-3.0 for the
  unicode-ident data separately from the MIT prose.
- Keep the Malczak permission attribution (`05092cc5`), Sean Barrett's
  MIT grant for the PNG port (`df5c13df`), the 2017 Twitter notice
  and Apache-2.0 for Finagle code (`757afe4e`), and 0BSD for the hexf
  parser adapted by Naga (`789daf1d`). The MIT choices cover the
  passages describing these contributions.
- Keep MIT for the [standard post names](#donor-passages-in-the-primary-mit-set)
  and the six identifier entries. The question links identify sources.
  A link alone supplies no evidence that the passage reproduces the answer.

Together with the 43 selections and three donor decisions, this gives
**183 MIT, one FTL, one BSD-3-Clause and one MIT AND BSD-3-Clause**
in each archive. The [reconciliation](msi-rights-35097ab0.md#reproduce-the-supplemental-reports)
requires a disjoint and complete set with identical choices across
architectures. The group label `MIT-primary` in the earlier report is
preserved as input. These decisions do not cover the whole ZIP.

### Individual terms in the twenty mixed credits

The [passage review](../../tools/rust-qa/prototype/msi/archive_rights.py)
assigns a treatment to **192 quotations and 21 credit sections**. It
rejects missing and overlapping assignments. All introductions, change
records and attributions are included in the document digests. Two
documents have no fenced quotations. The selections describe the
material covered by each notice. The program checks permission to copy
license wording separately where the publisher states it explicitly.

**ISC.** The [publisher](https://www.isc.org/licenses/) expressly allows
use, copying, modification and distribution of the license text with
or without fee. Apply that permission to the ISC wording in the
[reconstructed render-tree notice](../../rust/audit/notices/ports-followup.md#terminal-colors-in-codespan-reporting).
Keep the software attribution, inclusion clause and disclaimer.
The comparison covers each complete permission and disclaimer after
folding whitespace, stripping leading comment markers and replacing
the warranty subject. The 35097ab0 pair contains the same matching
members on both architectures.

| Wording | Full Cargo members | Repository credits | Source excerpt members |
| --- | ---: | ---: | ---: |
| THE AUTHOR | 5 | 2 | 42 |
| THE AUTHORS with the plural verb | 2 | 1 | 8 |
| 0BSD without the inclusion clause | 1 | 3 | 0 |

The earlier comparison found ten plural matches. Including shell
comment markers in the comparison reveals one more.
The extra member starts with `8400a22b`. Keep Brian Smith's 2020
credit in that untrusted excerpt with the package license.
One document can contain more than one variant. Retain the plural
texts as received. Do not remove the inclusion clause where it occurs
or transfer it to hexf-parse or the Rand dedication. For picoquic
the entire 2020 file header matches the first twenty lines of the
[upstream test](cargo-ports-resolution.md#rustls-test-data).
Keep the separate Private Octopus warranty disclaimer.

**Complete documents inside other credits.** Seven quoted blocks match
the entire older Rust MIT file beginning with the permission. That text
also equals the bytes starting at offset 45 in the newer edition, which has
a leading contributor credit. Keep all three newer copies intact.
The 0.36.0 rustix crate supplies the same older text and exactly the
choice at lines 542–570 in `portable-source-credits.md`. Take its MIT
option and retain the contributor and Rust credits with the grant.
This evidence covers the specific historical copies only.

| Containing credit | Original reproduced | Start offset in the member | Bytes |
| --- | --- | ---: | ---: |
| pxfm | libm license including Apache text and musl notice | 7,342 | 14,088 |
| pxfm | Boost license for the SLEEF overlap | 21,910 | 1,338 |
| pxfm | LLVM libc including exceptions and historical NCSA | 31,057 | 15,140 |
| vello | tiny-skia including both authorship lines | 5,630 | 1,564 |
| vello | Skia | 7,431 | 1,507 |

The JSON offsets for these five comparisons are relative to the
**section**. The table uses zero-based offsets from the beginning of
the **file**. Preserve all five texts even where their respective current
source decisions select only one option.

**Other conditions.** All seven HarfBuzz blocks retain the Old MIT
permission and both disclaimer paragraphs. Grigori Goronzy's ISC grant
remains separate. Six FreeType blocks carry the Adobe patent grant,
including termination on filing the specified patent litigation.
Keep all six with the applicable copyright lines and original FTL.
The ICU 78.1 publication matches the Unicode and older IBM terms at
byte offsets 0 and 2,361. The older ICU permission requires both
notices in supporting documentation and prohibits promotional use
of a holder's name without written authorization. Preserve that
text alongside Unicode-3.0.

Both full copies of each W3C edition match their publisher's wording
after HTML rendering, whitespace folding, list marker removal and
using © for (c) in the 2015 example. Preserve the separate source
short notice, original rights holders, change notices and user-visible
full text. Keep the 2009 WHATWG document grant with the alias data.
The 692-byte RFC 6125 legend at `ports-followup.md:313–326` matches
byte offset 1,526 of the RFC. Preserve the unmodified legend with
the RFC and author attribution under the [excerpt permission](#reproduction-of-the-20-mixed-credit-files).

**Boundary.** The individual decisions cover retaining the notices with
the cited material. The check does not claim general relicensing rights
over third-party license templates. Whole-member decisions for the
remaining license documents and the scope of rights in the combined
ZIP still require review. Keep `NOASSERTION` and both original SPDX
companions unchanged.

### Repeat the individual credit review

Use Linux with Bash, Python 3.13, curl and GNU coreutils. Start at the
observer root. Set `archives` to the [verified Actions archive directory](candidate-35097ab0.md#verify-the-transfer)
or the corresponding original private QA ZIP. Use a matching full
revision with a checked-in candidate digest list. Keep the cabinet
readback as a separate prerequisite. The observer reconciles the
portable bytes with the build and installed-file records.

```bash
set -euo pipefail
umask 077
revision=35097ab0763ca096a4f72f31693caed26507bf6c
m=tools/rust-qa/prototype/msi
inputs=$(mktemp -d)
while read -r name url; do
  curl -fsSL "$url" -o "$inputs/$name"
done <<'SOURCES'
rfc6125.txt https://www.rfc-editor.org/rfc/rfc6125.txt
html https://raw.githubusercontent.com/whatwg/html/db4073e8c076e573c65497f3e0038158cee2139b/index
hb https://raw.githubusercontent.com/harfbuzz/harfbuzz/a0fc099681a69ae40665fbea74982a2e9d7a5260/COPYING
icu https://raw.githubusercontent.com/unicode-org/icu/049e0d6a420629ac7db77256987d083a563287b5/LICENSE
pico https://raw.githubusercontent.com/private-octopus/picoquic/be0d99e6d4f8759cb7920425351c06a1c6f4a958/picoquictest/multipath_test.c
apachetext https://www.apache.org/licenses/LICENSE-2.0.txt
skia https://raw.githubusercontent.com/google/skia/220fef664978643a47d4559ae9e762b91aba534a/LICENSE
tiny https://raw.githubusercontent.com/linebender/tiny-skia/68b198a7210a6bbf752b43d6bc4db62445730313/LICENSE
idna https://www.unicode.org/Public/idna/16.0.0/IdnaTestV2.txt
puny https://raw.githubusercontent.com/mathiasbynens/punycode.js/9e1b2cda98d215d3a73fcbfe93c62e021f4ba768/LICENSE-MIT.txt
libm https://raw.githubusercontent.com/rust-lang/compiler-builtins/dfd2203a4d6110820ad7bb65cafe1bf331a03a3d/libm/LICENSE.txt
llvm https://raw.githubusercontent.com/llvm/llvm-project/f7a21a837c57ef182bee364923e92308d36c2d0d/libc/LICENSE.TXT
oldmit https://raw.githubusercontent.com/rust-lang/rust/db5476571d9b27c862b95c1e64764b0ac8980e23/LICENSE-MIT
mit https://raw.githubusercontent.com/rust-lang/rust/160905b6253f42967ed4aef4b98002944c7df24c/LICENSE-MIT
rustix.crate https://static.crates.io/crates/rustix/rustix-0.36.0.crate
lcms https://raw.githubusercontent.com/mm2/Little-CMS/5176347635785e53ee5cee92328f76fda766ecc6/src/cmswtpnt.c
unicode https://www.unicode.org/license.txt
boost https://www.boost.org/LICENSE_1_0.txt
unlicense https://unlicense.org/UNLICENSE
w3c15 https://www.w3.org/copyright/software-license-2015/
w3c23 https://www.w3.org/copyright/software-license-2023/
isc https://www.isc.org/licenses/
SOURCES
python3.13 -IB -m unittest discover -s "$m" -p test_archive_rights.py
for pass in 1 2; do
  python3.13 -IB "$m/archive_rights.py" "$archives" "$revision" "$inputs" > "$inputs/$pass.json"
done
cmp "$inputs/1.json" "$inputs/2.json"
echo "908b492dbfb69d4c46a19257129c98b3cf1bc8437e60998e362f798745ed6b31  $inputs/1.json" | sha256sum --strict -c -
```

Expect eight passing tests and two identical reports. The recorded
hash applies to the 35097ab0 pair only. New MSI receipts and revisions
change the report digest even with identical credit texts. For a
new pair awaiting its checked-in list, pass `--manifest "$pins"`
with the independently verified SHA-256 list from the Actions records.

### Complete standalone Apache notices

**Retain all 180 x64 and 179 ARM64 documents unchanged with the
covered material.** The [whole-file check](../../tools/rust-qa/prototype/msi/apache_rights.py)
extends the comparison of sections 1–9 to the title, directions,
example, attribution and any separate header. It binds the original
bytes and package assignments before comparing wording.

| Complete document | x64 | ARM64 |
| --- | ---: | ---: |
| Sections 1–9 only | 44 | 44 |
| Sections with directions only, in rand_core | 1 | 1 |
| Sections with instructions and an unfilled example | 93 | 92 |
| Sections with instructions and an applied copyright field | 34 | 34 |
| Header before the terms in Granit, or after them in Fontations | 5 | 5 |
| Header alone in guillotiere, ring's Fiat input and shlex | 3 | 3 |

The [ASF reuse permission](https://www.apache.org/foundation/license-faq.html#mod-license)
covers the license wording. Section 1 defines the license by sections
1–9. The [ASF application instructions](https://www.apache.org/foundation/license-faq.html#Apply-My-Software)
authorize copying the example and replacing its fields. Nine documents
use braces in the directions. Seven of those retain blank fields and
two supply credits. Keep even the shortened directions in rand_core.
A complete [publisher copy](https://www.apache.org/licenses/LICENSE-2.0.txt)
is present in each ZIP for section 4(a), including for all three headers.

Whitespace and [HTTPS](https://www.apache.org/foundation/license-faq.html#httpsVhttp)
changes are cosmetic. The adler2 title points to the
[direct URL](https://www.apache.org/licenses/LICENSE-2.0), which returned
identical bytes. The [publisher's HTML](https://www.apache.org/licenses/LICENSE-2.0.html#redistribution)
uses a lower-Latin ordered list for section 4. All four items agree in
order and wording with the three Fontations copies lacking letter
markers. Treat these differences as presentation. Substantive changes
would require a new review, including the ASF naming restrictions.

The 42 populated fields on each target contain 20 distinct credits.
Preserve the contributor names and dates as supplied, both lines in
the five Futures notices, the 15 Microsoft credits and the Fiat title
and authors reference. These are attributions accompanying the works.
The ASF's permission covers the template. The attribution decisions
rely on the original donor notices, the application instructions and
the retention requirements in sections 4(c) and 4(d) where applicable.
No other third-party prose is left over in these files. Keep the
[Fiat authors](rw02-combined-notices.md#fiat-authors-for-ring-01714)
and Finagle NOTICE with their own packages, including the Thrift credit.

The check compares 176 or 175 files with their exact source-kit donors
and four with Git blobs. It also checks the two supporting records
against Git and the package lists. The 187 or 186 associated source
archives comprise 188 distinct inputs across both targets, including
the supplied projections. None has a basename containing `notice`
inside it, ignoring case. This filename check does not exclude
embedded attributions or replace the separate reviews of composite
documents. Keep all other notices and change records. The remaining
license documents and collective rights are still open. Keep both
ZIP conclusions at `NOASSERTION`.

Use the Linux prerequisites and original `archives` from the
[individual credit review](#repeat-the-individual-credit-review),
including the Windows x64 source kit. Git must have the candidate
commit locally. The observer checks the published text digest, the
relevant FAQ answers and the HTML list against the four clauses.

```bash
set -euo pipefail
umask 077
revision=35097ab0763ca096a4f72f31693caed26507bf6c
m=tools/rust-qa/prototype/msi
inputs=$(mktemp -d)
curl -fsSL https://www.apache.org/licenses/LICENSE-2.0.txt -o "$inputs/apachetext"
curl -fsSL https://www.apache.org/licenses/LICENSE-2.0 -o "$inputs/license-page"
curl -fsSL https://www.apache.org/licenses/LICENSE-2.0.html -o "$inputs/notice-html"
curl -fsSL https://www.apache.org/foundation/license-faq.html -o "$inputs/apache"
python3.13 -IB -m unittest discover -s "$m" -p test_apache_rights.py
for pass in 1 2; do
  python3.13 -IB "$m/apache_rights.py" "$archives" "$revision" "$inputs" > "$inputs/$pass.json"
done
cmp "$inputs/1.json" "$inputs/2.json"
echo "3619a19beb6a4d9f0c6f2100036dc73618c8a5a1689459427453b4a6cc40fcd2  $inputs/1.json" | sha256sum --strict -c -
```

Expect five passing tests and identical reports. The digest above is
specific to 35097ab0. For a successor supply its revision, matching
archives and verified digest list as in the individual credit review.

### Other standalone notices at 6860e960

**Keep the 266 x64 and 265 ARM64 notices intact with the relevant
material.** The [document check](../../tools/rust-qa/prototype/msi/standalone_rights.py)
compares 245 or 244 Cargo documents with the source kit and 21 on
each target with Git blobs. These counts exclude the standalone
Apache review, the selected members, composites, collections and Rust
runtime credits. Supporting credits referenced by the decisions can
also appear in those other groups. Count each ZIP path once.

**MIT.** The permission extends to associated documentation and
requires inclusion of the copyright and permission notices. Apply it
to the unchanged accompanying documents. The
[OSI text](https://opensource.org/license/mit) supplies a comparison
copy. OSI expressly disclaims authorship of the licenses it publishes.
The rights here come from each supplied grant. The
[X.Org preferred form](https://www.x.org/releases/X11R7.7/doc/xorg-docs/License.html)
independently matches both bytemuck copies including the explicit
requirement to retain the next paragraph. Retain the disclaimer in
every variant.

| Complete MIT members | x64 | ARM64 |
| --- | ---: | ---: |
| Standard permission and disclaimer | 192 | 191 |
| No final period | 15 | 15 |
| Explicit next paragraph | 2 | 2 |
| Singular author | 1 | 1 |
| **Total** | **210** | **209** |

The earlier comparison started at the permission. The new one also
checks the title, any comment wrapper and each credit against pinned
whole files. There are 176 or 175 populated attributions, including
the RenderDoc header and all 15 Microsoft lines. The other 34 on
each target have no attribution before the permission. Keep the
original text and the separate credits. A Cargo authors list does
not establish copyright ownership.

The observer compares all 212 or 211 associated source manifests,
reading a historical slash as OR. It checks every member basename
containing `authors`, `copyright` or `notice`, ignoring case.
All 14 survive under their own package, including the two unicode-bidi
Git copies that match the original AUTHORS and COPYRIGHT. This check
supplements the separate source-header review. Four packages have
associated MIT documents and no MIT option in their own declaration.

- Keep [AccessKit's family notice](cargo-license-decisions.md)
  alongside the Apache-2.0 declaration of accesskit_winit.
- Keep the [softbuffer credit](rw02-combined-notices.md) for winit's
  web cursor adaptation under the donor MIT terms. Winit declares
  Apache-2.0.
- Retain the once_cell option inside [ring](cargo-math-resolution.md#ring-grant-scope)
  with the separate Apache-2.0 AND ISC package.
- Keep [tinystr's earlier MIT terms](cargo-license-decisions.md)
  for the benchmarks and test alongside Unicode-3.0.

**Other 56 documents per target.** The decision applies to the actual
license copy or notice in the accompanying materials. It grants no
general permission to adapt third-party license wording.

| Files | Basis for retaining the complete copy |
| ---: | --- |
| 12 | Two BSD-2-Clause and ten BSD-3-Clause copies require reproducing copyright, conditions and disclaimer with binary distributions. Preserve the holder-specific endorsement restrictions. |
| 3 | Both MinGW ZPL-2.1 copies expressly require reproduction with binaries. Preserve the trademark, endorsement and dated change rules. The separate public-domain statement dedicates that file itself. Keep its disclaimer. |
| 7 | All operative [zlib terms](https://www.zlib.net/zlib_license.html) match the publisher's text after folding whitespace. Condition 3 protects the full notice in source distributions. Retain origin credits and mark source changes. |
| 7 | The [publisher permits copying and modifying the ISC wording](https://www.isc.org/licenses/). This covers the four singular and two plural templates and adler2's 0BSD wording. Keep the webpki exception and the untrusted comment. The 0BSD text omits the inclusion condition. |
| 21 | [Unicode v3](https://www.unicode.org/license.txt) covers associated documentation and allows the notice to appear there. Preserve the original dates and the additional IBM credit in 18 copies. |
| 2 | [Boost](https://www.boost.org/LICENSE_1_0.txt) includes covered accompanying documentation and requires the entire statement. Keep both copies. |
| 2 | The [Unlicense publisher](https://unlicense.org/) supplies the dedication as a template. Preserve each donor's exact text, including its link. |
| 2 | Both [OFL 1.1](https://openfontlicense.org/documents/OFL.txt) bodies match the publisher's text after whitespace folding. Under condition 2 keep the license and the five font credits in the manifest together, including Adobe's CJK credit. |

The combined scan verifies 239 distinct source archives, including
the supplied projections. The conclusion for the collective ZIP
remains `NOASSERTION`. No Windows application runs in this check.

Use Linux x64, Bash, Python 3.13, Git, curl and GNU coreutils.
Start at the observer root with the product commit available locally.
Set `archives` to the [verified private QA ZIP](candidate-6860e960.md#verify-the-transfer)
or its archives directory including the Windows x64 source kit.
Set `evidence` to the [separate MSI review ZIP](candidate-artifacts.md#wix-database-at-6860e960).
The observer verifies the original composition report before selecting
paths. Only the publisher downloads need network access.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
inputs=$(mktemp -d)
while read -r name url; do
  curl -fsSL "$url" -o "$inputs/$name"
done <<'SOURCES'
mitosi https://opensource.org/license/mit
xorg https://www.x.org/releases/X11R7.7/doc/xorg-docs/License.html
zlib https://www.zlib.net/zlib_license.html
isc https://www.isc.org/licenses/
ofl https://openfontlicense.org/documents/OFL.txt
dedication https://unlicense.org/
unlicense https://unlicense.org/UNLICENSE
bsl https://www.boost.org/LICENSE_1_0.txt
unicode https://www.unicode.org/license.txt
SOURCES
python3.13 -IB -m unittest discover -s "$m" -p test_standalone_rights.py
for pass in 1 2; do
  python3.13 -IB "$m/standalone_rights.py" "$archives" "$evidence" "$inputs" > "$inputs/$pass.json"
done
cmp "$inputs/1.json" "$inputs/2.json"
echo "bb03d527873fa7eca6fe204b8dcada3e9b6517738128db7f443fb4bc0753caf7  $inputs/1.json" | sha256sum --strict -c -
```

Expect six passing tests and two identical reports. A changed
reference or document requires review before reusing this decision.

### Separate credits for 34 MIT grants

**Preserve all 34 original documents and their associated notices on
each target.** The [source comparison](../../tools/rust-qa/prototype/msi/attribution_sources.py)
finds no missing marked line in this scope. Five grants have separate
source credits, eight have credits specific to other material or
options and 21 have no separate named claim in the scanned input.
Keep the permission and disclaimer even when the donor supplied no
name. Do not insert a Cargo author, maintainer or repository owner.

The check ties each installer to the previous standalone report and
reopens its own installed notice bytes. The two sets of grants, package
associations and 273 distinct supporting paths including the grants
match. The four AccessKit associations share one MIT document.
Across 37 source archives the observer reads 1,836 files. For ring
the scope is its vendored `src/polyfill/once_cell/` directory.
The architecture-specific selection of ring objects remains separate.

Every line containing `copyright`, ©, a parenthesized C before a year
or `Author:` must fall inside an exact installed copy or its recorded
byte range under the same package. Repeated lines must match at each
original location. Of 473 occurrences, 74 carry copyright attributions
and two name contributors. The other 397 include conditions, references
and blank fields. The 76 named occurrences reach 28 distinct installed
members. The line classifications apply to these pinned revisions.

| MIT document | Scope of the separate source credit |
| --- | --- |
| AccessKit family | Keep the 2021–2026 AccessKit Authors notices and the separate kurbo and Chromium headers. Retain the Chromium BSD conditions. |
| color | Preserve the 2024 Color Authors credit in the source files, generator and generated code. |
| half | The publisher's DEP5 explicitly identifies Kathryn Long and assigns the 2021 credit to `Files: *` under MIT OR Apache-2.0. |
| linebender_resource_handle | Retain 2022 and 2024 Raw Resource Handle Authors headers. Its AUTHORS list names Google LLC and Chad Brokaw as significant contributors and explicitly allows omissions. |
| rustc-hash 1.1.0 | Preserve the Rust Project Developers 2015 header. Do not extend that line to all of 2.1.3. |

**Eight narrower credits.** Keep Jonas Schievink's 0BSD attribution for
adler2 and both Crichton and Tokio lines in atomic-waker's third-party
file. In image retain the JPEG attribution separately from Guillaume
Gomez's MIT notice. In serde_json Alexander Huszagh is credited for
the lexical adaptation. In serde-saphyr keep cho-minsung and bradleyd
with their respective tests. For unicode-ident retain the Unicode data
credit. The current Unicode and IBM notices in tinystr do not establish
authorship of its earlier benchmarks. The Tokio and spin credits inside
tracing-core do not establish authorship of the once_cell comparison.

**Limits for the other 21.** The report lists each path under
`no separate claim found`. Preserve the unchanged grants and all
linked material, including the separate Victor Zverovich credit in
zmij. Both the ring and once_cell publishers supply MIT files without
a preceding attribution. Keep the [version limits for tracing-core and
tinystr](rw02-combined-notices.md) and the separate notices for adapted
code. These findings do not establish sole ownership or exclude
unmarked credits outside the scanned files. Individual rightsholder
identity remains unverified where the source is silent. The two
collective ZIP conclusions stay at `NOASSERTION`.

Use Linux, Python 3.13, Bash, curl and GNU coreutils. Start at the
observer root. Set `archives` to the verified original 6860e960 private
QA ZIP or its archives directory including the Windows x64 source kit.
Set `rights` to the separate
[MSI rights supplement](msi-coverage-6860e960.md) containing
`reports/standalone.json`. The twelve upstream comparisons below
check the exact sources or installed documents. Only half's DEP5
required CRLF conversion for comparison.

```bash
set -euo pipefail
umask 077
inputs=$(mktemp -d)
m=tools/rust-qa/prototype/msi
while read -r name donor; do
  curl -fsSL "https://raw.githubusercontent.com/$donor" -o "$inputs/$name"
done <<'DONORS'
half VoidStarKat/half-rs/8cc891f3e4aad956eca7fa79b1f42f87ecd141ae/.reuse/dep5
color linebender/color/598fae3faca4d17bbde51ec12c0d051102ef4541/color/src/lib.rs
linebender linebender/raw_resource_handle/bd8694ffca7550e8d569346c50de5fdcb5c51a7f/AUTHORS
tinystr zbraniecki/tinystr/4e4eab55dd6bded7f29a18b41452c506c461716c/LICENSE-MIT
accesskit AccessKit/accesskit/f3026222559c7f5f46d8f25cb7404de68eb149f0/LICENSE-MIT
accesskit-header AccessKit/accesskit/f3026222559c7f5f46d8f25cb7404de68eb149f0/accesskit/src/lib.rs
adler oyvindln/adler2/89a031a0f42eeff31c70dc598b398cbf31f1680f/LICENSE-0BSD
once matklad/once_cell/80fe900b21f6d76c1a2ed74d3343e8a3a88c46d0/LICENSE-MIT
json serde-rs/json/20572a6d066958542d79cdd6cf1a7cd9f0c8e1f8/src/lexical/mod.rs
ring briansmith/ring/2723abbca9e83347d82b056d5b239c6604f786df/src/polyfill/once_cell/LICENSE-MIT
image image-rs/image/76e57184f22772dad1138e96954e57945406b15e/src/lib.rs
atomic smol-rs/atomic-waker/9969a29ccd1fe298e2df7346849c0095ba303a64/LICENSE-THIRD-PARTY
DONORS
python3.13 -IB -m unittest discover -s "$m" -p test_attribution_sources.py
for pass in 1 2; do
  python3.13 -IB "$m/attribution_sources.py" "$archives" "$rights" "$inputs" > "$inputs/$pass.json"
done
cmp "$inputs/1.json" "$inputs/2.json"
echo "bd7c29b69fe5524db365ed847b2e4be7c1769ed199369b76f26770e35149d60d  $inputs/1.json" | sha256sum --strict -c -
```

Expect five passing tests and two identical reports. No Windows
execution or changes to the archives are required.

### Reproduce the supplemental archive comparison

Use Linux with Bash, Python 3.13, curl and GNU coreutils. Set `archives`
to the [verified archives directory](candidate-35097ab0.md#verify-the-transfer)
or the original private transfer ZIP. Set `reports` to the directory
containing the original `composition.json` and `delta.json` for this pair.
Only the three donor downloads need network access. The comparison
checks their SHA-256 values before reading any archive contents.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
inputs=$(mktemp -d)
curl -fsSL https://xorg.freedesktop.org/archive/individual/proto/xcb-proto-1.17.0.tar.xz -o "$inputs/xcb.tar.xz"
curl -fsSL https://raw.githubusercontent.com/Airblader/xcb-util-xrm/a17de570ab18bfd8b7b9bf23af9e0bb2249d02c9/COPYING -o "$inputs/COPYING"
curl -fsSL https://static.crates.io/crates/doc-comment/doc-comment-0.3.3.crate -o "$inputs/doc-comment.crate"
python3.13 -IB -m unittest discover -s "$m" -p test_archive_portions.py
for pass in 1 2; do
  python3.13 -IB "$m/archive_portions.py" "$archives" "$reports" "$inputs" > "$inputs/$pass.json"
done
cmp "$inputs/1.json" "$inputs/2.json"
echo "a4ae27bf6af8b446382a9a3d07db8774d44dcebb311db83fd045adc4b509d5b1  $inputs/1.json" | sha256sum --strict --check -
cp "$inputs/1.json" "$inputs/archive-portions.json"
```

Expect seven passing tests, identical reports and a matching digest.
Keep the supplemental report private. It grants no distribution
approval or blanket permission for the combined archive.

### Reproduce the composition review

Use the verified `terms` and `tlp` above. Set `archives` to the directory
of the **original** Actions ZIPs, `delta` to the actual paired comparison
above and `previous` to the original `af03720d` delta report
(`ee7cb9d2983cdac410f26c5a876b6f0bd84e1961a90498ce0b44300a47764adb`).
To regenerate the earlier report, repeat the actual pair comparison on
the [af03720d transfer](candidate-af03720d.md) in a separate directory.
Use the observer checkout containing the candidate SHA-256 list. The
command reads four original archives without extracting or running them.

```bash
set -euo pipefail
m=tools/rust-qa/prototype/msi
out=$(mktemp -d)
python3.13 -IB -m unittest discover -s "$m" -p test_notice_composition.py
for pass in 1 2; do
  python3.13 -IB "$m/notice_composition.py" "$terms" "$archives" "$tlp" "$delta" "$previous" > "$out/$pass.json"
done
cmp "$out/1.json" "$out/2.json"
jq -e '.distributionApproved == false and all(.targets[];
  .proposedFile.licenseConcluded == "NOASSERTION" and (.proposedFile.licenseComments | length) > 0
  and (.furtherCargoTexts | length) == 41 and (.selectedMembers | length) == 40
  and (.accompanyingIndexes.ring.retain | length) == 5
  and (.accompanyingIndexes.granit.retain | length) == 5
  and (.legalCodes | length) == 2 and (.donorExcerpts | length) == 3
  and ([.compositeParts[][]] | length) == (if .comparison.added["repository/docs/rust/windows-division-notice.txt"] then 54 else 50 end)
  and (.apacheIdenticalFiles | length) == 10)' "$out/1.json"
jq '.targets[] | {comparison, apacheOccurrences, accompanyingIndexes,
  cargo: (.cargoDocuments | map_values(length)),
  repository: (.repositoryDocuments | map_values(length)),
  spans: ([.compositeParts[][]] | length)}' "$out/1.json"
```

The extended report replaces the old `openIndex` field with
`accompanyingIndexes` and adds the groups, source references and
portions above. Its bytes differ from historical composition reports.
Keep the earlier reports intact. Both runs against each historical
pair reproduced the same new report using the original delta inputs.
To reproduce the original `c77a5a00` aggregate report digest, supply
the archived original `composition.json` or run the comparison from
`1edbda7a`. Preserve the exact input revision and existing checksums.

For `c77a5a00` both runs confirmed **1,643 x64 and 1,640 ARM64 identical
uncompressed members** relative to `af03720d`, the three regenerated
files, the changed native supplement and the added Rust runtime credits.
The observer also requires identical excerpt decisions. Replaying
`af03720d` itself must give zero changes and additions. The initial
in-memory checks used synthetic successor files and authenticated
historical evidence. They did not run the new installers.

To verify the donor offsets independently, keep `out` from the last
command. This additional check needs curl, network access to the three
pinned public sources and GNU sha256sum. The files are read as bytes.
Do not run the downloaded script. Expect three matching file hashes
and four matching ranges shared by both architectures.

```bash
(
  set -euo pipefail
  cd "$out"
  raw=https://raw.githubusercontent.com
  curl -fsSL "$raw/freetype/freetype/80a507a6b8e3d2906ad2c8ba69329bd2fb2a85ef/src/tools/glnames.py" -o glnames.py
  curl -fsSL "$raw/web-platform-tests/wpt/befe66343e5f21dc464c8c772c6d20695936714f/url/resources/urltestdata.json" -o urltestdata.json
  curl -fsSL "$raw/adobe-type-tools/agl-aglfn/4036a9ca80a62f64f9de4f7321a9a045ad0ecfd6/glyphlist.txt" -o glyphlist.txt
  sha256sum -c - <<'SUM'
29a58c2e66b2b516789c238377b6a209311c9fa1ccdc7ed3186fa17f0c9a834e  glnames.py
3f71e188f21f6cc0bbc25c7f6cc997fe2847de6893262c8bee539778e46117d2  urltestdata.json
a3b2f61ced9f3644cc0d4ecde5c59df34ca286c689d9484a43a710a81c466789  glyphlist.txt
SUM
  python3.13 -IB - <<'PY'
from hashlib import sha256
import json
from pathlib import Path
targets = json.loads(Path('1.json').read_bytes())['targets']
rows = targets['x64']['donorExcerpts']
assert rows == targets['arm64']['donorExcerpts']
assert {r['source'] for r in rows.values()} == {'glnames.py', 'urltestdata.json', 'glyphlist.txt'}
count = 0
for row in rows.values():
    data = Path(row['source']).read_bytes()
    for part in row['ranges']:
        start = part['offset']
        body = data[start:start + part['length']]
        assert len(body) == part['length'] and sha256(body).hexdigest() == part['sha256']
        count += 1
assert count == 4
print(count, 'donor ranges matched')
PY
)
```
