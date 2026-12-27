# Recover an interrupted import after the .NET profile changes

Run the [worker comparison](changed_donor.py) on Linux x64 with the
[successor flush probe](import_flush.c) and the [SQLite fixture](../../../../rust/tests/fixtures/legacy/linux/sqlite/sensitive.sql).
Use the verified portable worker from `78c47669` as `older` and the new
worker as `worker`. Set `checks` to a new private directory under ignored
artifacts. Run from the repository root on a host with Bubblewrap, Flatpak,
OSTree, a C compiler and Python 3 with SQLite. The following mounts use the
Fedora x64 layout.

```sh
set -eu
umask 077
qa=$PWD/tools/rust-qa/prototype/shipping-handover
fixture=$PWD/rust/tests/fixtures/legacy/linux/sqlite/sensitive.sql
mkdir -m 700 "$checks"
printf 'qa:x:%s:%s:qa:/tmp:/bin/bash\n' "$(id -u)" "$(id -g)" > "$checks/passwd"
printf 'qa:x:%s:\n' "$(id -g)" > "$checks/group"
TMPDIR="$checks" /usr/bin/cc -shared -fPIC -Wall -Wextra -Werror \
  -o "$checks/import-flush.so" "$qa/import_flush.c"
changed_donor_trial() (
  selected=$1
  shift
  case "${2-}" in
    save|save-changed) ulimit -v 2500000 ;;
    *) ulimit -v 452000 ;;
  esac
  bwrap --die-with-parent --unshare-all --new-session --clearenv \
    --ro-bind /usr/bin /usr/bin --ro-bind /usr/lib64 /usr/lib64 \
    --ro-bind /usr/lib /usr/lib --ro-bind /usr/share /usr/share \
    --ro-bind /usr/libexec/gdb /usr/libexec/gdb \
    --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --ro-bind "$checks/passwd" /etc/passwd --ro-bind "$checks/group" /etc/group \
    --ro-bind /etc/ld.so.cache /etc/ld.so.cache --proc /proc --dev /dev \
    --size 33554432 --tmpfs /tmp --chdir /tmp \
    --ro-bind "$selected" /worker --ro-bind "$checks/import-flush.so" /probe.so \
    --ro-bind "$qa/changed_donor.py" /trial.py --ro-bind "$fixture" /donor.sql \
    --ro-bind "$qa/successor_worker.py" /successor_worker.py \
    --ro-bind "$qa/successor_wal.py" /successor_wal.py \
    --setenv PATH /usr/bin --setenv LC_ALL C --setenv TOKIO_WORKER_THREADS 1 \
    --setenv MALLOC_ARENA_MAX 2 /usr/bin/python3 -IB /trial.py /worker \
    --flush-probe /probe.so "$@"
)
changed_donor_trial "$older" --control > "$checks/control.json"
changed_donor_trial "$worker" > "$checks/current.json"
changed_donor_trial "$worker" --restart save > "$checks/save.json"
changed_donor_trial "$worker" --restart journal-removed > "$checks/journal-removed.json"
```

### First import before publication

Use the function above with `blocked` set to the extracted Linux x64
worker from [9153d990](../../../../docs/rust/candidate-artifacts.md#local-edits-during-album-recovery-at-9153d990)
and `login_control` to the [49418a6f worker](../../../../docs/rust/candidate-artifacts.md#first-import-before-publication-at-49418a6f).

```sh
changed_donor_trial "$blocked" --restart first-stage --control > "$checks/first-stage-control.json"
changed_donor_trial "$login_control" --restart first-stage --login-control > "$checks/first-login-control.json"
changed_donor_trial "$worker" --restart first-stage > "$checks/first-stage.json"
```

Fail the registry flush after the first claim and again in a separate
profile after writing the independent first-import record. Change YAML
or commit changes to all four tables in the donor WAL. On the older
worker both foreground starts refuse to continue. Check the original
staging directory and unchanged donor after each refusal.

On the new worker require a fresh offer with `resume`, `preserveOnly`
and `preserveFirst` true and no previous destination. Refuse the old
confirmation and a normal import with the preservation token. Keep
the verified directory at its reserved path, check the two registration
records and refuse to open the retained copy. Confirm the current donor
separately. Check the new destination and every row on reopen.
In two more cases interrupt the preservation marker flush and remove
a temporary journal. The return of the original donor generation must
leave the prepared copy inactive. Repeat the [native dialog checks](gnome-changed-donor.md).

On each of the six starts query `retired-login-profile` for the newly
approved destination. Require its exact path, selection and a null
predecessor. Set aside the preserved copy's marker, require refusal
without changing any files, then restore it and repeat the query.
At `49418a6f` the two queries with an intact marker must both report
`Missing previous login destination.` on the same fixtures.

### Restart with the first donor generation

The two extra commands run four cases on the new worker. The save trial
uses the Fedora x64 GDB executable and a larger address space for its
debugger. Stop the worker immediately before and after the settings file
exchange. The foreground profile query must leave the pending receipt
and both versions untouched. Open the selected profile twice. Require the
old batch size before the exchange, the new value afterwards and unchanged
transfer rows in both cases.

For the second trial, import a standalone database. Add a 512-byte
zero-filled journal to trigger a second import and interrupt it at each
flush. Remove the journal. The donor now matches the first import again.
Require the staging directory to remain available for preservation.
Confirm a separate import and verify the original generation, retained
copies, all transfer rows and the previous login entry.

### New .NET transfers or settings after an interrupted Save

Set `save_control` to the verified Linux x64 worker from `600e58ab`.
Use the function and private output directory above.

```sh
changed_donor_trial "$save_control" --restart save-changed --control > "$checks/save-changed-control.json"
changed_donor_trial "$worker" --restart save-changed > "$checks/save-changed.json"
```

Stop the first imported worker immediately before or after its settings
exchange. In each position, test a later .NET YAML edit and a separate
commit to all four SQLite tables in the WAL. The control refuses foreground
selection while the original Rust profile still has an unfinished Save.

On the new worker, change the donor again after discovery. Reject the
earlier confirmation. Replace the Save receipt and the second YAML file
individually with byte-identical copies. Both discovery and confirmation
must refuse each replacement. Restore the original files before confirming
the new import. Check that the old watcher cannot start and the old
settings, receipt, backups and database retain their contents and file
identities through retirement. Reopen the fresh import in foreground and
background mode and compare the latest YAML and all four tables with their
row IDs. This uses synthetic .NET data and worker commands only.

### Changed donor controls

Run ten controls and twelve cases on the new worker. Each case starts
with a synthetic home in a loopback-only namespace. The probe returns
EIO when flushing the prior profile's
retirement record or the registry link. Both failures precede publication
of the second directory. The unchanged controls must resume the original
directory in place. The other cases change only the YAML change time,
edit the YAML without changing its size or modification time, commit
new rows to the WAL with the main database unchanged, or add an inert
512-byte zeroed rollback journal beside a standalone database.

The old worker must refuse a fresh explicit import and both foreground
requests, including the request used by **Review paths again**. On the new
worker, require `resume` and `preserveOnly` together. Only the explicit
`preserve-interrupted-import` command with the current offer can keep
the staged directory at its reserved path. Check refusal of stale consent,
an occupied destination, a replaced donor directory, changed staged YAML
and another WAL commit after the offer. Temporarily move the staged
`active/writer.lock` aside. Require refusal without any changes, then
return the same empty file before accepting the offer.

Call the first import A, the preserved copy B and the new import C.
Check the `ifw-preserved-import-v1` marker in B's `active/settings-transactions`
against the original selection digest. For the standalone database,
remove the inert journal before requesting the next offer. The .NET
profile now has the exact generation B originally copied. Neither A nor B
may open for monitoring. A new confirmation must select C. Check foreground
and background selection, YAML and all four SQLite tables including row IDs.
Keep the donor, A and B's files intact. Retirement adds a reservation in
B's root and may create empty staging directories. The original archive
marker must retain its identity and contents.

In the two additional cases, fail the archive marker's directory flush
before publication of B. Remove the inert journal at this point. Require
a new preservation offer even though the original generation has returned.
Refuse both the original ordinary consent and the preservation consent
from before journal removal. Keep the same marker across the retry, final
rename and fresh import.

Request `retired-login-profile` with C's path and selection. Require A's
path and selection. Repeat with each registry link, A's retirement record
and B's archive marker and successor reservation temporarily unavailable,
one at a time.
Each removal must block the lookup until the original proof returns.
This tests the worker commands. Desktop interaction, actual login startup,
Windows and power loss require separate checks.

## Independent transfer histories

Repeat the four Save cases with two distinct uploads. Use the private
namespace above with a 64 MiB tmpfs, one CPU and a 440 MiB memory limit.
Leave the virtual address limit unset for the CLR. Mount the signed
3.0.4 application at `/signed` and the test SDK at `/sdk` read-only.
Use the private loopback hosts file and the system CA bundle.
Set `DOTNET_ROOT=/sdk`, `DOTNET_PROCESSOR_COUNT=1`, `HOME=/tmp` and
`DOTNET_CLI_HOME=/tmp`. Keep the script paths relative to `/qa` when
binding the three Python files under `shipping-handover`, the
[compiler helper](../overlapping_uploads.py) and the
[.NET adapter](../dotnet/IndependentUpload.cs). Run inside that namespace.

```sh
python3 -IB /qa/shipping-handover/changed_donor.py /worker \
  --flush-probe /probe.so --restart save-changed --divergent \
  --sdk /sdk --signed-package /signed
```

The packaged worker and signed .NET upload client write different
photos to the same loopback account using independent database copies.
The adapter uses the shipping SQLite store directly. This comparison
does not exercise the .NET watcher. Introduce the .NET history only
after the Rust Save stops. Verify the different filenames and asset IDs
at the same row number, all four tables and the retained checkpoints.
The current profile follows the new donor. The older Rust transfer
remains in its original profile and backups.

### Writable restart and .NET export after a change of donor

Run the [writable comparison](divergent_return.py) in a fresh copy of the
same private namespace. Add read-only bindings for `divergent_return.py`
under `/qa/shipping-handover` and for [checkpoint.py](../checkpoint.py)
and [sync_flow.py](../sync_flow.py) under `/qa`. Bind the prebuilt
[StorageReadback](../../storage/dotnet/StorageReadback.csproj) Release directory at `/reader`,
including its native SQLite library. Then bind the signed 3.0.4 file
`/signed/ImmichFolderWatch.Core.dll` over `/reader/ImmichFolderWatch.Core.dll`
using its original host path. Both mounts are read-only. Keep the .NET
10.0.12 runtime, the SDK and the signed upload client from the preceding
comparison. Use a new report file.

```sh
python3 -IB /qa/shipping-handover/changed_donor.py /worker \
  --flush-probe /probe.so --restart save-changed --divergent \
  --sdk /sdk --signed-package /signed \
  --writable-return /reader/StorageReadback.dll
```

In all four cases, keep the same loopback account and album. Direct file
logging to a private directory outside the donor to check every donor file
through the final scan. Before switching, move the Rust-only original
outside the watched folder and keep its inode and bytes. This models
manual reconciliation. The two histories stay separate. A file known
only to the retired copy could be a new arrival to the selected profile
if left in the folder.

Require the new import to keep the .NET mapping at row 5. Add one photo
and check one upload at row 6 and one unchanged original. Start another
worker and require both files unchanged. Run `export-for-dotnet` and
check that no further upload occurred. Compare both sealed generations,
the export and the active database against the expected rows and IDs
in all four tables. Check the original donor, retired profile and backups
again. The signed Core reads the exported configuration, both active
mappings, repair list and account clock on disposable copies. This
exercise ends at .NET readback. The installed desktop and the .NET
watcher need separate trials.
