# SQLite configuration helpers for e2845a6c

**The original source ID is reproducible without supplying the bare Jim Tcl
bootstrap.** In a private trial, the recipient first generated that file
from the attributed sources. The resulting tree passed all 2,287 Fossil
file checks. SQLite then regenerated all three files in the original
`libsqlite3-sys-0.40.0.crate`, with the [complete-tree hashes](sqlite-recipient-e2845a6c.md#offline-replay-on-debian-13-x64).
This avoids the `alt1` source ID of the earlier trial that omitted all
38 configuration files. The [filtered persistence trial](sqlite-variant-e2845a6c.md)
explains why this other source ID requires a separate build contract.

## Why preserve the Jim Tcl sources

SQLite's `autosetup/jimsh0.c` is a generated copy. The version macro is
84. Replaying [Jim Tcl 0.84's generator](https://github.com/msteveb/jimtcl/blob/d5243a25c488dfe751ef218828f13516e04ea2ba/make-bootstrap-jim)
with its default regular expression extension produced exactly 651,997
bytes at SHA-256 `d6ca32738df8d690b74c103d770661c689184333ea4ab21df03cf15bc2cc186d`.
The same bytes occur in Jim's own `autosetup/jimsh0.c`. Lines 41 and
138–140 of the generator strip comments, including copyright and
modification notices. The [private trial](../../tools/rust-qa/prototype/offline/sqlite_helpers.py)
selects all 31 generator inputs including the script, plus both original
license files. All 33 are byte-for-byte copies from the
[Jim commit](https://github.com/msteveb/jimtcl/tree/d5243a25c488dfe751ef218828f13516e04ea2ba).

| Jim source | Terms retained in this trial |
| --- | --- |
| [LICENSE](https://github.com/msteveb/jimtcl/blob/d5243a25c488dfe751ef218828f13516e04ea2ba/LICENSE) and individual files | The default two-condition grant includes the Jim Project views paragraph. Preserve individual credits, conditions and disclaimers, including the 2008,2009 Harboe credit in `jim.c`, Bennett and Shpilkin in `glob.tcl` and the separate notices in the C extensions. Binary copies need the required text in accompanying materials. |
| `jim-file.c`, `jim-array.c`, `jim-regexp.c`, `jim-exec.c` | Preserve the Regents' 1987–1991 Tcl 6.7 copyright in all copies. Keep the contributors named in `jim-exec.c` and the original permission and disclaimer. |
| `jim-readdir.c` lines 34–45 | Retain the 1991–1994 Lehenbauer and Diekhans credit in all copies. |
| `jim-format.c` lines 1–41 | Keep the Jim notice, Sun and Scriptics credits and [tcl.license.terms](https://github.com/msteveb/jimtcl/blob/d5243a25c488dfe751ef218828f13516e04ea2ba/tcl.license.terms) verbatim. It includes a rule on identifying new terms on modified files. |
| `jim-win32compat.c` lines 55–66 | Keep the Henney and Sanfilippo copyright and permission in all copies and derivatives, including the modification statement. |
| [jimregexp.c](https://github.com/msteveb/jimtcl/blob/d5243a25c488dfe751ef218828f13516e04ea2ba/jimregexp.c#L1-L53) | Preserve the 1986 Toronto credit and Henry Spencer's origin and alteration requirements. Keep the complete change record from Gilmore through Bennett. The trial README also identifies this as altered code. |
| `jim-clock.c` lines 89–106 | Preserve the citation for the calendar conversion. [Hinnant's summary](https://howardhinnant.github.io/date_algorithms.html#Summary) donates the formulas to the public domain. |

The default Jim grant permits source redistribution with the retained
notices. The file-specific terms also matter. Keep the original inputs
together. Reassess notices and alteration markings before supplying a
generated C file or executable separately. The trial supplies neither.

## GNU scripts and other helpers

- Keep `autosetup/LICENSE` with WorkWare's 2010–2011 notice, both conditions,
  disclaimer and views paragraph. Retain the additional credits in the
  scripts. The license file, both GNU scripts and the bootstrap matched
  the corresponding files in Jim's `autosetup/`. The standalone
  [Autosetup v0.7.2](https://github.com/msteveb/autosetup/tree/0058e14e998fe1524691645ab846f5c3bfeda97e)
  has the same license file but different copies of all three programs.
- The [guess](https://github.com/msteveb/jimtcl/blob/d5243a25c488dfe751ef218828f13516e04ea2ba/autosetup/autosetup-config.guess)
  and [sub](https://github.com/msteveb/jimtcl/blob/d5243a25c488dfe751ef218828f13516e04ea2ba/autosetup/autosetup-config.sub)
  scripts carry the Free Software Foundation's 1992–2024 copyright.
  Their own terms allow unmodified source copies under
  [GPL-3.0-or-later §4](https://www.gnu.org/licenses/gpl-3.0.html#section4).
  Keep both scripts unchanged, their notices, exception and disclaimers
  intact, and include GPLv3 as `COPYING`. The two `configure` wrappers
  invoke Autosetup. The trial makes no claim to the exception for a
  program containing an Autoconf-generated configuration script.
- Keep SQLite's `LICENSE.md`, `autoconf/tea/license.terms`, all original
  in-file notices and the [Fossil and Go supplement](cargo-native-followup.md#sqlite-bindings-and-the-fossil-import).

## The 15 files under autoconf

The [legacy BSD wording](https://github.com/sqlite/sqlite/commit/4de88eb13e72b0a7056996adaea860888eae4a44)
dates to October 25, 2024. The SQLite mirror identifies Fossil
check-in `deb5994bb1c7`. Two later ports changed what ships.

- [January 21, 2025](https://github.com/sqlite/sqlite/commit/631900291d8471903a8bb24b4401cd5b14fd78e1)
  removed `INSTALL` and `configure.ac` from the main bundle. The
  `autosetup/README.md` in 3.54.1 describes the 3.49.0 conversion.
- [April 12, 2025](https://github.com/sqlite/sqlite/commit/337f703c5491a3992f5ed6d84022ff44ff727aca)
  ported the Tcl extension in Fossil check-in `691708642bf1`.
  Between 3.49.0 and 3.50.0 the two `tea/tclconfig/` files, five
  `tea/win/` files, `tea/aclocal.m4` and `tea/configure.ac` disappeared.
  The old sample extension makefile credited Scriptics and ActiveState.
  The current template describes itself as part of Teaish. Across the
  3.48.0 files with license markers and the current tree the only
  matching lines of at least 32 trimmed characters, excluding
  `tea/license.terms` and collapsing internal whitespace, were a separator
  and a package version assignment. This comparison alone cannot rule
  out adaptations.

| Current path relative to autoconf | Origin and handling |
| --- | --- |
| `Makefile.fallback` | Same short manual build recipe in all five releases checked. Keep the 3.47.0 blessing as historical evidence. |
| `README.first`, `README.txt` | SQLite build instructions. Identical to 3.49.0 and 3.50.0 respectively. Preserve as supplied. |
| `Makefile.in`, `auto.def` | The SQLite makefile identifies the canonical makefile as its basis. The Autosetup README describes the driver as trimmed from the main `auto.def`. Both appear in 3.49.0. |
| `Makefile.msc` | From the complete root, `tclsh tool/mkmsvcmin.tcl Makefile.msc trial.msc` reproduced the file at SHA-256 `73d22fb77762b5df63d5c6f2d39e0a5b8aada29b33d7b1df6771def26c641e89`. Both originals are in the trial. |
| `tea/license.terms` | SQLite blessing, unchanged across all five releases. Preserve it with the Tcl extension. |
| `tea/README.txt`, `tea/teaish.tcl`, `tea/teaish.test.tcl` | SQLite extension instructions, customization and tests. Preserve the TEA references and the accompanying blessing. |
| `tea/Makefile.in`, `tea/auto.def`, `tea/configure`, `tea/_teaish.tester.tcl.in` | Teaish template, entry point, wrapper and test driver. Keep the Autosetup and Teaish sources. The three `autosetup/teaish/*.tcl` modules carry explicit blessings. The four wrapper and template files have no individual grants. |
| `tea/pkgIndex.tcl.in` | Unchanged since the checked 3.50.0 release. Line 8 credits TclTLS. Include the separate Matt Newman and other parties' grant verbatim as `TclTLS-license.terms`. |

For the last entry compare [TclTLS at Fossil 8019cf96](https://core.tcl-lang.org/tcltls/info/8019cf96ed3346b6b2b2b4fcbe648861b535f5eeaa0749b9328f699f675c8ac9)
from February 24, 2025. Its `pkgIndex.tcl.in` uses the same Tcl 9
branch, dynamic or static Tcl 8 loading and optional UTF-8 initialization.
SQLite substitutes Teaish package variables and conditional sections.
The exact donor revision is unknown. The [TclTLS grant](https://core.tcl-lang.org/tcltls/raw/license.terms?ci=8019cf96ed3346b6b2b2b4fcbe648861b535f5eeaa0749b9328f699f675c8ac9)
allows modifications and redistribution with retained copyrights and
the complete notice. It also covers new terms on modified files.
The checker pins all 2,170 bytes at SHA-256
`fb0e442cdcad8ddd79b8c7feda1aa426e70ae607d6f6fced879916da0342786a`.
The Jim Tcl notice has a different copyright statement. No TclTLS
implementation is added. The earlier private trial lacked this notice. Use the
updated hash below for further assessment.

For the historical comparison, download the source ZIPs below separately
and compare entries after removing each archive's root directory. The
[3.54.1 digest](sqlite-recipient-e2845a6c.md#inputs-and-comparison) is
also pinned by the checker. The four earlier trees are optional evidence.

| Version | Observed ZIP SHA-256 |
| --- | --- |
| [3.47.0](https://www.sqlite.org/2024/sqlite-src-3470000.zip) | `f59c349bedb470203586a6b6d10adb35f2afefa49f91e55a672a36a09a8fedf7` |
| [3.48.0](https://www.sqlite.org/2025/sqlite-src-3480000.zip) | `2d7b032b6fdfe8c442aa809f850687a81d06381deecd7be3312601d28612e640` |
| [3.49.0](https://www.sqlite.org/2025/sqlite-src-3490000.zip) | `bec0262d5b165b133d6f3bdb4339c0610f4ac3d50dee53e8ad148ece54a129d0` |
| [3.50.0](https://www.sqlite.org/2025/sqlite-src-3500000.zip) | `af673f28f69b572b49bb1558c4f191fd66e31acb949468ad2b01b2b6ed8043a2` |

**Scope still to confirm.** The [SQLite dedication](https://www.sqlite.org/copyright.html)
distinguishes build scripts from deliverable SQLite. The file history
narrows the legacy warning but does not assign individual grants to
every current script. Confirm coverage of the SQLite-specific helpers
and the four generic Teaish files before transfer. The
[Teaish project](https://fossil.wanderinghorse.net/r/teaish) returned
a browser verification page during this review.

## Repeat the private trial

Use the [Debian 13 x64 prerequisites](sqlite-recipient-e2845a6c.md#offline-replay-on-debian-13-x64)
plus GNU sed. Use a fresh private directory and allow 1 GiB of temporary
memory. Set `SOURCE`, `CRATE` and `PRIVATE` as in that procedure. Obtain
the following three inputs separately before going offline.

| Input | SHA-256 |
| --- | --- |
| [Jim commit tar.gz](https://codeload.github.com/msteveb/jimtcl/tar.gz/d5243a25c488dfe751ef218828f13516e04ea2ba) as `$JIM` | `9470df7904b132ee401b33e56ef318f66d991ca3f628b2de3df5b47fcb2b2575` |
| [TclTLS Fossil ZIP](https://core.tcl-lang.org/tcltls/zip/tcltls.zip?uuid=8019cf96ed3346b6b2b2b4fcbe648861b535f5eeaa0749b9328f699f675c8ac9) as `$TCLTLS` | `35e2ab3251f08fbf0ebd137dfb0557f67ed99d69f3dccace579e2f31e1a66d86` |
| [GNU GPLv3](https://www.gnu.org/licenses/gpl-3.0.txt), also available at the Debian path below | `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986` |

Run from the review checkout. The command uses the SQLite section of
the existing supplemental notices, lines 107–205 with LF line endings.
The output ZIP path must be new.

```sh
set -eu
umask 077
qa=tools/rust-qa/prototype/offline
python3 -IB -m unittest discover -s "$qa" -p 'test_sqlite*.py'
mkdir "$PRIVATE/recipient"
python3 -IB "$qa/sqlite_helpers.py" "$PRIVATE/recipient/private.zip" "$CRATE" \
  --prepare "$SOURCE" "$JIM" /usr/share/common-licenses/GPL-3 \
  rust/audit/notices/native-followup.md "$TCLTLS" > "$PRIVATE/producer.json"
cp "$qa/sqlite_helpers.py" "$qa/sqlite_recipient.py" "$PRIVATE/recipient/"
cp "$CRATE" "$PRIVATE/recipient/libsqlite3-sys-0.40.0.crate"
```

For offline replay use only those two Python files, the private ZIP
and the crate in a separate directory. If privately archived with xz,
first run `xz -dc "$ARCHIVE" > private.zip` in a fresh directory.
No producer checkout, upstream ZIPs or Jim tarball is needed.

```sh
cd "$PRIVATE/recipient"
env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3.13 -IB \
  sqlite_helpers.py private.zip libsqlite3-sys-0.40.0.crate > recipient.json
```

The checker pins the trial ZIP before running the Jim generator and
validates the generated file before restoring SQLite in memory. Both
builds run in separate Bubblewrap network namespaces. The SQLite build
uses system Tcl. It does not execute the generated bootstrap.

**Observed.** Python 3.12 and 3.13 prepared the same 113,881,047-byte
ZIP at SHA-256 `e7e8187691d6f27a5594aed4b71dd78def899432ea5df2960327fea126dd68c4`.
The ZIP contains 2,289 SQLite files, 33 Jim files, a README, the GPL,
the TclTLS notice and the SQLite supplemental notices. The ZIP preserves
file contents and normalizes timestamps and modes, retaining the executable flags.
The separate Python 3.13 replay produced the same JSON with 31 Jim
inputs, 2,287 matching Fossil files and three crate matches. All thirteen
SQLite tests passed on both interpreters.

**Still open.** This was a same-host reconstruction. No independent
person received the files. There was no application relink, package
change, historical remedy or distribution. Keep this trial separate from
the regular source kits and the [operator's delivery review](source-duties-e2845a6c.md).
