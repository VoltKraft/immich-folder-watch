# Source evidence and alternatives for pxfm and vello_common

See the [subsequent decisions](cargo-regular-2.md) for the modified
archives. The alternatives below are historical controls.

**This earlier review left both sources open.** This continues the
[earlier comparison](cargo-data-17.md). The [comparison supplement](cargo-math-8-sources.md)
records the matched files and upstream terms. No experiment changed
a regular kit, Cargo lockfile, distribution notice or package decision.

| Input archive | SHA-256 |
| --- | --- |
| pxfm-0.1.30.crate | `d55d956fa96f5ec02be2e13af0e20391a5aa83d6a074e3ad368959d0fab299ea` |
| moxcms-0.8.1.crate | `bb85c154ba489f01b25c0d36ae69a87e4a1c73a72631fc6c0eb6dde34a73e44b` |
| vello_common-0.2.0.crate | `bbb2141a2bca6e6d598e471fd4d1d7eed8e020aad6a28187edda07f091a325dd` |

## pxfm includes material matching two upstream projects

The [pxfm revision](https://github.com/awxkee/pxfm/tree/acf7acd00cfc845307eda7b7b2de19e42303de82)
offers BSD-3-Clause or Apache-2.0. Preserve Bartoshyk's BSD terms
when following the BSD option. Account separately for the following
upstream material.

- **LLVM libc.** [powf.cpp lines 846–974](https://github.com/llvm/llvm-project/blob/f7a21a837c57ef182bee364923e92308d36c2d0d/libc/src/math/generic/powf.cpp#L846-L974)
  and [powf.rs lines 605–738](https://github.com/awxkee/pxfm/blob/acf7acd00cfc845307eda7b7b2de19e42303de82/src/powf.rs#L605-L738)
  describe the same range reduction, degree-five approximation, error
  bounds and exponent split in the same order. Across the two files
  51 long lines and 62 numerical words match. The separate Rust
  `powf_tables.rs` shares 700 of its 893 words with this LLVM file,
  699 absent elsewhere in this upstream set. Other matches include
  21 lines of [dyadic arithmetic](https://github.com/llvm/llvm-project/blob/f7a21a837c57ef182bee364923e92308d36c2d0d/libc/src/__support/FPUtil/dyadic_float.h)
  and 27 lines of [acos](https://github.com/llvm/llvm-project/blob/f7a21a837c57ef182bee364923e92308d36c2d0d/libc/src/__support/math/acos.h).
  The LLVM headers specify **Apache-2.0 WITH LLVM-exception**.
  Preserve the [complete terms](cargo-math-8-sources.md#llvm-libc-terms),
  attribution and applicable notices. The compilation exception
  concerns embedded object code. Source distribution still needs
  section 4 review, including prominent change notices on modified
  files. The reviewed Rust headers on `powf.rs` and `powf_tables.rs`
  give Bartoshyk's BSD text without identifying the LLVM adaptation.
- **CORE-MATH.** The binary32 [compoundf implementation](https://gitlab.inria.fr/core-math/core-math/-/blob/df4d068f2408344133a0963b08b80ef6b0752fd2/src/binary32/compound/compoundf.c)
  shares 130 long lines and 448 words with `compound/compoundf.rs`.
  Preserve the 2022–2025 Alexei Sibidanov and Paul Zimmermann credit.
  The binary64 [erfc implementation](https://gitlab.inria.fr/core-math/core-math/-/blob/df4d068f2408344133a0963b08b80ef6b0752fd2/src/binary64/erfc/erfc.c)
  shares 99 lines and 409 words with `err/erfc.rs`. All 83
  comparison files contain the [same MIT permission and disclaimer](cargo-math-8-sources.md#core-math-credits-and-mit-grant)
  with varying credits. These comparison revisions do not establish
  when a port occurred or which historical credit block it carried.

Prefer an upstream account of the files translated and their revisions,
with retained credits and change notices. Map each adaptation and
review the unmatched code before concluding the archive. A combined
BSD and MIT notice alone misses the LLVM evidence.

### Comparison method

Compared all 259 Rust sources against 42 binary32 and 41 binary64 C
implementations and 148 LLVM libc files. The [source lists and digests](cargo-math-8-sources.md#comparison-set)
fix the corpus. Count distinct values per file for each comparison.

1. For text strip leading and trailing spaces, tabs, slashes and
   asterisks, then collapse whitespace to single spaces. Keep lines
   of at least 35 characters, excluding lines containing any of
   `copyright`, `license`, `redistribution`, `contributors`, `disclaimer`,
   `software`, `permission`, `warranty`, `liability`, `otherwise` or
   `merchantabil`, ignoring case during exclusion. Compare case-sensitively.
2. Remove underscores and apostrophes from the full source for the
   numerical comparison. Read isolated 8- or 16-digit hexadecimal
   words and the binary64 encodings of signed hexadecimal floating
   literals. Include binary32 encodings when exactly representable.
   Comments and code both contribute.
3. List pairs sharing at least three long lines or at least sixteen
   words unique to one upstream file. This yields 197 pairs covering
   97 Rust and 76 upstream files. The cutoffs prioritize review.
   A hit can reflect shared algorithms or constants. Absence of a hit
   provides no assurance of independent origin.

## Offline technical trials

The comparison used Linux x86_64, Rust 1.100.0 and the desktop
lockfile with SHA-256 `a64064e5eab61ad723b6e8c3cbca368b66778bf16bd898b1179a0e039030398f`.
The archived inputs and extracted source directories matched those
used by the original debug libraries. Each variant used a separate
source copy and direct Rust 2024 library compilation with the desktop
feature selection and existing dependencies. Only synthetic inputs
were used.

### Replacing pxfm calls inside moxcms

Only moxcms declared a direct ordinary dependency on pxfm in the
reviewed desktop source set. A scratch moxcms library compiled without
passing pxfm to rustc. An internal module supplied the imported
functions via Rust floating-point methods, including `sin_cos`, two
nested `hypot` calls for three dimensions, base-ten `powf` for
`exp10`, and `powf` for both power paths. The original PQ and HLG
constant builders need compile-time operations. A separate generator
evaluated the same moxcms formulas using standard-library functions
at runtime, then emitted literal arrays in place of the builders.

- All 4,096 entries in each of `PQ_LUT_TABLE` and `HLG_LUT_TABLE`
  matched the original.
- For every input `i / 65535` from zero through one, compare both
  `gamma` and `linearize` for all 16 defined transfer curves excluding
  Reserved and Unspecified. Of 2,097,152 finite results, 6,336 differed
  in binary64 representation. The maximum absolute difference was
  5.51 × 10⁻¹⁴. Scaling by 65,535 and rounding to u16 gave zero
  mismatches.
- For every u16 `i` use RGB channels `i`, `251*i + 97` and
  `40503*i + 7` modulo 65,536. Compare default RGB transforms to sRGB
  from BT.2020, BT.2020 PQ, BT.2020 HLG, Display P3, Display P3 PQ
  and Adobe RGB. Use the high byte for u8 and divide by 65,535 for
  f32. For each of the 18 combinations, all 196,608 output channels
  matched exactly, including floating-point bits.

This offers a path to remove a dependency if upstream attribution
cannot be completed. Before adoption preserve the modified moxcms
source and notices, pin a reproducible table generator, remove the
dependency from the manifests and regenerate the locks, kits and
inventories. Check cross-platform math, nonfinite and out-of-range
values, optional code and performance. The sampled results do not
establish general equivalence.

### Replacing the Vello cubic path

The January [Fearless SIMD sketch](https://gist.github.com/raphlinus/5f4e9feb85fd79bafc72da744571ec0e/eacf15532a9e985a741c16f9888b09712e6b7381)
already contains the four-quadratic layout and cusp computation.
The July [Neon sketch](https://gist.github.com/raphlinus/44e114fef2fd33b889383a60ced0129b/223b91acb2511174f5d3ebee044b7eb5a638e6ea)
uses two quadratics, a separate preparation routine and the
branch-prediction comment. Both sketches use XOR on the sign bits,
whereas [Vello](https://github.com/linebender/vello/blob/7073a85d61ee099d1d3595651ddf92302b074348/sparse_strips/vello_common/src/flatten_simd.rs#L524-L531)
uses OR. The sketch author's [PR comment](https://github.com/linebender/vello/pull/1092#issuecomment-3089779490)
addresses testing. It supplies no explicit grant for the Neon source.
Deleting one comment would leave the combined implementation.

The scratch variant replaced the cubic branch at lines 215–220 with
a call to the existing Kurbo 0.13.1 `flatten` function over a move and
a cubic. Only line events go to the callback. Keep Vello's culling,
closure handling and quadratic helpers, retain their `FlattenParams`,
make `FlattenCtx` empty and omit the SIMD cubic section from line 313
onward. This also omits its ignored lookup-table accuracy test.
All 156 remaining tests passed at both tolerances.

For each of 256 cubics from (32, 512) to (992, 512), set control
points to (352, 32 + 64i) and (672, 32 + 64j) with i and j independently
from 0 through 15. Use `fill`, baseline SIMD, identity transform and a
1,024-square viewport. Verify endpoints and continuity. Count all
emitted segments including closure. For distance exclude the closing
edge and compare 1,025 uniform parameter samples on each exact cubic
to the nearest segment.

| Implementation | Segments | Largest sampled distance in pixels | Curves above 0.25 pixels |
| --- | ---: | ---: | ---: |
| Original | 7,976 | 0.46490 | 60 |
| Kurbo at 0.25 | 7,978 | 0.46580 | 38 |
| Kurbo at 0.125 | 11,181 | 0.20243 | 0 |

All 256 coordinate sequences changed in both variants. The tighter
tolerance increased the segment count by about 40%. Prefer explicit
permission for the original Neon adaptation if available. A replacement
requires review of retained Kurbo and gradient notices, raster output,
large transforms, pathological curves, stroke behavior and rendering
cost. These sample distances are neither a global bound nor a measure
of final pixel differences.

**Unexecuted for both variants** are full desktop and package builds,
native UI checks, other platforms, installed notice checks and
performance qualification.
