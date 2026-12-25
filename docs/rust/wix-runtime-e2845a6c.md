# Rebuilding the WiX helper runtime objects

**All 30 external objects retained by the alternative x64 helper
reproduced twice, including their debug data.** The [native
receipt](wix-mingw-e2845a6c.md#native-contributions-and-rights) covers
49 retained objects. Nineteen came from WiX and the remaining 30
from the cross toolchain. This is the helper in the [direct .NET 10
trial](wix-net10-e2845a6c.md). The product used the older MSVC helper.

## Check the edited helper inputs

For the [editable CLI](wix-edited-cli.md#prepare-editable-net-10-sources)
set `sources` to the absolute path of the verified `sources/` directory
and `llvm_archive` to the same pinned LLVM-MinGW tar.xz used to build
it. Use a disconnected Linux x64 guest, Bash, GNU tar, xz, coreutils,
Python 3.12 or 3.13 and a private executable temporary directory without
spaces with at least 2 GiB free. From an LF checkout at
`59f0c664b92ace9d527474cba9c2ef1bb4178fe4` run the following.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
area=$(mktemp -d)
python3 -IB -m unittest discover -s "$m" -p test_wix_helper_headers.py
python3 -IB "$m/wix_helper_headers.py" "$sources" "$llvm_archive" > "$area/headers.json" 2> "$area/headers.log"
echo "7e588f8f3edef3e8488dc1dab16ffa5fc65c6f54b0d6329209cdb3bae3e5de04  $area/headers.json" | sha256sum --strict -c -
```

Both interpreters passed three tests and matched the report. Clang
listed 400 distinct toolchain headers across all 23 translation units,
145 under Clang and 255 under the target tree including 23 C++ headers.
All units read the six files tested. The control removed MinGW's
stdarg.h and emptied the Clang avx512vlvp2intersect, avx512vp2intersect,
avxvnni and keylocker intrinsic headers in a fresh extraction. Emptying
msxml.h failed because atomutil.h uses IXMLDOMNode pointers at lines
89 and 115. A single forward declaration `struct IXMLDOMNode;` sufficed.

All 23 object hashes matched before and after the change and agreed
with the earlier native receipt. Only the removed path disappeared
from the dependency lists. Both links yielded `wixnative.exe` SHA-256
`c4b3fea5f2a9caf2ee094457fb67c59d214f53b9d6a5c59d874f2351228763d5`,
with six warnings per build. No Windows image was run or changed toolchain
delivered. This shows the helper can be reproduced without the original
contents of those six headers. Retain the applicable toolchain licenses
and check earlier copies separately. This trial is separate from the
30 linked runtime objects below and the historical Microsoft build.

## What the recipient needs

Use the [helper recipe](wix-upstream-e2845a6c.md#run-disconnected)
first. Retain the 143 adapted native files, managed sources, notices,
recipes and the actual operator evidence separately. For this comparison
use a Linux x64 host with Bash, Python 3.13, Bubblewrap with unprivileged
user namespaces, GNU make, GNU tar, coreutils, gzip, xz and 3 GiB of
temporary memory. No Windows execution or NuGet downloads are needed.
The fixed paths below exist only in the disposable namespace.
Using different directories changed the debug paths in 28 objects.

On an authorized preparation host start at the LF observer checkout.
Set `area` to the private absolute path holding the earlier
`llvm.tar.xz` and `native.json`. Keep the new sources with the
[offline reader](../../tools/rust-qa/prototype/msi/wix_runtime.py).
The [compiler-rt sources](https://github.com/llvm/llvm-project/tree/llvmorg-23.1.8/compiler-rt)
are specific to x64. The MinGW revision comes from the
[LLVM-MinGW build script](https://github.com/mstorsjo/llvm-mingw/blob/20261215/build-mingw-w64.sh#L18-L23).

```bash
set -euo pipefail
umask 077
echo "e7c038453fedfc5c267076528373f8fa05d1579595aafe1c5626720c8fe9a270  tools/rust-qa/prototype/msi/wix_runtime.py" | sha256sum --strict -c -
cp tools/rust-qa/prototype/msi/wix_runtime.py "$area/"
cd "$area"
mkdir -p compiler-rt/lib/builtins/x86_64
base=https://raw.githubusercontent.com/llvm/llvm-project/llvmorg-23.1.8/compiler-rt
for name in LICENSE.TXT lib/builtins/assembly.h lib/builtins/x86_64/chkstk.S; do
  curl -q -fsSL --proto '=https' --proto-redir '=https' "$base/$name" -o "compiler-rt/$name"
done
curl -q -fsSL --proto '=https' --proto-redir '=https' https://codeload.github.com/mingw-w64/mingw-w64/tar.gz/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875 -o mingw.tar.gz
```

Start in the prepared directory on the disconnected host. The script
checks the native receipt, all three LLVM files and both archive hashes
before compiling. It uses a new output directory. Save both reports
and the diagnostic log privately.

```bash
set -euo pipefail
umask 077
mkdir review
bwrap --unshare-all --clearenv --die-with-parent --new-session \
  --ro-bind /usr /usr --ro-bind /etc/alternatives /etc/alternatives \
  --ro-bind /etc/ld.so.cache /etc/ld.so.cache --symlink usr/bin /bin \
  --symlink usr/lib /lib --symlink usr/lib64 /lib64 --proc /proc --dev /dev \
  --tmpfs /tmp --tmpfs /home --ro-bind "$PWD" /inputs --bind "$PWD/review" /out \
  --setenv HOME /tmp --setenv PATH /usr/bin:/bin --setenv LANG C.UTF-8 --chdir /tmp \
  -- python3.13 -IB /inputs/wix_runtime.py /inputs /out/runtime.zip \
  >review/runtime.json 2>review/build.log
(cd review && sha256sum --strict -c -) <<'SUMS'
7e968e3bc6bc833ec63d280465ef1fab9ad1d839212b6c34e1d392c7f05e182a  runtime.zip
119b6553159aa5b6ba225acbae276ef88fdb437ad01ad12bbc99f05789ff3bba  runtime.json
SUMS
```

## Source and license boundaries

The receipt covers one MinGW startup file, twelve mingw32, seven
mingwex and nine UCRT archive members plus LLVM compiler-rt's x64
stack probe. It compares each rebuilt object to the digest of the
actual link input. It does not relink the helper, build a complete
runtime library or inspect the original product's MSVC code.

- The ZIP contains 43 original source, header and notice files plus
  the Clang blob list, report and checksums. Keep the [MinGW license
  and defaults](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/COPYING),
  AUTHORS, runtime notices, public domain dedications and disclaimers.
  Apply the project ZPL 2.1 default to the unmarked `cinitexe.c`.
  Keep the distinct dedication and credits in `pseudo-reloc.c`.
  Preserve the [compiler-rt license](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/compiler-rt/LICENSE.TXT)
  and the Apache-2.0 WITH LLVM-exception notices for the stack probe
  and assembly header. Keep the [Clang text](../../rust/audit/notices/llvm-23.1.8-clang-LICENSE.TXT)
  with applicable material.
- The report identifies 374 distinct inputs including generated
  `config.h` and 337 toolchain headers. Of 188 MinGW headers, 186
  matched the MinGW headers tree directly. The installed
  [pthread_signal.h](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-libraries/winpthreads/include/pthread_signal.h)
  matched the winpthreads copy and its MIT notice. The installed
  `_mingw.h` matched [its template](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-headers/crt/_mingw.h.in)
  after substituting `0xE00` and `0x601`. All 149 Clang headers
  matched the [23.1.8 Git objects](https://github.com/llvm/llvm-project/tree/llvmorg-23.1.8/clang/lib/Headers).
  Four contain individual MIT grants. Retain the exact notices when
  supplying covered copies.
- The [header control](mingw-rights.md#control-for-generated-and-mit-headers)
  ran again on these 30 objects. Eight originally read MinGW's
  GCC-derived `stdarg.h`. The second build removed that header from
  the include path, left Clang's own header in place and used empty
  temporary replacements for `msxml.h`, `pthread_signal.h` and the
  four MIT intrinsic headers. All objects matched byte for byte. Only
  the omitted header disappeared from the dependency lists. This
  documents reproducibility without those seven files' contents.
  Keep the source and rights for any originals supplied separately,
  including the [LGPL IDL](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-headers/include/msxml.idl#L1-L18).
- The ZIP omits installed compiler headers, full upstream trees, build
  machinery and tool binaries. The test still uses other installed
  headers, generated declarations and system imports. Dependency lists
  do not establish which inline passages are in a binary. Check any
  authorized delivery against the actual files and the [source access
  requirements](source-duties-e2845a6c.md#what-still-needs-to-accompany-the-work).
  The earlier WiX and Microsoft operator records remain necessary.
