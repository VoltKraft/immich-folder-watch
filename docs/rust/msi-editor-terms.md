# Graphics and font terms in the Windows editors

The [reader](../../tools/rust-qa/prototype/msi/editor_terms.py) compares
actual PE data with 33 source files from nine target libraries. It checks
the prior source selections, including the two modified kits, and eight
credits in the delivered notice ZIP. Apply these findings only to the
images identified by the report. Keep the [original installer documents](msi-llvm-review.md)
and all source obligations.

## What survives in each image

The initial comparison used the [c77a5a00 archives](candidate-c77a5a00.sha256).
The two editors agree on **54 complete arrays, 104,144 bytes**, plus
**1,300 HLSL strings**. Every array matched once in the initialized
`.rdata` section. The offsets are file offsets. The checker uses each
PE32+ preferred image base and section address when following pointers.
No Windows code runs.

| Portion | Observations per editor | Terms to preserve |
| --- | --- | --- |
| [HLSL lists](cargo-data-resolution.md#naga) | 809 reserved words, eight case-insensitive names and 483 scalar, vector and matrix names in order. All 1,300 pointers, lengths and values match, including Naga's writer constants. | MIT, NCSA and CC-BY-4.0. Include the Microsoft code and documentation grants, links and changes in [the supplied credits](../../rust/audit/notices/data-resolution.md). The compiler project supplies keyword inputs. This finding concerns data in the Rust backend. |
| [OpenType languages](cargo-data-17.md#harfrust) | 1,271 active mappings and 162 active zero-tag rows, 11,464 bytes in all. Commented mappings are excluded. | MIT, the HarfBuzz Old MIT variant and CC0-1.0 for the registry contribution. |
| [HarfRust shaping and Unicode](cargo-data-17.md#harfrust) | 176 script tags, seven other UCD arrays, Arabic, Indic, USE and emoji data and 33 syllable machine arrays. The comparison reconstructs packed code points and resolves named shaper categories. | MIT including Microsoft's Indic overrides, the separate Old MIT terms, the ISC notice and Unicode-3.0. Preserve the [complete donor list](../../rust/audit/notices/data-17.md). |
| [Unicode lookup data](cargo-data-review.md#rust-unicode-tables) | Three identifier arrays and three width arrays. Count only the main root and shared middle and leaf arrays for width. | MIT and Unicode-3.0. |
| [Kurbo quadrature](cargo-data-resolution.md#kurbo) | All 16 positive abscissae of the 8- and 24-point rules occur as binary64 values in each image. These are individual matches outside the complete-array count. | MIT and [LicenseRef-Pomax](../../rust/audit/notices/data-resolution.md#licenseref-pomax). The report extracts the original permission. Preserve the free source link. Individual mathematical constants alone cannot establish authorship. |

The checker skips the eight low-information to-state and from-state
flag arrays. Some have many possible matches. It does not infer exclusion
of code or data when an optimizer changes a representation.

## Ports in compiled modules

Eight Rust location records are checked by file pointer, byte count,
line and column in each editor. The records identify retained diagnostic
sites. They cannot establish that an entire surrounding module survived.

- [Skrifa](cargo-data-followup.md#skrifa) retains a site at the contour
  check immediately after the FreeType threshold in `blues.rs` line 326
  and another in CFF zone construction. [Read-fonts](cargo-samples-8.md#retained-sources)
  retains a site in the CFF number scaler at `ps/num.rs` line 261.
  Apply FTL to the FreeType contributions and MIT to the Rust
  implementations. Preserve the unaltered [FTL](../../rust/audit/notices/skrifa-0.44.0-FreeType-FTL.TXT)
  and the binary credits in [data-followup.md](../../rust/audit/notices/data-followup.md)
  and [samples-8.md](../../rust/audit/notices/samples-8.md).
- [Vello](vello-projection.md) retains a site **inside the rewritten
  estimator** at `flatten_simd.rs` line 447. Preserve MIT for the
  licensed inputs and AGPL-3.0-only for the project's edits. The
  remaining locations include Kurbo quadratic handling, gradient encoding,
  the [Vello CPU painter](cargo-data-17.md#vello_cpu) and WGSL number
  parsing. Keep the gradient implementations' MIT and BSD-3-Clause
  conditions, including [Vello](../../rust/audit/notices/vello-credits.txt)
  and [tiny-skia](../../rust/audit/notices/tiny-skia-BSD) notices.
  The WGSL position is outside the adapted hexadecimal conversion.
  The separate function comparison below resolves that question.

## Code retained at 35097ab0

The rebuilt editors use the [fixed build layout](windows-gnullvm.md)
and replayed LLVM-MinGW links. The reader matches each map section to
its exact object in a compiler-recorded Rust archive and compares the
mapped bytes to the editor. It omits the entire four-byte field for each
recognized relocation, including ARM64 instruction relocations. The
original compiler receipt and the complete editor must still agree.

| Architecture | Cargo libraries emitting code directly | Matched sections in seven libraries | Relocation fields | Compared bytes |
| --- | ---: | ---: | ---: | ---: |
| x64 | 74 of 127 | 22 | 1,355 | 86,107 |
| ARM64 | 72 of 127 | 11 | 305 | 18,924 |

The nine groups resolve these attribution questions for the selected sections.

- [Naga](cargo-data-resolution.md#naga) retains `parse_hex_float_parts`.
  Preserve 0BSD for the hexf adaptation and MIT for Naga.
- [Skrifa](cargo-notice-freetype.md) retains `normalize14`. Read-fonts
  retains `BcdComponents::value`. Apply FTL and the FreeType binary
  credit alongside MIT. The HarfRust mapping function
  `tags_from_script_and_language` agrees with the retained language data.
- Kurbo retains `arclen_rec` alongside the quadrature values. Vello
  retains `FocalData::create`, quality-2 bicubic painter code, the
  rounded blur and high-precision blend kernels. Keep the Skia and
  tiny-skia BSD-3-Clause terms and the blurrr MIT grant in
  [the renderer credits](../../rust/audit/notices/data-17.md). Kernel
  matches identify the enclosing implementations. No separate source
  expression is inferred for each inlined helper.

The contribution count covers non-empty Rust code sections owned
directly by Cargo libraries in the link map. It keeps runtime libraries
and application objects separate. The Cargo messages distinguish two
versions of miniz_oxide, even when both build for the same target.
Only 0.9.1 owns direct code in these maps. The absence of such code
cannot exclude data or generic and inlined contributions. For example,
unicode-ident and unicode-width have zero direct code bytes, yet the
six lookup arrays above are present.

## Three source contributions excluded from these links

Two Linux replays per architecture reproduced the original image with
all eight named entry points absent from the linker map. The positive
control reuses the same LLVM linker and every original input hash. It
adds only eight `-include:` arguments. Both controls retained all eight
symbols and the four checked internal markers. No control image ran.
The checker deletes the temporary outputs after each comparison.

| Source contribution | Original and positive observations | Scope decision for this pair |
| --- | --- | --- |
| [Kurbo fontTools ports](cargo-data-resolution.md#kurbo) | Force `approx_spline`, `cubics_to_quadratic_splines` and `from_parameters`. Internal `approx_spline_n` and recursive `fit_inside` appear only with these roots. | Keep Apache-2.0 for the cu2qu ports in the source kit. Exclude these discarded sections from the editor assessment. The retained quadrature rules and arc length implementation remain in scope. |
| [Read-fonts IFT](cargo-samples-8.md#retained-sources) | Force both `from_sparse_bit_set` and `from_sparse_bit_set_bounded`. The sparse bit set module marker appears only in the control. | Keep LicenseRef-W3C-2023 for the decoder source. These decoder sections do not add a W3C obligation to the editors. Check other W3C contributions independently. |
| [Skrifa language list](cargo-data-followup.md#skrifa) | Force `require_interpreter`, `LocalizedStrings::english_or_first` and the reconstructed epaint caller in `src/text/font_data.rs` `FontData::variation_axes`. Only the control has the localized strings marker and one complete Skia table. All 339 IDs, pointers, lengths and language tags match. | Keep Skia BSD-3-Clause in the source notices. Exclude this particular table from the editor assessment. The retained Vello adaptations independently require Skia credit. |

**The whole-file SPDX conclusion remains `NOASSERTION`.** These decisions
cover the identified sections and table. They cannot exclude other forms
of inlining or reuse. Compare remaining arithmetic, image codec and generic
contributions against the code that instantiates them. Preserve the
[separate program and runtime findings](msi-llvm-review.md) and source
credits. Do not copy all test and example licenses into an editor expression.

## Repeat the comparison

Use Bash and Python 3.13 at the observer root with the reviewed GUI
registry restored as in [the compiler comparison](windows-gnullvm.md).
Set `area` to the verified transfer directory and `results` to its
private review directory containing the matching `review.json`. Check
the original cabinet and portable files first. The reader validates
the two original payload ZIP digests against the corresponding
`candidate-*.sha256` list, then compares the installed editor and
notice digests and repeats the component checks.

```bash
set -euo pipefail
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p test_editor_terms.py
python3.13 -IB "$m/editor_terms.py" "$area/archives" "$results/review.json" > "$results/editor-terms.json"
jq -e '.distributionApproved == false and (.targets | length == 2) and
       all(.targets[]; (.retainedTables | length == 54) and
           (.retainedTables | map(.bytes) | add == 104144) and
           (.hlsl | map(.count) | add == 1300) and
           (.locations | length == 8) and .licenseConcluded == "NOASSERTION")' "$results/editor-terms.json"
```

Expect eight passing tests and `true`. When the review includes
`editorTerms`, the repeated result must agree exactly. Keep the original
source and documentation obligations even where a portion has no byte match.

For the function comparison, also install GNU binutils for `ar`.
Set `work_x64` and `work_arm64` to the respective preserved
`gnu-build` directories after each compiler comparison. Keep the
`target` tree, Cargo messages and linker map for each target.

```bash
python3.13 -IB "$m/editor_terms.py" "$area/archives" "$results/review.json" \
  --link-work "$work_x64" "$work_arm64" > "$results/editor-links.json"
jq '.targets | map_values(.codeEvidence | [
  (.directContributors.cargo | map(select(.mappedRustCodeBytes > 0)) | length),
  (.functions | flatten | length),
  (.functions | flatten | map(.relocationFields) | add),
  (.functions | flatten | map(.comparedBytes) | add)])' "$results/editor-links.json"
```

Expect the four counts in the code table for each architecture.
For `35097ab0` the reader also checks the digest of each complete
`codeEvidence` record. Two direct comparisons against the rebuilt
programs yielded identical records.

For the three exclusions use the two original `35097ab0` rebuilds,
including each `link.tar`, LLVM installation and sibling
`result/prototype-desktop/compiler.json`. Set `scratch` to an isolated
writable temporary directory outside both rebuilds with 600 MiB free.
Only the pinned host linker runs. Use a disposable Linux environment.

```bash
TMPDIR="$scratch" python3.13 -IB "$m/editor_terms.py" --control-work "$work_x64" "$work_arm64" \
  > "$results/editor-control.json"
echo "63085669e5078fc085544f667ad604843e39a6113e3e06523ace2b4f50b8ae1e  $results/editor-control.json" | sha256sum --strict --check -
```

Expect `OK` and `distributionApproved` false. Keep the report separate from
the two original SPDX documents.
