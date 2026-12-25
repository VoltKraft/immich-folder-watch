# Additional source choices for graphics dependencies

This review continues the [twelve open cases](cargo-data-followup.md#additional-evidence-for-the-remaining-sources).
The choices cover pinned Cargo source including examples, tests and
optional implementations. Keep each primary text and the
[additional notices](../../rust/audit/notices/data-resolution.md)
together. Binary retention, installed notice delivery and SPDX package
conclusions require separate checks.

| Cargo key | Source choice | Primary text | Archive SHA-256 |
| --- | --- | --- | --- |
| `kurbo v0.13.1` | MIT AND Apache-2.0 AND BSD-3-Clause AND LicenseRef-Pomax | `LICENSE-MIT` | `4b60dfc32f652b926df6192e55525b16d186c69d47876c3ead4da5cc9f8450e2` |
| `naga v30.0.2` | MIT AND 0BSD AND NCSA AND CC-BY-4.0 | `LICENSE.MIT` | `fd0dd362bf26c0ffdd143df6da66a25d287e196eff482f117771010b207ad163` |

## Kurbo

The crate's source and example trees match the [publisher's tree](https://github.com/linebender/kurbo/tree/838b69ef35f3381cefc007d86aa8364f5a6dc673/kurbo).
The [workspace AUTHORS](https://github.com/linebender/kurbo/blob/838b69ef35f3381cefc007d86aa8364f5a6dc673/AUTHORS)
supplies the two credits missing from the archive's README link.

- **Arc conversion.** The [2019 SVG implementation](https://github.com/linebender/kurbo/blob/34a94f5b34e2ab8f3363b4bd9af23f31cb6b876a/src/svg.rs)
  identifies Lyon. Compare the absolute radii, coordinate transform,
  radius correction and center calculation in
  [lyon_geom](https://github.com/nical/lyon/blob/b8c4520f57b04eb3c37e0afb435d5d84ab6f708b/geom/src/arc.rs#L52)
  with `src/svg.rs`. Its manifest offers [Nicolas Silva's MIT grant](https://github.com/nical/lyon/blob/b8c4520f57b04eb3c37e0afb435d5d84ab6f708b/LICENSE-MIT).
- **Quadratic length.** Raph Levien's [December 2018 explanation](https://raphlinus.github.io/curves/2018/12/28/bezier-arclength.html)
  links the [archived article](https://web.archive.org/web/20180418075534/http://www.malczak.linuxpl.com/blog/quadratic-bezier-curve-length/)
  by Mateusz Malczak, including the original C function. Compared
  with `QuadBez::arclen`, the overlap is the closed-form integral
  and notation such as `Sabc`. The C function expands each coordinate
  and divides the combined expression by a power of A. Rust computes
  vector products, uses reciprocal powers, switches to quadrature
  near straight lines and handles sharp kinks separately. Treat the
  formula as a mathematical reference. No article text or C listing
  is included in the archive. Keep the existing attribution.
- **Curve conversion.** The [cu2qu module](https://github.com/fonttools/fonttools/blob/3b9a73ff8379ab49d3ce35aaaaf04b3a7d9d1655/Lib/fontTools/cu2qu/cu2qu.py)
  covers the three ports in `src/cubicbez.rs` at lines 277, 324
  and 809. The [other revision](https://github.com/fonttools/fonttools/blob/85c80be6b693b035ba7f716e703f8e69afb00de5/Lib/fontTools/cu2qu/cu2qu.py#L215-L218)
  supplies the separate reciprocal-of-27 subdivision calculation.
  Both have the 2015 Google Apache header and the same additional
  [2016 credit](https://github.com/fonttools/fonttools/blob/3b9a73ff8379ab49d3ce35aaaaf04b3a7d9d1655/LICENSE.external#L156).
  Retain both, the Apache text and the port indications in the
  changed file. No separate NOTICE appears in either tree.
- **Test and example material.** The [fontTools reverse tests](https://github.com/fonttools/fonttools/blob/85c80be6b693b035ba7f716e703f8e69afb00de5/Tests/pens/reverseContourPen_test.py#L394-L418)
  already include the two issue-derived cases. The tests use the
  project MIT terms. The [Vello](https://github.com/linebender/vello/blob/d538f6511e2561bf9809bdef3c61b2629635a43d/examples/scenes/src/test_scenes.rs)
  and [Skia](https://github.com/google/skia/blob/0d4d11451c4f4e184305cbdbd67f6b3edfa4b0e3/gm/trickycubicstrokes.cpp)
  notices cover the stroke example and tricky cases in `src/stroke.rs`.
- **Coefficients.** Keep [Pomax's permission](../../rust/audit/notices/data-resolution.md#licenseref-pomax)
  as extracted licensing information for the local identifier. The
  [tables and terms](https://github.com/Pomax/bezierinfo/tree/be94483c3a6e65e0261f296ffd874476e0c152fd)
  permit reuse and prohibit claiming the author's entire work. Retain
  the free source link. Kurbo uses selected numerical coefficients.

## Naga

- **Hex parser.** The older 0.2.1 archive declares CC0-1.0.
  [The upstream relicensing](https://github.com/lifthrasiir/hexf/commit/8a14eb63c3823b0ed5a04a4a200a03ccde648a0d)
  and [0BSD text](https://github.com/lifthrasiir/hexf/blob/41f0018229c1ee3d6fd813b6808d1ad1f506554c/LICENSE)
  resolve the apparent discrepancy. Compare the [0BSD parser](https://github.com/lifthrasiir/hexf/blob/41f0018229c1ee3d6fd813b6808d1ad1f506554c/parse/src/lib.rs#L67)
  with `parse_hex_float_parts`. Both split sign, prefix, mantissa
  and exponent. Naga uses its own error type and i32 exponent.
- **Rust excerpts.** Keep the MIT texts for [ndarray-ndimage](https://github.com/imeka/ndarray-ndimage/blob/8b14b4d6ecfbc96a8a052f802e342a7049c68d8f/LICENSE-MIT)
  for the rounding helper and [arbitrary 1.4.2](https://static.crates.io/crates/arbitrary/arbitrary-1.4.2.crate)
  for the HashSet pattern credited in `src/arena/unique_arena.rs`.
  Naga's own lockfile selects that version. Rust's [byte boundary check](https://github.com/rust-lang/rust/blob/1.82.0/library/core/src/num/mod.rs)
  and [string helper](https://github.com/rust-lang/rust/blob/1.82.0/library/core/src/str/mod.rs)
  account for the signed byte comparison and bounded backwards
  search in `src/back/spv/helpers.rs`. Keep the Rust MIT grant.
- **HLSL.** The references in `src/back/hlsl/keywords.rs` cover
  [two keyword lists](https://github.com/MicrosoftDocs/win32/tree/c885cb0c63b0e9be80c6a0e6512473ac6f4e771e/desktop-src/direct3dhlsl)
  and [intrinsics](https://github.com/MicrosoftDocs/win32/blob/1682b99e203708f6f5eda972d966e30f3c1588de/desktop-src/direct3dhlsl/dx-graphics-hlsl-intrinsic-functions.md).
  Both revisions have identical CC BY documentation and MIT code
  grants. Conservatively retain both plus source links and the
  modification statement. The two Microsoft license files in the
  supplement omit trailing spaces. The [token definitions](https://github.com/microsoft/DirectXShaderCompiler/blob/d5d478470d3020a438d3cb810b8d3fe0992e6709/tools/clang/include/clang/Basic/TokenKinds.def)
  and [compiler intrinsics](https://github.com/microsoft/DirectXShaderCompiler/blob/18c9e114f9c314f93e68fbc72ce207d4ed2e65ae/utils/hct/gen_intrin_main.txt)
  point to the same NCSA grant. The referenced compiler files are
  outside the additional component exceptions listed there.
- **LLVM comparison.** `src/back/hlsl/help.rs` cites the
  [LLVM implementation](https://github.com/llvm/llvm-project/blob/50f9b8acafdca48e87e6b8e393c1f116a2d193ee/clang/lib/Headers/hlsl/hlsl_intrinsic_helpers.h#L78-L81)
  as an explanation of the accuracy issue. LLVM computes a fractional
  absolute quotient and selects a sign. Naga emits subtraction with
  a truncated quotient. No LLVM helper excerpt appears in this branch.

## Ten cases requiring further evidence

These observations narrow the earlier questions. They do not clear a
crate, establish package linkage or change any input.

- **const-oid.** Compared the [generator CSV](https://github.com/RustCrypto/formats/blob/3c35e972cd4bbaf72c947364fdb964f8f95c3e9a/const-oid/oiddbgen/ldap-parameters-3.csv)
  with the [IANA snapshot](https://www.iana.org/assignments/ldap-parameters/ldap-parameters-3.csv)
  retrieved during review. Both have 697 data rows. The name, type
  and OID fields differ in two rows. The generator assigns `GN`
  2.5.4.42 where the registry says RESERVED and removes a space in
  the `uddiv3ServiceKey` number. Retain the historical input for
  comparison. Replacing it would change the comparison. Still resolve
  the separate non-registry sources.
- **egui-wgpu.** The [original Rerun change](https://github.com/rerun-io/rerun/commit/c123c5987b5bea643a97595a8fd4d527ceaeb9e5)
  already identifies the Shadertoy example, before the egui port.
  Its [first shader](https://github.com/rerun-io/rerun/blob/c123c5987b5bea643a97595a8fd4d527ceaeb9e5/crates/re_renderer/shader/generic_skybox.wgsl#L19-L33)
  provides a fixed comparison point for the original author or an
  independently licensed implementation. Shadertoy still returned 403.
- **fastrand.** Both constants in `gen_u64` match
  [WyRand](https://github.com/wangyi-fudan/wyhash/blob/e4764a0b637d34d3421a7760affada9288b625a8/wyhash.h#L151)
  under the [Unlicense](https://github.com/wangyi-fudan/wyhash/blob/e4764a0b637d34d3421a7760affada9288b625a8/LICENSE).
  Keep this separate from the Lemire low-word rejection step in
  `gen_mod_u32`, `gen_mod_u64` and `gen_mod_u128` and the ShareAlike
  issue in `mul_high_u128`.
- **harfrust.** The [switch to HarfBuzz generation](https://github.com/harfbuzz/harfrust/commit/28b4c2504e0b05593fcaa88e73b2032f0f9464bd)
  and [HarfBuzz 13.0.0 output](https://github.com/harfbuzz/harfbuzz/blob/a0fc099681a69ae40665fbea74982a2e9d7a5260/src/hb-ot-tag-table.hh#L9-L10)
  identify comparison inputs dated 2024-12-06 and 2025-08-25.
  All 983 explicit active two-tag C initializer pairs appear in the
  1,271 active Rust pairs after removing language padding. Verify the
  remaining mappings against the separate multi-value tables and
  resolve the source names and comments.
- **pxfm.** Of 57 distinct 16-digit hex words in `src/logs/log2p1.rs`,
  56 occur among the binary64 encodings of the hexadecimal floating
  literals in [CORE-MATH](https://gitlab.inria.fr/core-math/core-math/-/blob/8ea8ea35c518d06b72de4cf1d528e7a2d16f104c/src/binary64/log2p1/log2p1.c).
  Retain the upstream MIT credit alongside Bartoshyk's BSD notice for
  this comparison. The other functions still require separate matches.
- **read-fonts.** The [first cited fontTools test revision](https://github.com/fonttools/fonttools/blob/f73220816264fc383b8a75f2146e8d69e455d398/Tests/ttLib/tables/TupleVariation_test.py#L492)
  has the same project MIT terms retained above. The
  [sparse bit set specification](https://w3c.github.io/IFT/Overview.html#sparse-bit-set-decoding)
  links the W3C Software and Document License. Preserve the edition
  and identify changes. The [feat](https://developer.apple.com/fonts/TrueType-Reference-Manual/RM06/Chap6feat.html)
  and [morx](https://developer.apple.com/fonts/TrueType-Reference-Manual/RM06/Chap6morx.html)
  manuals retain Apple copyright. Confirm permission for the specific
  example bytes separately from the font samples.
- **vello_common.** Comparing trimmed lines longer than 28 characters
  in `flatten_simd.rs` yielded 25 distinct matches in the
  [licensed sketch](https://gist.github.com/raphlinus/5f4e9feb85fd79bafc72da744571ec0e)
  and two in the [Neon sketch](https://gist.github.com/raphlinus/44e114fef2fd33b889383a60ced0129b).
  The latter include the cusp branch-prediction comment absent from
  the first sketch. A separate permission or a comparison of the
  adapted code is still needed.
- **vello_cpu.** The [review comment](https://github.com/linebender/vello/pull/948#discussion_r2071704890)
  requested the attribution when the blurred rectangle was introduced.
  The [pinned source](https://git.sr.ht/~raph/blurrr/blob/fa3bce5fbcf5640b1414c10ef93c57d4db41793e/src/distfield.rs)
  matches the earlier comparison byte for byte. The complete blurrr
  archive examined has no license file. Obtain terms for that source.
- **x11rb.** [The licensing commit](https://github.com/nibrahim/showkeys/commit/fe7f80bd6a7b48ca751eae4dab1284de3da210dd)
  includes the unchanged C record example and GPLv3 together, 19
  minutes after moving the example into tests. Review the Rust port
  under those terms or secure separate permission. The tutorial and
  xcb-demo questions remain independent.
- **xkeysym.** The [reverse mapping PR](https://github.com/xkbcommon/libxkbcommon/pull/134)
  and the [license compilation at that commit](https://github.com/xkbcommon/libxkbcommon/blob/0345aba082c83e9950f9dd8b7ea3bf91fe566a02/LICENSE)
  provide no explicit additional dedication for the reverse function.
  That LICENSE is byte-identical to the one at the crate's cited
  revision. Confirm the new contribution's terms with its author.
