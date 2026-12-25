# Paired Cargo license files from M to Z at e9d077f7

**All 968 notice occurrences for 37 Cargo records matched the archived
sources.** Four references in the original `skrifa` and `read-fonts` sources
are absent from all four portable notice ZIPs. The comparison covers
[e9d077f7](candidate-e9d077f7.sha256) and leaves all 37 packaged SPDX
conclusions at `NOASSERTION`. It establishes file provenance only.
Linkage, the terms applicable to each adaptation and distribution approval
remain open.

## Source references outside the indexed ranges

The [skrifa 0.44.0 archive](https://static.crates.io/crates/skrifa/skrifa-0.44.0.crate)
has SHA-256 `819ab7d62b1d3e72d9d9dea5650bac30424f9111364bb94928dbf5ecad1baa68`.
The [read-fonts 0.41.0 archive](https://static.crates.io/crates/read-fonts/read-fonts-0.41.0.crate)
has SHA-256 `046a7d674daf459825b32f5062056d6882db0d2f5a479fbd76ccfc870ac18709`.
Both appear in every target. The links below use each archive's
`.cargo_vcs_info.json`. The comparison used the original crate bytes.
Offsets start at zero and the lengths include the final LF.

| Original source | Cited input | Offset + bytes | SHA-256 of comment |
| --- | --- | --- | --- |
| [skrifa, normalize14](https://github.com/googlefonts/fontations/blob/b373cdbc6043a791fb23b3e0f413649458f5e63a/skrifa/src/outline/glyf/hint/math.rs#L83-L86) | Direct port of [FreeType ftcalc.c at 57617782](https://gitlab.freedesktop.org/freetype/freetype/-/blob/57617782464411201ce7bbc93b086c1b4d7d84a5/src/base/ftcalc.c#L800) | 1957 + 141 | `3fc567ad85e0498b7970b1ab43613a803fcd4645a3eac8c1bcf5ade73b90435b` |
| [skrifa, language tags](https://github.com/googlefonts/fontations/blob/b373cdbc6043a791fb23b3e0f413649458f5e63a/skrifa/src/string.rs#L246-L248) | Skia's `SkOTTable_name.cpp` on `main` | 7831 + 110 | `111b55acef3dead74ddc968c5652f68b7b078c7bc2df6e54a96b1c13dbd48e43` |
| [read-fonts, sparse bit set](https://github.com/googlefonts/fontations/blob/cd4aaef57887dd1d8a5875e38c406843e66c9cab/read-fonts/src/collections/int_set/sparse_bit_set.rs#L60-L62) | Decoding algorithm from the W3C incremental font transfer specification | 2054 + 142 | `4e98b5ece012f3f36895300d4b0a9037878bc5baf38ee5e5f0a89b9432d758d6` |
| [read-fonts, glyph coordinates](https://github.com/googlefonts/fontations/blob/cd4aaef57887dd1d8a5875e38c406843e66c9cab/read-fonts/src/tables/glyf.rs#L429-L432) | `ttf-parser` documentation under `latest` | 14570 + 99 | `5d648bd3d9d996e75effd587b0e140b3e3ef0da2af3c92bebc8df960129be167` |

I searched every decompressed member of each notice ZIP for those four
URLs. None contained them or the full FreeType commit ID. The original
`skrifa/src/outline/glyf/hint/math.rs` has SHA-256
`02d8165c3419c8269b7ea579a590b18b32aaf144d3d3d36583002e73f3fdfb73`.
Compare the cited FreeType revision to that function in the next review.
The three other comments do not pin the cited source version. This
offline comparison checked the citations in the Rust archives and did
not compare the external implementations.

The same four ZIPs each contain the 152-byte [fontTools test reference](https://github.com/googlefonts/fontations/blob/cd4aaef57887dd1d8a5875e38c406843e66c9cab/read-fonts/src/tables/variations.rs#L1818-L1820)
at offset 62,771 and the first 1,958 bytes of [Adobe's glyph list](https://github.com/googlefonts/fontations/blob/cd4aaef57887dd1d8a5875e38c406843e66c9cab/read-fonts/data/glyphlist.txt#L1).
The latter is the 2002–2019 header, SHA-256
`5313228dd7f6c2feec809d1c3f6e0bfc00c29a3230c501f2cfdb30ed83b950d4`.
Three more ranges from the list contain glyph names beginning with
`copyright`. The attribution index includes those names as well as
the actual header.

## Which records were checked

I excluded the [first 33 records](cargo-notice-review-982ec3a9.md#evidence-and-scope)
and the [30 shared-text records](cargo-notice-review-shared.md#shared-license-files-and-selection).
Of the remaining 208 records, 58 matched `unicode-bidi-LICENSE-APACHE`
byte for byte. Excluding those and taking names from M through Z left 79.
Of those, 48 declared MIT and Apache-2.0 as alternatives. I selected
37 with exactly two direct license files and only source excerpts
alongside them, no protocol grants and no recorded source changes.

| Target coverage | Cargo names and versions |
| --- | --- |
| All four | naga 30.0.2, nohash-hasher 0.2.0, peniko 0.6.1, pin-project-lite 0.2.18, polycool 0.4.0, presser 0.3.1, read-fonts 0.41.0, reqwest 0.13.5, rustls-pki-types 1.16.0, rustls-platform-verifier 0.7.1, serde-saphyr 2.2.0, sha1 0.11.0, sha2 0.11.1, shlex 2.0.1, simdutf8 0.1.5, skrifa 0.44.0, static_assertions 1.1.0, tokio-rustls 0.26.6, vcpkg 0.2.15, web-time 1.1.0, wgpu 30.0.0, wgpu-core 30.0.2, wgpu-hal 30.0.2, wgpu-types 30.0.2, zeroize 1.9.2 |
| Both Linux targets | md-5 0.11.0, memmap2 0.9.12, proc-macro-crate 3.5.0, toml_datetime 1.1.3+spec-1.1.0, toml_edit 0.25.19+spec-1.1.0, toml_parser 1.1.5+spec-1.1.0, x11rb 0.13.2, x11rb-protocol 0.13.2 |
| Both Windows targets | range-alloc 0.1.5, windows 0.62.2, windows-sys 0.52.0, windows-sys 0.61.2 |

## Direct comparisons

The 74 direct files form 25 distinct MIT and Apache file pairs.
Eleven files in ten crates exactly matched the following references.
Both files matched for `serde-saphyr`, whose 634-file archive exceeded
the size limit of the previous pass.

| Original reference at e9d077f7 | Bytes | Crates |
| --- | ---: | --- |
| [rspirv Apache](../../rust/audit/notices/rspirv-Apache-2.0) | 11,358 | nohash-hasher, polycool, static_assertions, x11rb, x11rb-protocol, zeroize |
| [egui Apache](../../rust/audit/notices/egui-Apache-2.0) | 10,850 | presser |
| [AccessKit Apache](../../rust/audit/notices/accesskit-Apache-2.0) | 9,723 | serde-saphyr |
| [AccessKit MIT](../../rust/audit/notices/accesskit-MIT) | 1,023 | pin-project-lite, proc-macro-crate, serde-saphyr |

For comparison only, I collapsed whitespace and compared the MIT texts
starting at the permission paragraph. In 34 cases this matched the
AccessKit MIT body. The three Windows files omit the final period.
The Apache files in `read-fonts` and `skrifa` match one another at
9,701 bytes and include the 2019 Fontations Developers credit. The
[shlex archive](https://static.crates.io/crates/shlex/shlex-2.0.1.crate)
contains a 566-byte `LICENSE-APACHE` with Nicholas Allegra's credit
and a URL for the terms. The four ZIPs retain those exact bytes under
SHA-256 `553fffcd9b1cb158bc3e9edc35da85ca5c3b3d7d2e61c883ebcfa8a65814b583`.

## Verification record

The verified `windows-x64-sources.tar` supplied all 37 original archives.
Their SHA-256 values matched the revision's lockfiles. The compiler
tree hashes matched across 4,239 files. I compared both Cargo manifests
per archive. Eleven `Cargo.toml.orig` files inherit the license field
from their workspace. The normalized package manifests declare
`MIT OR Apache-2.0` for 33 keys and `Apache-2.0 OR MIT` for four.
The `vcpkg` crate itself uses `MIT/Apache-2.0`. The recorded top-level
selection is MIT for all 37.

The [file review](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
has SHA-256 `9b85755d3fd519b35b5472d4b4a2cf85f5575e5c7d5a715ba92a9ce1e57f24e8`.
The [reference matches](../../tools/rust-qa/prototype/offline/notice-reference-matches.md)
report has SHA-256 `2e751e5570b1aefba6937e4124025d1cbf969b5fd03e6fa01e227e0644049f34`.
The 330 source ranges in 194 files produced 219 distinct excerpt hashes.
Each target counts a referenced notice once per crate, even when
several ranges share the same bytes.

| Portable archives | Cargo rows | Notice occurrences | Range occurrences | Exact reference occurrences |
| --- | ---: | ---: | ---: | ---: |
| Each Linux target | 33 | 180 | 170 | 11 |
| Each Windows target | 29 | 304 | 306 | 8 |
| All four | 124 | 968 | 952 | 38 |

I verified the manifest rows and packaged SPDX entries against the
original archive hashes and compared every referenced notice with the
source bytes. Both ARM64 targets are experimental. The
[37-key digest](cargo-notice-review-982ec3a9.md#verify-the-two-inventories)
is `af45447f5dfd6091792ff4534e424931fd39d8c4688ae80ba8efdd4e94d88132`.
