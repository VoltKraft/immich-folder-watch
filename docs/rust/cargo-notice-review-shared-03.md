# Cargo notice pairs and source credits at e9d077f7

**All 466 notice occurrences for 36 additional Cargo records matched
their originals.** Nine further comments in four crates identify sources
outside the indexed ranges. None of the four portable notice ZIPs contains
those complete comments. The table below distinguishes them from credits
already present in the packages.

This review uses the [e9d077f7 archives](candidate-e9d077f7.sha256).
All 36 packaged conclusions remain `NOASSERTION`. Source files in a
crate can include code for other operating systems and architectures.
This comparison establishes neither which modules were linked nor the
applicable terms for an adaptation.

## Credits outside the recorded excerpts

The offsets are zero-based in the original Cargo archive. Lengths
include the final LF. I compared the complete ranges with all members
of each notice ZIP, also checking for the text without leading and
trailing whitespace. Source links use the repository and revision from
the crate's Cargo and `.cargo_vcs_info.json` files.

| Crate | Original lines | Offset + bytes | Reference |
| --- | --- | ---: | --- |
| futures-channel 0.3.34 | [src/mpsc/queue.rs 38–42](https://github.com/rust-lang/futures-rs/blob/705e6b5c0f06535b1aac1cb1989a172b3d45be8c/futures-channel/src/mpsc/queue.rs#L38-L42) | 2024 + 227 | 1024cores queue URL and changes to a standard library implementation |
| futures-util 0.3.34 | [src/io/line_writer.rs 26–27](https://github.com/rust-lang/futures-rs/blob/705e6b5c0f06535b1aac1cb1989a172b3d45be8c/futures-util/src/io/line_writer.rs#L26-L27) | 681 + 144 | 1 KiB default buffer size from `std::io::LineWriter` |
| futures-util 0.3.34 | [src/io/mod.rs 33–34](https://github.com/rust-lang/futures-rs/blob/705e6b5c0f06535b1aac1cb1989a172b3d45be8c/futures-util/src/io/mod.rs#L33-L34) | 1451 + 119 | Moving Rust library link preceding the 8 KiB buffer constant |
| getrandom 0.2.17 | [src/js.rs 102](https://github.com/rust-random/getrandom/blob/b625985d852600a3eeb68556811e59e7c9a6a098/src/js.rs#L102) | 4299 + 60 | `browser-or-node` package link above `is_node` |
| getrandom 0.2.17 | [src/util_libc.rs 81–83](https://github.com/rust-random/getrandom/blob/b625985d852600a3eeb68556811e59e7c9a6a098/src/util_libc.rs#L81-L83) | 2965 + 213 | Rust 1.61.0 `DlsymWeak` and the caller's manual cast |
| libc 0.2.191 | [src/macros.rs 1084](https://github.com/rust-lang/libc/blob/ccc2ff4aaab962f7fde7b8edda7379c045b1ca12/src/macros.rs#L1084-L1086) | 34021 + 69 | `bytemuck` field access check |
| libc 0.2.191 | [src/primitives.rs 4–5](https://github.com/rust-lang/libc/blob/ccc2ff4aaab962f7fde7b8edda7379c045b1ca12/src/primitives.rs#L4-L5) | 109 + 117 | Rust's platform-specific primitive type definitions |
| libc 0.2.191 | [src/types.rs 35](https://github.com/rust-lang/libc/blob/ccc2ff4aaab962f7fde7b8edda7379c045b1ca12/src/types.rs#L35) | 1030 + 59 | `MaybeUninit` debug implementation |
| libc 0.2.191 | [src/unix/nto/mod.rs 767–772](https://github.com/rust-lang/libc/blob/ccc2ff4aaab962f7fde7b8edda7379c045b1ca12/src/unix/nto/mod.rs#L767-L772) | 21090 + 568 | QNX SDK `_Maxalignt` and the difference between SDP 7 and 8 |

### The queue and the field access check

All four packages preserve the entire 1,571-byte
[Dmitry Vyukov header](https://github.com/rust-lang/futures-rs/blob/705e6b5c0f06535b1aac1cb1989a172b3d45be8c/futures-channel/src/mpsc/queue.rs#L1-L26)
including the 2010–2011 dates, two numbered conditions and disclaimer.
Its SHA-256 is `9e752188d388918985f0d152d553c7d237d858a9dc2e51b97cb1b20e6c15ec7a`.
The additional 227 bytes below the header have SHA-256
`aadff3df64fdf2138232c7e39d84087b31881128f5ed9dfba62545edf9dde192`.
They identify the algorithm and mention changes to the standard library
queue without specifying its revision.

The [bytemuck 1.25.2 archive](https://static.crates.io/crates/bytemuck/bytemuck-1.25.2.crate)
in the same source kit provides a direct comparison. The field pattern at
[line 121](https://github.com/Lokathor/bytemuck/blob/f363643e951a7ac9e4b9921de982f2b0918902e3/src/offset_of.rs#L119-L121)
matches `libc` line 1086 after stripping indentation and changing the
macro parameter from `$Type` to `$Ty`. The two Clippy annotations differ.
The `libc` comment gives no version. Its SHA-256 is
`825b3084b3dd829e32103522d6f3cf53ff1afa073942cd73d02b9f6f899faf62`.
All four manifests reference the original `bytemuck` MIT file under its
own key, SHA-256
`9df9ba60a11af705f2e451b53762686e615d86f76b169cf075c3237730dbd7e2`.
The `libc` row has no reference to that file. This comparison leaves the
donor revision open.

### Other credits already present

- The three `getrandom` versions retain the same 180-byte RDRAND comment
  naming the Linux self-test. Its SHA-256 is
  `cc54057cd60908df1b718984e35e3f631c5d0008fe33a44d113f9b33cd5060fe`.
  The offsets are 1194 in `src/rdrand.rs` at 0.2.17 and 1460 and 1995
  in `src/backends/rdrand.rs` at 0.3.4 and 0.4.3 respectively.
- The [annotate-snippets archive](https://static.crates.io/crates/annotate-snippets/annotate-snippets-0.12.18.crate)
  supplies two pinned Rust compiler references in `src/renderer`. All four
  packages retain the opening 154 bytes of `graphics.rs` and 181 bytes
  of `styled_buffer.rs`.
- The [chacha20 archive](https://static.crates.io/crates/chacha20/chacha20-0.10.2.crate)
  credits Jack Lloyd and Jeffrey Walton in the first 261 bytes of
  `src/backends/neon.rs`. All four ZIPs include that range, including
  the reference to OpenSSL's batching.
- The `libc` row retains the 125-byte Linux `ioctl.rs` reference at
  offset 63101 in `src/unix/linux_like/mod.rs` and the 70-byte syscall
  table reference in `src/unix/linux_like/linux/uclibc/arm/mod.rs`.

## Selection and reference bytes

I excluded the [first 33 keys](cargo-notice-review-982ec3a9.md#evidence-and-scope)
and the [next 30](cargo-notice-review-shared.md#shared-license-files-and-selection).
Of the remaining 208, 58 had a complete file matching
`unicode-bidi-LICENSE-APACHE`. After excluding them, 71 Cargo names
sorted before `m`. I selected all 36 with the two direct files
`LICENSE-MIT` and `LICENSE-APACHE` only, MIT and Apache-2.0 alternatives,
one to three source ranges, no protocol grants and no recorded source
changes. This counts each version separately.

| Targets | Names and versions |
| --- | --- |
| Linux x64 and ARM64 | async-broadcast 0.7.2, async-recursion 1.2.0, downcast-rs 1.2.1, futures-io 0.3.34, getrandom 0.3.4, hex 0.4.3 |
| Linux and Windows x64 only | core_detect 1.0.0 |
| All four | allocator-api2 0.2.21, annotate-snippets 0.12.18, anstyle 1.0.14, bit-set 0.10.0, bit-vec 0.9.1, block-buffer 0.12.1, chacha20 0.10.2, const-oid 0.10.3, cpufeatures 0.3.1, crc32fast 1.5.5, crypto-common 0.2.2, digest 0.11.3, document-features 0.2.12 |
| All four | fallible-streaming-iterator 0.1.9, futures-channel 0.3.34, futures-core 0.3.34, futures-sink 0.3.34, futures-task 0.3.34, futures-util 0.3.34, getrandom 0.2.17, getrandom 0.4.3, gpu-allocator 0.28.0, guillotiere 0.7.0, half 2.7.1, http 1.5.0, hybrid-array 0.4.15, ipnet 2.12.2, libc 0.2.191, litrs 1.0.1 |

The 72 direct files have 46 distinct hashes. Five files match complete
[pinned references](../../tools/rust-qa/prototype/offline/notice-reference-matches.md)
byte for byte. `bit-set`, `bit-vec` and `downcast-rs` match
[egui Apache](../../rust/audit/notices/egui-Apache-2.0).
`libc` and `litrs` match [AccessKit Apache](../../rust/audit/notices/accesskit-Apache-2.0).

For the following text comparisons I joined whitespace-separated byte
strings with one ASCII space. All package checks used original bytes.

- All 36 MIT files end with the [AccessKit MIT text](../../rust/audit/notices/accesskit-MIT)
  after whitespace normalization. For 23 files the last 1,023 bytes also
  match exactly. Preserve the preceding titles and author lines separately.
- Four Apache files end at the end of the terms. Thirteen match the
  normalized egui text with appendix. Fourteen agree through the terms
  and differ in the appendix. Three `getrandom` files match the appendix
  version after also changing both Apache URLs from HTTPS to HTTP.
- The `async-broadcast` file follows the terms with a credit to Yoshua
  Wuyts and the application notice. The 554-byte
  [guillotiere file](https://github.com/nical/guillotiere/blob/11f558ba8a2c80c23e6adb5934d73b352d81eee8/LICENSE-APACHE)
  contains only the Nicolas Silva credit and application notice. Its SHA-256
  is `644d05561bc2dc5993f19d6602894315d925744d854a0413876e203f86c35830`.

## Verification record

I checked the 36 original archives inside the authenticated Windows x64
source TAR against their lockfile checksums at
`e9d077f76a81cac14e33350b6c82d2c8d582cb66`. The [compiler tree hashes](../../tools/rust-qa/combined-profile/sources.py)
matched across 1,391 files. Both Cargo manifests were inspected. The
published manifests use the slash spelling in four cases. The original
manifests for `anstyle` and `annotate-snippets` inherit the workspace
license. Only the latter archive supplies that workspace declaration.
The packages record `MIT OR Apache-2.0` for 33 keys and `Apache-2.0 OR MIT`
for three. All record MIT as the top-level selection.

The 57 indexed ranges across 57 files give 48 distinct excerpt digests.
I compared the portable manifest rows, SPDX declarations and archive
checksums with the corresponding files and source excerpts. Both ARM64
packages are experimental. This check reads archive contents only.

| Portable archive | Cargo rows | Notice occurrences | Range occurrences |
| --- | ---: | ---: | ---: |
| Linux x64 | 36 | 129 | 57 |
| Linux ARM64 | 35 | 126 | 56 |
| Windows x64 | 30 | 107 | 47 |
| Windows ARM64 | 29 | 104 | 46 |
| All four | 130 | 466 | 206 |

Each key had one manifest row hash across all its targets. The
[36-key digest](cargo-notice-review-982ec3a9.md#verify-the-two-inventories)
is `a3151b4fd00b8377a5cea9508c59dfaf7c9c7df600a0e8b6df5121f9bd75297d`.
The [file review](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
has SHA-256 `9b85755d3fd519b35b5472d4b4a2cf85f5575e5c7d5a715ba92a9ce1e57f24e8`.
The reference match report has SHA-256
`2e751e5570b1aefba6937e4124025d1cbf969b5fd03e6fa01e227e0644049f34`.
