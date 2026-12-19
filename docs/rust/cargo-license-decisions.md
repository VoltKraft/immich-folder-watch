# Cargo source license decisions for the Rust candidate

For the locks at `e9e9e457`, 96 additional original archives have explicit source
license decisions. Together with the [18 prior identifications](cargo-notice-review-982ec3a9.md#source-decisions)
this covers **114 of the 271 Cargo keys** in the [last source review](cargo-notice-review-56a25007.md).
157 still require a source decision. The disqualified package remains a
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
  credits. The choice excludes futures-channel and futures-util, whose
  additional ranges need separate review.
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
  The separate atomic-waker third-party text needs its own assessment.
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

### Evidence still needed for 157 source decisions

Each crate name covers all its remaining versions in the frozen 271-key
inventory. Counts refer to versions. Each row gives the next check and
leaves any other conditions in the earlier source reviews in force.

| Keys | Next evidence | Crates |
| --- | --- | --- |
| 5 | Verify the complete reconstructed tree and corresponding notices against the exact patches or generated tables | `accesskit_unix`, `egui`, `epaint`, `hyper-util`, `unicode-bidi` |
| 6 | Trace each XML and generated binding, including cross-crate reuse, linked code and LGPL relink materials | `wayland-client`, `wayland-protocols`, `wayland-protocols-experimental`, `wayland-protocols-misc`, `wayland-protocols-plasma`, `wayland-protocols-wlr` |
| 9 | Trace each native routine, generator or ABI binding to the matching grant and link result, including conditional sources | `libsqlite3-sys`, `libm`, `ring`, `libc`, `rustix`, `linux-raw-sys`, `cc` |
| 26 | Identify the Rust or Cargo source revision and carry its original attribution through adaptations or copied tests | `allocator-api2`, `annotate-snippets`, `arraydeque`, `async-process`, `async-task`, `bytes`, `core_detect`, `crossbeam-utils`, `eframe`, `futures-channel`, `futures-util`, `half`, `indexmap`, `ipnet`, `itoa`, `once_cell`, `polling`, `rustls-pki-types`, `smallvec`, `syn`, `typenum`, `utf8_iter`, `web-time`, `wgpu-types`, `zeroize` |
| 35 | Verify the cited donor and retained terms for ports, forks, copied fragments or macro expansions | `arboard`, `async-signal`, `calloop`, `chacha20`, `digest`, `emath`, `fearless_simd`, `fixedbitset`, `http-body-util`, `hyper`, `hyper-rustls`, `lock_api`, `miniz_oxide`, `mio`, `nom`, `os_pipe`, `parking_lot`, `proc-macro2`, `rand`, `renderdoc-sys`, `rustls-platform-verifier`, `serde_json`, `sha2`, `simd-adler32`, `simdutf8`, `tokio-rustls`, `toml_edit`, `tower`, `tracing`, `tracing-core`, `winnow`, `wl-clipboard-rs`, `xkbcommon-dl`, `zbus-lockstep`, `zmij` |
| 22 | Map generated tables, protocol constants, fonts or documentation to the exact original data and reuse terms | `color`, `const-oid`, `cursor-icon`, `font-types`, `harfrust`, `icu_collections`, `icu_normalizer`, `icu_properties`, `icu_provider`, `idna`, `kurbo`, `quick-xml`, `read-fonts`, `skrifa`, `unicode-ident`, `unicode-properties`, `unicode-segmentation`, `unicode-width`, `x11-dl`, `x11rb`, `x11rb-protocol`, `xkeysym` |
| 15 | Review tests, examples, contributor policies or documentation and their donor notices independently of runtime inclusion | `async-broadcast`, `bitflags`, `codespan-reporting`, `encoding_rs_io`, `memchr`, `petgraph`, `presser`, `rustc-hash`, `rustls`, `serde-saphyr`, `thiserror`, `url`, `vcpkg`, `zerocopy` |
| 10 | Compare the precise inherited or additional terms, including corresponding notice requirements and the selected license spelling | `atomic-waker`, `dpi`, `encoding_rs`, `futures-lite`, `granit-parser`, `rustls-webpki`, `tinystr`, `tree_magic_mini`, `untrusted`, `wayland-scanner` |
| 10 | Check the exact asset, shader or algorithm donors and preserve their separate credits | `egui-wgpu`, `fastrand`, `image`, `moxcms`, `naga`, `peniko`, `png`, `pxfm`, `vello_common`, `vello_cpu` |
| 3 | Confirm source metadata, headers and generated API terms independently of the SDK and of the linked system libraries | `windows`, `windows-sys` |
| 16 | Trace references in implementations, tests and platform adapters to donor revisions and notices | `async-io`, `getrandom`, `hashbrown`, `http`, `itertools`, `memmap2`, `rusqlite`, `tokio`, `tower-http`, `wgpu`, `wgpu-hal`, `winit` |

For example, atomic-waker and futures-lite share `LICENSE-THIRD-PARTY`
at SHA-256 `6226d0632e2e1a80c23597e964da9812ae193c535fe058154afb034e94167aa5`.
Resolve the relationship between the two grants before selecting either.
For untrusted, compare “THE AUTHORS DISCLAIM” to the singular verb in
the [ISC template](https://github.com/spdx/license-list-data/blob/v3.27.0/json/details/ISC.json)
and document any accepted variation.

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

All four regression tests passed. Two source replays returned identical
JSON with SHA-256 `56d6159cf0251a3b8501d34324de43f64f77817a7ee53e313131d6db828c9b0e`.
The 114 archives contain 2,615 files and 402 indexed ranges in 370 files.
The original source expressions selected are 100 MIT, four Apache-2.0,
two Zlib, one BSD-3-Clause, four MIT AND BSD-3-Clause, one MIT AND
CC0-1.0 and two Unicode-3.0. The [historical archive table](cargo-notice-review-982ec3a9.md#source-decisions)
supplies the earlier 18. The check rejects unreviewed archive, lock,
tree, attribution and notice changes.

For the next package, first run the [four-target file review](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
against its own authenticated downloads. Use the same checkout and
`out` directory as above. Set `sheet` to that private JSON file and
`digest` to its independently recorded SHA-256. The package check has
**not run** in Cloud.

```bash
python3 -IB "$qa/cargo_license_decisions.py" --revision "$(git rev-parse HEAD)" \
  --worksheet "$sheet" --sha256 "$digest" > "$out/candidate.json"
```

Expect 112 matched keys per Linux target and 77 per Windows target.
These counts come from the frozen normal and build dependency trees for
the worker and desktop, including the two experimental ARM64 builds.
The check requires the same 271 open keys and compares each selected
record to the original archive, unmodified compiler tree, notice files,
terms and source ranges. A changed target assignment, extra protocol
grant or changed open set requires review. Follow the remaining 157 keys
in `candidate.remainingSources` against the [open questions by source group](cargo-notice-review-56a25007.md#source-questions-by-group).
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
| `anstyle v1.0.14` | README | MIT | `LICENSE-MIT` | `940b3a0ca603d1eade50a4846a2afffd5ef57a9feac2c0e2ec2e14f9ead76000` |
| `arrayvec v0.7.8` | Declarations | MIT | `LICENSE-MIT` | `d3fb67a6e08acf24fdeccbac2cb6ac4305825bd1f117462e0e6f2f193345ad56` |
| `async-channel v2.5.0` | README | MIT | `LICENSE-MIT` | `924ed96dd52d1b75e9c1a3e6275715fd320f5f9439fb5a4a11fa51f4221158d2` |
| `async-executor v1.14.1` | README | MIT | `LICENSE-MIT` | `f426a31126c735126297bc5ea7a521263c9faff4f63ca415267ee625651c4f37` |
| `async-lock v3.5.0` | README | MIT | `LICENSE-MIT` | `0876700b0d007ad25d5508865a4259c3af9af6d296bf663a0d586d0bc3369f6f` |
| `async-recursion v1.2.0` | Headers | MIT | `LICENSE-MIT` | `4f8abc12baad266b1c8cec146854c195b5864b4221d4b2ca7296a7ae82d9e451` |
| `async-trait v0.1.92` | README | MIT | `LICENSE-MIT` | `82f6aeea286b8eb4dd3431a1be1b59d290ace00f5bfd8e2a159bc2a05e2c1667` |
| `atspi v0.29.0` | README | MIT | `LICENSE-MIT.txt` | `c77886257be21c9cd89a4ae7e64860c6f0eefca799bb79127913052bd0eefb3d` |
| `autocfg v1.5.1` | Probes | MIT | `LICENSE-MIT` | `f2032f911046de80f0a198e0901378627c33f59ea0ac00e363d481118bd70a53` |
| `bit-set v0.10.0` | Headers | MIT | `LICENSE-MIT` | `09ec2f926cc3060f09db9ebc5b52823d85268d24bb917e472c0c4bea35780a7d` |
| `bit-vec v0.9.1` | Headers | MIT | `LICENSE-MIT` | `b71798fca2c1fe1086445a7258a4bc81e6e49dcd24c8d0dd9a1e57395b603f51` |
| `block-buffer v0.12.1` | README | MIT | `LICENSE-MIT` | `d2f6c7dbe95a6ed67ad9f18e57daf93a2f034c524b99fd2b76d18fdfeb6660aa` |
| `blocking v1.7.0` | README | MIT | `LICENSE-MIT` | `a70e4329df6cb94385eed412ec92375c3cdd8a6e502493d1229b6414e4036dfa` |
| `bytemuck v1.25.2` | Template | MIT | `LICENSE-MIT` | `95832e849adfb21180ccb6826a99da14e5d266ae5c2e668e1602cf234f153797` |
| `cfg-if v1.0.5` | README | MIT | `LICENSE-MIT` | `4e7648175b45a9a48536d676f68d918270699102aa8dab5496df06904c914600` |
| `cfg_aliases v0.2.2` | Tectonic | MIT | `LICENSE` | `f079e83a288787bcd14a6aea84cee5c87a67c5a3e660c30f557a3d24761b3527` |
| `concurrent-queue v2.5.0` | README | MIT | `LICENSE-MIT` | `4ca0197aee26d1ae37445ee532fefce43251d24cc7c166799f4d46817f1d3973` |
| `cpufeatures v0.3.1` | README | MIT | `LICENSE-MIT` | `5ca28b0ae3115b884660db4118d803791fd6756b6e88f39c0f3f7859060d7566` |
| `crc32fast v1.5.5` | Probes | MIT | `LICENSE-MIT` | `2b929dd2a135771f40afabd1073f85eed59c800b7c61901e5c254270497dad64` |
| `crypto-common v0.2.2` | README | MIT | `LICENSE-MIT` | `ce6e4c961d6cd6c9a86db418387425e8bdeaf05b3c8bc1411e6dca4c252f1453` |
| `displaydoc v0.2.7` | Context | MIT | `LICENSE-MIT` | `c6232dd377dcc64799954cbd3a9bb882e9cdc1308ccd87b1c098f1fb2eaf82a8` |
| `document-features v0.2.12` | Headers | MIT | `LICENSE-MIT` | `d4b8a88685455ed29a21542a33abd9cb6510b6b129abadabdcef0f4c55bc8f61` |
| `downcast-rs v1.2.1` | README | MIT | `LICENSE-MIT` | `75b325c5dbd37f80359721ad39aca5a29fb04c89279657cffdda8736d0c0b9d2` |
| `either v1.19.0` | README | MIT | `LICENSE-MIT` | `0e9c71c2167ca323c882b99918929403426e2373ea17242ff5653e0d5e1058be` |
| `equivalent v1.0.3` | README | MIT | `LICENSE-MIT` | `00d174d5400e5e8fd687ad1049e2f578285fa914201b1af7e8b112a4546bd826` |
| `errno v0.3.15` | Rust | MIT | `LICENSE-MIT` | `e35d6e78f4cebb90e51d543db8fe41528851d6deeef6ef21ebd4bfdc1e784776` |
| `euclid v0.22.14` | Credits | MIT | `LICENSE-MIT` | `f1a05365e3b1c6d1650318537c7460c6923f1abdd272ad6842baa2b509957a06` |
| `event-listener v5.4.2` | Context | MIT | `LICENSE-MIT` | `5a23add41df1562121a9393cb065eab5146a1242410f23a644851e90cfd669d2` |
| `event-listener-strategy v0.5.4` | Headers | MIT | `LICENSE-MIT` | `8be9f3dfaaffdae2972880079a491a1a8bb7cbed0b8dd7a347f668b4150a3b93` |
| `fallible-streaming-iterator v0.1.9` | README | MIT | `LICENSE-MIT` | `7360491ce676a36bf9bb3c56c1aa791658183a54d2744120f27285738d90465a` |
| `fdeflate v0.3.7` | Context | MIT | `LICENSE-MIT` | `1e6853b52649d4ac5c0bd02320cddc5ba956bdb407c4b75a2c6b75bf51500f8c` |
| `find-msvc-tools v0.1.15` | Probes | MIT | `LICENSE-MIT` | `1c66915cc5391097de7a2b0b972e8505aa33c0df401fd3a6811dbdb32881ba48` |
| `flate2 v1.1.11` | Headers | MIT | `LICENSE-MIT` | `626d4928326b646e70f65ed36fc7cf9f206bdb68a0019ee7c6b4709da4e084c4` |
| `form_urlencoded v1.2.2` | Headers | MIT | `LICENSE-MIT` | `cb4cb245038516f5f85277875cdaa4f7d2c9a0fa0468de06ed190163b1581fcf` |
| `futures-core v0.3.34` | README | MIT | `LICENSE-MIT` | `92d699e522242e69e3003b94ecc1f960f3a5e015aa7c5d7486e65ad01dd94f5e` |
| `futures-io v0.3.34` | README | MIT | `LICENSE-MIT` | `53c0fa8157de1303bfffdaa1cc2a673bfffb60102f76b0ef4441659124373fed` |
| `futures-sink v0.3.34` | README | MIT | `LICENSE-MIT` | `1944426bf7d03f1d14f708785e4b33efd750b36d48a157b836b3efc15ede8e1d` |
| `futures-task v0.3.34` | README | MIT | `LICENSE-MIT` | `cd417de3d1d015fc3bfd2b1ea46dfc7bab72ef86f1cc7cc9c78e728b34a6d1fd` |
| `gpu-allocator v0.28.0` | README | MIT | `LICENSE-MIT` | `51255ea7cfaadb6c5f1528d43e92a82acb2b96c43365989a28b2d44ee38f8795` |
| `guillotiere v0.7.0` | README | MIT | `LICENSE-MIT` | `6b17e70c989c36bad147b27a58d148c0741c51448aa5653436547323e524d0ab` |
| `hex v0.4.3` | Headers | MIT | `LICENSE-MIT` | `7f24254aa9a54b5c858eaee2f5bccdb46aaf0e486a595ed5fd8f86ba55232a70` |
| `httparse v1.10.1` | Context | MIT | `LICENSE-MIT` | `6dbf3de79e51f3d586ab4cb9d5c3e2c14aa28ed23d180cf89b4df0454a69cc87` |
| `hybrid-array v0.4.15` | Probes | MIT | `LICENSE-MIT` | `27f864f10dfb56725ce5ce5472bc52252c8f93a4ab86327122cebf62c5f59a17` |
| `icu_locale_core v2.4.0` | Unicode | Unicode-3.0 | `LICENSE` | `25d29b57c17c6528d0dc4c2141cfa2d08200465acb537a3909c8b9b8a4a984c0` |
| `idna_adapter v1.2.2` | Headers | MIT | `LICENSE-MIT` | `cb68373c0d6620ef8105e855e7745e18b0d00d3bdb07fb532e434244cdb9a714` |
| `linebender_resource_handle v0.1.1` | Credits | MIT | `LICENSE-MIT` | `d4a5ff6bcca6c4867b1c4fd4ef63e4db7436ef363e0ad7531d1558856bae64f4` |
| `litrs v1.0.1` | README | MIT | `LICENSE-MIT` | `4744e383959f0db86ede514b809b1c53251889093803c05267acc7d4e7030d70` |
| `log v0.4.35` | Declarations | MIT | `LICENSE-MIT` | `5d15f86d12da44cd8d4ec3c73984537eb7f4cadcb9776a575a0a8a05ca11005c` |
| `md-5 v0.11.0` | README | MIT | `LICENSE-MIT` | `69b6441f590336821bb897fb28fc622898ccceb1d6cea3fde5ea86b090c4de98` |
| `multiversion_no_op v1.0.0` | Credits | MIT | `LICENSE-MIT` | `743fb55ba31b18fb1ecef6bdc9aa2743314978ac084044301a7eee33fb99a20d` |
| `nohash-hasher v0.2.0` | Headers | MIT | `LICENSE-MIT` | `2bf50223579dc7cdcfb3bfcacf7069ff68243f8c363f62ffa99cf000a6b9c451` |
| `num-traits v0.2.19` | Declarations | MIT | `LICENSE-MIT` | `071dfc062690e90b734c0b2273ce72ad0ffa95f0c74596bc250dcfd960262841` |
| `openssl-probe v0.2.2` | README | MIT | `LICENSE-MIT` | `7e036b411754132fd6b74e94b74e9a13c5cf606fa93d1885c35860d3060820b1` |
| `parking v2.2.1` | Credits | MIT | `LICENSE-MIT` | `f38d5652c16fde515bb1ecef450ab0f6a219d619a7274976324d5e377f7dceba` |
| `parking_lot_core v0.9.12` | Headers | MIT | `LICENSE-MIT` | `2621685985a2ebf1c516881c026032ac7deafcda1a2c9b7850dc81e3dfcb64c1` |
| `percent-encoding v2.3.2` | Headers | MIT | `LICENSE-MIT` | `9b4f627cb1b25917193a259e49bdad08f671f8d9708acfd5fe0a8c1455d87220` |
| `pin-project-lite v0.2.18` | Headers | MIT | `LICENSE-MIT` | `c938015719552d665fd0553b90d96cd7ff58e83e4c061ca99e6bb78865a72752` |
| `piper v0.2.5` | README | MIT | `LICENSE-MIT` | `c835479a4443ded371d6c535cbfd8d31ad92c5d23ae9770a61bc155e4992a3c1` |
| `pkg-config v0.3.34` | Probes | MIT | `LICENSE-MIT` | `f6b464fbc74e149a392436b17d523f769e057cb6877f6a5c4618bc6f11800548` |
| `polycool v0.4.0` | Headers | MIT | `LICENSE-MIT` | `50596ddc09eb5ad5f75cacd40209568e66df71baf86e1499a0e99c4cff12a5a6` |
| `proc-macro-crate v3.5.0` | Headers | MIT | `LICENSE-MIT` | `e67ba7e9b2b56446f1d419b1d807906278ffa1a658a8a5d8a39dcb1f5a78614f` |
| `profiling v1.0.18` | Catalog | MIT | `rust/audit/notices/profiling-MIT` | `3d595e54a326bc53c1c197b32d295e14b169e3cfeaa8dc82b529f947fba6bcf5` |
| `quote v1.0.47` | Declarations | MIT | `LICENSE-MIT` | `1fbf4db142a473a8d80c26bbf18454ed458bf8d26c8219c331daecfdbd079001` |
| `rand_core v0.10.1` | Context | MIT | `LICENSE-MIT` | `63b8176103e19a2643978565ca18b50549f6101881c443590420e4dc998a3c69` |
| `range-alloc v0.1.5` | README | MIT | `LICENSE.MIT` | `ca45419789ae5a7899559e9512e58ca889e41f04f1f2445e9f4b290ceccd1d08` |
| `reqwest v0.13.5` | README | MIT | `LICENSE-MIT` | `16a1cfa75cc186dd73d5818e510e042e40927bccc9c236b061cea97e1eb08029` |
| `rustls-native-certs v0.8.5` | README | MIT | `LICENSE-MIT` | `4a073f5dc7469f984c52ad2752b63b0807745133b6de880b7b64c1ac4c48aec4` |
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
| `smithay-client-toolkit v0.19.2` | Context | MIT | `LICENSE.txt` | `3457dea1f0eb631b4034d61d4d8c32074caa6cd1ab2d59f2327bd8461e2c0016` |
| `smithay-client-toolkit v0.20.0` | Context | MIT | `LICENSE.txt` | `0512da38f5e2b31201a93524adb8d3136276fa4fe4aafab4e1f727a82b534cc0` |
| `socket2 v0.6.5` | Probes | MIT | `LICENSE-MIT` | `c3d1e2c7f27f8d4cb10542a02c49005dbd6e93095799d6f3be745fae9f8fedd4` |
| `stable_deref_trait v1.2.1` | Headers | MIT | `LICENSE-MIT` | `6ce2be8dc25455e1f91df71bfa12ad37d7af1092ae736f3a6cd0e37bc7810596` |
| `static_assertions v1.1.0` | README | MIT | `LICENSE-MIT` | `a2eb9349b6444b326872e140eb1cf5e7c522154d69e7a0ffb0fb81c06b37543f` |
| `toml_datetime v1.1.3+spec-1.1.0` | README | MIT | `LICENSE-MIT` | `173f25c883cd2176a2d8212155638c0a60d484a9d84546d270866f40f56b6e49` |
| `toml_parser v1.1.5+spec-1.1.0` | README | MIT | `LICENSE-MIT` | `baa693a8032d7e1cada7d0041e96126df243179ff061456783ac7f12bda4744c` |
| `utf_types v1.0.0` | Tests | MIT AND CC0-1.0 | `LICENSE-MIT` | `3a3b425286980a367278453f3b6d28cdcb134b574e5a35824a6ff5eebad50bb6` |
| `uuid v1.29.3` | ThirdParty | MIT | `LICENSE-MIT` | `3c14b15dffa2f4bd712103e857140aa04a4f2ff6e955c77d7eb8e53ee02a3b64` |
| `version_check v0.9.5` | README | MIT | `LICENSE-MIT` | `0b928f33d975fc6ad9f86c8f283853ad26bdd5b10b7f1542aa2fa15e2289105a` |
| `wgpu-core v30.0.2` | Context | MIT | `LICENSE.MIT` | `ad661da2ee99f208c30090b585284b2ab5b8bf2358ddf2d2215592808ec62f1a` |
| `zbus v5.19.0` | Declarations | MIT | `LICENSE` | `5db4be7c075cb421e4b7ee645541604239bd243ba7c357511f4ff3a74b555907` |
| `zerocopy-derive v0.8.63` | Headers | MIT | `LICENSE-MIT` | `863ad3ac83293fb4d740aedbfdc9240dd8d1a50c1099acd76ce80ce7c7230c7f` |
| `zerovec v0.11.9` | Unicode | Unicode-3.0 | `LICENSE` | `f58a2799cfe9a1670c7ea8edbd52ef8edb93cb37a7f83bf31ba9e35d9dae6a40` |
