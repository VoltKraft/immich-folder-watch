# SQLite editable sources for e2845a6c

The complete SQLite 3.54.1 source ZIP reproduced all three SQLite files
in the locked `libsqlite3-sys-0.40.0.crate`. A second build
omits the 38 configuration files identified by SQLite. The generators
record the omissions in a comment and change the source ID. Keep the
original crate for exact builds. The filtered tree supplies editable
inputs and generators for review alongside it.

The [Jim Tcl and TclTLS trial](sqlite-helpers-e2845a6c.md) restores
the exact source ID by regenerating the attribution-stripped bootstrap
from original inputs. Preserve the [Teaish originals](sqlite-helpers-e2845a6c.md#teaish-originals)
and check [SQLite-specific helper rights](sqlite-helpers-e2845a6c.md#sqlite-specific-helpers)
before any distribution. The [filtered trial](sqlite-variant-e2845a6c.md)
checks both successful reads and refusals under the original contract.

## Inputs and comparison

The [SQLite release history](https://www.sqlite.org/changes.html#version_3_54_1)
gives the source ID dated 2026-10-16 14:45:20 and the SHA3-256 of
`sqlite3.c`, `e2b869d3003b33c942b7dd7063604fbc53553e1b66609570df39b9b7b558ee81`.
The ZIP digest below is a local observation. The crate digest comes from
the product's [Cargo lock](../../rust/Cargo.lock).

| Input | SHA-256 |
| --- | --- |
| [SQLite source ZIP](https://www.sqlite.org/2026/sqlite-src-3540100.zip) | `387e7f6cad4797b17848c07d453dc6606917bb356a6cfe5a3abafd38c240c71b` |
| libsqlite3-sys-0.40.0.crate | `b06e69070b7e12262b0cd90832f0a7396f142a2b330181255562decf9f0c6215` |
| Filtered ZIP, stored without compression, 112,271,935 bytes | `7d0dd12b98a389b50852a42164d95b8a61c6203f8b4daed17e8975e9bce65c75` |

The [offline checker](../../tools/rust-qa/prototype/offline/sqlite_recipient.py)
pins the archives before running any generators. For the check-in digest
only, it removes the final instruction line from the release manifest.
SHA3-256 then matches `manifest.uuid` and the upstream check-in
`555e07ef33f69a0957d24d8e555b702464a131d6f1607f4c3c1e4551e8e6ca76`.
The complete tree matched all 2,287 Fossil file cards, including 456
historical SHA-1 records and 1,831 SHA3-256 records. Both ZIPs retain
`manifest`, `manifest.uuid` and `manifest.tags` unchanged.

## Offline replay on Debian 13 x64

Use an unprivileged account with user and network namespaces enabled,
a merged `/usr`, Python 3.11 or newer, Bubblewrap, build-essential,
Tcl 8.6, Bash, coreutils and unzip. Allow 1 GiB of temporary memory.
Use a fresh private directory and the original crate from the matching
source kit. If the original ZIP needs acquisition, fetch it separately
from the link above. The checker performs no downloads.

Set `SOURCE` and `CRATE` to the input file paths and `PRIVATE` to the
private directory. Run from the repository root.

```sh
set -eu
umask 077
qa=tools/rust-qa/prototype/offline
python3 -IB -m unittest discover -s "$qa" -p test_sqlite_recipient.py
python3 -IB "$qa/sqlite_recipient.py" "$SOURCE" "$CRATE" \
  --write-filtered "$PRIVATE/sqlite-filtered.zip" > "$PRIVATE/comparison.json"
```

The optional output path must be new. A recipient can repeat the second
build with the filtered ZIP, original crate and checker alone.

```sh
python3 -IB "$qa/sqlite_recipient.py" "$PRIVATE/sqlite-filtered.zip" "$CRATE" \
  > "$PRIVATE/recipient.json"
```

Each build receives only the checked ZIP on standard input, read-only
system tools and libraries, and a fresh temporary filesystem in a
separate network namespace. The original crate stays outside. The build
uses `Makefile.linux-generic`, `main.mk` and system Tcl. It builds Lemon,
generates the parser from `src/parse.y` and uses the original header and
amalgamation generators in `tool/`. A failed comparison exits nonzero.

| Output | SHA-256 from complete tree and original crate | SHA-256 from filtered tree |
| --- | --- | --- |
| sqlite3.c | `0c657666d819f261cc4007526ad57e1669de9949df7a8ea847aa284a2bf0ee52` | `1667b9e8c5f9899fef734057a3374cc0c585ec8dd81fa93e0ca54a21472641b5` |
| sqlite3.h | `d6c84557261893439b341d2e6c35187ae3ea24fbfd843ad94616f72d89242b8c` | `59114192eef65d9428279ec4a4a433631f50d3ca20c202acdd49d2a6bb94fb39` |
| sqlite3ext.h | `48963abfefb41ac329ef9d706acb5eadba952a99a748285c9ded6b5e0942721b` | Same |

The filtered run verifies all 2,249 retained Fossil files. The checker
predicts the precise changes on a comparison copy of the crate files.
SQLite lists the omitted paths in the leading comment of `sqlite3.c`
and replaces the last four source ID characters with `alt1` in
`sqlite3.c` and `sqlite3.h`. That identifier is observable at runtime.
The checker leaves generator output untouched. Only `sqlite3ext.h`
appears in the filtered report's `crateMatch`.

Both variants ran with Python 3.12. A separate Python 3.13 run using
only the filtered input and crate returned the same second report.
Five synthetic tests passed on both interpreters. A separate complete
build with `configure --disable-tcl` and `make -j2 sqlite3.c` also
matched the three hashes.

## Operator decisions

- The source ZIP's `LICENSE.md` distinguishes the SQLite implementation
  from configuration helpers. The filtered copy excludes `configure`,
  `autosetup/` and `autoconf/` as described there. Retain the original
  notices, the [Fossil and Go credits](cargo-native-followup.md#sqlite-bindings-and-the-fossil-import)
  and the crate's bindings and license. Document the exclusions, date and
  source ID effect if using this layout.
- Before conveying the complete ZIP, review `autosetup/LICENSE` and the
  bundled Jim Tcl bootstrap separately. The headers in
  `autosetup/autosetup-config.guess` and `autosetup/autosetup-config.sub`
  specify GPL-3.0-or-later with a conditional exception for a program
  containing an Autoconf-generated configuration script. Retain their
  notices and provide the GPL text unless the exception is established.
  The ZIP contains no standalone GPL text. SQLite's general description
  of BSD-style helpers alone does not establish that exception.
- Decide which matching editable sources and instructions to supply
  under the [source delivery review](source-duties-e2845a6c.md).
  The ZIPs were temporary private test inputs. Neither was added to
  historical source kits or sent to recipients. This check did not
  repeat the final application link, validate historical access, or
  establish legal sufficiency of either layout.
