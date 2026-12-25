# Private x64 recipient records at e2845a6c

**Independent trial pending.** The [observer](../../tools/rust-qa/prototype/offline/recipient_record.py)
compares the recipient's reported input and output hashes with the
[original inventory](candidate-access-e2845a6c.md#private-evidence-archive)
and the named package inside its original ZIP. It does not confirm who
obtained or built anything. Two copies of a file could hash identically
without a build. Keep the recipient's own confirmation, log and operator
review outside Git and CI. Check authorization before any transfer.

| Original artifact ID | Original ZIP name before the revision | Compare this member | Input directory |
| --- | --- | --- | --- |
| 17382912534 | rust-portable-x86_64 | immich-folder-watch-linux-x64.tar.gz | Linux kit |
| 17382583397 | rust-flatpak-x86_64 | immich-folder-watch.flatpak | Linux kit |
| 17383615342 | desktop-consumer-linux-x64 | job-notebook | Linux kit |
| 17382778345 | windows-payload-x64 | immich-folder-watch-windows-x64.zip | Windows kit |
| 17383916296 | private-rust-msi-x64 | prototype.msi | Native binding inputs |

- For all three Linux outputs use a separate input directory per trial.
  The [original Linux build](linux-recipient-e2845a6c.md#standalone-filtered-reconstruction)
  uses `project.pack`, `projected.tar` and `base64-recipient.patch`.
  The [reduced Linux build](linux-fixtures-e2845a6c.md) uses the same pack
  and base64 patch, a different `projected.tar` and three extra files
  alongside it, `fixture-recipient.patch`, `recipient_inventory.patch`
  and `linux-fixtures.patch`. Keep unrelated patches outside the kit.
  Capture rejects mixed or incomplete sets before writing a record.
  The operator checks the entire recorded set against the same pins.
  For [public reconstruction](#public-reconstruction-records) use the
  extended profile below instead of recording only the six files.
- For the archived [Windows payload](windows-payloads-e2845a6c.md#rebuild-and-compare)
  the observer hashes `filtered.tar` and the [seven packaging records](windows-payloads-e2845a6c.md#select-the-seven-additional-records)
  under `facts/`. It records the exact TAR variant. Compare the portable
  ZIP inside `payload-x64.zip`.
- For [native MSI binding](windows-recipient-e2845a6c.md#repeat-native-binding-without-earlier-commits)
  use the four-file directory with `project.pack`, `payload.zip`,
  `build.json` and `recipient_msi.py`. This comparison starts at the
  payload. Record a separate Windows source rebuild to cover that step.

## Stage the evidence readers

Before disconnecting, start in a separate verified LF checkout at
`dde66eac9b3dce54a83cafb65c28d8f29a4632bc`. Use Bash, GNU coreutils and
Python 3.12 or 3.13. No product files or SDK inputs are needed.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
readers=$(mktemp -d)
sha256sum --strict -c - <<'SUMS'
8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef  LICENSE
e39b8038c1c250d649031d2623036ba216363fbcdd29a9af4e2b0214feb6c589  tools/rust-qa/prototype/offline/recipient_sdk.py
d5041e5cdc3723dcfcf791d2f53c601f5e092e170f3d702840d5fd05aeff9f9a  tools/rust-qa/prototype/offline/recipient_subset.py
d8fd36e25a861864d73b4de635b09e3cbeef1c37d0e98894c754ebdcf2cbcfac  tools/rust-qa/prototype/offline/recipient_record.py
SUMS
python3 -IB "$qa/test_recipient_record.py"
python3 -IB "$qa/test_recipient_sdk.py"
python3 -IB tools/rust-qa/prototype/msi/test_recipient_subset.py
cp LICENSE "$qa"/{recipient_sdk,recipient_subset,recipient_record}.py "$readers/"
printf '%s\n' "$readers"
```

Expect 34 record, 36 SDK and five subset tests to pass. Retain the printed absolute
directory as `readers`. Keep it separate from public inputs and SDK
files. Use the same verified readers for capture and operator review.

## Recipient host

Use an ordinary recipient's permissions to obtain the exact program
and corresponding sources. Keep the received package separate. Use a
fresh, disconnected build host and independently provisioned tools.
Preserve private notes covering actual locations and UTC access times,
host, tools, commands, results, errors and any relink. Exclude secrets
and private media. Retain the original logs locally. Use a reviewed
UTF-8 text file as `log`. Confirm its contents and the record digest
independently with the operator. Empty or whitespace-only notes, NUL
characters and copies of the reader are rejected at capture and review.
An initial UTF-8 BOM and CRLF are allowed and remain part of the digest.
Both readers reject complete prior records, SDK supplements, recognized
diagnostics and known JSON inputs as notes, even after reformatting.
The public reader examines JSON up to 131,072 bytes. The SDK reader
also recognizes its specific previews and guest reports up to 65,536
bytes. Review larger files, excerpts and narratives manually. These
checks cannot establish the author or independence of the notes.
Keep the original record and any failed attempts separately.

Use Python 3.12 or 3.13. Verify the standalone observer against the
reviewed copy obtained separately. Use observer commit
`d5bf5ceaab7a69d464d5cd0e4a97841bb3cbb0a2` for the public preparation
only. Before disconnecting, stage the evidence reader and tests from
`dde66eac9b3dce54a83cafb65c28d8f29a4632bc` separately. Use this newer
reader on both hosts for capture and review. Require `recipient_record.py` SHA-256
`d8fd36e25a861864d73b4de635b09e3cbeef1c37d0e98894c754ebdcf2cbcfac`.
When moving the reader separately, keep the project `LICENSE` beside
it outside the input directory. See [reader preparation](#stage-the-evidence-readers)
for the three file hashes and license check. Keep the output outside
the public input directory, including through
aliases. This reader also rejects directory junctions and extra
directories with different capitalization. These Windows cases were
simulated under Linux. The historical four-file format is unchanged. For historical trials
use direct directories, including both architecture directories under
`facts`. Avoid junctions and symlinks. Keep record output outside
the Linux patch set. Extensions differing only in case count as
patches. Preserve differing Windows input hashes for operator review.
The earlier `94aac32f` checks did not cover these path cases.
The earlier public reader at `c5147921` covers the four public trials
preceding the MSI addition.
Earlier records from `2b58ddc5` cannot establish the absence of unused
Linux patches. Retain the originals and repeat that check with the
current observer when the original input directory is available.

Set `inputs` to the appropriate directory, `received` and `rebuilt` to the
two distinct files from the same row, and `record` to a new private path.
The Bash example uses the Linux portable archive. No producer checkout,
inventory or Actions ZIP is required here.

```bash
set -euo pipefail
umask 077
python3 -IB "$observer" observe 17382912534 "$inputs" "$received" "$rebuilt" "$log" "$record"
sha256sum "$record"
```

For native Windows x64 use PowerShell in a private directory.

```powershell
py -3.13 -IB $observer observe 17383916296 $inputs $received $rebuilt $log $record
if ($LASTEXITCODE) { throw 'Failed to capture private evidence' }
Get-FileHash $record
```

Preserve failures. Capture also records unequal program hashes. An optional
freshness check uses a label chosen after delivery in a separate
[modified build](windows-modifications-e2845a6c.md). Confirm the label
in the changed output and record both hashes separately. Keep the
unmodified rebuild for the exact comparison above.

## Public reconstruction records

Use `--public` on **both** hosts for programs rebuilt from the
[public preparation](linux-public-e2845a6c.md#prepare-without-producer-access).
The flag selects the evidence profile. Keep all evidence private.
Keep the original build checkout unchanged. Set `readers` to the
separate directory containing the verified evidence reader and license.
Retain the actual toolchain, account and access details in the log.
Record any failed preparation separately. An incomplete input set stops
capture, while differing final program hashes are preserved.

After the offline build use a private Linux x64 review directory.
Set `area` to the original preparation root with `observer`, `kit`,
`inputs.json` and `stage.json`. Keep originals, host tools, logs and
the received copy outside `inputs`. Run this block for either platform.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
observer="$readers/recipient_record.py"
echo "8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef  $readers/LICENSE" | sha256sum --strict -c -
echo "d8fd36e25a861864d73b4de635b09e3cbeef1c37d0e98894c754ebdcf2cbcfac  $observer" | sha256sum --strict -c -
inputs=$(mktemp -d)
cp -a "$area/kit" "$inputs/"
cp "$area"/{inputs.json,stage.json} "$area/observer/$qa/public_inputs.py" "$inputs/"
```

For Linux use those 12 files. Set `id` to the corresponding Linux
row above and `rebuilt` to the actual output from the disconnected
[Ubuntu trial](linux-public-e2845a6c.md#disconnected-ubuntu-vm).
Keep a distinct received file, log and record for each result.

For either Windows result use the [public installer trial](windows-installer-public-e2845a6c.md#prepare-and-repeat)
with `pair` and `out` in the same `area`. Add ten files. Keep the fresh
editor record. The packaging copy has a different registry hash.
The payload report and four-file recipe report are also distinct.

```bash
mkdir "$inputs/windows" "$inputs/pair" "$inputs/pair/prototype-desktop" "$inputs/pair/prototype-worker"
cp "$area/observer/$qa/windows"/{public_pair.sh,public_payload.py,recipient_package.py} "$inputs/windows/"
cp "$area/pair/prototype-desktop"/{compiler.json,immich-folder-watch.exe} "$inputs/pair/prototype-desktop/"
cp "$area/pair/prototype-worker"/{build.json,immich-folder-watch-worker.exe} "$inputs/pair/prototype-worker/"
cp -a "$area/out" "$inputs/"
payload="$inputs/out/payload-x64.zip"
echo "4da7ae28120feeb39c1c636340aa8abbc323305dcc1aeb9a92f89a2454c24b80  $payload" | sha256sum --strict -c -
```

For the **portable ZIP** use the 22 files above and the received
portable ZIP. Skip this extraction if you received only the MSI.

```bash
id=17382778345
rebuilt=$(mktemp)
unzip -p "$payload" immich-folder-watch-windows-x64.zip > "$rebuilt"
```

For the **MSI** use the same 22 inputs and the four files actually
used for [native binding](windows-recipient-e2845a6c.md#repeat-native-binding-without-earlier-commits).
No separately received portable ZIP is required. Keep the original
WiX SDK and the [corrected SDK diagnostic](recipient-notices-e2845a6c.md)
apart. The diagnostic produces a different package identity.

1. Complete the [four-file handoff](windows-installer-public-e2845a6c.md#verify-the-handoff-separately).
   Set `private` to that verified directory and `inputs` to the 22-file
   directory. Copy only the four binding inputs. These comparisons bind
   the renamed files to the public build. The observer checks the provider
   against its independent SHA-256 pin.

```bash
id=17383916296
mkdir "$inputs/binding"
cp "$private"/{project.pack,payload.zip,build.json,recipient_msi.py} "$inputs/binding/"
cmp "$inputs/kit/project.pack" "$inputs/binding/project.pack"
cmp "$inputs/out/payload-x64.zip" "$inputs/binding/payload.zip"
cmp "$inputs/out/historical-build.json" "$inputs/binding/build.json"
```

2. Within the authorized recipient environment keep the 26-file directory
   unchanged. Supply the four files under `binding` in a separate writable
   directory `$private` for the disconnected Windows procedure. Keep the
   matching project `LICENSE` next to that directory, outside `inputs`.
   Keep the received installer outside that build. Retain the original SDK inputs,
   build log, both binding results and checksums. Use the actual
   `linked/prototype.msi` and the separately received MSI for capture.
   Never substitute the SHA-256 in `historical-build.json` for an output.
3. On the Windows VM set `$inputs` to the 26-file directory and `$observer`
   to the verified standalone reader. Set `$received`, `$log` and `$record`
   to absolute paths outside it as described above. For an [SDK
   supplement](recipient-sdk-e2845a6c.md#capture-after-a-fresh-native-build)
   keep records and reviewed UTF-8 notes outside the SDK, public and
   binding directories. Run after the native build.

```powershell
$ErrorActionPreference = 'Stop'
$rebuilt = Join-Path $private 'linked/prototype.msi'
if ((Get-FileHash (Join-Path (Split-Path $observer) 'LICENSE')).Hash -ne '8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef') { throw 'Changed project license' }
if ((Get-FileHash $observer).Hash -ne 'd8fd36e25a861864d73b4de635b09e3cbeef1c37d0e98894c754ebdcf2cbcfac') { throw 'Changed reader' }
py -3.13 -IB $observer observe --public 17383916296 $inputs $received $rebuilt $log $record
if ($LASTEXITCODE) { throw 'Failed to capture MSI evidence' }
Get-FileHash $record
```

For **Linux or portable Windows** capture on the Linux review host with
the corresponding `id`, `received`, `rebuilt`, `log` and new `record`.

```bash
python3 -IB "$observer" observe --public "$id" "$inputs" "$received" "$rebuilt" "$log" "$record"
sha256sum "$record"
```

For **all five public profiles** use the operator's observer checkout
and private inventory below. Select the original Actions ZIP for the
actual received member. For the MSI use `private-rust-msi-x64-<revision>.zip`
from the verified archives. Check the private record and log separately.

```bash
qa=tools/rust-qa/prototype/offline
python3 -IB "$qa/recipient_record.py" check --public "$review/candidate-access.json" "$archive" "$record" "$log"
```

Each mode rejects records for the other route. Public capture rejects
missing files, symlinks and extra entries. It verifies the supplied
bytes without establishing how they were obtained or used. Keep
the original four-file comparison without `--public` for a trial
that starts at the payload. That record alone does not cover source
reconstruction.

For a successful native rebuild, check the [SDK supplement](recipient-sdk-e2845a6c.md)
alongside this record. Keep the SDK directory outside the 26-file
tree. The original record alone cannot distinguish the full TAR from
a selected source archive.

## Operator host

Use the original `candidate-access.json` from the private inventory and
the corresponding ZIP from the [verified transfer](candidate-e2845a6c.md#verify-the-transfer).
Set `log` and `record` to the authorized private copies. Verify the record
digest against the recipient's separate confirmation. For the Linux
portable example use the following from the observer checkout.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
python3 -IB "$qa/test_recipient_record.py"
revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243
archive="$area/archives/rust-portable-x86_64-$revision.zip"
python3 -IB "$qa/recipient_record.py" check "$review/candidate-access.json" "$archive" "$record" "$log"
```

Require `fileHashesMatched` and the correct artifact ID. Keep the exact
record bytes. Compare the log and access evidence manually. Link the
private evidence by reference in `recipient_trial_record` on the matching
[worksheet row](candidate-access-e2845a6c.md#private-operator-worksheet).
Access, independence and distribution approval remain unverified even
on a match. Keep the [other source obligations](source-duties-e2845a6c.md)
and native acceptance separate.

Thirty-four controls passed on Python 3.12 and 3.13. The five original
ZIPs matched the pinned inventory. Their selected members and the seven
additional Windows records were read and hashed locally.
No external recipient or native installation was tested by these checks.

### Internal public profile controls

For historical input acquisition only, the December 21 Cloud trial fetched `71a216ec` and `e2845a6c`
anonymously into an empty checkout. It recovered all 486 inputs and
staged the kit offline. The Windows build used local verified target
tools and installed Node.js. The 22-file record and payload bytes
matched the authenticated Windows ZIP. The separate [four-file check](windows-installer-public-e2845a6c.md#verify-the-handoff-separately)
matched the historical MSI recipe. For the Linux controls we supplied
two separate copies of each original program after the new source
preparation. All three 12-file profiles passed, demonstrating why a
match alone cannot establish a rebuild. The [Ubuntu build](linux-public-e2845a6c.md#build-observations)
is separate evidence. All four records matched across both interpreters
and failed verification when `--public` was omitted.

### Internal MSI control

The 26-file profile passed under Python 3.12 and 3.13. We prepared
the eight-file kit again from a fresh cache of all 486 inputs. The
control used previously rebuilt compiler records, the original x64
applications, payload and reference receipt, and two copies of the
original MSI. The one-commit recipe matched. The operator rejected a
portable ZIP in place of the rebuilt MSI and rejected the public
record in historical mode. The two identical MSI copies passed the
hash comparison alone. **No new MSI build, Windows execution, external
recipient trial or proof of source delivery occurred.**
