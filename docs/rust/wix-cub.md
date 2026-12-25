# Microsoft validation code inside historical WiX downloads

The [24 original full TAR copies](wix-util-downloads.md#evidence-by-copy)
each contain both Windows Installer validation databases under
`src/wix/WixToolset.Core.Native/cubes/`. Their `Binary.*` streams
carry seven different x86 DLLs and six VBScript sources per TAR.
Two scripts repeat byte for byte across databases. This gives 11
distinct files and **168 DLL and 144 script occurrences** across
the 24 copies. These counts say nothing about recipient numbers.

| Database | DLL original filenames | Script functions |
| --- | --- | --- |
| `darice.cub` | `msiice.dll`, `msiice11.dll`, `msiice15.dll` | ICE08, ICE09, ICE32, ICE61 |
| `mergemod.cub` | `modice.dll`, `shrice.dll`, `shrice11.dll`, `shrice15.dll` | ICE08, ICE32 |

All seven DLLs have fixed file version `5.0.22621.755` and a Microsoft
copyright string. The scripts appear as readable source inside the
databases. They do not supply the DLL sources. Keep both databases
out of any proposed WiX source transfer. The [193-file diagnostic SDK](wix-operator-scope.md#wix-source-acquisition)
included the databases. Both original 179-file product SDKs omitted them.

## Operator review

Check the [applicable SDK terms](wix-microsoft.md#windows-sdk-and-visual-studio-rights)
and any independent permission for the databases and their embedded
code on the actual dates and delivery routes. The archived Microsoft
[SDK](https://learn.microsoft.com/en-us/legal/windows-sdk/redist),
[VS 2019](https://learn.microsoft.com/en-us/visualstudio/releases/2019/redistribution),
[VS 2022](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution)
and [VS 2026](https://learn.microsoft.com/en-us/visualstudio/releases/2026/redistribution)
HTML lists contained no literal filename for either database, the seven
DLLs or the four scripts. This narrow check leaves broader clauses,
directory grants and other agreements open. Keep actual access, source
provision and any corrective delivery evidence private.

## Offline comparison

Use Linux x64 with `memfd_create`, `/proc/self/fd`, 7-Zip 25.01 with
Compound support as `7z`, Bash, GNU coreutils and Python 3.12 or 3.13.
Set `sources` to an authorized private copy of the original WiX 6.0.2
source TAR.GZ. Disconnect and run from the observer checkout.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3 -IB -m unittest discover -s "$m" -p test_wix_cub.py
echo "9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30  $sources" | sha256sum --strict -c -
review=$(mktemp -d)
python3 -IB "$m/wix_cub.py" "$sources" > "$review/cubes.json"
echo "3f2fd6d650df1470a99eac5ed108a2a3e571c7f6b8f5ecf447ab8387ce2198af  $review/cubes.json" | sha256sum --strict -c -
```

The [reader](../../tools/rust-qa/prototype/msi/wix_cub.py) verifies the
TAR and both database digests before reading their respective contents.
Both Python versions passed five synthetic checks and produced the
same report with per-stream hashes. No validation code ran.
`sourceDeliveryVerified` and `distributionApproved` remain false.

For the separate filename check use the original four HTML captures
in the order above. In their private directory name them as shown.
A changed page needs a new comparison.

```bash
set -euo pipefail
sha256sum --strict -c - <<'SUMS'
8fafe31b0a810c71dcaead785f67833b1d0017bc3447ab8513ed85d099e67ce2  sdk.html
64d64b3eca99c40be723b64097f1598be021c882648079b44c5676714437ec8d  vs2019.html
b327a654cbf0d0894d5f3a82cd184cacd6b46d87fb3d5b48ec8258a8740655d0  vs2022.html
f9f88c4819fc0b610cdd9b2e7c5c4382628c47ddeffcd583d8b6fceed59b5975  vs2026.html
SUMS
pattern='(darice|mergemod)\.cub|(msiice|shrice|modice)(11|15)?\.dll|ice(08|09|32|61)\.vbs'
status=0
LC_ALL=C grep -ailE "$pattern" sdk.html vs2019.html vs2022.html vs2026.html || status=$?
test "$status" -eq 1
```
