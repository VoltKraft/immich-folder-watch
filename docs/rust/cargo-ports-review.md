# Source decisions for Rust ports and adaptations

These decisions concern the [07e3a7ef sources](cargo-notice-review-07e3a7ef.md).
They cover 19 of the 25 archives examined here. Keep the six unresolved
items below and the separate zbus-lockstep history open. This review
does not assign licenses to complete binaries. Additional grants in
the table concern specific source material, including documentation
and tests. An exact match to a version establishes a source for the
terms without proving when it was copied.

## Selected grants

For each row, the permission and disclaimer paragraphs in the primary
grant match the [MIT reference](../../rust/audit/notices/accesskit-MIT)
after folding whitespace. Each primary file matched the notice digest
in the four-target worksheet on the applicable platforms. Preserve all
original credits. Include the [additional notices](../../rust/audit/notices/ports-supplement.md)
and the [GPL version 3 text](../../tools/rust-qa/storage-faults/windows-image/COPYING.dosfstools)
when preparing the next notice set. The originals are unchanged.

| Archive | Source selection | Primary grant | SHA-256 |
| --- | --- | --- | --- |
| `allocator-api2 v0.2.21` | MIT | `LICENSE-MIT` | `683d7910e743518b0e34f1186f92494becacb047c7b6bf616c96772180fef923` |
| `calloop v0.14.5` | MIT | `LICENSE.txt` | `43b32313e937c8721c9d17ee9bf60699a6402b4b7c2cb6ac1bee0ffcaa4b4e5e` |
| `emath v0.37.0` | MIT AND Unlicense | `rust/audit/notices/egui-MIT` | `e73ce90f54750be8672c02be0743fe47530e6f251e066f0ee2869b59eb297af5` |
| `fearless_simd v0.4.1` | MIT | `LICENSE-MIT` | `b97b65636e5b9ef369943878ac74335ba1c55c1cb6adbf1e2c293c624248d693` |
| `http-body-util v0.1.5` | MIT | `LICENSE` | `23169fe34a5fbcdd3f3862e78fb9b6fccd5f02a6dc6f732547005d45631ce71c` |
| `miniz_oxide v0.9.1` | MIT AND Zlib | `LICENSE-MIT.md` | `b63fbc4a50860e98e7b2aa7804ded1db5cbc3aff9193adaff57a6931bf7c4b4c` |
| `nom v8.0.0` | MIT AND GPL-3.0-or-later | `LICENSE` | `df9761775871bdef83bee530e60050f7e54b1105350d6884eb0fb4f46c2f9405` |
| `os_pipe v1.2.3` | MIT | `LICENSE` | `7d8fae84b431384b68627d0f9b3b1245fcf9f46f6c0e3dc902e9dce64edd1967` |
| `rand v0.10.4` | MIT AND LicenseRef-xoshiro-permission | `LICENSE-MIT` | `8f6fa277c67e6ea590466f04c3fe82cb509f0864fe470643e5570de9514a9b11` |
| `renderdoc-sys v1.1.0` | MIT | `LICENSE-MIT` | `19b30a45b0cd0bcca8037f3d0dc3421eaf95327a17cad11964fb8179b4fc4832` |
| `sha2 v0.11.1` | MIT AND Apache-2.0 | `LICENSE-MIT` | `47d7069beb7d6ac7b9acd1039986e73443f24234f41074da099d6f994ac9ad19` |
| `simd-adler32 v0.3.10` | MIT AND BSD-3-Clause | `LICENSE.md` | `3a219298ac11a56ea9a6d2120044824d6f01aeb034955e7af7bc16858527deea` |
| `simdutf8 v0.1.5` | MIT AND Apache-2.0 | `LICENSE-MIT` | `e3a9fe34e3e7a50316060351f37187a3f546bce95496156754b601a5fa71b76e` |
| `tower v0.5.3` | MIT AND Apache-2.0 | `LICENSE` | `ebe5ef63511595f1344e2d5cfa636d973292adc0eec1f0ad45fae9f0851ab1d4` |
| `tracing v0.1.44` | MIT | `LICENSE` | `63e71662fa4b2a2c3a26f570f037eb95bb1f85397f3cd8076caed2f026a6d100` |
| `wgpu-types v30.0.2` | MIT | `LICENSE.MIT` | `a9f6ee0bd50f5ab79fb8c25e3f33afb27126f034af4ba5909c7a0967058659e6` |
| `winnow v1.0.5` | MIT AND GPL-3.0-or-later | `LICENSE-MIT` | `8c3b93199df0ab874cdf0c6a94f0a0dc3423fe41f1cafb62b8bd7b1deb277aef` |
| `wl-clipboard-rs v0.9.5` | MIT AND GPL-3.0-or-later | `LICENSE-MIT` | `959c7ac3b8afde864f7a7448ac16f29b2b83350b7eccbf77fb781c3999aa6848` |
| `xkbcommon-dl v0.4.2` | MIT AND LicenseRef-xkbcommon-header | `LICENSE` | `d039de8032a9a8856a6be89cea3e5d12fdd82306ab7c94d74e6deab2460651c5` |

## GPL material in documentation and clipboard code

The **nom** float recipe in `doc/nom_recipes.md` and **winnow**'s
`src/_topic/language.rs` both credit Valentin Lorentz. The
[Python parser](https://github.com/ProgVal/rust-python-parser/blob/794efe04396d7c11bfa64072fea5a79454408d8a/src/numbers.rs#L37-L67)
has the same three cases, including the two later comments and sample
numbers. Both recipes change the first example, parser combinators
and result type. The [manifest](https://github.com/ProgVal/rust-python-parser/blob/794efe04396d7c11bfa64072fea5a79454408d8a/Cargo.toml)
specifies GPL-3.0+. The [original license](https://github.com/ProgVal/rust-python-parser/blob/794efe04396d7c11bfa64072fea5a79454408d8a/LICENSE)
matches the checked-in GPL text byte for byte. nom includes the recipe
under documentation, doctest or docsrs conditions at `src/lib.rs:459`.
winnow gates the module on `unstable-doc`. Preserve the GPL choice for
these adaptations in source and generated documentation. Separately
retain Geoffroy Couprie's MIT notice for the fork. The
[nom 7.1.3](https://static.crates.io/crates/nom/nom-7.1.3.crate)
and 8.0.0 notices match. The character boundary helper at
`winnow/src/error.rs:1311` matches [Rust 1.82.0](https://github.com/rust-lang/rust/blob/1.82.0/library/core/src/num/mod.rs#L1080-L1083)
after changing the receiver to a byte argument. Select its MIT alternative.

For **wl-clipboard-rs**, apply GPL-3.0-or-later conservatively to the
[adapted classification logic](cargo-notice-review-shared-02.md#linux-clipboard-sources).
The [original classifier](https://github.com/bugaevc/wl-clipboard/blob/e8082035dafe0241739d7f7d16f7ecfd2ce06172/src/util/string.c#L1-L55)
and its Rust counterpart share ten tests. Rust drops the SSH and PGP
special cases. The header matches the packaged credit. The original
COPYING equals the GPL text here plus one LF. The separate test macro
matches wayland-rs after a path substitution. Keep Victor Berger's
MIT text with it. Linux x64 retained text from this crate. The linker
record alone cannot prove retention of this particular helper.

For these three archives the selection covers the source components
even if a shorter implementation might have no protectable expression.
It preserves the MIT grants on independent code. Under
[GPLv3 §13](https://www.gnu.org/licenses/gpl-3.0.html#section13) and
[AGPLv3 §13](../../LICENSE), the two licenses explicitly allow
combination. Retain the respective terms and apply the AGPL network
requirements to the combination. Before distributing, verify prominent
change notices and dates, full license texts, Corresponding Source
and any required installation information under §§4–6. Inspect actual
copies, including documentation. If this path is unsuitable, obtain
specific alternative permission or replace the adaptations and rebuild.
No exception, relicensing or fulfillment of those conditions is assumed.

## Rust and MIT comparisons

The following counts use Python's `difflib.SequenceMatcher` on lists
of stripped nonempty lines with `autojunk=False`. They report source
comparisons, independently of compiler retention.

- **allocator-api2** describes a nearly verbatim Rust copy. Compared
  with [Rust 1.69.0 alloc](https://github.com/rust-lang/rust/tree/1.69.0/library/alloc/src),
  the longest exact runs in `boxed.rs`, `vec/mod.rs`, `raw_vec.rs`,
  `slice.rs`, `vec/into_iter.rs` and `vec/drain.rs` measure 145, 211,
  25, 21, 20 and 42 lines. Its MIT file matches the
  [upstream text](https://github.com/rust-lang/rust/blob/1.69.0/LICENSE-MIT)
  after normalizing CRLF.
- **wgpu-types** names the Rust library in `src/write_only.rs`.
  The bounds explanation for `split_at_checked` and its checked
  split follow [Rust's slice implementation](https://github.com/rust-lang/rust/blob/1.86.0/library/core/src/slice/mod.rs).
  The adaptation returns the original slice on error. Keep the
  [Rust Project Contributors notice](https://github.com/rust-lang/rust/blob/1.86.0/LICENSE-MIT)
  with the gfx-rs notice.
- **os_pipe** and **http-body-util** have [history and donor comparisons](cargo-source-history-1782c07f.md).
  The nix 0.14 and 0.15 fallback licenses match. Keep Carl Lerche's
  and the nix-rust Authors' text for the conditional fallback. The
  possible pin-project-lite 0.2 releases through the date of the
  expansion agree on the MIT file. Use that grant for the edited
  projection and retain both explanatory comments in `src/either.rs`.
  The precise compiler input for the old expansion remains unknown.
- **calloop** adapts the Signal macro in
  [async-signal 0.2.14](https://static.crates.io/crates/async-signal/async-signal-0.2.14.crate)
  and its rustix reference. The definition and invocation in
  `src/sources/signals.rs` use nix conversion and preserve the
  rustix citation. Keep the [rustix MIT choice and copyright](cargo-license-decisions.md#sixth-review-of-ten-archives).
- **fearless_simd** adapts the delegate macro in
  [pulp 0.18.22](https://static.crates.io/crates/pulp/pulp-0.18.22.crate).
  Seven consecutive lines in `src/impl_macros.rs` match
  `src/core_arch/mod.rs`, including optional unsafe lifetimes and
  const generic parameters. The new macro adds a documentation prefix.
  The example names the WithSimd idea. Retain sarah's 2021 MIT file.
- **tracing** explicitly cites [log 0.4.10](https://github.com/rust-lang/log/blob/0.4.10/src/lib.rs#L49-L73)
  for its README example. It changes the yak and razor logging example
  to span and event instrumentation. The archive and tag have the same
  [Rust Project Developers MIT text](https://github.com/rust-lang/log/blob/0.4.10/LICENSE-MIT).
- **emath** names [AHEasing](https://github.com/warrenm/AHEasing/blob/82d85f7183e207bf4405d427a723a8a85406ddf4/AHEasing/easing.c#L253-L306).
  Its cubic-minus-sine back curve and four bounce intervals agree
  with that source under the [Unlicense](https://github.com/warrenm/AHEasing/blob/82d85f7183e207bf4405d427a723a8a85406ddf4/UNLICENSE).
  The linked easings.net examples use different back constants and
  bounce formulas. Keep the [ordered-float MIT notice](https://github.com/reem/rust-ordered-float/blob/1841f0541ea0e56779cbac03de2705149e020675/LICENSE-MIT)
  for the cited zero normalization.
- **renderdoc-sys** has a [dated binding comparison](cargo-notice-review-shared-02.md#generated-renderdoc-bindings-on-all-four-targets).
  The complete set of 101 enum entries and 32 pointer names agrees
  with the last upstream header before the binding update. Its
  [MIT header](cargo-notice-upstreams.md#renderdoc-sys-110) matched
  all four new inventories. Preserve both Kalderon's and Karlsson's
  notices. This does not identify a unique generator checkout or
  authorize distribution of RenderDoc itself.
- **xkbcommon-dl** credits wayland-kbd. Against
  [wayland-kbd 0.13.1](https://static.crates.io/crates/wayland-kbd/wayland-kbd-0.13.1.crate)
  `src/ffi/mod.rs`, the current `src/lib.rs` matches 160 lines with a
  maximum run of 24. Key symbols now come from xkeysym. Retain Victor
  Berger's MIT text and Ran Benita's 2013 notice from the
  [Compose](https://github.com/xkbcommon/libxkbcommon/blob/xkbcommon-1.6.0/include/xkbcommon/xkbcommon-compose.h)
  and [X11](https://github.com/xkbcommon/libxkbcommon/blob/xkbcommon-1.6.0/include/xkbcommon/xkbcommon-x11.h)
  headers. `LicenseRef-xkbcommon-header` denotes the exact
  [three permission blocks](../../rust/audit/notices/xkbcommon-dl-0.4.2-libxkbcommon-header).
  Include them in supporting documentation and respect restrictions
  on advertising with author, institution or Silicon Graphics names.

## Ports with additional terms

- **miniz_oxide** includes the MIT credits from
  [miniz 2.1.0](https://github.com/richgel999/miniz/blob/2.1.0/LICENSE).
  Keep Frommi and oyvindln's additional credits. The Rust inflate
  coverage tests starting at `src/inflate/core.rs:2250` adapt
  [Mark Adler's tests](https://github.com/zlib-ng/zlib-ng/blob/2.2.2/test/infcover.c#L582-L608).
  The invalid raw length, empty block, invalid type and stored block
  vectors agree. The comments identify a port and note changed error
  handling. Keep the 2011 and 2016 test header and
  [Zlib notice](https://github.com/zlib-ng/zlib-ng/blob/2.2.2/zlib.h.in#L3-L22).
  Preserve the notice, identify altered sources and avoid attributing
  the Rust port to the original authors.
- **simd-adler32** identifies Chromium's zlib. The [NEON branch](https://github.com/chromium/chromium/blob/52183f9e99a61056f9b78535f53d256f1516f2a0/third_party/zlib/adler32_simd.c#L199-L317)
  corresponds to `src/imp/neon.rs:76–148`. Both have four named column
  sums, the same low and high lane ordering and eight weighted
  accumulations. Rust uses a chunk iterator. Keep the
  [2017 and 2015 notices](rw02-combined-notices.md#upstream-notices-for-four-rust-ports-and-adaptations)
  with the BSD-3-Clause conditions in source and binary documentation.
  Do not use the Google or contributor names for endorsement.
- **rand**'s `src/distr/utils.rs` credits compiler-rt. The helper is
  [__mulddi3 in multi3.c](https://github.com/llvm/llvm-project/blob/llvmorg-7.0.0/compiler-rt/lib/builtins/multi3.c#L18-L41).
  The order of the half-word operations agrees. A 38-line run including
  the citation and translation already occurs in
  [Rand 0.6.0](https://static.crates.io/crates/rand/rand-0.6.0.crate),
  `src/distributions/utils.rs`. Retain the
  [2018 compiler-rt MIT alternative](https://github.com/llvm/llvm-project/blob/llvmorg-7.0.0/compiler-rt/LICENSE.TXT#L57-L76).
  The two reference sources for [xoshiro128++](https://prng.di.unimi.it/xoshiro128plusplus.c)
  and [xoshiro256++](https://prng.di.unimi.it/xoshiro256plusplus.c)
  have identical 16-line headers. `LicenseRef-xoshiro-permission`
  denotes that complete header in the supplement, with both a dedication
  and an explicit fallback permission. Preserve the Rand and Rust
  developer notices separately.

For the next three entries, include the full
[Apache 2.0 terms](https://www.apache.org/licenses/LICENSE-2.0.txt).
Preserve copyright and attribution notices, retain applicable NOTICE
text and check the actual modified files for prominent statements of
changes before distributing sources. The supplement alone does not
demonstrate compliance with section 4.

- **tower** credits [Finagle](https://github.com/twitter/finagle/blob/9cc08d15216497bb03a1cafda96b7266cfbbcff1/finagle-core/src/main/scala/com/twitter/finagle/loadbalancer/PeakEwma.scala).
  The Rust estimator preserves the asymmetric latency treatment.
  The original LICENSE and NOTICE match the repository supplements.
  Also retain Rand's MIT and COPYRIGHT files. Both match the
  [sampler revision](https://github.com/rust-random/rand/blob/b73640705d6714509f8ceccc49e8df996fa19f51/src/seq/index.rs#L375-L411)
  and Rand 0.10.4. The balance-only sampler specializes to two draws.
  The [float helper](https://github.com/rust-random/rand/blob/b73640705d6714509f8ceccc49e8df996fa19f51/src/distributions/float.rs#L105-L119)
  and the current Rand source use the same precision, scale and shift
  as tower's scalar `next_f64`.
- **sha2** credits Mbed TLS in both AArch64 files. The
  [SHA-256](https://github.com/Mbed-TLS/mbedtls/blob/v3.6.1/library/sha256.c)
  and [SHA-512](https://github.com/Mbed-TLS/mbedtls/blob/v3.6.1/library/sha512.c)
  sources match their v3.6.4 counterparts byte for byte. The Rust
  adaptations share 31 and 82 stripped nonempty lines with them,
  respectively. Both upstream headers credit The Mbed TLS Contributors
  and explicitly offer Apache-2.0 or GPL-2.0-or-later. Select Apache-2.0
  for both adaptations alongside the Rust MIT grant.
- **simdutf8** identifies simd-json and simdjson. The flag layout and
  lookup order in `src/implementation/algorithm.rs` correspond to
  [simd-json 0.4.3](https://static.crates.io/crates/simd-json/simd-json-0.4.3.crate)
  `src/avx2/utf8check.rs` and the [simdjson lookup implementation](https://github.com/simdjson/simdjson/blob/v0.9.7/src/generic/stage1/utf8_lookup4_algorithm.h).
  Choose Apache-2.0 for both upstream layers. Preserve the
  [simdjson author list](https://github.com/simdjson/simdjson/blob/v0.9.7/AUTHORS)
  and use the [complete upstream license](https://github.com/simdjson/simdjson/blob/v0.9.7/LICENSE)
  with its appendix. The archive's `LICENSE-Apache` stops after the terms.

## Remaining questions

- **arboard**. The Rust Windows helper is documented in the
  [earlier review](cargo-license-decisions.md#evidence-still-needed-for-94-source-decisions).
  Resolve the clipboard fork against the actual earlier code and
  compare the Linux Latin-1 conversion with the referenced answer
  revision and reuse terms.
- **chacha20**. The [Crypto++ source header](https://github.com/weidai11/cryptopp/blob/CRYPTOPP_8_9_0/chacha_simd.cpp#L1-L15)
  identifies Jack Lloyd and Jeffrey Walton and states public domain.
  Verify the scope of the OpenSSL and floodyberry references in the
  architecture-specific files independently.
- **eframe**. The [home directory adaptation](https://github.com/rust-lang/cargo/blob/6e11c77384989726bb4f412a0e23b59c27222c34/crates/home/src/windows.rs#L19-L37)
  has a matching MIT route. The crate license link points to Cargo's
  MIT text. Compare the separate macOS icon code with both answer
  histories linked in `src/native/app_icon.rs` even though neither
  candidate platform runs it.
- **parking_lot**. Distinguish algorithm references from copied code
  for Boost's upgrade mutex in `src/raw_rwlock.rs` and WebKit's
  integration test in `src/condvar.rs`. Preserve the existing
  Amanieu d'Antras and Rust credits.
- **rustls-platform-verifier**. The README acknowledges Chromium's
  Windows and Android verifier implementations. Identify the predecessor
  versions and accompanying notices on each platform.
- **serde_json**. The module header expressly grants MIT or Apache
  2.0 for Alexander Huszagh's lexical subset. Compare the tests against
  the strtod, Exploring Binary and issue examples before assigning
  the entire archive. Identify data-only cases separately.
