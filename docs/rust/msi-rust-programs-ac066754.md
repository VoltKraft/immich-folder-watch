# Installed Windows programs at ac066754

The [0.2.2858 cabinet comparison](msi-rust-ac066754.md) identified these
four files. Reapplying the [editor](msi-editor-decision.md) and
[worker](msi-worker-decision.md) selections to their own inputs gives
the same sets as the independent
[file reader](../../tools/rust-qa/prototype/msi/check_snippets.py).
The counts include the combined program's `AGPL-3.0-only` and the
conditions on the identified components. Use the exact conjunctions
in `file_terms(arch)` for the corresponding names and keep the
[accompanying notices](msi-rust-notices-ac066754.md) intact.

| Target and file | Terms | Installed SHA-256 |
| --- | ---: | --- |
| x64 editor | 28 | `098738c615b6e635baaec1924126fc88bf34df3f278518a282ba57304d638193` |
| x64 worker | 20 | `d114febee068aebe71172404dfb85a2fc7b98671a81be60e56066b2191662adb` |
| Experimental ARM64 editor | 26 | `59bb1dd60e4c26e3112941a2ba0528f7b56c9da9775176750f2831ca17402e09` |
| Experimental ARM64 worker | 19 | `26d60cf1c8ba4e6f60de810abe9db6fb603037ffa0be3ea3c08256f5c27a2fbc` |

This is a fresh supplemental assessment. The original companions,
historical SPDX documents and earlier product checks keep their own
identities. The assessment grants no distribution approval.

## Project and runtime inputs

Of the 36 changed paths under `rust/` since `e2845a6c`, both targets'
Rust dependency files identify three editor changes, sixteen worker
changes and one shared change. The remaining sixteen paths are outside
these compiler source lists. The editor uses `app.rs` for the initial
scan indicator, `graphics.rs` for activation and repaint timing, and
`language.rs` for labels and shutdown diagnostics. The fourth change
under `rust/desktop` affects the mock in `controller/log_portal.rs`.
The parent module requires Linux. Neither Windows compiler listed it.
Both programs also use the changed `safe-fs/src/windows.rs`. The worker
changes cover storage, upload reconciliation, shutdown and recovery.
Both Cargo locks remain unchanged.

The check used the original and regular Cargo worksheets with the
installed manifest and eight projected sources per target. The
[Rust target archives](windows-rust-std.md) matched all 28 library
hashes per architecture and all 20 libraries selected by each link.
The installed runtime text, its source index, the bundled math credits
and the x64 division notice matched. The comparison retains the earlier
Rust source choices and [MinGW and LLVM decisions](mingw-rights.md).
It checked the current runtime members and installed grants without
rebuilding those toolchains or repeating the original Rust source audit.

## Editor

Each editor's 142 Cargo records include 14 host-only packages, the
project and 127 target libraries. There are 911 distinct installed
notice paths per editor. The original link inputs and maps identify
74 x64 and 72 ARM64 libraries with direct Rust code. Of the other 53
and 55, eight archives per target were absent from the link. The
[indirect review](../../tools/rust-qa/prototype/msi/editor_obligations.py)
retains the exclusions for tests and policies. The direct review
separates X11, macOS, keyboard illustrations, JPEG and unstable PNG
code using the original guards and target features.

The checks matched 33 graphics and font sources, 31 color and codec
sources, the tray image, two shaders and the previously located 19
data ranges per editor. The formatter referenced the 142-name color
table on both targets. The pxfm comparison matched 100,384 data
bytes from 15 x64 objects and 60,072 from 16 ARM64 objects to the
captured archives. Independent anchors include clipboard-win, foldhash
and emath's cubic easing. No additional identifier depends on attributing
every transformed constant. Preserve all [donor and patent
conditions](msi-editor-decision.md#numerical-and-graphics-contributions).

## Worker

The [source and credit checks](../../tools/rust-qa/prototype/msi/worker_terms.py)
matched both worker term hashes, all four generated Rust sources per
target, the installed Brotli dictionary and 23 data ranges per image.
The 930 x64 and 958 ARM64 notice associations cover 887 and 900
distinct members respectively. Each row below counts Cargo packages
once per worker.

| Evidence | x64 | Experimental ARM64 |
| --- | ---: | ---: |
| Direct Rust code | 66 | 64 |
| Retained ICU tables | 2 | 2 |
| Verified ChaCha caller without direct archive code | 0 | 1 |
| Symbol only | 23 | 23 |
| Conditional retention | 29 | 32 |
| Inactive path | 6 | 5 |
| Archive absent from link | 2 | 3 |
| Host only | 20 | 20 |
| Total | 148 | 150 |

The ARM64 caller check retains the Crypto++ statement for the NEON
backend. Neither symbols alone nor conditional retention introduced
a term. The historical location check needed one correction for this
pair. The diagnostic at `futures-util/src/sink/feed.rs` line 39,
column 37 appears on ARM64 alone. All 17 common coordinates matched.
The same MIT selection covers this input.

### Native members

The pinned ring 0.17.14 archive matched both compiler source trees.
The [header comparison](../../tools/rust-qa/prototype/msi/worker_terms.py)
matched the installed attribution ranges against the C sources and
assembly generators. These cover 40 ranges in 23 x64 sources and
33 in 19 ARM64 sources. The primary headers account for 18 Apache and
six ISC objects on x64, 15 Apache and five ISC on ARM64. Preserve the
additional donor statements, Fiat authors and separate grants. Twelve
x64 NASM objects matched their original bytes directly.

An isolated Linux check used private copies of the original sources
and LLVM-MinGW. Reconstructed compiler options reproduced all 12
x64 and 20 ARM64 compiled ring members with the normal headers and
again with the [header omissions](mingw-rights.md). Restoring the
earlier build paths reproduced all twelve differing x64 hashes from
the `e2845a6c` cabinet. Across 257 non-debug COFF sections the
payloads, relocation records and flags agreed. The differences in
section content were confined to `.debug_line` and `.debug_str`.
These 76 comparisons establish object identity under the tested
conditions. They do not recover an original command transcript.

For SQLite the control matched both locked option hashes and
reproduced both linked COFF members with the same header omissions.
This completes the comparison for all 13 x64 and 21 ARM64 compiled
members. The ordinary preprocessor output excluded the RBU routines.
The positive control enabled them on both targets. The compiler's
bundled Rust declarations matched the source copy. Each of six
relocation-free code spans occurred once per worker. Relative to the
original [span positions](../../tools/rust-qa/prototype/msi/worker_terms.py)
all six moved together by 88,480 bytes on x64 and by 115,080 on ARM64.
The binding, SQLite and decimal formatting selections remain MIT,
blessing and BSD-3-Clause. Keep the Fossil RBU terms with the sources.

## Private replay

The private program review records the individual inputs and results
alongside the [installed file comparison](msi-rust-ac066754.md#private-comparison-records).
Check the manifest first. The default verification matches both current
file selections, all 84 program ranges and the 34 recorded compiled
members. The separate static replay reconstructs the source, link and
term comparisons. Repeating the C compilations needs fresh scratch
copies and the same isolated Linux paths.

| Private record | SHA-256 |
| --- | --- |
| Compiler and source inventory | `c224a818fd287523b2c0986569fea2af4ec2c89a1c68e2d160aea48c1470a914` |
| ring comparisons | `b8a0ba092858272358d1b446489966eab6dcc339a15a6b6cf0349694825f3cc8` |
| SQLite and combined header checks | `e1a61b6a99d6279e9fc3c7b7489a53a89a9a07cae9ddb73867acd573b13be4a3` |
| File expressions, palette and worker specializations | `c0fd06b5dd5de7e75117cfd522140a99033baebc830bc8dbbdabf2cea4370b4e` |
| Review manifest | `de2e62f7f99cd4c1f2f836adc1f04b0480ffeb2541f49aa448a08aa75c1e7204` |

The `rust/` tree at `239ac522` is unchanged. Before applying these
selections to another MSI, match its own cabinet, compiler receipts,
linked inputs, notice members and ranges. Repeat the checks for changed
objects, including path-sensitive debug data. Keep the [database and
cabinet review](msi-rust-schema-ac066754.md) separate.
