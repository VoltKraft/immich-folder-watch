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
immediately after `ports-17.md`. The two changes travel together.

- [The native supplement](../../rust/audit/notices/native-supplement.md)
  replaces the voluntary Trust quotation with a reference and an original
  summary. This changes one of the 57 original Git documents.
- [The Windows Rust runtime credits](windows-rust-std.md#windows-runtime-credit-file)
  add one document. The separately indexed `documents.runtimeCredits`
  checks its full digest, all **42** quoted blocks and the **96** source
  names. The source check matched all 94 entries in the authenticated
  Rust supplement plus the two compiler-rt files. Retain the notices for
  both date ranges and the full historical MIT grant.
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
  and (if $old then .targets.x64.members == 1647 and .targets.arm64.members == 1644
       else .targets.x64.members == 1648 and .targets.arm64.members == 1645 end)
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

**Member decisions.** The observer records 23 whole-member selections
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

**Remaining scope questions.** The 499-byte
[ring license index](cargo-math-resolution.md#ring-grant-scope)
identifies ISC for new code and separate terms for borrowed code.
Cargo's `Apache-2.0 AND ISC` describes the package. The index does not
specify which grant governs its own explanatory text. Retain the index
and both grants. Confirm the scope for this documentation before choosing
a narrower expression. For standalone texts such as the two OFL
documents, [the OFL FAQ §1.10](https://openfontlicense.org/ofl-faq/)
supports shipping the complete licenses with the fonts. That does not
establish an independent grant to modify the license documents as
font software. Distinguish copies required to accompany the product
from rights to the wording itself. Record the applicable permissions
for the remaining templates and composite documents by portion before
forming an archive-wide expression. These are limits on the conclusion,
not a finding that keeping a required notice is prohibited.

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
  and (.furtherCargoTexts | length) == 41 and (.selectedMembers | length) == 23
  and (.apacheIdenticalFiles | length) == 10)' "$out/1.json"
jq '.targets[] | {comparison, apacheOccurrences, openIndex}' "$out/1.json"
```

For `c77a5a00` both runs confirmed **1,643 x64 and 1,640 ARM64 identical
uncompressed members** relative to `af03720d`, the three regenerated
files, the changed native supplement and the added Rust runtime credits.
The observer also requires identical excerpt decisions. Replaying
`af03720d` itself must give zero changes and additions. The initial
in-memory checks used synthetic successor files and authenticated
historical evidence. They did not run the new installers.
