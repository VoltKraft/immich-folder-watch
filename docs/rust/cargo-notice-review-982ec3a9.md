# Cargo source license review for 982ec3a9

**18 source records reviewed, 253 still open.** The source conclusions below
cover 12 MIT, two Zlib, three Apache-2.0 and one BSD-3-Clause entries. The existing
[SPDX generator](../../tools/rust-qa/combined-profile/sbom.py)
retains `NOASSERTION` for packages with file-level attributions. All 271
such open Cargo keys in the [fea47882 control](candidate-fea47882.sha256)
retain their recorded values. This review leaves [RI-AC09](../project.md#rust-acceptance-criteria)
open. It addresses source license identification under
[SPDX 2.3.1 §7.13](https://spdx.github.io/spdx-spec/v2.3.1/package-information/#713-concluded-license-field).
Linkage, compliance of the complete distribution and publication approval
require separate decisions.

## Evidence and scope

For the control and [982ec3a9 archives](candidate-982ec3a9.sha256) I checked
the authenticated `windows-x64-sources.tar` and both Linux and both Windows
portable archives. The [file review](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
has SHA-256 `17f41b4917dc9aef4271965edb8c85fcc50a9513a36b838b556800acf092197a`
at `fea47882` and `ef154d8c2069529c44d7947170c4d0e2fd91c24b8e8124ede53ab79ba1154a64`
at `982ec3a9`. The two reports agree on `openCargo` and `fileReview`.
The worker, desktop, Windows starter and combined-profile lockfiles are
byte-identical at the control and
`982ec3a9725a353a7140da1e1c8948528c978d6e`.

For this pass I selected original crates of at most 30 files with one
declared SPDX identifier matching the reviewed top-level choice, no
protocol grants and no transformations or reconstruction records. This
gave 33 name/version keys. Of those, 22 have one direct license file and
one cited source range. I reviewed those ranges in context, including the
remaining archive files for separate attribution, reuse and asset signals.
Six of the 22 need further provenance review. Two more source decisions
cover packages with several ranges.

For all 33 keys the original archives matched the applicable lockfile
checksums. Recomputing the [compiler trees](../../tools/rust-qa/combined-profile/sources.py)
from the archive members reproduced the recorded digests. The SHA-256
of [the worker lockfile](../../rust/Cargo.lock) is
`a00219863def5f8d1dd46ae1eab0237a0c932273b7dce6ac6b5a055b491350e8`.
The [desktop lockfile](../../rust/desktop/Cargo.lock) has SHA-256
`37f9211466c4f3b37e736b0c56a934e98013dc1e79809e4e2feb62cfe694fe21`.

The 18 reviewed crates contain 211 files. Both Cargo manifests in each
archive state the license shown. None supplies a build script. I checked
the original licenses, repository supplements and cited bytes against the
58 target rows in each revision. All 136 notice occurrences matched byte
for byte in each run, including shared notices counted once per package
and target. Each Linux target contributed 18 rows and 42 occurrences,
each Windows target eleven rows and 26 occurrences. Each of the 58 rows
matched the corresponding SPDX package on declared license, archive
checksum and `NOASSERTION`. ARM64 is experimental on both platforms.

## Source decisions

Each link identifies the original crate. The range gives the zero-based
byte offset and length in `README.md` or `src/lib.rs`. For AccessKit, the range
applies to all eight Rust sources. Keep the original notices and excerpts.

| Original archive | Targets | Source conclusion | Range | Archive SHA-256 |
| --- | --- | --- | --- | --- |
| [accesskit_winit 0.34.2](https://static.crates.io/crates/accesskit_winit/accesskit_winit-0.34.2.crate) | All four | Apache-2.0 | 8 files 0 + 151 | `cd4ab4437b520ff03088fbe48676a11e7d44a929535e64b31432c1073e48dbcc` |
| [calloop-wayland-source 0.3.0](https://static.crates.io/crates/calloop-wayland-source/calloop-wayland-source-0.3.0.crate) | Linux | MIT | lib 0 + 32 | `95a66a987056935f7efce4ab5668920b5d0dac4a7c99991a67395f13702ddd20` |
| [calloop-wayland-source 0.4.1](https://static.crates.io/crates/calloop-wayland-source/calloop-wayland-source-0.4.1.crate) | Linux | MIT | lib 0 + 32 | `138efcf0940a02ebf0cc8d1eff41a1682a46b431630f4c52450d6265876021fa` |
| [endi 1.1.1](https://static.crates.io/crates/endi/endi-1.1.1.crate) | Linux | MIT | README 1336 + 31 | `66b7e2430c6dff6a955451e2cfc438f09cea1965a9d6f87f7e3b90decc014099` |
| [foldhash 0.1.5](https://static.crates.io/crates/foldhash/foldhash-0.1.5.crate) | Linux | Zlib | README 14721 + 324 | `d9c4f5dac5e15c24eb999c26181a6ca40b39fe946cbe4c263c7209467bc83af2` |
| [foldhash 0.2.0](https://static.crates.io/crates/foldhash/foldhash-0.2.0.crate) | All four | Zlib | README 14721 + 324 | `77ce24cb58228fbb8aa041425bb1050850ac19177686ea6e0f41a70416f56fdb` |
| [gethostname 1.1.0](https://static.crates.io/crates/gethostname/gethostname-1.1.0.crate) | Linux | Apache-2.0 | README 508 + 584, lib 0 + 52 and 53 + 178 | `1bd49230192a3797a9a4d6abe9b3eed6f7fa4c8a8a4947977c6f80025f92cbd8` |
| [http-body 1.1.0](https://static.crates.io/crates/http-body/http-body-1.1.0.crate) | All four | MIT | README 660 + 277 | `ca2a8f2913ee65f60facd6a5905613afaa448497a0230cc41ce022d93290bc2c` |
| [ordered-float 5.5.1](https://static.crates.io/crates/ordered-float/ordered-float-5.5.1.crate) | All four | MIT | README 1812 + 16 | `7f59006ce1e204c30956638535b74d317bca99477b9356dfaec54c37f6f600ab` |
| [slab 0.4.12](https://static.crates.io/crates/slab/slab-0.4.12.crate) | All four | MIT | README 873 + 272 | `0c790de23124f9ab44544d7ac05d60440adc586479ce501c1d6d7da3cd8c9cf5` |
| [subtle 2.6.1](https://static.crates.io/crates/subtle/subtle-2.6.1.crate) | All four | BSD-3-Clause | lib 0 + 319 | `13c2bddecc57b384dee18652358fb23172facb8a2c51ccc10d74c157bdea3292` |
| [sync_wrapper 1.0.2](https://static.crates.io/crates/sync_wrapper/sync_wrapper-1.0.2.crate) | All four | Apache-2.0 | lib 0 + 592 | `0bf256ce5efdfa370213c1dabab5935a12e49f2c58d15e9eac2870d3b4f27263` |
| [tokio-macros 2.7.2](https://static.crates.io/crates/tokio-macros/tokio-macros-2.7.2.crate) | All four | MIT | README 54 + 271 | `78773a2a397f451582ce068015985c33193cf6dea8b74d2a639fe457b2f07b0e` |
| [tower-layer 0.3.3](https://static.crates.io/crates/tower-layer/tower-layer-0.3.3.crate) | All four | MIT | README 1474 + 311 | `121c2a6cda46980bb0fcd1647ffaf6cd3fc79a013de288782836f6df9c48780e` |
| [tower-service 0.3.3](https://static.crates.io/crates/tower-service/tower-service-0.3.3.crate) | All four | MIT | README 1989 + 271 | `8df9b6e13f2d32c91b9bd719c00d1958837bc7dec474d94952798cc8e69eeec3` |
| [tracing-attributes 0.1.31](https://static.crates.io/crates/tracing-attributes/tracing-attributes-0.1.31.crate) | Linux | MIT | README 2881 + 271 | `7490cfa5ec963746568740651ac6781f701c9c5ea257c58e057f3ba8cf69e8da` |
| [want 0.3.2](https://static.crates.io/crates/want/want-0.3.2.crate) | All four | MIT | README 851 + 78 | `ec4cdd0dd910afe868b7ef477227d8d538b46b3075031afee8a9f2acb0a2ed0b` |
| [zbus-lockstep-macros 0.5.2](https://static.crates.io/crates/zbus-lockstep-macros/zbus-lockstep-macros-0.5.2.crate) | Linux | MIT | README 2395 + 16 | `10da05367f3a7b7553c8cdf8fa91aee6b64afebe32b51c95177957efc47ca3a0` |

- **MIT.** I compared the permission, condition and disclaimer with
  [SPDX MIT](https://spdx.org/licenses/MIT.html) and the project’s
  [MIT reference](../../rust/audit/notices/accesskit-MIT), SHA-256
  `23f18e03dc49df91622fe2a76176497404e46ced8a715d9d2b67a7446571cca3`.
  The complete `LICENSE-MIT` matches it in `endi` and `zbus-lockstep-macros`.
  In `http-body`, `ordered-float`, `slab`, both Tower crates and
  `tracing-attributes` the body after the copyright heading matches exactly.
  Both `calloop-wayland-source` versions, `tokio-macros` and `want` have
  the same body after whitespace normalization. Preserve every original
  heading, including both credits in `tokio-macros`. The two Calloop
  headers explicitly name MIT. The other excerpts identify MIT, sometimes
  with contribution terms or a documentation link. The `http-body` archive
  records a dirty Git tree, so its checked archive is the source reference.
- **Zlib.** Both `foldhash` releases carry Orson Peters’ 2024 notice with
  the three [Zlib restrictions](https://spdx.org/licenses/Zlib.html).
  Both original `LICENSE` files have SHA-256
  `b1181a40b2a7b25cf66fd01481713bc1005df082c53ef73e851e55071b102744`.
  The identical README range explains how folded multiplication works.
  It adds no licensing condition.
- **Apache-2.0.** The `sync_wrapper` source header credits Actyx AG and
  specifies Apache-2.0. The `LICENSE` text matches the
  [Apache reference](../../rust/audit/notices/accesskit-Apache-2.0)
  through the end of the conditions after whitespace normalization.
  The [application appendix](https://www.apache.org/licenses/LICENSE-2.0)
  is absent. The archive has no separate NOTICE file.
  The three `gethostname` ranges credit Sebastian Wiesner and identify
  the same license. Its complete text matches the [egui Apache
  reference](../../rust/audit/notices/egui-Apache-2.0) after whitespace normalization.
  All eight `accesskit_winit` source headers explicitly reference Apache-2.0.
  Its [upstream Cargo manifest](https://github.com/AccessKit/accesskit/blob/f3026222559c7f5f46d8f25cb7404de68eb149f0/adapters/winit/Cargo.toml)
  matched `Cargo.toml.orig`. The [upstream license](https://github.com/AccessKit/accesskit/blob/f3026222559c7f5f46d8f25cb7404de68eb149f0/LICENSE-APACHE)
  matched the repository supplement. Keep the [family notices](rw02-gui-dependencies.md#locked-assessment-and-additional-rights-holders)
  for MIT and Chromium BSD alongside the adapter-specific evidence.
- **BSD-3-Clause.** The `subtle` header credits the authors and points to
  `LICENSE`, SHA-256 `d1fc1bc0d155df60b2e7705b6b2ae02a05c96f948e1cec6e2fb86360b09f346b`.
  It contains the [three conditions and disclaimer](https://spdx.org/licenses/BSD-3-Clause.html).
  Preserve both date ranges and the header. The README and library docs
  credit prior optimization strategies. I found no separate license for
  those references in the crate.

## Verify the two inventories

The 18-key digest matched in all applicable rows across both revisions.
Its SHA-256 is
`965adac9a43fbdd54fbb56829189ab7a450f4b4425bebfd6a8ad47c1dc6312ee`.
For each entry require one [manifest row hash](../../tools/rust-qa/prototype/offline/notice-inventory.md)
across the listed targets. Sort by Cargo key. Hash UTF-8 lines containing
the key (for example `endi v1.1.1`), two ASCII spaces, the lowercase row
SHA-256 and LF. Recheck the archive, compiler tree, notice bytes and
source ranges separately. A changed row requires a fresh comparison.
The source identifications here do not change any package metadata.
The complete manifest hashes differ between revisions. The manifests
also record the programs, local workspace packages and revision.

The later change at `2f93e483` adds [six upstream files for four Rust ports
and adaptations](rw02-combined-notices.md#upstream-notices-for-four-rust-ports-and-adaptations),
including the `zmij` and `simd-adler32` evidence below. Both sets of
archives reviewed here predate that change. Check those additions on
the next packaged revision.

## Remaining single-range cases

See the [later package and source comparison](cargo-source-history-1782c07f.md)
for the two code adaptations. The [updated notice inventory](cargo-notice-review-shared-07.md#repeat-comparison-at-1782c07f)
records the subsequent changes in the four packaged sets.

| Package | Evidence to resolve before a package conclusion |
| --- | --- |
| `http-body-util 0.1.5` | `src/either.rs` embeds an altered `pin-project-lite` expansion. Its lockfile lists 0.2.17. Establish the version actually used to generate the retained source. |
| `icu_provider 2.4.0` | `src/marker.rs` at 8622 + 630 names the Rust Project Developers and offers Apache-2.0 or MIT for an adaptation of `rustc-hash`. Review that grant and the Wiktionary data reference in `src/hello_world.rs` separately from Unicode-3.0. |
| `os_pipe 1.2.3` | `src/unix.rs` at 127 + 347 identifies code copied from `nix` without identifying a revision. Trace the source and its original credit. |
| `simd-adler32 0.3.10` | `src/imp/neon.rs` at 1895 + 143 and the [port commit](https://github.com/mcountryman/simd-adler32/commit/4da31967b33b8aabf0e2a7b33f9ce0ad474017a2) identify a conversion from Chromium. The [C header](https://github.com/chromium/chromium/blob/52183f9e99a61056f9b78535f53d256f1516f2a0/third_party/zlib/adler32_simd.c#L1-L5) names the 2017 Chromium authors and the [root BSD license](https://github.com/chromium/chromium/blob/52183f9e99a61056f9b78535f53d256f1516f2a0/LICENSE). That comparison predates the port. The Rust file links to a moving branch. Confirm the original revision and preserve its credit separately from AccessKit. |
| `zbus-lockstep 0.5.2` | The README names a fork of `zbus-xml-match` outside its 16-byte MIT excerpt. The [upstream manifest](https://github.com/TTWNO/zbus-xml-match/blob/a9503a385078a533e74b6940fd8f2825b32b91c3/Cargo.toml) has no license field. Establish provenance for the inherited code. |
| `zmij 1.0.23` | The [Rust README](https://github.com/dtolnay/zmij/blob/7b7cc48b58028e8af7be87e94c0c1c8936f1a57c/README.md#L11-L14) identifies a line-by-line port. The [upstream MIT license](https://github.com/vitaut/zmij/blob/b32688a1849d1b8f092c1740c61a6b05ea4679ae/LICENSE) credits Victor Zverovich, 2025. Its SHA-256 is `a69b36adb8d116376bcd580772fa45f08fffecc17833cb9822532f4e4f5ec372`. The control's four notice ZIPs lack the name and upstream reference. Preserve the original license and source credit. |

## Two additional multi-range checks

These two packages remain open. I separately matched eight more rows and
32 notice occurrences in the four `982ec3a9` archives to their original
sources. The two-key digest using the method above is
`380119d76bc863d426bc2a9e5ce7c51b69679b40828faea305734cf554228976`.

- [cfg_aliases 0.2.2](https://static.crates.io/crates/cfg_aliases/cfg_aliases-0.2.2.crate)
  has SHA-256 `f079e83a288787bcd14a6aea84cee5c87a67c5a3e660c30f557a3d24761b3527`.
  Its `LICENSE` and the Tectonic terms in `NOTICES.md` match the MIT body
  after normalizing whitespace and quotation marks. The excerpts at
  `README.md` 3342 + 855 and `src/lib.rs` 4694 + 587 identify the parser
  adaptation. Lines 166–298 in the [cited documentation](https://docs.rs/tectonic_cfg_support/0.0.1/src/tectonic_cfg_support/lib.rs.html#166-298)
  match the [pinned source](https://github.com/tectonic-typesetting/tectonic/blob/f2439b936470ad27bdf92882064bc4702ee01899/cfg_support/src/lib.rs#L166-L298).
  Both carry the same [74-byte MIT header](https://github.com/tectonic-typesetting/tectonic/blob/f2439b936470ad27bdf92882064bc4702ee01899/cfg_support/src/lib.rs#L1-L2)
  with SHA-256 `9b91ad9c3919a71788ecd6f56a7376b46f34790c2f6d5b7be9f08c73e8854582`.
  All four notice archives lack the 2019 Tectonic Project copyright line.
  Keep the original header alongside the existing MIT terms.
- [untrusted 0.9.0](https://static.crates.io/crates/untrusted/untrusted-0.9.0.crate)
  has SHA-256 `8ecb6da28b8a351d773b68d5825ac39017e680750f980f3a1a85cd8dd28a47c1`.
  Six headers in two shell scripts, three Rust library files and one test
  share the permission and disclaimer in `LICENSE.txt` after stripping
  comment markers and normalizing whitespace. Preserve Brian Smith's
  distinct years. Both manifests declare ISC. The disclaimer uses the
  plural authors and verb in place of the singular form in the
  [SPDX ISC template](https://spdx.org/licenses/ISC.html). Review this
  variant before concluding an exact match.

Seven other small records remain open, including `tracing-core` with
`src/spin/LICENSE` and an adaptation of `once_cell` in `src/lazy.rs`.
Another 238 records lie outside this pass.
