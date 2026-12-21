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
  The [public preparation](linux-public-e2845a6c.md) supplies those
  same six reduced files. Verify its eight-file manifest separately.
  Retain `inputs.json`, `stage.json`, `SHA256SUMS` and the recipe
  with the recipient's notes. The record alone cannot identify the
  acquisition method or authenticate the recipe.
- For the [Windows payload](windows-payloads-e2845a6c.md#rebuild-and-compare)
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
reviewed copy obtained separately. The observer supporting both Linux
variants has SHA-256
`2930f6e2d13f26284f89398a16aee6796c00e991b2599ef37b66e28f65fa6f55`.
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

Sixteen controls passed on Python 3.12 and 3.13. The five original
ZIPs matched the pinned inventory. Their selected members and the seven
additional Windows records were read and hashed locally.
No external recipient or native installation was tested by these checks.
