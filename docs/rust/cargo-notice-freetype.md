# FreeType credit in skrifa 0.44.0

The [source review at e9d077f7](cargo-notice-review-shared-04.md#source-references-outside-the-indexed-ranges)
found a direct port in the [skrifa archive](https://static.crates.io/crates/skrifa/skrifa-0.44.0.crate),
SHA-256 `819ab7d62b1d3e72d9d9dea5650bac30424f9111364bb94928dbf5ecad1baa68`.
The original [src/outline/glyf/hint/math.rs](https://github.com/googlefonts/fontations/blob/b373cdbc6043a791fb23b3e0f413649458f5e63a/skrifa/src/outline/glyf/hint/math.rs#L85-L162)
has SHA-256 `02d8165c3419c8269b7ea579a590b18b32aaf144d3d3d36583002e73f3fdfb73`.
Its 141-byte comment at offset 1,957 names
[FT_Vector_NormLen](https://gitlab.freedesktop.org/freetype/freetype/-/blob/57617782464411201ce7bbc93b086c1b4d7d84a5/src/base/ftcalc.c#L800).

Both functions separate the signs, handle either zero component,
estimate the length using half the smaller component, shift using
`0xAAAAAAAA` and iterate until the correction is nonpositive.
FreeType writes the vector and returns its length. Rust's `normalize14`
uses wrapping arithmetic and divides the signed components by four
to return a point in 2.14 format.

## Original notices

At commit `57617782464411201ce7bbc93b086c1b4d7d84a5`, the four originals
on [FreeType GitLab](https://gitlab.freedesktop.org/freetype/freetype/-/tree/57617782464411201ce7bbc93b086c1b4d7d84a5)
matched the [GitHub mirror](https://github.com/freetype/freetype/tree/57617782464411201ce7bbc93b086c1b4d7d84a5)
byte for byte. The full `src/base/ftcalc.c` has SHA-256
`099bdb5eeb896d8ff1495bc67c0dc358b497b8f8fb039c532cd5f701e0ed647e`.
Its opening comment names David Turner, Robert Wilhelm and Werner
Lemberg for 1996–2023 and points to `LICENSE.TXT`.

| Upstream file | Retained bytes | SHA-256 of retained bytes |
| --- | --- | --- |
| [src/base/ftcalc.c](https://github.com/freetype/freetype/blob/57617782464411201ce7bbc93b086c1b4d7d84a5/src/base/ftcalc.c#L1-L16) | [First 532, including the final LF](../../rust/audit/notices/skrifa-0.44.0-FreeType-ftcalc-header) | `ff65c1261169323df839fcf50947f202d99a27f10c241497cecb8d498e45e738` |
| [LICENSE.TXT](https://github.com/freetype/freetype/blob/57617782464411201ce7bbc93b086c1b4d7d84a5/LICENSE.TXT) | [All 2,074](../../rust/audit/notices/skrifa-0.44.0-FreeType-LICENSE.TXT) | `2e3bbb7d7c5c396368dd0853a790ec29ce5b8647163dde42a0493fb0d6556b2b` |
| [docs/FTL.TXT](https://github.com/freetype/freetype/blob/57617782464411201ce7bbc93b086c1b4d7d84a5/docs/FTL.TXT) | [All 6,743](../../rust/audit/notices/skrifa-0.44.0-FreeType-FTL.TXT) | `08c135755dd589039470f1fdbb400daaabaaa50d0b366d19cebff4d22986baa1` |
| [docs/GPLv2.TXT](https://github.com/freetype/freetype/blob/57617782464411201ce7bbc93b086c1b4d7d84a5/docs/GPLv2.TXT) | [All 17,994](../../rust/audit/notices/skrifa-0.44.0-FreeType-GPLv2.TXT) | `c4120c6752c910c299e3bd9cb3a46ff262c268303ca2069b61f92f10a5656c18` |

FreeType's overview presents the FreeType License and GPL version 2
or later as alternatives. Section 2 of the FreeType License addresses
source changes and binary distribution credits. This comparison retains
both texts and leaves the choice, target linkage and SPDX conclusion open.
