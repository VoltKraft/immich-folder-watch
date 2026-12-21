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
| `tea/Makefile.in`, `tea/auto.def`, `tea/_teaish.tester.tcl.in` | The [original Teaish distribution](#teaish-originals) pairs these three unchanged files with its own copyright disclaimer. |
| `tea/configure` | SQLite's wrapper differs from Teaish. Its [three SQLite changes](#sqlite-specific-helpers) account for every line. |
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

## Teaish originals

The [Teaish repository](https://fossil.wanderinghorse.net/r/teaish)
directs automated readers to clone with Fossil. The public clone
succeeded with Fossil 2.26. The cloud proxy returned HTTP 426 to the
client directly, so a local adapter forwarded the unchanged clone
messages over HTTPS. The server received no project artifacts.

The [November 5, 2025 manifest](https://fossil.wanderinghorse.net/r/teaish/info/8177fad2e098b5e6a63f34e3f7782f1d70fc7fbcb09150d09029e517ebdf5db6)
has SHA3-256 `8177fad2e098b5e6a63f34e3f7782f1d70fc7fbcb09150d09029e517ebdf5db6`.
The [root LICENSE](https://fossil.wanderinghorse.net/r/teaish/file?name=LICENSE&ci=8177fad2e098b5e6a63f34e3f7782f1d70fc7fbcb09150d09029e517ebdf5db6)
dated April 7, 2025 explicitly disclaims copyright. The README repeats
the blessing. Crucially, [make-dist.sh](https://fossil.wanderinghorse.net/r/teaish/file?name=make-dist.sh&ci=8177fad2e098b5e6a63f34e3f7782f1d70fc7fbcb09150d09029e517ebdf5db6)
lines 18–24 copy that license beside the templates. The author's
`update-sqlite.sh` also maps the template, extension and module paths
into SQLite. Keep the distinct TclTLS and Autosetup notices.

For a private repeat, set `PRIVATE` to an empty directory and `TREE` to
the extracted `sqlite-src-3540100` directory. Only the clone needs
network access. Keep the dated license as a companion to the original
source receipt. The base ZIP omits it. The separate-download trial
includes it.

```bash
set -euo pipefail
umask 077
repo="$PRIVATE/teaish.fossil"
rev=8177fad2e098b5e6a63f34e3f7782f1d70fc7fbcb09150d09029e517ebdf5db6
fossil clone --no-open https://fossil.wanderinghorse.net/r/teaish "$repo"
test "$(fossil artifact "$rev" -R "$repo" | openssl dgst -sha3-256 | awk '{print $NF}')" = "$rev"
teaish_file() { fossil cat -R "$repo" -r "$rev" "$1"; }
teaish_file LICENSE > "$PRIVATE/Teaish-LICENSE"
echo "66b2473de6d906a3cdc0c2d1abe0891fbce4c703e70b547ea428c0aada25b514  $PRIVATE/Teaish-LICENSE" | sha256sum -c
for name in Makefile.in auto.def _teaish.tester.tcl.in pkgIndex.tcl.in; do
  teaish_file "teaish/$name" | cmp - "$TREE/autoconf/tea/$name"
done
for name in teaish.tcl teaish.test.tcl; do
  teaish_file "teaish/example/sqlite/$name" | cmp - "$TREE/autoconf/tea/$name"
done
for name in core.tcl feature.tcl tester.tcl; do
  teaish_file "teaish/autosetup/teaish/$name" | cmp - "$TREE/autosetup/teaish/$name"
done
```

All nine files matched the pinned Teaish manifest and SQLite bytes.
The April 7 license contains 268 bytes. SQLite's existing
`autoconf/tea/license.terms` has the same blessing without the date
or list markers. Keep the original text of each.

## SQLite-specific helpers

- **Extension wrapper.** The 20-line `autoconf/tea/configure` in
  3.54.1 has SHA-256 `e7816e8e34687c64227d507d350d03864ec80dab04ca4ed11dac7bc90603d96e`.
  Teaish's `teaish/configure` has `296354841c65b5e261c435e266825a42d789cfcccc60494cb1cac76d6f538424`.
  Replaying the SQLite mirror's [initial port](https://github.com/sqlite/sqlite/commit/19b070108749bb548e03c0b3aef850bd51486cb1),
  [out-of-tree correction](https://github.com/sqlite/sqlite/commit/71b7e44869b5cb42d2299bd13247a9c52357d1e6)
  and [canonical-tree support](https://github.com/sqlite/sqlite/commit/fdd37e9637f86aef6642bbadca235bb418e7413f)
  reproduced the SQLite file exactly. Preserve the SQLite extension
  blessing, wrapper and WorkWare terms together.
- **Driver and utility files.** SQLite's `autosetup/README.md` lines
  38–58 identify `sqlite-config.tcl` as extracted from its own
  `auto.def` and describe the two drivers. `proj.tcl` has its own
  dedication. Keep the SQLite and WorkWare notices together with the
  originals and the generated makefile inputs described above.
- **Tcl discovery.** The [Autosetup maintainer](https://github.com/msteveb/autosetup/issues/88#issuecomment-5322436134)
  explicitly excludes `find_tclconfig.tcl` from Autosetup. SQLite
  [moved it from tool/](https://github.com/sqlite/sqlite/commit/8d80ca2d1cab1f42a2430e249adcee28c19fd587)
  unchanged. Its old Fossil digest
  `e64886ffe3b982d4df42cd28ed91fe0b5940c2c5785e126c1821baf61bc86a7e`
  matches the Teaish copy. Applying the [August 18, 2026 change](https://sqlite.org/src/info/2df4fe72f74afb650e23c3643e61ec5bf8a3f1d163af9adbc4ce8ba4c1f895ec)
  reproduced SQLite's file at SHA-256
  `3fb29a5f2e59fb1512d2fc841169c894cfca1147de3278005fd1ab7505fd5679`.
  Preserve the credit to [Dan Shearer's submitted patch](https://sqlite.org/bugs/forumpost/778223d22549a1a1).
  The public thread confirms acceptance but contains no separate grant.

### The second copy of the Tcl patch

On August 16, 2026 Shearer also posted the patch to [Autosetup issue
88](https://github.com/msteveb/autosetup/issues/88). Applying that hunk
to the older Teaish copy independently reproduced all 671 bytes served
by both the [SQLite artifact](https://sqlite.org/src/raw/3394bcd1aad45d6af48262f50808d4f0ac4f1088ba8fa9d08f6b8b6cff80d219)
and the [3.54.1 path](https://sqlite.org/src/raw/autosetup/find_tclconfig.tcl?ci=555e07ef33f69a0957d24d8e555b702464a131d6f1607f4c3c1e4551e8e6ca76).
The [Autosetup license at the time](https://github.com/msteveb/autosetup/blob/ec1a00c5f5774850d55eca0026f146b1c6593b9a/LICENSE)
matched the WorkWare text inside SQLite at SHA-256
`679b9208e67df09977456d1d2ae4d885b9badf02c47b45a28cf95ee27c14cb18`.

[GitHub terms effective April 27, 2026, sections D.5–6](https://github.com/github/docs/blob/de34d5d495d1cd6e7e843075faae2d8f34e8fbb7/content/site-policy/github-terms/github-terms-of-service.md#6-contributions-under-repository-license)
distinguish public viewing from licensing contributions under repository
terms. The issue concerns a file the maintainer explicitly excludes from
Autosetup. The public evidence does not settle how D.6 applies to this
misdirected patch or whether a separate agreement supersedes it.

**Decision for the operator.** The original Teaish terms account for
the three generic templates. For the complete source layout, record
the SQLite-specific helper coverage, including the accepted Tcl
discovery change, with the operator's rights evidence. SQLite describes
an [affidavit policy](https://sqlite.org/copyright.html#notopencontrib)
and separately qualifies the scope of its dedication for build scripts.
Obtain confirmation of the applicable grant where the available records
do not establish it. WorkWare's license alone cannot cover the Tcl
discovery patch. The [filtered trial](sqlite-variant-e2845a6c.md)
avoids all 38 helper files but changes the source ID. For an exact
reconstruction, compare the two private layouts below. Neither changed
the historical packages or supplied anything to recipients.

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
inputs, 2,287 matching Fossil files and three crate matches.

**Still open.** This was a same-host reconstruction. No independent
person received the files. There was no application relink, package
change, historical remedy or distribution. Keep this trial separate from
the regular source kits and the [operator's delivery review](source-duties-e2845a6c.md).

## Separate SQLite helper downloads

The second ZIP includes `Teaish-LICENSE` and `helper-sources.tsv`.
It omits six files at the root of `autoconf/`, the Tcl extension README
and wrapper, and four files under `autosetup/`, including Tcl discovery.
Each row pins a path, SHA-256 and SQLite Fossil URL using the file's
SHA3-256 identifier. The selection identifies files for further review.
Whether each file requires a separate grant remains open.

**Producer.** From the review checkout use the base trial ZIP as `FULL`
and the [original license](#teaish-originals) as `TEAISH`. Set `PRIVATE`
to a new private directory and `CRATE` as above. The checker verifies
the complete inputs before writing the new ZIP.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
mkdir "$PRIVATE/recipient"
python3 -IB "$qa/sqlite_helpers.py" "$PRIVATE/recipient/split.zip" "$CRATE" \
  --split-from "$FULL" "$TEAISH" > "$PRIVATE/producer.json"
cp "$qa/sqlite_helpers.py" "$qa/sqlite_recipient.py" "$PRIVATE/recipient/"
cp "$CRATE" "$PRIVATE/recipient/libsqlite3-sys-0.40.0.crate"
```

**Source acquisition.** In the separate directory verify the ZIP
before using its file list. This step requires HTTPS access to SQLite,
Bash, curl, unzip and GNU coreutils. Keep the downloads private.

```bash
set -euo pipefail
umask 077
cd "$PRIVATE/recipient"
echo "6925c6a7cb49d59c1d74e492ae15b924c4f9d8d4518b14e35764d1136a41bddc  split.zip" | sha256sum -c
mkdir helpers
unzip -p split.zip helper-sources.tsv |
while IFS=$'\t' read -r name digest url; do
  mkdir -p "helpers/$(dirname "$name")"
  curl -fsSL --max-filesize 100000 --max-time 60 "$url" -o "helpers/$name"
  echo "$digest  helpers/$name" | sha256sum -c
done
```

**Offline replay.** From `$PRIVATE/recipient` run the following command.
The checker verifies the separate bytes and both hashes against the
pinned list before running the bootstrap. It restores the helpers in
memory and rechecks every Fossil file before regenerating SQLite.

```sh
env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3.13 -IB \
  sqlite_helpers.py split.zip libsqlite3-sys-0.40.0.crate \
  --helpers helpers > recipient.json
```

The two interpreters produced the same 113,724,033-byte ZIP. All twelve
upstream files matched, totaling 158,181 bytes. The Python 3.12 producer
and separate Python 3.13 replay yielded identical JSON, including 2,287
Fossil records, the original source ID through the three crate matches,
and the Teaish license digest. All 23 SQLite regression tests passed on
both interpreters.

**Delivery limit.** Under the [source delivery review](source-duties-e2845a6c.md)
the operator needs equivalent access, clear directions alongside the
binary and continued availability. A successful download today cannot
establish future availability or past access. Confirm the delivery route
and a lawful fallback before relying on the upstream server. This trial
does not authorize copying the twelve files into a distribution.
