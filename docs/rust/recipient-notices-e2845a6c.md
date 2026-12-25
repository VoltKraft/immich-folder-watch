# Offline Windows comparison with the corrected WiX notice

**The two package projections and the x64 recipe passed. The native
product binding is untested.** This [private observer](../../tools/rust-qa/prototype/msi/recipient_notices.py)
keeps the [historical replay](windows-recipient-e2845a6c.md)
at `e2845a6cfe4b4f342c2170cfa41317ab2933a243` intact. Never install
the comparison outputs. Use the original [candidate](candidate-e2845a6c.md)
for acceptance.

Use the [separate direct compiler trial](recipient-direct-e2845a6c.md)
for the LLVM-MinGW helper and 34-file ZIP. It changes both tool hashes
again and has different predicted installer digests.

## What can change

The [corrected WiX build](wix-sdk-notices.md) restores the original
.NET Foundation copyright and MS-RL reference in three Framework
configurations. The isolated x64 compiler contains one of them.
The SDK and compiler hashes both enter the PackageCode. A byte match
with the original MSI would therefore be unexpected. The observer
uses the original product and upgrade codes, version, template,
guard, message resource, application files and builder. It substitutes
only the two measured tool hashes in memory and recomputes the UUID.

| Target | Predicted PackageCode | Offset in original MSI | Predicted MSI SHA-256 |
| --- | --- | ---: | --- |
| x64 | `{403FEA6D-A66B-5277-B836-FDCE8127D719}` | 16876 | `7a00f27cb9cb6a47f41864b9070c0d06a7a44d47ae319581aa3d54b1d0c999bb` |
| Experimental ARM64 | `{5929D351-C299-5649-A014-ADD606F3F693}` | 16888 | `481cd15d230f435f141049de6848494a3c842689c5cbbeec003c2c9932f8e4db` |

Each authenticated original contains exactly one ASCII PackageCode.
The projections hash the bytes with just that field replaced in
memory. No modified image is written. The Windows x64 comparison must
rebuild twice, check the new receipt and digest, then invert that
one change in memory and recover the entire original file hash.
This covers the cabinet, embedded guard, notices and database bytes.
Preserve any failure for review. Changing the old receipt or relaxing
the comparison would invalidate the trial.

## Operator comparison

Use the two original MSI ZIPs under `archives` from the
[verified transfer](candidate-e2845a6c.md#verify-the-transfer).
Use Python 3.12 or 3.13 and an LF observer checkout. From its root
set `archives` to the absolute archive directory. Keep reports private.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
rev=e2845a6cfe4b4f342c2170cfa41317ab2933a243
out=$(mktemp -d)
python3 -IB -m unittest discover -s "$m" -p test_recipient_notices.py
python3 -IB "$m/recipient_notices.py" project x64 "$archives/private-rust-msi-x64-$rev.zip" > "$out/x64.json"
python3 -IB "$m/recipient_notices.py" project arm64 "$archives/private-rust-msi-arm64-experimental-$rev.zip" > "$out/arm64.json"
(cd "$out" && sha256sum --strict -c - <<'SUM'
c48fb9387a1b6f781f5965613e3f7cfdb7ed52dffb223509f767410c36341a48  x64.json
83adca9eb7f6d26b3930b526739933dc8d6732b1a3ca1a7a47d7f5ab9ff43d95  arm64.json
SUM
)
```

## Recipient comparison without the original installer

Obtain the [public handoff](windows-installer-public-e2845a6c.md#verify-the-handoff-separately)
and verify those three inputs. Keep `build.json` explicitly identified
as the historical reference. Verify the observer independently. From
its LF checkout, with `private` set to the handoff directory, create
an empty directory on the disconnected host.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
trial=$(mktemp -d)
cp "$private"/{project.pack,payload.zip,build.json} "$trial/"
cp "$m"/{recipient_msi,recipient_notices,wix_recipient,wix_sources,wix_sdk_offline,wix_sdk_notices}.py LICENSE "$trial/"
cd "$trial"
echo 'cf3077d8fb75f1fcadf48d96ef951825d6635007dd637da590311e3d21478fb0  recipient_notices.py' | sha256sum --strict -c -
python3 -IB recipient_notices.py replay project.pack payload.zip build.json > preflight.json
echo '79b75d400158ddc8201c72490a6eaf86f9809aaed902f6a59a28bc4f2dfce7b3  preflight.json' | sha256sum --strict -c -
```

Both interpreters produced identical results in a networkless Linux
namespace with only the ten files, OS and tools. We used the original
three inputs, previously [matched by public reconstruction](windows-installer-public-e2845a6c.md#observations).
The script pins five helpers, restores the original single-commit tree,
checks the original recipe and then recomputes the corrected recipe
from the payload. Require `historical.recipeMatched=true`,
`sdkBuilt=false` and `productMsiBuilt=false`. A matching projection
does not count as a build or as independent access.

## Local binding on Windows x64

**Not run.** Provision the [licensed disposable VM and tools](wix-sdk-offline-e2845a6c.md#build-in-the-windows-vm),
the [nine original inputs](wix-sdk-offline-e2845a6c.md#prepare-private-inputs)
and the [native Rust toolchain from two public files](windows-recipient-e2845a6c.md#prepare-native-rust-from-two-public-files)
independently. Do not run the historical SDK build for this trial.
Use a standard test account, disable all guest adapters and open a
fresh PowerShell 7.4+ without a developer shell. Record the time zone.
Use short private paths without spaces. Set `$trial` to the directory
above, `$inputs` to the nine-file directory, `$vs` to Visual Studio and
`$scratch` to a new private directory. Run the Rust setup's PowerShell
checks in this session and retain `$rust`. Keep the toolchain and log
outside scratch and the two input directories.

```powershell
$ErrorActionPreference = 'Stop'
Set-Location $trial
New-Item -ItemType Directory -Path $scratch | Out-Null
$env:TEMP = $env:TMP = $scratch
$env:DOTNET_CLI_TELEMETRY_OPTOUT = '1'
$env:DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE = '1'
$env:DOTNET_NOLOGO = '1'
$dotnet = Split-Path (Get-Command dotnet.exe).Source
if ((Get-FileHash recipient_notices.py).Hash -ne 'cf3077d8fb75f1fcadf48d96ef951825d6635007dd637da590311e3d21478fb0') { throw 'Observer changed' }
py -3.13 -IB recipient_notices.py replay project.pack payload.zip build.json --bind $inputs $dotnet $vs $rust result.json
if ($LASTEXITCODE) { throw 'Corrected SDK or product comparison failed' }
$r = Get-Content -Raw result.json | ConvertFrom-Json
if (!$r.sdkBuilt -or !$r.productMsiBuilt -or !$r.actual.originalMatchedAfterCodeComparison -or $r.installed -or $r.distributionApproved) { throw 'Unexpected result' }
Get-FileHash result.json
```

The offline input reader serves six package and two notice requests
from verified files. The 179-file SDK must match the corrected
[Windows measurements](wix-sdk-notices.md#hosted-results-at-db6a23e2),
including both inert bindings per architecture, before product use.
The x64 replay rebuilds the message DLL and guard and checks the
corrected `build.json` against SHA-256
`748adad8ec91b539fa52b6964115dd8e6cf0dbf2740b87002826b1b54115d038`.
Only the private result JSON survives normal cleanup. Preserve the
console log separately. The result file must be new so compiler
messages cannot corrupt it. Dispose of the VM after evidence review.

## Rights and delivery

The corrected notice applies to the tool. It does not establish a
missing credit in either installed application. Retain the actual
WiX inputs, edits and complete terms with any authorized source
delivery. Check the [Microsoft tools and historical redistribution](microsoft-operator-e2845a6c.md)
and [WiX terms](wix-operator-e2845a6c.md) separately. No SDK,
toolchain or diagnostic package should be transferred. Record who
could actually obtain the sources and notices and any corrective
delivery. An [independent recipient](recipient-record-e2845a6c.md)
must still try the original product reconstruction. Keep this separate
comparison outside the record for a byte-identical historical build.
