# Visual Studio defaults for the private WiX build

The historical [SDK recipe](https://github.com/VoltKraft/immich-folder-watch/blob/e2845a6cfe4b4f342c2170cfa41317ab2933a243/tools/rust-qa/prototype/msi/wix_sdk_build.py#L288-L315)
calls `VsDevCmd.bat` for each target without specifying the compiler
or SDK version. Side-by-side installations can change the defaults.
The [diagnostic](../../tools/rust-qa/prototype/msi/wix_vs_inputs.py)
checks those choices before compilation. It leaves the public inputs,
build recipe and [recipient records](recipient-sdk-e2845a6c.md) unchanged.

The [extended check](operator-inventory.md#check-the-wix-reports)
covers all 16 retained reports across eight runs. Each archive
contained two JSON files. Verify actual compiler licenses separately.

## Before disconnection

Use a verified LF checkout at
`d2e8bc70bdfcc913e17c9f6cfea9cc8016713709` for this reader. Keep the
[original application and SDK observers](windows-installer-public-e2845a6c.md#prepare-and-repeat)
in their own directories. From the checkout root in a separate
Linux shell use Bash, GNU coreutils and Python 3.12 or 3.13.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3 -IB -m unittest discover -s "$m" -p test_wix_vs_inputs.py
vsAudit=$(mktemp -d)
cp LICENSE "$m/wix_vs_inputs.py" "$vsAudit/"
(cd "$vsAudit" && sha256sum --strict -c - <<'SUMS'
8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef  LICENSE
7ae05563c8ee427762c44060b6e0b3f868d5ed5532517aa3403a4c285bb54ef6  wix_vs_inputs.py
SUMS
)
printf '%s\n' "$vsAudit"
```

Expect six synthetic tests and both digests to pass. Stage only this
two-file directory for this check. Verify [host rights and installation](microsoft-operator-e2845a6c.md#hosted-use-and-local-reproduction)
independently. Keep compiler media and operator receipts private.

## Windows guest

**Not run on Windows.** Use the [licensed disconnected x64 VM](wix-sdk-offline-e2845a6c.md#build-in-the-windows-vm)
after the [temporary directory check](wix-dotnet-inputs.md#windows-guest).
Confirm that all adapters are disabled. In the same fresh PowerShell
7.4+ session with Python 3.13 x64, set `$vsAudit` to that private
directory, `$vs` to the trusted Visual Studio installation root and
`$vsReport` to a new file outside all input and build trees. Use
absolute paths. Do not preload a developer shell.

```powershell
$ErrorActionPreference = 'Stop'
$checker = Join-Path $vsAudit 'wix_vs_inputs.py'
if ((Get-FileHash $checker).Hash -ne '7ae05563c8ee427762c44060b6e0b3f868d5ed5532517aa3403a4c285bb54ef6') { throw 'Changed VS reader' }
if ((Get-FileHash (Join-Path $vsAudit 'LICENSE')).Hash -ne '8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef') { throw 'Changed project license' }
if (Test-Path -LiteralPath $vsReport) { throw 'Choose a new VS report path' }
py -3.13 -IB $checker installed $vs > $vsReport
if ($LASTEXITCODE -or (Get-FileHash $vsReport).Hash -ne '1128ba1cba8ad6b8818abca35a35da4f7601dd4ca95cea3f0225d8ba9b892c56') { throw 'Review Visual Studio defaults' }
```

Expect three separate developer prompts with x64 host and x86, x64
and ARM64 targets. Each must select MSVC 14.52.37025 and Windows SDK
and UCRT 10.0.26100.0. The comparison covers the versions and file
hashes of `cl`, `lib` and `link` per target, x64 `mc` and `rc`, and the
`Microsoft.Build.Framework.dll` and `Microsoft.Build.Utilities.Core.dll`
references from `MSBuild/Current/Bin`. The report omits paths and
environment settings. Preserve any failure and review the actual
installation and selected defaults before retrying. Keep the same
shell and installation for the [native build](recipient-sdk-e2845a6c.md#capture-after-a-fresh-native-build).

## Operator comparison

On Linux use the separate observer directory above and set `receipt`
to the authenticated [reduced SDK record](wix-sdk-offline-e2845a6c.md#hosted-windows-control-at-999ba07d)
from the original hosted control.

```bash
echo "540cd851274e1d3fa13b17dac8a1be0365d4d4b87782fb8e2d85516c43ae6ace  $receipt" | sha256sum --strict -c -
python3 -IB "$vsAudit/wix_vs_inputs.py" receipt "$receipt" | sha256sum
```

Expect the same report digest as above. Python 3.12 and 3.13 each
matched both layouts from that run and six [later diagnostic runs](wix-sdk-notices.md),
14 receipts in total. The reader checks the managed record before
extracting the reference hashes. The tool selections agree even when
the SDK packages differ. This diagnostic cannot verify the full
installation, tool entitlements, build results or actual receipt by
an independent recipient.
