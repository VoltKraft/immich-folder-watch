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
