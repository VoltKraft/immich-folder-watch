# Data and graphics license follow-up

This continues the [source review](cargo-data-review.md) of 07e3a7ef.
The choices cover the exact Cargo archives, including test code and
generators. Keep the [supplemental notices](../../rust/audit/notices/data-followup.md)
together with the primary texts and the
[W3C terms](../../rust/audit/notices/data-supplement.md#licenseref-w3c-2023).
Binary retention, installation and the package SPDX conclusions still
need their own checks. No packaged notice was changed in this review.

| Cargo key | Source choice | Primary text | Archive SHA-256 |
| --- | --- | --- | --- |
| `color v0.3.3` | MIT AND LicenseRef-W3C-2023 | `LICENSE-MIT` | `2ec7c5eb7a16992b1904d76c517d170ab353b0e0b3d5a0c81a8a0cd1037893cf` |
| `image v0.25.10` | MIT AND IJG | `LICENSE-MIT` | `85ab80394333c02fe689eaf900ab500fbd0c2213da414687ebf995a65d5a6104` |
| `skrifa v0.44.0` | MIT AND FTL AND BSD-3-Clause AND LicenseRef-HarfBuzz-Old-MIT | `LICENSE-MIT` | `819ab7d62b1d3e72d9d9dea5650bac30424f9111364bb94928dbf5ecad1baa68` |
| `x11rb-protocol v0.13.2` | MIT AND LicenseRef-XCB-Protocol | `LICENSE-MIT` | `ea6fc2961e4ef194dcbfe56bb845534d0dc8098940c7e5c012a258bfec6701bd` |

## color

- The [utility](https://github.com/linebender/color/blob/598fae3faca4d17bbde51ec12c0d051102ef4541/color/make_x11_colors.py)
  adapts [unicode-normalization PR 37](https://github.com/unicode-rs/unicode-normalization/blob/40f9ba66b6f96561137d7f8a553a6acfe3326cfd/scripts/unicode.py#L410-L469).
  The bucket search and collision checks correspond. The color version
  handles strings and emits Rust palette data. Keep the script credit
  and [MIT text](https://github.com/unicode-rs/unicode-normalization/blob/40f9ba66b6f96561137d7f8a553a6acfe3326cfd/LICENSE-MIT).
  No normalization tables are inputs here.
  [Steve Hanov's example](https://stevehanov.ca/blog/?id=119)
  explicitly dedicates its Python code to the public domain.
- Parsed the generator literals and paired the generated names and RGBA
  arrays in `src/x11_colors.rs`. All 142 entries match. All 141 opaque
  entries match the 148 [CSS named colors](https://www.w3.org/TR/2024/CRD-css-color-4-20240213/#named-colors)
  minus the seven `grey` variants. The remaining entry matches
  [transparent](https://www.w3.org/TR/2024/CRD-css-color-4-20240213/#valdef-color-transparent).
  This is the dated CSS edition cited in `src/tag.rs`. Include its
  software and document terms and changes conservatively. The values
  establish correspondence, not which file was originally transcribed.
- The [Oklab author](https://bottosson.github.io/posts/oklab/)
  offers an explicit [MIT alternative](https://bottosson.github.io/misc/License.txt)
  for the code containing the matrices reduced to f32 in `src/colorspace.rs`.
  The stroke paper reference in `src/gradient.rs` credits the adaptive
  subdivision method. The implementation uses the crate's own color
  interpolation types and error measure.

## image

- The JPEG forward transform cites the [IJG 9a ZIP](https://ijg.org/files/jpegsr9a.zip).
  Its `jfdctint.c` and `README` match the [9a tarball](https://www.ijg.org/files/jpegsrc.v9a.tar.gz)
  after CRLF conversion. The two passes, fixed multipliers, scaling
  and sample offset correspond to the integer 8 × 8 transform. The
  supplement retains the unaltered README from the tarball (SHA-256
  `c791da525733040e622ed257c7b096b8f5191b332604ead0c6bc2b54cbd8e0d1`),
  documents changes and supplies the required executable credit.
  Preserve these in accompanying documentation. Source distributions
  must include the README. Check the user and vendor responsibility
  conditions and restrictions on advertising before distribution.
- `src/lib.rs` identifies Guillaume Gomez. Its documentation macro
  attaches a doc attribute to an empty extern block as in
  [doc-comment 0.3.3](https://static.crates.io/crates/doc-comment/doc-comment-0.3.3.crate),
  with an explicit Rust ABI. Retain the MIT grant.
- The surviving MIT comment in `src/traits.rs` dates back to
  [the old trait imports](https://github.com/image-rs/image/blob/4f1a22ce0b06fbd8e7ae60960dd63f7b52164fa7/src/traits.rs).
  The earlier `Num`, `Zero` and `One` definitions have gone.
  Keep [Rust 0.12's module credit](https://github.com/rust-lang/rust/blob/0.12.0/src/libcore/num/mod.rs)
  and [MIT license](https://github.com/rust-lang/rust/blob/0.12.0/LICENSE-MIT)
  as a precaution. No finding depends on the precise historical
  revision of the removed definitions.

## x11rb-protocol

- The entire crate `src` tree matches the
  [publisher's source](https://github.com/psychon/x11rb/tree/1b73245acc5dce4c4987c80dd7589e7b60af3532/x11rb-protocol/src).
  Its [Makefile](https://github.com/psychon/x11rb/blob/1b73245acc5dce4c4987c80dd7589e7b60af3532/Makefile)
  names the vendored inputs. All 32 XML files match the
  [X.Org archive](https://xorg.freedesktop.org/archive/individual/proto/xcb-proto-1.17.0.tar.xz)
  byte for byte (archive SHA-256
  `2c1bacd2110f4799f74de6ebb714b94cf6f80fb112316b1219480fd22562148c`).
  The module stems match all 32 XML stems plus `mod.rs`.
  Compared the checked-in output without rerunning the generator.
- LicenseRef-XCB-Protocol refers to the [scoped texts](../../rust/audit/notices/data-followup.md#licenseref-xcb-protocol).
  Retain the exact notices when exporting this local identifier as
  extracted licensing information. They include no-advertising clauses,
  the separate grants in `composite.xml`, and the publisher's spelling
  of “ob/Sintaining” in six files. The common COPYING text applies to
  the references in `dbe`, `render`, `sync` and `xc_misc`.
- `src/parse_display/mod.rs` credits the tests in
  [libxcb](https://xorg.freedesktop.org/archive/individual/lib/libxcb-1.17.0.tar.xz).
  Compare `tests/check_public.c` for the display cases. Its COPYING
  matches xcb-proto's. The matcher and parser tests cite
  [xcb-util-xrm](https://github.com/Airblader/xcb-util-xrm/tree/a17de570ab18bfd8b7b9bf23af9e0bb2249d02c9/tests).
  Keep [Ingo Bürk's 2016 notice](https://github.com/Airblader/xcb-util-xrm/blob/a17de570ab18bfd8b7b9bf23af9e0bb2249d02c9/COPYING)
  intact, including the final restriction on advertising and promotion.

## skrifa

- Select the FreeType License for the [fixed-point port](cargo-notice-freetype.md)
  and other FreeType excerpts. The two paragraphs in
  [blues.rs](https://github.com/googlefonts/fontations/blob/b373cdbc6043a791fb23b3e0f413649458f5e63a/skrifa/src/outline/autohint/metrics/blues.rs#L307-L322)
  reproduce [aflatin.c](https://github.com/freetype/freetype/blob/57617782464411201ce7bbc93b086c1b4d7d84a5/src/autofit/aflatin.c#L641-L653).
  The length threshold immediately below also corresponds.
- Resolved all distinct FreeType file references by extracting the
  revision and path from the archive's GitLab and GitHub blob links
  and comparing the [mirror](https://github.com/freetype/freetype) headers.
  The short revision for `ttcolr.c` resolves to
  [fc01e7dd](https://github.com/freetype/freetype/commit/fc01e7dd6710efade138d41b832dcd3f5893e3f9).
  All 45 file/revision pairs point to the FreeType terms, including
  `src/psaux` files with additional Adobe patent language.
  Nine revisions have the same [FTL.TXT](../../rust/audit/notices/skrifa-0.44.0-FreeType-FTL.TXT).
  The [tenth revision](https://github.com/freetype/freetype/blob/f1cd6dbfa0c98f352b698448f40ac27e8fb3832e/docs/FTL.TXT)
  referenced for `cffgload.c` and `cffobjs.c` differs only in the two
  URLs for the project website. The supplement includes this edition
  as well (SHA-256 `5a5ee54c5001bbad1cdc1a57cc3dd4c42199b2da09d39c7ee41fab002d02967f`).
  Keep both texts unaltered with source and include the FreeType credit
  in binary documentation. The supplement preserves the distinct
  notices, patent clauses and descriptions of changes. Inclusion of
  a reference credit does not imply a verbatim copy of that file.
- The [Skia language table](https://github.com/google/skia/blob/220fef664978643a47d4559ae9e762b91aba534a/src/sfnt/SkOTTable_name.cpp#L98)
  corresponds to `src/string.rs` in all 339 ordered identifier/tag
  pairs and the introductory comments. The [BSD terms](https://github.com/google/skia/blob/220fef664978643a47d4559ae9e762b91aba534a/LICENSE)
  match those at the revisions cited for bitmap and style handling.
- Rust's `src/decycler.rs` credits
  [hb-decycler.hh](https://github.com/harfbuzz/harfbuzz/blob/a2ea5d28cb5387f4de2049802474b817be15ad5b/src/hb-decycler.hh).
  It bounds the traversal instead of using an unbounded chain.
  Retain Behdad Esfahbod's specific 2025 grant and the notices on
  `hb-limits.hh`, `COLR.hh` and `hb-ot-cmap-table.hh`. The four commits
  linked from the crate agree on [COPYING](https://github.com/harfbuzz/harfbuzz/blob/a2ea5d28cb5387f4de2049802474b817be15ad5b/COPYING).
  Use the [Old MIT texts](../../rust/audit/notices/data-followup.md#licenseref-harfbuzz-old-mit)
  for this local identifier. Keep both disclaimer paragraphs.

## Additional evidence for the remaining sources

These findings do not select a license for a whole crate. They identify
what can already be attributed and where the remaining uncertainty lies.
The separate [dictionary review](cargo-dictionary-followup.md) handles
`icu_provider` and `quick-xml`.

### X11

- **xkeysym.** The [generator's two prologues](https://github.com/rust-windowing/xkeysym/blob/77596eb8319f8d7a97db6477f307a94a0905c439/keysym-generator/src/main.rs#L89-L98)
  supply `XK_NoSymbol` with value zero independently of the five
  headers. This accounts for all 2,575 alias/value pairs. The
  [xorgproto archive](https://xorg.freedesktop.org/archive/individual/proto/xorgproto-2024.1.tar.xz)
  contains `COPYING-x11proto`. Preserve the specific Open Group, Digital
  and Oracle terms on the four credited headers too. `XF86keysym.h`
  supplies names and numbers without a per-file license header.
  The original [forward table](https://github.com/xkbcommon/libxkbcommon/blob/f3210cbf27c79ed4294f85271476c6433446102f/src/keysym-utf.c#L1-L36)
  explicitly identifies the public-domain material. A separate
  [2020 contribution](https://github.com/xkbcommon/libxkbcommon/commit/0345aba082c83e9950f9dd8b7ea3bf91fe566a02)
  introduced the reverse function. The Rust `from_char` follows its
  special-key branches, exclusions, search and fallback. The later
  [SPDX annotations](https://github.com/xkbcommon/libxkbcommon/blob/e120807bdeb896d63abd366ea4478d79d91f1ae8/src/keysym-utf.c)
  mark Intel's following snippet separately. Confirm the reverse
  contributor's terms before extending the older dedication to this
  port. Retain Dan Nicholson's separate test notice.
- **x11rb.** [xcb-util-cursor 0.1.5](https://xorg.freedesktop.org/archive/individual/lib/xcb-util-cursor-0.1.5.tar.xz)
  credits Michael Stapelberg in both `cursor/load_cursor.c` and
  `cursor/parse_cursor_file.c`. The loader also credits Keith Packard.
  Keep both file notices and the [XRM database test credit](https://github.com/Airblader/xcb-util-xrm/blob/a17de570ab18bfd8b7b9bf23af9e0bb2249d02c9/tests/tests_database.c).
  The [record example](https://github.com/nibrahim/showkeys/blob/ecbd9db7f98d0d7c7f69d4d1c98f2674e28581ab/tests/record-example.c)
  matches the later upstream C file. The Rust example credits that
  implementation and describes it as GPLv3. Verify the scope of the
  [project's GPL text](https://github.com/nibrahim/showkeys/blob/faf59455e28a2b1ecfc223bda5ef097b2569ae61/LICENSE)
  for this port. In addition, the [tutorial](https://www.x.org/releases/X11R7.7/doc/libxcb/tutorial/index.html)
  records permission given to its author by Guy Keren. Confirm rights
  to redistribute the adapted tutorial and recover the original
  xcb-demo grant for `hypnomoire.rs`.

### Fonts and shaping

- **read-fonts.** The [Adobe glyph list](https://github.com/adobe-type-tools/agl-aglfn/blob/4036a9ca80a62f64f9de4f7321a9a045ad0ecfd6/glyphlist.txt)
  matches the crate except for the final LF. Preserve its BSD terms.
  Starting at line 62, `scripts/gen_agl.py` matches 195 consecutive
  lines of [FreeType's script](https://github.com/freetype/freetype/blob/80a507a6b8e3d2906ad2c8ba69329bd2fb2a85ef/src/tools/glnames.py#L4973).
  Use the 1996–2023 Turner, Wilhelm and Lemberg credit plus the FTL
  change and distribution notices if selecting FTL. The 582-character
  Type 1 prefix matches the [Fontations test subset](https://github.com/googlefonts/fontations/blob/cd4aaef57887dd1d8a5875e38c406843e66c9cab/font-test-data/test_data/type1/notoserif-regular.subset.pfa).
  It names Noto Serif 2.007 and Google LLC 2015–2021. Obtain the terms
  for that specific version and its glyph excerpts. Also review the
  Apple manual examples in `src/tables`, the
  [fontTools variation tests](https://github.com/fonttools/fonttools/blob/f73220816264fc383b8a75f2146e8d69e455d398/Tests/ttLib/tables/TupleVariation_test.py#L492)
  and the [sparse bit set decoder](https://w3c.github.io/IFT/Overview.html#sparse-bit-set-decoding).
- **harfrust.** The bundled `DoNotEmit.txt` matches
  [Unicode 16](https://www.unicode.org/Public/16.0.0/ucd/DoNotEmit.txt)
  byte for byte. Decoded the 624-byte `unicode_emoji_table.rs`
  using its nibble, byte and bit offsets and compared all code points
  through U+10FFFF against [Unicode 17 emoji data](https://www.unicode.org/Public/17.0.0/ucd/emoji/emoji-data.txt).
  Both identify exactly the same 2,848 extended pictographs.
  Preserve the Unicode notice. The two additional Indic inputs in
  `ot_shaper_use_table.rs` have [Microsoft MIT terms](https://github.com/harfbuzz/harfbuzz/blob/a0fc099681a69ae40665fbea74982a2e9d7a5260/src/ms-use/COPYING).
  The [HarfBuzz 13.0.0 license](https://github.com/harfbuzz/harfbuzz/blob/a0fc099681a69ae40665fbea74982a2e9d7a5260/COPYING)
  matches both cited HarfBuzz revisions for buffer and font handling.
  Check the file-specific credits on the other ports and the
  [OpenType and BCP 47 inputs](https://github.com/harfbuzz/harfbuzz/blob/a0fc099681a69ae40665fbea74982a2e9d7a5260/src/gen-tag-table.py)
  before a whole-archive decision.

### Graphics and numerical code

- **kurbo.** The [author list](https://github.com/linebender/kurbo/blob/838b69ef35f3381cefc007d86aa8364f5a6dc673/AUTHORS)
  names Raph Levien and Nicolas Silva. Both cited revisions of
  [cu2qu.py](https://github.com/fonttools/fonttools/blob/3b9a73ff8379ab49d3ce35aaaaf04b3a7d9d1655/Lib/fontTools/cu2qu/cu2qu.py)
  carry Google's 2015 Apache-2.0 header, distinct from the project
  [MIT text](https://github.com/fonttools/fonttools/blob/85c80be/LICENSE)
  accompanying the reverse-contour tests. Trace the stroke example
  through [Vello](https://github.com/linebender/vello/blob/d538f6511e2561bf9809bdef3c61b2629635a43d/examples/scenes/src/test_scenes.rs)
  to [Skia's 2018 Google BSD header](https://github.com/google/skia/blob/0d4d11451c4f4e184305cbdbd67f6b3edfa4b0e3/gm/trickycubicstrokes.cpp).
  All 165 long decimal pairs examined in the quadrature tables have
  both components in [Pomax's tables](https://github.com/Pomax/bezierinfo/blob/be94483c3a6e65e0261f296ffd874476e0c152fd/legendre-gauss.html).
  Preserve the [author's terms](https://github.com/Pomax/bezierinfo/blob/be94483c3a6e65e0261f296ffd874476e0c152fd/LICENSE.md).
  The quadratic arclength article cited by `src/quadbez.rs` returned
  HTTP 403. Still compare that implementation and the Lyon SVG port.
- **egui-wgpu.** [Rerun's shader](https://github.com/rerun-io/rerun/blob/55cf671d8c578648c9354a552d21f185a8eee688/crates/re_renderer/shader/generic_skybox.wgsl#L29-L46)
  matches the comments, function names and coefficients. The
  [egui change](https://github.com/emilk/egui/commit/b283b8a56032cea0f243cd6a1ddd4f9d5daec2dc)
  attenuates noise by 0.95. Retain [Rerun's MIT notice](https://github.com/rerun-io/rerun/blob/55cf671d8c578648c9354a552d21f185a8eee688/LICENSE-MIT).
  [Shadertoy](https://www.shadertoy.com/view/llVGzG) returned HTTP 403.
  Its author, exact shader text and reuse terms remain unverified.
- **vello_common.** The [first SIMD sketch](https://gist.github.com/raphlinus/5f4e9feb85fd79bafc72da744571ec0e)
  credits the 2025 Fearless_SIMD authors under Apache-2.0 or MIT.
  The [Neon sketch](https://gist.github.com/raphlinus/44e114fef2fd33b889383a60ced0129b)
  has no corresponding header. Determine which portions survive and
  their permission. Keep the 2006 Android and 2020 Reizner notices
  from [tiny-skia](https://github.com/linebender/tiny-skia/tree/68b198a7210a6bbf752b43d6bc4db62445730313)
  and [Skia's 2012 conical gradient credit](https://github.com/google/skia/blob/1e07a4b16973cf716cb40b72dd969e961f4dd950/src/shaders/gradients/SkConicalGradient.cpp#L83-L112).
- **vello_cpu.** The [blurrr source](https://git.sr.ht/~raph/blurrr/blob/master/src/distfield.rs)
  and the Rust port both combine a rounded-rectangle distance and an
  error function approximation. A grant was absent from the source
  and Cargo manifest examined. Resolve that adaptation separately.
  The [two](https://github.com/google/skia/blob/220738774f7a0ce4a6c7bd17519a336e5e5dea5b/src/opts/SkRasterPipeline_opts.h#L5039-L5078)
  [pipeline references](https://github.com/google/skia/blob/84ff153b0093fc83f6c77cd10b025c06a12c5604/src/opts/SkRasterPipeline_opts.h#L5030-L5075)
  and [sampling header](https://github.com/google/skia/blob/220fef664978643a47d4559ae9e762b91aba534a/include/core/SkSamplingOptions.h#L33-L50)
  resolve to identical project BSD terms. Retain Google 2018 and
  2020 credits respectively.
- **naga.** The `round_ties_even` polyfill in `src/proc/constant_evaluator.rs`
  follows the [original](https://github.com/imeka/ndarray-ndimage/blob/8b14b4d6ecfbc96a8a052f802e342a7049c68d8f/src/lib.rs#L98-L111)
  through the odd/even branches, changing i32 to i64.
  [MIT is available](https://github.com/imeka/ndarray-ndimage/blob/8b14b4d6ecfbc96a8a052f802e342a7049c68d8f/LICENSE-MIT).
  Track HLSL and LLVM excerpts separately.
- **pxfm.** The comment at `src/logs/log2p1.rs:245` matches
  [CORE-MATH line 1868](https://gitlab.inria.fr/core-math/core-math/-/blob/8ea8ea35c518d06b72de4cf1d528e7a2d16f104c/src/binary64/log2p1/log2p1.c#L1868).
  That file has MIT terms with 2022–2025 INRIA and CERN credits.
  Compare the other routines individually before extending this grant.

### Other inputs

- **fastrand.** The reservoir initialization, exhaustion safeguard and
  replacement step in `choose_multiple` correspond to
  [Rand 0.8.5](https://static.crates.io/crates/rand/rand-0.8.5.crate).
  Retain the Rand and Rust developer MIT credits. The
  [Lemire post](https://lemire.me/blog/2016/06/30/fast-random-shuffling/)
  shows the bounded integer method. No explicit grant was identified
  there for copied code. Resolve its scope and the separate ShareAlike
  conditions on the [multiplication helper](../../rust/audit/notices/fastrand-2.5.0-StackOverflow-credit).
- **const-oid.** The [input list](https://github.com/RustCrypto/formats/blob/3c35e972cd4bbaf72c947364fdb964f8f95c3e9a/const-oid/oiddbgen/src/main.rs#L29-L47)
  includes bcrypto ASN.1 sources and TCG, NIST and RFC-derived files
  in addition to the LDAP registry. Isolate identifier/value facts
  from any copied text before applying [IANA terms](https://www.iana.org/help/licensing-terms)
  to the registry subset.
