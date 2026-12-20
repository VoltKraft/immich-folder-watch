# Windows support links and operator decisions at 6860e960

**Both support programs can be linked without Windows SDK libraries,
import hints from the original files or an MSI ordinal.** A Linux
cross-build from the candidate sources produced matching executable
sections for all four images. The files differ elsewhere. The private
0.2.2518 products, their original receipts and their acceptance
requirements remain unchanged. The trial covers the starter and the
MSI Binary action. It changes no license conclusion for the editor,
worker, notices or package.

## Evidence for a future build

The [observer](../../tools/rust-qa/prototype/msi/operator_obligations.py)
checks the candidate SHA-256 manifest, the original support archives,
portable files, two MSI digests and companion inventories. It binds
each source, architecture and image to its compiler receipt. Use the
[separate extraction check](candidate-6860e960.md#check-the-product-without-installing-it)
to compare the actual cabinets and Binary streams.

The candidate used SDK `kernel32.lib` for both programs, `user32.lib`
for the starter and `msi.lib` for the action. The Linux trial used the
pinned Rust compiler, only the target `core` and `compiler_builtins`
metadata, one Rust object per program, local import definitions and
`rust-lld /nodefaultlib`. Inline code can come from the Rust metadata.
Three comparisons extend the [earlier replay](../../tools/rust-qa/prototype/msi/rebuild-imports.md).

1. Using the recorded interface hints and ordinal 145 reproduces every
   byte of each original, including the guard in each MSI inventory.
2. Setting the named import hints to zero changes only the corresponding
   two-byte fields, nine per starter and five per guard. The guard still
   uses ordinal 145. Windows can search the export name table if a
   [hint](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#hintname-table)
   misses.
3. Deriving all names from the two pinned Rust extern blocks also
   removes the ordinal. The six guard imports now include
   [MsiSetPropertyW](https://learn.microsoft.com/en-us/windows/win32/api/msiquery/nf-msiquery-msisetpropertyw)
   by name. The observer checked the import sets, zero hints, two
   identical named links from each object and the complete raw bytes of
   the sole executable section against each original. The starter
   coincides with comparison 2. Guard import data changes further.

| Link | SHA-256 of the named image |
| --- | --- |
| x64 starter | `a127a2c0b5aba15f8ae0750ab5a6b1dbc04b574147aeaaf0901be00c652a29b7` |
| x64 guard | `89c249c0f7ae67db9c6d8d1ad84c306a115d2d69895a46e29a4b82e0f3483657` |
| Experimental ARM64 starter | `26beb2d3699ce1afd084b5892c7817d3e4901110abb289c2b42414e065864824` |
| Experimental ARM64 guard | `1b979007911649f233ae30d73dbdfc55afaf54906539c42f63b07735b1a534e4` |

The [MinGW-w64 definition](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt/lib-common/msi.def#L148)
also lists the name. The checked file had SHA-256
`2c2c26a6b1b95d8e42e869df2f239539469640bff275cf8b15a2782338f54401`.
It served only as an independent comparison. No definition from that
file entered the linker. Resolution on the supported Windows host
remains unverified.

## Repeat on Linux x64

Use Git with the full candidate commit available, Python 3.13 with xz,
the [pinned Linux toolchain](codex-cloud.md#prepare-the-environment)
and both target archives prepared as `$ruststd` in the
[replay instructions](../../tools/rust-qa/prototype/msi/rebuild-imports.md#repeat-the-comparison).
Set `$transfer` to the verified `IFW-6860e960-private-qa.zip` or its
extracted `archives` directory. From the repository root run

```bash
set -euo pipefail
umask 077
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
m=tools/rust-qa/prototype/msi
out=$(mktemp -d)
for suite in operator_obligations operator_notices rebuild_imports process_guard; do
  python3.13 -IB -m unittest discover -s "$m" -p "test_$suite.py"
done
rustc --edition=2024 --test "$m/process_guard.rs" -o "$out/test-guard"
"$out/test-guard"
python3.13 -IB "$m/operator_obligations.py" "$transfer" "$ruststd" > "$out/operator.json"
echo "31fc2ac0f90b3338b532c8edf7e9add004760a089a96fc91be285187c9dd6c0e  $out/operator.json" | sha256sum --strict --check -
```

All 19 Python and three Rust tests passed. No Windows program ran.

## Native checks still outstanding

Before adopting the named guard, use a standard account in the isolated
Windows x64 VM. Set `$python` to its verified 64-bit embedded Python
3.13 executable. In PowerShell compare the two system export addresses
without calling the function.

```powershell
@'
import ctypes as c
from pathlib import Path
import os
dll = c.WinDLL(str(Path(os.environ["SystemRoot"]) / "System32" / "msi.dll"))
named = c.cast(dll.MsiSetPropertyW, c.c_void_p).value
ordinal = c.cast(dll[145], c.c_void_p).value
if not named or named != ordinal:
    raise SystemExit("MSI export mismatch")
print("MSI export matched")
'@ | & $python -IB -
if ($LASTEXITCODE -ne 0) { throw "MSI export check failed" }
```

Expect `MSI export matched`. Missing or different exports prevent
adoption. A matching address still requires a new private package with
new pins and receipts, explicit validation of the named import and the
[Windows x64 trials](candidate-6860e960.md#windows-x64) on that build.
Check clean startup, refusal with editor or worker open, successful
upgrade after Quit, repair and removal with isolated profiles and
synthetic media. Keep the existing ordinal check for the original
products. ARM64 stays experimental with package builds only.

## Decisions for the operator

- **Original Microsoft inputs.** Check actual SDK installation and build
  rights under [§§1(a), 1(c) and 1(d)](wix-microsoft.md#windows-sdk-and-visual-studio-rights).
  The [REDIST list](https://learn.microsoft.com/en-us/legal/windows-sdk/redist)
  identifies released SDK libraries in the specified architecture
  directories. Apply §2(a) to any retained distributable code in the
  linked results. Preserve evidence of significant functionality,
  platform and setup restrictions, copyright and notices, downstream
  protections, indemnity and compatibility with
  [AGPL §§6, 10 and 12](wix-host-rights.md#before-any-external-transfer).
  Keep raw libraries and tool media private. The comparison establishes
  a way to avoid these inputs for future support links. It grants no
  permission for the original builds.
- **Other host use.** Even with these two links and the
  [independent message resource](wix-operator-scope.md#event-log-dll),
  the Windows WiX build and tests need their own coverage. Retain the
  applicable [provider or Enterprise agreement](wix-host-rights.md#selecting-the-actual-hosted-grant),
  user assignments, dates, purpose and VM authorization privately.
- **WiX.** [Run 91](wix-operator-history.md#source-builds-through-run-91)
  compiled the 179-file product tool independently under the WiX 6 §4
  route. Keep its modified sources and notices. Keep the
  [193-file diagnostic tool](wix-operator-scope.md#wix-source-acquisition)
  and its merge and validation inputs separate. For previous access to
  vendor binaries, reconcile the entity, use dates, direct or indirect
  revenue and support coverage against the
  [§§1–2 decision table](wix-license-07e3a7ef.md#resolving-the-operator-question).
  Record unresolved use privately for clarification. No account,
  payment, exemption, contractual approval or distribution clearance
  was verified.

## Regular packaging

The paired candidate workflow now uses [named imports](../../tools/rust-qa/prototype/msi/named_imports.py)
for the starter and action. The expected images are the four in the
table above. Each build validates the Rust extern declarations, creates
two temporary import libraries with the pinned Rust linker and checks
the entire result. Receipts bind the helper source and both generated
definitions. Preserve the helper in the full source kit. The guard
imports MsiSetPropertyW by name. Its old ordinal and SDK library hashes
remain historical evidence only.

The [message builder](../../tools/rust-qa/platform-logs/build_message_dll.py)
now writes the reviewed 100-byte resource directly from the pinned
Messages.mc and links the same two DLLs without mc.exe or rc.exe.
The separate desktop fixture and WiX compiler still need their own
toolchain and license review. No rights are inferred for prior use.

Use the Linux tools and `ruststd` from the comparison above and run

```bash
m=tools/rust-qa/prototype/msi
python3.13 -IB "$m/test_named_imports.py" --cross-link "$ruststd"
python3.13 -IB -m unittest discover -s "$m" -p 'test_*.py'
python3.13 -IB -m unittest discover -s tools/rust-qa/prototype/offline/windows -p test_replay.py
```

Expect eight matching PE hashes, two per table row, and passing
receipt and replay tests. Check the original Windows support archives
against these values on both architectures. Execute only the local x64
procedures above using isolated profiles and synthetic media. Keep the
new Windows products private until the outstanding reviews are complete.
