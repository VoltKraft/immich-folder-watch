# Reconstructed inputs and outstanding test material at 07e3a7ef

## Source decisions

The [reconstruction](cargo-notice-review-07e3a7ef.md#offline-replay)
matched 303 files across five compiler trees. The table covers the
upstream sources and their inherited terms. The repository's own
patch contributions remain under [AGPL-3.0-only](../../LICENSE).
Keep the original archives, patch descriptions, dates, source grants
and [additional notices](../../rust/audit/notices/reconstructed-supplement.md)
together. A source selection cannot authorize the complete package.

| Archive | Source selection | Primary grant | SHA-256 |
| --- | --- | --- | --- |
| `accesskit_unix v0.24.1` | MIT | `rust/audit/notices/accesskit-MIT` | `30d5192871228c54f1b0fb4a85cef000e11a3804f25d2165f14afa0daa67f3f6` |
| `egui v0.37.0` | MIT | `rust/audit/notices/egui-MIT` | `bec9144f49b7a28b5f395d3147e325b4fe3e77ba686eac11d1bdf0a7da3f375f` |
| `epaint v0.37.0` | MIT | `rust/audit/notices/egui-MIT` | `97bac86ae3dde93fc3951e790951caea739ff39a6c89d909cdaf1d9278dbb1bd` |
| `hyper-util v0.1.21` | MIT | `LICENSE` | `ddc03d96684f9226b8a787cdb71488417b53ab5ea8fdb1dac946cb9431cc8bff` |
| `unicode-bidi v0.3.18` | MIT AND Unicode-3.0 | `rust/audit/notices/unicode-bidi-LICENSE-MIT` | `5c1cb5db39152898a79168971543b1cb5020dff7fe43c8dc468b0885f5e29df5` |

- **AccessKit.** The [upstream MIT file](https://github.com/AccessKit/accesskit/blob/f3026222559c7f5f46d8f25cb7404de68eb149f0/LICENSE-MIT)
  matches the retained bytes. The [two-file change](../../tools/rust-qa/gui/flatpak-accessibility/source-review.json)
  affects the bus and context. It preserves the headers. The separate
  executor credits Zeeshan Ali Khan in 2024. Starting at line 59,
  43 consecutive trimmed lines match [zbus 4.4.0](https://github.com/dbus2/zbus/blob/51ed473184e5edb1993940017004fcb8cc02b6c4/zbus/src/abstractions/executor.rs#L92).
  Keep the original dual notices, Chromium supplement and zbus MIT grant.
  See [lockstep](zbus-lockstep-resolution.md) for a distinct macro.
- **hyper-util.** The [CONNECT patch](../../tools/rust-qa/realtime/hyper-util-connect.patch)
  changes three connector files. The unchanged legacy client identifies
  hyper 0.14. Lines 403–445 match [hyper 0.14.32](https://github.com/hyperium/hyper/blob/d7bab92149e41612bcb4000e86b2734f657f433b/src/client/client.rs#L359)
  after trimming. Preserve both Sean McArthur notices, 2014–2021
  and 2023–2025. The comparison identifies a matching donor without
  dating the transfer.
- **egui and epaint.** The [release comparison](rw02-gui-dependencies.md)
  remains necessary because the archived Git revision was unavailable.
  The [release grant](https://github.com/emilk/egui/blob/841a328ba2dd8f6996beb7189ebb7fc00e668a2a/LICENSE-MIT)
  and [text patch grant](https://github.com/ahmedhosnypro/egui/blob/e0bc7924dac211c5ff727d55922662ce371ec819/LICENSE-MIT)
  both matched the retained MIT file. The 17 Rust changes come from
  [PR 8828](https://github.com/emilk/egui/pull/8828). Preserve Emil
  Ernerfeldt's notice and the original README credits. The AccessKit
  reference in `context.rs` points to scroll units. The two input-state
  references describe copying options at runtime. The cursor list
  cites [MDN](https://developer.mozilla.org/en-US/docs/Web/CSS/cursor)
  for cursor roles and uses short functional labels. Preserve the
  citation. This choice covers no MDN page, artwork or linked fonts.
- **epaint adaptations.** The four references in `bezier_shape.rs`
  name lyon_geom. The [0.17.7 archive](https://static.crates.io/crates/lyon_geom/lyon_geom-0.17.7.crate)
  has SHA-256 `71d89ccbdafd83d259403e22061be27bccc3254bba65cdc5303250c4227c8c8e`.
  It contains the split cubic and quadratic implementations, including
  the two tolerance fractions and the integral approximation. The
  [0.17.7](https://github.com/nical/lyon/blob/e9fe49ded49590bd2ee7caa98901eebe1d6bf082/LICENSE-MIT)
  and [1.0.5](https://github.com/nical/lyon/blob/a7423e3cf0052164eb6c00cc2e6ee3ee9b09738a/LICENSE-MIT)
  MIT files match. The [cosmic-text code](https://github.com/pop-os/cosmic-text/blob/974ddaed96b334f560b606ebe5d2ca2d2f9f23ef/src/glyph_cache.rs#L83)
  and `glyph_atlas.rs` line 111 share 24 consecutive trimmed lines.
  Retain Nicolas Silva's and System76's grants in addition to the egui
  terms. The © in the rasterizer is a sample glyph.
- **unicode-bidi.** The [input pins](../../rust/audit/gui-text-inputs.json)
  bind the Unicode 16 readme, UnicodeData, BidiBrackets, generator
  archive and resulting table. Retain the Servo and Mozilla headers,
  AUTHORS, COPYRIGHT and both original alternatives. Select MIT for
  the code and [Unicode-3.0](../../tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt)
  for the data. The local Cargo entry lacks a registry checksum.
  The reconstructed tree and original archive have independent digests.

## Further checks on nine open sources

The following distinctions supplement the [original findings](cargo-license-decisions.md#evidence-still-needed-for-94-source-decisions).

- **granit-parser.** Keep all three sets of inherited notices in
  `LICENSE`. The external submodule named by the test harness is absent
  from the crate. The second [L24T input](https://github.com/yaml/yaml-test-suite/blob/main/src/L24T.yaml)
  matches `tests/block_scalar_eof_without_line_feed.rs:49–50`.
  Like [JEF9](https://github.com/yaml/yaml-test-suite/blob/main/src/JEF9.yaml)
  it credits Ingy döt Net under the [test suite MIT grant](https://github.com/yaml/yaml-test-suite/blob/main/License).
  The license hash matches the earlier two comparisons. The hashes of
  L24T and JEF9 are `e91eeccd25f71c0aa3dd2833e7a7dfb5d12141eaa1e7dd6b9add767251d312b1`
  and `cf5e8d4467b81c5729d1a9ebec39e1e730ee0d2cfdf7871c980e27b930e07955`.
  The baseball examples in `tests/specexamples.rs.inc` also occur in
  the [YAML specification](https://yaml.org/spec/1.2.2/). Confirm
  permission for those examples independently of the test suite.
- **serde-saphyr.** JEF9/02 has the expected final indentation marker.
  Both unmerged test donors [PR 9](https://github.com/yaml/yaml-serde/blob/a1f10dc9e8ff86f49e7444adae8669bdfe44c185/LICENSE-MIT)
  and [PR 10](https://github.com/yaml/yaml-serde/blob/9a6e52b067f948c3fb35f42f09fc67e20c42e6be/LICENSE-MIT)
  contain the same MIT file as the [base](https://github.com/yaml/yaml-serde/blob/a25959abfac3fa58e8b82b738faabdcec5e50568/LICENSE-MIT).
  [GitHub D.6](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#6-contributions-under-repository-license)
  supports the repository terms for contributions subject to its scope
  and any separate agreement. Keep both author credits. Only two
  filenames in the 31-file `tests/serde_yaml` directory match the four
  tests of [serde_yaml 0.9.34](https://static.crates.io/crates/serde_yaml/serde_yaml-0.9.34+deprecated.crate).
  Trace reused fragments, including the additional literal fixtures
  in `tests/test_suite/yaml_suite_ext_json_b.rs`, before concluding.
- **rustls.** The [file-specific grant](../../rust/audit/notices/portable-source-credits.md#picoquic-test)
  permits use, copying, modification and distribution with both
  notices. Retain the complete header for the adapted test and together
  with its output. It does not explicitly address generated output.
  Check the separate RFC material under the applicable IETF Trust
  provisions. The external RFC 9180 JSON path refers outside the crate.
- **rustls-webpki.** The top-level ISC-style text and the 2015–2020
  header in `src/subject_name/dns_name.rs` use the plural disclaimer.
  Preserve these exact terms. The file names Chromium's
  `x509_certificate_unittest.cc` and [RFC 6125 §6.4.3](https://www.rfc-editor.org/rfc/rfc6125#section-6.4.3)
  separately. Restore the applicable donor credits for both groups.
  The license points to a Chromium subdirectory absent from this archive.
- **codespan-reporting, encoding_rs_io, memchr, petgraph and zerocopy.**
  The [specific open files](cargo-license-decisions.md#evidence-still-needed-for-94-source-decisions)
  still require donor evidence. In particular the installed MIT or
  Apache text alone cannot establish rights in an external policy,
  issue comment or example. Confirm the applicable terms at the time
  of contribution or exclude the material from future source kits and
  repeat the complete offline build with the reduced inputs.
