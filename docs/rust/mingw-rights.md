# Windows GNU LLVM runtime review

For [af03720d](candidate-af03720d.md) see the [actual file comparisons](msi-llvm-review.md).

**Keep this replacement private.** The [Linux cross-build](windows-gnullvm.md) can move the
editor and worker away from the Visual C++ startup libraries. It also
adds MinGW-w64 code to each executable. Windows supplies the Universal
CRT. No right to republish a Microsoft DLL, SDK or build image follows
from this test. The [existing MSI decisions](msi-license-0caf8165.md)
and [WiX operator review](wix-host-rights.md) still apply to those builds.

## What the library names mean

The 2026-12-19 probe used Rust 1.100.0 and the Linux x64
[llvm-mingw release](https://github.com/mstorsjo/llvm-mingw/releases/tag/20261215)
`llvm-mingw-20261215-ucrt-ubuntu-22.04-x86_64.tar.xz`, SHA-256
`7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be`.
The [ISC grant](https://github.com/mstorsjo/llvm-mingw/blob/75e3a85a31b8375785d5a8b1656b3c5bf1c5144a/LICENSE.txt)
covers the project's own scripts, wrappers and tests. The release recipe
defaults to [LLVM 23.1.8](https://github.com/mstorsjo/llvm-mingw/blob/75e3a85a31b8375785d5a8b1656b3c5bf1c5144a/build-llvm.sh#L20)
and [MinGW-w64 6bbf64ca with UCRT](https://github.com/mstorsjo/llvm-mingw/blob/75e3a85a31b8375785d5a8b1656b3c5bf1c5144a/build-mingw-w64.sh#L19-L21).
The [release workflow](https://github.com/mstorsjo/llvm-mingw/blob/75e3a85a31b8375785d5a8b1656b3c5bf1c5144a/.github/workflows/release.yml#L38-L44)
selects a successful push build. The [push run on the tagged commit](https://github.com/mstorsjo/llvm-mingw/actions/runs/49539111815)
produced `linux-ucrt-x86_64-toolchain`. The [upstream workflow](https://github.com/mstorsjo/llvm-mingw/blob/75e3a85a31b8375785d5a8b1656b3c5bf1c5144a/.github/workflows/build.yml#L52-L60)
overrides the versions with upstream branch tips only for scheduled or
manual builds. The recipe and matching notices support this source
mapping. The [CRT replay](#reproduce-the-retained-crt-objects) checks the selected MinGW objects.

The [Rust target](https://github.com/rust-lang/rust/blob/0ef1bc386059596dada8fb65b50425aab2ea637a/compiler/rustc_target/src/spec/base/windows_gnullvm.rs#L9-L25)
passes `-nolibc`, `--unwindlib=libunwind` and `-static-libgcc` to Clang
and explicitly requests `-lmingw32 -lmingwex -lmsvcrt`.
[Clang's runtime selection](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/clang/lib/Driver/ToolChains/MinGW.cpp#L61-L105)
and the [toolchain configuration](https://github.com/mstorsjo/llvm-mingw/blob/75e3a85a31b8375785d5a8b1656b3c5bf1c5144a/wrappers/mingw32-common.cfg)
explain why these flags alone establish neither a libgcc contribution
nor use of Microsoft's `MSVCRT.lib`.

The [MinGW-w64 configuration](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt/configure.ac#L264-L272)
selects the library installed as `libmsvcrt.a`. It matched `libucrt.a`
byte for byte on both targets.

| Target | SHA-256 of both archives |
| --- | --- |
| x64 | `55e5a0ed31e0664e8e9076466b98255b531d4adcb117ff84bbaae6dfcc6d2e0e` |
| Experimental ARM64 | `6461c3bb35bf94d1fc15c40cf74aaa590ca44d2a27977ba122da7ca957adc542` |

The [archive recipe](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt/Makefile.am#L4554-L4567)
combines API set imports with compiled MinGW-w64 helpers in
`libucrt_extra.a`. The [private API set definition](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt/lib-common/api-ms-win-crt-private-l1-1-0.def.in)
includes the six imports seen in the x64 worker, `memchr`, `memcmp`,
`memcpy`, `memmove`, `strchr` and `strrchr`. Check availability on the
supported Windows baseline. [Microsoft's deployment guidance](https://learn.microsoft.com/en-us/cpp/windows/universal-crt-deployment?view=msvc-170)
identifies UCRT as an OS component from Windows 10 and Server 2016.
Keep the system DLLs out of every payload and source bundle.

## Static code and notices

The x64 link maps contain nonempty sections from 31 MinGW-w64 objects
in the worker and 34 in the editor. Both include the first 31 entries.
The last two rows list the three editor additions. This count excludes
Rust code, ring, SQLite, LLVM and import descriptors. Review the
[CRT source lists](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt/Makefile.am)
again on any change of architecture, features or linker.

| Object origin | Members, omitting archive prefixes and suffixes | Direct source evidence |
| --- | --- | --- |
| Startup | `crt2` from `crt/crtexe.c` | Explicit public domain dedication with `DISCLAIMER.PD` |
| mingw32 | `_newmode`, `dllargv`, `gccmain`, `merr`, `pseudo-reloc`, `pseudo-reloc-list`, `tlssup`, `wildcard`, `xncommod`, `xthdloc`, `xtxtmode` | Same dedication |
| mingw32 | [cinitexe](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt/crt/cinitexe.c) | Unmarked, retain [ZPL 2.1](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/COPYING) under the project default |
| mingwex | `CRT_fp10`, `__mingw_setusermatherr`, `guard_dispatch`, `loadcfg`, `mingw_cfguard_support` | Explicit public domain dedication |
| mingwex | `mingw_fprintf`, [mingw_pformat](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt/stdio/mingw_pformat.c#L10-L52) | Keith Marshall permits redistribution and modification. Floating-point formatting also uses Lucent material. |
| mingwex | [gdtoa](https://github.com/mingw-w64/mingw-w64/tree/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt/gdtoa) members `dmisc`, `gdtoa`, `gmisc`, `misc` | David M. Gay, Lucent permissions and disclaimer |
| ucrt_extra | `__initenv`, `__p___initenv`, `ucrt___local_stdio_printf_options`, `ucrt__getmainargs`, `ucrt_amsg_exit`, `ucrt_fprintf`, `ucrt_vfprintf` | Explicit public domain dedication |
| mingwex, editor only | [hypotf](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt/math/hypotf.c) | References `DISCLAIMER` and includes [complex_internal.h](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt/complex/complex_internal.h), both ZPL 2.1, copyright 2009 and 2010 |
| ucrt_extra, editor only | `sincos`, `sincosf` | Explicit public domain dedications in both wrappers |

On experimental ARM64 the worker retained 23 MinGW-w64 objects.
Relative to the x64 list, it omits `CRT_fp10`, `guard_dispatch`, both
formatting objects in mingwex and all four gdtoa objects. The ARM64
editor retained those 23 plus the same three additions as on x64.
The [ARM math recipe](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt/Makefile.am#L1427-L1437)
puts `sincos` and `sincosf` in mingwex. Both wrappers use the same
public domain source files. Keep the complete runtime notices.

Follow [upstream packaging advice](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/COPYING.MinGW-w64/COPYING.MinGW-w64.txt#L4-L21).
Include the complete [runtime notices](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/COPYING.MinGW-w64-runtime/COPYING.MinGW-w64-runtime.txt)
with every copy and in the installed documentation. Preserve source
notices, Lucent copyrights, grants and disclaimers. Avoid promotional
use of the names and trademarks. Mark changed ZPL files prominently
with dates. Keep the Keith Marshall notices and public domain disclaimer
with the sources. The runtime file's Cephes paragraph reports uncertainty.
No Cephes object appeared in either x64 list. If one enters a build,
resolve its precise terms or replace it before distribution.

## Reproduce the retained CRT objects

The [Linux replay](../../tools/rust-qa/prototype/offline/windows/mingw_crt_headers.py)
uses 34 translation units and nine local headers from the upstream CRT.
It verifies their joint SHA-256 and the compiler archive before compilation.
Clang's `-MD` records dependencies during each compile, including system
headers. The two debug path flags reproduce the original build paths.
The checks compare complete COFF bytes, including debug records.
For ARM64X the startup object stays intact. LLVM AR separates the ARM64
and ARM64EC members in libraries. The application uses the ARM64 members.
No Windows binary runs during the check.

The local builds from `da881746` passed the following comparisons.
The compiler receipts and executables came directly from the two
isolated Linux builds. Recheck each candidate against its own archives.

| Target | Editor / worker CRT objects | Distinct inputs across both | Units reading MinGW stdarg.h | Units reading corecrt_stdio_config.h |
| --- | --- | --- | --- | --- |
| x64 | 34 / 31 | 382 | 10 | 9 |
| Experimental ARM64 | 26 / 23 | 230 | 7 | 7 |

The earlier stand-alone probes found [Clang's stdarg.h](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/clang/lib/Headers/stdarg.h).
The CRT builds also opened [MinGW's GCC-derived header](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-headers/crt/stdarg.h#L1-L26)
in `crtexe`, `dllargv`, `merr`, `pseudo-reloc`, `tlssup`, `ucrt__getmainargs`
and `ucrt_amsg_exit`. On x64 add `gdtoa/misc.c`, `mingw_fprintf` and
`mingw_pformat`. Removing the MinGW header in the temporary compiler
tree and rebuilding all 17 units dropped just that input. Every object
remained byte-identical. These objects can therefore be reproduced
without relying on the GCC-specific exception for Clang. Use that
reproduction path if providing corresponding source. Review any
redistribution of the original header separately.

The only detected "Wine project" marker was in
[corecrt_stdio_config.h](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-headers/crt/corecrt_stdio_config.h).
It explicitly dedicates its declarations and macros to the public
domain and references `DISCLAIMER.PD`. The two dependency sets contained
no GNU Lesser or Library General Public License marker. The marker check
cannot identify uncredited origins. Other native code, generated IDLs,
future headers and the standalone toolchain remain outside this result.
Review any further Wine-derived code under
[LGPL 2.1 sections 5–6](https://www.gnu.org/licenses/old-licenses/lgpl-2.1.html).

Run in Bash from the repository root on Linux x64 with Python 3.13,
curl, GNU tar, xz, a private executable temporary directory without
spaces and 500 MiB free. Use the original private compiler ZIPs after
checking their workflow identity and digests. Set `REV` to their full
source commit and `ARCHIVES` to the directory containing both ZIPs.
Omit all three arguments on the last line to check just the CRT
against the pinned release.

```bash
set -euo pipefail
umask 077
review=$(mktemp -d)
printf '%s\n' "$review"
mw=6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875
llvm=llvm-mingw-20261215-ucrt-ubuntu-22.04-x86_64.tar.xz
curl -fsSL "https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/$llvm" -o "$review/llvm.tar.xz"
curl -fsSL "https://codeload.github.com/mingw-w64/mingw-w64/tar.gz/$mw" |
  tar -xzC "$review" "mingw-w64-$mw/mingw-w64-crt"
offline=tools/rust-qa/prototype/offline/windows
python3.13 -IB -m unittest discover -s "$offline" -p test_mingw_crt_headers.py
x64="$ARCHIVES/windows-compiler-x64-$REV.zip"
arm64="$ARCHIVES/windows-compiler-arm64-$REV.zip"
TMPDIR="$review" python3.13 -IB "$offline/mingw_crt_headers.py" \
  --llvm "$review/llvm.tar.xz" --crt "$review/mingw-w64-$mw/mingw-w64-crt" \
  --revision "$REV" --x64 "$x64" --arm64 "$arm64" > "$review/crt.json"
```

Expect four passing tests and a JSON report with 60 object entries,
17 `withoutGccHeader` lists and, when supplied, four validated image
digests. A different object, input set in the control or unexpected
license marker stops the check. Preserve the report privately.

## LLVM, threads and Rust imports

All four trial binaries also retained five [libunwind sources](https://github.com/llvm/llvm-project/tree/llvmorg-23.1.8/libunwind/src)
through `libunwind.a`. Each of `Unwind-seh.cpp`, `UnwindLevel1-gcc-ext.c`,
`UnwindLevel1.c`, `UnwindRegistersSave.S` and `libunwind.cpp` declares
`Apache-2.0 WITH LLVM-exception`. The GCC extension name describes an
interface. The [runtime recipe](https://github.com/mstorsjo/llvm-mingw/blob/75e3a85a31b8375785d5a8b1656b3c5bf1c5144a/build-libcxx.sh#L116-L133)
also builds libc++ with static libc++abi and selects compiler-rt.
For example, LLVM's [x64](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/compiler-rt/lib/builtins/x86_64/chkstk.S)
and [ARM64](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/compiler-rt/lib/builtins/aarch64/chkstk.S)
stack probes carry the same SPDX identifier. Distinguish references
to these symbols from retained archive members and Rust compiler builtins.

The [LLVM exception](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/compiler-rt/LICENSE.TXT#L208-L243)
waives Apache sections 4(a), (b) and (d) for portions embedded in
object form through compilation. Use full notices for linked libraries
without relying on this exception. Preserve source attributions, mark
changed files and include relevant NOTICE entries and third-party terms.
The GPLv2 clause does not address AGPL-3.0-only. Review standalone
libraries separately. Keep the toolchain out of the application bundle.

If [winpthreads](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-libraries/winpthreads/COPYING)
contributes code, retain both the project's MIT text and the Lockless
BSD three-clause terms, including the binary notice and no-endorsement
condition. Preserve the file-specific copyrights as well. The 2011
notice in `COPYING` omits later years such as 2026 in
[thread.c](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-libraries/winpthreads/src/thread.c).
Check for [bootstrap archive](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-libraries/winpthreads/Makefile.am#L41-L50)
members too. [dll_math.c](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-libraries/winpthreads/src/libgcc/dll_math.c)
has separate University of California BSD terms.

No separate winpthreads, libc++, libc++abi or compiler-rt
member appeared in any of the four lists. Check the full maps, embedded
archives, headers and runtime DLL dependencies before excluding them.

Both cached [windows-rs target crates](https://github.com/microsoft/windows-rs/tree/db06b51c2ebb743efb544d40e3064efa49f28d38/crates/targets)
at 0.52.6 matched `rust/Cargo.lock`. Each `lib/libwindows.0.52.0.a`
contains 20,551 short imports and 1,113 regular COFF objects containing
only `.idata$2` through `.idata$6` sections, 371 of each. These describe
imports. The two editor links and the ARM64 worker selected the
matching import archive. Retain Microsoft Corporation's MIT text under
the crates' `MIT OR Apache-2.0` choice. The archive SHA-256 values are
`7d7617eae9e20e8026c39861f3c59906772bc8370996b9de45d12f53e4c78465`
(x64) and
`cd18bd02383f76d06385b08252519dc0244b56db48f40ac3f5a30dbc376156bc`
(ARM64). Check Rust's own target libraries separately.

## Reproduce the LLVM members

The [independent libunwind comparison](../../tools/rust-qa/prototype/offline/windows/unwind_sources.py)
pins five translation units and 18 headers from
[LLVM 23.1.8](https://github.com/llvm/llvm-project/tree/8bd1f7f0e77138b8a5a310dd1d74e74510aa32a3/libunwind).
All 23 declare Apache-2.0 WITH LLVM-exception. The audit omits the
GCC-derived MinGW header entirely. All ten COFF members reproduced
byte for byte. The compiler recorded 317 external headers for x64 and
191 for ARM64. The same public domain `corecrt_stdio_config.h` carried
the sole Wine or GNU license marker found by this check.

Run after the CRT comparison with Bubblewrap and Python 3.13 installed
under `/usr`. Reserve 1 GiB of executable temporary space. An ARM64
assertion includes the exact POSIX source path to `Registers.hpp`.
Mount the reviewed tree at that path in the private namespace only.
A compiler prefix mapping produced Windows backslashes and a different
COFF checksum. The original source path reproduces both exactly.

```bash
python3.13 -IB -m unittest discover -s "$offline" -p test_unwind_sources.py
python3.13 -IB "$offline/unwind_sources.py" --fetch "$review/unwind"
origin=/home/runner/work/llvm-mingw/llvm-mingw/llvm-project/libunwind
bwrap --unshare-all --die-with-parent --new-session --clearenv \
  --setenv PATH /usr/bin:/bin --setenv LC_ALL C.UTF-8 --ro-bind /usr /usr \
  --ro-bind /etc/ld.so.cache /etc/ld.so.cache --ro-bind /etc/alternatives /etc/alternatives \
  --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --proc /proc --dev /dev --tmpfs /tmp --ro-bind "$PWD" /repo --chdir /repo \
  --ro-bind "$review/unwind" "$origin" --ro-bind "$review/llvm.tar.xz" /llvm.tar.xz \
  --ro-bind "$x64" /x64.zip --ro-bind "$arm64" /arm64.zip -- \
  python3.13 -IB "$offline/unwind_sources.py" --llvm /llvm.tar.xz \
  --revision "$REV" --x64 /x64.zip --arm64 /arm64.zip > "$review/unwind.json"
```

Expect two passing regression tests, five exact member hashes for
each target and four PE hashes matching the compiler receipts. This
covers the observed unwind objects. Review [Rust target libraries](windows-rust-std.md)
and any separate compiler-rt contribution independently.

## Runtime terms for the four af03720d files

The [grant comparison](../../tools/rust-qa/prototype/offline/windows/mingw_grants.py)
binds the [original installer evidence](msi-llvm-review.md) to each
image, the installed notices and the reproduced objects. These choices
cover the **MinGW portions only**. They leave the original companions
and their `NOASSERTION` fields unchanged.

| Application | MinGW objects | Selected terms for that component |
| --- | ---: | --- |
| x64 editor | 34 | `ZPL-2.1 AND SMLNJ AND LicenseRef-MinGW-w64-PD AND LicenseRef-MinGW-w64-pseudo-reloc AND LicenseRef-MinGW-w64-Marshall` |
| x64 worker | 31 | Same as x64 editor |
| Experimental ARM64 editor | 26 | `ZPL-2.1 AND LicenseRef-MinGW-w64-PD AND LicenseRef-MinGW-w64-pseudo-reloc` |
| Experimental ARM64 worker | 23 | Same as ARM64 editor |

Each file also includes five LLVM unwind members under
`Apache-2.0 WITH LLVM-exception`. Keep Microsoft's MIT notice for the
windows-rs import descriptions in both packages. The x64 worker did
not select that import archive. Other Rust, native and data inputs
remain separate parts of the [file review](msi-llvm-review.md#per-file-findings).

### Matching rights to material

- The [project default](../../rust/audit/notices/mingw-w64-COPYING)
  covers unmarked material including `cinitexe.c`. The unmarked
  `gd_arith.h` and `gd_qnan.h` supply numeric and architecture macros.
  The editor also uses `hypotf.c` and `complex_internal.h`. Preserve
  both the 2009–2013 project notice and the 2009, 2010
  [disclaimer](../../rust/audit/notices/mingw-w64-DISCLAIMER).
  All three copies of the five conditions and disclaimer match
  [ZPL-2.1](https://github.com/spdx/license-list-data/blob/v3.27.0/json/details/ZPL-2.1.json).
  Retain notices in sources and accompanying binary materials. Mark
  modified files with prominent change notices and dates. Obtain
  written permission for endorsements and separate trademark rights.
- The [public domain statement](../../rust/audit/notices/mingw-w64-DISCLAIMER.PD)
  and the specific `pseudo-reloc.c` dedication differ. The latter
  expressly permits use, modification and free distribution. Preserve
  both texts and the credits to Egor Duda and Kai Tietz. Keep the two
  local references separate. Neither warrants a substitute CC0 grant.
- Keith Marshall permits redistribution and modification without
  copyright restriction in `mingw_fprintf.c`, `mingw_pformat.c` and
  `mingw_pformat.h`. The third local reference preserves his permission
  and warranty exclusion. His floating-point formatting code also
  uses David M. Gay's work. Retain the additional Lucent terms.
- The [credits](../../rust/audit/notices/mingw-w64-credits.txt)
  include the four source-specific Lucent notices below. Each grant
  matches the [SMLNJ template](https://github.com/spdx/license-list-data/blob/v3.27.0/json/details/SMLNJ.json).
  Its copyright, advertising name, warranty subject and liability
  subject are variable. The second “that” is optional. The
  [dtoa template](https://github.com/spdx/license-list-data/blob/v3.27.0/json/details/dtoa.json)
  requires the entire notice in all software copies and has a different
  disclaimer. The author's name alone cannot identify the grant.

| Lucent notice | Source |
| --- | --- |
| 1997, 1999, 2001 | `stdio/mingw_pformat.c` |
| 1998 | `gdtoa/dmisc.c`, `gdtoa/gmisc.c`, `gdtoa/gdtoa.h` |
| 1998, 1999 | `gdtoa/gdtoa.c`, `gdtoa/misc.c` |
| 1998–2000 | `gdtoa/gdtoaimp.h` |

Keep all four dated copyrights in every x64 copy. Include the
permission and warranty disclaimer in supporting documentation.
The [full runtime text](../../rust/audit/notices/mingw-w64-COPYING.MinGW-w64-runtime.txt)
also carries the combined 1997–2001 notice. Keep the entire set in
both packages and installed documentation. Avoid publicity using the
name of Lucent or its entities without prior specific written permission.
If using these expressions in SPDX 2.3 include the matching
`hasExtractedLicensingInfos` records from the report. The local
references have meaning only with their exact texts.

### Control for generated and MIT headers

The generated `msxml.h` lacks the source license marker. Its input
[msxml.idl](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-headers/include/msxml.idl#L1-L18)
credits Mike McCormack and Vijay Kiran Kamuju in 2005 and specifies
`LGPL-2.1-or-later`. The input SHA-256 is
`ab36062291217bf947830643c6831739876398ebfa38436023c6c0d16bfd1d88`.
Both CRT sets and both unwind builds opened the generated header.
The CRT also opened `pthread_signal.h` with its 2013–2016 MinGW MIT
notice. Four x64 Clang intrinsic headers carry MIT terms.

In a temporary compiler tree we removed the GCC-derived `stdarg.h`
and supplied independent empty files at the other six paths. The
report identifies all six originals by path and digest. All 60 CRT and
ten unwind objects still matched every byte. These reproductions use
none of the six headers' contents. Keep the empty replacements in
the reproduction instructions and assess any actual redistribution
of original headers, IDLs or tools independently. This control covers
only the identified members.

### Repeat the grant comparison

Use the previous Bubblewrap prerequisites and the original `af03720d`
reports `crt.json`, `unwind.json` and `delta.json` in `$reports`.
Use the reviewed compiler archive, MinGW CRT source tree and 23 LLVM
source files from the preceding comparisons. This run needs 500 MiB
of executable temporary space.

```bash
offline=tools/rust-qa/prototype/offline/windows
python3.13 -IB -m unittest discover -s "$offline" -p test_mingw_grants.py
origin=/home/runner/work/llvm-mingw/llvm-mingw/llvm-project/libunwind
mw=6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875
bwrap --unshare-all --die-with-parent --new-session --clearenv \
  --setenv PATH /usr/bin:/bin --setenv LC_ALL C.UTF-8 --ro-bind /usr /usr \
  --ro-bind /etc/ld.so.cache /etc/ld.so.cache --ro-bind /etc/alternatives /etc/alternatives \
  --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --proc /proc --dev /dev --tmpfs /tmp --ro-bind "$PWD" /repo --chdir /repo \
  --ro-bind "$review/unwind" "$origin" --ro-bind "$review/llvm.tar.xz" /llvm.tar.xz \
  --ro-bind "$review/mingw-w64-$mw/mingw-w64-crt" /crt --ro-bind "$reports" /reports -- \
  python3.13 -IB "$offline/mingw_grants.py" --reports /reports --llvm /llvm.tar.xz \
  --crt /crt > "$review/grants.json"
sha256sum "$review/grants.json"
```

Expect four passing tests and SHA-256
`4505dcfd875586ed26d37ab06c7ba501192f6e640b6bede074164bbcbbce0199`.
Verify new link evidence before reusing the conclusions for another build.

## Worker SQLite and ring evidence

The [native worker check](../../tools/rust-qa/prototype/offline/windows/worker_native_sources.py)
uses fresh release builds of the two dependencies in an isolated Cargo
library. It never runs the library or either Windows application.
It verifies the original crate archives against the locked SHA-256
values, compares all 413 vendor files and requires the resolved registry
versions and checksums to be in the worker lock. The private library
selects ring 0.17.14 and bundled libsqlite3-sys 0.40.0. It uses the
workspace SQLite flags including `SQLITE_OMIT_LOAD_EXTENSION`.

For each retained C or assembly object the compiler log must identify
the reviewed source and the actual output file. Both the object and
its unique copy in the fresh Rust library must have the recorded SHA-256.
For preassembled x64 inputs the archive member must match the original
crate file. Every comparison uses the full COFF bytes, including any
debug records. Preserve the paths in the command below. Moving the
source tree changed the ring hashes in a control build.

| Worker | SQLite C | ring C | ring pre-generated assembly compiled | ring objects copied directly | Matched |
| --- | ---: | ---: | ---: | ---: | ---: |
| x64 | 1 | 12 | 0 | 12 | 25 |
| Experimental ARM64 | 1 | 9 | 11 | 0 | 21 |

For `af03720d` the source map comes from the
[original MSI review](msi-llvm-review.md) with SHA-256
`593734e210b957937df9e1ecc7515093e64cf3425e8592b70293881cff1d8767`.
The SQLite input is the 3.54.1 amalgamation in `sqlite3/sqlite3.c`.
Retain its public domain statement and keep the Rust bindings'
separate terms. Keep the [SQLite and ring source notices](msi-notice-terms.md),
including SQLite's additional Fossil and fpfmt material.

Across the two targets the twelve distinct ring C inputs have two
types of license headers. Keep the ISC copyright and permission text
in every copy for `aes_nohw.c`, `montgomery_inv.c`, `ecp_nistz.c`,
`gfp_p384.c`, `limbs.c` and `poly1305.c`. Preserve the Apache-2.0
terms and credits for `cpu_intel.c`, `crypto.c`, `curve25519.c`,
`mem.c`, `montgomery.c` and `p256-nistz.c`, and for the 21 distinct
generator scripts recorded in the source map. Retain the license
overview, BoringSSL terms, additional attributions in the files and
the separate once_cell notices. The check
identifies the exact supplied assembly or COFF used. It did not
regenerate the 12 prebuilt objects or the 11 assembly files from
their upstream generators. Apply the source-specific permissions and
review the rest of the worker independently.

### Repeat the worker object comparison

Use Linux x64, Python 3.13, Bubblewrap, GNU tar, xz, and 1 GiB of free
executable temporary space. Prepare the [reviewed Cargo source caches
and GNU LLVM toolchain inputs](windows-gnullvm.md#independent-compiler-comparison-at-af03720d).
The repository must contain the reviewed host compiler and both original
`.crate` files in `artifacts/rust/cargo-home/registry/cache/ifw-originals`.
Set `inputs` to the directory containing `llvm.tar.xz`, `x86_64.tar.xz`
and `aarch64.tar.xz`, and `prior` to the saved `af03720d` review JSON.
For another candidate use the full `revision` and independently verified
compiler ZIPs in `archives`. The current receipts provide the worker
image and member digests. The set of reviewed source paths must still
match. Omit the archives bind and both corresponding arguments for the
original comparison.

```bash
set -euo pipefail
umask 077
offline=tools/rust-qa/prototype/offline/windows
python3.13 -IB -m unittest discover -s "$offline" -p test_worker_native_sources.py
bwrap --unshare-all --die-with-parent --new-session --clearenv \
  --setenv PATH /usr/bin:/bin --setenv LC_ALL C.UTF-8 --ro-bind /usr /usr \
  --ro-bind /etc/ld.so.cache /etc/ld.so.cache --ro-bind /etc/alternatives /etc/alternatives \
  --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --proc /proc --dev /dev --tmpfs /tmp --tmpfs /home/runner/work/_temp \
  --ro-bind "$PWD" /repo --chdir /repo --ro-bind "$inputs" /inputs \
  --ro-bind "$prior" /prior.json --ro-bind "$archives" /archives -- \
  python3.13 -IB "$offline/worker_native_sources.py" --inputs /inputs --review /prior.json \
  --archives /archives --revision "$revision" > "$reports/worker-native.json"
sha256sum "$reports/worker-native.json"
```

Expect five passing regression tests and the counts above.
`sourceIdentity` distinguishes `compiled` from `crate-object`. The
`exactObject` field inherited from the earlier review identifies
preassembled inputs only. The original `af03720d` run produced SHA-256
`89412437971d2ca3ccfed73b349ab936ed073247acc32d08c4f578a8f3225c0e`.
The paired compiler ZIPs for `c77a5a00379ad3899d7860458a85ad81f07f77d2`
matched the recorded workflow digests. Both worker images and all 46
members passed the comparison. The input source hashes stayed fixed.
The two SQLite members and twelve direct x64 members matched the
previous bytes. All 32 compiled ring members had new hashes and
reproduced exactly under the new revision paths. Report SHA-256
`bf4c0e45c91d657070bb653ce0ba5f3df01c0fe833ef694587b258880aa14804`.
No package approval follows from this report.

## Recheck the upstream notices

Run in Bash on Linux with curl, SHA-256 tools and access to GitHub.
The private directory collects reference texts only. Expect eleven
`OK` lines. The release's `LICENSE.TXT` and both target runtime notices
matched the `llvm` and `runtime` rows respectively.

```bash
set -euo pipefail
umask 077
review=$(mktemp -d)
printf '%s\n' "$review"
cd "$review"
mw=https://raw.githubusercontent.com/mingw-w64/mingw-w64/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875
ll=https://raw.githubusercontent.com/llvm/llvm-project/llvmorg-23.1.8
curl -fsSL "$mw/COPYING" -o zpl
curl -fsSL "$mw/DISCLAIMER" -o disclaimer
curl -fsSL "$mw/DISCLAIMER.PD" -o pd
curl -fsSL "$mw/COPYING.MinGW-w64-runtime/COPYING.MinGW-w64-runtime.txt" -o runtime
curl -fsSL "$mw/mingw-w64-libraries/winpthreads/COPYING" -o winpthreads
for part in llvm clang compiler-rt libunwind libcxx libcxxabi
do
  curl -fsSL "$ll/$part/LICENSE.TXT" -o "$part"
done
sha256sum --check <<'HASHES'
99a69660981156c21336fdb5661f89341b013c94e4bf9e1c7467b4745718397f  zpl
039ed6b4f31bb7fb97e733170b58cc435335352e4745734fcfd113877fdaf340  disclaimer
87f33608570312a0f2a9745edcb2527275df813b13982e8c3b3f893d88a4141a  pd
1db8da07b436c68833c0673ffee3d9fcb2526047f3820b81661865dfedc79a1f  runtime
63263614cdd29f2f93cba85e992f041b31f9fc7b4033692f31269489a8a1b177  winpthreads
8d85c1057d742e597985c7d4e6320b015a9139385cff4cbae06ffc0ebe89afee  llvm
ebcd9bbf783a73d05c53ba4d586b8d5813dcdf3bbec50265860ccc885e606f47  clang
1a8f1058753f1ba890de984e48f0242a3a5c29a6a8f2ed9fd813f36985387e8d  compiler-rt
b5efebcaca80879234098e52d1725e6d9eb8fb96a19fce625d39184b705f7b6d  libunwind
539dd7aed86e8a4f12cbdd0e6c50c189c7d74847e4fecc64ce2c6ee3a01da38b  libcxx
e2b35be49f7284a45b7baca8fc7b3ab7440e7902392b2528a457816b5bb2a15c  libcxxabi
HASHES
```

**Still untested** are the full reconstruction of every build tool,
recipient use of corresponding source and installation on Windows. For
any future candidate retain the link maps alongside the exact binaries,
verify the package against them and repeat the [local acceptance tests](acceptance.md)
on isolated Windows x64. ARM64 remains experimental.
