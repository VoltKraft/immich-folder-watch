# Windows .NET files for the private WiX comparison

The [reader](../../tools/rust-qa/prototype/msi/wix_dotnet_inputs.py) at
`a9afb48580b5f731ba182af78d7838a4fc9096ca` compares a separately
provisioned Windows installation with the original Windows x64 ZIPs.
It covers the following eight versioned directories plus the shared
`dotnet.exe` from 10.0.401. It also checks the temporary directory
used for the historical Burn build. It never launches .NET.

| Subtree | SDK 6.0.428 / runtime 6.0.36 | SDK 10.0.401 / runtime 10.0.12 |
| --- | ---: | ---: |
| `sdk/<sdk>` | 2,533 | 3,757 |
| `packs/Microsoft.NETCore.App.Ref/<runtime>` | 284 | 348 |
| `host/fxr/<runtime>` | 1 | 1 |
| `shared/Microsoft.NETCore.App/<runtime>` | 224 | 189 |

Each SHA-256 covers the sorted compact JSON object mapping exact
slash-separated relative paths to file SHA-256 values. Added, changed,
renamed and missing files in these subtrees fail the comparison.
The host file has its own digest. This covers the 30 DLLs used by
the [input preview](wix-reference-terms.md#windows-support-and-notices),
Roslyn, NuGet packaging, runtime and reference files. It does not
identify which files actually loaded, check additional runtime
versions, authenticate Visual Studio or grant a right to supply tools.

## Linux preparation

First verify the recipient's own [use rights](wix-microsoft.md#windows-net-and-nuget).
Keep the original Windows ZIPs, all terms, dates and acquisition
evidence private. Use the LF checkout at the reader revision above,
Python 3.12 or 3.13, Bash and GNU coreutils. Set `media` to the absolute
directory containing `sdk6.zip` and `sdk10.zip` as in the [SDK
preparation](wix-sdk-offline-e2845a6c.md#prepare-private-inputs).
Run offline from the checkout root, separately from the SDK work area.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3 -IB -m unittest discover -s "$m" -p test_wix_dotnet_inputs.py
audit=$(mktemp -d)
cp LICENSE "$m/wix_dotnet_inputs.py" "$audit/"
(cd "$audit" && sha256sum --strict -c - <<'SUMS'
8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef  LICENSE
0647fd2abbdbfbcf4e44927b86a67d34d93b590d50978cc8aa9c0b5f30bc3d1d  wix_dotnet_inputs.py
SUMS
)
python3 -IB "$audit/wix_dotnet_inputs.py" media "$media" > "$audit/media.json"
echo "8d926b3e7c147f78e12fedccaafbc110890173d315093a5c98e0971d079e32bb  $audit/media.json" | sha256sum --strict -c -
```

Expect seven tests and 7,338 files in the resulting comparison.
Keep the reader and project license together for the guest. Keep the
media and extracted support DLLs outside that handoff. Preserve both
sets of [Windows notices](wix-reference-terms.md#windows-support-and-notices)
separately. A shared installation has only one root copy of the notices.

## Windows guest

**Not run on Windows.** Use the [licensed local Windows Server 2025 x64
guest](wix-sdk-offline-e2845a6c.md#build-in-the-windows-vm) after
provisioning, with adapters disabled. Use Python 3.13 x64 and
PowerShell 7.4+ in the 7.x series. Set `$audit` to the reader directory,
`$dotnet` to the intended x64 .NET root and `$tempRoot` to an empty,
short, private NTFS directory owned by the ordinary test account.
Use absolute paths. Set `$report` to a new absolute JSON file outside
the input and build trees. Keep this shell for the SDK preview and
compilation.

```powershell
$ErrorActionPreference = 'Stop'
$tool = Join-Path $audit 'wix_dotnet_inputs.py'
if ((Get-FileHash $tool).Hash -ne '0647fd2abbdbfbcf4e44927b86a67d34d93b590d50978cc8aa9c0b5f30bc3d1d') { throw 'Changed SDK reader' }
if ((Get-FileHash (Join-Path $audit 'LICENSE')).Hash -ne '8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef') { throw 'Changed project license' }
$dotnet = (Get-Item -LiteralPath $dotnet).FullName
if ((Get-Command dotnet.exe -CommandType Application | Select-Object -First 1).Source -ne (Join-Path $dotnet 'dotnet.exe')) { throw 'Check x64 .NET path' }
$env:TMPDIR = $env:TEMP = $env:TMP = $tempRoot
py -3.13 -IB $tool temp $tempRoot
if ($LASTEXITCODE) { throw 'Check temporary path and case handling' }
if (Test-Path -LiteralPath $report) { throw 'Choose a new report path' }
py -3.13 -IB $tool installed $dotnet > $report
if ($LASTEXITCODE -or (Get-FileHash $report).Hash -ne '8d926b3e7c147f78e12fedccaafbc110890173d315093a5c98e0971d079e32bb') { throw 'Review SDK differences' }
```

Expect Python to select the intended directory and find the same file
with two different spellings. The [original Burn recipe](https://github.com/VoltKraft/immich-folder-watch/blob/e2845a6cfe4b4f342c2170cfa41317ab2933a243/tools/rust-qa/prototype/msi/wix_burn.py#L73-L82)
compares lowercase names but passes `NetFxChainer.cpp` to the compiler.
Both source routes contain `netfxchainer.cpp`. On failure use a new
case-insensitive temporary path and retry. Preserve original spellings.

For the exact ZIP comparison expect the same report as on Linux. A
different servicing level, shared host or installer layout may explain
a difference. Keep the failure and record the applicable installation
and license evidence. Do not overwrite installed components to obtain
a match. A mismatch by itself does not establish a license violation.
Return to the [guest preview](recipient-sdk-e2845a6c.md#capture-after-a-fresh-native-build)
and keep the actual compilation and MSI receipts separate.

## Cloud evidence

In an isolated disconnected Linux namespace both Python versions read
the two complete authenticated ZIPs. Both also read a fresh temporary
tree populated from the eight named directories and the newer host.
All four reports had the recorded digest. Synthetic tests rejected a
changed ZIP, a different shared host, modified trees, links and Python
temporary-directory fallback. The case-sensitive Linux path failed the
Burn probe as expected. No actual Windows installation, NTFS check,
native compilation, load tracing or independent receipt was tested.
