# File attributions for seven Cargo records at e1b3b728

**The Linux packages contain three excerpts from the XKB documentation
without the original header notices.** The same gap occurs at `982ec3a9`.
The source evidence supports retaining all three original notice blocks
with `xkbcommon-dl`. The two comparison versions agree on those bytes.

This review covers the [seven remaining small records](cargo-notice-review-982ec3a9.md#two-additional-multi-range-checks).
All seven retain `NOASSERTION`. The findings concern source attribution.
They leave the applicable terms for each package, the extent of code
linked into each executable and distribution approval open.

## XKB documentation in the Linux packages

The [Rust binding](https://github.com/rust-windowing/xkbcommon-dl/blob/631fcaac6bb5607585527d8e89ddfc26fa8ec285/src/lib.rs#L159-L185)
documents nine flags in `xkb_state_component`. Match each flag name to
its preceding documentation comment. Remove the comment markers and
collapse runs of whitespace to one space. All nine texts agree across the
following sources, including the spelling `explictly` in two of them.

- [libxkbcommon 0.7.2](https://github.com/xkbcommon/libxkbcommon/blob/ba9568bdb128f3c5f717b8503439ef6e50a66e97/xkbcommon/xkbcommon.h#L1243-L1270)
  and [0.8.0](https://github.com/xkbcommon/libxkbcommon/blob/b82e3b764e60df337ca695e8f8642e7bf42b0cca/xkbcommon/xkbcommon.h#L1263-L1290)
  both predate the Rust binding.
- The [initial Rust version](https://github.com/rust-windowing/xkbcommon-dl/blob/ee56133d5d487e69e4ffbdd90a6d8a9aa5ad29c0/src/lib.rs#L155-L181)
  and [xkbcommon-dl 0.4.2](https://static.crates.io/crates/xkbcommon-dl/xkbcommon-dl-0.4.2.crate)
  contain the same nine descriptions. The precise upstream revision used
  by the binding remains unknown.

Both Linux targets carry the comments on effective modifiers, effective
layout and LEDs in the notice ZIP. Their zero-based byte offsets and
lengths in `src/lib.rs` are `4655 + 209`, `5337 + 207` and `5597 + 60`.
The fourth notice for this crate is Kirill Chibisov's MIT file. Neither
Windows manifest includes this crate.

The [three notices at the start of the C header](https://github.com/xkbcommon/libxkbcommon/blob/b82e3b764e60df337ca695e8f8642e7bf42b0cca/xkbcommon/xkbcommon.h#L1-L79)
credit The Open Group and Dan Nicholson, Silicon Graphics Computer
Systems, and Daniel Stone, Intel Corporation and Ran Benita. None of the
three complete blocks occurs in the eight portable notice sets. The Dan
Nicholson credit in the Linux `xkeysym` excerpt is dated 2009. The first
C header block credits him in 2008.

For a reproducible supplement, preserve the first 4,032 bytes of
[the 0.8.0 original](https://raw.githubusercontent.com/xkbcommon/libxkbcommon/b82e3b764e60df337ca695e8f8642e7bf42b0cca/xkbcommon/xkbcommon.h)
through the LF ending line 79, including the blank lines between blocks.
The [0.7.2 original](https://raw.githubusercontent.com/xkbcommon/libxkbcommon/ba9568bdb128f3c5f717b8503439ef6e50a66e97/xkbcommon/xkbcommon.h)
has the identical prefix.

| Input | SHA-256 |
| --- | --- |
| `xkbcommon-dl-0.4.2.crate` | `d039de8032a9a8856a6be89cea3e5d12fdd82306ab7c94d74e6deab2460651c5` |
| Rust `src/lib.rs` | `0b41b9c6b2989bb8bcdfff879685edafc50d860d888d0462d209831013a7754a` |
| 0.8.0 `xkbcommon/xkbcommon.h` | `0596ad892a5a56ca920bb42d90e90f76edf02f0d7bb24647fa8932cac52725e0` |
| Original 4,032-byte prefix | `c380681f5f27fa42b14f41feaab3c7afee541365e5ba1c640752d7877a027246` |

## Three adaptations with a shared permission text

The MIT files for the three source comparisons below are byte-identical.
Each is 1,023 bytes, SHA-256
`23f18e03dc49df91622fe2a76176497404e46ced8a715d9d2b67a7446571cca3`.
They contain no named copyright line. All eight notice ZIPs already have
this exact text under `once_cell 1.21.4`, `syn 2.0.119` and `syn 3.0.10`.
The manifest rows for the adapting crates do not point to those files.
Identical text does not establish which source revision an author used.

- **[tracing-core 0.1.36](https://static.crates.io/crates/tracing-core/tracing-core-0.1.36.crate)**
  retains both the 2019 Tokio Contributors license and the separate
  [2014 Mathijs van de Nes notice](https://github.com/tokio-rs/tracing/blob/10a9e838a35e6ded79d66af246be2ee05417136d/tracing-core/src/spin/LICENSE).
  The only source excerpt is from the README. The source archive also
  contains [the no-std adaptation](https://github.com/tokio-rs/tracing/blob/10a9e838a35e6ded79d66af246be2ee05417136d/tracing-core/src/lazy.rs#L1-L37)
  of `once_cell::sync::Lazy` over `spin::Once`. The notice ZIP lacks the
  explanation at `src/lazy.rs` offset 166, length 200. This file matches
  [the introducing change](https://github.com/tokio-rs/tracing/commit/f7966bde765ca435ce120100dcc5d7368fe1a0d4)
  byte-for-byte. That [manifest](https://github.com/tokio-rs/tracing/blob/f7966bde765ca435ce120100dcc5d7368fe1a0d4/tracing-core/Cargo.toml)
  specifies `1.12`. Lines 33–36 match [four lines in 1.12.0](https://github.com/matklad/once_cell/blob/9879c77ea0cb36091cdba71c426776dbe116fdf7/src/lib.rs#L1167-L1170)
  exactly. Keep [that MIT file](https://github.com/matklad/once_cell/blob/9879c77ea0cb36091cdba71c426776dbe116fdf7/LICENSE-MIT)
  as comparison evidence. The source does not identify a unique donor version.
- **[wayland-scanner 0.31.11](https://static.crates.io/crates/wayland-scanner/wayland-scanner-0.31.11.crate)**
  identifies two ranges of `syn` in the [opening comment of the token parser](https://github.com/Smithay/wayland-rs/blob/05196740da57e41b60a9e9f8e35079e9bd29b89a/wayland-scanner/src/token.rs#L1-L5).
  The two Linux manifests retain the closing comment at `4895 + 32`.
  The first 326 bytes with both links are absent. Retain the opening
  comment to identify the [string parser](https://github.com/dtolnay/syn/blob/362ee2d02df3f1b2e74c7b7a4cf2ed3c106404c9/src/lit.rs#L1062-L1167),
  [helpers](https://github.com/dtolnay/syn/blob/362ee2d02df3f1b2e74c7b7a4cf2ed3c106404c9/src/lit.rs#L1327-L1388)
  and [MIT text at the cited revision](https://github.com/dtolnay/syn/blob/362ee2d02df3f1b2e74c7b7a4cf2ed3c106404c9/LICENSE-MIT).
  The other eleven ranges in `parse.rs` and `protocol.rs` handle an XML
  copyright field.
- **[tinystr 0.8.5](https://static.crates.io/crates/tinystr/tinystr-0.8.5.crate)**
  retains all three references to the earlier project in benchmarks and
  a test. Only the test identifies [a specific donor file](https://github.com/zbraniecki/tinystr/blob/4e4eab55dd6bded7f29a18b41452c506c461716c/tests/serde.rs).
  Its [manifest](https://github.com/zbraniecki/tinystr/blob/4e4eab55dd6bded7f29a18b41452c506c461716c/Cargo.toml)
  offers Apache-2.0 and [MIT](https://github.com/zbraniecki/tinystr/blob/4e4eab55dd6bded7f29a18b41452c506c461716c/LICENSE-MIT)
  alternatives. The current crate's direct license is Unicode-3.0.

## Other source records

- **[icu_properties 2.4.0](https://static.crates.io/crates/icu_properties/icu_properties-2.4.0.crate)**
  retains the 2026 Unicode attributions at the start of
  `data/PropertyValueAliases.txt` and `data/prop_numbers.txt` (2,594 and 222
  bytes). The separate Unicode license carries 2020–2024. Preserve both dates.
- **[libsqlite3-sys 0.40.0](https://static.crates.io/crates/libsqlite3-sys/libsqlite3-sys-0.40.0.crate)**
  has 179 cited ranges across five files. The packages retain the
  rusqlite developers' MIT file, the bundled SQLite 3.54.1 header, the
  amalgamation's `rsc/fpfmt` reference and the README's distinction
  between bundled sources. [SQLite's upstream statement](https://www.sqlite.org/copyright.html)
  describes the SQLite code separately from the Rust wrapper.
- **[tree_magic_mini 3.2.2](https://static.crates.io/crates/tree_magic_mini/tree_magic_mini-3.2.2.crate)**
  retains the upstream fork credit and the README's data licensing
  note on both Linux targets. The MIT file matches the one from
  [tree_magic 0.2.3](https://static.crates.io/crates/tree_magic/tree_magic-0.2.3.crate)
  after CRLF-to-LF conversion. Neither Linux manifest lists the optional
  `tree_magic_db` crate.

## Verification record

I compared the [982ec3a9](candidate-982ec3a9.sha256) and
[e1b3b728](candidate-e1b3b728.sha256) source kits and four portable archives
per revision. The seven original crate hashes matched across the two
`windows-x64-sources.tar` files. Recomputing the compiler tree hashes from
150 files reproduced the seven recorded values. Each revision has 22
applicable Cargo rows, 748 notice occurrences and 774 attributed ranges.
Each Linux target contributes 7 rows, 197 notices and 202 ranges. Each
Windows target contributes 4 rows, 177 notices and 185 ranges. Both ARM64
targets are experimental. The comparison reads archive members only.

The [file review](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
reports have SHA-256 `ef154d8c2069529c44d7947170c4d0e2fd91c24b8e8124ede53ab79ba1154a64`
and `e46da8169f445fa3ea9a3645a891a7c121def44d1a858a0e9c54679c105bc201`
respectively. The seven `openCargo` and `fileReview` entries agree across
revisions. Each manifest row matches the original crate checksum and
the packaged SPDX entry. The seven-key digest using the
[previous method](cargo-notice-review-982ec3a9.md#verify-the-two-inventories)
is `daf8e12535b7eb0eebeaf1d0af83703a86ab9695d1138960ccf7aa414cea3cdd`.
