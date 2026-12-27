# Accompanying notice ZIPs in MSI 0.2.2518

For the intact accompanying copies in [6860e960](candidate-6860e960.md),
use the **44-term conjunction** in `supporting.json` for both
`third-party-notices.zip` files. The [observer](../../tools/rust-qa/prototype/msi/excerpt_decisions.py)
emits the exact SPDX expression and 17 extracted references per target.
The earlier [NOASSERTION decision](msi-obligations-6860e960.md) remains
in the historical evidence. The new assessment applies only to
redistribution alongside the corresponding works. It gives no general
permission to adapt templates, license the named works anew or publish
the packages.

## Source passages

The check verifies eight files from seven crates in the original x64
rebuild kit against the manifest and stored bytes in each installed
archive. The two projections come from the kit. Offsets in the report
are zero-based. The 1,130 x64 and 1,129 experimental ARM64 excerpts
now have 1,084 and 1,083 accompanying-copy decisions respectively.
The remaining 46 are factual path labels and identifiers.

| Member prefix | Bytes | Basis |
| --- | ---: | --- |
| `c47b94ad` | 2,564 | MIT for image's introduction and IJG for the quoted terms. The text from “In plain English” to vendor responsibility matches [README lines 262–306](../../rust/audit/notices/data-followup.md#jpeg-9areadme) after whitespace folding. Keep Lane and Vollbeding's 1991–2014 notice, complete README, changes and acknowledgement. |
| `684556f1` | 122 | ISC for the two comment lines. Replacing only the leading hash markers by double slashes gives the exact C credit at offset 771 in `poly1305_arm.c`, under Google's 2014 ISC header. Preserve that header, names and [donor statement](cargo-math-resolution.md#donor-checks). The determination covers no assembly instructions. |
| `0d11930b` | 101 | MIT for Fontations' Rust test expression. The assertion in `src/ps/cff/v1.rs` checks SID 393 of NotoSerifDisplay-Regular. Preserve the literal author, year and source string unchanged. It contains no glyph program. Keep separate OFL conditions on actual fonts. |
| `f758545d` | 46,268 | The pxfm README addition at byte 95 consists of project framing and the entire [credit document](../../rust/audit/notices/pxfm-credits.txt). The eight contiguous sections are recorded under `pxfmSections`. |

For pxfm preserve AGPL-3.0-only on project additions, BSD-3-Clause
for Bartoshyk, Zlib for Van Winkle, SunPro, MIT and BSD-2-Clause
for the respective math notices, BSL-1.0 for SLEEF and both CORE-MATH
MIT variants. Keep the 14,088-byte libm text including musl and the
15,140-byte LLVM copy including the [historical NCSA passage](msi-notice-scope.md#llvm-commentary-and-license-transition).
Use Apache-2.0 WITH LLVM-exception for current LLVM material. Keep the
[separate source choices](pxfm-review.md) and unselected offers intact.

**Four W3C detections.** Apply W3C-20150513 to the mandatory
accompanying notices themselves in this use. The [2015 grant](https://www.w3.org/copyright/software-license-2015/)
requires the full notice and pre-existing notices on redistributed copies.
Both source texts match the [cursor permission](../../rust/audit/notices/portable-source-credits.md#cursor-definitions)
from License through Disclaimers after folding whitespace and list
markers, dropping comment markers and equating (c) and © in the example.
The short notices identify winit 2021 and cursor-icon 2023. Preserve
both, all changes, visibility and promotion conditions.

**Two corrected queue entries.** The previous generator assigned one
BSD expression to both passages. The [futures-channel decision](cargo-license-decisions.md)
and actual `src/mpsc/queue.rs` distinguish Vyukov's named final
views disclaimer at `9e752188` (BSD-2-Clause-Views) and the crate's
standard-library adaptation note at `aadff3df` (MIT). Keep both notices.
The [Fossil wording](cargo-native-followup.md) adds “and contributors”
outside the variable field and retains a separate reference.

## Scope of the file conclusion

[SPDX 8.5–8.7](https://spdx.github.io/spdx-spec/v2.3.1/file-information/)
distinguish the applicable terms from detected text. Under
[Annex D](https://spdx.github.io/spdx-spec/v2.3.1/SPDX-license-expressions/)
the conjunction identifies simultaneous obligations on distinct parts.
The file conclusion combines the 27 scoped terms in `excerpts.json`
with the queue correction and these additional accompanying conditions.

- Use 0BSD for the [runtime grant](windows-rust-std.md), ZPL-2.1 for the
  MinGW project notices, SMLNJ for Lucent and the separate Marshall
  and pseudo-relocation permissions. Keep the complete [runtime collection](msi-composites.md)
  under the upstream bundling permission. The historical MinGW disclaimer
  reference already contains the dedication also identified in the binaries.
- Keep OFL-1.1 with the font credits, ICU with the IBM supporting
  documentation, libpng-2.0 with the PNG notice and Unlicense for the
  [easing donor](../../rust/audit/notices/ports-supplement.md).
  Preserve both template alternatives for memchr and byteorder-lite.
- The [mixed credits](msi-notice-obligations.md) supply the remaining
  W3C 2023, WHATWG, Pomax, Fossil, XCB including Packard, and Private
  Octopus texts. Retain the FTL and separate Adobe patent clauses.
  Keep the Granit inherited-credit requirement with all three MIT
  layers, including the complete text from the portable SPDX record.
  Each [local reference](https://spdx.github.io/spdx-spec/v2.3.1/other-licensing-information-detected/)
  reproduces actual license information from the supplied material.
- Preserve project documentation under AGPL and SPDX data under CC0.
  [Mechanical ordering](msi-spdx-6860e960.md#physical-arrangement)
  adds no identified license. The determination relies on the
  [full inventory](msi-coverage-6860e960.md) and accompanying-copy
  conditions. Citations, unselected offers, patent clauses on absent code
  and mentions of Wine or Cephes do not independently license this ZIP.

## Repeat the offline review

Use Linux, Python 3.13, Bash and GNU coreutils. Set `transfer` to the
directory containing the verified [private QA and obligations ZIPs](candidate-artifacts.md#copying-decisions-at-6860e960).

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
d=$(mktemp -d)
python3.13 -IB -m unittest discover -s "$m" -p test_excerpt_decisions.py
python3.13 -IB "$m/excerpt_decisions.py" "$transfer" --supporting "$d/supporting.json" > "$d/excerpts.json"
echo "252300b0939195e376d87e930c349008fbcdcded01ef990c63028f36a8f0b91b  $d/excerpts.json" | sha256sum --strict -c -
echo "4ee5327b74631bdecd8d528d589cddb7cfd4ca4d115eefa7c8ace8eaeb24d821  $d/supporting.json" | sha256sum --strict -c -
```

Five tests passed and both reports reproduced twice. For an independently
authenticated successor pair place the extracted notices in
`$next/x64.zip` and `$next/arm64.zip` and run

```bash
python3.13 -IB "$m/excerpt_decisions.py" "$transfer" --successor "$next" > "$d/compare.json"
```

Expect unchanged non-generated members and fresh offsets for the eight
reviewed passages. Review the guide, manifest, portable SPDX and successor
cabinet separately. The successor comparison and [installed-user checks](msi-notice-obligations.md#operator-checks)
were **not run** on real successor packages.
