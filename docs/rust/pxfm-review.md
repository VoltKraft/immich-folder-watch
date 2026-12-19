# pxfm 0.1.30 source decision

Use the [modified source](../../tools/rust-qa/prototype/offline/pxfm.py)
and retain the complete [pxfm credits](../../rust/audit/notices/pxfm-credits.txt)
with every source kit and binary package containing pxfm. Select
**BSD-3-Clause** for Bartoshyk's work. Apply MIT, Apache-2.0 WITH
LLVM-exception, Zlib, BSD-2-Clause and SunPro to the respective
upstream portions. Include BSL-1.0 conservatively for the SLEEF overlap.
The project's additions follow AGPL-3.0-only. This decision covers
the identified upstream material in one modified input. It leaves the
[historical worksheet](cargo-notice-review-07e3a7ef.md), package SPDX
conclusions and installed notice checks separate.

| Input | SHA-256 |
| --- | --- |
| [Original crate](https://static.crates.io/crates/pxfm/pxfm-0.1.30.crate) | `d55d956fa96f5ec02be2e13af0e20391a5aa83d6a074e3ad368959d0fab299ea` |
| Modified crate | `c1fdf0405839e4a9d0e4f2fa9f977254615780b9ff88535f1cfa290db0d70189` |
| Modified member tree | `9f06f85a38f3a1b14cf7412a5e773ec4cae32934da048a60fe20a09391aeb5e5` |
| Credits in UTF-8 with LF | `e34eb34dd9f9c7c5d76fa45443a39a89b209a22d0201aa26007d1e1fb4fec8e8` |

## Why an external notice alone is insufficient

The [upstream release](https://github.com/awxkee/pxfm/commit/acf7acd00cfc845307eda7b7b2de19e42303de82)
offers BSD-3-Clause or Apache-2.0. All 259 Rust files carry BSD
headers. Neither choice replaces the obligations attached to adapted
routines. In particular, seven function bodies correspond to GNU
C Library implementations under LGPL-2.1-or-later. Passing through
the original archive with a new license bundle would still distribute
those versions. No decision is made here on incorporating those
versions under the LGPL.

The projection replaces only the bodies of `floor` for f64 and
`round`, `round_ties_even` and `trunc` for both precisions, including
the names ending in or containing the f32 suffix. It retains all
signatures, tests, original Rust credits and dependency metadata.
Each replacement delegates to the Rust standard library, using
addition for NaN inputs to preserve quieting behavior. The five
affected files are in `src/rounding`. A prominent change notice
precedes the original header of every Rust file, including those
with only attribution changes. An explicitly marked README appendix
contains the exact external notice bytes. The separately extracted
crate therefore also carries the notices.

## Upstream evidence

The [input list](pxfm-sources.md) binds 646 comparison files to
source revisions. It extends the [earlier numerical comparison](cargo-math-8.md)
with pre-release CORE-MATH snapshots, companion headers and additional
libraries. The comparison revisions identify permitted material.
There is no complete upstream record of the precise commit used for
each translation. Retain all matching credits, including variants
where the algorithms or data overlap.

- **Rounding.** Compare the sign and exponent extraction, masks,
  special-value branches and comments in the [Rust implementations](https://github.com/awxkee/pxfm/tree/acf7acd00cfc845307eda7b7b2de19e42303de82/src/rounding)
  against the [binary64](https://github.com/bminor/glibc/tree/a8ad2e9e431bac3ea207be07c64cddb72c290cde/sysdeps/ieee754/dbl-64)
  and [binary32](https://github.com/bminor/glibc/tree/a8ad2e9e431bac3ea207be07c64cddb72c290cde/sysdeps/ieee754/flt-32)
  files. The two `s_roundeven` variants share eight and nine long
  lines with the Rust file. The truncated-magnitude comment and
  signed-zero branch also identify the shorter `s_trunc` routines.
  The grants differ within the same family. Preserve the explicit
  1993 SunPro permission shared by `s_ceil.c`, `s_ceilf.c`,
  `s_floorf.c`, `s_rint.c` and `s_rintf.c`. All five corresponding
  Rust bodies remain unchanged. The other seven C references carry
  the GNU Lesser General Public License.
- **LLVM libc.** The [power routine](https://github.com/llvm/llvm-project/blob/f7a21a837c57ef182bee364923e92308d36c2d0d/libc/src/math/generic/powf.cpp#L846-L974)
  shares 79 long lines with `powf.rs` under the method below.
  The existing table comparison found 700 matching words. Preserve
  both forms of the source header and the full libc license with
  LLVM exceptions. All 256 checked LLVM sources identify the same
  license. The [project root](https://github.com/llvm/llvm-project/tree/f7a21a837c57ef182bee364923e92308d36c2d0d)
  and [libc root](https://github.com/llvm/llvm-project/tree/f7a21a837c57ef182bee364923e92308d36c2d0d/libc)
  examined contain no separate NOTICE. The source notices cover
  modifications under section 4 without relying on the object-code
  exception.
- **CORE-MATH.** Both snapshots include 42 binary32 and 41 binary64
  implementations and seven companion headers. The September 2025
  [compound function](https://gitlab.inria.fr/core-math/core-math/-/blob/b77e02787894a8bbbbb096031805f5ac3f0a6da7/src/binary32/compound/compoundf.c)
  shares 144 long lines with `compound/compoundf.rs`. Both snapshots
  match 115 lines of `err/erfc.rs`. Retain both sets of MIT credits
  and the original permission and disclaimer texts. Four headers per
  snapshot contain the spelling `exp_dRESS` in the disclaimer. Their
  grant and conditions match the other files. The credits preserve
  that variant verbatim.
- **Incomplete beta.** [Lewis Van Winkle's implementation](https://github.com/codeplea/incbeta/blob/ecf343a5574568f437f042ab4c323d003f28c8d5/incbeta.c)
  shares nine exact comments with each of `gamma/betainc.rs` and
  `gamma/betaincf.rs`, including symmetry, the parity split in the
  numerators and the stopping test. Preserve the complete Zlib source
  header and mark both translations as altered.
- **Additional credits.** The [libm scaling code](https://github.com/rust-lang/compiler-builtins/blob/dfd2203a4d6110820ad7bb65cafe1bf331a03a3d/libm/src/math/generic/scalbn.rs)
  shares six lines with `exponents/auxiliary.rs`. Retain the libm
  MIT text and authors and [David Schultz's BSD-2-Clause grant](https://github.com/rust-lang/compiler-builtins/blob/dfd2203a4d6110820ad7bb65cafe1bf331a03a3d/libm/src/math/exp2f.rs)
  for the exp2f reduction. The [Sun reflection comments](https://github.com/JuliaMath/openlibm/blob/319b5f241ce2c634e851908a1ab633e853091874/src/e_lgamma_r.c#L64-L74)
  occur in both `gamma/lgamma.rs` and `gamma/lgamma_rf.rs`. Keep the
  SunSoft permission separately from the SunPro rounding notice.
  [Erydanos](https://github.com/awxkee/erydanos/tree/004790af2f8774e5b46e6c72aaad42c646823fcc)
  shares helper and exponential code and the square-root scaling.
  Its BSD text equals pxfm's byte for byte. Preserve its 2024 credit.
  [SLEEF](https://github.com/shibatch/sleef/blob/3993f713f29f5759ca237cf952e440664376cd0c/src/libm/sleefsimdsp.c#L2200-L2228)
  shares the small-input scaling constants. Retaining its Boost grant
  is precautionary. Those constants alone cannot establish copying.

The verifier removes the Rust license comment before comparing,
strips comment delimiters at line boundaries, removes whitespace,
keeps distinct lines of at least 20 bytes and reports pairs sharing
at least three. It found 326 comparison pairs involving 106 original
Rust files. These counts guide review. A short translation can fall
below this threshold and multiple upstream files can share the same
lines. Keep all original authors' grants on the other files, including
generated tables. The comparison does not certify independent origin
or prove that every possible donor was found.

## Offline replay

Use Python 3.12 and the pinned Rust 1.100 toolchain. Supply the
untouched registry archive, a separately extracted modified archive
from the kit, and the [reference directories](pxfm-sources.md).
The tools do not download data or change the inputs.

```bash
qa=tools/rust-qa/prototype/offline
original=/path/to/original/pxfm-0.1.30.crate
modified=/path/to/kit/pxfm-0.1.30.crate
references=/path/to/comparison-directories
python3 -IB "$qa/pxfm_review.py" --archive "$original" --projected "$modified" --sources "$references"
python3 -IB "$qa/pxfm_test.py" --archive "$original" --sources "$references"
python3 -IB "$qa/pxfm_rounding.py" --archive "$original"
```

Add `--pairs` to the first command for the individual matches. Without
`--sources` or `--projected`, the report marks those checks unexecuted.
With no arguments the test file runs only six portable checks.

Linux x64 passed the full replay using the isolated projected crate,
11 Python tests and all 233 tests compiled with
`rustc --edition 2024 --test src/lib.rs` in the modified source.
The rounding comparison covered 2,752,527 binary32 and 17,432,591
binary64 inputs per tested operation. It sampled all signs and
exponents, signed zeros, infinities, NaNs, subnormal boundaries,
integer and half-integer values and adjacent representations. Direct
standard-library calls initially differed on signaling NaN payloads.
After explicit quieting all sampled bits matched on this host.
Rust does not guarantee identical NaN payloads across platforms.

The original crate already depends on `std`. A standalone
`#![no_std]` probe for `round` failed. The modified source targets
Rust 1.100. Compatibility with the upstream manifest's Rust 1.85
minimum is **unverified**. Other architectures, package rebuilding,
installer delivery and native UI checks were **unexecuted in this
isolated comparison**. Verify the embedded credits against the
modified archive and the separately installed notices on each target.
