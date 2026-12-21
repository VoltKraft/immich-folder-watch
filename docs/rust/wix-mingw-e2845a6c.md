# Cross-building the native WiX 6.0.2 helper for e2845a6c

**The alternative 34-file compiler builds on Linux x64.** The two changes
from the actual MSI compiler are `wixnative.exe` and the restored
attribution in `wix.exe.config`. All 32 managed files match. The
[original 179-file SDK](wix-sdk-build.md#product-binding), both MSI
receipts and all four product packages remain unchanged. No Windows
code ran. The alternative has no binding or installation result.

## What was compiled

The [native recipe](../../tools/rust-qa/prototype/msi/wix_mingw.py)
checks the [860-text selection](wix-recipient-e2845a6c.md) and both
native project lists. It compiles all six wixnative and 17 of 68
unconditional DUtil translation units. No Burn stub, merge module,
MSVC tool, Microsoft Windows SDK installation or Windows binary is
needed for this native step. The managed step still requires the
[separately provisioned Microsoft inputs](wix-microsoft.md#windows-net-and-nuget).

The adaptation changes 25 files and adds `compat.h`. It preserves all
25 original .NET Foundation credits. It narrows precompiled headers to
the selected modules, omits the unused merge header, supplies missing
annotation macros and uses C++20 variadic macros. Scalar assignments
remain at their original positions after separating declarations to
allow jumps to cleanup labels. The recipe uses explicit wide string
formats in three calls, including the cabinet callback. The upstream
[declaration](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/libs/dutil/WixToolset.DUtil/inc/certutil.h#L13-L18)
takes a single pointer where the [implementation](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/libs/dutil/WixToolset.DUtil/certutil.cpp#L25-L30)
returns an allocated buffer through a pointer to a pointer. The trial
uses the implementation's signature and converts the returned buffer
to a byte pointer at encoding. No runtime equivalence is assumed.

Clang reported two constant comparisons in `aclutil.cpp`, two incomplete
enum switches in `dutil.cpp` and `fileutil.cpp` and two redundant `extern`
declarations in `strutil.cpp`. Roslyn retained CS1701 for
System.IO.Compression. Recheck these before adopting the compiler.

## Native contributions and rights

The AMD64 console image has 144,896 bytes, zero timestamp, ASLR, DEP,
CFG and no delay imports. LLVM reported 41 CFG function entries. Its
107 direct imports use five system DLLs and nine system UCRT API sets
(38 symbols, including `memcpy` and `memmove` via the private API set).
Check Windows exports and dynamically loaded modules in the VM. No
direct VC runtime import appeared. The 53 linker inputs and 11,199
archive entries had no match to the [34 known VC objects](../../tools/rust-qa/prototype/gnullvm-inputs.json).
This comparison cannot exclude every Microsoft contribution or grant
redistribution rights.

| Objects with nonempty mapped sections | Source and operator action |
| --- | --- |
| 19 WiX | Preserve the complete adapted native tree and [MS-RL](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/LICENSE.TXT#L21-L28). Recheck attribution, patent and trademark limits and compatible binary terms for any copy. |
| 1 startup and 12 from `libmingw32.a` | [crt2u](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt/Makefile.am#L1940-L1943) uses `crt/ucrtexe.c` including `crtexe.c`. The Unicode argument wrapper is `crt/udllargc.c`. Both carry public domain dedications. Retain the [reviewed defaults](mingw-rights.md#static-code-and-notices), including ZPL 2.1 for `cinitexe`. |
| 7 from `libmingwex.a` | Five reviewed math and CFG members plus [stack_chk_fail](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt/ssp/stack_chk_fail.c) and [stack_chk_guard](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt/ssp/stack_chk_guard.c). Both added sources identify public domain status and `DISCLAIMER.PD`. |
| 9 from `libmsvcrt.a` | This is the LLVM-MinGW UCRT archive at SHA-256 `55e5a0ed31e0664e8e9076466b98255b531d4adcb117ff84bbaae6dfcc6d2e0e`. In the [same runtime revision](https://github.com/mingw-w64/mingw-w64/tree/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt) the additional `misc/__p___winitenv.c`, `misc/__winitenv.c`, `misc/ucrt__wgetmainargs.c` and `stdio/ucrt__vsnprintf.c` and `stdio/ucrt__vsnwprintf.c` all carry explicit public domain dedications. Keep the disclaimer. |
| 1 LLVM compiler-rt | [chkstk.S](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/compiler-rt/lib/builtins/x86_64/chkstk.S) identifies Apache-2.0 WITH LLVM-exception. Retain the [full terms](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.8/compiler-rt/LICENSE.TXT), source credits and applicable notices. |

This maps the observed names to the upstream sources. It does not
recompile those libraries or resolve all inlined headers. Keep the
tool on an authorized build host. For any proposed distribution of
the tool, provide the source for every file containing WiX code with
MS-RL, including the actual changes, and address all linked inputs.
The private native directory alone omits third-party runtime sources,
their separate terms and the managed inputs. It is not a delivery kit.
For the application keep the actual compiler changes and build scripts
with the [source review](source-duties-e2845a6c.md#what-still-needs-to-accompany-the-work).
This alternative cannot document the original MSVC tool or resolve
[earlier vendor use](wix-operator-history.md).

## Repeat from the one-commit project

Use a fresh private Linux x64 directory and Bash. Follow the
[detached restore](wix-recipient-e2845a6c.md#restore-the-compiler-trial-without-an-observer-checkout)
through the tracked tree check. In advance provision the two additional
recipes from the observer's `tools/rust-qa/prototype/msi` under
`extra`, and the [pinned LLVM-MinGW archive](windows-notebook-e2845a6c.md#reproduce-the-isolated-compile)
as `llvm_archive`. Use absolute paths. Disconnect the network and
keep the producer checkout and its caches unmounted. The native step
can run separately with only the restored project, CLI selection,
first extra script and LLVM-MinGW. The combined check also needs the
managed prerequisites. No .NET SDK or LLVM toolchain is supplied.

```bash
set -euo pipefail
umask 077
cd "$work/project"
m=tools/rust-qa/prototype/msi
(cd "$extra" && sha256sum --strict -c -) <<'SUMS'
e3e5464ab910ba4bda1b944ddec5ff4ad6e94c56b4b387ddb0761683314d43f9  wix_mingw.py
e620f7b0b2fbd76aedac0ab842f6dee2eb4fdde0155ee5a13ab98dd40e1a00be  wix_mingw_cli.py
SUMS
echo "7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be  $llvm_archive" | sha256sum --strict -c -
mkdir "$work/llvm"
tar -xJf "$llvm_archive" --strip-components=1 -C "$work/llvm"
for name in wix_mingw.py wix_mingw_cli.py; do
  test ! -e "$m/$name"
  cp "$extra/$name" "$m/"
done
python3.13 -IB "$m/wix_mingw.py" "$kit/cli.zip" "$work/llvm" \
  --private-output "$work/native" > "$work/native.json"
cmp "$work/native.json" "$work/native/receipt.json"
python3.13 -IB "$m/wix_mingw_cli.py" "$kit/cli.zip" "$work/native/wixnative.exe" \
  "$downloads" "$dotnet" "$windows_support" > "$work/combined.json"
(cd "$work" && sha256sum --strict -c -) <<'SUMS'
c4b3fea5f2a9caf2ee094457fb67c59d214f53b9d6a5c59d874f2351228763d5  native/wixnative.exe
5a52a91d3d7d5a189d281f24e474729f9cf4c285dc1512b38d9cce5999c18d62  native.json
092be6f7ed767cc1edb7e604df085ea894f7a693be39dfbdebce9e9f7fdb3b53  combined.json
SUMS
git diff --exit-code HEAD
```

Both Python 3.12.14 and 3.13.5 produced these hashes on Debian 13
in disconnected namespaces. The combined trial used the same helper
digest in a separate clean restore. The native directory contains 143
source and project files, two terms files, the helper and receipt.
The [combined reader](../../tools/rust-qa/prototype/msi/wix_mingw_cli.py)
checks every managed digest, binding metadata and seven redirects.
It deletes the temporary compiler. A real independent recipient has yet
to verify access, provisioning and reconstruction on another machine.

## Local Windows x64 check still required

**Not run.** Use a fresh licensed offline Windows Server 2025 x64 VM,
PowerShell 7.4+, x64 Python 3.13, .NET Framework 4.8 or later and the
[managed prerequisites](wix-recipient-e2845a6c.md#local-windows-x64-check-still-required).
Keep the original MSI acceptance snapshot separate. Use the same
operator's checked private helper in `$helper` and set `$zip`,
`$downloads`, `$dotnet` and `$support` to the CLI selection, NuGet
directory, x64 Windows .NET root and SDK `tools\net472` support
directory. Use the observer checkout with the two new scripts.
No installer is launched. The fixture binder deliberately runs the
alternative compiler only with `--bind-fixtures`.

```powershell
$ErrorActionPreference = 'Stop'
$m = 'tools/rust-qa/prototype/msi'
py -3.13 -IB -m unittest discover -s $m -p test_wix_mingw.py
if ($LASTEXITCODE) { throw 'Observer tests failed' }
$json = py -3.13 -IB "$m/wix_mingw_cli.py" $zip $helper $downloads $dotnet $support --bind-fixtures
if ($LASTEXITCODE) { throw 'Synthetic binding failed' }
$r = $json | ConvertFrom-Json -AsHashtable
if ($r.compilerSha256 -ne 'cc284cc87d3df627faaba9fc66cf1051a191ccbe43f207a5f11d44130627089d' -or
    $r.cliFiles.Count -ne 34 -or !$r.wixExecuted -or $r.installed -or $r.distributionApproved -or
    ($r.changed -join ',') -cne 'wix.exe.config,wixnative.exe') { throw 'Wrong trial' }
foreach ($arch in 'x64','arm64') {
    $t = $r.targets[$arch]
    if (!$t.sha256 -or $t.sha256 -ne $t.repeatedSha256) { throw "Repeat failed for $arch" }
}
```

Expect two identical synthetic bindings per target with the
[original database and cabinet checks](wix-sdk-build.md#synthetic-msi-qualification).
New tool hashes change fixture package IDs. The original qualification
still requires its own pinned compiler. Also compare `enumcab`,
`extractcab` and `certhashes` with the original helper before considering
replacement. Successful synthetic binding would leave the full product
rebuild, upgrade, repair and removal checks outstanding.

### Compare the four native commands

**Not run.** On the same offline guest, point `$original` to the
locally built x64 helper from the approved original SDK. Supply a
locally signed, synthetic PE fixture as `$signedFixture`. Use an
embedded Authenticode signature with a SHA-1 certificate thumbprint
available locally. Keep test keys outside the comparison. The helper
uses cache-only trust queries. Use a short ASCII temporary root.

```powershell
$signature = Get-AuthenticodeSignature -LiteralPath $signedFixture
if (!$signature.SignerCertificate) { throw 'Missing test certificate' }
@'
from hashlib import sha256
from pathlib import Path
import subprocess, sys, tempfile
old, new, signed = (Path(s).resolve(strict=True) for s in sys.argv[1:4])
pins = ['88ea9573c965ea88c9476aea2da27fb34c7ebbf6e5e5f7852e7b7cf9c48b6db4',
        'c4b3fea5f2a9caf2ee094457fb67c59d214f53b9d6a5c59d874f2351228763d5']
assert [sha256(p.read_bytes()).hexdigest() for p in (old, new)] == pins
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    source = root / 'sample \u00fc.txt'
    source.write_bytes(b'isolated')
    results = []
    for index, tool in enumerate((old, new)):
        folder = root / str(index)
        output = folder / 'output'
        output.mkdir(parents=True)
        cab = folder / 'sample.cab'
        def run(*args, lines=''):
            return subprocess.run([tool, *args], input=lines.encode(), cwd=folder, check=True,
                                  stdout=subprocess.PIPE, timeout=60).stdout.splitlines()
        made = run('smartcab', cab, '3', '1', lines=f':\r\n{source}\tSample\r\n\r\n')
        assert made == [b'sample.cab\tsample.cab\tSample'], made
        listing = run('enumcab', cab)
        assert len(listing) == 1 and listing[0].split(b'\t')[:2] == [b'Sample', b'8']
        unpacked = run('extractcab', cab, output)
        assert unpacked == [b'Sample'] and (output / 'Sample').read_bytes() == source.read_bytes()
        cert, = run('certhashes', lines=f':\r\n{signed}\r\n\r\n')
        name, key, thumb, result = cert.split(b'\t')
        assert key and thumb.decode().upper() == sys.argv[4].upper() and result == b'0x0'
        results.append((made, listing, unpacked, cert, cab.read_bytes()))
    assert results[0] == results[1]
print('All four native comparisons passed')
'@ | py -3.13 -IB - $original $helper $signedFixture $signature.SignerCertificate.Thumbprint
if ($LASTEXITCODE) { throw 'Native comparison failed' }
```

Expect equal cabinet bytes and command output, the original eight
synthetic bytes after extraction and the fixture's certificate thumbprint.
Investigate any mismatch before further use. This check covers neither
multi-volume cabinets nor every certificate format.
