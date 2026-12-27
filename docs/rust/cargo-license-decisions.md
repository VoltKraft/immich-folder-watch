# Cargo source license decisions for the Rust candidate

**Current coverage is [261 of 271 sources](cargo-notice-review-07e3a7ef.md#review-of-the-last-17-keys).**
The 177-source report and its 94-key queue below form the immutable
baseline for the follow-up. Use the combined report for the ten keys
still open.

The two Cargo lockfiles are unchanged from `e9e9e457` to `07e3a7ef`.
This review records 159 additional source license decisions. Together with the [18 prior identifications](cargo-notice-review-982ec3a9.md#source-decisions)
this covers **177 of the 271 Cargo keys** in the [last source review](cargo-notice-review-56a25007.md).
At this checkpoint, 94 still needed a source decision. The disqualified package remains a
historical control. Its 271 aggregate SPDX conclusions stay at
`NOASSERTION`. [RI-AC09](../project.md#rust-acceptance-criteria) remains open.

These decisions apply to the pinned original archives listed below,
including their source notices. They select one grant where the author
offers alternatives. Changes to a release payload, a compiler source
tree, license terms or credit coverage require fresh comparison.
Record the actual candidate and installed notices separately before
using a source decision in the generated SPDX. A source decision alone
cannot establish linkage or compliance of the entire distribution.

## Decisions and obligations

The first review’s 71 MIT choices have the complete permission, inclusion and
disclaimer clauses of the [MIT text](https://spdx.org/licenses/MIT.html).
The [replay check](../../tools/rust-qa/prototype/offline/cargo_license_decisions.py)
compares them with the [repository reference](../../rust/audit/notices/accesskit-MIT)
after folding whitespace. Headers, contributor names and years vary.
Retain each original license and each credit with distributed copies or
substantial portions. Preserve both license files where supplied. The
MIT option permits inclusion under the project's
[AGPL-3.0-only terms](../../LICENSE), subject to preserving those notices.
See the [GNU license list](https://www.gnu.org/licenses/license-list.html#Expat)
and [desktop standard](../rust-desktop-standard.md#rds-07-dependencies-and-licensing).

The first review uses six groups to explain how the source-specific evidence
affects the choice.

- **README** covers 39 crates. Their indexed texts are license sections
  offering MIT, including contribution terms or credits where present.
  The original manifests of anstyle, toml_datetime and toml_parser inherit
  licensing from their workspace. The normalized manifests confirm the
  choice. The older slash form in downcast-rs, fallible-streaming-iterator,
  guillotiere and version_check denotes alternatives. The downcast-rs
  template [repeats the README credit](cargo-notice-review-f6ca516c.md#shared-futures-notices).
  In rustls-native-certs the extra ISC option is also explicit in
  `LICENSE`. The four futures entries keep both Alex Crichton and Tokio
  credits. See the fifth review for the additional ranges in
  futures-channel and futures-util.
- **Headers** covers 19 crates. The text accompanying the code and the
  README or manifests permit MIT. Retain the Rust Project Developers'
  years, the rust-url and rust-hex credits and the other original headers,
  including the Fuchsia authors in zerocopy-derive. That crate also offers
  BSD-2-Clause. The event-listener-strategy comment misspells
  `SPDX-Licenser-Identifier`. Its words, README and manifests agree on
  the alternatives. The pin-project-lite decision covers 0.2.18. It cannot
  date the separate [http-body-util expansion](cargo-notice-review-2d37d918.md).
- **Credits** covers four crates. The extra `COPYRIGHT` files in euclid
  and multiversion_no_op explicitly allow MIT. Preserve the Servo and
  Mozilla credits. Keep the linebender_resource_handle `AUTHORS` list
  with its original headers. The `parking` third-party text names the
  Rust Project Developers, 2014–2020, and explicitly permits MIT.
  The third review assesses the separate atomic-waker text.
- **Context** covers eight keys. The displaydoc and event-listener
  [references](cargo-notice-review-bb98cf11.md#references-outside-the-license-sections)
  describe a technique and a related primitive. Preserve both citations.
  The fdeflate excerpts describe numeric tables required by the DEFLATE
  format. The httparse NEON comment refers to the corresponding 256-bit
  implementation. In rand_core the extra range documents a trait.
  Both Smithay versions match clipboard example messages containing
  “Copied from”. The wgpu-core matches concern pipeline layouts and vertex
  state. The crate's three WGSL inputs carry no separate grant. These
  ranges give no additional license condition. The wgpu-core decision
  excludes the [egui-wgpu shader](cargo-notice-review-56a25007.md#single-range-mit).
- **Tectonic** covers cfg_aliases. Its own MIT license and the MIT grant
  in `NOTICES.md` cover the parser and the [identified Tectonic source](cargo-notice-review-982ec3a9.md#two-additional-multi-range-checks).
  Include the [2019 header](../../rust/audit/notices/cfg_aliases-0.2.2-Tectonic-header)
  alongside the original terms, README and Rust attribution. The replay
  binds all four to this archive.
- **Apache** covers self_cell. The manifests and README explicitly offer
  Apache-2.0 or GPL-2.0-only. Select [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0)
  for AGPLv3 compatibility. The complete text matches the
  [Apache reference](../../rust/audit/notices/egui-Apache-2.0) after
  folding whitespace. Include the license, preserve applicable notices
  and mark modifications under section 4. There is no separate NOTICE in
  this archive. Preserve the alternative text as supplied.

The source review included the original lockfile digests, declarations,
license files, marked passages and other reuse references. The six
`build.rs` files select compiler features or configuration, emit a private
module from Serde's own template or locate xkbcommon. The last item
requires a separate native-library assessment. Binary test fixtures were
hashed only. The decisions do not certify external dependencies,
unmarked code origins or all build outputs.

For zerocopy-derive, retain the MIT grant for the
[synstructure test macro](https://github.com/joshlf/synstructure/blob/400499aaf54840056ff56718beb7810540e6be59/src/macros.rs#L212-L317)
cited in `src/output_tests/mod.rs`. Its
[donor license](https://github.com/joshlf/synstructure/blob/400499aaf54840056ff56718beb7810540e6be59/LICENSE)
credits Nika Layzell, 2016, and matches synstructure 0.14.0 at SHA-256
`219920e865eee70b7dcfc948a86b099e7f4fe2de01bcca2ca9a20c0a033f2b59`.
That crate is in all four frozen worker trees. Verify these bytes
separately in each candidate even if filed under a different owner.

### Second review of 24 archives

- **Declarations** covers six MIT choices. Retain the Rust credits
  where present. The extra references cover behavior such as key
  derivation in ahash, syntax shared with `format!` in quote and
  trait-derived proxies in zbus. **Probes** covers six more. The
  references concern Cargo flags, linker options, MSVC paths and Windows
  calling conventions, a CRC algorithm paper and inspiration from
  generic-array. They identify no distinct license condition. The four
  build scripts in ahash, crc32fast, num-traits and quote select compiler
  or target settings.
- **Rust** covers siphasher and errno. Keep the explicit Rust Project
  Developers attribution with their MIT alternative. **ThirdParty**
  covers uuid. Preserve the MIT terms in `src/rng.rs` with the rust-random
  and Rust Project Developers credits for the vendored getrandom code.
- **Template** covers bytemuck. The [SPDX MIT template](https://github.com/spdx/license-list-data/blob/v3.27.0/json/details/MIT.json)
  explicitly allows “(including the next paragraph)” after “this
  permission notice”. Preserve that wording. The replay accepts it
  only for the reviewed key.
- **Catalog** covers profiling. Use the [upstream MIT text](../../rust/audit/notices/profiling-MIT).
  Its README mentions NotoSans-Medium.ttf in an example. None of the
  13 archive files includes that font.
- **Family** covers the four unmodified AccessKit archives. The
  [pinned repository](../../rust/audit/gui-inputs.json) provides
  [MIT](../../rust/audit/notices/accesskit-MIT) and
  [Chromium BSD](../../rust/audit/notices/accesskit-Chromium-BSD).
  Retain both, including Google's 2015 credit and the individual
  Chromium headers citing `LICENSE.chromium`. Keep the conditions and
  disclaimer in source and binary documentation. Do not imply endorsement.
  The kurbo-derived geometry also permits MIT. The patched accesskit_unix
  requires its own review.
- **Tests** covers utf_types. Choose MIT for the code and retain the
  explicit [CC0 dedication](https://creativecommons.org/publicdomain/zero/1.0/)
  for the tests. Both terms describe the source archive regardless of
  whether those tests ship.
- **Unicode** covers icu_locale_core and zerovec. Their identical licenses
  match the [Unicode terms](../../tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt)
  from “NOTICE TO USER”. Preserve the Unicode 2020–2024 and ICU IBM
  1995–2016 credits and full notices with copies or accompanying
  documentation. Avoid promotional use of holder names.

### Third review of 24 archives

**Direct.** Select MIT in all six cases. In lock_api retain Amanieu
d'Antras's 2016 and 2018 headers. In itertools retain SimonSapin's
ZipLongest dedication. The font-types hits in `src/name_id.rs` are OpenType
field names and explanations. There is no font in this archive.
core_detect explicitly includes stdarch under the Rust dual license
and credits the Rust Project Developers for 2017–2020. Preserve this
attribution. In x11-dl preserve the public-domain statements in the
bindings alongside the package's MIT text. Its build script locates
libraries, which need their own runtime review.

The async-io build script probes compiler support. The
[libuv reference](https://github.com/libuv/libuv/blob/e9d91fccfc3e5ff772d5da90e1c4a24061198ca0/src/unix/poll.c#L78-L80)
in `src/lib.rs:2195` describes platform behavior for nonblocking mode.
The old [0.1.6 third-party notice](https://github.com/smol-rs/async-io/blob/v0.1.6/LICENSE-THIRD-PARTY)
matches the separate parking 2.2.1 text byte for byte. The current
source imports `parking::Parker`. Preserve the 2014–2020 Rust credit
under parking.

**Futures.** atomic-waker and futures-lite both explicitly allow MIT.
Their identical `LICENSE-THIRD-PARTY` has SHA-256
`6226d0632e2e1a80c23597e964da9812ae193c535fe058154afb034e94167aa5`.
The first block occurs in the [futures Apache text](https://github.com/rust-lang/futures-rs/blob/0.3.34/LICENSE-APACHE).
The second contains the complete [futures MIT grant](https://github.com/rust-lang/futures-rs/blob/0.3.34/LICENSE-MIT)
byte for byte. The corresponding [license statement](https://github.com/rust-lang/futures-rs/blob/0.3.34/README.md#license)
confirms the choice. Use MIT and preserve both blocks including Alex
Crichton and Tokio's credits. This comparison identifies the two grants
without dating the original code transfer.

**Fork.** Select MIT for tree_magic_mini. Keep the 2017 copyright line,
the fork credit and the README distinction between runtime lookup and
embedded data. The [earlier comparison](cargo-notice-review-e1b3b728.md#other-source-records)
matched the original tree_magic grant. Recheck that the optional
GPL database is absent from both candidate Linux dependency trees.

**Split.** dpi requires `Apache-2.0 AND MIT` for the whole archive.
Sections 1–9 match the Apache text above. Only the placeholder brackets
in the appendix change to braces. The README and `src/libm.rs` specify
MIT alone for the math implementation. `src/lib.rs:71–72` compiles it
when the std feature is off. The
[libm 0.2.11 sources](https://github.com/rust-lang/libm/tree/libm-v0.2.11/src/math)
contain the cited rounding expression, truncation and sign operations,
and the same `force_eval` macro as the moving reference. The
[libm grant](https://github.com/rust-lang/libm/blob/libm-v0.2.11/LICENSE.txt)
covers the library under MIT. Preserve `LICENSE-LIBM-MIT` and its full
musl and math credits alongside dpi's Apache terms.

**Data.** Select `MIT AND Unicode-3.0` for each crate. At the revisions
in the original `.cargo_vcs_info.json` files, both upstream
`src/tables.rs` files match the archived bytes. The
[unicode-ident generator](https://github.com/dtolnay/unicode-ident/blob/c1ac3afb721f3cea6527bc2255340a04d0de3ca0/generate/src/main.rs)
identifies the Unicode 18.0.0 XID properties including the test tables.
The [unicode-properties generator](https://github.com/unicode-rs/unicode-properties/blob/b5594806088d6492327228a74d05c881b9b3c042/scripts/unicode.py)
reads UnicodeData.txt and emoji-data.txt. The generators were inspected
without running them. Preserve the Rust headers and both complete
`LICENSE-UNICODE` originals with their distinct dates, 1991–2023 and
1991–2026. Check the current data copyright alongside the earlier
credit. The [Unicode v3 terms](https://www.unicode.org/license.txt)
match the [repository copy](../../tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt)
at SHA-256 `e7a93b009565cfce55919a381437ac4db883e9da2126fa28b91d12732bc53d96`.

#### Pinned donor comparisons

These twelve MIT decisions include the indicated source adaptations.
The comparison read original source and license files. The offline check
pins the crate bytes and indexed notices. It does not retrieve the donor
repositories. Check the named credits and complete donor terms separately
in every applicable candidate. Add missing notices before concluding the
package license.

Rust's older `LICENSE-MIT` matches the 1,023-byte reference at SHA-256
`23f18e03dc49df91622fe2a76176497404e46ced8a715d9d2b67a7446571cca3`.
The newer text at
`b71bd43a069ca0641a9ecfe585ca7b3c53b5cc1608f8b68321168698e28b5ea1`
adds “Copyright (c) The Rust Project Contributors”. Retain that line
for the newer sources, plus the Rust Project Developers attribution
from their `REUSE.toml` files. The relevant compiler and library paths
fall under the general dual grant. The older source checks used the
respective `COPYRIGHT`, file headers and MIT text.

| Crate | Original compared and terms to retain |
| --- | --- |
| annotate-snippets | The renderer shares span layout code with the [emitter](https://github.com/rust-lang/rust/blob/160905b6253f42967ed4aef4b98002944c7df24c/compiler/rustc_errors/src/emitter.rs) and buffer operations with [styled_buffer](https://github.com/rust-lang/rust/blob/894f7a4ba6554d3797404bbf550d9919df060b97/compiler/rustc_errors/src/styled_buffer.rs). Use the newer and older Rust texts respectively. |
| itoa and zeroize | The [integer formatter](https://github.com/rust-lang/rust/blob/1.92.0/library/core/src/fmt/num.rs#L190-L253) and [as_chunks_mut](https://github.com/rust-lang/rust/blob/1.88.0/library/core/src/slice/mod.rs) share implementation and safety comments with the respective crates. Both use the newer Rust text. |
| polling | The [Windows timeout conversion](https://github.com/rust-lang/rust/blob/db5476571d9b27c862b95c1e64764b0ac8980e23/src/libstd/sys/windows/mod.rs) matches the rounding comments in `src/iocp/mod.rs`. Retain its 2014 Rust Project Developers header and older MIT text. |
| utf8_iter | Keep Mozilla’s grant and the older Rust grant for [CharIndices](https://github.com/rust-lang/rust/blob/ab32548539ec38a939c1b58599249f3b54130026/library/core/src/str/iter.rs), cited in `COPYRIGHT` and `src/indices.rs`. The conditional CC0 statement in `COPYRIGHT` has no corresponding designation in the archive's test sources. |
| rustls-pki-types | The [address parser](https://github.com/rust-lang/rust/blob/fc13ca6d70f7381513c22443fc5aaee1d151ea45/library/core/src/net/parser.rs), [IPv6 constructor](https://github.com/rust-lang/rust/blob/fc13ca6d70f7381513c22443fc5aaee1d151ea45/library/core/src/net/ip_addr.rs#L1196-L1212) and [buffered reader](https://github.com/rust-lang/rust/blob/91cfcb021935853caa06698b759c293c09d1e96a/library/std/src/io/mod.rs#L1990) cover the adaptations in server_name.rs and pem.rs under the older Rust grant. The data README identifies the DER inputs as encoded ASN.1 identifiers. |
| memmap2 | Compare the allocation guard in [RawVec](https://github.com/rust-lang/rust/blob/db78ab70a88a0a5e89031d7ee4eccec835dcdbde/library/alloc/src/raw_vec.rs#L495) with the slice size check in `src/unix.rs`. Keep the older Rust grant and both authors’ README credits. |
| Both syn versions | The test examples match the [restricted constructor](https://github.com/rust-lang/rust/blob/1.43.0/src/test/ui/resolve/auxiliary/privacy-struct-ctor.rs) and exercise the [leading bar syntax](https://github.com/rust-lang/rust/blob/1.43.0/src/test/ui/or-patterns/remove-leading-vert.rs) under the older Rust grant. |
| proc-macro2 | The literal escape parser matches the [0.0.5 implementation](https://github.com/rust-lang/literal-escaper/blob/v0.0.5/src/lib.rs) with the same 1,023-byte MIT text. The crate's build script probes compiler capabilities. |
| wayland-scanner | The token parser matches the [two syn 1.0.105 ranges](cargo-notice-review-e1b3b728.md) with the same 1,023-byte MIT text. Preserve the opening references separately from XML protocol grants. |
| hyper-rustls | The stream wrapper cites [hyper-tls](https://github.com/hyperium/hyper-tls/blob/62e3376/src/stream.rs), SHA-256 `e06a1cf708c985ed086413cb6e80825ea3883fdeec562f91ac31ae1b4c0e444c`. Keep [Sean McArthur's 2017 MIT grant](https://github.com/hyperium/hyper-tls/blob/62e3376/LICENSE-MIT) alongside the crate's Joseph Birr-Pixton credit. |

### Fourth review of 16 archives

The source expressions include the examples, policies and test data
actually in the original archives. The worksheet compares the package's
top-level selection and indexed bytes. A match does not establish that
every donor credit below is present or that a test reached the binary.
Check these terms separately in the source kit and the distributed
documentation before changing any SPDX conclusion.

**Covenant.** Choose MIT for async-broadcast, bitflags and presser.
Their `CODE_OF_CONDUCT.md` files credit Contributor Covenant 1.4.
The archived [version 1.4](https://github.com/ethicalsource/contributor_covenant/blob/317c909e3aad244607f1f1ebf0c4907cbdba3c01/content/version/1/4/code-of-conduct.md)
and [contemporaneous grant](https://github.com/ethicalsource/contributor_covenant/blob/317c909e3aad244607f1f1ebf0c4907cbdba3c01/LICENSE.md)
identify CC BY 4.0 for the adapted policy. Its grant has SHA-256
`030cdb4fdfb7a9dfdbb87112fee428c835ae9f0757347ea8b5619434b8c2d331`.
After stripping site metadata and folding whitespace, presser replaces
the contact placeholder. The other two also omit words from the pledge
and the FAQ reference. Preserve attribution, identify the adaptations,
retain supplied notices and include the [license link](https://creativecommons.org/licenses/by/4.0/).
Do not apply additional restrictions to the CC material. Keep the
separate 2014 Rust header in bitflags and Embark contribution terms in
presser.

**Examples.** Select MIT for both thiserror versions and url. Preserve
the additional BSD-3-Clause terms for the identified examples below,
including copyright, conditions and disclaimer in source and binary
documentation. Never imply endorsement. The two BSD grants have
identical text from “Redistribution” after whitespace folding.

- In both `tests/test_expr.rs` files the shift and overflow formatting
  examples follow [rcc 0.8.0](https://github.com/jyn514/rcc/blob/0.8.0/src/data/error.rs).
  Retain [Joshua Nelson's 2019–2020 notice](https://github.com/jyn514/rcc/blob/0.8.0/LICENSE.txt),
  SHA-256 `74c49b7755ba028cdf248ab6915fc10bfa49497fe22b53ad28a692f961621706`.
  The `UnknownComponent` suggestion also occurs in Rustup
  [1.24](https://github.com/rust-lang/rustup/blob/1.24.0/src/errors.rs)
  and [1.26](https://github.com/rust-lang/rustup/blob/1.26.0/src/errors.rs)
  with different formatting expressions. Both carry the same
  [2016 Rust Project Developers MIT text](https://github.com/rust-lang/rustup/blob/1.26.0/LICENSE-MIT).
  Preserve it. These comparisons cannot date the example's transfer.
  Both build scripts probe compiler support.
- The url archive names a [specific WPT revision](https://github.com/web-platform-tests/wpt/tree/befe66343e5f21dc464c8c772c6d20695936714f/url/resources)
  inside both JSON inputs used by `tests/wpt.rs`. After parsing JSON,
  the setters file differs by the source comment. All 819 URL case
  objects occur in the upstream data with at least the same multiplicity.
  Retain the [web-platform-tests contributors' grant](https://github.com/web-platform-tests/wpt/blob/befe66343e5f21dc464c8c772c6d20695936714f/LICENSE.md)
  at SHA-256 `5fac07febb0e2a97fb0d7b0def149ec08b642e1ba4b9c345283ab1cbd2af6570`
  and the rust-url headers.

**IDNA.** Choose MIT for idna. All 24 nonempty decoded/encoded pairs
from [punycode.js 2.3.1](https://github.com/mathiasbynens/punycode.js/blob/v2.3.1/tests/tests.js)
occur in `tests/punycode_tests.json`. The last description incorporates
the preceding comment. Keep [Mathias Bynens's MIT grant](https://github.com/mathiasbynens/punycode.js/blob/v2.3.1/LICENSE-MIT.txt)
and the rust-url headers. `tests/IdnaTestV2.txt` exactly matches the
775,810-byte [Unicode 16.0.0 data](https://www.unicode.org/Public/idna/16.0.0/IdnaTestV2.txt).
Keep the 2024 notice and Unicode v3 terms with this test input. This
additional grant is absent from the top-level Cargo choice.

**Bench.** Preserve tinystr's Unicode v3 text. The
[original benchmarks](https://github.com/zbraniecki/tinystr/tree/4e4eab55dd6bded7f29a18b41452c506c461716c/benches)
contain the string sets now in `benches/common/mod.rs` and construction
loops in `benches/construct.rs`. The
[serialization tests](https://github.com/zbraniecki/tinystr/blob/4e4eab55dd6bded7f29a18b41452c506c461716c/tests/serde.rs)
share JSON and binary examples. Retain the [original MIT option](https://github.com/zbraniecki/tinystr/blob/4e4eab55dd6bded7f29a18b41452c506c461716c/LICENSE-MIT),
matching the 1,023-byte reference. Only the test cites this exact revision.

**Fixture.** Select MIT for vcpkg with Jim McGrath's 2017 credit.
All 211 `.lib`, 120 `.dll` and ten `.a` archive members are empty
placeholders under `test-data/`. The remaining fixtures contain path
lists, status metadata and empty markers. The replay rejects added or
nonempty library files. No third-party library was loaded.

**Library.** The following MIT choices retain the older Rust MIT text
identified above. These comparisons establish the matching code and
grant. Where a reference lacks a revision, the linked file is the
comparison source and does not establish the first version copied.

- In async-task, compare the padding calculation and extension in
  `src/utils.rs` to [Layout](https://github.com/rust-lang/rust/blob/1.68.1/library/core/src/alloc/layout.rs).
  In arraydeque the slice helpers and safety comments correspond to
  [MaybeUninit](https://github.com/rust-lang/rust/blob/1.68.1/library/core/src/mem/maybe_uninit.rs).
  Keep the original Andy Lok credit.
- In ipnet the four method signatures of `IpStep` match the
  [Step trait](https://github.com/rust-lang/rust/blob/1.35.0/src/libcore/iter/range.rs).
  Preserve the Juniper notice. In half, both 16-bit ordering functions
  adapt the sign handling and documentation of
  [f32::total_cmp](https://github.com/rust-lang/rust/blob/1.68.1/library/core/src/num/f32.rs#L1306-L1366).
  Retain Kathryn Long's 2021 credit in `.reuse/dep5`.
- async-process wraps [process tests](https://github.com/rust-lang/rust/blob/1.68.1/library/std/src/process/tests.rs)
  in asynchronous calls. Retain the test origin and libuv behavior
  reference as in async-io. web-time cites [std::time](https://github.com/rust-lang/rust/blob/1.68.1/library/std/src/time.rs)
  for its API and docs. Its [Serde reader](https://github.com/serde-rs/serde/blob/5fa711d75d91173aafc6019e03cf8af6ac9ba7b2/serde/src/de/impls.rs#L2168-L2314)
  and [writer](https://github.com/serde-rs/serde/blob/5fa711d75d91173aafc6019e03cf8af6ac9ba7b2/serde/src/ser/impls.rs#L730-L747)
  references have the same 1,023-byte MIT grant. Preserve both origins
  and the separate instant and time acknowledgements.

**Permission.** Select MIT for mio. The [author expressly permitted](https://github.com/tokio-rs/mio/pull/1602#issuecomment-1218441031)
including the poll implementation in Mio on 17 August 2022. Preserve
Kestrer's credit in `src/sys/unix/selector/poll.rs`. The Rust references
concern backlog settings in [TCP](https://github.com/rust-lang/rust/blob/0028f344ce9f64766259577c998a1959ca1f6a0b/library/std/src/sys/net/connection/socket/mod.rs#L559)
and [Unix listeners](https://github.com/rust-lang/rust/blob/0028f344ce9f64766259577c998a1959ca1f6a0b/library/std/src/os/unix/net/listener.rs#L75-L106).
Keep the newer Rust MIT text with those references.

### Fifth review of 13 archives

**Bindings.** Select the MIT option expressly offered in the original
and normalized manifests of all three Microsoft packages. The upstream
comparison used the commits from `.cargo_vcs_info.json` for
[windows 0.62.2 and windows-sys 0.61.2](https://github.com/microsoft/windows-rs/tree/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs)
and [windows-sys 0.52.0](https://github.com/microsoft/windows-rs/tree/3a605cba064b26f2a198ac58085f8c8836f47c38/crates/libs/sys).
Compare `Cargo.toml.orig` to each upstream manifest. Exclude Cargo's
normalized manifest, lock and VCS metadata from the file comparison.
All 1,191 remaining files matched byte for byte, including 1,177 Rust
sources. The indexed copyright references include API names such as
`DMUS_COPYRIGHT` and string constants.

Retain Microsoft's exact 1,141-byte `license-mit` at SHA-256
`c2cfccb812fe482101a8f04597dfc5a9991a6b2748266c47ac91b6a5aae15383`.
The crate and both repository roots carry the same permission, inclusion
and warranty clauses. The last period is absent. This decision relies on
Microsoft's explicit designation. It makes no claim of an exact
[SPDX text match](https://github.com/spdx/spdx-spec/blob/v2.3/chapters/license-matching-guidelines-and-templates.md#B.6).
Keep the alternate `license-apache-2.0` at SHA-256
`c16f8dcf1a368b83be78d826ea23de4079fe1b4469a0ab9ee20563f37ff3d44b`.
The replay pins both originals. SDK and runtime rights remain separate.

**Conduct.** Select MIT for rustc-hash with the 2015 Rust credit.
Its policy matches the [Rust conduct document](https://github.com/rust-lang/rust/blob/1.35.0/CODE_OF_CONDUCT.md)
after folding whitespace and allowing for the policy URL change.
Retain the supplied adaptation notes and both sources. Isaac Z.
Schlueter's [policy](https://blog.izs.me/2012/08/policy-on-trolling/)
links to [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
[Contributor Covenant 1.3.0](https://github.com/ethicalsource/contributor_covenant/blob/317c909e3aad244607f1f1ebf0c4907cbdba3c01/content/version/1/3/0/code-of-conduct.md)
has the [CC BY 4.0 grant](https://github.com/ethicalsource/contributor_covenant/blob/317c909e3aad244607f1f1ebf0c4907cbdba3c01/LICENSE.md)
from the fourth review. Preserve both attributions and license links,
identify changes and avoid additional restrictions on those portions.

**Queue.** Select MIT for futures-channel. Keep the two Futures credits
and the older Rust MIT grant for the [queue adaptation](https://github.com/rust-lang/rust/blob/1.35.0/src/libstd/sync/mpsc/mpsc_queue.rs),
including its `PopResult` documentation. The full header in
`src/mpsc/queue.rs` credits Dmitry Vyukov, 2010–2011. Both conditions,
the disclaimer and the final views paragraph match the
[BSD-2-Clause-Views template](https://github.com/spdx/license-list-data/blob/v3.27.0/json/details/BSD-2-Clause-Views.json).
Keep that complete notice with source and in binary documentation.

**Adaptations.** Choose MIT for these eight packages and their indicated
adaptations. Retain the [Rust credits and versions of the grant](#pinned-donor-comparisons)
and the separate credits below. The comparisons identify matching code
and terms. They do not establish when an adaptation was made.

- In bytes the reference counting and comments in `src/bytes.rs` and
  `src/bytes_mut.rs` match [Arc](https://github.com/rust-lang/rust/blob/1.68.1/library/alloc/src/sync.rs).
  The slice handling in `src/buf/buf_mut.rs` matches
  [Write for mutable slices](https://github.com/rust-lang/rust/blob/1.68.1/library/std/src/io/impls.rs).
- In crossbeam-utils keep the cited [OnceLock](https://github.com/rust-lang/rust/blob/8e9c93df464b7ada3fc7a1c8ccddd9dcb24ee0a0/library/std/src/sync/once_lock.rs)
  source and the `transmute_copy` size check in the same revision's
  `library/core/src/mem/mod.rs`. The Go, Linux and Folly references
  explain platform cache widths.
- In futures-util preserve both Futures credits. The asynchronous
  readers and writers adapt [buffered I/O](https://github.com/rust-lang/rust/blob/1.35.0/src/libstd/io/buffered.rs)
  and the 8 KiB constant in `src/libstd/sys_common/io.rs`.
  The lock helper matches [invalid_mut](https://github.com/rust-lang/rust/blob/1.68.1/library/core/src/ptr/mod.rs#L593).
- In hyper, `src/upgrade.rs` adapts the type check and boxed pointer
  conversion from [Error::downcast](https://github.com/rust-lang/rust/blob/1.35.0/src/libstd/error.rs).
- In indexmap retain the newer Rust text for the disjoint borrow error
  and [slice comparison](https://github.com/rust-lang/rust/tree/1.88.0/library/core/src/slice),
  the older text for [search and partition tests](https://github.com/rust-lang/rust/blob/1.68.1/library/core/tests/slice.rs)
  and the 1,023-byte MIT text for [Serde's allocation bound](https://github.com/serde-rs/serde/blob/v1.0.228/serde_core/src/private/size_hint.rs).
- In smallvec retain the Rust PR 36355 reference and the older grant for
  `SetLenOnDrop`, `Vec` and [RawVec](https://github.com/rust-lang/rust/tree/1.44.0/src/liballoc).
- In tracing-core the modified `Lazy` in `src/lazy.rs` matches the
  implementation and safety comments in once_cell 1.21.4. Keep that
  MIT grant and Mathijs van de Nes's 2014 MIT text in `src/spin/LICENSE`
  for the conditional implementation. The full once_cell archive has
  other open ranges.
- In typenum the two power adaptations in `src/type_operators.rs`
  match [num's loop and accumulator](https://github.com/rust-num/num/blob/num-0.1.31/src/lib.rs#L147-L164).
  Retain [the Rust Project Developers' 2014 MIT text](https://github.com/rust-num/num/blob/num-0.1.31/LICENSE-MIT)
  at SHA-256 `6485b8ed310d3f0340bf1ad1f47645069ce4069dcc6bb46c7d5c6faf41de1fdb`.

### Sixth review of ten archives

The package comparison checks the original notice inventory. Keep
the following additional texts for the source copies and any relevant
binary distributions. A matching donor identifies terms for the
adaptation. Unless the source names a revision, the match does not
date the original copy.

- **Encoding** covers encoding_rs. Both manifests offer
  `(Apache-2.0 OR MIT) AND BSD-3-Clause`. Select MIT for Mozilla's code.
  The [publisher's COPYRIGHT](https://github.com/hsivonen/encoding_rs/blob/8e8556af3cf976392b993a9dbe07456a5ef58469/COPYRIGHT)
  and [WHATWG grant](https://github.com/hsivonen/encoding_rs/blob/8e8556af3cf976392b993a9dbe07456a5ef58469/LICENSE-WHATWG)
  match the crate. The data and label headers in `src/data.rs` and
  `src/lib.rs` reproduce the complete BSD text, including Apple, Google,
  Mozilla and Microsoft. Keep the text, disclaimer and non-endorsement
  condition with the [Encoding Standard](https://encoding.spec.whatwg.org/)
  tables. Fifteen files separately mark test code with a CC0 dedication.
- **Cursor** covers cursor-icon. Kirill Chibisov's MIT alternative
  applies alongside the [2018 CSS cursor specification](https://www.w3.org/TR/2018/REC-css-ui-3-20180621/#cursor).
  It expressly links the [2015 W3C terms](https://www.w3.org/copyright/software-license-2015/).
  The full permission and disclaimers from “By obtaining” match
  [W3C-20150513](https://spdx.org/licenses/W3C-20150513.html) after
  normalizing bullets, copyright symbols and whitespace. The excerpt
  omits the introductory sentence before “License”. Include the entire
  original license in a user-viewable location as well as both dated
  credits, the short notice, source URI and description of changes.
  The replay requires all three original attribution ranges.
- **Plural** covers untrusted. Both manifests declare ISC. The
  [template](https://github.com/spdx/license-list-data/blob/v3.27.0/json/details/ISC.json)
  varies the author but specifies “DISCLAIMS”. The original uses
  “THE AUTHORS DISCLAIM”. The grant still allows copying, modification
  and redistribution with both notices. Record the [exact grant](cargo-notice-review-982ec3a9.md#two-additional-multi-range-checks)
  as a local `LicenseRef-untrusted-0.9.0` for the source review. Any
  SPDX document adopting it must include the verbatim `LICENSE.txt`
  as extracted licensing information. Its SHA-256 is
  `7abd9b6960dcf7d4d0a48606a5b71bfe37d472db68d70637f3a58a56785f1621`.
  Keep Brian Smith's years from
  all six headers. `src/no_panic.rs` has no separate copyright header.
- **Port** covers zmij. Both the [C++ header](https://github.com/vitaut/zmij/blob/b32688a1849d1b8f092c1740c61a6b05ea4679ae/zmij.h)
  and [implementation](https://github.com/vitaut/zmij/blob/b32688a1849d1b8f092c1740c61a6b05ea4679ae/zmij.cc)
  at the explicit README revision offer MIT or Boost. Select MIT
  alongside the Rust MIT grant. The [Victor Zverovich text](../../rust/audit/notices/zmij-1.0.23-vitaut-MIT)
  matches the original and the notices on all four targets.
- **Odds** covers fixedbitset. The `IndexRange` trait documentation
  and four implementations match `src/range.rs` in
  [odds 0.2.26](https://static.crates.io/crates/odds/odds-0.2.26.crate)
  apart from formatting. The import switched to `core`. Retain the
  2016 Odds Project Developers MIT text at SHA-256
  `165202b242cf2fa43d4d2498cbfe329dd99e98ae0ec82227b5b2701f2d6c219e`.
- **Signal** covers async-signal. Its `Signal` variants and aliases
  match [rustix 0.36.0](https://static.crates.io/crates/rustix/rustix-0.36.0.crate)
  in `src/backend/linux_raw/process/types.rs` after removing the
  namespace, three variants and adjusting platform attributes. Preserve
  rustix's COPYRIGHT and MIT alternative and the [signal-hook credit](https://github.com/vorner/signal-hook/blob/3473f4520a710f05d352275731100807196de519/LICENSE-MIT)
  for the eight-signal example with its default-handler comment.
- **Rng** covers digest's test helper in `src/dev/rng.rs`. Its four
  state words and update sequence correspond to
  [rand_xorshift 0.4.0](https://static.crates.io/crates/rand_xorshift/rand_xorshift-0.4.0.crate).
  Keep the Rand and Rust developer credits in `COPYRIGHT`, `src/lib.rs`
  and `LICENSE-MIT`. Both 0.3.0 and 0.4.0 have the same MIT file.
- **Once** covers once_cell. The queue and ordering comments in
  `src/imp_std.rs` correspond to [Rust 1.31's Once](https://github.com/rust-lang/rust/blob/1.31.0/src/libstd/sync/once.rs).
  Preserve the 2014 Rust Project Developers header. The separate
  pointer helper comments match [sptr 0.3.2](https://static.crates.io/crates/sptr/sptr-0.3.2.crate)
  in `src/lib.rs`. Its original manifest offers MIT or Apache-2.0.
  Keep both citations and the MIT text. The lazy_static and lazy_cell
  references in `src/lib.rs` describe the API history.
- **Index** covers toml_edit. `src/index.rs` identifies the
  [serde_json indexing implementation](https://github.com/serde-rs/json/blob/v1.0.40/src/value/index.rs).
  Both use a sealed trait and delegate references and strings. The
  TOML implementations add item and table handling. Retain the citation
  and [MIT text](https://github.com/serde-rs/json/blob/v1.0.40/LICENSE-MIT).
- **Tokio** covers tokio-rustls. Both its README and
  [0.1.0 library header](https://static.crates.io/crates/tokio-rustls/tokio-rustls-0.1.0.crate)
  identify the fork. The early wrapper description and I/O delegation
  match [tokio-tls 0.1.0](https://static.crates.io/crates/tokio-tls/tokio-tls-0.1.0.crate).
  Keep the MIT texts crediting Tokio contributors and quininer kel in
  2016, alongside the crate's 2017 grant.

### Evidence still needed for 94 source decisions

Each crate name covers all its remaining versions in the frozen 271-key
inventory. Counts refer to versions. Each row gives the next check and
leaves any other conditions in the earlier source reviews in force.

| Keys | Next evidence | Crates |
| --- | --- | --- |
| 5 | Verify the complete reconstructed tree and corresponding notices against the exact patches or generated tables | `accesskit_unix`, `egui`, `epaint`, `hyper-util`, `unicode-bidi` |
| 6 | Trace each XML and generated binding, including cross-crate reuse, linked code and LGPL relink materials | `wayland-client`, `wayland-protocols`, `wayland-protocols-experimental`, `wayland-protocols-misc`, `wayland-protocols-plasma`, `wayland-protocols-wlr` |
| 9 | Trace each native routine, generator or ABI binding to the matching grant and link result, including conditional sources | `libsqlite3-sys`, `libm`, `ring`, `libc`, `rustix`, `linux-raw-sys`, `cc` |
| 3 | Identify the Rust or Cargo source revision and carry its original attribution through adaptations or copied tests | `allocator-api2`, `eframe`, `wgpu-types` |
| 23 | Verify the cited donor and retained terms for ports, forks, copied fragments or macro expansions | `arboard`, `calloop`, `chacha20`, `emath`, `fearless_simd`, `http-body-util`, `miniz_oxide`, `nom`, `os_pipe`, `parking_lot`, `rand`, `renderdoc-sys`, `rustls-platform-verifier`, `serde_json`, `sha2`, `simd-adler32`, `simdutf8`, `tower`, `tracing`, `winnow`, `wl-clipboard-rs`, `xkbcommon-dl`, `zbus-lockstep` |
| 16 | Map generated tables, protocol constants, fonts or documentation to the exact original data and reuse terms | `color`, `const-oid`, `harfrust`, `icu_collections`, `icu_normalizer`, `icu_properties`, `icu_provider`, `kurbo`, `quick-xml`, `read-fonts`, `skrifa`, `unicode-segmentation`, `unicode-width`, `x11rb`, `x11rb-protocol`, `xkeysym` |
| 7 | Review tests, examples, contributor policies or documentation and their donor notices independently of runtime inclusion | `codespan-reporting`, `encoding_rs_io`, `memchr`, `petgraph`, `rustls`, `serde-saphyr`, `zerocopy` |
| 2 | Compare the precise inherited or additional terms, including corresponding notice requirements and the selected license spelling | `granit-parser`, `rustls-webpki` |
| 10 | Check the exact asset, shader or algorithm donors and preserve their separate credits | `egui-wgpu`, `fastrand`, `image`, `moxcms`, `naga`, `peniko`, `png`, `pxfm`, `vello_common`, `vello_cpu` |
| 13 | Trace references in implementations, tests and platform adapters to donor revisions and notices | `getrandom`, `hashbrown`, `http`, `rusqlite`, `tokio`, `tower-http`, `wgpu`, `wgpu-hal`, `winit` |

Specific follow-ups from the original archives include these checks.

- **zbus-lockstep** names a fork in its README. In
  [zbus-xml-match's original macro](https://github.com/TTWNO/zbus-xml-match/blob/a9503a385078a533e74b6940fd8f2825b32b91c3/src/lib.rs)
  and the current `src/lib.rs`, the interface lookup and calls to
  `interfaces()`, `signals()` and `args()` overlap. The original
  [README](https://github.com/TTWNO/zbus-xml-match/blob/a9503a385078a533e74b6940fd8f2825b32b91c3/README.md)
  and manifest give no explicit grant. Resolve the contributor terms for
  the inherited files separately from the downstream MIT declaration.
- **icu_properties** carries byte-identical copies of both data inputs
  read by the [ICU4X generator](https://github.com/unicode-org/icu4x/blob/031d9e89f6a3fd26a14491e090729d46094328fd/tools/make/codegen/src/properties.rs#L108-L143).
  Preserve both 2026 data headers. The comments at `src/code_point_map.rs:382`
  and `src/code_point_set.rs:221` also credit descriptions from
  [UAX #44](https://www.unicode.org/reports/tr44/). The
  [Terms of Use](https://www.unicode.org/copyright.html) exclude Technical
  Reports from the definition of Data Files. Verify the applicable grant
  for the descriptions in this specific Unicode software distribution
  separately from the grant for the data.
- **granit-parser** requires the original Chen Yuheng, Ethiraric and
  Bourumir Wyngs notices. The two cited YAML test-suite revisions for
  [ZYU8](https://github.com/yaml/yaml-test-suite/blob/45db50aecf9b1520f8258938c88f396e96f30831/License)
  and [QLJ7](https://github.com/yaml/yaml-test-suite/blob/ccfa74e56afb53da960847ff6e6976c0a0825709/License)
  both carry Ingy döt Net’s MIT grant at SHA-256
  `c9562189164244554a69ab3f29d2d93ed9492c165723aaaa5fffc932cdbbfc85`.
  Verify the other test-suite inputs and the YAML specification examples
  in `tests/specexamples.rs.inc` before assigning the entire archive.
- **simd-adler32** explicitly credits a conversion of Chromium's zlib in
  `src/imp/neon.rs`. Trace the referenced moving branch to the donor
  routine.
- **rustls** references [a picoquic test and its output](https://github.com/private-octopus/picoquic/blob/be0d99e6d4f8759cb7920425351c06a1c6f4a958/picoquictest/multipath_test.c#L1537-L1606).
  The [file header](https://github.com/private-octopus/picoquic/blob/be0d99e6d4f8759cb7920425351c06a1c6f4a958/picoquictest/multipath_test.c#L1-L20)
  credits Christian Huitema and Private Octopus, Inc., 2020. Its
  permission and disclaimer differ from the repository's 2017 MIT
  text. Review those exact conditions for the adapted test and
  separately for its output.
- **arboard** matches the [Rust Windows buffer helper](https://github.com/rust-lang/rust/blob/f34ba774c78ea32b7c40598b8ad23e75cdac42a6/library/std/src/sys/pal/windows/mod.rs#L211)
  under the newer MIT text. Trace the earlier rust-clipboard fork and
  the Linux conversion reference separately.
- **codespan-reporting** adapts the [color accumulator](https://github.com/wycats/language-reporting/blob/b021c87e0d4916b5f32756151bf215c220eee52d/crates/render-tree/src/stylesheet/accumulator.rs)
  in `tests/support/color_buffer.rs`. The component manifest declares ISC,
  the root Apache-2.0. The donor tree lacks a separate license file.
  Verify the component's ISC notice and the original Base16 palette in
  `examples/readme_preview.rs`.
- **encoding_rs_io** credits a nearly verbatim [discussion comment](https://github.com/hsivonen/encoding_rs/issues/8#issuecomment-285057121)
  in the README and library. Verify reuse of Simon Sapin's prose.
  **zerocopy** quotes [issue 1296](https://github.com/google/zerocopy/issues/1296)
  in `tests/ui/diagnostic-not-implemented.rs`. The issue body supplies
  no explicit grant for that example.
- **memchr** adapts [Astral's policy](https://github.com/astral-sh/.github/blob/c5187e200db51bfe11d56e13053d29bd3793fdd8/AI_POLICY.md).
  That tree has no license file. Verify the policy separately from
  [Andrew Gallant's MIT grant](https://github.com/BurntSushi/aho-corasick/blob/3852632f10587db0ff72ef29e88d58bf305a0946/LICENSE-MIT).
- **petgraph** requires matching donor revisions for VF2 documentation
  and simple paths from [NetworkX](https://github.com/networkx/networkx/blob/networkx-3.4.2/LICENSE.txt)
  and PageRank tests from [Neo4j](https://github.com/neo4j-labs/graph/blob/master/LICENSE).
  Check the Medium flow tests and Stack Overflow SCC example separately.
- **serde-saphyr** has 31 files under `tests/serde_yaml/`. For
  `tests/nested_enums.rs` and `tests/read_multiple.rs` verify the
  assumed contributor grants from yaml/yaml-serde PRs 9 and 10. Trace
  the JEF9 input in `tests/block_scalar_eof.rs` to its original.

## Offline replay

Use Python 3.11 or newer from the repository root with the
[verified Cloud caches](codex-cloud.md#run-checks). The source run needs
both original archive caches and no candidate download. The tests need
only checked-in files.

```bash
set -eu
qa=tools/rust-qa/prototype/offline
python3 -IB "$qa/cargo_license_decisions_test.py"
out=$(mktemp -d artifacts/rust/codex-cloud/decisions-XXXXXXXX)
python3 -IB "$qa/cargo_license_decisions.py" > "$out/sources.json"
sha256sum "$out/sources.json"
```

All 16 regression tests passed. Two source replays returned identical
JSON with SHA-256 `3adbc68ac62e24bcc5f83c46ae7650e34fe780b2502f9423e7954f442d8f5a15`.
The 177 archives contain 6,652 files and 833 indexed ranges in 618 files.
The selected source expressions are 147 MIT, four Apache-2.0, two Zlib,
one BSD-3-Clause, seven MIT AND BSD-3-Clause, three MIT AND CC-BY-4.0,
one MIT AND CC0-1.0, two Unicode-3.0, three MIT AND Unicode-3.0, one
Unicode-3.0 AND MIT, one Apache-2.0 AND MIT, one MIT AND BSD-2-Clause-Views,
one MIT AND CC-BY-3.0 AND CC-BY-4.0, one MIT AND W3C-20150513, one
MIT AND BSD-3-Clause AND CC0-1.0 and one LicenseRef-untrusted-0.9.0.
The order distinguishes the primary choice when a test or benchmark
adds a Unicode or MIT grant. See the Data and Encoding groups for the
cumulative Cargo declarations.
The [historical archive table](cargo-notice-review-982ec3a9.md#source-decisions)
supplies the earlier 18. The check rejects unreviewed archive, lock,
tree, attribution and notice changes.

For the `07e3a7ef` package, first run the [four-target file review](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
against its own authenticated downloads. Use the same checkout and
`out` directory as above. Set `sheet` to that private JSON file and
`digest` to its independently recorded SHA-256. The [Cloud comparison](cargo-notice-review-07e3a7ef.md)
matched all four targets. Keep the [unpackaged credits](candidate-07e3a7ef-notices.md)
with the private inputs.

```bash
python3 -IB "$qa/cargo_license_decisions.py" --revision "$(git rev-parse 07e3a7ef)" \
  --worksheet "$sheet" --sha256 "$digest" > "$out/candidate.json"
```

Expect 172 matches for Linux x64 and 171 for Linux ARM64. Expect 125
for Windows x64 and 124 for Windows ARM64.
These counts come from the frozen normal and build dependency trees for
the worker and desktop, including the two experimental ARM64 builds.
The check requires the same 271 open keys and compares each selected
record to the original archive, unmodified compiler tree, notice files,
terms and source ranges. A changed target assignment, extra protocol
grant or changed open set requires review. Use the 94 baseline keys in
`candidate.remainingSources` as input to the [combined review](cargo-notice-review-07e3a7ef.md#review-of-the-last-17-keys).
Keep installer and runtime decisions separate.

## Additional source decisions

Each SHA-256 identifies the original `.crate` from the registry in
[Cargo.lock](../../rust/Cargo.lock) or the [desktop lock](../../rust/desktop/Cargo.lock).
The grant path is relative to that archive's crate directory unless it
starts with `rust/audit/`, which indicates a repository supplement.

| Cargo key | Group | Selected SPDX | Original grant | Archive SHA-256 |
| --- | --- | --- | --- | --- |
| `accesskit v0.25.2` | Family | MIT AND BSD-3-Clause | `rust/audit/notices/accesskit-MIT` | `4e883d1d28c5fd5568c79ed2d2bd48d9f2fd3945c8974ed0f53690ceddb051be` |
| `accesskit_atspi_common v0.21.1` | Family | MIT AND BSD-3-Clause | `rust/audit/notices/accesskit-MIT` | `24f5baf62e34a4a6c30e3d697e4782f821a7337049c44c3b40576a27dfbb580d` |
| `accesskit_consumer v0.39.2` | Family | MIT AND BSD-3-Clause | `rust/audit/notices/accesskit-MIT` | `f3da8f27636015191b2264ee1df681503170a632cafd832fdc1edfdd4e3a2fd3` |
| `accesskit_windows v0.35.2` | Family | MIT AND BSD-3-Clause | `rust/audit/notices/accesskit-MIT` | `498668b90da9995302a0055aaecad4756932333da2ddef6baee1c00844c430fc` |
| `ahash v0.8.12` | Declarations | MIT | `LICENSE-MIT` | `5a15f179cd60c4584b8a8c596927aadc462e27f2ca70c04e0071964a73ba7a75` |
| `annotate-snippets v0.12.18` | Pinned | MIT | `LICENSE-MIT` | `0258346f92c78dbc5b336b9a5b27c64447aa10643bc64e651db2edb145361564` |
| `anstyle v1.0.14` | README | MIT | `LICENSE-MIT` | `940b3a0ca603d1eade50a4846a2afffd5ef57a9feac2c0e2ec2e14f9ead76000` |
| `arraydeque v0.5.1` | Library | MIT | `LICENSE` | `7d902e3d592a523def97af8f317b08ce16b7ab854c1985a0c671e6f15cebc236` |
| `arrayvec v0.7.8` | Declarations | MIT | `LICENSE-MIT` | `d3fb67a6e08acf24fdeccbac2cb6ac4305825bd1f117462e0e6f2f193345ad56` |
| `async-broadcast v0.7.2` | Covenant | MIT AND CC-BY-4.0 | `LICENSE-MIT` | `435a87a52755b8f27fcf321ac4f04b2802e337c8c4872923137471ec39c37532` |
| `async-channel v2.5.0` | README | MIT | `LICENSE-MIT` | `924ed96dd52d1b75e9c1a3e6275715fd320f5f9439fb5a4a11fa51f4221158d2` |
| `async-executor v1.14.1` | README | MIT | `LICENSE-MIT` | `f426a31126c735126297bc5ea7a521263c9faff4f63ca415267ee625651c4f37` |
| `async-io v2.6.0` | Direct | MIT | `LICENSE-MIT` | `456b8a8feb6f42d237746d4b3e9a178494627745c3c56c6ea55d92ba50d026fc` |
| `async-lock v3.5.0` | README | MIT | `LICENSE-MIT` | `0876700b0d007ad25d5508865a4259c3af9af6d296bf663a0d586d0bc3369f6f` |
| `async-process v2.5.0` | Library | MIT | `LICENSE-MIT` | `fc50921ec0055cdd8a16de48773bfeec5c972598674347252c0399676be7da75` |
| `async-recursion v1.2.0` | Headers | MIT | `LICENSE-MIT` | `4f8abc12baad266b1c8cec146854c195b5864b4221d4b2ca7296a7ae82d9e451` |
| `async-signal v0.2.14` | Signal | MIT | `LICENSE-MIT` | `52b5aaafa020cf5053a01f2a60e8ff5dccf550f0f77ec54a4e47285ac2bab485` |
| `async-task v4.7.1` | Library | MIT | `LICENSE-MIT` | `8b75356056920673b02621b35afd0f7dda9306d03c79a30f5c56c44cf256e3de` |
| `async-trait v0.1.92` | README | MIT | `LICENSE-MIT` | `82f6aeea286b8eb4dd3431a1be1b59d290ace00f5bfd8e2a159bc2a05e2c1667` |
| `atomic-waker v1.1.2` | Futures | MIT | `LICENSE-MIT` | `1505bd5d3d116872e7271a6d4e16d81d0c8570876c8de68093a09ac269d8aac0` |
| `atspi v0.29.0` | README | MIT | `LICENSE-MIT.txt` | `c77886257be21c9cd89a4ae7e64860c6f0eefca799bb79127913052bd0eefb3d` |
| `autocfg v1.5.1` | Probes | MIT | `LICENSE-MIT` | `f2032f911046de80f0a198e0901378627c33f59ea0ac00e363d481118bd70a53` |
| `bit-set v0.10.0` | Headers | MIT | `LICENSE-MIT` | `09ec2f926cc3060f09db9ebc5b52823d85268d24bb917e472c0c4bea35780a7d` |
| `bit-vec v0.9.1` | Headers | MIT | `LICENSE-MIT` | `b71798fca2c1fe1086445a7258a4bc81e6e49dcd24c8d0dd9a1e57395b603f51` |
| `bitflags v2.13.2` | Covenant | MIT AND CC-BY-4.0 | `LICENSE-MIT` | `3ded4057c258ba199e2d26386d3af3780957ecaee6c4ef4041c6b4b8b97c0b06` |
| `block-buffer v0.12.1` | README | MIT | `LICENSE-MIT` | `d2f6c7dbe95a6ed67ad9f18e57daf93a2f034c524b99fd2b76d18fdfeb6660aa` |
| `blocking v1.7.0` | README | MIT | `LICENSE-MIT` | `a70e4329df6cb94385eed412ec92375c3cdd8a6e502493d1229b6414e4036dfa` |
| `bytemuck v1.25.2` | Template | MIT | `LICENSE-MIT` | `95832e849adfb21180ccb6826a99da14e5d266ae5c2e668e1602cf234f153797` |
| `bytes v1.12.2` | Adaptations | MIT | `LICENSE` | `776dfebd015e2d8732c684a2c71003674ccb49457b539b9e82151ba38e96dd7c` |
| `cfg-if v1.0.5` | README | MIT | `LICENSE-MIT` | `4e7648175b45a9a48536d676f68d918270699102aa8dab5496df06904c914600` |
| `cfg_aliases v0.2.2` | Tectonic | MIT | `LICENSE` | `f079e83a288787bcd14a6aea84cee5c87a67c5a3e660c30f557a3d24761b3527` |
| `concurrent-queue v2.5.0` | README | MIT | `LICENSE-MIT` | `4ca0197aee26d1ae37445ee532fefce43251d24cc7c166799f4d46817f1d3973` |
| `core_detect v1.0.0` | Direct | MIT | `LICENSE-MIT` | `7f8f80099a98041a3d1622845c271458a2d73e688351bf3cb999266764b81d48` |
| `cpufeatures v0.3.1` | README | MIT | `LICENSE-MIT` | `5ca28b0ae3115b884660db4118d803791fd6756b6e88f39c0f3f7859060d7566` |
| `crc32fast v1.5.5` | Probes | MIT | `LICENSE-MIT` | `2b929dd2a135771f40afabd1073f85eed59c800b7c61901e5c254270497dad64` |
| `crossbeam-utils v0.8.23` | Adaptations | MIT | `LICENSE-MIT` | `a31eee39dddec8330830986fcd7625edb5a24ec90ea038215273bbc3adb08ac6` |
| `crypto-common v0.2.2` | README | MIT | `LICENSE-MIT` | `ce6e4c961d6cd6c9a86db418387425e8bdeaf05b3c8bc1411e6dca4c252f1453` |
| `cursor-icon v1.2.0` | Cursor | MIT AND W3C-20150513 | `LICENSE-MIT` | `f27ae1dd37df86211c42e150270f82743308803d90a6f6e6651cd730d5e1732f` |
| `digest v0.11.3` | Rng | MIT | `LICENSE-MIT` | `f1dd6dbb5841937940781866fa1281a1ff7bd3bf827091440879f9994983d5c2` |
| `displaydoc v0.2.7` | Context | MIT | `LICENSE-MIT` | `c6232dd377dcc64799954cbd3a9bb882e9cdc1308ccd87b1c098f1fb2eaf82a8` |
| `document-features v0.2.12` | Headers | MIT | `LICENSE-MIT` | `d4b8a88685455ed29a21542a33abd9cb6510b6b129abadabdcef0f4c55bc8f61` |
| `downcast-rs v1.2.1` | README | MIT | `LICENSE-MIT` | `75b325c5dbd37f80359721ad39aca5a29fb04c89279657cffdda8736d0c0b9d2` |
| `dpi v0.1.2` | Split | Apache-2.0 AND MIT | `LICENSE` | `d8b14ccef22fc6f5a8f4d7d768562a182c04ce9a3b3157b91390b52ddfdf1a76` |
| `either v1.19.0` | README | MIT | `LICENSE-MIT` | `0e9c71c2167ca323c882b99918929403426e2373ea17242ff5653e0d5e1058be` |
| `encoding_rs v0.8.44` | Encoding | MIT AND BSD-3-Clause AND CC0-1.0 | `LICENSE-MIT` | `89253175e704ab869b04f9db224d38630e0211a53841a79181deae0889e169f5` |
| `equivalent v1.0.3` | README | MIT | `LICENSE-MIT` | `00d174d5400e5e8fd687ad1049e2f578285fa914201b1af7e8b112a4546bd826` |
| `errno v0.3.15` | Rust | MIT | `LICENSE-MIT` | `e35d6e78f4cebb90e51d543db8fe41528851d6deeef6ef21ebd4bfdc1e784776` |
| `euclid v0.22.14` | Credits | MIT | `LICENSE-MIT` | `f1a05365e3b1c6d1650318537c7460c6923f1abdd272ad6842baa2b509957a06` |
| `event-listener v5.4.2` | Context | MIT | `LICENSE-MIT` | `5a23add41df1562121a9393cb065eab5146a1242410f23a644851e90cfd669d2` |
| `event-listener-strategy v0.5.4` | Headers | MIT | `LICENSE-MIT` | `8be9f3dfaaffdae2972880079a491a1a8bb7cbed0b8dd7a347f668b4150a3b93` |
| `fallible-streaming-iterator v0.1.9` | README | MIT | `LICENSE-MIT` | `7360491ce676a36bf9bb3c56c1aa791658183a54d2744120f27285738d90465a` |
| `fdeflate v0.3.7` | Context | MIT | `LICENSE-MIT` | `1e6853b52649d4ac5c0bd02320cddc5ba956bdb407c4b75a2c6b75bf51500f8c` |
| `find-msvc-tools v0.1.15` | Probes | MIT | `LICENSE-MIT` | `1c66915cc5391097de7a2b0b972e8505aa33c0df401fd3a6811dbdb32881ba48` |
| `fixedbitset v0.5.9` | Odds | MIT | `LICENSE-MIT` | `5905ec755cc8386d7928353e4d356d2be3e89e81e5ca01fe630a1ca4d08dc175` |
| `flate2 v1.1.11` | Headers | MIT | `LICENSE-MIT` | `626d4928326b646e70f65ed36fc7cf9f206bdb68a0019ee7c6b4709da4e084c4` |
| `font-types v0.12.7` | Direct | MIT | `LICENSE-MIT` | `835ae9d781464a79026cde387f9cbc650c9a4909d7cf7e658b127e3c35d2f35d` |
| `form_urlencoded v1.2.2` | Headers | MIT | `LICENSE-MIT` | `cb4cb245038516f5f85277875cdaa4f7d2c9a0fa0468de06ed190163b1581fcf` |
| `futures-channel v0.3.34` | Queue | MIT AND BSD-2-Clause-Views | `LICENSE-MIT` | `b1f9e3d69d39e4862ffed03ed071a76f9a13ba1d9109d355b0f0aa6b15e393c4` |
| `futures-core v0.3.34` | README | MIT | `LICENSE-MIT` | `92d699e522242e69e3003b94ecc1f960f3a5e015aa7c5d7486e65ad01dd94f5e` |
| `futures-io v0.3.34` | README | MIT | `LICENSE-MIT` | `53c0fa8157de1303bfffdaa1cc2a673bfffb60102f76b0ef4441659124373fed` |
| `futures-lite v2.6.1` | Futures | MIT | `LICENSE-MIT` | `f78e10609fe0e0b3f4157ffab1876319b5b0db102a2c60dc4626306dc46b44ad` |
| `futures-sink v0.3.34` | README | MIT | `LICENSE-MIT` | `1944426bf7d03f1d14f708785e4b33efd750b36d48a157b836b3efc15ede8e1d` |
| `futures-task v0.3.34` | README | MIT | `LICENSE-MIT` | `cd417de3d1d015fc3bfd2b1ea46dfc7bab72ef86f1cc7cc9c78e728b34a6d1fd` |
| `futures-util v0.3.34` | Adaptations | MIT | `LICENSE-MIT` | `0d50a92467f8ba5dd6e3ee5d4bd04d73ab2e4e1c44474a0674821dfce14b79bc` |
| `gpu-allocator v0.28.0` | README | MIT | `LICENSE-MIT` | `51255ea7cfaadb6c5f1528d43e92a82acb2b96c43365989a28b2d44ee38f8795` |
| `guillotiere v0.7.0` | README | MIT | `LICENSE-MIT` | `6b17e70c989c36bad147b27a58d148c0741c51448aa5653436547323e524d0ab` |
| `half v2.7.1` | Library | MIT | `LICENSE-MIT` | `6ea2d84b969582b4b1864a92dc5d27cd2b77b622a8d79306834f1be5ba20d84b` |
| `hex v0.4.3` | Headers | MIT | `LICENSE-MIT` | `7f24254aa9a54b5c858eaee2f5bccdb46aaf0e486a595ed5fd8f86ba55232a70` |
| `httparse v1.10.1` | Context | MIT | `LICENSE-MIT` | `6dbf3de79e51f3d586ab4cb9d5c3e2c14aa28ed23d180cf89b4df0454a69cc87` |
| `hybrid-array v0.4.15` | Probes | MIT | `LICENSE-MIT` | `27f864f10dfb56725ce5ce5472bc52252c8f93a4ab86327122cebf62c5f59a17` |
| `hyper v1.12.0` | Adaptations | MIT | `LICENSE` | `2c3e324da4c95177d6291d4c8730197c0d1822f8a9766814a4a44fa5ab797c9c` |
| `hyper-rustls v0.27.10` | Pinned | MIT | `LICENSE-MIT` | `dfa8e654703247911e29c23fbeaa261834bd9bb74efba2f9acddc37bfb127f53` |
| `icu_locale_core v2.4.0` | Unicode | Unicode-3.0 | `LICENSE` | `25d29b57c17c6528d0dc4c2141cfa2d08200465acb537a3909c8b9b8a4a984c0` |
| `idna v1.1.0` | IDNA | MIT AND Unicode-3.0 | `LICENSE-MIT` | `3b0875f23caa03898994f6ddc501886a45c7d3d62d04d2d90788d47be1b1e4de` |
| `idna_adapter v1.2.2` | Headers | MIT | `LICENSE-MIT` | `cb68373c0d6620ef8105e855e7745e18b0d00d3bdb07fb532e434244cdb9a714` |
| `indexmap v2.14.2` | Adaptations | MIT | `LICENSE-MIT` | `cc4e190f5d26ca7051642629da2c52fc03bde85a03197c99408dcd291734c855` |
| `ipnet v2.12.2` | Library | MIT | `LICENSE-MIT` | `791930b43c0d5973160d90a8f3894509f2b273430f5c5c73b668636d0287c5c0` |
| `itertools v0.15.0` | Direct | MIT | `LICENSE-MIT` | `8b4baf93f58d4425749ca49a51c50ebab072c5df6994d08fed93541c331481dc` |
| `itoa v1.0.19` | Pinned | MIT | `LICENSE-MIT` | `3bd1574e617a9a6c1f8f8181bd7e841e1f20e4277607ef28945765188d6284d4` |
| `linebender_resource_handle v0.1.1` | Credits | MIT | `LICENSE-MIT` | `d4a5ff6bcca6c4867b1c4fd4ef63e4db7436ef363e0ad7531d1558856bae64f4` |
| `litrs v1.0.1` | README | MIT | `LICENSE-MIT` | `4744e383959f0db86ede514b809b1c53251889093803c05267acc7d4e7030d70` |
| `lock_api v0.4.14` | Direct | MIT | `LICENSE-MIT` | `224399e74b87b5f3557511d98dff8b14089b3dadafcab6bb93eab67d3aace965` |
| `log v0.4.35` | Declarations | MIT | `LICENSE-MIT` | `5d15f86d12da44cd8d4ec3c73984537eb7f4cadcb9776a575a0a8a05ca11005c` |
| `md-5 v0.11.0` | README | MIT | `LICENSE-MIT` | `69b6441f590336821bb897fb28fc622898ccceb1d6cea3fde5ea86b090c4de98` |
| `memmap2 v0.9.12` | Pinned | MIT | `LICENSE-MIT` | `6b0ca1155a9ecc25aa12e8313a119f32edf0255fea2f44839c4ac0a12b2ac157` |
| `mio v1.2.5` | Permission | MIT | `LICENSE` | `20521a903f02b0a573cd6840e9d0a5a0cc043d361fe924092cd70f8556cc9c4a` |
| `multiversion_no_op v1.0.0` | Credits | MIT | `LICENSE-MIT` | `743fb55ba31b18fb1ecef6bdc9aa2743314978ac084044301a7eee33fb99a20d` |
| `nohash-hasher v0.2.0` | Headers | MIT | `LICENSE-MIT` | `2bf50223579dc7cdcfb3bfcacf7069ff68243f8c363f62ffa99cf000a6b9c451` |
| `num-traits v0.2.19` | Declarations | MIT | `LICENSE-MIT` | `071dfc062690e90b734c0b2273ce72ad0ffa95f0c74596bc250dcfd960262841` |
| `once_cell v1.21.4` | Once | MIT | `LICENSE-MIT` | `9f7c3e4beb33f85d45ae3e3a1792185706c8e16d043238c593331cc7cd313b50` |
| `openssl-probe v0.2.2` | README | MIT | `LICENSE-MIT` | `7e036b411754132fd6b74e94b74e9a13c5cf606fa93d1885c35860d3060820b1` |
| `parking v2.2.1` | Credits | MIT | `LICENSE-MIT` | `f38d5652c16fde515bb1ecef450ab0f6a219d619a7274976324d5e377f7dceba` |
| `parking_lot_core v0.9.12` | Headers | MIT | `LICENSE-MIT` | `2621685985a2ebf1c516881c026032ac7deafcda1a2c9b7850dc81e3dfcb64c1` |
| `percent-encoding v2.3.2` | Headers | MIT | `LICENSE-MIT` | `9b4f627cb1b25917193a259e49bdad08f671f8d9708acfd5fe0a8c1455d87220` |
| `pin-project-lite v0.2.18` | Headers | MIT | `LICENSE-MIT` | `c938015719552d665fd0553b90d96cd7ff58e83e4c061ca99e6bb78865a72752` |
| `piper v0.2.5` | README | MIT | `LICENSE-MIT` | `c835479a4443ded371d6c535cbfd8d31ad92c5d23ae9770a61bc155e4992a3c1` |
| `pkg-config v0.3.34` | Probes | MIT | `LICENSE-MIT` | `f6b464fbc74e149a392436b17d523f769e057cb6877f6a5c4618bc6f11800548` |
| `polling v3.11.0` | Pinned | MIT | `LICENSE-MIT` | `5d0e4f59085d47d8241c88ead0f274e8a0cb551f3625263c05eb8dd897c34218` |
| `polycool v0.4.0` | Headers | MIT | `LICENSE-MIT` | `50596ddc09eb5ad5f75cacd40209568e66df71baf86e1499a0e99c4cff12a5a6` |
| `presser v0.3.1` | Covenant | MIT AND CC-BY-4.0 | `LICENSE-MIT` | `e8cf8e6a8aa66ce33f63993ffc4ea4271eb5b0530a9002db8455ea6050c77bfa` |
| `proc-macro-crate v3.5.0` | Headers | MIT | `LICENSE-MIT` | `e67ba7e9b2b56446f1d419b1d807906278ffa1a658a8a5d8a39dcb1f5a78614f` |
| `proc-macro2 v1.0.107` | Pinned | MIT | `LICENSE-MIT` | `985e7ec9bb745e6ce6535b544d84d6cd6f7ad8bd711c398938ae983b91a766d9` |
| `profiling v1.0.18` | Catalog | MIT | `rust/audit/notices/profiling-MIT` | `3d595e54a326bc53c1c197b32d295e14b169e3cfeaa8dc82b529f947fba6bcf5` |
| `quote v1.0.47` | Declarations | MIT | `LICENSE-MIT` | `1fbf4db142a473a8d80c26bbf18454ed458bf8d26c8219c331daecfdbd079001` |
| `rand_core v0.10.1` | Context | MIT | `LICENSE-MIT` | `63b8176103e19a2643978565ca18b50549f6101881c443590420e4dc998a3c69` |
| `range-alloc v0.1.5` | README | MIT | `LICENSE.MIT` | `ca45419789ae5a7899559e9512e58ca889e41f04f1f2445e9f4b290ceccd1d08` |
| `reqwest v0.13.5` | README | MIT | `LICENSE-MIT` | `16a1cfa75cc186dd73d5818e510e042e40927bccc9c236b061cea97e1eb08029` |
| `rustc-hash v1.1.0` | Conduct | MIT AND CC-BY-3.0 AND CC-BY-4.0 | `LICENSE-MIT` | `08d43f7aa6b08d49f382cde6a7982047c3426db949b1424bc4b7ec9ae12c6ce2` |
| `rustls-native-certs v0.8.5` | README | MIT | `LICENSE-MIT` | `4a073f5dc7469f984c52ad2752b63b0807745133b6de880b7b64c1ac4c48aec4` |
| `rustls-pki-types v1.16.0` | Pinned | MIT | `LICENSE-MIT` | `102f35f7de7b06d8c61f1cff6592f5253e0dea431c74867aad5dfd70f44663fb` |
| `rustversion v1.0.23` | README | MIT | `LICENSE-MIT` | `cf54715a573b99ac80df0bc206da022bcd442c974952c7b9720069370852e21f` |
| `scoped-tls v1.0.1` | Headers | MIT | `LICENSE-MIT` | `e1cf6437eb19a8f4a6cc0f7dca544973b0b78843adbfeb3683d1a94a0024a294` |
| `self_cell v1.3.0` | Apache | Apache-2.0 | `LICENSE-APACHE` | `2ab42ca02749e120097e328d91d415325bdf43b1c72c4c8badf37375fe40a813` |
| `serde v1.0.229` | README | MIT | `LICENSE-MIT` | `4148590afebada386688f18773da617792bf2ef03ffc1e4cbd2b1d45b023e0ba` |
| `serde_derive v1.0.229` | README | MIT | `LICENSE-MIT` | `e7a5d71263a5a7d47b41f6b3f06ba276f10cc18b0931f1799f710578e2309348` |
| `serde_repr v0.1.21` | README | MIT | `LICENSE-MIT` | `8d3b1629de253c70a0508c3899572da79ca359fdab27c7920ff00406df418906` |
| `sha1 v0.11.0` | README | MIT | `LICENSE-MIT` | `aacc4cc499359472b4abe1bf11d0b12e688af9a805fa5e3016f9a386dc2d0214` |
| `shlex v2.0.1` | Headers | MIT | `LICENSE-MIT` | `f8fadd59c855ef2080decdef8ff161eb6661b86933c9d82e5ba29dc602a55aba` |
| `signal-hook-registry v1.4.8` | README | MIT | `LICENSE-MIT` | `c4db69cba1110affc0e9f7bcd48bbf87b3f4fc7c61fc9155afd4c469eb3d6c1b` |
| `siphasher v1.0.4` | Rust | MIT | `LICENSE-MIT` | `33f4fe9184a62d842c9ef383018f3306d8ba224fd9d836f56d7288308847c256` |
| `smallvec v1.16.6` | Adaptations | MIT | `LICENSE-MIT` | `3244542535d5de959d90ec55d1b5ff0fd2bb7b1310223907d5f11932847f7b59` |
| `smithay-client-toolkit v0.19.2` | Context | MIT | `LICENSE.txt` | `3457dea1f0eb631b4034d61d4d8c32074caa6cd1ab2d59f2327bd8461e2c0016` |
| `smithay-client-toolkit v0.20.0` | Context | MIT | `LICENSE.txt` | `0512da38f5e2b31201a93524adb8d3136276fa4fe4aafab4e1f727a82b534cc0` |
| `socket2 v0.6.5` | Probes | MIT | `LICENSE-MIT` | `c3d1e2c7f27f8d4cb10542a02c49005dbd6e93095799d6f3be745fae9f8fedd4` |
| `stable_deref_trait v1.2.1` | Headers | MIT | `LICENSE-MIT` | `6ce2be8dc25455e1f91df71bfa12ad37d7af1092ae736f3a6cd0e37bc7810596` |
| `static_assertions v1.1.0` | README | MIT | `LICENSE-MIT` | `a2eb9349b6444b326872e140eb1cf5e7c522154d69e7a0ffb0fb81c06b37543f` |
| `syn v2.0.119` | Pinned | MIT | `LICENSE-MIT` | `872831b642d1a07999a962a351ed35b955ea2cfc8f3862091e2a240a84f17297` |
| `syn v3.0.10` | Pinned | MIT | `LICENSE-MIT` | `4ae9ccbea3a7b0b09443036490c8f34a8b1b760fd345e5c0dae0aac718faea79` |
| `thiserror v1.0.69` | Examples | MIT AND BSD-3-Clause | `LICENSE-MIT` | `b6aaf5339b578ea85b50e080feb250a3e8ae8cfcdff9a461c9ec2904bc923f52` |
| `thiserror v2.0.21` | Examples | MIT AND BSD-3-Clause | `LICENSE-MIT` | `09e52cb86a36cede5cb101bf8908837b3e4c6e5e59fe7fd85c23fb56200d189e` |
| `tinystr v0.8.5` | Bench | Unicode-3.0 AND MIT | `LICENSE` | `abc840c238154d58f9e86b2792261edfde565a17696e1cda1a449de27979801a` |
| `tokio-rustls v0.26.6` | Tokio | MIT | `LICENSE-MIT` | `c9cc2678c2cdd569ef8215e2afd7954ada2ae20b4fdd2c5fe6139a3b02d105db` |
| `toml_datetime v1.1.3+spec-1.1.0` | README | MIT | `LICENSE-MIT` | `173f25c883cd2176a2d8212155638c0a60d484a9d84546d270866f40f56b6e49` |
| `toml_edit v0.25.19+spec-1.1.0` | Index | MIT | `LICENSE-MIT` | `dd43688c4858d7264ae1cf9a9f874a67c3feb74a883b1cd7bebd6a4ea8307218` |
| `toml_parser v1.1.5+spec-1.1.0` | README | MIT | `LICENSE-MIT` | `baa693a8032d7e1cada7d0041e96126df243179ff061456783ac7f12bda4744c` |
| `tracing-core v0.1.36` | Adaptations | MIT | `LICENSE` | `db97caf9d906fbde555dd62fa95ddba9eecfd14cb388e4f491a66d74cd5fb79a` |
| `tree_magic_mini v3.2.2` | Fork | MIT | `LICENSE` | `b8765b90061cba6c22b5831f675da109ae5561588290f9fa2317adab2714d5a6` |
| `typenum v1.20.1` | Adaptations | MIT | `LICENSE-MIT` | `b6f5e870be6c3b371b77fe0ee0bafb859fa4964b4404c27de1d380043c4dda20` |
| `unicode-ident v1.0.27` | Data | MIT AND Unicode-3.0 | `LICENSE-MIT` | `a2c754d6c33795a1c324727428e5a7dedb5b06195f9890bdbcba760d3e246563` |
| `unicode-properties v0.1.5` | Data | MIT AND Unicode-3.0 | `LICENSE-MIT` | `993ad287eb20e8ba755312801cfe1413e0f25d604075863acaddca10b04c1833` |
| `untrusted v0.9.0` | Plural | LicenseRef-untrusted-0.9.0 | `LICENSE.txt` | `8ecb6da28b8a351d773b68d5825ac39017e680750f980f3a1a85cd8dd28a47c1` |
| `url v2.5.8` | Examples | MIT AND BSD-3-Clause | `LICENSE-MIT` | `ff67a8a4397373c3ef660812acab3268222035010ab8680ec4215f38ba3d0eed` |
| `utf8_iter v1.1.0` | Pinned | MIT | `LICENSE-MIT` | `af3bd9d3e571c26fcce9d033b87ea5ab061b8d2ffe9b7a5675d810d68f03edf0` |
| `utf_types v1.0.0` | Tests | MIT AND CC0-1.0 | `LICENSE-MIT` | `3a3b425286980a367278453f3b6d28cdcb134b574e5a35824a6ff5eebad50bb6` |
| `uuid v1.29.3` | ThirdParty | MIT | `LICENSE-MIT` | `3c14b15dffa2f4bd712103e857140aa04a4f2ff6e955c77d7eb8e53ee02a3b64` |
| `vcpkg v0.2.15` | Fixture | MIT | `LICENSE-MIT` | `accd4ea62f7bb7a82fe23066fb0957d48ef677f6eeb8215f372f52e48bb32426` |
| `version_check v0.9.5` | README | MIT | `LICENSE-MIT` | `0b928f33d975fc6ad9f86c8f283853ad26bdd5b10b7f1542aa2fa15e2289105a` |
| `wayland-scanner v0.31.11` | Pinned | MIT | `LICENSE.txt` | `338e30461b3a2b67d70eb30a6d89f8e0c93a833e07d2ae89085cd070c4a00ac0` |
| `web-time v1.1.0` | Library | MIT | `LICENSE-MIT` | `5a6580f308b1fad9207618087a65c04e7a10bc77e02c8e84e9b00dd4b12fa0bb` |
| `wgpu-core v30.0.2` | Context | MIT | `LICENSE.MIT` | `ad661da2ee99f208c30090b585284b2ab5b8bf2358ddf2d2215592808ec62f1a` |
| `windows v0.62.2` | Bindings | MIT | `license-mit` | `527fadee13e0c05939a6a05d5bd6eec6cd2e3dbd648b9f8e447c6518133d8580` |
| `windows-sys v0.52.0` | Bindings | MIT | `license-mit` | `282be5f36a8ce781fad8c8ae18fa3f9beff57ec1b52cb3de0789201425d9a33d` |
| `windows-sys v0.61.2` | Bindings | MIT | `license-mit` | `ae137229bcbd6cdf0f7b80a31df61766145077ddf49416a728b02cb3921ff3fc` |
| `x11-dl v2.21.0` | Direct | MIT | `LICENSE-MIT` | `38735924fedd5314a6e548792904ed8c6de6636285cb9fec04d5b1db85c1516f` |
| `zbus v5.19.0` | Declarations | MIT | `LICENSE` | `5db4be7c075cb421e4b7ee645541604239bd243ba7c357511f4ff3a74b555907` |
| `zerocopy-derive v0.8.63` | Headers | MIT | `LICENSE-MIT` | `863ad3ac83293fb4d740aedbfdc9240dd8d1a50c1099acd76ce80ce7c7230c7f` |
| `zeroize v1.9.2` | Pinned | MIT | `LICENSE-MIT` | `85ccff8a4805aba1eaa4cd4afcd49f7557dd2cf5fd79ffc37f8959466effc5aa` |
| `zerovec v0.11.9` | Unicode | Unicode-3.0 | `LICENSE` | `f58a2799cfe9a1670c7ea8edbd52ef8edb93cb37a7f83bf31ba9e35d9dae6a40` |
| `zmij v1.0.23` | Port | MIT | `LICENSE-MIT` | `29666d0abbfad1e3dc4dcf6144730dd3a3ab225bbbdac83319345b1b44ccfc1b` |
