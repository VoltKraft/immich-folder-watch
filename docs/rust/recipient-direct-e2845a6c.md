# Direct WiX compiler with the historical MSI builder

**The compiler and the recipe passed on Linux. Windows binding and an
independent recipient remain untested.** The [observer](../../tools/rust-qa/prototype/msi/recipient_direct.py)
at `1e985ff8` uses the original `e2845a6c` checkout in a temporary
directory. The four [acceptance packages](candidate-e2845a6c.md) and
production jobs are unchanged. Never install or distribute these trials.

## Evidence and limits

We recovered the direct selection from 857 original WiX texts and the
MIT text, then built the LLVM-MinGW helper offline. Two disconnected
Linux sessions on the same Cloud host used Python 3.12 and 3.13. Each
restored the project, verified the original x64 recipe and computed
the new identity from the same product files. Each rebuilt the managed
compiler and checked all 143 retained native texts, both terms files,
the helper and its receipt. Both used the same locally produced helper.
There were six Clang warnings in the native build and one CS1701 warning
per managed build. Windows loader behavior remains unverified.

The historical packaging code accepted a temporary ZIP containing only
the 34 compiler files under `tools/net472/x64/`. It extracted the same
files as the [standalone build](wix-mingw-e2845a6c.md). Only the helper
and the configuration with its original copyright differ from the product
compiler. No MSVC input, Burn stub, DTF error catalog, .NET 6 SDK or
full WiX TAR was required on this path. The historical `sdkSha256` field
here identifies the temporary ZIP. It cannot attest to a full SDK.

| Measurement | SHA-256 |
| --- | --- |
| Native receipt | `5a52a91d3d7d5a189d281f24e474729f9cf4c285dc1512b38d9cce5999c18d62` |
| Native helper | `c4b3fea5f2a9caf2ee094457fb67c59d214f53b9d6a5c59d874f2351228763d5` |
| Compiler file map | `cc284cc87d3df627faaba9fc66cf1051a191ccbe43f207a5f11d44130627089d` |
| Temporary ZIP, 8,319,859 bytes | `4f77158ed95fc203837eda735245ed58ea2143390f3f49f28e6ad72193b60099` |

The Cloud control checked both original archives separately. Each MSI had
exactly one ASCII PackageCode. Replacing that field in memory and then
reversing the change recovered the original SHA-256. These are **predictions**.
Any additional byte change in the product, guard, cabinet or database
must fail the native x64 comparison.

| Target | Offset | Predicted PackageCode | Predicted MSI SHA-256 |
| --- | ---: | --- | --- |
| x64 | 16876 | `{385DAE06-2FBF-51D3-9743-B37D59ED0991}` | `e70b956e9bc4f262f21458fca3e69965ec6abd5a42825e065adddcab933f0479` |
| Experimental ARM64 | 16888 | `{B87858A7-EB2F-54F1-A5EF-623E60DC71A5}` | `e5ed1b2a5275775f7713a5a6fa40c186a010ee08ffa1f903de9bd547644de019` |

## Operator controls

Use the verified [original archives](candidate-e2845a6c.md#verify-the-transfer)
as `archives` on a private Linux x64 host. Use Bash, GNU coreutils and
Python 3.12 or 3.13 from the root of the LF observer checkout. Keep
these two inputs away from the recipient exercise.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
rev=e2845a6cfe4b4f342c2170cfa41317ab2933a243
out=$(mktemp -d)
python3 -IB -m unittest discover -s "$m" -p test_recipient_direct.py
python3 -IB "$m/recipient_direct.py" project x64 "$archives/private-rust-msi-x64-$rev.zip" > "$out/x64.json"
python3 -IB "$m/recipient_direct.py" project arm64 "$archives/private-rust-msi-arm64-experimental-$rev.zip" > "$out/arm64.json"
(cd "$out" && sha256sum --strict -c - <<'SUM'
e4f6f485e41140cbd9977a8710fcb9ef9f2dd276ebaa8b89480f2cf204915592  x64.json
bbc7e95ddefdcc4332b7d09ef1061e3f3f8ea45f8b7ead981eccce3c5f49e132  arm64.json
SUM
)
```

## Rehearse without either installer

Start from the three verified [public reconstruction inputs](windows-installer-public-e2845a6c.md#verify-the-handoff-separately)
in `private`. The Cloud control reused their previously matched originals.
Use a clean Debian 13 x64 profile, Git, a temporary filesystem with
hard links, 3 GiB free and the tools above. Verify the observer separately.
Copy just the following files, disconnect and run the first comparison
in the new directory. No compiler inputs are needed yet.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
trial=$(mktemp -d)
cp "$private"/{project.pack,payload.zip,build.json} "$trial/"
cp "$m"/{recipient_direct,recipient_notices,recipient_msi,wix_recipient,wix_sources,wix_mingw,wix_mingw_cli,wix_cli_inputs}.py LICENSE "$trial/"
cd "$trial"
echo '65274eb6db70df2077d47569d37e2614544c1a4b12927c151ae63b28852442b9  recipient_direct.py' | sha256sum --strict -c -
python3 -IB recipient_direct.py replay project.pack payload.zip build.json > pre.json
echo '5ef874f9e48040b459647ecc1f6b1642bff290232aa38708b1116d8b8be259a4  pre.json' | sha256sum --strict -c -
```

Prepare the [unpatched 857-text trial](wix-dtf-trial.md#disconnected-linux-comparison)
through `cmp native.json native/receipt.json` in a separate private
directory called `work`. Use independently provisioned Linux .NET
10.0.401 as `dotnet`, the [six pinned packages](wix-sdk-offline-e2845a6c.md#prepare-private-inputs)
as `downloads` and the complete Windows x64 .NET 10.0.401 ZIP as `win10`.
Use absolute paths. No pre-extracted Windows support tree is needed.
Run in the same trial directory, still offline.

```bash
set -euo pipefail
umask 077
export DOTNET_ROOT="$dotnet" DOTNET_CLI_HOME=$(mktemp -d)
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_PROCESSOR_COUNT=3
export DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
python3 -IB recipient_direct.py replay project.pack payload.zip build.json --compile "$work/cli.zip" "$work/native" "$downloads" "$dotnet" "$win10" > compiler.json
echo 'a98ab8c0f9c7f1bd2b3fd7a59224b775ad5d1a060ccec90497dccd25bff74c99  compiler.json' | sha256sum --strict -c -
```

Expect `compiled=true` and false values for `sdkBuilt`, `productMsiBuilt`,
`installed` and `distributionApproved`. The private control archive
`IFW-1e985ff8-direct-review.zip` has SHA-256
`ff5bb2020473101bce641de52496e19b990faf36ed5ca032c5d46d951dfa553e`.
Its `build.json` is the compiler report named `compiler.json` above.
Keep it separate from the original product receipt.

## Local Windows binding

**Not run.** Use the same operator's licensed disposable Windows Server
2025 x64 VM with a standard test account, Git, x64 Python 3.13, Windows
PowerShell 5.1, PowerShell 7.4+ in the 7.x series, .NET Framework 4.8+
and Windows x64 .NET SDK 10.0.401. Verify the [four native commands](wix-mingw-e2845a6c.md#compare-the-four-native-commands)
separately before considering a replacement. Use a clean snapshot for
the product test. Disable all adapters, record the time zone and run
the [Rust preparation and checks](windows-recipient-e2845a6c.md#prepare-native-rust-from-two-public-files)
in a new session. Retain `$rust`. Use short absolute private NTFS paths
without spaces. Set `$trial` to a fresh copy of the twelve trial inputs,
`$work` to the private CLI and native directory, `$downloads` to the
six packages, `$win10` to the complete ZIP and `$scratch` to a new
temporary directory outside all inputs. Preserve the console log separately.

```powershell
$ErrorActionPreference = 'Stop'
Set-Location $trial
New-Item -ItemType Directory -Path $scratch | Out-Null
$env:TEMP = $env:TMP = $scratch
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE = '1'
$env:DOTNET_NOLOGO = '1'
$dotnet = Split-Path (Get-Command dotnet.exe).Source
if ((Get-FileHash recipient_direct.py).Hash -ne '65274eb6db70df2077d47569d37e2614544c1a4b12927c151ae63b28852442b9') { throw 'Observer changed' }
py -3.13 -IB recipient_direct.py replay project.pack payload.zip build.json --compile "$work\cli.zip" "$work\native" $downloads $dotnet $win10 --bind $rust direct.json
if ($LASTEXITCODE) { throw 'Direct compiler or product comparison failed' }
$r = Get-Content -Raw direct.json | ConvertFrom-Json -AsHashtable
if (!$r.compiled -or !$r.productMsiBuilt -or !$r.actual.originalMatchedAfterCodeComparison -or
    $r.sdkBuilt -or $r.installed -or $r.distributionApproved -or $r.compiler.files.Count -ne 34) { throw 'Unexpected trial' }
Get-FileHash direct.json
```

Require two equal synthetic packages per target, matching database and
cabinet checks and the predicted fixture codes
`{A9E125EB-7D18-5E1B-B75E-DCD4542C3819}` and
`{94794AA6-37FA-5E33-826A-0284998B6E93}` for x64 and ARM64 respectively.
Then require freshly built messages and guard, two identical x64 bindings,
the projected digest, full reverse comparison and CRLF receipt SHA-256
`1236de67e554b104acddb14060e4ed50e2b10501fede2b1ed849a565aa89a6ea`.
Keep the report and log. Dispose of the VM after review. A difference
requires investigation. Leave the historical reference values intact.

## Operator decisions

- **Microsoft.** The complete Windows .NET SDK ZIP passed its release
  SHA-512. Its 19 support libraries and two terms files matched the
  [separate support evidence](wix-mingw-e2845a6c.md#compare-the-21-support-dlls),
  as did all six NuGet archives. Only AccessControl and CodePages supply
  matching DLLs from those packages. Retain both MIT and third-party
  texts. The temporary compiler ZIP omits the surrounding licensing
  materials. Keep it private and provision each host under its own
  [applicable terms](wix-microsoft.md#windows-net-and-nuget). This
  route avoids supplying a prebuilt compiler. Historical use, host
  entitlement and any prior transfers still require operator evidence.
- **WiX.** Keep originals, complete MS-RL, changes, configuration
  credit, [SimpleJson notice](wix-selected-texts.md#operator-preparation)
  and [native sources and terms](wix-runtime-e2845a6c.md) together.
  Check [MS-RL §3 and AGPL sections 1 and 6](wix-operator-e2845a6c.md#two-different-source-obligations)
  separately. The historical build used a modified 179-file SDK.
  Preserve its exact scripts, changes and source access. An alternative
  build cannot retroactively satisfy source delivery for earlier copies.
- **Recipient.** Record the actual recipient's access, entitlement,
  retrieval time, complete instructions, build and any corrections.
  Use the [original SDK](wix-sdk-offline-e2845a6c.md) and the
  [historical comparison](recipient-record-e2845a6c.md) for the five
  original outputs. This diagnostic changes the PackageCode and cannot
  serve as that record. No independent access or delivery was observed.
