# Wayland XML and installed notices at 49418a6f

The [two Linux builds](candidate-artifacts.md#first-import-before-publication-at-49418a6f)
retain **101 XML files**. Their Rust library modules name **100 distinct
XML paths** in scanner calls. All 101 original files and every referenced
notice matched the portable and Flatpak payloads on x86_64 and experimental
aarch64. The extra file belongs to the source inventory. Keep it when
checking the notice archive.

## What each crate contributes

Both desktop Cargo inventories include all six crates. Neither worker
inventory includes them. Each crate declares MIT and contains the same
`LICENSE.txt` crediting Elinor Berger, SHA-256
`1cb6f4dee8c649f175736380495f0af0c753c87f22d50931692968bb24bf2161`.
The XML column below counts the individual `licenseConcluded` values
recorded in `portable.spdx.json`. All six Cargo conclusions remain
`NOASSERTION`.

| Crate | XML files | Scanner paths | Notice paths | XML conclusions in the package |
| --- | ---: | ---: | ---: | --- |
| wayland-client 0.31.15 | 1 | 1 | 3 | 1 MIT |
| wayland-protocols 0.32.13 | 54 | 53 | 56 | 49 MIT, 5 HPND-sell-variant |
| wayland-protocols-experimental 20250721.0.1 | 2 | 2 | 3 | 2 MIT |
| wayland-protocols-misc 0.3.12 | 4 | 4 | 6 | 3 MIT, 1 LGPL-2.1-or-later |
| wayland-protocols-plasma 0.3.12 | 30 | 30 | 43 | 17 LGPL-2.1-or-later, 10 MIT-CMU, 1 MIT, 1 BSD-3-Clause, 1 HPND-sell-variant |
| wayland-protocols-wlr 0.3.12 | 10 | 10 | 11 | 4 MIT, 6 HPND-sell-variant |

### Core and experimental XML

In wayland-client, `src/lib.rs` lines 219 and 221 pass `wayland.xml` to
`generate_interfaces!` and `generate_client_code!`. Both the caller
and XML are in the installed notices. The XML credits Kristian Høgsberg,
Intel Corporation and Collabora, Ltd.

In wayland-protocols-experimental, `src/lib.rs` lines 27 and 38 pass
the two paths below to `wayland_protocol!`. Both XMLs carry the grant
inline. The session XML credits Mike Blumenkrantz, Samsung Electronics
and Red Hat. The input method XML credits Kristian Høgsberg, Intel,
Collabora, Jan Arne Petersen, Red Hat, Purism SPC and DorotaC.

| File relative to the crate root | Original SHA-256 |
| --- | --- |
| wayland-client `src/lib.rs` | `dd32fa9e02a7a395d865dedd6834052c5d9af20996df9b2718ee58e40810c663` |
| wayland-client `wayland.xml` | `cc860987e54f8d85c940e97fa1270c69b6e4ad31fbcf5a7f00107ce1157f5e07` |
| experimental `src/lib.rs` | `1657fd2c42e450cb398b4b901fa0dd157ef6fa572a6b11679cab5db924f9bd31` |
| experimental `protocols/xx-session-management/xx-session-management-v1.xml` | `b7879cb6855fb07a5c6e6b5b2dcfdfffb11badbfff7a7099062c1cad5552b377` |
| experimental `protocols/xx-input-method/xx-input-method-v2.xml` | `94524ebefc978feda6da26735b8c84bd36b9e146f3392c1472200edd9e2688f9` |

Two details matter when tracing these calls.

- The experimental crate also retains `src/xx.rs`. Its two paths have
  an additional `experimental/` directory and do not resolve. The library
  root declares only `protocol_macro` as a separate module. The adjacent
  `xx-input-method-v2.xml.orig` contains merge markers and has no scanner
  reference. Its 1,489 bytes from `<copyright>` through `</copyright>`
  exactly match the installed XML, SHA-256
  `44aa267366a338588445bf42508c8ffb158e8cc7a3a0fe7e13ea412a1117a59f`.
- In wayland-protocols 0.32.13, the sole XML without a scanner path is
  `protocols/staging/xdg-session-management/xdg-session-management-v1.xml`,
  SHA-256 `3674591ca8e68f76297c535e8edd6783d84b59086c38ebe08ff5ff1f2dec5bae`.
  Its parsed copyright text matches the experimental session XML,
  SHA-256 `7d3d38c221aba5ffb79175128ffe7c59a8d6d5e3c924f56c37530291a442abe3`.
  The two complete XMLs have different hashes.

### Two server decoration inputs

The [cross-crate link](cargo-notice-review-shared-06.md) points to
Plasma's `plasma-wayland-protocols/LICENSES/LGPL-2.1-or-later.txt`.
Both XMLs credit Martin Gräßlin and carry that SPDX identifier. Removing
the three literal ` enum="mode"` attributes from the 5,156-byte misc
copy reproduces the 5,120-byte Plasma input. Both originals are present.

| Crate and relative path | SHA-256 |
| --- | --- |
| misc `protocols/server-decoration.xml` | `1b6d21b2ecb30b9e5580f07efc46e65e53fa1cc928aeb93607321ccef28d7d63` |
| Plasma `plasma-wayland-protocols/src/protocols/server-decoration.xml` | `c5f857734bb190dc9adfb65fb05550a6245f12af1a2be5eefd05be199805a68c` |

This shared license path accounts for the difference between 122
references and 121 distinct notice members. The 115 full crate files
include all five Plasma REUSE texts, `COPYING.LIB` and the separate
wayland-protocols `protocols/COPYING`. Seven Plasma file ranges resolve
to five distinct `source-notices/` excerpts. The last member is the
[Weston supplement](../../rust/audit/notices/weston-1.5.0-COPYING) for
Plasma's [historical fullscreen shell](rw02-gui-dependencies.md#locked-assessment-and-additional-rights-holders),
the only XML without an inline copyright block.

## Repeat the comparison

1. Verify the [Actions archive hashes](candidate-49418a6f.sha256) for
   both Linux input kits, portable builds and Flatpaks. Read the six
   `.crate` members under `artifacts/rust/assessment-cache/registry/cache/reviewed/`
   inside each `candidate/originals.tar`. Compare the archive hashes,
   individual file hashes and [compiler tree digests](../../tools/rust-qa/combined-profile/sources.py)
   with `combined-profile/runs/candidate/{inventory,source-trees}.json`.
   Both kits contained identical source bytes with no transformations
   for these six packages.
2. Read the matching `*-unknown-linux-gnu.tree` in that directory.
   The protocol crates select `client` and `wayland-client`. Only
   wayland-protocols adds `staging` and `unstable`. Follow module
   declarations from each `src/lib.rs`. Collect the literal paths in
   `generate_client_code!` and `wayland_protocol!`, strip the initial
   `./` and prefix each with `crates/<name>-<version>/`. The SHA-256 of
   sorted unique paths with one LF after each is
   `0504fcc17edfa4b8d934db7014d26f6d937d8ba2c1368122fa117556a0d3e556`.
3. Use the [file review](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
   and select all six rows with nonempty `grants`. Compare each original
   XML and grant destination with the `third-party-notices.zip` members.
   The portable ZIP matched the corresponding private OSTree commit at
   `/files/share/licenses/io.github.voltkraft.immich-folder-watch/third-party-notices.zip`.
   Check every `CONTAINS` relationship, XML checksum, grant path and
   recorded XML conclusion in [portable SPDX](../../tools/rust-qa/prototype/portable_sbom.py).

| Evidence | SHA-256 |
| --- | --- |
| x86_64 notice ZIP | `b3bbfca15f5720bb9aca8317cad6885bf36e3a77fe263611d276e100859c2f10` |
| Experimental aarch64 notice ZIP | `6e9a1754549d2bbca1d89754578f12d2d0c4db07b3c1e25ffcfa67df06c02100` |
| 121 notice paths and member hashes | `62cedc4a534c03a36e36e1ee59a0d75d59298987509704b65e035fee0a8941fe` |
| 100 nonempty copyright elements and text hashes | `a88340ad21f681c3fc46b68ca18b9f5b28c740774779293102f505d05bd3b91b` |

The last two digests each cover a JSON object mapping full ZIP paths
to lowercase SHA-256 strings. Sort keys, omit optional whitespace and
append one LF. For copyright text hash the UTF-8 bytes after
[XML parsing and trimming](../../tools/rust-qa/audit-graph.py) without
changing internal whitespace. The 100 elements have 82 distinct values.
Their path set includes the staging XML and excludes the historical
fullscreen shell, unlike the 100 scanner paths.

All 101 portable SPDX XML entries leave `copyrightText` and
`licenseDeclared` at `NOASSERTION`. Read the original XML and grant
destination to see those texts. The comparison establishes source and
payload identity. It leaves the aggregate Cargo decisions and
[distribution review](../rust-desktop-standard.md#rds-07-dependencies-and-licensing)
open. It does not measure which generated bindings survive linking or
exercise the desktop. For later packages recheck the archives, compiler
trees, feature sets, scanner paths, installed members and SPDX relationships
before reusing the source observations.

## Recheck at a83ecf87

The [next Linux build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49188172658)
at `a83ecf87cebfabf171644a777eec9df0002b400d` passed the same comparison.
Both original input kits, portable archives and Flatpaks matched their
Actions digests. The six crates, compiler trees, features and scanner
paths matched `49418a6f`. The two new portable notice archives matched
their respective private OSTree payloads.

| Target | SHA-256 of the new notice ZIP |
| --- | --- |
| x86_64 | `0e66a33dcfba2d0aeb3bf616df1373cb9c1b6805bd549b29f285fb7d690adbe9` |
| Experimental aarch64 | `f044523fd3f3729f41262e63a0ca2a3e693fa8c6fcaf40e9339d6b230bb3959f` |

Across both revisions and targets, the 121 Wayland notice members,
six manifest package rows, 101 protocol SPDX records and 101
`CONTAINS` links agreed. The six Cargo conclusions remain open.
