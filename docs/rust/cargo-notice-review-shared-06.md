# Remaining Cargo records from M to Z at e9d077f7

**All 1,374 notice occurrences for 42 Cargo records matched their sources.**
The [four portable packages](candidate-e9d077f7.sha256) retain
`NOASSERTION` for every reviewed Cargo conclusion. The checks compare
bytes and recorded links. They leave the following source credits open.

## References outside the indexed ranges

I searched every member of each notice ZIP for three references found
in the original source archives. All three were absent in all four ZIPs.

| Archived source | Exact string checked | Follow-up |
| --- | --- | --- |
| [winit Windows event loop, line 596](https://github.com/rust-windowing/winit/blob/e9809ef54b18499bb4f2cac945719ecc2a61061b/src/platform_impl/windows/event_loop.rs#L596) | `db5476571d9b27c862b95c1e64764b0ac8980e23` | Compare `dur2timeout` with the cited Rust standard library revision. |
| [winit Windows keyboard, lines 883–884](https://github.com/rust-windowing/winit/blob/e9809ef54b18499bb4f2cac945719ecc2a61061b/src/platform_impl/windows/keyboard.rs#L883-L884) | `druid-shell/src/platform/windows/keyboard.rs` | Identify the Druid revision for the key location mapping. |
| [miniz_oxide inflate tests, lines 2250–2251](https://github.com/Frommi/miniz_oxide/blob/4e582392df3a739d2b0dfd2c537dc33e8942be38/miniz_oxide/src/inflate/core.rs#L2250-L2251) | `Dead2/zlib-ng/blob/develop/test/infcover.c` | Keep this `#[cfg(test)]` reference separate from production code. |

The comments identify the sources. The donor files and their terms
remain unverified. As controls, the `vello_cpu` reference to
`~raph/blurrr/tree/master/src/distfield.rs` appeared once per ZIP
and the `xkeysym` reference to `f3210cbf/src/keysym-utf.c` appeared
once per Linux ZIP.

## Reproduce the selection

Use the [same file review and reference report](cargo-notice-review-shared-04.md#verification-record).
From the 208 keys remaining after the first 33 and 30, exclude the 58
with a direct `unicode-bidi-LICENSE-APACHE` match. Keep the 79 names
starting with m through z and remove the [37 paired records](cargo-notice-review-shared-04.md#which-records-were-checked).
`unicode-bidi` itself uses repository supplements and has no direct hit.

| Target coverage | Cargo names and versions |
| --- | --- |
| All four | memchr 2.8.3, miniz_oxide 0.9.1, mio 1.2.5, moxcms 0.8.1, multiversion_no_op 1.0.0, profiling 1.0.18, pxfm 0.1.30, rand 0.10.4, rand_core 0.10.1, rusqlite 0.43.0, rustls-webpki 0.103.17, self_cell 1.3.0, tokio 1.54.1, tower 0.5.3, tower-http 0.6.11, tracing 0.1.44, typenum 1.20.1, unicode-bidi 0.3.18, unicode-ident 1.0.27, utf8_iter 1.1.0, utf_types 1.0.0, vello_common 0.2.0, vello_cpu 0.2.0, winit 0.30.13, zerocopy 0.8.63, zerocopy-derive 0.8.63, zerovec 0.11.9 |
| Both Linux targets | nom 8.0.0, quick-xml 0.41.0, siphasher 1.0.4, smithay-client-toolkit 0.19.2, smithay-client-toolkit 0.20.0, wayland-client 0.31.15, wayland-protocols 0.32.13, wayland-protocols-experimental 20250721.0.1, wayland-protocols-misc 0.3.12, wayland-protocols-plasma 0.3.12, wayland-protocols-wlr 0.3.12, winnow 1.0.5, x11-dl 2.21.0, xkeysym 0.2.1, zbus 5.19.0 |

## Source and package checks

I compared both Cargo manifests from each original archive in the
verified Windows x64 source kit. The revision's lockfiles pinned 41
archives containing 3,433 files. The [GUI inputs](../../rust/audit/gui-text-inputs.json)
pinned the 24-file `unicode-bidi` archive. Its 16 retained files matched
upstream revision `580b9c6c68fdb689916017e61d5052be3ed349b5`. With the
[local manifest](../../rust/audit/gui-unicode-bidi.toml), the 17-file tree
matched the compiler hash and the packaged SPDX reconstruction record.
The [upstream generator](../../tools/rust-qa/gui/source_profile.py)
reproduced the exact table from the pinned Unicode inputs under SHA-256
`8cbe4b6a4fc690e76107d4654047d3f0d8988b870fc3234f76dc265ad2e2a9ca`.

The 923 source ranges in 768 files yielded 216 distinct excerpt hashes.
Of 182 direct files, four matched [rspirv Apache](../../rust/audit/notices/rspirv-Apache-2.0)
in `multiversion_no_op`, `siphasher`, `utf8_iter` and `utf_types`.
`unicode-ident` matched both [AccessKit Apache](../../rust/audit/notices/accesskit-Apache-2.0)
and [AccessKit MIT](../../rust/audit/notices/accesskit-MIT).
`x11-dl` also matched AccessKit MIT.

Each Linux package had 101 Wayland protocol links. In 70 the XML
supplied the text itself and 29 referenced another file in the same
crate. The `wayland-protocols-misc` file `protocols/server-decoration.xml`
referenced the Plasma crate's `LICENSES/LGPL-2.1-or-later.txt`, SHA-256
`1ccf09bf2f598308df4bed9cd8e9657dc5cd0973d2800318f2e241486e2edf3f`.
Plasma's `fullscreen-shell.xml` referenced the
[Weston supplement](../../rust/audit/notices/weston-1.5.0-COPYING), SHA-256
`87fd2cefa8601f7060527345fc6abf9526463dc8c8fe6cf6f536c44d7f0a39e0`.
I compared both endpoints of every link and all repository supplements
against the original files.

| Portable archives | Cargo rows | Notice occurrences | Range occurrences | Direct matches | Supplement references |
| --- | ---: | ---: | ---: | ---: | ---: |
| Each Linux target | 42 | 428 | 923 | 7 | 13 |
| Each Windows target | 27 | 259 | 853 | 5 | 12 |
| All four | 138 | 1,374 | 3,552 | 24 | 50 |

The [42-key digest](cargo-notice-review-982ec3a9.md#verify-the-two-inventories)
is `f5e64b1e27d53d81112137ac80462c6a8e8f26607e6890f9dbf33583e0ecfb54`.
Both ARM64 targets remain experimental.
