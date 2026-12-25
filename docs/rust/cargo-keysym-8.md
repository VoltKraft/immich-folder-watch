# xkeysym 0.2.1 in the reduced development kit

The [earlier review](cargo-data-17.md#xkeysym-021) left the port of the
reverse conversion unresolved. The [kit](../../tools/rust-qa/kit-sources.json)
replaces that method and its documentation and narrows the port credit in
`src/lib.rs`. Its input is the crates.io archive with SHA-256
`b9cc00251562a284751c9973bace760d86c0276c471b4be569fe6b068ee97a56`.
The conclusion here is limited to the reduced source. Keep earlier archives
and their license decisions separate.

## Reverse conversion

The author of [the new method](../../tools/rust-qa/kit-keysym.rs) used
the written behavior, the public interface and the generated constants.
The original Rust method, the earlier trial code and the upstream C reverse
implementation were outside this implementation review. The separate
numeric table and test module were supplied for verification after writing
the new method. The method is a project addition under AGPL-3.0-only.

[Appendix A of the X11 protocol](https://www.x.org/releases/current/doc/xproto/x11protocol.html#keysym_encoding)
defines the special symbols, the two Latin-1 intervals and the Unicode
offset. The seven named control keys follow `keysymdef.h` lines 200–209.
[Unicode 17.0 §23.7](https://www.unicode.org/versions/Unicode17.0.0/core-spec/chapter-23/#G12612)
defines the 66 noncharacters. Returning `NoSymbol` for those values,
selecting the first legacy mapping for duplicate characters and applying
the offset even to otherwise unmapped C0 and C1 controls are compatibility
choices for this API. X11 specifies its Unicode range starting at U+0100.

In an isolated Rust 2018 harness on Linux x64, the generated constants,
the 763 supplied data pairs and the new method matched an independent
lookup for all 1,112,064 Rust characters. The lookup populated a map in
reverse table order, then overlaid Latin-1, controls and noncharacters.
It used the Unicode tag bit on lookup misses. Concatenating the output
symbols as little-endian 32-bit words in ascending scalar order gave
SHA-256 `6790f6270f5602870bd9f1d1ecde95c49d0a72d0aec72a7dfe88a22a911ff330`.
This check exercises the method independently of a desktop input session.

## Retained mapping and tests

- [Markus Kuhn's keysym2ucs.c](https://www.cl.cam.ac.uk/~mgk25/ucs/keysym2ucs.c)
  dedicates the forward conversion and mapping to the public domain and
  credits Richard Verhoeven for an initial table. The retrieved file has
  SHA-256 `32636b78edf0a370bfad159aeb13a950d1a7acc36891cd8c42655dcf6faeb4ed`.
  It shares 751 numeric pairs with the shipped table.
- The [initial libxkbcommon import](https://github.com/xkbcommon/libxkbcommon/commit/e0524296d2e07426c2979025c81bb261d59e74cd)
  identifies Kuhn's source. Its opening dedication refers to
  `xkb_keysym_to_ucs4`. Even that first revision calls the forward API
  `xkb_keysym_to_utf32` and places the separately credited Intel UTF-8
  code after it. The [cited revision](https://github.com/xkbcommon/libxkbcommon/blob/f3210cbf27c79ed4294f85271476c6433446102f/src/keysym-utf.c#L1-L36)
  explicitly covers the table, its comments and the forward conversion.
  Preserve that statement. The [Intel snippet boundary](https://github.com/xkbcommon/libxkbcommon/blob/e120807bdeb896d63abd366ea4478d79d91f1ae8/src/keysym-utf.c#L928-L953)
  concerns UTF-8 output. No part of this reasoning extends the dedication
  to the 2020 reverse function.
- Reading each numeric initializer between the table declaration and the
  closing brace at lines 52–828 of the cited C file gives all 763 pairs
  in exactly the supplied order. Ten Unicode values have two entries.
  The SHA-256 of the decimal `[[keysym,ucs],...]` JSON without whitespace
  or a trailing newline is
  `d085d6cf7a35b52ffd0e5225662221b0f56fc1c91e63d26ef8824e2d3a18c254`.
- The [test file when reverse tests were added](https://github.com/xkbcommon/libxkbcommon/blob/0345aba082c83e9950f9dd8b7ea3bf91fe566a02/test/keysym.c#L1-L22)
  and the [version cited in Rust](https://github.com/xkbcommon/libxkbcommon/blob/f3210cbf27c79ed4294f85271476c6433446102f/test/keysym.c#L229-L273)
  have the same file-wide Dan Nicholson MIT grant. The
  [later SPDX annotation](https://github.com/xkbcommon/libxkbcommon/blob/e120807bdeb896d63abd366ea4478d79d91f1ae8/test/keysym.c#L1-L4)
  explicitly identifies MIT. Of the 39 C cases, Rust exercises 27 round
  trips and eight noncharacter cases. Two surrogates and two out-of-range
  values remain commented out because they cannot be Rust characters.
  The supplied test module contains the original grant verbatim after
  removing the four spaces of Rust module indentation. Preserve that
  grant in both source and notices.

## Generated X11 symbols

Select John Nunley's MIT option from `LICENSE-MIT` for the upstream Rust
material. The crate's Git metadata points to the
[generator at 77596eb8](https://github.com/rust-windowing/xkeysym/blob/77596eb8319f8d7a97db6477f307a94a0905c439/keysym-generator/src/main.rs).
The generated file's SHA-256 is
`3a7126cd6dffccb2857f39801c0aa615aab572bce5cc07ab34fd1e3c88945ee1`.
Applying the generator's numeric rules to
[xorgproto 2024.1](https://xorg.freedesktop.org/archive/individual/proto/xorgproto-2024.1.tar.xz)
(SHA-256 `372225fd40815b8423547f5d890c5debc72e88b91088fbfb13158c20495ccb59`)
reproduced the exact ordered sequence of 2,575 raw alias/value pairs.
Both alias lists and the name matcher follow the same order. This
identifies matching inputs without assuming the exact build host used
for the upstream release.

| Source in generator order | Pairs | Evidence and notice to retain |
| --- | ---: | --- |
| Generator prologue | 1 | `XK_NoSymbol` at zero, John Nunley's MIT notice |
| `include/X11/keysymdef.h` | 2,110 | Lines 1–47, The Open Group and Digital |
| `include/X11/XF86keysym.h` | 340 | Includes 156 values using the header's `_EVDEVK` offset of `0x10081000` |
| `include/X11/Sunkeysym.h` | 32 | Lines 1–47, Oracle and The Open Group |
| `include/X11/DECkeysym.h` | 8 | Lines 1–46, The Open Group and Digital |
| `include/X11/HPkeysym.h` | 84 | Lines 1–56, The Open Group, Digital and Hewlett-Packard. The generator skips both `hpXK_Ydiaeresis` and `XK_Ydiaeresis` at `0x100000ee` |

Retain the four specific header notices and the complete distribution
file `COPYING-x11proto` (SHA-256
`da835951edc6e3b8d168d6afe7447c65d0b9a99937293cf3f288bba8244a9f86`).
Preserve the supporting-documentation and advertising restrictions.
The XF86 header has no individual copyright notice. Its contribution
to the generated file consists of interface names and numbers, with
no explanatory comments or executable macro body. For XFree86 code
without an explicit copyright, [X.Org specifies XFree86 License 1.0](https://www.x.org/releases/current/doc/xorg-docs/License.html#XFree86_License_1.0).
Include that text as well. This evidence does not establish a blanket
license for later additions to the full header.

The source review alone does not verify installed credits. For the next
candidate, check the selected archive, reconstruction receipt, per-target
ownership and actual distributed notice texts with the
[notice inventory](../../tools/rust-qa/prototype/offline/notice-inventory.md).
The prior graph selected xkeysym on both Linux targets only. Check both
Windows targets for absence and verify the shared kit separately.
