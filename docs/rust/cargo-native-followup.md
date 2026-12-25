# Follow-up on the seven native sources at 07e3a7ef

These decisions extend the [first review](cargo-native-review.md#seven-remaining-sources).
Each digest identifies the original Cargo archive. Keep the primary
grant, the original source notices and the [supplement](../../rust/audit/notices/native-followup.md)
together. A combined expression records terms for separate parts.
It does not establish which parts survived linking or authorize a release.

| Cargo key | Combined source decision | Primary grant | Original archive SHA-256 |
| --- | --- | --- | --- |
| `getrandom v0.2.17` | MIT | `LICENSE-MIT` | `ff2abc00be7fca6ebc474524697ae276ad847ad0a6b3faa4bcb027e9a4614ad0` |
| `getrandom v0.3.4` | MIT | `LICENSE-MIT` | `899def5c37c4fd7b2664648c28120ecec138e4d395b459e5ca34f9cce2dd77fd` |
| `getrandom v0.4.3` | MIT | `LICENSE-MIT` | `300e883d756b2e4ec94e02791f39b04b522276138852cfc41d9fb7e904106099` |
| `libsqlite3-sys v0.40.0` | MIT AND blessing AND LicenseRef-Fossil-BSD2 AND BSD-3-Clause | `LICENSE` | `b06e69070b7e12262b0cd90832f0a7396f142a2b330181255562decf9f0c6215` |

## getrandom and the Linux citation

The Rust comments explicitly credit Linux. Joe Richey's
[design note](https://github.com/rust-random/getrandom/issues/228#issuecomment-1407391965)
and [pull request](https://github.com/rust-random/getrandom/pull/335)
identify [the planned comparison](https://github.com/torvalds/linux/blob/5af6ce7049365952f7f023155234fe091693ead1/arch/x86/kernel/cpu/rdrand.c)
and [the reviewed comparison](https://github.com/torvalds/linux/blob/9f266ccaa2f5228bfe67ad58a94ca4e0109b954a/arch/x86/kernel/cpu/rdrand.c).
The two files are identical at SHA-256
`df76435ba6b1b9def717c8d9d7192a7aa9a614a6cd610d2ca26b0871adfb2f8d`.
The C file carries Intel's GPL-2.0-only header. The
[2019 change](https://github.com/torvalds/linux/commit/7879fc4bdc7506d37bd67b6fc29442c53c06dfda)
identifies the added test.

- The [Rust parent](https://github.com/rust-random/getrandom/blob/c4f7f45351d959c49f770de934776eb36fe62921/src/rdrand.rs)
  already had the Option wrapper and feature probe. Compare
  [the new Rust function](https://github.com/rust-random/getrandom/blob/82c3cb890175b37644a5259d2f91d30770ba5af3/src/rdrand.rs#L48-L63),
  [the merged file](https://github.com/rust-random/getrandom/blob/8e46d0c055ea54ed01cba270474ec30a7ea53ac8/src/rdrand.rs)
  and all three archives at `src/rdrand.rs` or `src/backends/rdrand.rs`.
- Both use eight observations, compare successive values and call
  the preceding one `prev`. The C routine counts changes after the
  first observation, sets a shared failure flag, changes CPU capabilities
  and logs a message. The separate Rust predicate matches Option values,
  counts repeats starting with an all-ones sentinel, returns immediately
  on absence and returns a Boolean. The first two archives spell the
  sentinel `!0`, the third uses `Word::MAX`. The additional
  [AMD references](https://github.com/torvalds/linux/blob/5af6ce7049365952f7f023155234fe091693ead1/arch/x86/kernel/cpu/amd.c#L832-L860)
  call a kernel helper from two family-specific initializers. Rust
  instead decodes the vendor and family in the feature probe.
- The common elements identify the test idea and short conventional
  names. Comparison found no carried-over statements, distinctive
  structure, comments or message text. As a secondary check, remove
  whitespace from each line and compare sets of lines at least 12
  characters long. The C file shared none with the introducing Rust
  file or any of the three archived implementations. This check alone
  could miss a translation. The source decision rests on the different
  implementations and the [Rust grant at introduction](https://github.com/rust-random/getrandom/blob/82c3cb890175b37644a5259d2f91d30770ba5af3/LICENSE-MIT)
  together with each archive's MIT option. Preserve the Linux citation.
  This decision grants no rights to copy the kernel code. Reopen it if
  evidence of such copying emerges.

## Other getrandom sources

- In 0.2.17, `src/js.rs` credits browser-or-node. Compare the
  [May 2021 change](https://github.com/rust-random/getrandom/commit/120a1d7f4796356a1f60cd84bd7a0ceafbac9d0e)
  with `package/src/index.js` in [1.3.0](https://registry.npmjs.org/browser-or-node/-/browser-or-node-1.3.0.tgz)
  at `95e186f24886ea0a9ed04e93f5e81abbcd6befb7bd99169a7eae9f46676a734e`.
  This was the then-current [npm version](https://registry.npmjs.org/browser-or-node).
  Its SHA-512 matched the registry integrity field. Both check
  `process.versions.node`. Keep Dineshkumar Pandiyan's MIT grant.
  The weak lookup in `src/util_libc.rs` references [Rust 1.61](https://github.com/rust-lang/rust/blob/1.61.0/library/std/src/sys/unix/weak.rs#L84).
- The two later versions credit [wasi 0.11.0+wasi-snapshot-preview1](https://static.crates.io/crates/wasi/wasi-0.11.0+wasi-snapshot-preview1.crate)
  at `9c8d87e72b64a3b4db28d11ce29237c246188f4f51057d65a7eab63b7987e423`
  for the import declaration in `src/backends/wasi_p1.rs`.
  [The raw Linux backend](https://github.com/rust-random/getrandom/pull/572)
  credits rustix and linux-raw-sys without versions. Compare the
  architecture-specific syscall wrappers and numbers in the
  [reviewed originals](cargo-native-review.md) 0.38.44 and 0.4.15.
  The shared inputs concern the calling convention and registers.
  Neither the vDSO parser nor policy documents appear in the backend.
  These are comparison versions, without an assertion of exact ancestry.
  Both grants, the WASI grant and [Rust's MIT text](https://github.com/rust-lang/rust/blob/1.61.0/LICENSE-MIT)
  are byte-identical at `23f18e03dc49df91622fe2a76176497404e46ced8a715d9d2b67a7446571cca3`.

## Desktop build scope

Replay the [original archives](cargo-notice-review-07e3a7ef.md#offline-replay).
In the portable compiler JSON, filter `compilerUnits` to library
units named getrandom. Ten records match. For both x86_64 and aarch64,
`rustc --print cfg --target TRIPLE` confirms the OS and architecture.
Apply `src/lib.rs` for 0.2.17 and `src/backends.rs` for the other two.
The reviewed build scripts set no `getrandom_backend` override.

| Target suffix | Editor | Worker | Expected module for these units |
| --- | --- | --- | --- |
| `-unknown-linux-gnu` | 0.3.4 | 0.2.17 and 0.4.3 | `linux_android_with_fallback` |
| `-pc-windows-msvc` | No getrandom library | 0.2.17 and 0.4.3 | `windows` |

The first two versions have no features in those records. Version
0.4.3 has `std` and `sys_rng`. None of the default paths select
`rdrand`. These are source selections under the recorded targets,
features and build recipe. The unit lists do not preserve all compiler
arguments or prove final symbol retention. No cross-target runtime
test was performed. The source review includes optional backends.

## SQLite bindings and the Fossil import

The bundled build uses the rusqlite developers' MIT bindings. The
`sqlcipher` directory contains only bindings, with no SQLCipher source
or enabled SQLCipher feature. The bundled SQLite 3.54.1 amalgamation
has SHA-256 `0c657666d819f261cc4007526ad57e1669de9949df7a8ea847aa284a2bf0ee52`.
Its headers and WASI VFS include [blessing](https://spdx.org/licenses/blessing.html).
[SQLite's dedication](https://sqlite.org/copyright.html) covers deliverable
code. Keep two additional upstream notices because the source identifies
outside inputs.

- Lines 228081–228089 name the three imported Fossil functions.
  Compare the [July 2015 Fossil file](https://github.com/drhsqlite/fossil-mirror/blob/f54b12e35cbd1e08c047e1950b46620481e53b0c/src/delta.c)
  at `1d384a906c7d9e6f3fe7f9d5c58cbf91255aa9422ce9d6980d02110dbb963058`
  with [SQLite's July 31 import](https://github.com/sqlite/sqlite/blob/a9ca8afef510724416d6f3cdab327024ef1f4b48/ext/rbu/sqlite3rbu.c#L365-L545).
  Extract each definition through the next unindented closing brace.
  Replace just the three RBU names with their Fossil counterparts,
  remove whitespace and compare distinct lines at least 12 characters
  long. Even the third, modified function has only one unmatched line
  in the import under that comparison. This identifies the source
  family without claiming a particular checkout was used.

| Fossil name and line | Imported name and line | Import lines matching Fossil | Lines in updated SQLite and amalgamation |
| --- | --- | --- | --- |
| getInt 163 | rbuDeltaGetInt 381 | 14/14 | 509 and 228098 |
| checksum 199 | rbuDeltaChecksum 408 | 16/16 | 547 and 228136 |
| delta_apply 516 | rbuDeltaApply 460 | 38/39 | 600 and 228189 |

All three current definitions match [updated SQLite](https://github.com/sqlite/sqlite/blob/1b2a4a37b0ea0b52cbea60bf19729a4a57dfa7bb/ext/rbu/sqlite3rbu.c#L509-L685)
byte for byte without normalization. Preserve the Fossil 2006 file
credit and [2007 terms](https://github.com/drhsqlite/fossil-mirror/blob/f54b12e35cbd1e08c047e1950b46620481e53b0c/COPYRIGHT-BSD2.txt)
at `f65c4693891811303213aad3cc737d85114fc0ede82ec65bc0b923069b646c55`.
Use `LicenseRef-Fossil-BSD2` for the text in the supplement. Its views
clause adds “and contributors” after “authors” outside the variable
portion of the [SPDX template](https://github.com/spdx/license-list-data/blob/v3.27.0/json/details/BSD-2-Clause-Views.json).

Line 37619 credits an algorithm from Ross Cox's
[fpfmt](https://github.com/rsc/fpfmt/blob/ec108cbb39e2cae8e1961d79ba34bd9cc8249f80/fpfmt.go).
Retain its [Go Authors BSD-3-Clause grant](https://github.com/rsc/fpfmt/blob/ec108cbb39e2cae8e1961d79ba34bd9cc8249f80/LICENSE)
at `2d36597f7117c38b006835ae7f537487207d8ec407aa9d9980794b2030cbc067`
as a conservative source notice. SQLite does not name a revision.
Keep the non-endorsement clause in particular.

## SQLite build check

The four worker library records include `bundled`, `bundled_bindings`
and `cc`. The crate sets no explicit RBU flag in `build.rs`.
In the extracted crate directory the following Linux checks returned
no matching lines in the default case and all three definitions plus
the SQL function name in the positive control.

```sh
cc -E -P sqlite3/sqlite3.c | grep -E 'rbuDelta(GetInt|Checksum|Apply)|rbu_fossil_delta'
cc -E -P -DSQLITE_ENABLE_RBU -DRBU_ENABLE_DELTA_CKSUM=1 sqlite3/sqlite3.c |
  grep -E 'rbuDelta(GetInt|Checksum|Apply)|rbu_fossil_delta'
```

The guard at line 227041 uses `SQLITE_CORE` defined at line 26.
The checksum function has a further guard at 228132. In each original
portable worker executable on both OSes and both architectures, a raw
ASCII search found `555e07ef33f69a0957d24d8e555b702464a1` three
times and zero occurrences of `ENABLE_RBU`, `sqlite3rbu_open`,
`rbu_fossil_delta` and the three imported names above. This does
not reconstruct every compiler define, including possible environment
overrides such as `LIBSQLITE3_FLAGS`, or rule out stripped code.
Keep both upstream notices for source and binary delivery regardless.

## Three source decisions still open

This section records the earlier findings. See the later [libc](cargo-libc-resolution.md)
and [ring and libm](cargo-math-resolution.md) reviews for the current decisions.

The supplemental credits below cover known inputs only. They leave the
following issues unresolved.

### libc 0.2.191

The [kernel change](https://github.com/torvalds/linux/commit/ea76e08f4d901a450619831a255e9e0a4c0ed162)
describes the C macro wrappers. The [UAPI header](https://github.com/torvalds/linux/blob/8a696a29c6905594e4abf78eaafcb62165ac61f1/include/uapi/asm-generic/ioctl.h)
has the Linux syscall exception. The [Rust file](https://github.com/torvalds/linux/blob/8a696a29c6905594e4abf78eaafcb62165ac61f1/rust/kernel/ioctl.rs)
at `3f43863e1b53c6e4220df4ec3111cae79aa7408631a0b6ad073adf900c344dff`
carries GPL-2.0 without that exception.
[libc's import](https://github.com/rust-lang/libc/commit/a2ec6424d0d6781902b34142e7d89cea8cec202e)
precedes both the [public export](https://github.com/rust-lang/libc/commit/cf6113d1aa733ad473de8909cabbd797aebe738c)
and [move](https://github.com/rust-lang/libc/commit/49a6e233a085866dff1a4c410dc21d1cd96e861e).
In `src/unix/linux_like/mod.rs` lines 1727–1760 all five builder
docstrings match after indentation removal, including the same two
incorrect articles. The four assertions have the same ordering, operands
and casts with changed macro names. The Rust wrappers use Ioctl as the
result type and omit the uapi prefix. This is identifiable reuse beyond
ABI numbers. The 125-byte notice range records only the reference.
The Linux configuration includes the block. Obtain compatible permission
for that material or use an upstream version with independent definitions
and prose. Recheck both the archive and the Linux consumer.

Other inputs have narrower scope.

- [bytemuck 1.16.3](https://static.crates.io/crates/bytemuck/bytemuck-1.16.3.crate)
  at `102087e286b4677862ea56cf8fc58bb2cdfa8725c40ffb80fe3a008eb7f2fc83`
  has the pattern guard in `src/offset_of.rs` lines 119–121 credited by
  `src/macros.rs`. Preserve its MIT notice, including the parenthetical.
- [Rust's MaybeUninit formatter](https://github.com/rust-lang/rust/blob/1.94.0/library/core/src/mem/maybe_uninit.rs#L365-L371)
  matches the Padding formatter after type substitution and qualification
  of type_name. The [primitive aliases](https://github.com/rust-lang/rust/blob/1.94.0/library/core/src/ffi/primitives.rs)
  now appear as core re-exports. Preserve the [Rust MIT credit](https://github.com/rust-lang/rust/blob/1.94.0/LICENSE-MIT).
  These are comparison revisions. The ARM uClibc table cites a path
  within libc itself.
- The QNX reference in `src/unix/nto/mod.rs` concerns the two-field
  layout of max_align_t using c_longlong and an i128 substitute. The
  module is outside these four desktop targets. The original SDK header
  and its terms were unavailable for comparison. Check the cited
  _Maxalignt declaration and any copied wording before source delivery.

### libm 0.2.16

Keep the package MIT terms including Jorge Aparicio, the musl credits,
Alexei Sibidanov's CORE-MATH notice, the two David Schultz BSD-2-Clause
blocks and the [previously compared](cargo-native-review.md#seven-remaining-sources)
cfg-if and stdarch MIT grants. Preserve all original Sun notices.
Use the literal `LicenseRef-Sun-2004` text in the supplement for
exp, pow, k_tan and k_tanf. The remaining 46 blocks contain the
developer attribution in the SunPro template.

The 208-byte range from `src/math/arch/x86/detect.rs` includes the
Rust reference only. Lines 161–165 match the [stdarch quotation](https://github.com/rust-lang/stdarch/blob/690b3a6334d482874163bd6fcef408e0518febe9/crates/std_detect/src/detect/os/x86.rs#L197-L201)
and [Intel Volume 1](https://cdrdv2.intel.com/v1/dl/getContent/671436)
§13.3 after removing comment markers, whitespace and PDF line-break
hyphenation. The comparison edition was 253665-093US, September 2026,
SHA-256 `f6ffc430dfa2dada4f791b1ecb462810e59827befe9a9c23f9160941eea642f9`.
Page 2 permits an unmodified document, 0BSD for identified Sample Code
and certain software implementations. The quoted paragraph is prose.
No explicit permission for redistribution of that excerpt was verified.
Obtain permission or select an upstream revision with a reference in
place of the quotation. This concerns source comments. No conclusion
about statutory quotation exceptions is assumed.

### ring 0.17.14

Use the original archive at
`a4689e6c2294d81e88dc6261c768b63bc4fcdb852be6d1352498b114f61383b7`.
The VCS record explicitly marks the source dirty. A revision alone
cannot identify this archive.

- Keep Brian Smith's ISC grant in `LICENSE-other-bits` and individual
  ISC headers. Keep `LICENSE-BoringSSL` with Apache 2.0 and its support
  notices. That file distinguishes the Go test suite and Chromium build
  scripts from linking. Retain the MIT option in
  `src/polyfill/once_cell/LICENSE-MIT` and the separate MIT text in
  `src/polyfill/slice.rs`.
- The original `third_party/fiat/LICENSE` identifies the fiat-crypto
  authors, 2015–2020, under Apache 2.0. In the 07e3a7ef
  `checks/objects.json` both members with the fiat prefix point to that
  license and have retained text in the Linux x64 worker. Keep the
  full Apache terms with that short header.
- All 38 Perl sources under `crypto` have Apache 2.0 headers. The
  [twelve reproduced x64 outputs](../../tools/rust-qa/prototype/offline/native-provenance.md)
  have twelve distinct attribution paths in the object record, eleven
  generator paths and the shared translator. Keep all original credits.
  Windows x64 selects NASM, Windows ARM64 selects win64 and Linux ARM64
  uses linux64. The x64 ELF comparison cannot verify those outputs.
- `crypto/fipsmodule/aes/asm/aesv8-gcm-armv8.pl` lines 3–20 credit
  ARM Inc., Fangming Fang and Samuel Lee and explicitly cite
  AArch64cryptolib. Its [BSD-3-Clause grant](https://github.com/ARM-software/AArch64cryptolib/blob/9267aa1d46ae5ca68ff252d96733adb03b78794e/LICENSE.md)
  at `9e43257ed741f66ac475485e615be09a542292ad0931d91575aa88824b9eef52`
  adds the ARM Limited credit. Keep it alongside the generator header
  for both ARM64 variants.
- Full coverage still requires matching the remaining generated files
  and the 17 packaged object files to their source notices, including
  the Windows inputs. Also check the public-domain attribution in
  `crypto/poly1305/poly1305_arm_asm.S` against the cited SUPERCOP
  source. It is an ARM32 source file outside the four target builds.
  The source declaration does not identify a donor revision. These
  comparisons and any fresh cross-target object reproductions were
  not performed.
