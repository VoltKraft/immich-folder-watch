# Follow-up on reused source, examples and tests

The [earlier ports review](cargo-ports-review.md) left six archives open.
The [reconstruction review](cargo-reconstructed-review.md) left nine.
This follow-up uses their original [worksheet](cargo-notice-review-07e3a7ef.md).
The selections cover separate components in each source archive.
Keep the original file headers, the archive grants and the
[additional notices](../../rust/audit/notices/ports-followup.md) together.
The source selections do not establish which components are in any
executable or clear an installer for distribution.

| Archive | Source selection | Primary grant | SHA-256 |
| --- | --- | --- | --- |
| `chacha20 v0.10.2` | MIT AND LicenseRef-CryptoPP-public-domain | `LICENSE-MIT` | `65c35e4b699c7e15ccbe7ee35c005e4fc0a278d22238a2857e6ce2dadeda1b06` |
| `codespan-reporting v0.13.1` | Apache-2.0 AND ISC AND MIT | `LICENSE` | `af491d569909a7e4dee0ad7db7f5341fef5c614d5b8ec8cf765732aba3cff681` |
| `parking_lot v0.12.5` | MIT AND BSL-1.0 AND BSD-2-Clause | `LICENSE-MIT` | `93857453250e3077bd71ff98b6a65ea6621a19bb0f559a85248955ac12c45a1a` |
| `rustls-platform-verifier v0.7.1` | MIT AND BSD-3-Clause | `LICENSE-MIT` | `1167586491e2b18b8bfbb293e8180ec17c201c4f076d7cb3070ca964e7598f98` |
| `rustls-webpki v0.103.17` | LicenseRef-webpki-plural AND Apache-2.0 AND BSD-3-Clause AND LicenseRef-IETF-TLP-4-excerpt | `LICENSE` | `e3a0760a887c14823fca5a1c970b01d47c328c696c0c64829d1df50e8f853fd5` |
| `serde_json v1.0.154` | MIT | `LICENSE-MIT` | `e7e9cc8b1b85264074fbcc02a88680c4096b1e47df8f739dceb03bf482f04bd6` |

## Evidence for these selections

The MIT permission and disclaimer paragraphs for the four MIT
primaries match the [reference](../../rust/audit/notices/accesskit-MIT)
after whitespace and case normalization. Retain the copyright lines
from each project. The upstream snapshots below identify relevant
material and grants. They need not be the exact original import date.

- **chacha20** identifies its adaptation in `src/backends/neon.rs:3`.
  [Crypto++ 8.9.0](https://github.com/weidai11/cryptopp/blob/CRYPTOPP_8_9_0/chacha_simd.cpp#L1-L7)
  expressly places that file in the public domain. The [distribution terms](https://github.com/weidai11/cryptopp/blob/CRYPTOPP_8_9_0/License.txt#L1-L7)
  distinguish the compilation. `LicenseRef-CryptoPP-public-domain`
  denotes that specific declaration, without assuming an additional
  fallback license in jurisdictions that limit dedications. The two
  references to [OpenSSL](https://github.com/openssl/openssl/blob/openssl-3.3.2/crypto/chacha/asm/chacha-armv8.pl)
  describe the batch size. The comments in the SSE2, AVX2 and AVX512
  files cite a discussion and date the earliest known use to
  [floodyberry](https://github.com/floodyberry/chacha-opt/blob/0ab65cb99f5016633b652edebaf3691ceb4ff753/README.md#license).
  These are references to design choices. No corresponding text or
  assembly listing from either cited source was identified in those
  comments or the Rust implementation. Preserve the citations.
- **codespan-reporting** distributes the full Apache-2.0 text.
  Its `tests/support/color_buffer.rs` shares 32 successive trimmed
  nonempty lines with the [accumulator](https://github.com/wycats/language-reporting/blob/b021c87e0d4916b5f32756151bf215c220eee52d/crates/render-tree/src/stylesheet/accumulator.rs).
  The file is unchanged since [Yehuda Katz's original commit](https://github.com/wycats/language-reporting/commit/86310f74e211f9dd09d0c062cdb2caea793b04fa).
  [render-tree 0.1.1](https://static.crates.io/crates/render-tree/render-tree-0.1.1.crate)
  has archive SHA-256 `68ed587df09cfb7ce1bc6fe8f77e24db219f222c049326ccbfb948ec67e31664`.
  Its accumulator matches after CRLF conversion. Both published Cargo
  manifests and the [component manifest](https://github.com/wycats/language-reporting/blob/b021c87e0d4916b5f32756151bf215c220eee52d/crates/render-tree/Cargo.toml)
  explicitly select ISC and name Katz alone. This is a separate
  publication of the exact source under ISC. Use the
  [SPDX ISC terms](https://github.com/spdx/license-list-data/blob/v3.26.0/template/ISC.template.txt)
  with the verified author credit, labeled as reconstructed. Neither
  the archive nor the linked source provides a literal copyright line.
  Eight distinct colors in `examples/readme_preview.rs` match the
  [Tomorrow Night palette](https://github.com/aarowill/base16-alacritty/blob/5207507442744ac45ca8e0787cafbe07d5c1a79d/colors/base16-tomorrow-night-256.yml).
  Keep Chris Kempson's credit and [Aaron Williamson's MIT text](https://github.com/aarowill/base16-alacritty/blob/5207507442744ac45ca8e0787cafbe07d5c1a79d/LICENSE).
- **parking_lot** credits [Boost.Thread](https://github.com/boostorg/thread/blob/fc08c1fe2840baeeee143440fba31ef9e9a813c8/include/boost/thread/v2/shared_mutex.hpp#L432)
  in `src/raw_rwlock.rs`. Both designs have two waiting stages for
  writer entry and reader exit. The Rust implementation uses atomic
  state and address keys in place of Boost condition variables.
  Preserve the two author lines and [Boost terms](https://www.boost.org/LICENSE_1_0.txt)
  conservatively for this adaptation. The separate `#[cfg(test)]`
  module in `src/condvar.rs:914` also follows the
  [WebKit integration test](https://github.com/WebKit/WebKit/blob/618d24b2e962853604e9f9c529c16b0161b17347/Tools/TestWebKitAPI/Tests/WTF/Condition.cpp).
  Both vary timeout, producer and consumer counts and the choice
  between individual and collective notification. Retain Apple's
  complete two-clause notice for that test.
- **rustls-platform-verifier** cites three Windows sources. The
  [Chromium verifier](https://github.com/chromium/chromium/blob/100.0.4896.60/net/cert/cert_verify_proc_win.cc)
  uses the same SSL chain policy and OCSP property. The
  [certificate helper](https://github.com/chromium/chromium/blob/100.0.4896.60/net/cert/x509_util_win.cc)
  and [Go verifier](https://github.com/golang/go/blob/go1.18.1/src/crypto/x509/root_windows.go)
  share the memory store flags. Such platform calls alone cannot
  prove copying. Keep both sets of BSD terms given the express
  acknowledgment. On Android the archive contains a JNI bridge.
  The [separate Kotlin source](https://github.com/rustls/rustls-platform-verifier/blob/252e25161a91af476cbea620e29d277592d27ec7/android/rustls-platform-verifier/src/main/java/org/rustls/platformverifier/CertificateVerifier.kt#L389-L410)
  at the crate revision points to the [Chromium Java helpers](https://github.com/chromium/chromium/blob/100.0.4896.60/net/android/java/src/org/chromium/net/X509Util.java#L338-L352)
  for `hashPrincipal` and `isKnownRoot`. Retain that attribution
  without extending this decision to the external Android package.
- **serde_json** credits Alexander Huszagh with the condensed
  `src/lexical` module and expressly offers MIT or Apache-2.0.
  [lexical-core 0.5.1](https://static.crates.io/crates/lexical-core/lexical-core-0.5.1.crate)
  has SHA-256 `dcd487a618df46f9168cac73f55fa6df370ce536a0c7ee5b1c91ea06b23fd8f0`.
  Its `src/float/float.rs` contains the first strtod underflow mantissa
  in `tests/lexical/float.rs:445`. Its `src/atof/algorithm/correct.rs`
  contains the decimal boundary inputs in `tests/lexical/parse.rs`,
  including the [Exploring Binary](https://www.exploringbinary.com/how-glibc-strtod-works/)
  example and the expanded value of `7.689539722041643e164` from
  [issue 20](https://github.com/Alexhuszagh/rust-lexical/issues/20).
  The external examples supply numbers and expected rounding results.
  The article prose and issue's example program are absent from
  those assertions. Preserve the credits and lexical MIT text.

## DNS test provenance in rustls-webpki

`LicenseRef-webpki-plural` identifies the entire archive LICENSE
(SHA-256 `5b698ca13897be3afdb7174256fa1574f8c6892b8bea1a66dd6469d3fe27885a`).
It allows use, copying, modification and distribution subject to
including the copyright and permission notices. All 16 copyright
headers in the Rust files and original manifest carry the same
permission and disclaimer after removing comment markers. Keep all
six distinct credits. Cargo declares ISC. The plural “AUTHORS DISCLAIM”
differs from the fixed verb in the [ISC template](https://github.com/spdx/license-list-data/blob/v3.26.0/template/ISC.template.txt).
Do not normalize the retained license.

The distinctive case pair `*.test.FR` and `wwW.tESt.fr` appears in the
[Chromium tests](https://github.com/chromium/chromium/blob/43.0.2357.130/net/cert/x509_certificate_unittest.cc).
The [Mozilla test](https://github.com/mozilla/gecko-dev/blob/e69f0f4b4ba5c778a5fc1e18792aaea5dac2cf46/security/pkix/test/gtest/pkixnames_tests.cpp#L153-L246)
already reverses the arguments, comments on the ordering and includes
the six RFC pairs in the same order as `src/subject_name/dns_name.rs`.
Keep the [2014 Chromium terms](https://github.com/chromium/chromium/blob/43.0.2357.130/LICENSE)
and [webpki's separate Chromium notice](https://github.com/briansmith/webpki/blob/7f0632ba67f99292600d8d47ea6f898bd72a4e8a/third-party/chromium/LICENSE).
Select Mozilla's Apache-2.0 option. Keep a prominent change notice
with the adapted source, identifying the conversion to Rust tests.

`LicenseRef-IETF-TLP-4-excerpt` records the [IETF Trust terms](https://trustee.ietf.org/wp-content/uploads/IETF-TLP-4.pdf)
§3.c.iii in force at publication. The comment at lines 771–772
reproduces one short parenthetical from [IETF RFC 6125 §6.4.3](https://www.rfc-editor.org/rfc/rfc6125#section-6.4.3)
unchanged apart from the line break and comment syntax. Keep it
unchanged and attributed. The Rust tuples use the same domain names
to test independent acceptance rules. They contain no transplanted
RFC program or table. The exception for [Code Components](https://trustee.ietf.org/documents/trust-legal-provisions/code-components-list-3/)
is unnecessary here. The excerpt permission is limited. Keep it
distinct from the application license and do not apply it to modified
prose. Preserve these source-only test notices even when the tests
are omitted from binaries.

## Unresolved sources

The following nine entries add evidence to the earlier reviews.
The proposed exclusions are options for new source kits. No file
was removed from a candidate, no permission was requested and no
build using reduced sources was run here.

- **arboard**. The macOS sources in [clipboard 0.5.0](https://static.crates.io/crates/clipboard/clipboard-0.5.0.crate)
  and [arboard 0.1.0](https://static.crates.io/crates/arboard/arboard-0.1.0.crate)
  share ten consecutive trimmed nonempty lines. Retain the original
  MIT texts for Avraham Weinstock and the 2020 arboard contributors,
  in addition to the current credit and the [Rust helper](cargo-license-decisions.md#evidence-still-needed-for-94-source-decisions).
  The X11 expression at line 984 shares the map and collect suffix
  of [barjak's original answer](https://stackoverflow.com/revisions/28175593/1).
  [Revision 2](https://stackoverflow.com/revisions/28175593/2) corrects
  the borrowed pattern. The crate iterates by value. Both revisions
  carry CC BY-SA 3.0. This is a short idiom, but the X11 code can
  reach a Linux binary. Confirm independent implementation or obtain
  suitable permission before treating that fragment as MIT.
- **eframe**. The [Cargo adaptation](cargo-ports-review.md#remaining-questions)
  has an MIT route. The [Qt answer](https://stackoverflow.com/a/69831297)
  uses a window title, while the two older Cocoa replies address
  [icon selection](https://stackoverflow.com/a/28825109) and
  [menu setup](https://stackoverflow.com/a/28825035).
  [fsinisi90's later answer](https://stackoverflow.com/revisions/70014427/1)
  (CC BY-SA 4.0) gives the same main menu, first item, submenu and
  title sequence as `src/native/app_icon.rs:278–289`. Both links
  appear in a comment about the Dock. That leaves open whether the
  sequence reflects only standard API usage. Retain attribution and
  resolve any adaptation obligations, or replace this macOS-only
  piece independently in a new source kit. Attribution alone does
  not discharge ShareAlike for either crate.
- **granit-parser**. The [YAML 1.2.2 specification](https://yaml.org/spec/1.2.2/)
  permits copying the document provided it is unmodified. Its notice
  does not explicitly license altered examples under MIT. Of the 120
  constants in `tests/specexamples.rs.inc`, 117 matched a single
  quoted literal form. After decoding Rust string escapes and ignoring
  terminal line feeds, 82 of those matched inputs in the
  [generated suite](https://github.com/yaml/yaml-test-suite/tree/6ad3d2c62885d82fc349026c136ef560838fdf3d).
  For example, EX2_1 matches FQ7F and EX2_2 matches SYW4.
  EX2_3 and 34 other literals lack a match under that rule. Confirm
  permission for the outstanding specification inputs or exclude
  the test material in a separately verified source kit.
- **serde-saphyr**. The [generated suite commit](https://github.com/yaml/yaml-test-suite/commit/6ad3d2c62885d82fc349026c136ef560838fdf3d)
  records regeneration from [45db50ae](https://github.com/yaml/yaml-test-suite/blob/45db50aecf9b1520f8258938c88f396e96f30831/License).
  For every one of the 43 `json_case!` calls in
  `tests/test_suite/yaml_suite_ext_json_b.rs`, the case ID selects
  matching `in.yaml` and `in.json` bytes after Rust string decoding,
  with no whitespace adjustment. Preserve [Ingy döt Net's MIT notice](../../rust/audit/notices/portable-source-credits.md#yaml-test-suite).
  Comparing the 31 tests under `tests/serde_yaml` against all Rust
  tests of [serde_yaml 0.9.34](https://static.crates.io/crates/serde_yaml/serde_yaml-0.9.34+deprecated.crate)
  yields longest runs of 95, 71 and 26 matching nonblank trimmed lines
  for `test_de.rs`, `test_serde.rs` and `test_limit_repetition.rs`.
  Preserve the serde_yaml terms. Shorter matches alone do not identify
  the donors for the remaining files or settle the scope of the
  [two unmerged contributions](cargo-reconstructed-review.md#further-checks-on-nine-open-sources).
- **rustls**. [IETF Trust Legal Provisions 5.0](https://trustee.ietf.org/documents/trust-legal-provisions/tlp-5/)
  §8.g expressly excludes §4 for IRTF documents. [RFC 9180](https://www.rfc-editor.org/rfc/rfc9180)
  is on that stream and carries a 2022 IETF Trust notice. Do not rely
  on the usual IETF code-component BSD grant here. The JSON file
  read at `src/crypto/aws_lc_rs/hpke.rs:1211` lies outside the crate.
  Line 963 separately identifies an embedded example value. Establish
  the basis for using the embedded data apart from that external
  file. Likewise distinguish the two [picoquic references](../../rust/audit/notices/portable-source-credits.md#picoquic-test)
  in `src/crypto/ring/quic.rs`. Line 453 credits the output, line
  495 the test itself. The source permission covers the test. Its
  wording does not resolve a separate claim to generated output.
- **petgraph**. The [NetworkX VF2 discussion](https://github.com/networkx/networkx/blob/networkx-3.4.2/networkx/algorithms/isomorphism/isomorphvf2.py#L66-L87)
  supplies the graph-subgraph terminology and paragraph order at
  `src/algo/isomorphism.rs:865–885`. Also retain the NetworkX BSD
  terms for the [simple-path source](https://github.com/networkx/networkx/blob/networkx-3.4.2/networkx/algorithms/simple_paths.py).
  The [Neo4j example](https://github.com/neo4j-labs/graph/blob/b1d3375d0e6385c78279e832167af9beeba91bf7/README.md#how-to-run-algorithms)
  matches all 19 edge pairs and associated comments in the PageRank
  test, including the repeated comment on edge (7,5). Retain
  [Neo4j's MIT license](https://github.com/neo4j-labs/graph/blob/b1d3375d0e6385c78279e832167af9beeba91bf7/LICENSE).
  The SCC code cites [James Lawson's answer](https://stackoverflow.com/a/26780899)
  (CC BY-SA 3.0) on traversal order, using a postorder iterator in
  place of the answer's suggested stack markers. For both flow test
  files, distinguish the graph data from any reused expression.
  The [Downey article](https://downey.io/blog/max-flow-ford-fulkerson-algorithm-explanation/)
  was available. The [Medium example](https://medium.com/@jithmisha/solving-the-maximum-flow-problem-with-ford-fulkerson-method-3fccc2883dc7)
  returned HTTP 403 and remains unverified.
- **encoding_rs_io**. [Simon Sapin's comment](https://github.com/hsivonen/encoding_rs/issues/8#issuecomment-285057121)
  includes the same hypothetical `UnicodeRead` signature and
  four-way classification used in the README and library docs.
  The [thread](https://github.com/hsivonen/encoding_rs/issues/8)
  discusses implementations but provides no explicit reuse grant
  for that passage. Obtain permission or independently rewrite both
  copies. Removing the README alone leaves the library documentation.
- **memchr**. The [original policy PR](https://github.com/astral-sh/.github/pull/1)
  has no explanatory body granting reuse. The policy history identifies
  revisions [4](https://github.com/astral-sh/.github/pull/4) and
  [5](https://github.com/astral-sh/.github/pull/5). The linked source
  belongs to Astral's organization repository. No `AI_POLICY.md`
  history was returned for the root or `.github` directory of uv.
  The uv license therefore does not establish a grant for this
  separate policy. Seek a grant or omit this contributor document.
- **zerocopy**. [Issue 1296](https://github.com/google/zerocopy/issues/1296)
  itself quotes [danielverkamp's discussion post](https://github.com/google/zerocopy/discussions/1288#discussioncomment-9476006).
  The quotation in `tests/ui/diagnostic-not-implemented.rs` includes
  the contributor's description as well as a compiler diagnostic.
  The Fuchsia file header does not independently establish a grant
  from that participant. Resolve the prose with its original author
  or replace the quotation while retaining the independent test.
