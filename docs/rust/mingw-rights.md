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
