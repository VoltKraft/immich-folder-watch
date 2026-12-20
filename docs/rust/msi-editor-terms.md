# Graphics and font terms in the Windows editors

The [reader](../../tools/rust-qa/prototype/msi/editor_terms.py) compares
actual PE data with 33 source files from nine target libraries. It checks
the prior source selections, including the two modified kits, and eight
credits in the delivered notice ZIP. Apply these findings only to the
images identified by the report. Keep the [original installer documents](msi-llvm-review.md)
and all source obligations.

## Editor checks at 6860e960

Use `6860e9607a6d1a4e52ca5ead4f8699ad35b927c0` for the
[WiX package pair](candidate-6860e960.sha256). The previous
`35097ab0` results below remain tied to their own inputs. The
additional controls require the full product revision and match both
compiler receipts, the paired MSI review and the editor link report.
The default revision for the additional link controls remains
`35097ab0`.

Each editor retains the [graphics and font portions](#what-survives-in-each-image),
[codec and arithmetic selections](#codecs-and-arithmetic),
[pxfm data](#pxfm-in-the-editor-data-section) and
[Fontations tables](#freetype-tables-in-the-windows-editors) described
below. The executables changed. Both new link maps still match the
[section and byte counts](#code-retained-at-35097ab0). The additional
18 x64 and 14 ARM64 function locations agree with the new maps. Each
editor still includes three pairs of Fontations script and style tables,
plus the range and instruction tables. The direct pxfm data matches
remain 100,384 and 60,072 bytes respectively. Preserve all corresponding
grants. These checks cover selected portions and leave the complete
file conclusion at `NOASSERTION` for both editors.

To repeat on Linux x64, prepare the [two compiler trees](#repeat-the-comparison)
under `builds` including `build-x64/gnu-build`, `build-arm64/gnu-build`
and each sibling `result`. Set `inputs` using the [Fontations downloads](#repeat-the-fontations-checks)
through the two crate downloads.
Use the directory `archives` containing the original Actions ZIPs
and `reports` containing the matching `review.json`. Set `TMPDIR` to a private
temporary directory with at least 600 MiB free. Use Bash, GNU binutils,
coreutils and Python 3.13. Only the Linux host linker runs.

```bash
set -euo pipefail
umask 077
revision=6860e9607a6d1a4e52ca5ead4f8699ad35b927c0
m=tools/rust-qa/prototype/msi
out=$(mktemp -d)
work_x64="$builds/build-x64/gnu-build"
work_arm64="$builds/build-arm64/gnu-build"
python3.13 -IB -m unittest discover -s "$m" -p 'test_editor*.py'
cp "$reports/review.json" "$out/"
python3.13 -IB "$m/editor_terms.py" "$archives" "$out/review.json" \
  --link-work "$work_x64" "$work_arm64" > "$out/editor-links.json"
python3.13 -IB "$m/editor_terms.py" --revision "$revision" \
  --control-work "$work_x64" "$work_arm64" > "$out/editor-control.json"
python3.13 -IB "$m/editor_lut.py" "$builds" --revision "$revision" > "$out/editor-lut.json"
python3.13 -IB "$m/editor_portions.py" "$archives" "$out" --revision "$revision" \
  --check-link x64 "$work_x64" --check-link arm64 "$work_arm64" > "$out/editor-portions.json"
python3.13 -IB "$m/editor_rights.py" "$archives" "$revision" "$inputs" > "$out/editor-rights.json"
(cd "$out" && sha256sum --strict -c - <<'HASHES'
442cdec84a38961733bb4df61748cc30db8be25bf2db6740a8bb4c8167f50421  editor-links.json
2a1b48426acf43ca24c274ff251e15e5110c6865b0aaa5424f6ec5f9a4112a7e  editor-control.json
8fbe90612dcd6cabac8ce76ba4ca20d160998aedb866a71196a1ea048a1bffb2  editor-lut.json
6f42e3313501a44ec4b92e62fe67152d545e13404ebe910dabd8a3f80add6a6b  editor-portions.json
1bfd36181b19bc7628c5d7fffa97a715d0dacd230e0c76f88f15f468a5c4ef87  editor-rights.json
HASHES
)
```

Expect 47 passing tests and five matching digests. Both independent
link comparisons and the repeated controls passed. No Windows program
was run.

## Inlined rendering at 6860e960

The [rendering check](../../tools/rust-qa/prototype/msi/editor_rendering.py)
reopens both MSI companions, verifies the installed hashes and ties each
selected code section, including its relocations, to the complete linked
bytes in the [earlier comparison](#editor-checks-at-6860e960). Both editors
contain the following Vello 0.2.0 contributions. Preserve the Vello MIT
grant and the [individual donor terms](cargo-data-17.md#vello_cpu).

| Inlined operation | Installed evidence and decision |
| --- | --- |
| Skia cubic sampling | All six x64 and both ARM64 quality-2 painters reference seven distinct coefficient magnitudes from the Mitchell matrix. Recompute entries 00, 02, 03, 10, 13, 22 and 32 at B = C = 1/3, rounding after each single-precision operation. Entry 22 rounds to 1.49999976158. Some painters fold the sign into arithmetic. Preserve the signed operands in the report and the Google credits and BSD-3-Clause terms in the documentation. |
| Rounded blur | Each of six x64 and two ARM64 painters contains the scale and all three polynomial coefficients of the inlined `compute_erf7` helper. Keep the blurrr MIT notice for the surrounding adapted distance-field implementation. The constants alone do not establish authorship. |
| tiny-skia saturation | In one high-precision blend section per architecture, the RGB extrema, scaling of all three channels and zero-saturation masks agree with `set_sat` and `scale_sat_channel` in `highp/blend.rs` lines 313 onward. Keep the two original file credits and the [BSD-3-Clause text](../../rust/audit/notices/tiny-skia-BSD). |

The x64 check follows RIP-relative vector operands and scalar broadcasts.
The ARM64 check follows both immediate halves into the matching vector
duplication. The reported instruction positions are relative to the
corresponding section. Linux LLVM 19 disassembly confirmed each selected
instruction boundary. For saturation the checker compares two complete,
manually reviewed instruction ranges. In the first x64 blend section
`[0x2de, 0x36f)`, XMM11 holds the minimum, XMM12 the range and XMM0 the
requested saturation. XMM13–15 receive the scaled differences before
masking. In the ARM64 section `[0x25c, 0x2f4)`, V21 holds the minimum,
V22 the range and V19 the requested saturation. V20, V23 and V19 receive
the quotients. The zero comparison reuses V21 for all three masks.

The [shaping comparison](../../tools/rust-qa/prototype/msi/editor_shaping.py)
matches **eight additional complete arrays, 974 bytes per editor** outside
the original 54 tables. Each occurs once. The Thai mappings comprise
31 triples including four terminators. Both editors preserve 42 Arabic
joining transitions, 27 Hebrew dagesh forms, 128 MacRoman entries ordered
by encoded byte and 256 modified combining classes. HarfRust sets classes
84 and 91 to zero. The [HarfBuzz 13.0.0 definitions](https://github.com/harfbuzz/harfbuzz/blob/a0fc099681a69ae40665fbea74982a2e9d7a5260/src/hb-unicode.hh#L378-L379)
use 4 and 5. All other expanded values agree. The installed documentation
contains the five distinct copyright lines and the Old MIT terms of all
six reference files. Keep HarfRust's MIT text, the
[HarfBuzz grant and Unicode notice](../../rust/audit/notices/data-17.md#harfrust-0120)
and the [other component obligations](cargo-data-17.md#harfrust).

The [blend and outline checks](#blend-and-outline-checks-at-6860e960)
extend these observations to all five high-precision blend sections
and additional font processing.

### Repeat the rendering check

Use Python 3.13, Bash, GNU coreutils, the reviewed GUI registry and the
[two private ZIPs](candidate-artifacts.md#wix-database-at-6860e960)
in `transfer`. Set `hb` to the HarfBuzz 13.0.0 `src` directory. For a fresh
copy of just the six inputs, use the following optional download step.

```bash
set -euo pipefail
umask 077
hb=$(mktemp -d)
ref=a0fc099681a69ae40665fbea74982a2e9d7a5260
for name in hb-ot-shaper-{thai,arabic,hebrew}.cc hb-ot-cmap-table.hh hb-unicode.{cc,hh}; do
  curl -fsSL "https://raw.githubusercontent.com/harfbuzz/harfbuzz/$ref/src/$name" -o "$hb/$name"
done
```

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
out=$(mktemp -d)
python3.13 -IB -m unittest discover -s "$m" -p test_editor_rendering.py
for pass in 1 2; do
  python3.13 -IB "$m/editor_rendering.py" "$transfer/IFW-6860e960-private-qa.zip" \
    "$transfer/IFW-6860e960-msi-review.zip" "$hb" > "$out/$pass.json"
done
cmp "$out/1.json" "$out/2.json"
echo "7b937bbff59fbcde5ec0052b91945aba4ae5b0e3743fc66d2676b8c6dfb8bc7c  $out/1.json" | sha256sum --strict -c -
```

Expect nine tests and a matching digest. Both passes succeeded with
the cached sources. The optional download was not repeated. No Windows
code ran.

## Blend and outline checks at 6860e960

The [outline reader](../../tools/rust-qa/prototype/msi/editor_outline.py)
checks the same installed editor and notices against each MSI receipt,
the compiler records and the pinned
[link comparison](#editor-checks-at-6860e960). Both editors retain the
following portions. Apply these decisions alongside the earlier
[rendering checks](#inlined-rendering-at-6860e960).

### Saturation in all five blend sections

Both RGB saturation paths in `vello_cpu` 0.2.0
`src/fine/highp/blend.rs` lines 244–258 use the
[tiny-skia adaptation](cargo-data-17.md#vello_cpu). Keep MIT and
BSD-3-Clause, including the Google and Yevhenii Reizner credits. The
complete bytes of each section match the earlier link evidence. The
additional comparison covers both paths within each section.

| Target and section | Observations relative to the beginning of that section |
| --- | --- |
| x64 SSE4.2 | Range comparisons at `0x34a` and `0x57c`, with three packed divisions and three inverted masks per path |
| x64 AVX2 | Comparisons at `0x1d5` and `0x3a8`. Both paths use three packed divisions and inverted masks. |
| x64 two fallback sections | Comparisons at `0x836` and `0xdc3` in each. Both use a nonzero predicate and direct masks. Each region has five packed divisions with lane rearrangement. |
| ARM64 NEON | The extrema paths at `0x214` and `0x25c` converge at `0x290`. Both use the same three divisions and lane masks. |

### Outline sources and the CharString evaluator

Each editor has 478 defined COFF function names containing the Skrifa
outline path at 462 distinct addresses. These include 111 names
containing the CFF hint path, 88 with automatic hinting and 23 with
TrueType hinting. A type parameter can supply part of a symbol name.
The counts include aliases and do not assign an entire generic function
to the type's author.

The x64 editor retains 212 Rust location records at 203 distinct
file, line and column combinations. ARM64 has 213 at 204 combinations.
Both point into 24 source files whose FreeType references name 25 files.
The check also covers the **complete 63-file outline source tree** in
the original Skrifa 0.44.0 crate, including test material. The 39
revision and path pairs name 33 files in the
[reviewed headers](cargo-data-followup.md#skrifa), seven with Adobe
patent language. Preserve MIT for Skrifa, FTL for the referenced FreeType
ports, the binary credit, the change record and the applicable
[Adobe provisions](../../rust/audit/notices/data-followup.md#freetype).
A location record identifies the source position. It does not show
that every reference from that file contributed code.

The [CharString reader](../../tools/rust-qa/prototype/msi/editor_charstring.py)
matches the projected read-fonts 0.41.0 `src/ps/cs.rs` to the original
crate. Its 33 FreeType references include 29 to
[Adobe's interpreter](https://github.com/freetype/freetype/blob/80a507a6b8e3d2906ad2c8ba69329bd2fb2a85ef/src/psaux/psintrp.c).
The other four cite `psft.c`, `pshints.c`, `psobjs.c` and `cffgload.c`.
The original copyright lines match the
[installed credits](../../rust/audit/notices/samples-8.md#freetype).
The three Adobe files `psintrp.c`, `psft.c` and `pshints.c` also match the
full additional patent grant. It covers specified necessary claims and
terminates for the covered work on filing the patent litigation
described in those terms. Preserve the wording alongside MIT and FTL.

Each image has 88 distinct evaluator method addresses. Twelve
`evaluate_impl` instances call twelve operator implementations.
Each operator calls the evaluator and both curve forms, line, flex,
multiple-master blend and accented-character helpers. The report
records caller, instruction and destination file offsets for 172 x64
and 176 ARM64 direct calls. For these images LLVM 19 disassembly
confirmed the instruction boundaries of all recorded calls. The
portable check restricts relative branches to the named destinations
and pins the reviewed traces.

### CFF operand stack

Both images also retain locations in `read-fonts/src/ps/cff/stack.rs`
at lines 212, 316 and 365. The [stack comparison](../../tools/rust-qa/prototype/msi/editor_charstring.py)
now checks the five additional references and the actual implementations
of `div` and `apply_delta_prefix_sum` between successive symbols.
We used LLVM 19 to inspect the two original code ranges per target.
The tests compare those complete ranges including trailing alignment bytes.
Offsets below are hexadecimal relative to the function entry.

| Operation | x64 | ARM64 |
| --- | --- | --- |
| Division, 480 and 448 bytes | `0x8a–0x9f` shift by 16 and conditionally retain the fixed input. `0xd4–0x106` include the large integer check, second operand type and error index. | `0x80–0x98` select shifted or unshifted data. `0xd4–0x10c` check the range and the type flag and return the error index. |
| Delta prefix sum, 224 and 116 bytes | `0x30–0x8a` accumulate two values per iteration and update both type flags. An odd tail follows. | `0x2c–0x50` convert, accumulate, store and mark one result per iteration. |

The large Type 1 integer branch corresponds to
[psintrp.c](https://github.com/freetype/freetype/blob/80a507a6b8e3d2906ad2c8ba69329bd2fb2a85ef/src/psaux/psintrp.c#L1594).
Both implementations of the Rust range test use subtraction by 32,001
and an unsigned comparison with the representation of −64,001.
[psstack.c](https://github.com/freetype/freetype/blob/80a507a6b8e3d2906ad2c8ba69329bd2fb2a85ef/src/psaux/psstack.c#L138-L151)
lines 143 and 145 describe an empty stack and an integer type check on
pop. Line 193 returns zero for an out-of-range indexed read. Rust uses
indexed getters with its own error handling. The type check and fixed
conversion are visible in division. We make no separate finding of a
copied C underflow branch. The prefix sum cites
[cffparse.c](https://github.com/freetype/freetype/blob/57617782464411201ce7bbc93b086c1b4d7d84a5/src/cff/cffparse.c#L1431)
at an earlier revision. Only the documentation at lines 8–9 and 240–241
changed in the verified projection, replacing two quotations with project
descriptions. All five references remain.

Keep the read-fonts MIT and project change credits, the FTL obligations
and the 2007–2013 Adobe notice with the additional patent terms for
`psstack.c`. The 1996–2023 cffparse credit is present separately.
The decisions apply to the identified adaptations under the
[read-fonts review](cargo-samples-8.md#read-fonts). They leave the source
terms intact for all stack code. They do not assign every optimized
caller, including other glyph handling beyond the checked paths,
to the same donor. Keep `NOASSERTION` for each complete image and
AGPL-3.0-only for the combined program.

### Repeat the blend and outline checks

Use Python 3.13, Bash, curl, GNU coreutils, the reviewed GUI registry
and the [original two ZIPs](candidate-artifacts.md#wix-database-at-6860e960)
in `transfer`. Set `inputs` to the
[Fontations download directory](#repeat-the-fontations-checks)
containing `skrifa.crate` and `read-fonts.crate`. Copy the following
seven original inputs into a private directory.

```bash
set -euo pipefail
umask 077
ft=$(mktemp -d)
ref=80a507a6b8e3d2906ad2c8ba69329bd2fb2a85ef
for file in psaux/{psintrp,pshints,psft,psobjs,psstack}.c cff/cffgload.c; do
  curl -fsSL "https://raw.githubusercontent.com/freetype/freetype/$ref/src/$file" -o "$ft/${file##*/}"
done
ref=57617782464411201ce7bbc93b086c1b4d7d84a5
curl -fsSL "https://raw.githubusercontent.com/freetype/freetype/$ref/src/cff/cffparse.c" -o "$ft/cffparse.c"
```

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
out=$(mktemp -d)
python3.13 -IB -m unittest discover -s "$m" -p test_editor_outline.py
for pass in 1 2; do
  python3.13 -IB "$m/editor_outline.py" "$transfer/IFW-6860e960-private-qa.zip" \
    "$transfer/IFW-6860e960-msi-review.zip" "$inputs/skrifa.crate" "$inputs/read-fonts.crate" "$ft" \
    > "$out/$pass.json"
done
cmp "$out/1.json" "$out/2.json"
echo "3ade8241c7908436c8c2f27ce9b4ec44f9219604780bef79b2d4c756b07b5d43  $out/1.json" | sha256sum --strict -c -
```

Expect ten tests and a matching digest. Both passes succeeded with
the cached crates and the seven files from the two indicated revisions.
No Windows binary ran.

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
of inlining or reuse. Compare remaining generic contributions and code instantiated by
other libraries with the [separate program and runtime findings](msi-llvm-review.md).
Keep all source credits, including the permissions for tests and examples.

## Color, codec and arithmetic portions at 35097ab0

The [supplemental comparison](../../tools/rust-qa/prototype/msi/editor_portions.py)
binds both original portable payloads to the MSI readback and earlier
editor link reports. It checks **31 source files from ten libraries**
and **164 distinct notice members** per image. The original PE files
retain COFF symbols. Read only defined functions in `.text`, counting
18 selected locations on x64 and 14 on ARM64. Each address is relative
to the original code section. The report converts it to a file offset.
An absent symbol alone cannot exclude an inlined or generic contribution.

### Color and image data

- Both editors contain all 142 [CSS palette names](cargo-data-followup.md#color)
  in the generated order. Every Rust string pointer, length and pointed-to
  value agrees. The pointer table begins at file offset 29,173,616
  on x64 and 27,486,856 on ARM64. The retained `Flags` formatter calls
  `color_name`, which indexes that table. There is also a Vello CPU
  instantiation of the dynamic color formatter. This comparison covers
  names only. Check the RGBA array and palette parser separately.
  Retain MIT and the full [W3C terms](../../rust/audit/notices/data-supplement.md#licenseref-w3c-2023)
  with the [attribution and changes](../../rust/audit/notices/data-followup.md#palette).
  The report carries the extracted text. Check that recipients can find
  both documents. Retain the [Oklab MIT notice](../../rust/audit/notices/data-followup.md#oklab)
  for `Oklab::from_linear_srgb` and the reduced-precision matrices.
- Both links retain [moxcms](cargo-data-review.md#graphics-sources)
  `ColorProfile::rgb_to_xyz`. Keep BSD-3-Clause and the Little CMS MIT
  notice. The temperature port is a constant function. Repeating its
  four evaluations and the `XyY::to_xyzd` calculation finds the four X
  components and the D50 Z component as individual binary64 values
  in each image. No full triple matched. These are numeric observations.
  They do not prove inclusion of the conversion routine or establish
  its authorship. Preserve the MIT attribution conservatively.

### Codecs and arithmetic

| Contribution | Decision for these builds |
| --- | --- |
| [image](cargo-data-followup.md#image) | The actual features are BMP and PNG. The BMP encoder and separate PNG decoder instantiations for image and arboard are retained. Apply MIT. The JPEG module is disabled. Keep the IJG grant, README, change record and responsibility checks for the source kit. The IJG transform adds no condition to these two editor binaries. |
| [png](cargo-data-review.md#graphics-sources) | Both have the Paeth unfilter function. The x64 branch calls the stb adaptation. Preserve Sean Barrett's MIT notice. ARM64 selects the other scalar branch. Neither enables the unstable SIMD module. Keep libpng-2.0 for that module in source. |
| [simd-adler32](cargo-ports-review.md#ports-with-additional-terms) | On ARM64 the retained NEON update uses the Chromium port. Preserve MIT and BSD-3-Clause including both Chromium notices. The x64 image contains SSE2, SSSE3 and AVX2 updates under MIT. The NEON body is excluded by the architecture guard there. Preserve separate Chromium credits for other libraries. |
| [miniz_oxide](cargo-ports-review.md#ports-with-additional-terms), fdeflate and crc32fast | Keep the MIT notices. The deflate stream and fdeflate's `decompress_to_vec` entry point are present. The Zlib-covered inflate tests are inside the test-only module in miniz_oxide 0.9.1. Preserve Zlib for the source kit. The 4,096 CRC words and 512 literal/length and 32 distance words each match as one complete table. |
| [libm](cargo-math-resolution.md#libm-remains-open-for-the-original-archive) | Both have `asinh`, `acosh` and `log1p`. The two inverse functions call `log` and `log1p`. Keep MIT and SunPro. The distinct 1993 SunSoft and SunPro headers match the Cargo excerpts and lines 4–9 in the runtime credits. x64 also has named `rint` and `rintf` entries. Keep the complete reduced-source grants for other contributions. |
| [dpi](cargo-license-decisions.md#third-review-of-24-archives) | Both enable `std`. Keep Apache-2.0 for dpi and the separate MIT credits with the source-only `src/libm.rs` port. The target libm crate is a separate input. |

### pxfm in the editor data section

Both images contain **pxfm data**. The zero direct code count covers
only machine instructions. The [link control](../../tools/rust-qa/prototype/msi/editor_lut.py)
checked every nonempty mapped pxfm contribution. All are `.rdata`
sections without relocations. The x64 editor contains 100,384 bytes
from 15 objects and ARM64 contains 60,072 bytes from 16 objects.
Every section matches the input bytes in the captured pxfm archive.
Removing that input from a trial x64 link left unresolved references
from moxcms. Preserve the [complete pxfm terms](pxfm-review.md) in both
archives, including the upstream conditions and change record. Both
installed archives match the reviewed credit digest.

The separate PQ and HLG control evaluates both transfer functions in
moxcms 0.8.1 independently. The 4,096 little-endian words of each
table match the library. Neither complete array appears in the
original editors. Forcing `new_display_p3_pq`, `new_bt2020_pq` and
`new_bt2020_hlg` into the link produces each table exactly once per
architecture. This excludes those complete arrays only. Inlined
arithmetic and smaller derived values still require separate evidence.
The [supplemental replay](msi-rights-35097ab0.md#reproduce-the-supplemental-reports)
checks both links. Two passes produced `editor-lut.json` with SHA-256
`3864f91b2faa70f911073c302a856402f41c8710c71c085780e8a406b12d0c68`.

### Repeat the supplemental comparison

Use the verified [35097ab0 transfer](candidate-35097ab0.md#verify-the-transfer)
and the restored GUI sources. Set `area` to the transfer directory and
`results` to the directory containing the matching `review.json` and
`editor-links.json` from the [private evidence](candidate-artifacts.md#division-credits-at-35097ab0).
Run from the observer checkout with Bash and Python 3.13.

```bash
set -euo pipefail
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p test_editor_portions.py
out=$(mktemp -d)
for i in 1 2; do
  python3.13 -IB "$m/editor_portions.py" "$area/archives" "$results" > "$out/$i.json"
done
cmp "$out/1.json" "$out/2.json"
echo "cb0b7e5fad1ca4f0d82aa1ece12a6c362b521c45fb589357c01db4b4465953ca  $out/1.json" | sha256sum --strict --check -
```

Expect nine passing tests and matching outputs. Both replays passed.
To check each address and the three module exclusions against the
independent builds, set `work_x64` and `work_arm64` as below. Expect
identical output. Both additional link-map comparisons passed.

```bash
python3.13 -IB "$m/editor_portions.py" "$area/archives" "$results" \
  --check-link x64 "$work_x64" --check-link arm64 "$work_arm64" > "$out/maps.json"
cmp "$out/1.json" "$out/maps.json"
```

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

Expect nine passing tests and `true`. When the review includes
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
For `35097ab0` and `6860e960` the reader also checks the digest of each
complete `codeEvidence` record. Each pair reproduced its own records
in two direct comparisons against the rebuilt programs.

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

## FreeType tables in the Windows editors

The [Fontations comparison](../../tools/rust-qa/prototype/msi/editor_rights.py)
uses the two original payloads and MSI inventories. On `35097ab0` each
editor has **three copies** of the Skrifa script and style tables,
plus one contiguous set of Unicode ranges and one TrueType instruction
length table. The result applies to the actual compiled data, including
material that lacks a separate named function.

| Source | Match in each editor | Decision for this portion |
| --- | --- | --- |
| [Skrifa generator](https://github.com/googlefonts/fontations/blob/b373cdbc6043a791fb23b3e0f413649458f5e63a/skrifa/scripts/gen_autohint_styles.py#L11-L65) | All 61 script classes, 91 style classes and 213 blue-zone entries in each of the three copies. The check follows UTF-8 pointers, lengths, group and direction fields, combined flags and script references. It also reproduces all 433 generated ranges and matches 5,196 bytes. | Select MIT for Fontations. Preserve FTL for the [FreeType autofit inputs](https://github.com/freetype/freetype/tree/57617782464411201ce7bbc93b086c1b4d7d84a5/src/autofit). |
| [read-fonts](cargo-samples-8.md#retained-sources) | All 256 signed instruction lengths match [ttinterp.c](https://github.com/freetype/freetype/blob/57617782464411201ce7bbc93b086c1b4d7d84a5/src/truetype/ttinterp.c#L1137-L1157) including both negative lengths. The source projection preserves `opcode.rs`. | Keep MIT and FTL. The table describes TrueType instructions. The edited decoder tests are separate from these data. |

**Autofit sources.** At the cited FreeType revision the ten enabled
features in `afcover.h`, 60 scripts from `afscript.h`, 332 input ranges
from `afranges.c` and 211 blue-zone entries from `afblue.dat` agree
with the generator. Count optional Indic, CJK and vertical CJK entries.
Skrifa uses `LAOO` for `LAO`, escapes the Mongolian joiners and uses
its own flag values. The first covering script wins for overlapping
ranges. Only marks within that script's coverage receive its non-base
bit. The 2013–2023 copyright and license paragraphs from all five
autofit inputs including `afblue.h` agree after removing comment
prefixes with the shared notice at lines 1151–1158 of
[data-followup.md](../../rust/audit/notices/data-followup.md).
Retain this text, the 1996–2023 credit for `ttinterp.c`, the change
descriptions, both binary credits including [samples-8.md](../../rust/audit/notices/samples-8.md#freetype)
and the [unaltered FreeType License](cargo-notice-freetype.md).

**Separate script addition.** [Fontations added Nyiakeng Puachue Hmong](https://github.com/googlefonts/fontations/commit/dbabf02a92581042e552edcb1cb8fcb5e758bea5)
with two blue-zone entries and one range. The historical generator
agrees with the crate after changing three Rust visibility declarations.
The [workspace grant](https://github.com/googlefonts/fontations/blob/dbabf02a92581042e552edcb1cb8fcb5e758bea5/Cargo.toml#L19-L21)
offers MIT. The [upstream copyright change](https://github.com/googlefonts/fontations/commit/8bb3567cd58c4595497db7e975d9f68c99d8b198)
replaced Colin Rothfels with Fontations Developers in the 2019 line.
The rest of the MIT text is byte-identical. Both installed grants
match the updated upstream text. Keep the current credit for these
inputs. The whole editor retains `NOASSERTION`. The table checks
do not establish ownership of all inlined font and graphics code.

### Repeat the Fontations checks

Use Linux with Bash, Python 3.13, curl and GNU coreutils. Set `archives`
to the [verified Actions directory](candidate-35097ab0.md#verify-the-transfer)
or the original private transfer ZIP. From the observer checkout run

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
inputs=$(mktemp -d)
revision=35097ab0763ca096a4f72f31693caed26507bf6c
ft=https://raw.githubusercontent.com/freetype/freetype/57617782464411201ce7bbc93b086c1b4d7d84a5/src
for name in afcover.h afscript.h afranges.c afblue.h afblue.dat; do
  curl -fsSL "$ft/autofit/$name" -o "$inputs/$name"
done
curl -fsSL "$ft/truetype/ttinterp.c" -o "$inputs/ttinterp.c"
fontations=https://raw.githubusercontent.com/googlefonts/fontations
old="$fontations/dbabf02a92581042e552edcb1cb8fcb5e758bea5"
curl -fsSL "$old/skrifa/scripts/gen_autohint_styles.py" -o "$inputs/old-gen_autohint_styles.py"
curl -fsSL "$old/skrifa/Cargo.toml" -o "$inputs/old-Cargo.toml"
curl -fsSL "$old/Cargo.toml" -o "$inputs/old-workspace.toml"
curl -fsSL "$old/LICENSE-MIT" -o "$inputs/old-LICENSE-MIT"
curl -fsSL "$fontations/8bb3567cd58c4595497db7e975d9f68c99d8b198/LICENSE-MIT" -o "$inputs/updated-LICENSE-MIT"
curl -fsSL https://static.crates.io/crates/skrifa/skrifa-0.44.0.crate -o "$inputs/skrifa.crate"
curl -fsSL https://static.crates.io/crates/read-fonts/read-fonts-0.41.0.crate -o "$inputs/read-fonts.crate"
python3.13 -IB -m unittest discover -s "$m" -p test_editor_rights.py
for pass in 1 2; do
  python3.13 -IB "$m/editor_rights.py" "$archives" "$revision" "$inputs" > "$inputs/$pass.json"
done
cmp "$inputs/1.json" "$inputs/2.json"
echo "39e8491425f6b5836e9f15db6f431cfcdbb1685c3d8cea972407bd1142661220  $inputs/1.json" | sha256sum --strict -c -
```

Expect eight passing tests and matching outputs. For another pair
supply its full revision and use its own authenticated archive list
with `--manifest`. Repeat the comparison against those packages.
Keep the resulting report and digest separate from this baseline.

## Indirect editor inputs at 6860e960

The [scope comparison](../../tools/rust-qa/prototype/msi/editor_scope.py)
matches all 127 target libraries per editor to the compiler receipt and
previous linker map. Of the 53 x64 and 55 experimental ARM64 libraries
with zero direct Rust code bytes, 45 and 47 respectively have their
own archive digest in the link inputs. All 53 and 55 have source
decisions. Their notice references cover 329 and 354 distinct installed
members. Keep these distinctions even for a missing archive. Generic
code, data, native imports and compiler-generated contributions can
survive in other inputs. Keep the whole-file conclusion at
`NOASSERTION` pending the remaining component boundaries.

### Unicode categories in text layout

**Retain Apache-2.0 and Unicode-3.0 with MIT for the epaint callers.**
The observer expanded the 4,099 ranges of
[Unicode 16.0.0 DerivedGeneralCategory](https://www.unicode.org/Public/16.0.0/ucd/extracted/DerivedGeneralCategory.txt)
and the Rust source independently. All 1,114,112 code points agreed,
including unassigned and surrogate ranges. It used the 30 discriminants
and abbreviations from unicode-general-category 1.1.0, collapsed
identical 256-byte blocks in first occurrence order and rebuilt 4,352
little-endian 16-bit offsets. The 163 distinct blocks occupy 41,728
bytes. Each editor contains **two copies of both tables**, 100,864
bytes in total. The installed archive includes both the crate's Apache
license and the [Unicode license](../../tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt).

The [combining mark test](../../tools/rust-qa/gui/artifacts/text/epaint/src/text/unicode.rs)
uses Mn, Mc and Me. The two references to each array resolve inside
`Family::resolve_slow` and `text_layout::layout` respectively. The
x64 reader resolves RIP-relative LEA instructions and the ARM64 reader
checks the matching registers of each ADRP and ADD pair. The report
stores offsets relative to the code section for the instructions and
absolute file offsets for the data.

### Cursors, color and flag formatting

- Preserve **MIT AND W3C-20150513** for the [cursor definitions](../../rust/audit/notices/portable-source-credits.md#cursor-definitions).
  In both editors the egui-winit specialization of the CursorIcon debug
  formatter references 36 byte lengths followed by 36 signed relative
  string offsets. Resolving each offset from the table base recovered
  every variant in declaration order. The crate identifies names and
  descriptions derived from CSS. Keep both dated credits, source,
  change statement, full W3C notice and short notice together. This
  collective decision makes no claim that every short name has an
  individual copyright.
- Retain **MIT** for color's two sRGB gradient constructors and both
  iterator implementations specialized by vello_common. Preserve the
  [separate renderer terms](#inlined-rendering-at-6860e960). Neither
  complete 568-byte RGBA array nor 142-byte salt array from color's
  palette lookup matched the images. Keep the [W3C terms on the names](#color-and-image-data).
  This comparison leaves open a changed representation or inlined
  palette parser. All 28 [Peniko illustration links](cargo-data-review.md#graphics-sources)
  belong to documentation. None of those complete URLs appeared in the
  images. Keep the [W3C 2023 permissions](../../rust/audit/notices/data-supplement.md#peniko-061)
  on the copied descriptions. Use MIT for Peniko code.
- Retain **MIT** for all 22 distinct bitflags `parser::to_writer`
  specializations per editor. Preserve the CC BY terms for the
  [bitflags and presser policies](../../rust/audit/notices/portable-source-credits.md#contributor-covenant)
  and the [rustc-hash 1.1.0 policy](../../rust/audit/notices/portable-source-credits.md#rust-conduct-policy).
  Those separate Markdown documents add no Creative Commons terms to
  the formatter. The [rcc and Rustup cases](../../rust/audit/notices/portable-source-credits.md#rcc-and-rustup)
  are in thiserror's integration test. Preserve the rcc BSD conditions
  there. Keep the separate MIT selection for the library itself.
  For both hashbrown versions retain MIT and the [Abseil Apache
  conditions](../../rust/audit/notices/native-supplement.md#rust-ports-and-database-interfaces)
  on the SwissTable contributions. A crate name alone cannot identify
  which version produced an instantiation.

### Repeat the indirect editor checks

Use the [rendering check prerequisites](#repeat-the-rendering-check)
including the reviewed GUI registry and the same two private ZIPs in
`transfer`. The Unicode input may also be supplied offline.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
out=$(mktemp -d)
curl -fsSL https://www.unicode.org/Public/16.0.0/ucd/extracted/DerivedGeneralCategory.txt -o "$out/ucd"
echo "7676ab755a41ef82108460238569e60ad65c191ddafe61b36c6765ec1353f293  $out/ucd" | sha256sum --strict -c -
python3.13 -IB -m unittest discover -s "$m" -p test_editor_scope.py
for pass in 1 2; do
  python3.13 -IB "$m/editor_scope.py" "$transfer/IFW-6860e960-private-qa.zip" \
    "$transfer/IFW-6860e960-msi-review.zip" "$out/ucd" > "$out/$pass.json"
done
cmp "$out/1.json" "$out/2.json"
echo "bd7cf6412b4062563a424b9024c3b451f04ef80f74dc42785fdd84e31c81ac05  $out/1.json" | sha256sum --strict -c -
```

Both reports matched. Five tests passed on Python 3.12 and 3.13.
The observer ran no Windows code. User access to the notices after
installation and repair remains unverified.
