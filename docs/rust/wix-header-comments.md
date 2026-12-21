# Microsoft header references in the WiX 6.0.2 sources

**Keep original SDK header rights separate from the MIT grant for
Win32 metadata.** Microsoft's [disclaimer](https://github.com/microsoft/win32metadata/blob/d6d7983138d82991cdaf76f855dc0ab3b70bb8a5/LICENSE#L1-L4)
preserves the original header licenses. Obtain the applicable terms
and history before relying on permission to redistribute source text.
Public access alone cannot resolve this question.

## Two comparisons

The [reader](../../tools/rust-qa/prototype/msi/wix_header_trial.py)
compared both [selected original archives](wix-selected-texts.md).
Both files also matched the historical WiX TAR. It compared bytes
after the first `//`, trimming only surrounding whitespace. The report
lists all matching header line numbers, including repeated short labels.

| WiX source | Microsoft comparison | Exact matches | Trial edit |
| --- | --- | ---: | --- |
| [PatchInterop.cs](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core.Native/PatchAPI/PatchInterop.cs#L298-L512) | [PatchApi.h](https://github.com/microsoft/win32metadata/blob/d6d7983138d82991cdaf76f855dc0ab3b70bb8a5/generation/WinSDK/RecompiledIdlHeaders/um/PatchApi.h) | 45 of 51 | Omit 51 ordinary comments within lines 302–512 |
| [locutil.cpp](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/libs/dutil/WixToolset.DUtil/locutil.cpp#L44-L53) | [WinNls.h](https://github.com/microsoft/win32metadata/blob/d6d7983138d82991cdaf76f855dc0ab3b70bb8a5/generation/WinSDK/RecompiledIdlHeaders/um/WinNls.h) | 3 of 3 | Omit the trailing comments on lines 46, 49 and 52 |

The edited copies keep source attribution, notices, declarations, XML
documentation and line endings. No original archive changed. The
comparison cannot identify the historical header version, establish
authorship or determine copyright in a phrase. Assess API constants
and signatures separately. Other explicit references include WinError.h
in PatchInterop.cs, WinNT.h in LockPermissionsSymbol.cs, WinUser.h in
dpiutil.h, PathCch.h in path2utl.cpp and CommCtrl.h in thmutil.cpp.
The [five additional comparisons](wix-mask-review.md) distinguish
constant values from verbatim definitions and a separately attributed
access mask diagram. No blanket permission or infringement finding
follows from a match.

The Linux comparison rebuilt the managed code after the first edit.
The entire report matched the [regenerated DTF control](wix-dtf-history.md),
including checks on the other 25 assemblies, all 396 messages and 33
common CLI files. This variant still starts from the original texts.
It does not provide an acquisition route free of the comments. The
historical SDK and both product MSIs remain unchanged. For an authorized
source transfer keep the actual modifications and notices. Verify the
[separate WiX and AGPL obligations](wix-operator-e2845a6c.md#two-different-source-obligations)
and all earlier full source transfers. No evidence here places the
header comments in either installed product.

For a private comparison without staging those 54 comments on the
build host use the [edited source archive](wix-edited-texts.md).
The current variant also [regenerates 40 declarations and omits five XML summaries](wix-mask-review.md#regenerate-the-remaining-definitions).
The [three-file diagnostic](wix-sdk-notices.md#results-at-9d516c65)
recreated its earlier archive on the build host from unedited sources and
matched all six pairs. The host had access to the original comments.
The [earlier Windows
comparison](wix-sdk-notices.md#results-at-8d719ad9) verified identical
objects per target after applying the same two edits to staged originals.
It used a different source route and the corrected configuration.

## Repeat on Linux

Use a verified LF checkout of `3bec7a73d7ad5e2d6446f048503bd66660605cee`
and Python 3.12 or 3.13. Set `archives` to a private directory with
`texts-originals.zip` and `cli-originals.zip` obtained via the
[two Git selections](wix-selected-texts.md#acquire-selected-originals-directly-from-git).
For an authorized comparison place the three Microsoft files linked
above in `headers` with the exact names `LICENSE`, `PatchApi.h`
and `WinNls.h`. Use the raw Git blobs at the indicated revision.
The reader verifies all five hashes before comparing the contents.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3 -IB -m unittest discover -s "$m" -p 'test_wix_header_trial.py'
python3 -IB -m unittest discover -s "$m" -p 'test_wix_locale_trial.py'
python3 -IB "$m/wix_header_trial.py" compare "$archives" "$headers" | sha256sum
```

Expect eight tests and `222375ad5d6a093669ead27d454c21b4ba1f6aa824d22cd8e9cbaeaaf7e3f13c`.
The compiler comparison needs no Microsoft header downloads.
Prepare the [disconnected DTF control](wix-dtf-history.md#prepare-the-controlled-comparison)
and keep its patched project, catalog, inputs and environments. Stage
the additional reader from the new checkout before disconnecting.
From the original offline working directory with that checkout's copy
of the reader at `$reader` and the same .NET settings, run the following.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
echo "e2fdb80476d405d152d9c2e82e2c27adb710ef9ff31dd36dbc92cf2cc5ca9151  $reader" | sha256sum --strict -c -
(cd "project/$m" && sha256sum --strict -c -) <<'SUMS'
cbeee79c8a396ab2ff4d05c3824f8a961ab1e35a21031d54f3f35febe0ea10fc  wix_sdk_build.py
a9e3ba4aed226781e79f2bea54bffb3ef5c380f7de9f7dd94aa1c16271759b2f  wix_dtf_trial.py
SUMS
cp "$reader" "project/$m/wix_header_trial.py"
python3 -IB "project/$m/wix_header_trial.py" build managed.zip inputs windows linux Errors.txt > comments.json 2> comments.log
echo '4d57493de85593b5146d77702631fe6c29a3fe7bcd745024a6860c7bc1a62932  comments.json' | sha256sum --strict -c -
```

Both Python versions matched both hashes with the existing compiler
warnings. The managed check uses a temporary source tree. No WiX
program ran. The original build and this trial have distinct inputs.

## Local Windows object comparison

**Not run.** The [native recipe](../../tools/rust-qa/prototype/msi/wix_native_probe.py)
compiles locutil.cpp among 68 DUtil translation units. The reduced
[MinGW helper](../../tools/rust-qa/prototype/msi/wix_mingw.py) omits
that unit. Its output cannot validate this edit.

Use the [disconnected licensed x64 VM](wix-sdk-selected.md#local-windows-comparison),
a fresh standard account, short private NTFS temporary directory,
PowerShell 7.4+, x64 Python 3.13 and the verified LF checkout above.
Start from a clean shell outside any developer prompt. Set `$vs` to the
authorized Visual Studio root and `$texts` to the absolute path of the
verified `texts-originals.zip`. Keep the original notices with the inputs.
Run from the checkout root.

```powershell
$ErrorActionPreference = 'Stop'
$m = 'tools/rust-qa/prototype/msi'
py -3.13 -IB "$m/wix_locale_trial.py" $texts $vs
if ($LASTEXITCODE) { throw 'DUtil object comparison failed' }
```

Expect two different source hashes and one identical, nonempty
`locutil.obj` digest. The [reader](../../tools/rust-qa/prototype/msi/wix_locale_trial.py)
checks the compiler selection, stages one source and 64 headers,
and compiles at the same path twice with the original x64 flags.
It deletes the first object before recompiling. Both results must
have ordinary AMD64 COFF headers, bounded sections and nonempty code
in a `.text` or `.text$` section. Record diagnostics and the digest privately. It never links or runs
the result. Only input selection, the edit and synthetic object checks
ran on Linux. This comparison cannot replace the native SDK build,
product binding or independent recipient trial.
