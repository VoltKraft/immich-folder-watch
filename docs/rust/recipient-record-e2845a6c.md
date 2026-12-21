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

## Recipient host

Use an ordinary recipient's permissions to obtain the exact program
and corresponding sources. Keep the received package separate. Use a
fresh, disconnected build host and independently provisioned tools.
Preserve private notes covering actual locations and UTC access times,
host, tools, commands, results, errors and any relink. Exclude secrets
and private media. Retain the original logs locally. Use a reviewed
nonempty text file as `log` and confirm its contents and the record
digest independently with the operator.

Use Python 3.12 or 3.13. Verify the standalone observer against the
reviewed copy obtained separately. The observer supporting the public
profiles has SHA-256
`1e308f6d2c57374d0daacc7be0a6aa7f0cd4d212edc9501558816fbf07335826`.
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
Use the same verified observer version for preparation and recording.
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
observer="$area/observer/$qa/recipient_record.py"
inputs=$(mktemp -d)
cp -a "$area/kit" "$inputs/"
cp "$area"/{inputs.json,stage.json} "$area/observer/$qa/public_inputs.py" "$inputs/"
```

For Linux use those 12 files. Set `id` to the corresponding Linux
row above and `rebuilt` to the actual output from the disconnected
[Ubuntu trial](linux-public-e2845a6c.md#disconnected-ubuntu-vm).
Keep a distinct received file, log and record for each result.

For Windows use the [public installer trial](windows-installer-public-e2845a6c.md#prepare-and-repeat)
with `pair` and `out` in the same `area`. Add ten files. Use the fresh
editor record and the payload comparison. The packaging copy of the
editor record and the four-file MSI handoff comparison have different
hashes. Extract the portable ZIP only after verifying its enclosing ZIP.

```bash
id=17382778345
mkdir "$inputs/windows" "$inputs/pair" "$inputs/pair/prototype-desktop" "$inputs/pair/prototype-worker"
cp "$area/observer/$qa/windows"/{public_pair.sh,public_payload.py,recipient_package.py} "$inputs/windows/"
cp "$area/pair/prototype-desktop"/{compiler.json,immich-folder-watch.exe} "$inputs/pair/prototype-desktop/"
cp "$area/pair/prototype-worker"/{build.json,immich-folder-watch-worker.exe} "$inputs/pair/prototype-worker/"
cp -a "$area/out" "$inputs/"
payload="$inputs/out/payload-x64.zip"
echo "4da7ae28120feeb39c1c636340aa8abbc323305dcc1aeb9a92f89a2454c24b80  $payload" | sha256sum --strict -c -
rebuilt=$(mktemp)
unzip -p "$payload" immich-folder-watch-windows-x64.zip > "$rebuilt"
```

For either platform set `received`, `log` and `record` as above and run
the first command on the recipient side. Run the second separately
on the operator side after verifying the private confirmation and
selecting the matching original `archive` and `review` as below.

```bash
python3 -IB "$observer" observe --public "$id" "$inputs" "$received" "$rebuilt" "$log" "$record"
sha256sum "$record"
```

```bash
python3 -IB "$qa/recipient_record.py" check --public "$review/candidate-access.json" "$archive" "$record" "$log"
```

Both modes reject records for the other input route. Public capture
rejects missing files, symlinks and additional entries such as `facts/`.
It verifies the supplied files, without establishing how they were
obtained or used. Compare the actual MSI separately using the native
four-file trial without `--public`. The historical build record contains
an expected MSI hash and supplies no evidence of a new binding.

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

Twenty-three controls passed on Python 3.12 and 3.13. The five original
ZIPs matched the pinned inventory. Their selected members and the seven
additional Windows records were read and hashed locally.
No external recipient or native installation was tested by these checks.

### Internal public profile controls

On December 21 the Cloud trial fetched `71a216ec` and `e2845a6c`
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
