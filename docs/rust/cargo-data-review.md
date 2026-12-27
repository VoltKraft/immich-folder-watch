# Data and graphics source review at 07e3a7ef

The two [open groups](cargo-license-decisions.md) comprised 26 keys.
These decisions apply to the pinned source archives. They include tests,
benchmarks, conditional implementations and source documentation. Keep
the [additional terms](../../rust/audit/notices/data-supplement.md) with
the primary licenses. Review installed delivery, binary retention and
package conclusions separately. The original portable archives and
SPDX records have not changed.

| Cargo key | Source choice | Primary text | Archive SHA-256 |
| --- | --- | --- | --- |
| `icu_collections v2.4.0` | Unicode-3.0 AND ICU | `LICENSE` | `fe090a42a0d3140fed8c63263ed1fecc02422cb2f4bfe55cd8de2de1b8e105dd` |
| `icu_normalizer v2.4.0` | Unicode-3.0 AND ICU | `LICENSE` | `404a3b8c486f205c87fe7f23ab6894d84a4ad76d6e4671ae1981ba7def87c599` |
| `icu_properties v2.4.0` | Unicode-3.0 | `LICENSE` | `2ea83d991c56158f7cf898bf86436c1dfe7c07ee82fe88951f2695c9f37a379f` |
| `moxcms v0.8.1` | BSD-3-Clause AND MIT | `LICENSE.md` | `bb85c154ba489f01b25c0d36ae69a87e4a1c73a72631fc6c0eb6dde34a73e44b` |
| `peniko v0.6.1` | MIT AND LicenseRef-W3C-2023 | `LICENSE-MIT` | `839c8299360d2e998bdb106dc0a6cd71dcc5f4df51df1b620361bf50e283cca6` |
| `png v0.18.1` | MIT AND libpng-2.0 | `LICENSE-MIT` | `60769b8b31b2a9f263dae2776c37b1b28ae246943cf719eb6946a1db05128a61` |
| `unicode-segmentation v1.13.3` | MIT AND Unicode-3.0 | `LICENSE-MIT` | `c6f5d3c3b1bf09027a88a6bc961fc00497d651009560b5463668dc81b0fa87a8` |
| `unicode-width v0.2.3` | MIT AND Unicode-3.0 | `LICENSE-MIT` | `ca718471876992059f251e33aafc334346ada08042b7661dd1fe313a9bced557` |

## ICU4X software and data

The [publisher's tree](https://github.com/unicode-org/icu4x/tree/031d9e89f6a3fd26a14491e090729d46094328fd)
and the three archives agree on all files except the four Cargo
packaging paths per crate (`.cargo_vcs_info.json`, `Cargo.toml`,
`Cargo.toml.orig` and `Cargo.lock`). Git blob IDs matched for 72
collection files, 34 normalizer files and 20 property files. The
[license](https://github.com/unicode-org/icu4x/blob/031d9e89f6a3fd26a14491e090729d46094328fd/LICENSE)
is identical in each archive, SHA-256
`f367c1b8e1aa262435251e442901da4607b4650e0e63a026f5044473ecfb90f2`.
It covers software and associated documentation. Preserve its IBM
attribution. For the two sources incorporating older ICU inputs also
retain the historical ICU notice from the
[ICU license file](https://github.com/unicode-org/icu/blob/049e0d6a420629ac7db77256987d083a563287b5/LICENSE#L53-L86).
The additional ICU term in the table conservatively covers that material.

- **Collections.** The Rust builder names the ICU4C port and documents
  its generation. Its high-start search, whole-block compaction, data
  and index compaction and final assembly follow
  [umutablecptrie.cpp](https://github.com/unicode-org/icu/blob/049e0d6a420629ac7db77256987d083a563287b5/icu4c/source/common/umutablecptrie.cpp#L99-L105).
  The comparison file has SHA-256
  `de78d70e2bb5e0f256f84a351b4dde2f7e28d292c32195af1673f22a3b421220`.
  Preserve the 2017 Unicode credit and the
  [UCharsTrie credits](https://github.com/unicode-org/icu/blob/049e0d6a420629ac7db77256987d083a563287b5/icu4c/source/common/ucharstrie.cpp#L1-L9).
  Of 44 test TOMLs, nine name ucharstrietest.c, 34 name ucptrietest.c
  and the plane map carries the ICU4X header. All 43 generated tests
  carry the 2021 Unicode notice. Of 35 code point maps, 29 also match
  blobs in ICU 78.1. The source decision uses the original ICU4X files
  and their explicit grants, including those absent from that ICU tag.
- **Normalizer.** The Unicode 18
  [normalization suite](https://www.unicode.org/Public/18.0.0/ucd/NormalizationTest.txt)
  matches `tests/data/NormalizationTest.txt` byte for byte, SHA-256
  `25a50d816764b04abfb4a646d3eb2b2a803284c3873d9a06757b94fe4513dde3`.
  The `cold_path` and `likely` bodies match
  [hashbrown](https://github.com/rust-lang/hashbrown/blob/64bd7db1d1b148594edfde112cdb6d6260e2cfc3/src/util.rs#L5-L19).
  The commit author explicitly [agreed to the Unicode-3.0 request](https://github.com/rust-lang/hashbrown/commit/64bd7db1d1b148594edfde112cdb6d6260e2cfc3#commitcomment-164768806).
  The Rust cfg conditions differ. All 16 benchmark texts carry the
  ICU4X license pointer. All 250 names in five samples occur in the
  corresponding [ICU4J data](https://github.com/unicode-org/icu/tree/049e0d6a420629ac7db77256987d083a563287b5/icu4j/perf-tests/data/collation).
  Keep the original annotations on the Vietnamese Google translation
  and ten [Carroll excerpts](https://github.com/unicode-org/icu4x/commit/85e2f34b734c88c7436a7f53c62d3134a3253ac7).
  Of 60 non-comment lines in the ten excerpts, 50 occur verbatim
  in the indicated first three files of each [Unicode test corpus](https://github.com/unicode-org/test-corpora/tree/799a249ec67b37e6e884b95c38287793e731fcb0/gutenberg/Carroll-11)
  (use `iw` for Hebrew). German, Polish and Thai have differences.
  Both the [corpus grant](https://github.com/unicode-org/test-corpora/blob/799a249ec67b37e6e884b95c38287793e731fcb0/LICENSE)
  and the published ICU4X text authorize Unicode-3.0. This conclusion
  covers only the samples as distributed by Unicode.
- **Properties.** The [file review](cargo-license-decisions.md)
  matched the two generator inputs. The official Unicode 18
  [value aliases](https://www.unicode.org/Public/18.0.0/ucd/PropertyValueAliases.txt)
  also match the archive at
  `06c4c8eaf7b0bf34abe73b113da1215bd784ac254d4c223600b90267caa4bbbd`.
  Preserve both 2026 headers. For the descriptions from UAX #44 and
  UTS #18, the basis is the express grant on Unicode's own published
  software. The [map](https://github.com/unicode-org/icu4x/blob/031d9e89f6a3fd26a14491e090729d46094328fd/components/properties/src/code_point_map.rs#L380-L391)
  and [set](https://github.com/unicode-org/icu4x/blob/031d9e89f6a3fd26a14491e090729d46094328fd/components/properties/src/code_point_set.rs#L219-L233)
  cite the reports and, like [props.rs](https://github.com/unicode-org/icu4x/blob/031d9e89f6a3fd26a14491e090729d46094328fd/components/properties/src/props.rs#L1-L10),
  expressly point to the root software license. No exception is stated
  there for these embedded doc comments. Unicode's
  [Terms of Use](https://www.unicode.org/terms_of_use.html) include source
  code in Unicode Products in the software definition. The root grant
  includes its associated documentation. Keep those citations and
  restrict this assessment to the exact publisher-supplied crate.
  [UAX #44](https://www.unicode.org/reports/tr44/) and
  [UTS #18](https://www.unicode.org/reports/tr18/) remain separate
  publications. Do not import additional report text under the data-file
  grant. Resolve any such proposed use directly with Unicode first.

## Rust Unicode tables

Preserve the Rust MIT grants and dated headers, the packaged
`COPYRIGHT` files and the [Unicode license](../../tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt).
Its bytes match [Unicode's published text](https://www.unicode.org/license.txt)
at `e7a93b009565cfce55919a381437ac4db883e9da2126fa28b91d12732bc53d96`.
Keep the Unicode and Rust notices with source copies and in associated
documentation. Observe the restrictions on promotion using holder names.

The [segmentation generator](https://github.com/unicode-rs/unicode-segmentation/blob/66a032fd8d667bc47ac5b640b151dff3f5356d07/scripts/unicode.py)
used six Unicode 17 UCD inputs. It reproduced `src/tables.rs` exactly,
in addition to the [3,222 earlier break tests](cargo-notice-review-shared-07.md).
The [width generator](https://github.com/unicode-rs/unicode-width/blob/f8c8b20d0ef0102dc4c136bcd5a1b39d2aef8a69/scripts/unicode.py)
used Unicode 18 and reproduced all five files in `src/gen`, including
the normalization tests. The external emoji test data was only an input
to the generator workflow. No emoji test was run here.

To repeat on Linux with Python 3.13, curl and GNU tools, set `seg` and
`width` to the absolute roots of the verified extracted crates. Review
both scripts before running them in a disposable directory. The scripts
fetch public Unicode data when their input files are absent.

```bash
set -euo pipefail
umask 077
work=$(mktemp -d)
cd "$work"
mkdir -p seg width/scripts width/tests width/src/gen
curl -fsSL https://raw.githubusercontent.com/unicode-rs/unicode-segmentation/66a032fd8d667bc47ac5b640b151dff3f5356d07/scripts/unicode.py -o seg/unicode.py
curl -fsSL https://raw.githubusercontent.com/unicode-rs/unicode-width/f8c8b20d0ef0102dc4c136bcd5a1b39d2aef8a69/scripts/unicode.py -o width/scripts/unicode.py
echo '0a4dedf43af9a5c6e496dc62db3aca5ed0b58017c892ac8cffe4cdc4dcdce79b  seg/unicode.py' | sha256sum --strict -c -
echo '534f1649f571e0bfd1b0271a4b5782fa360e88e95240ae52e0d475cfbf39e3c2  width/scripts/unicode.py' | sha256sum --strict -c -
(cd seg && python3.13 -IB unicode.py)
(cd width/scripts && python3.13 -IB unicode.py)
cmp seg/tables.rs "$seg/src/tables.rs"
diff -qr width/src/gen "$width/src/gen"
```

The first Cloud replay used six prefetched segmentation files and
sixteen prefetched width files. The commands above then passed again
from empty directories. Expect no differences. The segmentation
table SHA-256 is `089c221918a60e8672ed8eda73d27f195dcc404f91b9e71b57c0b5e348e7aeef`.
The width runtime table SHA-256 is
`c1bf9694c5547a979b820505f0ffd637b71f2e0c3f2b341419c06e575dae9744`.

## Graphics sources

- **moxcms.** The [license](https://github.com/awxkee/moxcms/blob/c4affa196727d17f21a7f6f148a558867decb470/LICENSE.md)
  matches the original BSD-3-Clause text, including non-endorsement.
  Of 114 Rust files, 110 carry redistribution clauses and four refer
  to the BSD license. Preserve Radzivon Bartoshyk's dates. The
  [temperature conversion](https://github.com/awxkee/moxcms/blob/c4affa196727d17f21a7f6f148a558867decb470/src/defaults.rs#L39-L78)
  explicitly credits Little CMS. Both cubics, the quadratic for y and
  the two commented wave factors match
  [Little CMS 2.17](https://github.com/mm2/Little-CMS/blob/5176347635785e53ee5cee92328f76fda766ecc6/src/cmswtpnt.c#L48-L89).
  The lower bound and invalid-value handling differ. Include Marti
  Maria Saguer's MIT notice. The Argyll reference identifies a similar
  conversion. The Samsung and modified profile tests read external
  files. Neither profile is part of this archive.
- **png.** The threshold, two ordered selections and comment in
  [filter_paeth_stbi](https://github.com/image-rs/image-png/blob/2a3f980245e3ae38b82ade96533e7b450e8477bb/src/filter/paeth.rs#L28-L43)
  match [Sean Barrett's source](https://github.com/nothings/stb/blob/5c205738c191bcb0abc65c4febfa9bd25ff35234/stb_image.h#L4657-L4668).
  Choose the explicit MIT option and retain it. FPNGE is a cited
  algorithm. The [AArch64 source](https://github.com/image-rs/image-png/blob/2a3f980245e3ae38b82ade96533e7b450e8477bb/src/filter/simd.rs#L12-L38)
  identifies the libpng port. Compare the three distances and tie
  order with [libpng 1.6.50](https://github.com/pnggroup/libpng/blob/2b978915d82377df13fcbb1fb56660195ded868a/arm/filter_neon_intrinsics.c#L258-L284).
  The Rust port changes vector operations and comparisons. Preserve
  the original header, version 2 [notice](https://github.com/pnggroup/libpng/blob/2b978915d82377df13fcbb1fb56660195ded868a/LICENSE#L1-L36)
  and clear modification statement with the altered source. The cited
  issue 1825 test image is absent from the source archive.
- **peniko.** [The blend documentation](https://github.com/linebender/peniko/blob/e1bb9ef26282a2dd48058a3a7154691548fe4980/peniko/src/blend.rs)
  matches the upstream Rust file. All 28 illustrations are external
  links. The descriptions themselves include language from
  [Compositing and Blending Level 1](https://www.w3.org/TR/2024/CRD-compositing-1-20240321/#blendingdifference),
  including the difference operation. The linked
  [2023 W3C terms](https://www.w3.org/copyright/software-license-2023/)
  change the holder identification from the 2015 version. Use the
  full [local text](../../rust/audit/notices/data-supplement.md#licenseref-w3c-2023)
  as extracted licensing information if referencing this local ID in
  SPDX. The UTF-8 text including its final LF hashes to
  `7f867ac2bf3086585c6038526c243fe7c60598043efc437565da7ca2911b945d`.
  Preserve the source URL, copyright, modification statement and
  user-visible full notice with every copy.

## Eighteen decisions remain open

The following observations narrow the source questions. A comparable
version establishes neither the historical date of a transfer nor all
terms for a derivative. Check the original files again if the distributed
source set changes.

| Archive | Evidence and remaining work |
| --- | --- |
| color | `make_x11_colors.py` cites [unicode-normalization PR 37](https://github.com/unicode-rs/unicode-normalization/pull/37). Compare that generator, its own cited hashing implementation and the X11 palette separately. |
| const-oid | [oiddbgen](https://github.com/RustCrypto/formats/blob/3c35e972cd4bbaf72c947364fdb964f8f95c3e9a/const-oid/oiddbgen/src/main.rs) reads the LDAP registry, 17 RFC text files and additional specifications. [IANA's CC0 statement](https://www.iana.org/help/licensing-terms) excludes RFCs. Check the other inputs, including TCG, Microsoft and Kerberos, before extending a determination beyond registry facts. |
| harfrust | Preserve the HarfBuzz and Reizner notices. Compare the HarfBuzz port and the Unicode `DoNotEmit.txt` and emoji inputs with their individual originals. The [buffer reference](https://github.com/harfbuzz/harfbuzz/blob/368598b5bd9c37a15cb0fd5438b8e617e254609b/src/hb-buffer.h#L62) is a starting point. |
| icu_provider | The marker header and 32-bit operations correspond to [rustc-hash 1.1.0](https://static.crates.io/crates/rustc-hash/rustc-hash-1.1.0.crate), with explicit endian handling in the adaptation. Identify the actual revision and check attribution and reuse of the [Wiktionary translations](https://en.wiktionary.org/wiki/Hello_World#Translations) in `src/hello_world.rs`. |
| kurbo | Check the [cu2qu ports](cargo-notice-review-56a25007.md) separately from the Vello and Skia tricky-stroke example and the numerical quadrature tables. |
| quick-xml | The Linux host-only crate contains an optional `escape-html` implementation pointing to a [redirecting reference](https://dev.w3.org/html5/html-author/charref). The old `OverBar` and `Amacr` mappings differ from today's [WHATWG data](https://html.spec.whatwg.org/entities.json). Establish the historical donor before applying the [current source-code terms](https://github.com/whatwg/html/blob/da2035843288f2058aadf19d7b9bba80e7bc2502/LICENSE). |
| read-fonts | Keep the Adobe glyph list conditions. Pin the FreeType `glnames.py` reference in [gen_agl.py](https://github.com/googlefonts/fontations/blob/cd4aaef57887dd1d8a5875e38c406843e66c9cab/read-fonts/scripts/gen_agl.py#L60-L61) and identify the Google font sample terms. |
| skrifa | Retain the [fixed-point review](cargo-notice-freetype.md). Check the HarfBuzz decycler, FreeType autohint comment and Skia name table separately. |
| x11rb | Trace the libxcb-cursor contributions, xcb-demo examples and inherited tutorial permission for redistribution of the port. |
| x11rb-protocol | Match the generated protocol descriptions to the exact XML inputs. Preserve the libxcb and [XRM](https://github.com/Airblader/xcb-util-xrm) test grants separately. |
| xkeysym | All 763 numeric pairs match the [public-domain table](https://github.com/xkbcommon/libxkbcommon/blob/f3210cbf27c79ed4294f85271476c6433446102f/src/keysym-utf.c). Preserve Dan Nicholson's [test notice](https://github.com/xkbcommon/libxkbcommon/blob/f3210cbf27c79ed4294f85271476c6433446102f/test/keysym.c). The [generator](https://github.com/notgull/xkeysym/blob/77596eb8319f8d7a97db6477f307a94a0905c439/keysym-generator/src/main.rs) applied to [xorgproto 2024.1](https://xorg.freedesktop.org/archive/individual/proto/xorgproto-2024.1.tar.xz) accounts for 2,574 of 2,575 alias/value pairs including the EVDEV offset and duplicate exception. Resolve the extra `XK_NoSymbol`, the five header grants and the reverse mapping scope. |
| egui-wgpu | Trace `src/egui.wgsl` to the exact Rerun and [Shadertoy](https://www.shadertoy.com/view/llVGzG) permissions. Distinguish the published algorithm from copied shader text. |
| fastrand | The separate [Stack Overflow credit](../../rust/audit/notices/fastrand-2.5.0-StackOverflow-credit) covers one example. Check the three [Lemire references](https://lemire.me/blog/2016/06/30/fast-random-shuffling/) and Rand's `choose_multiple` adaptation. |
| image | Verify the IJG version and required README, modification and documentation notices. Check Guillaume Gomez's doc macro and the standard-library excerpt in `src/traits.rs` separately. |
| naga | The [hexf-parse](https://static.crates.io/crates/hexf-parse/hexf-parse-0.2.1.crate) reference cites 0BSD. Also trace the [rounding polyfill](https://github.com/imeka/ndarray-ndimage/blob/8b14b4d6ecfbc96a8a052f802e342a7049c68d8f/src/lib.rs#L98), HLSL keyword lists and LLVM helper excerpts. |
| pxfm | The comment at `src/logs/log2p1.rs:245` occurs in [CORE-MATH log2p1](https://gitlab.inria.fr/core-math/core-math/-/blob/master/src/binary64/log2p1/log2p1.c), crediting INRIA and CERN, Paul Zimmermann and Tom Hubrecht. Match the precise revision and other translated routines before selecting additional terms. |
| vello_common | Compare the Kurbo flattening helpers, [tiny-skia](https://github.com/linebender/tiny-skia/blob/68b198a7210a6bbf752b43d6bc4db62445730313/src/shaders/radial_gradient.rs#L182) and Skia conical references separately. |
| vello_cpu | Check the blurrr distance-field implementation and [Skia image sampling](cargo-notice-review-56a25007.md) independently of the supplied tiny-skia grant. |
