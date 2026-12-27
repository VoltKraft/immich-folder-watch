# Remaining Cargo records before M at e9d077f7

**All 1,280 notice occurrences for these 35 keys matched the original
sources.** Nineteen additional comment ranges in 13 crates were absent
as complete passages from all four portable notice ZIPs. The findings
below distinguish missing source references from features disabled in
the recorded compiler units. All 35 SPDX conclusions remain `NOASSERTION`.

## Selection and verification

Start with the same 208 keys as in the
[previous selection](cargo-notice-review-shared-03.md#selection-and-reference-bytes).
Exclude the 58 with exact `unicode-bidi-LICENSE-APACHE` hits, retain the
71 names sorting before `m`, then remove the 36 keys listed there.
The [worksheet and reference report](cargo-notice-review-shared-03.md#verification-record)
are unchanged. The [35-key digest](cargo-notice-review-982ec3a9.md#verify-the-two-inventories)
is `78d0e21f3c16f91fa1f716cc4ff362a21c86fc52e8f2341e4966f07f30d05a39`.
Each key had one row hash across its applicable targets.

I compared the [original archives](candidate-e9d077f7.sha256) at
`e9d077f76a81cac14e33350b6c82d2c8d582cb66` with both Cargo manifests,
the compiler receipts, portable notice ZIPs and SPDX records. The
Windows x64 source TAR supplied 1,612 files. The archive checksums
matched the lockfiles for 32 keys, the [GUI inputs](../../rust/audit/gui-text-inputs.json)
for `egui` and `epaint`, and the [transport inputs](../../tools/rust-qa/realtime/inputs.json)
for `hyper-util`. Rebuilding those three trees and `accesskit_unix`
from the pinned patches reproduced their four reconstruction receipts.
The 35 compiler trees total 1,614 files, including two new `epaint` files.

| Portable archives | Cargo rows | Notice occurrences | Range occurrences |
| --- | ---: | ---: | ---: |
| Each Linux target | 34 | 328 | 464 |
| Each Windows target | 31 | 312 | 437 |
| All four | 130 | 1,280 | 1,802 |

Across distinct keys, 477 ranges in 357 files yielded 244 excerpt hashes.
I compared 47 direct files to the original crates and 30 repository
references to ten Git blobs. The `encoding_rs` and `kurbo` Apache files
match the complete [rspirv reference](../../rust/audit/notices/rspirv-Apache-2.0).
After joining whitespace-separated bytes with one space, 21 direct files
contain the [MIT body](../../rust/audit/notices/accesskit-MIT) and 16 contain
the [Apache text through end of terms](../../rust/audit/notices/accesskit-Apache-2.0).
Those counts overlap. Two variants need separate comparison. The
`bytemuck 1.25.2` MIT file adds “(including the next paragraph)” to the
notice sentence. The `font-types 0.12.7` Apache file omits the four
letter labels in section 4 and ends with a Fontations Developers credit
and application notice. All archive comparisons used the original bytes.
Both ARM64 targets are experimental. No target executable ran here.

## Source references requiring follow-up

**Calloop and async-signal.** The Linux packages retain the 120-byte Rustix
link at offset 2214 in [calloop 0.14.5](https://github.com/Smithay/calloop/blob/c0d9940eb4764e6a244f0ee46bc99e988f9d9b7c/src/sources/signals.rs#L25-L76).
The 32-byte credit to `async-signal` at offset 902 is missing. Lines 65–76
match [async-signal 0.2.14 lines 184–195](https://github.com/smol-rs/async-signal/blob/d750e57adccbd90c4c4e93d184aeabcf5b22f057/src/lib.rs#L184-L195)
for 294 bytes, SHA-256
`80cb663e2e5dca7d516aa2515a7d6ecde027c163efe405e427319ba18b29aae3`.
All 29 signal constants occur in the same order. Both Linux packages
retain the `async-signal` MIT file under that crate's key. The `calloop`
row does not link to it. The comment gives no version.
The Linux editor receipts show no `signals` feature for this Calloop
version. See the [earlier Rustix comparison](cargo-notice-review-shared.md#other-source-observations).

**Missing file references.** Both manifests in
[arraydeque 0.5.1](https://static.crates.io/crates/arraydeque/arraydeque-0.5.1.crate)
say `MIT/Apache-2.0`. Its retained README excerpt points to `LICENSE-MIT`.
The crate supplies only `LICENSE`, containing the MIT text. The
[kurbo 0.13.1 archive](https://static.crates.io/crates/kurbo/kurbo-0.13.1.crate)
retains the README credit to Nicolas Silva for `lyon_geom`, but lacks the
referenced `AUTHORS` file. Verify both file references against upstream.

**Other comments.** Offsets and lengths below use the original bytes
including the final LF. Check the named sources and versions before
assigning provenance. The W3C URL occurs elsewhere in each notice ZIP.

| Crate | Source location and offset + bytes | Reference |
| --- | --- | --- |
| kurbo 0.13.1 | [bezpath.rs](https://github.com/linebender/kurbo/blob/838b69ef35f3381cefc007d86aa8364f5a6dc673/kurbo/src/bezpath.rs#L1840-L1844) 67432 + 335 and [cubicbez.rs](https://github.com/linebender/kurbo/blob/838b69ef35f3381cefc007d86aa8364f5a6dc673/kurbo/src/cubicbez.rs#L298) 10951 + 110 | FontTools `85c80be` test cases and curve conversion |
| libm 0.2.16 | [src/math/arch/x86/detect.rs](https://github.com/rust-lang/compiler-builtins/blob/dfd2203a4d6110820ad7bb65cafe1bf331a03a3d/libm/src/math/arch/x86/detect.rs#L39-L41) 1057 + 208 | `std-detect` at `690b3a6334d482874163bd6fcef408e0518febe9` |
| dpi 0.1.2 | `src/libm.rs` 522 + 79, 707 + 84, 1513 + 87 | libm branch and two `libm-v0.2.11` links |
| icu_collections 2.4.0 | `src/codepointtrie/builder.rs` 203 + 265 | ICU4C `umutablecptrie.cpp` |
| image 0.25.10, arboard 3.7.0, eframe 0.37.0 | `src/color.rs` 26376 + 110, `src/platform/linux/x11.rs` 31378 + 125, `src/native/app_icon.rs` 11212 + 218 | Stack Overflow answer 11163848 and questions 28169745, 69831167 and 28808226 |
| color 0.3.3 | `src/colorspace.rs` 45039 + 67 and `src/gradient.rs` 655 + 81, 7916 + 81 | Oklab and stroke expansion |
| bytes 1.12.2, hyper 1.12.0 | `src/buf/buf_mut.rs` 39590 + 65, 41060 + 65 and `src/upgrade.rs` 9319 + 59 | Standard library write and downcast implementations |
| emath 0.37.0, cursor-icon 1.2.0 | `src/ordered_float.rs` 3117 + 85 and `src/lib.rs` 4557 + 101 | `ordered-float` and the W3C cursor specification |

All four desktop receipts enable `std` in `dpi`, which excludes its
private `libm` module. The separate `libm 0.2.16` unit is present.
The four workers omit `alloc` in `icu_collections`, disabling this builder.
The editors enable `png` on Linux and `bmp` and `png` on Windows in
`image`. Its JPEG module requires `jpeg`. All four ZIPs still preserve the
2,564-byte Independent JPEG Group passage from `src/codecs/jpeg/transform.rs`.
The feature checks do not establish which individual functions were linked.
