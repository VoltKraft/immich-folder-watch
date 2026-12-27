# Editor file decisions for MSI 0.2.2518

Apply the [reviewer's file conclusions](../../tools/rust-qa/prototype/msi/editor_decision.py)
only to `immich-folder-watch.exe` in the two [6860e960 packages](candidate-6860e960.md).
This supersedes the [earlier open editor decision](msi-editor-obligations.md)
in the separate review. Preserve both original installers and their
companions. This review grants no distribution approval.

The combined program remains **AGPL-3.0-only** under the
[program review](msi-rights-6860e960.md). The SPDX file expression also
accounts for the target library selections, individual adaptations,
runtime and five independent OFL fonts inside that file. Join the following
terms with `AND` for both architectures, with the additional x64 terms
below. Each term governs its own material. The font files retain the
OFL, including their name and redistribution conditions.

```text
AGPL-3.0-only AND 0BSD AND Apache-2.0 AND (Apache-2.0 WITH LLVM-exception)
AND BSD-2-Clause AND BSD-3-Clause AND BSL-1.0 AND CC-BY-4.0 AND CC0-1.0
AND FTL AND ISC AND LicenseRef-HarfBuzz-Old-MIT AND LicenseRef-MinGW-w64-PD
AND LicenseRef-MinGW-w64-pseudo-reloc AND LicenseRef-Pomax AND LicenseRef-Sun-2004
AND LicenseRef-W3C-2023 AND MIT AND NCSA AND OFL-1.1 AND SunPro AND Unicode-3.0
AND Unlicense AND W3C-20150513 AND ZPL-2.1 AND Zlib
```

**Windows x64** also requires `LicenseRef-MinGW-w64-Marshall AND SMLNJ`
for the [additional MinGW contributions](mingw-rights.md#matching-rights-to-material).
The report carries the complete expressions, seven extracted license
records on x64 and six on experimental ARM64. Keep the existing Sun
excerpt and both original 2004 credit variants. Their permission clauses
match after removing comment markers and normalizing whitespace.

## Evidence boundary

The reader checks the portable application link and the file digest,
then reads back the project tray icon and two MIT shaders beside all 19
[editor snippets](msi-snippets-6860e960.md). Each compiler receipt
accounts for 178 link inputs. These comprise 119
Cargo archives, 17 application objects, 20 Rust libraries, four startup
and symbol files, three MinGW archives, two LLVM archives and 13 import
archives. The native member list selects 34 x64 or 26 ARM64 MinGW objects
plus five LLVM unwind members in each file. Preserve the MIT terms for
Windows import descriptions. Treat the [support programs](msi-operator-obligations.md)
separately.

For each editor, the reader checks the application package, 127 target
library records and 14 host-only packages against 911 distinct installed
credit paths. The 14 host-only choices are MIT. Of the 127 target records,
74 x64 and 72 ARM64 have directly mapped Rust code. The comparison also
covers all 53 and 55 remaining inputs, including the eight archives per
architecture absent from the link. Retain the [earlier exclusions for
policies and tests](msi-editor-terms.md#cursors-color-and-flag-formatting).

The unit of review for the [Rust runtime](windows-rust-std.md#select-the-rust-terms-per-executable)
is the selected target library with its documented additions. In
particular, retain the bundled libm permissions with compiler_builtins,
including the Schultz and Sun grants. The separate x64 division notice
is installed in the x64 archive. Preserve the accompanying ARM64 credit
as [previously assessed](windows-rust-std.md#accompanying-division-notice).
A review requiring separate attribution of every optimized instruction
would need further evidence.

## Numerical and graphics contributions

The reader matches the pxfm archive digest and reads back all mapped
data against the [original section records](msi-editor-terms.md#pxfm-in-the-editor-data-section).
That covers 100,384 bytes in 15 x64 objects and 60,072 bytes in 16 ARM64
objects. Every identifier in the [pxfm selection](pxfm-review.md) has an
independent basis in each editor.

| pxfm term | Independent editor basis |
| --- | --- |
| BSD-3-Clause | moxcms and retained Vello adaptations |
| MIT | CRC table and retained Rust code |
| Apache-2.0 WITH LLVM-exception | LLVM unwind and compiler_builtins |
| Zlib | foldhash, including the named `hash_bytes_long` entry |
| BSD-2-Clause | Schultz permissions in the selected Rust math runtime |
| SunPro | retained logarithms and the Rust math runtime |
| BSL-1.0 | clipboard-win, including `raw::get_string`, and error-code |

The [power table comparison](msi-editor-obligations.md#pxfm-power-tables)
leaves the origin of individual transformed constants uncertain.
Whether a particular such contribution survived cannot change this set
of identifiers. Preserve every pxfm donor credit, change notice and
condition, including the precautionary SLEEF grant. The same reasoning
applies to unresolved specializations of the [graphics and shaping code](msi-editor-terms.md#inlined-rendering-at-6860e960).
Their reviewed source terms fit within the independently selected
grants after the exclusions below. Keep all HarfBuzz and FreeType
credits and the [additional Adobe patent conditions](msi-editor-terms.md#outline-sources-and-the-charstring-evaluator)
with the relevant ports.

For emath, retain MIT and the [Unlicense selection for AHEasing](cargo-ports-review.md#ports-with-additional-terms).
The installed excerpt identifies the derived module. The two
`cubic_out` bodies per editor subtract one, form the cube and add one.
The reader compares both multiplications, both constants and the return
at `.text` offsets 663808 and 1683328 on x64, 693752 and 1570084 on
ARM64. This is a selection for the credited module. The arithmetic
identity alone establishes neither copying nor exclusive rights.

Five direct inputs have additional source terms outside these files.
Keep CC BY-SA with the [arboard X11 and eframe macOS portions](cargo-ports-resolution.md#stack-overflow-contributions)
and the [four winit keyboard drawings](cargo-native-review.md#editor-bindings-and-documentation).
The Windows build excludes those two platform paths. The four SVG
references occur in documentation. The [codec feature checks](msi-editor-terms.md#codecs-and-arithmetic)
exclude the image JPEG transform and unstable PNG SIMD implementation.
Preserve IJG and libpng-2.0 for their respective sources.

## Repeat the review

Use Linux with Bash, Python 3.12 and 3.13 and the reviewed GUI registry
tree for arboard 3.7.0, eframe and emath 0.37.0 and winit 0.30.13.
Set `inputs` to the directory containing the original private QA, MSI
review and MSI obligations transfer ZIPs for 6860e960.

```bash
set -euo pipefail
umask 077
inputs=/path/to/private/transfers
out=$(mktemp -d)
m=tools/rust-qa/prototype/msi
for py in python3.12 python3.13; do
  "$py" -IB -m unittest discover -s "$m" -p 'test_editor*.py'
  "$py" -IB "$m/editor_decision.py" "$inputs" > "$out/$py.json"
done
cmp "$out/python3.12.json" "$out/python3.13.json"
sha256sum "$out/python3.13.json"
```

Both passes ran 63 tests and produced SHA-256
`bb512b44eda7cd6433e09d4a69c3dde8f5ee04992e5730d644eb3443176af1ee`.
For a successor, replace the receipts and independently reviewed
inputs, then repeat the target and notice comparisons before reusing a
conclusion. [Windows installation, repair and recipient builds](msi-obligations-6860e960.md#still-required-locally)
were not executed here.
