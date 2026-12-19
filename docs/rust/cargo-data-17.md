# Source decisions for generated data and rendering

The following four decisions continue the
[ten remaining cases](cargo-data-resolution.md#ten-cases-requiring-further-evidence).
Use the original primary license and the
[additional notices](../../rust/audit/notices/data-17.md) together.
The scope is the exact source archive, including tests and conditional
code. Installed delivery, binary retention and package SPDX conclusions
were not tested here.

| Cargo key | Source choice | Primary text | Archive SHA-256 |
| --- | --- | --- | --- |
| `const-oid v0.10.3` | MIT AND CC0-1.0 | `LICENSE-MIT` | `be95d4a884358a21a199689323c29e9256b4a1b315e22f183d155422041d3a9a` |
| `fastrand v2.5.0` | MIT AND Unlicense AND LicenseRef-Lemire-public-domain AND CC-BY-SA-3.0 | `LICENSE-MIT` | `da7c62ceae207dd37ea5b845da6a0696c799f85e97da1ab5b7910be3c1c80223` |
| `harfrust v0.12.0` | MIT AND LicenseRef-HarfBuzz-Old-MIT AND ISC AND Unicode-3.0 AND CC0-1.0 | `LICENSE` | `c03d949a14aa089bbb282f7dd76a498a7f684428e4257202efc119ec010376f9` |
| `vello_cpu v0.2.0` | MIT AND BSD-3-Clause | `LICENSE-MIT` | `ace506ca414548966fcf3c283be94eb1cad8254de488791ee698bf438b0890a9` |

## const-oid

The [publisher's generated file](https://github.com/RustCrypto/formats/blob/3c35e972cd4bbaf72c947364fdb964f8f95c3e9a/const-oid/src/db/generated.rs)
matches the archived `src/db/generated.rs` byte for byte, SHA-256
`b882e80a58c5059ce88f0fe43851c9b8c78ddf7197d50dfefc20af64f849997d`.
The actual output determines the scope. Treat the Rust implementation,
constant declarations, organization and lookup table as RustCrypto's
MIT work. Retain the [IANA and IETF registry dedication](https://www.iana.org/help/licensing-terms)
for the registry data.

Independently parsed the Rust declarations and database references.
Each of 1,494 distinct records in 63 modules links a short descriptor
to a dotted decimal object identifier. Independently resolved each
pair from the [generator inputs](https://github.com/RustCrypto/formats/tree/3c35e972cd4bbaf72c947364fdb964f8f95c3e9a/const-oid/oiddbgen)
using the LDAP filter, named parent arcs, numeric tails and the two
additional bases in `src/main.rs`. All 1,494 records matched.

| Input | Records in the archive |
| --- | ---: |
| LDAP registry | 679 |
| Seventeen RFC text inputs | 573 |
| Reconstructed RFC 8894 list | 12 |
| Four [NIST lists](https://csrc.nist.gov/projects/computer-security-objects-register/algorithm-registration) | 47 |
| Manually prepared [TCG registry](https://trustedcomputinggroup.org/resource/tcg-oid-registry/) subset | 36 |
| Seven bcrypto specifications | 147 |

As a cross-check, replacing the seven local parser inputs in the
comparison with the publisher's ASN.1 modules reproduced the same
147 names and numbers. See [bake](https://github.com/bcrypto/bake/blob/9d13c7bfbb4baa95054507d230801c02ced2cbaa/spec/bake-module-v1.asn),
[bash](https://github.com/bcrypto/bash/blob/ae407306e4dd9257995a4107b7229b31d1e50190/spec/bash-module-v2.asn),
[belt](https://github.com/bcrypto/belt/blob/133bb4c3dacdb8ee0c5ff75a6ed29ec6a9769f64/spec/belt-module-v2.asn),
[bign](https://github.com/bcrypto/bign/blob/fb27a988de2c00561cd2488d7f9f12f683ff0e99/spec/bign-module-v2.asn),
[bpki](https://github.com/bcrypto/bpki/blob/9f0d62611083318dd3b08ea134e0206ac259f36c/spec/bpki-module-v2.asn),
[brng](https://github.com/bcrypto/brng/blob/6006958d99770ce144d9eb97512f49b4f4792897/spec/brng-module-v2.asn) and
[btok](https://github.com/bcrypto/btok/blob/f87f5eb7a9711825fa7b7520e0974ad6acf1f185/spec/btok-module-v1.asn).

This choice treats the assigned technical names and numbers as
[identifying facts](https://www.copyright.gov/help/faq/faq-protect.html)
and [short names](https://www.copyright.gov/circs/circ33.pdf).
The Rust generator sorts entries by its own module, number string and
name rules. The crate contains no external source documents, original
tables, descriptions, ASN.1 modules or structures. The
[IETF code component terms](https://trustee.ietf.org/documents/trust-legal-provisions/code-components-list-3/)
and the TCG document reproduction conditions need separate treatment
if shipping the generator inputs. CC0 applies only to registry rights.

The comparison found 76 additional generator results absent from the
crate, precisely the 53 Microsoft and 23 Kerberos entries. The
[input addition](https://github.com/RustCrypto/formats/commit/76a6717141047805479efbdf6dafb7f72e7710bf)
changed three generator files. It did not add either module to this
archive. Reopen the scope on regeneration or an archive change.

## HarfRust

The archived Rust source tree matches the
[publisher's tree](https://github.com/harfbuzz/harfrust/tree/60b28ea22b5261710018d69c168a762bcb28794c/harfrust/src).
Keep its MIT notice for the HarfBuzz developers and Yevhenii Reizner.

- **Language tags.** Followed the
  [switch to HarfBuzz generation](https://github.com/harfbuzz/harfrust/commit/28b4c2504e0b05593fcaa88e73b2032f0f9464bd).
  The previous comparison covered the 983 direct pairs. For each
  [multi-value row](https://github.com/harfbuzz/harfbuzz/blob/a0fc099681a69ae40665fbea74982a2e9d7a5260/src/hb-ot-tag-table.hh#L1462),
  looked up the indicated offset and count in
  `ot_languages3_multi_values`. Removing language padding and excluding
  commented rows yielded exactly the 1,271 active Rust pairs.
  The generated source carries HarfBuzz's mapping and annotations
  using [OpenType identifiers](https://learn.microsoft.com/en-us/typography/opentype/spec/languagetags)
  and [registered language names](https://www.iana.org/assignments/language-subtag-registry/).
  Keep the protocol registry dedication alongside HarfBuzz's grant.
- **Ported code.** Inspected first copyright blocks in C, C++, Ragel
  and generator sources in the [13.0.0 source tree](https://github.com/harfbuzz/harfbuzz/tree/a0fc099681a69ae40665fbea74982a2e9d7a5260/src)
  and the nine revision-pinned HarfBuzz file links in the Rust code.
  The 379 Old MIT blocks from the release and eight from pinned links
  have one common permission and disclaimer text after whitespace
  normalization. `GPOS.hh` uses the project's general notice.
  The [supplement](../../rust/audit/notices/data-17.md#licenseref-harfbuzz-old-mit)
  preserves the same [COPYING](https://github.com/harfbuzz/harfbuzz/blob/a0fc099681a69ae40665fbea74982a2e9d7a5260/COPYING)
  as the earlier local identifier, plus all 85 distinct credit lines.
  This conservative list includes reference files. Preserve Grigori
  Goronzy's [ISC terms](https://github.com/harfbuzz/harfbuzz/blob/a0fc099681a69ae40665fbea74982a2e9d7a5260/src/hb-ucd.cc)
  separately.
- **Data.** Keep [Microsoft's MIT terms](https://github.com/harfbuzz/harfbuzz/blob/a0fc099681a69ae40665fbea74982a2e9d7a5260/src/ms-use/COPYING)
  for the Indic overrides and [Unicode's license](https://www.unicode.org/license.txt)
  for the versioned data, including the [checked emoji and DoNotEmit inputs](cargo-data-followup.md#fonts-and-shaping).
  These source comparisons did not rerun the state machine generators.

## vello_cpu

The apparent license gap for blurrr is resolved by a direct successor
commit. The [SourceHut revision](https://git.sr.ht/~raph/blurrr/blob/fa3bce5fbcf5640b1414c10ef93c57d4db41793e/src/distfield.rs)
is the parent of [Raph Levien's licensing commit](https://github.com/raphlinus/blurrr/commit/3daa6066a87cd71a8057e95cadc7f1bdad30fb78).
It adds the license files and a README offering MIT or Apache.
The [licensed implementation](https://github.com/raphlinus/blurrr/blob/3daa6066a87cd71a8057e95cadc7f1bdad30fb78/src/distfield.rs)
matches the earlier 1,635 bytes exactly, SHA-256
`62fc078e49232405d8baebff6be120356e742822c8aec3292c8bc3330d3ed05d`.
Select the [MIT grant](https://github.com/raphlinus/blurrr/blob/3daa6066a87cd71a8057e95cadc7f1bdad30fb78/LICENSE-MIT)
for the rounded rectangle adaptation.

The saturation helper retains the channel extrema, scaling order
and explanatory comment in [tiny-skia](https://github.com/linebender/tiny-skia/blob/68b198a7210a6bbf752b43d6bc4db62445730313/src/pipeline/highp.rs#L621-L633).
Its license matches the [existing BSD notice](../../rust/audit/notices/tiny-skia-BSD).
Keep the file credits too. The 16 cubic matrix coefficients in
`src/fine/common/image.rs` correspond to [SkImageShader.cpp](https://github.com/google/skia/blob/220fef664978643a47d4559ae9e762b91aba534a/src/shaders/SkImageShader.cpp#L66-L69).
Retain its 2015 Google credit along with the 2018 and 2020 credits
for the [pipeline and sampling references](cargo-data-resolution.md#ten-cases-requiring-further-evidence).

## fastrand

Use MIT for the crate and [Rand adaptation](cargo-data-followup.md#other-inputs).
The [WyRand comparison](cargo-data-resolution.md#ten-cases-requiring-further-evidence)
identifies the separate Unlicense input.

[The blog's linked implementation](https://github.com/lemire/Code-used-on-Daniel-Lemire-s-blog/blob/53f13212e01de339b1f7be120c9d970fbeaa965f/2016/06/29/shuffle.c#L56-L73)
contains the same multiply, low-word threshold and retry steps
used at three integer widths. Daniel Lemire's [licensing statement](https://github.com/lemire/Code-used-on-Daniel-Lemire-s-blog/blob/53f13212e01de339b1f7be120c9d970fbeaa965f/README.md#licensing)
explicitly dedicates his code to the public domain unless otherwise
stated. The compared function carries no contrary grant.

Apply the same [source rule as arboard](cargo-ports-resolution.md#stack-overflow-contributions).
The [454-byte Rust helper](cargo-notice-review-shared.md#the-multiplication-helper-in-fastrand)
was already present in June 2020, before the second answer revision.
Rechecked the [March 2015 answer](https://stackoverflow.com/revisions/28904636/1)
and the [date rule](https://stackoverflow.com/help/licensing).
The split operands, products and carry sequence correspond. The
Rust adaptation changes word widths and inlines the cross-products.
Preserve [craigster0's attribution and license link](../../rust/audit/notices/fastrand-2.5.0-StackOverflow-credit).
Record CC BY-SA 3.0 for the source contribution. This is a conservative
selection and makes no claim that the arithmetic itself is protected.
The adapter's rights, ShareAlike scope and compatibility with
AGPL-3.0-only on distribution of sources or binaries remain open.
If these conditions cannot be met, replace the helper and requalify
the resulting tree. Only the Linux builds use this package, while both
source kits include it.

## Six remaining sources

- **egui-wgpu.** The [Rerun contributor](https://github.com/rerun-io/rerun/pull/5279#discussion_r1502397261)
  explicitly identifies Shadertoy as the source. The
  [Jimenez and article references](https://github.com/rerun-io/rerun/pull/5279#discussion_r1502393249)
  were suggested in review. Those citations cannot establish
  independent implementation. Obtain the grant for the cited shader
  or replace this implementation before concluding the source review.
- **pxfm.** An expanded comparison against 41 [binary64 sources](https://gitlab.inria.fr/core-math/core-math/-/tree/df4d068f2408344133a0963b08b80ef6b0752fd2/src/binary64)
  found all 2,490 distinct 16-hex-digit words in `src/err/erf_poly.rs`
  in both `erf.c` and `erfc.c`, and all 1,142 in
  `src/logs/log2p1_tables.rs` in `log2p1.c`. Compared binary64 bit
  patterns of C hexadecimal floating literals after removing Rust
  digit separators. The overlap identifies candidate sources but
  cannot distinguish donors sharing a table. Retain the respective
  Paul Zimmermann and Sibidanov, Zimmermann, Hubrecht and Jeannerod
  credits when reviewing these functions under the
  [CORE-MATH MIT terms](https://gitlab.inria.fr/core-math/core-math/-/blob/df4d068f2408344133a0963b08b80ef6b0752fd2/LICENSE).
  No equivalent complete mapping of the other implementations was
  established.
- **read-fonts.** The original [Noto Serif Regular](https://github.com/notofonts/noto-fonts/blob/88da0baa7d1054eca186edb439c97449bfe7b8dd/hinted/ttf/NotoSerif/NotoSerif-Regular.ttf)
  resolves the version question. The font's name records 0, 5 and 6
  match the 2015–2021 Google credit, version 2.007 including the full
  ttfautohint options and PostScript name of the
  [Fontations test subset](https://github.com/googlefonts/fontations/commit/e054134bb88e1484a16152beb50397da2efa2318).
  Record 13 specifies SIL OFL 1.1 and record 14 links the OFL.
  Keep the original credit and the [2018 Noto project notice](https://github.com/notofonts/noto-fonts/blob/88da0baa7d1054eca186edb439c97449bfe7b8dd/LICENSE).
  This comparison covers metadata. Determine the scope of the
  converted glyph program excerpts and Apple's separate examples.
- **vello_common.** The [Neon sketch](https://gist.github.com/raphlinus/44e114fef2fd33b889383a60ced0129b/223b91acb2511174f5d3ebee044b7eb5a638e6ea)
  itself credits Kurbo for the conversion to quadratic segments.
  The later [subdivision logic](https://github.com/linebender/vello/blob/7073a85d61ee099d1d3595651ddf92302b074348/sparse_strips/vello_common/src/flatten_simd.rs#L469-L531)
  retains the cusp selection and its comment while replacing Neon
  operations with portable SIMD. The associated
  [Vello review](https://github.com/linebender/vello/pull/1092)
  discusses combining the sketches. No express grant for reuse of
  the Neon sketch was located there. The Kurbo decision alone cannot
  supply it.
- **x11rb.** [X.Org's xcb-demo 0.1 archive](https://www.x.org/archive/individual/xcb/xcb-demo-0.1.tar.bz2)
  has SHA-256 `20753bb59558dc00311a5a296fc6c4b3fcff04b86b2579fcb459c89b17d733a4`.
  Its `hypnomoire.c` credits Bart Massey and Jamey Sharp, 2001–2002,
  and directly references `COPYING`. Retain that permission including
  its author advertising restriction. This supplies the demonstration
  grant sought earlier. The GPLv3 record example and permission to
  redistribute the tutorial remain separate.
- **xkeysym.** [The port author](https://github.com/rust-windowing/xkeysym/pull/9)
  confirms a direct port. The discussion concerns adding links to
  the sources. The [subsequent three-license change](https://github.com/rust-windowing/xkeysym/pull/14)
  was made in the Rust project. Neither discussion supplies the
  upstream reverse contributor's grant. Preserve this distinction
  when requesting clarification on [libxkbcommon PR 134](https://github.com/xkbcommon/libxkbcommon/pull/134).
