# Check final unlink and cancelled deletion on local NTFS

Use the [fresh Windows desktop recipe](README.md) and follow the
[local storage checks](../README.md) before starting a guest. Keep the
original Windows x64 double-build ZIP and JSON receipt. Verify the
`rust-workspace-windows-x64-<full revision>` artifact from the Windows
compiler job on that same commit against its Actions SHA-256. The
[verified transfer](../../../../docs/rust/candidate-e2845a6c.md#verify-the-transfer)
already includes this ZIP under `extra`. Keep the original artifact ZIP
intact. Use a new evidence directory.

For the [private f685f996 package](../../../../docs/rust/local-f685f996.md),
set `revision=f685f996f37dac4c818e0c3bd62e5eeeccef16cd`.
For the earlier `43976a04` build, set
`revision=43976a0479b5139ecf1fe094486fcd25fff20d47`. For `d20952e9`, set
`revision=d20952e97b6760df008c3c2ed99d5b7e6c6dc17d`. For the
[44fb4fa4 control](../../../../docs/rust/local-44fb4fa4.md#native-windows-builds),
set `revision=44fb4fa42b348de1486359c37bc80fbe2d0d8920`. Use the original
portable ZIP, its double-build receipt and a workspace ZIP compiled from
the selected revision. Set `workspace_sha256` to the digest from
the separate compiler guest. Keep the local export and its receipt
separate from historical Actions artifacts. Use the original
`ebfbe9f5` control and require all 19 original native tests. At
`f685f996`, require six additional tests as described below. Replace the
historical input assignments below with the selected build's paths,
revision and digest before running the installer command.

For `e2845a6c` use the [x64 workspace archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456696/artifacts/17383157024)
from the same revision. Keep the [earlier `d0e8d92e` workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50066321060/artifacts/17122733622)
separate under `local-1217`. Its SHA-256 is
`230589bacc57a2a7ff1b068d903395c9f6841f4731cfbc34ce3a6c245b10829c`.
The control in both cases is the original `ebfbe9f5` worker. Follow the
[control setup](../../../../docs/rust/candidate-checks.md#current-windows-procedure)
and export `IFW_NTFS_PEER_CONTROL` before staging. The x64 workspace
still provides MSVC test harnesses for the LLVM-MinGW product. Running
the candidate on NTFS remains a local check.
Set `windows_iso` and `python_zip` to the verified local inputs and
`new_evidence` to a new private directory. Use 4096 MiB as in the
`bc7b7918` comparison. From the repository root, run the following
on a host with enough healthy local storage for the encrypted disposable disk.

```sh
set -eu
umask 077
revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243
inputs=artifacts/rust/prototype/$revision/cloud-50667456778
windows_package="$inputs/windows-payload-x64/immich-folder-watch-windows-x64.zip"
windows_receipt="$inputs/windows-payload-x64/windows-package.json"
workspace_zip="$inputs/extra/rust-workspace-windows-x64-$revision.zip"
workspace_sha256=e7441f8353ba73304181d120527e9f609fc2b20c7f548d3fa11e91cb20aec01e
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --storage encrypted-local --guest-ram-mib 4096 --trial ntfs-unlink \
  --unlink-workspace "$workspace_zip" "$workspace_sha256"
```

The supervisor compares the workspace archive, compiler stream, target,
revision, lockfile, two library test executables and the worker test
executable with their receipts. Keep `worker-guard-tests.exe` separate
from the installed product worker.
The standard account uses a temporary directory on fixed NTFS. The
observer refuses an SMB fixture because it would skip the local test.
Each selected Rust test must report one pass and zero ignored tests.
The first follows the original object through a rename and two unlinks.
The second checks a replacement between publication and observation.
For `448d53b9` and later, also verify held-parent filtering, NTFS stage
name matching, an independent junction next to an interrupted import
and exclusion of WPF until the last reader releases its configuration.
Only earlier receipts may omit those four results.

After `77569b9f`, run three more exact tests from the same worker test
executable. Check the disconnected original claim, a retired writer
before publication of its link, and preservation of an original service
import across ordinary successors. Require all nine results on NTFS.
For `9334ec76` check two more worker tests for occupied sequences
and retention of the first incomplete copy. For `473eca1e` also
verify the two exact hard-link pairs, equal but independent files,
a third link and an unrelated file. Check all 12 results against the
workspace harness. These filesystem tests complement the Linux
[interruption](../../prototype/shipping-handover/imported_interruption.md)
and [clock](../../prototype/shipping-handover/imported_clock.md) trials.
They do not reproduce a Windows process interruption. Bind future
revisions to their original harness in `BACKUP_PLANS`.

## Active source history after a filter change

For `49860d2b` and later packages pinned in `ACTIVE_HISTORY_REVISIONS`,
the same command runs the [active mirror comparisons](../../prototype/README.md#large-histories-in-an-active-mirror)
on the standard account's local NTFS volume, before registering an import.
The [observer](ntfs_active_history.py) uses the current package for both
the initial transfer and the later scans. Keep the older worker and the
long Linux source path in separate comparisons. The host checks the
six fixture hashes, the staged observer digest and the packaged worker
identity. The guest runs each case in a fresh temporary profile.

Require all five original reports under `activeHistory` in the COM1 result.
For `boundary`, `wide` and `large`, check 100,001 rows, 99,999 rows
with over 64 MiB of text and 320,000 rows with a database over 128 MiB,
respectively. Require unchanged excluded rows and row IDs, one upload,
one download, both original digests, the same account clock and two
unchanged photos after restart.

Compare the three `scanElapsedNs` values separately for each history.
They cover worker startup, its normal backup and verification, the
scan and decoding the response. The fixture seeds the database, copies
it for its own integrity checks and compares row digests outside these
intervals. A worker timeout still fails the trial at the same 180-second
subprocess deadline. Keep the 480-second limit for the full case.

For each scan, `scanProgress.requests` records the first and last
observation in milliseconds and the count for all API requests, album
lists, metadata searches and uploads. The `backup` observations sample
only new generations of the private profile every two seconds and once
at exit. For each visible partial database, published snapshot and
manifest, compare the first observation, largest observed byte count
and when that size first appeared. A sample can miss a short stage.
Check the sampling error count. The presence of a manifest alone cannot
establish that the worker verified the generation.

On timeout, inspect the affected scan's compact observations and earlier
durations at the end of the guest diagnostic. A growing partial database
before the first request helps distinguish time spent on startup from
later inventory work. An earlier observer may include only elapsed times.
For reports without timings use the verifier at their recorded QA revision.
Do not infer scan times from the total guest lifetime.

In `guards`, check the unexpired tombstone twice, then the download
after expiry. Verify an ambiguous deletion sends no trash request.
The malformed timestamp on row 513 must block both transfers until
corrected. In `guards` and `filter`, verify the membership journal
progresses through generations 1, 2 and 3 when excluding the JPEG
and selecting it again. The original membership proof and local file
identity must survive with 513 and 100,001 excluded rows respectively.
Keep the active history evidence separate from the following donor
imports. Earlier package receipts omit these five cases.

## Recent deletions across two folders

For `f20c4f99` and later packages in `ACCOUNT_TOMBSTONE_REVISIONS`, the
same command also requires `activeHistory.accountTombstones`. Compare the
[Linux trial](../../prototype/account_tombstones.py) with six separate
confirmed imports on local NTFS. Each uses the checked album peer, the
same synthetic JPEG and a fresh donor and selection directory. Reverse
the Summer and Winter source order for each of the following three cases.

| Summer deletion | Winter download while the mark is live |
| --- | --- |
| The same asset ID in separate folders | Wait |
| A path without an asset ID that points into the nested Winter folder | Wait |
| The same relative path under Summer with Winter outside Summer | Download once |

Only Winter advertises the original after import. Give the stored
120-second deletion mark 15 seconds of remaining life. Let the guest
clock advance normally. Require two scans before expiry and two after,
with both albums listed on each scan. Reject a scan crossing expiry.
During either hold, verify the original row, absence of the target,
unchanged account time and zero original requests. After the hold,
require a single download. For the independent control, check that the
first scan already downloaded the photo. The Winter row, account time,
NTFS file identity and SHA-256 must stay unchanged after that download.
Check the former original, the untouched donor and cleanup of all three
private directories for each case. Earlier receipts omit this group.

## First scan with an upload-only child

For packages in `PEER_REVISIONS`, including `0caf8165`, `af03720d`, `c77a5a00`,
`35097ab0`, `6860e960`, `e2845a6c`, `44fb4fa4`, `d20952e9`, `43976a04` and `f685f996`,
keep the earlier six imports and
run the [one-shot comparison](../../prototype/peer_tombstone.py) on the
same guest. Set `IFW_NTFS_PEER_CONTROL` before the command above if the
verified `ebfbe9f5` package directory is outside its original location.
The directory must contain `immich-folder-watch-windows-x64.zip` and
`windows-package.json`. The host checks both build digests, the original
revision and the worker bytes before adding the control to the job disc.
The new workspace also runs four exact Rust tests covering root spelling,
two unopened sources, an unavailable peer and a mirror opened first.
Archived jobs keep their original inputs and test counts.

The observer starts each worker with its own empty profile and loopback
peer. It downloads a synthetic JPEG, moves it aside and switches the
Summer source to upload-only with a PNG filter. The parent becomes an
unnamed mirror. A stopped database edit models a shipping deletion with
no asset ID on the original Summer row. Both source keys keep their
native spelling. Each ordinary `scan` starts a new process. The mirror
opens before download planning and the upload-only source waits until
the upload inventory. Both folders stay on the same connected NTFS drive.

Give the 120-second mark 15 seconds of remaining life. Check two scans
before expiry and two after in `peerTombstone.previous` and
`peerTombstone.candidate`. Reject any scan crossing the deadline.

| Original | Previous worker | Candidate |
| --- | --- | --- |
| `Mirror/Summer/remote.jpg` | Downloads on scan 1 while the path is held | First downloads on scan 3 after expiry |
| `Mirror/Winter/remote.jpg` | Downloads on scan 1 | Downloads on scan 1 |

On scan 2 the previous worker still has both mapped files. Its final
inventory skips the held Summer path, so only Winter counts as unchanged.
Check unchanged counts of 0, 1, 2, 2 for the previous worker and
0, 1, 1 or 2, 2 for the candidate. A readiness retry on scan 3 can
include the newly downloaded Summer file in the final inventory.

Require each distinct body once, the original account and clock row,
all mapping fields and row IDs through restart, stable NTFS file
identities and no server mutations. Preserve the former photo. A Linux
run of the candidate expectations checks the fixture and timing only.
The Windows comparison requires both original Windows binaries.

## Replacement during the deletion interval

For revisions in `REPLACEMENT_REVISIONS`, the current observer runs
[28 confirmed imports](ntfs_replacements.py) and the three
[local removal trials](../../prototype/local_trash_replacement.py).
The [host verifier](ntfs_unlink.py) checks the revision and observer
digest together. Only the archived pairs for `11ed12c4` and `7fb475ba`
accept 16 and 20 imports respectively. The current NTFS job with a
pinned replacement observer allows 256 KiB for the result. The archived
jobs had a 192 KiB limit. Jobs without this observer keep the 128 KiB
limit and omit the `replacements` section.

Run each imported case in both source orders. Keep the donor and a copy
of the downloaded original unchanged. Let the guest clock cross each
120-second deletion deadline naturally during the watcher trials.

* Switch the nested mirror from Summer to Winter. The parent inbox
  may remove its separate photo only after comparing the uploaded
  original. Keep the edited mirror file and mapping with and without
  a live deletion mark. Repeat with no Winter listing and both live
  and expired deletion marks. For expired marks test exactly 120
  seconds and 120 seconds plus one 100 ns tick. The shipping worker
  samples the clock twice. A live mark defers the file silently.
  Otherwise require one selection conflict. Check the original row,
  file identity and account time on restart.
* Repeat the four expired cases with the mirror set to the whole library
  and the old asset in trash. Exclude the independent photo from the mirror.
  Keep the original Summer mapping and the local edit. Only the parent
  inbox's separate photo may be uploaded and removed.
* In eight more imports, edit the downloaded `x.jpg` in place and place
  the old Summer asset in remote trash. Start with only an unrelated
  empty upload folder called `elsewhere`. Compare the expired Summer
  row, account clock and edited file before and after the empty scan.
  Add the mirror and its parent cleanup inbox in both orders. Select
  either the empty Winter album or the whole library, with `y.jpg`
  excluded from the mirror. Repeat each selection for 120 seconds
  and for 120 seconds plus one 100 ns tick. Check that saving the
  selection keeps the row, clock and edit. Require one conflict on
  each of the next two starts. Only the first may transfer and remove
  the independent `y.jpg`. Compare the original row ID, the edited
  file's NTFS identity and bytes, and the updated account clock on restart.
* Leave that marked name vacant. Keep the same watcher through expiry
  and require exactly one Winter download after expiry.
* In separate folders, upload a replacement in Summer. Wait for its
  committed mapping before publishing the old ID in Winter. Repeat
  with the ID already listed when the watcher starts. Require
  two polls of each album while the mark is live, no early request,
  then one original in Winter. For both download cases, compare NTFS
  identities, timestamps, bytes, rows and account time on restart.

After a real local unlink, check one recoverable trash request. Replace
the file while monitoring and again while stopped in a fresh profile.
Require a new upload before expiry and no repeat on restart. In the
third run, remove the private completion receipt from the stopped
fixture. The replacement must stay local with an explicit error
through expiry and restart. Preserve the unrelated remote photo.

## Large album histories and filtered renames

For `635d0c64` and later packages pinned in `ALBUM_HISTORY_REVISIONS`,
the same command runs [six more trials](ntfs_album_history.py) before
registering the donor import. The observer has 55 minutes in the
standard account and the host allows 75 minutes including Windows setup.
Keep earlier packages on their original trial selection and time limits.
Check the eleven input digests, the staged observer digest and the
packaged worker against the COM1 evidence. Require all six results under
`albumHistory`, each from a separate temporary profile on local NTFS.

In `cold`, keep 100,001 excluded rows in Holiday. Require the reserved
album and missing membership diagnostics, the protected original and
pending photo, and one download each to the root and Family. Check
their row IDs, identities and the account clock after restart. Keep
the former backslash layout on Linux.

Compare the [live album renames](../../prototype/README.md#large-album-histories-and-local-renames)
in `remote`, `guard` and `owned`. Require the original directory, photo
and mapping ID through the move from Holiday to Moved and the independent
root download. In `guard`, require refusal while an unrelated document is
present and recovery after moving it away. Only `owned` creates and renames
the album on the server. Check its new ownership key before restart and
the retired lease afterwards. The excluded mappings must remain untouched.

In `held` and `indexed`, rename the first and 257th JPEG respectively
alongside 100,000 excluded files. Check the original file and mapping ID,
one further download and 2 or 258 unchanged mappings after restart.
These cases select the two positions by download order. The Linux
open-handle observation is separate from the NTFS rename evidence.

For `d1ef8a39` and later packages pinned in `RENAME_CONFLICT_REVISIONS`,
verify the twelfth input digest for the [occupied destination trial](../../prototype/album_rename_conflict.py)
and require two additional results under `albumHistory`. In `remoteConflict`
and `ownedConflict`, check two independent refusals when the second photo
would replace a dormant mapping under Moved. Keep both active rows, the
dormant row, the album lease and the clock unchanged. Revert to Holiday,
rename to Recovered and reopen. Only the owned case sends the successful
rename to the server. Check all three row IDs, both original photos and the
retired lease after restart. Keep `635d0c64` on its six original cases.
Require the 13th exact test, `albumRenameConflict`, in the application
library harness. Verify that Windows matches the differently cased path
and rolls back a conflict introduced after planning the move.

## NTFS renames with and without native events

For `0b717dbc` and later packages pinned in `NTFS_RENAME_REVISIONS`,
require the 14th exact test, `pinnedRename`, from the application library.
Check the original file and parent directory. Require the ninth
`albumHistory` result, `periodic`, in addition to `held` and `indexed`.
The [periodic trial](../../prototype/large_filtered_move.py) uses 16 empty
named mirrors to take the native subscriptions. The 17th mirror has no
native events and no filler files. Require the renamed 257th mapping,
the next download, no server mutations and 258 unchanged rows on restart.

For `owned`, wait for one unchanged photo. For both `owned` and
`ownedConflict`, compare each move in `localRenames` while the unassigned
inventory is held. Check the directory and all original file identities
on both sides. Record each method separately. A `direct` move has no
Windows error. A `parked` move records the direct refusal (WinError 5, 32
or 33), moves just the originals outside the mirror, renames the
folder and returns the originals. Check any empty internal staging
directory retains its identity. Count this only as recovery after a
blocked direct move. Retain the refusal in the acceptance record even
when the recovered transfer succeeds. Remote renames must have no local
test moves.

For every entry in `INDEXED_MOVE_REVISIONS` require the 15th exact
test, `indexedChildren`. Use the `01d41985` workspace with its own
package. The original `0c18cca7` test tried to open a child before
acquiring the watch root. Keep that failure visible when replaying it.
Check that releasing observations under the selected folder leaves
its similarly named neighbor pinned. Check the [257 active originals](../../prototype/README.md#remote-rename-of-an-album-with-257-active-files)
in `activeMove` and `heldMove`. Verify two refusals and the original
album ID in the held trial, and both cold starts. In `periodic`,
verify the worker still has the intermediate file open at the next
album page, then rename it again before the response. Check row 257,
the original identity and timestamp, and all 258 files on restart.

When replaying `635d0c64`, `d1ef8a39` or `0b717dbc` from the newer checkout, keep
the original Git commits available. The host retrieves the changed
fixtures from each package's own commit and verifies their original
digests. Keep the 12 and 13 exact tests respectively.

## Restart after importing a large database

From `473eca1e` onwards, run the [packaged restart trial](ntfs_restart.py) last.
It registers an import in the disposable account. Keep the synthetic
future reservation and two names of the initial snapshot separate
from actual process loss. Verify one upload across the first scan
and four restarts, two checkpoints, seven sealed generations, the
original hard links and the donor history. Neither clock is changed.

For `659dcc94`, [`6d89e7d4`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49124042354/artifacts/16680696745),
[`fea47882`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49133086262/artifacts/16684516984)
and later packages pinned in `LARGE_IMPORT_REVISIONS`
in [the NTFS driver](ntfs_unlink.py),
the same command then runs a second isolated profile in the disposable
standard account. Both original test directories must have moved back into
the first fixture before the new profile claims their names. Allow additional
space for the donor, the active copy and two backups, each over 128 MiB.
Pin the full product SHA after the candidate build. The driver includes all
12 native checks and requires both restart results for each selected SHA.

The [large import](../../prototype/shipping-handover/imported_tombstone.md)
uses a real worker download from a private loopback peer. A dropped padding
table leaves a large SQLite freelist in the stopped donor. Its only row is
marked deleted for exactly 120 seconds in 2021. Move the original outside
the watched folder and put different bytes under the same name. Require
`restart.largeImport` in the COM1 report. Check the first sealed snapshot
and the staged database both exceed 128 MiB, the first scan uploads the
replacement once, and the next scan keeps its asset, album, row and clock.
The donor, both local files and the original seal must survive both starts.
The archived `473eca1e` report covers the smaller interrupted import only.

From `78c47669` onward, pin the same full revision in `LARGE_IMPORT_REVISIONS` and
`WAL_IMPORT_REVISIONS`. Keep the standalone DELETE case, then use a third
fresh profile and loopback peer for `restart.largeWalImport`. Allow space
for an additional large seed, frozen donor, staged database and backups.
After dropping the padding table, commit the removal and account time in
one WAL transaction. Copy the main database, WAL and SHM while the sole
writer is idle, before closing it. No worker is interrupted in this case.

On a disposable copy, the main file alone must show the original download
and its later account time. Adding the sidecars must reveal the exact
120-second tombstone and the 2021 clock. Compare all mapping and account
columns and row IDs with the standalone staged database and the first
sealed backup. Check `largeWalImport.wal` for the three donor file sizes
and hashes, both clocks and statuses and the distinct staged hash. Require
one replacement upload and none on restart, with all original donor files
unchanged. Keep `47f0cd28` and earlier plans on their original checks.

With the observer after `78c47669`, compare every mapping and account
column including row IDs on both starts for each large import. Check
the original modification times of the donor and media, the active YAML
against the receipt, and the original reservation file's identity and
modification time. The first run at `78c47669` used the earlier observer.

The [guided second import](README.md#repeat-the-import-after-wpf-transfers)
separately exercises the actual packaged editor and worker.

## Import a newer profile after an interrupted Save

For the revisions in `SAVE_CHANGED_REVISIONS` (starting with `1782c07f`),
check all three entries of `restart.saveChanged`. An NTFS sharing refusal
interrupts an ordinary settings replacement while two names still refer
to the original configuration. Use that result for the middle case. In
two separate profiles reconstruct the states immediately before linking
the original and after replacing it. Compare each file's identity, link
count, modification time, size and digest through the next two selections.

The second source uses a separate synthetic worker profile with a different
batch size and one real loopback upload. Copy its .NET-compatible YAML and
standalone SQLite database in two steps. Consent given between the steps
must expire. Confirm the new offer, verify the mapping and account clock,
and check that the retired profile cannot watch. Only the seed upload
should reach the peer. Keep this worker test separate from the
[installed WPF comparison](../../prototype/shipping-handover/windows/repeat-import-changed-donor.md).

## Observe NTFS names

The [native name observer](../../prototype/windows_delete_name.py) records
the link counts, volume, names and query results for each operation.
In `names.delete-both-links.before.alignment54` compare both 12-byte
queries on the same handle. Keep the aligned status block and compare
offset zero with offset four, the returned sizes and raw NTSTATUS values.
Older trials predate this optional comparison. The
[packaged worker](../../prototype/large_folder_deletion.py) runs seven
independent trials with synthetic originals and a guest loopback peer.
Compare an outside hard link, immediate and delayed removal after a move,
an independent replacement, an offline edit, and cancellation of a pending
deletion on the first and 257th photos. Check that the worker holds the
new download immediately. Only confirmed final removal should cause one
recoverable trash request. Check the same mappings again after restart.

For `edbe2024` check the offline edit at first completion after restart.
Require all 257 unchanged entries and a page-two request. Query the
watcher's open handle on the edited photo before removing its last name.
Read the reports through three further page-two requests. Identify the
initial content mismatch and exactly one request for `photo-256` through
Stop. The worker discards the observation after a mismatch. A later
report of unobserved absence alone cannot establish that the comparison ran.

## Keep private profiles out of media cleanup

The same guest runs the [profile probe](ntfs_profile_media.py) with the
packaged worker and a guest loopback peer. New workspace receipts pin the
probe in `profileMediaSha256`. Earlier receipts have no coverage here.
On the fresh desktop the probe creates synthetic YAML files exclusively in
the WPF and service recovery directories under LocalAppData, the retired
service directory under ProgramData and two temporary trees. It stops if
a fixture directory already exists. Keep the profile probe on this
disposable desktop.

Check `profileMedia` in the native report. The probe verifies the NTFS
identity of each path, including a junction to LocalAppData, junctions
directly into private directories, mixed case and a trailing dot on an
unregistered import staging directory. Save, Check draft and Apply must
refuse all ten selections before the first connection. Scan, Watch and
export must also refuse a previously saved source below the stage.
Settings must stay unchanged through each refusal.

After correction, the recursive upload with local cleanup must skip the
stage and an independent profile with backups. Only the ordinary YAML in
`ifw-import-42-summer` should transfer and disappear. Compare its digest,
the five private file IDs and hashes, and the zero uploads after restart.
The [service migration and second session](README.md) require their own
installed package and user sessions.

For workspace receipts with `lateLogClaim`, also compare the external
logs after the first healthy scan with the files after a new import
reservation. The test creates a fresh registry only in the disposable
account. Require the same file IDs and SHA-256 values, no extra transfer
and both the shutdown and failure lines in the private log. No registry
may remain after the comparison. Earlier receipts omit this case.

## Review the guest result

The `d0e8d92e` host preparation matched all 43 workspace executables
to the compiler records. The three selected executables contained the
19 requested test names. Both DVD readbacks matched all 47 files and
`manifest.json` (SHA-256 `dcb3e3e8ffa092f0825cee09e0e83289ccd9119705354e4b772c0d6610f0f634`).
That digest applies only to the archived `d0e8d92e` comparison. Retain the
new manifest digest in `inputs.json` for `07e3a7ef`.
Only the guest can confirm the 19 test results, both large database
imports, six active history groups, eleven album history groups, the
watched and periodic renames, 28 replacement cases and eight transfer groups.

Keep `inputs.json`, `native-ntfs-unlink.json`, `result.json` and
`installation.json` together. The raw report includes each Rust exit code
and log even if the remaining trials pass. If a query fails, record the
native error, panic location and operation from the tested revision of
[unlink_windows.rs](../../../../rust/crates/safe-fs/src/unlink_windows.rs).
For example, on `a531bdfd` lines 177, 179, 183 and 185 check the object
before the rename, after the rename, after removing the first name and
after removing the final name. Compare the corresponding native samples
before attributing an error to a particular Windows call. The supervisor
retains a failed report, requests normal shutdown and fails the run.
Check the recorded guest shutdown, scratch cleanup and
`ntfsComparisonAccepted` before recording a pass.

## Check the initial WAL index

For `f685f996`, verify the two additional MSVC integration programs
against the compiler stream. Require `handles.exe` from `safe_fs` and
`stopped_wal.exe` from `ifw_persistence`. Check write sharing, unchanged
file length and refusal of both an alias and a replacement on local NTFS.
Check both WAL files for write access, preserve the live SQLite lock
and require refusal of a zeroed index with either an empty or a
committed WAL. Keep the SMB observations separate.

After shutdown, replay the raw report from the same checkout with the
original inputs. Keep `new_evidence` set to this NTFS run. The command
must exit successfully and print the candidate revision and 25 verified
tests at `f685f996` or 19 for the earlier selections below.
A mismatch or missing result leaves this trial open.

```bash
python3 -IB - "$new_evidence" "$windows_package" "$windows_receipt" "$workspace_zip" "$workspace_sha256" "$revision" <<'PYTHON'
from pathlib import Path
import json, sys
sys.path.insert(0, 'tools/rust-qa/windows-local/desktop-connection')
import candidate_pair, install, ntfs_unlink, verify_snapshot_batch as replay

out, archive, receipt, workspace = map(Path, sys.argv[1:5])
pin, entries = replay.package(archive, receipt)
job = replay.read(out/'inputs.json')
stats = replay.read(out/'installation.json')
raw = out/'native-ntfs-unlink.json'
assert job['trial'] == stats['trial'] == 'ntfs-unlink'
revision = sys.argv[6]
assert revision in (candidate_pair.REVISION, candidate_pair.BATCH_EDIT, candidate_pair.PARENT_EDIT,
                    candidate_pair.CLOSE_EDIT, candidate_pair.NTFS_EDIT)
assert job['revision'] == pin['revision'] == revision
assert job['packageSha256'] == pin['packageSha256']
candidate_pair.check_package(revision, pin['packageSha256'], entries)
assert all(job['files']['app/'+n] == entries[n] for n in install.PACKAGE_FILES)
ntfs_unlink.verify_workspace(workspace, sys.argv[5], job)
assert replay.digest(raw) == stats['nativeNtfsSha256']
report = json.loads(raw.read_bytes())
assert report == replay.read(out/'result.json')
install.validate_result(job, stats['desktop'], report)
assert len(report['tests']) == (25 if revision == candidate_pair.NTFS_EDIT else 19)
assert all(stats[k] is True for k in ('completed', 'shutdownAcknowledged', 'scratchRemoved', 'ntfsComparisonAccepted'))
assert stats['encryptedDisk']['removed'] and stats['encryptedDisk']['keyDestroyed']
print(job['revision'], len(report['tests']), 'NTFS tests verified')
PYTHON
```

To exercise just the host checks with synthetic receipts and no VM, use

```sh
python3 -B -m unittest discover -s tools/rust-qa/windows-local/desktop-connection -p test_ntfs_unlink.py
```

## Transfer checks in the same standard account

The [transfer observer](ntfs_transfers.py) runs eight more fixtures on
the packaged worker with private profiles and guest loopback servers.
Every new workspace receipt pins the observer in `transferSha256`.
Compare the eight `transfers` reports with the same revision on Linux.
Check Stop during upload, the refused download mapping and account clock,
both cross-source orders, overlapping deletion and the last upload-new
batch through restart. Verify four successful downloads after retry
and all fifteen album removal cases. Each surviving album must retain
its original without a server mutation. A missing, failed or mismatched
report fails the run. Older reports without the observer provide no
transfer coverage.

The [shared-writer fixture](../../prototype/cleanup_open_writer.md) uses
separate profiles for a single scan, a running watcher and four cases
after turning deletion off. In `transfers.cleanup_open_writer`, compare
`scan` with `result` (the live watcher). Only the live watcher waits
through two cleanup retry intervals. Both runs must retain the open
photo, commit the first transfer time, upload the edit after restoring
the old timestamp and restart quietly. Check both asset IDs in order
and all four cases under `keep`.

The host sets `singleScan` in the workspace receipt. Only the archived
observer digests from `c6c1130a`, `f63545e8` and `0ef64328` allow
reports without this scan. Those runs provide no single-scan evidence.

## Restore membership after a late edit

For `9153d990` and later packages pinned in `RESTORED_ALBUM_REVISIONS`,
the same NTFS job runs the [restored album trial](../../prototype/restored_album_edit.py)
before the profile import. Keep both fixture hashes in `restoredAlbumInputs`
aligned with the package commit. Check the separate `restoredAlbumEdit`
result alongside the eight transfer groups. Earlier receipts omit this trial.

The loopback peer reinstates a photo in its album after the worker has
compared the original. Check two starts with each of three local files.
The unchanged original must reopen without errors. A same-size edit with
the old modification time must retain its file ID and report a conflict
on both starts. After saving the edit separately, restore the original
bytes on that same file and verify two more clean starts. An independent
replacement with identical bytes and time must keep its distinct file ID
and report a conflict. All cases must preserve both mappings and leave
the server originals untouched.

## Repeat the transfers on a separate Linux inotify quota

Use the Linux x64 package from the same commit, with `REVISION.txt`
beside the worker. The [Linux runner](../../prototype/transfer_container.py)
uses the local Python image pinned in `native_watch_container.py` and a
fresh output directory. From the repository root run

```sh
python3 -IB tools/rust-qa/prototype/transfer_container.py "$linux_worker" \
  --output "$checks/transfer-uid-02"
```

Docker runs as UID 65532 with loopback only, no capabilities, a 512 MiB
memory limit and a private 2 GiB tmpfs for the download reserve. Check
the image, worker and fixture hashes in `inputs.json`. Compare the eight
verified cases in `result.json` with `transfers` in the Windows report.
