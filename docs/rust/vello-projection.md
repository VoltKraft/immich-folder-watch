# vello_common 0.2.0 source decision

Use the [modified source](../../tools/rust-qa/prototype/offline/vello_projection.py).
Select **MIT AND BSD-3-Clause** for the retained third-party material.
The project's changes follow AGPL-3.0-only. Preserve the upstream files'
headers, both license files and the [full credits](../../rust/audit/notices/vello-credits.txt)
in the README appendix. Include those credits in binary documentation too,
including the BSD terms, disclaimers and non-endorsement clauses. This
selection applies only to the modified input. Keep the
[historical worksheet](cargo-notice-review-07e3a7ef.md) unchanged.
Package SPDX conclusions and installed notices need separate verification.

| Input | SHA-256 |
| --- | --- |
| [Original crate](https://static.crates.io/crates/vello_common/vello_common-0.2.0.crate) | `bbb2141a2bca6e6d598e471fd4d1d7eed8e020aad6a28187edda07f091a325dd` |
| Modified crate | `52c5e02b448d37d29f22f6c13b4e3e88c5d144bf6ab433ba04be6b8175b2f549` |
| Modified member tree | `8ab473da91a8aff7678245634ce93740adbbbae4d4dfa76080a1810af78ad2ff` |
| Credits in UTF-8 with LF | `ef11e0e5e9647ebbb86aa4ab0780621750965ecdf7f8c3e23ff9d385f633b574` |

## Why the July source remains excluded

Raph Levien published two different sketches. The
[January 16, 2025 file](https://gist.github.com/raphlinus/5f4e9feb85fd79bafc72da744571ec0e/eacf15532a9e985a741c16f9888b09712e6b7381)
credits the Fearless_SIMD Authors and explicitly offers Apache-2.0 OR MIT.
The [July 7 Neon file](https://gist.github.com/raphlinus/44e114fef2fd33b889383a60ced0129b/223b91acb2511174f5d3ebee044b7eb5a638e6ea)
has no such grant. The GitHub Gist API histories showed one revision each.
SHA-256 of their UTF-8 file contents in that order was
`39202ad49ed3dd068022f5638d567cdbfdf1a32f881c550b3c46c0fd1e8d297e`
and `e0f17fcd35e9d1fd78572eb6496d6052ef43accdbea62886d9994202a00c48b7`.

- The [initial Vello port](https://github.com/linebender/vello/commit/90607dd0553c42e46f170e0fff55c24be880cfa5)
  by LaurenzV already included the branch-prediction comment from July.
  The [header addition](https://github.com/linebender/vello/commit/b6957ece4a7a8a0f6fd7fb1106f6b96403221ba4)
  identifies Vello's terms. None of the 26 [PR commits](https://github.com/linebender/vello/pull/1092/commits)
  was by Levien or contained a Signed-off-by trailer.
- The [contribution terms](https://github.com/linebender/vello/blob/b1e31b1c4a8a0a3af62827744b2db8150af765f9/README.md#L245-L251)
  apply to intentional submissions. Levien discussed the
  [quadratic limit](https://github.com/linebender/vello/pull/1092#discussion_r2218624181)
  and [testing](https://github.com/linebender/vello/pull/1092#issuecomment-3089779490).
  Neither identifies the July file as his submission. The signed
  [merge](https://github.com/linebender/vello/commit/9f4ecdea8e14936ca5d659589fdce1d5b50d0113)
  supplies no separate rights evidence. The review found no applicable
  CLA, identical licensed publication of the July file or explicit grant.
- The [index](https://index.crates.io/ve/ll/vello_common) checksums for
  versions 0.3.0, 0.4.0 and 0.5.0 matched the downloaded archives. All
  three retain the July reference and comment. The 0.5.0 module and
  [later upstream file](https://github.com/linebender/vello/blob/237b71a3e096c648a704bae0c2608747e66e6f30/vello_common/src/flatten_simd.rs)
  both hash to `a847f55b3ae74eeae1bcffde3e19bc3643a92ce758dd2eaccf91f1c1dfad8b8b`.

## Source boundaries and arithmetic

Line numbers refer to the [pinned original](https://github.com/linebender/vello/blob/7073a85d61ee099d1d3595651ddf92302b074348/sparse_strips/vello_common/src/flatten_simd.rs).
The replacement covers lines 313–315, 356–399 and 468–546. It changes
the attribution, rewrites both integral functions and replaces the whole
subdivision estimator including finite-value handling. It draws on the
January implementation at lines 209–332 and the Kurbo equations.
It uses one pair of unzip operations across the two edges. Four lanes
hold distinct second differences and determinants. Only the endpoint
calculations need both halves. Preserve Vello's endpoint orientation,
multiply-add order, inverse mapping and use of **either** sign bit
(including negative zero). Both sketches use exclusive OR instead.
The selected weight becomes zero for a nonfinite magnitude.

The [earlier scalar trial](cargo-math-8.md#replacing-the-vello-cubic-path)
changed geometry. The replacement keeps the multi-platform SIMD dispatch,
including the Neon backend on ARM. The July example's two-quadratic
routine and six-float buffer layout are unnecessary.

| Retained area | Basis for retaining it |
| --- | --- |
| Context and 16-quad limit, 316–355 | January 43–57 already has the even and odd arrays, four extra slots and five per-quad arrays. Vello adds a reusable output vector. |
| Cubic evaluation, 400–467 | January 133–209 samples one cubic at several positions in parallel. Vello later [hoists Horner coefficients](https://github.com/linebender/vello/pull/1506). July prepares each quadratic in a scalar loop. |
| Output and allocation, 547–625 | January 336–409 has the four-lane output, cumulative sum, reciprocal step and previous count. July uses a paired horizontal sum and prints quadratic commands. |
| Count and tests, 627 onward | January 369–376 uses a ceiling of the sixth root. The [Vello lookup table](https://github.com/linebender/vello/pull/1209) implements this count. July uses floor plus one. |

For a cross-check, intersect sets of trimmed lines longer than 28
characters between the module and each sketch. January matches fell
from 25 to 21 and July matches from two to one. The remaining July
match is `const TO_QUAD_TOL: f32 = 0.1;`, already present in January at
line 366. This textual check supplements the structural comparison.
It cannot by itself establish the origin of a translation.

## Other source material

- The [Fearless SIMD MIT file](https://github.com/linebender/fearless_simd/blob/4ccaf9b7cf8ece77092988dc4cd81cd3b2bfddb6/LICENSE-MIT)
  and [Kurbo MIT file](https://github.com/linebender/kurbo/blob/838b69ef35f3381cefc007d86aa8364f5a6dc673/LICENSE-MIT)
  match byte for byte. Preserve that grant and the [Kurbo authors](https://github.com/linebender/kurbo/blob/838b69ef35f3381cefc007d86aa8364f5a6dc673/AUTHORS).
  The module credits Kurbo. The same line check found 29, six and
  two matches with its `quadbez.rs`, `bezpath.rs` and `cubicbez.rs`.
  These are flattening helpers. See the [separate crate review](cargo-data-resolution.md#kurbo)
  for other Kurbo algorithms.
- `src/math.rs` uses the error-function approximation and constants in
  [blurrr](https://github.com/raphlinus/blurrr/blob/3daa6066a87cd71a8057e95cadc7f1bdad30fb78/src/math.rs#L22-L29).
  Retain Levien's 2020 MIT terms as in the [CPU review](cargo-data-17.md#vello_cpu).
- `src/encode.rs` credits the [Skia translation](https://github.com/google/skia/blob/1e07a4b16973cf716cb40b72dd969e961f4dd950/src/shaders/gradients/SkConicalGradient.cpp#L83-L112)
  and [tiny-skia radial mapping](https://github.com/linebender/tiny-skia/blob/68b198a7210a6bbf752b43d6bc4db62445730313/src/shaders/radial_gradient.rs#L182).
  `src/math.rs` references [tiny-skia's tolerance](https://github.com/linebender/tiny-skia/blob/68b198a7210a6bbf752b43d6bc4db62445730313/path/src/scalar.rs#L12).
  Preserve both projects' BSD-3-Clause texts with Google, Android Open
  Source Project and Reizner credits.
- `pico_svg.rs` shares 97 matching lines with [Vello's example](https://github.com/linebender/vello/blob/7073a85d61ee099d1d3595651ddf92302b074348/examples/scenes/src/pico_svg.rs).
  Both [probe images](https://github.com/linebender/vello/tree/7073a85d61ee099d1d3595651ddf92302b074348/sparse_strips/vello_common/assets)
  match upstream byte for byte. Vello supplies the [generator](https://github.com/linebender/vello/blob/7073a85d61ee099d1d3595651ddf92302b074348/sparse_strips/vello_sparse_tests/src/regenerate_probe_reference.rs).
  Use Vello's MIT terms. `multi_atlas.rs` calls the guillotiere dependency.
- To avoid carrying specification prose, rewrite only the documentation
  on lines 237–238, 335–336, 340–341, 345–346 and 350–351 of
  `src/filter_effects.rs` and 395–397 of `src/pixmap.rs`. Keep the links.
  Rechecking eight-word sequences of lowercase ASCII letters in source
  comments against the visible text of [Filter Effects](https://www.w3.org/TR/filter-effects-1/),
  its [editor's draft](https://drafts.csswg.org/filter-effects-1/) and
  [CSS Masking](https://www.w3.org/TR/css-masking-1/) left only URL tokens.

## Offline replay

Run the portable checks with Python 3 from the repository root.
Expect four passing tests without a registry, compiler or user profile.

```sh
python3 -IB tools/rust-qa/prototype/offline/vello_projection_test.py
```

For the [native comparison](../../tools/rust-qa/prototype/offline/vello_compare.py),
use Linux x86-64 with SSE4.2 and AVX2, the matching rustc 1.100.0,
and a trusted, complete desktop debug build in the layout below.
Use the original registry containing the pinned Vello archives. The
script checks both archive digests, projects in memory, verifies the
modified archive and links the direct dependencies selected by Cargo's
build fingerprints. It uses a fresh temporary directory. Missing CPU
features or ambiguous dependency outputs fail the comparison. Replace `cache`
with the actual upstream cache path if different. Run the
[Cloud tests](codex-cloud.md#run-checks) first to prepare the desktop
debug inputs.

```sh
root="$PWD/artifacts/rust"
export PATH="$root/toolchain/bin:$PATH"
cache="$root/gui-registry/6180fb196854c578a398941baffb13c57983db14814a7fc34d4a87c7d0fab2ac/registry/cache/reviewed"
python3 -IB tools/rust-qa/prototype/offline/vello_compare.py "$cache" "$root/codex-cloud/desktop/debug/build" --accuracy
```

Cloud results on 2026-12-19 with `std` and the single-threaded CPU
renderer matched the following expectations. Each source passed 156
unit tests. The upstream exhaustive lookup-table test
`flatten_simd::tests::accuracy` is ignored in the default suite.
With `--accuracy` both optimized test binaries ran it separately and
passed. It compares the lookup table with the power-based estimate
for every finite binary32 input. This tests the estimator, independently
of curve and raster output.
Each backend compared 16,640 synthetic cubic paths, including the
256-curve grid from the scalar trial, degenerate controls, near-flat
curves, rotations, reflections and large and small scales. The grid
alone emitted 7,976 fill segments including closure. Each row compares
original and modified output on the same backend. All ordered endpoint
bits and all image bytes matched. Each grid curve produced two nonempty
64×64 images combining fill and translucent stroke, one per render mode.

| Backend | Fill segments | Stroke segments | Pixmaps |
| --- | ---: | ---: | ---: |
| Fallback | 680,019 | 691,835 | 512 |
| SSE4.2 | 680,019 | 691,835 | 512 |
| AVX2 | 680,020 | 691,831 | 512 |

The probe does not establish equality for every curve or compiler.
It did not test performance, ARM Neon execution, Windows, GNOME,
installation or package notices. Experimental ARM64 targets still
require successful package builds only.
