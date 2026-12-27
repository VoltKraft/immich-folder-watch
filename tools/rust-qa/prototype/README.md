# Local x64 Linux prototype

## Edits during download publication

Run the [four cases](download_publication.py) as an ordinary Linux user
with a C compiler and a dynamically linked worker. The test compiles a
[temporary observer](download_publication_sync.c) for the initial scan.
It waits at the first successful directory sync with the new photo in
place. The observer is absent from both subsequent scans.

```sh
python3 -IB tools/rust-qa/prototype/download_publication.py "${BIN:?}/immich-folder-watch-worker"
```

Compare an unchanged photo, a later edit, replacement by a different
file and an in-place edit before the initial mapping. Replacement must
fail without adopting the new file. Both edits must upload exactly
once. Verify the initial mapping against the remote original and
the final mapping against the local bytes. Repeat independently on NTFS.

Run the additional six Linux observations twice on a fresh profile
per case. Keep their results separate from the four cases above.

```sh
python3 -IB tools/rust-qa/prototype/download_publication.py "${BIN:?}/immich-folder-watch-worker" --metadata
```

Check a size change with restored time and a same-length edit with
a new time. Each must upload once whether edited during publication
or after the first scan. The two `neither` controls reproduce the
[known limitation](../../../docs/rust/local-1e7ddbf0.md#edits-with-unchanged-metadata)
of the fast comparison. With both fields restored, verify that the
local and mapped digests differ and no upload occurs. Record these
as unsynchronized edits. If detection changes, review the controls
against the shipping reference before changing the expectation.

## Interrupted download date repair

Run the [Linux observer](interrupted_download_repair.py) twice as
an ordinary user. It uses a loopback peer and disposable profiles.

```sh
python3 -IB tools/rust-qa/prototype/interrupted_download_repair.py "${BIN:?}/immich-folder-watch-worker"
```

The peer changes the date after the first download. The observer
terminates its own scan once the file time changes. Count the trial
only if a stopped copy contains one matching download repair and
the mapping still carries the old date. A fast scan may finish
before the observer can interrupt it. Preserve such a miss separately.

Check immediate recovery in the first profile. In the second profile,
read back each change to directory exclusions, album, file exclusions
and extensions. Check the same pending repair after each scan.
Restore the original selection. In both profiles, check two scans,
one download overall, no upload, the original inode and content,
an unchanged account clock and an empty journal. This tests a
process interruption. Run power loss and NTFS checks separately.

To check a local edit while the journal is pending, repeat twice with
the same binary and the following option.

```sh
python3 -IB tools/rust-qa/prototype/interrupted_download_repair.py "${BIN:?}/immich-folder-watch-worker" --edits
```

Compare an in-place edit and a replacement of the same size. With
the old modification time, require two refused scans and an intact
journal. The observer then changes only the timestamp. The other
two cases keep the target time from the interrupted repair. All four
must upload the edited bytes once, retain the original server asset
and record the new mapping. Verify a quiet restart and no pending
repair. Keep a missed interruption separate from a completed case.

## SQLite files during startup backup

Use a verified Linux x64 package as an ordinary user. Run this
[startup comparison](worker_wal_close.py) separately from the shutdown
cases. Each run creates two disposable profiles with a loopback peer.

```sh
python3 -IB tools/rust-qa/prototype/worker_wal_close.py "${BIN:?}/immich-folder-watch-worker" --startup-backup
```

The observer stops its watcher after the first successful upload,
leaving the committed WAL and its index in place. During the next scan,
it suspends its own worker and requires a new `snapshot.partial` with
no `snapshot.db` in the same directory. It moves both original companions
aside and resumes the worker. A missed window fails the trial. Require a startup error and a recovery marker
before attempting a separate read. That read must refuse the incomplete
database without changing the marker. Restore both originals and compare
the previous clock. A clean checkpoint must report one unchanged file,
remove the marker and leave the peer with exactly one upload.

## SQLite files at watcher shutdown

Use the verified Linux x64 package as an ordinary user. These checks
create disposable profiles and use a local HTTP peer. Run the desktop
trial on the private GNOME test host with the [tray prerequisites](gnome_quit_check.md).

```sh
python3 -IB tools/rust-qa/prototype/worker_wal_close.py "${BIN:?}/immich-folder-watch-worker" --separated-pair --busy-checkpoint
python3 -IB tools/rust-qa/prototype/worker_wal_export.py "${BIN:?}/immich-folder-watch-worker"
python3 -B tools/rust-qa/prototype/gnome_desktop.py \
  --exe "${BIN:?}/immich-folder-watch" --check-permission-draft tray-restart-wal \
  --output "${CHECKS:?}/tray-restart-wal-01"
```

In the first twelve worker cases the upload has committed before one original
companion is moved. Leave its name absent or put identical or unrelated
bytes there. Check both names with and without `--checkpoint`. Require
a failed close without a receipt or an additional backup. Restore the
original, check the last successful sync and require a clean checkpoint
without another upload.

Omit `--separated-pair` only for older workers. It adds four cases
that move both companions and retry before restoration. Start with
either a description or a scan. Repeat reads, scans, Save and Watch.
Require a recovery message and no change to the main database,
settings, backups or upload count. Check a sealed recovery copy
separately. Reject an identical copy of the WAL. After restoring
both originals, reading the clock must leave the marker intact.
The checkpoint must remove it and report one unchanged file.

On Linux x64, `--busy-checkpoint` adds three terminal checkpoints.
Hold a read transaction open and observe the worker's exclusive
checkpoint lock on the index before and after the operation.
SQLite's Unix VFS uses byte 121 for this lock. The observer uses
`F_GETLK` and keeps its descriptor open until after the reader closes.
A missed lock observation fails the trial.

With both names intact require a busy error and no recovery marker.
In the other two cases move both files while the lock is held.
Check the close error, early retries and recovery as above. All
three stops must leave one extra backup and no acknowledgement.
The worker creates that backup before trying to truncate the WAL.
Ordinary Linux shutdown hands off the live journal without truncation.

The export observer uses five pairs of fresh profiles. For export
and Scan compare an accepted upload with an HTTP 503. Also close
the scan report pipe before the worker can write. In each pair
keep both files in place once and move both before the other reply.
Check the normal export's database and settings hashes. With files
missing require a failed command without a copy or export receipt.
Try Scan, export, Describe and Scan again. Confirm the same recovery
message, marker, original bytes and single request. Restore the two
originals, including the empty WAL after a rejected request. Require
a clean checkpoint and a new upload only after a rejection.

On GNOME request Restart while the upload is held. Move both files
before the peer replies. Require a visible shutdown error, one start
and stop, unchanged settings and no new backup. After Quit return both
originals and check the mapping with a fresh scan.

## Cancel and confirm logout on a private desktop

Use the paired editor and worker from one verified package and a fresh
output directory. Run on a Linux x64 host with Mutter, PyGObject, D-Bus
and the GNOME trial dependencies.

```sh
/usr/bin/python3 -IB tools/rust-qa/prototype/test_gnome_session_end.py
/usr/bin/python3 -IB tools/rust-qa/prototype/gnome_session_end.py \
  "${BIN:?}/immich-folder-watch" --output "${CHECKS:?}/session-end-01"
```

The [observer](gnome_session_end.py) starts a separate session bus and
Mutter compositor. Its private portal sends repeated Query End signals.
Require a single response after the watcher exits. Cancel the request,
confirm one new watcher, then hold a synthetic upload past the second
query's response budget. Require the ping to close before the upload
response. Signal Ending, release the reply and check normal exit, one
mapping, unchanged settings and two starts and stops. No host session
ends. Run the separate [Fedora logout](flatpak/login-guest/README.md#end-the-session-during-an-upload)
to check the actual desktop deadline and the next login.

## Restore the editor after graphics device loss

Use the extracted Linux x64 package and a fresh output directory for each
trial. The [observer](gnome_graphics.py) admits the retained build of
[submit_loss.rs](../graphics/submit_loss.rs) by SHA-256. It loads only
in the private editor process on Mesa lavapipe, without a hardware node.
After a successful submission and queue drain it returns one simulated
device loss. Do not inject a fault into the host compositor.

For the [private trials at 20c5c34d](../../../docs/rust/local-20c5c34d.md)
use the [queue dispatchers](../graphics/queue_loader.rs) exported by
the system loader. A replacement device can return different function
addresses for the same commands. The previous observer aborts on such
a change. Keep that failure separate from application recovery. Build
the single and paired observers in fresh directories. For a historical
comparison keep the original single observer at
`artifacts/rust/graphics/quiesced-submit-01/subject/submit-observer/libvulkan.so.1`
and build the paired one without `--loader-queues`.

```sh
qa=tools/rust-qa/prototype
python3 -B "$qa/../graphics/paired_submit.py" "$checks/single-submit" --loader-queues --single
probe="$checks/single-submit/submit-observer/libvulkan.so.1"
python3 -B "$qa/gnome_graphics.py" "$package/immich-folder-watch" "$probe" "$checks/control" --control
python3 -B "$qa/gnome_graphics.py" "$package/immich-folder-watch" "$probe" "$checks/loss"
python3 -B "$qa/gnome_graphics.py" "$package/immich-folder-watch" "$probe" "$checks/outage" --outage
python3 -B "$qa/../graphics/paired_submit.py" "$checks/paired" --loader-queues
python3 -B "$qa/gnome_graphics.py" "$package/immich-folder-watch" \
  "$checks/paired/submit-observer/libvulkan.so.1" "$checks/twice" --second-loss
for action in complete quit; do
  python3 -B "$qa/gnome_graphics.py" "$package/immich-folder-watch" "$probe" "$checks/import-$action" --import-loss "$action" || exit 1
done
python3 -B "$qa/gnome_ime.py" "$package" "$checks/ime"
```

In the loss run observe the original surface unmap, a new surface map,
the recovery notice and new frames. In both runs require the focused
unsaved album name, another keystroke, exactly one upload by the same
watcher and unchanged saved settings after discarding the draft.
For two independent losses, use the [paired observer](../graphics/paired_submit.py).
Require the new surface to accept keyboard input and present frames for
at least six seconds before arming another fault. Check two queue drains,
two automatic replacements and a single transfer. An explicit activation
after a frozen frame helps diagnose a failure and does not count as a pass.
The outage case hides only the editor's temporary ICD manifest through
the automatic retry and two explicit activations. Restore it and check
the same window state. The [import cases](gnome_graphics_import.py)
delay a confirmed operation before the worker starts. Verify the original
D-Bus owner, exactly one import, unchanged donor and either one upload
in the selected destination or a clean exit with no watcher.
After the upload require a new frame and the accessible Quit button
with the same destination owner and watcher before invoking Quit.
The [IME trial](gnome_ime.py) uses IBus Anthy to compose a Japanese album
name, then checks the transfer and mapping after restart. Run the
[Orca traversal](gnome_reader.md) separately in both editor languages.

## Protect private profiles

Run `python3 -B tools/rust-qa/prototype/profile_media.py WORKER` on a
portable Linux build. The trial uses disposable profiles, a loopback peer
and a synthetic import record. A recursive YAML watch with local cleanup
must leave the staging copy and other private profiles untouched, process
the adjacent ordinary YAML file once, then stop on a newly registered
overlap. A claim arriving during the Apply request must preserve the saved
configuration. Repeat on the Windows VM with an intermediate junction
and case variants of the staging name. Use only synthetic credentials.

Run `python3 -B tools/rust-qa/prototype/profile_albums.py WORKER` on
Linux to check collisions with a synchronized album, a private directory
appearing during download and a marker appearing during a preceding
upload. Check the queued file at the root, in a descendant and below
a private ancestor. No private file should be uploaded, overwritten or
removed. After a conflict stops the watcher, the next start must pick up
the new file in the other upload-new folder exactly once.

Run `gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY --check-appearance`
to check the editor with GNOME's light, dark and high-contrast settings.
The [observer](gnome_appearance.py) switches themes inside the private
session, reads the Settings portal and compares the visible connection
label and panel in PipeWire frames. A synthetic photo should upload once
and the same watcher should survive each switch.

Run [the remote polling trial](remote_poll.py) with the extracted worker.
It refuses the Socket.IO routes and adds a photo at the private peer after
the initial inventory. A mixed profile uses a 120-second local batch
interval. A second mixed profile checks the regular local deadline across
successive album polls. A profile containing only upload sources provides
the control. Keep the synthetic mirror and upload inbox outside the first
16 native registrations to observe the timers independently of filesystem events.
If the host user cannot add another inotify watch, run
`native_watch_container.py "$worker" --remote-poll` with Python. This
uses the local kernel under a separate UID with loopback networking.
The GNOME upload-failure trial also accepts the next scheduled local scan
when the worker reports periodic scanning for the inbox.

Run `gnome_desktop.py --exe /path/to/immich-folder-watch --output /private/new-directory --check-album-failure`
to follow a failed local upload across an album poll. The fixture checks the
ordinary editor in English and German, the durable error log, notifications
and a successful correction without restarting the watcher. If changing
language invalidates an AT-SPI object, the observer discards the partial
label list and reads a new tree within the original timeout. The editor
and GNOME Shell must remain alive throughout. To observe the
released .NET desktop with the same long batch interval, use the
[private Flatpak comparison](shipping-handover/README.md).

### Download from an album served with HTTP compression

Run the [encoded inventory trial](encoded_inventory.py) against the extracted
worker or the complete x64 archive on its native system.

```sh
python3 -B tools/rust-qa/prototype/encoded_inventory.py "$archive" --output "$new_report"
```

The private server serves the album list and paged search with identity,
gzip, deflate and Brotli. It also serves encoded metadata without negotiation.
Check the full original bytes and the saved IDs before and after restart.
The incomplete-inventory control truncates or damages a response. The
mapped photo must survive until the server supplies a complete empty inventory
and confirms the asset is in its trash. Use `--old` for the
`589014bd` regression control. The Linux trial also accepts `--sdk` and
`--signed-package` to run the shipping .NET reader on the same responses.

### Recover a download after freeing disk space

Run these commands from this directory with the extracted Linux x64 package.
The [worker trial](download_free_space.py) creates a private Linux mount and
network namespace. Its loopback peer serves a 27-byte original from a named
album. A 128 MiB tmpfs has less than the required 1 GiB reserve. The trial
grows that same filesystem to 1.5 GiB and downloads the original, then
reopens the profile and checks its SQLite row, account clock and file identity.

```sh
python3 -B download_free_space.py WORKER --output worker-result.json
python3 -B gnome_desktop.py --exe DESKTOP --download-free-space reserve --output GNOME_RESULTS
python3 -B download_reserve_stream.py WORKER --sdk SDK --signed-package FLATPAK_PAYLOAD
```

The [GNOME observer](gnome_download_free_space.py) reads the current Overview
in English and German. It checks the destination filename, the reserve and how
to recover. The same running watcher must download the original after capacity
increases. On restart, the new watcher must retain the original without another
download.

The [streaming trial](download_reserve_stream.py) exercises seven cases
against the signed .NET worker and the extracted Rust worker.

| Original and free space at the destination | Expected result |
| --- | --- |
| Empty original, one page below 1 GiB | Report the reserve and leave the profile without a mapping. |
| Empty original, exactly 1 GiB free | Save the zero-byte file and its mapping. |
| One byte, exactly 1 GiB free | Report the reserve. |
| One byte, one page above the reserve | Save the byte and its mapping. |
| Chunked original, space reaches the reserve after the first block | Reject the final byte and remove the partial download. |
| Server returns HTTP 503 with less than 1 GiB free | Report the server refusal. |
| Response ends before its declared length with sufficient space | Report the failed transfer. |

Both worker trials accept `--sdk SDK --signed-package FLATPAK_PAYLOAD` to
compare the shipping .NET 3.0.4 worker. For the previous package `e581dd7`,
add `--previous` to each worker trial and select `--download-free-space previous`
on GNOME. Its Overview shows a transport error even though the peer returned
HTTP 200 and delivered the complete original.

### Limit retries on a full drive while a second album downloads

The [two-volume trial](reserve_retry.py) runs a one-file batch with two named
albums on separate private Linux tmpfs mounts. The older original initially
targets a 128 MiB filesystem. The peer publishes a photo in the second album
after the first failure. Its target has 1.5 GiB available. The trial creates
filtered filesystem events during at least 12 seconds of continued pressure.
Check the original-request times, the healthy photo's committed mapping, the
reserve warning and the watcher PID before growing the first volume. A cold
restart must preserve both files and mappings without fetching another original.

```sh
python3 -B reserve_retry.py WORKER --sdk SDK --signed-package FLATPAK_PAYLOAD --output worker-result.json
python3 -B gnome_desktop.py --exe DESKTOP --download-free-space paced --output GNOME_RESULTS
```

Add `--previous` to the worker command and select
`--download-free-space repeated-control` on GNOME for package `27e52c1`.
That worker fetched the blocked original again after filtered filesystem
events. The signed .NET worker's periodic album pulls provide a separate
comparison for timing and delivery of the second photo.

The [partial-download retry trial](download_reserve_partial_retry.py) lets one
block reach disk before the last byte crosses the reserve. Each case recovers
by increasing the available space, publishing a different asset at the same
name, or serving a shorter original under the same ID. Check cleanup, the
HTTP request times and the mapped bytes after restart. When space returns
as another photo takes the only batch slot, check that the waiting photo
is pending and the space warning clears. Use `--previous` to
compare the repeated downloads by `27e52c1`.

The [Immich 3.4.2 trial](reserve_retry_immich.py) accepts an independent local
upload while a remote album download is waiting for space. Remove the blocked
asset from its album, grow the volume and publish a new original at the same
name. The test compares the actual upload and two download responses, all
three server assets, final album membership and local mappings.

```sh
python3 -B download_reserve_partial_retry.py WORKER --output partial-result.json
python3 -B reserve_retry_immich.py WORKER --output immich-result.json
```

### Exchange photos between GNOME and Windows

Use the extracted Linux desktop and the Windows ZIP from the same Git commit.
Follow the [fresh Windows guest procedure](../windows-local/desktop-connection/README.md#exchange-photos-with-a-private-gnome-desktop).
The guest has a new encrypted system disk without a backing image. Both applications
watch the same album on a disposable Immich 3.4.2 server. GNOME downloads
the first Windows photo. While both watchers are running, GNOME uploads a
second photo and Windows downloads it. Windows then uploads a third photo
and GNOME downloads it. Each desktop reopens its saved folder and reports
three unchanged files. The [paired desktop check](paired_desktops.py)
compares all three Immich IDs, album memberships and original bytes with
the local mappings. After normal guest shutdown, verify the guest and peer
reports together and retain the transfer counts after both restarts.
The [Windows relay](shipping-handover/windows/real_immich_guest.py)
delays the next album list response after a transfer by two seconds
to observe Last scan before an immediate rescan. Keep this trial separate
from performance measurements.

### Restart an interrupted first launch on GNOME

Run `gnome_desktop.py --exe DESKTOP --interrupted-first-start --output DIRECTORY`
with the extracted Linux package. It interrupts setup in a new private
profile and records the worker's on-disk state in `interrupted-setup.json`.
The ordinary GNOME editor then opens that directory, configures a test
folder and uploads a photo to isolated Immich. The first-launch report in
`result.json` identifies the original, both editor sessions, the recovered
database and the mapping and transfer time after restart. Run
`first_profile_start.py WORKER --previous OLDER_WORKER --output RESULT.json`
to check process loss, an 8 KiB partial database on Linux, and the original
worker's refusal. Supply `--initialized-by ANOTHER_WORKER` to complete a
first start begun by a different build that uses the same receipt format.

### Upload batch interval and size

Run `upload_batch_interval.py WORKER` with the extracted worker. It sets
a 16-second interval and a three-photo batch in a private profile. It
compares the pending queue with the time each original reaches the HTTP
peer. It then verifies the five saved mappings on restart and sends a
sixth photo with an explicit scan. Add `--previous` for `0b2bb7c`.
Use `--sdk SDK_DIRECTORY --signed-package FLATPAK_ASSEMBLY_DIRECTORY`
for the comparison with the shipping .NET worker. Both parameters use
the same inputs as [the overlapping upload trial](overlapping_uploads.py).

Run `python3 -B upload_batch_overlap.py WORKER --output REPORT.json`
with two native watches. The 12 cases cover both source orders for the
same directory and a nested uploadNew or uploadAll directory. One
photo must wait for the deadline. Two distinct photos must fill the
batch early. Check the POSTs, album and SQLite rows after a new scan.
Use `--previous` only for the failed package at `98cc6afe`. Use the
same SDK and signed package options for the separate .NET comparison.

On GNOME, run `gnome_desktop.py --exe DESKTOP --upload-batch-interval
--output DIRECTORY` to observe the pending counts in Overview. The
test needs a native file watch for its early full-batch measurement.
If the host account has reached its inotify quota, run the
[private batch trial under a separate UID](gnome-inventory-uid.md#observe-the-upload-batch-interval).
The separate native watch trial uses a batch size of one so it can measure
how quickly a file event wakes the worker.

### Upload order when local modification times match

Run `python3 -B upload_queue_order.py WORKER` in this directory with the
extracted worker. The peer refuses one upload with HTTP 503. Two photos
with the same modification time enter a one-file batch queue in separate
scans. Compare both sort directions, the admission reports, the first
attempts before the eligible retry, the persisted IDs and the restart.
Add `--previous` on package `f881c67` to observe the former order.

Open the packaged GNOME desktop in a private session with
`python3 -B gnome_desktop.py --exe DESKTOP --upload-queue-order first-arrival --output RESULTS`.
The observer reads both admissions on Overview and reopens the editor to
check the last scan in each direction. Use `--upload-queue-order previous`
for the comparison with the earlier package.

Run `python3 -B upload_queue_edits.py WORKER` for two independent watched
folders. While a backlog upload is in flight, the fixture adds a
higher-priority photo and edits the contents and time of an already
queued file. Check its original queue position, the newly uploaded bytes,
the saved modification time and all 27 mappings after restart. Each
script accepts `--sdk SDK --signed-package FLATPAK_PAYLOAD` for the
comparison against the shipping Linux worker, using its own database.
Use `upload_queue_edits.py WORKER --selected-batch` to edit the second
photo after the peer receives the first of three photos in one batch.

### Manual scan with a file still changing

Run `python3 -B gnome_desktop.py --exe DESKTOP --failure-notification pending-scan --output RESULTS`
on the extracted x64 pair. Use a separate directory and
`pending-scan-control` on `fea47882`. The trial stops the empty watcher,
starts writing a synthetic photo and requests a scan in Overview.
The three-second limit expires with one pending file and zero file errors.
Check the worker exit, empty upload history, unchanged database and
one synchronization warning. The control also announces completion.

Before retrying, switch to German, then back to English. Compare the
error immediately below **Sync error** and the counts below **Last scan**
in both languages. On `f6f4ace6` use `pending-scan` to see the English
diagnostic under the German heading even though the counts are translated.
Reload the saved settings and verify that monitoring remains paused.

After the writer closes, a second manual scan must upload the final bytes
once and report completion once. Check the original editor's entire
notification stream again after Quit. The ordinary trial without
`--failure-notification` also compares both languages on the same scan
before saving a new settings revision.

### Open a synchronization warning on GNOME

Run `python3 -B gnome_desktop.py --exe DESKTOP --failure-notification open --output GNOME_RESULTS`
with the extracted Linux x64 package. In a private GNOME Shell session the trial
changes a Connection setting without saving it, closes the window and removes
the watched album from the test server. After two failed inventories it opens
GNOME's notification list with Super+V and clicks the message using Mutter's
pointer. The notification contains generic text. The original editor opens
Overview with the missing album and recovery options, and retains its draft
and watcher. Restoring the album downloads one photo. A cold start preserves
its file identity, SQLite mapping and transfer time without another download.
Pause the restarted watcher and repeat the missing-album scan. The trial
reads the specific album diagnosis after the one-shot process exits, then
restores the album and verifies that the next scan clears the error.

Use `--failure-notification access` to revoke the test key's album-update
permission after the initial connection check. A click on that warning
reopens Connection with the denied permission. The watcher stays active
and Settings retains the unsaved file logging choice.

Run `--failure-notification access-first` and `--failure-notification sync-first`
to deny album-update permission and remove the watched album in either order.
The trial counts the editor's notification requests while both problems recur.
In the GNOME notification list, click both warnings and check the permission
details and missing-album diagnosis in the original editor. From Overview,
follow **View connection check** to the permission failure. Restoring the album
downloads one original, which stays unchanged after restart. Run
`access-first-control` and `sync-first-control` on package `1d00741` to observe
the second warning suppressed by the previous five-minute limit.

Run `python3 -B notification_replacement.py DESKTOP --output OUT` for the
next occurrence after a full five minutes. Check the ID of the notification
that each warning replaces. Add `--restart-service` to replace the private
notification service during the interval, or `--previous` for the `1d00741`
control.

With `--failure-notification retained`, leave the synchronization warning
open in the private GNOME Shell notification list for the full five-minute
interval. Match each request to the returned ID on both D-Bus connections,
including the editor's replacement addressed to the service's unique name.
Check the single visible notification before and after the replacement, then
click it and compare the ID of the default action with both replies.

Use `--failure-notification previous` with package `a46f9ad` to observe
GNOME dismissing the original notification. The control explicitly reopens
the editor after confirming that the notification click left it hidden.

Use `--failure-notification delivery` to refuse the editor's notification
after a permission check. The private session bus denies only
`org.freedesktop.Notifications.Notify`. Reopen the editor, check its delivery
guidance and verify the denied album permission separately. While the bus
still refuses notifications, publish a photo and check its bytes and mapping
with the same watcher and unsaved log setting. Restore the bus policy, stop
the watcher, restore the original log setting and request a scan. The trial
reads the accepted completion message from the real GNOME Shell notification
list and checks that the delivery guidance clears. After a cold restart it
checks the same mapping and a new access warning in GNOME Shell. Run
`--failure-notification delivery-control` with `49c8737` for the previous
editor's Overview after the same D-Bus refusal.

Run `python3 -B notification_replies.py DESKTOP --output REPLY_RESULTS`
to check the running editor against a private notification service that
returns ID zero, withholds a timely reply, sends that reply late and then
accepts a new notification. Add `--previous` for the `49c8737` control.

Run `python3 -B notification_profiles.py DESKTOP --output PROFILE_RESULTS`
to check which of two hidden editors opens when both have posted a warning.
The private notification service then restarts and issues the same number
to a third editor. Only the editor that received the new notification opens.

### A named album is missing on GNOME

Run the packaged editor with a private GNOME Shell and the [synthetic Immich peer](missing_named_album.py).
These two trials each start with an empty folder configured for the absent album `Camera`.

```sh
python3 -B tools/rust-qa/prototype/gnome_desktop.py --exe "$desktop" --output "$results/album-appears" --missing-named-album external
python3 -B tools/rust-qa/prototype/gnome_desktop.py --exe "$desktop" --output "$results/album-created" --missing-named-album upload
```

In the first trial, the English Overview explains the missing album. Publishing the album
from the peer delivers a photo and clears the error in the running watcher. Removing the
album from the listing preserves that photo through a cold start. Returning the same album
restores monitoring with the original file and SQLite row. In the second trial, the German
Overview shows how to recover and the next local photo creates the album. Check its
membership and the file identity again after restarting. Both trials capture the native
worker's first scan, the visible messages, the server requests and the reopened state.
Use `--missing-named-album previous` with the extracted `289cac0` pair to observe the
earlier successful empty scan and its Overview.

Run `missing_album_immich.py "$worker" --output "$report"` to exercise a
missing album alongside an independent upload inbox and an inbox configured
for local cleanup on the isolated Immich 3.4.2 server. Check the original
reason in the scan report, the requested album's creation by the first
mirror upload, both recorded asset IDs and the next scan.

Run `gnome_desktop.py --exe /path/to/immich-folder-watch --output /private/new-directory --check-logs`
to check **Open logs** on GNOME Wayland. The editor uploads one synthetic
photo to a local peer and quits. A second editor opens the prior worker's
exact timestamped entry while a new watcher and an unsaved URL edit are
active. With the session log still open, another photo uploads. Match its
full path and committed asset ID in the daily file and in that same AT-SPI
frame. The viewer should display the exact saved line once below **Worker
activity**, keep the older line and preserve the draft. The observer records
the row's position near the bottom of the visible log. Closing the viewer
must stop its read-only worker. Reopening it must start a new reader and show
the same line once. Restart the editor and check both saved lines in the
viewer again. Hide the editor with Alt+F4 and restore it with a second
ordinary launch. The watcher must survive and the reader must restart.
Quit with the log open and check that its reader exits and the transfer
history and saved settings are intact. The control at `2261254` uses
`--check-logs snapshot-control` to check that the new line appears only
after reopening the viewer. A fourth launch uses a saved relative directory
for file logging. The [observer](gnome_logs.py) reads its URI from GNOME
Files, checks that the editor has no live log reader and compares the
transfer history and both upload bodies across restart.

Run `python3 -B tools/rust-qa/prototype/live_log.py WORKER` on Linux x64
with the extracted worker. Its local peer holds the second upload while
the observer checks the first committed file in the open stream. The
separate reader test checks complete lines over a UTC day boundary, a
partial UTF-8 write, a temporarily replaced directory and shutdown by
input or EOF. A refused filename containing a synthetic API key exercises
live progress, file errors and saved activity. Use `--old-control` on
`2261254` for the earlier unmasked CLI reports.

In an isolated session without a system log, append
`--expect-system-log-unavailable`. Both upload lines must include the exact
profile fallback. Run the ordinary journal trial separately.

To check the permission report in the GNOME editor, run
`gnome_desktop.py --exe /path/to/immich-folder-watch --output /private/new-directory --check-permission-draft`.
The private HTTP peer can hold the last permission request while the user
edits the connection. The test checks the displayed result after both a
delayed success and a delayed failure, changes to folder requirements and
an unrelated folder edit. The corresponding Windows
[live settings test](windows_live_apply.py) holds the original watcher and
changes the key while the desktop is waiting for its permission result.
Run [settings_races.py](settings_races.py) with the matching worker executable
to verify that a saved connection check and a one-off scan with a checkpoint
both refuse a stale revision. The peer must receive zero TCP connections and
the private profile must keep the same files, contents and backup directories.

Use the [final uploadNew inventory trial](upload_new_final_inventory.py) to
exercise an arrival after the last regular scan. A 120-second batch keeps the
17th source idle up to Stop or end of input. On a Linux host with an
exhausted inotify quota, run `native_watch_container.py WORKER --final-inventory`
under a separate UID. The fixture checks the exact
upload after restart, then checks another restart for duplicates. On Linux it
also detaches one source before Stop and checks a healthy source in the same
profile. Run `gnome_desktop.py` with `--check-final-inventory` to repeat
Stop and Start from the packaged editor. Check the original worker's
inotify registrations, the peer's upload bytes and the saved mapping
through both restarts. If the desktop account also lacks watches, run
the [whole GNOME session with its own inotify quota](gnome-inventory-uid.md).
For the two timing trials on the local Windows x64 VM, include
`--watch-timing` when making the offline DVD with `windows_media.py`.

Run the [large-folder rename test](large_folder_moves.py) with the extracted
worker and `--guards`. The loopback server serves 257 originals. Inspect
the original row ID after rename, the requests from the ordinary worker,
and its response to a same-length incorrect original and a separate local
copy. On Linux the fixture also checks the worker's open photos. Use
`windows_media.py --large-folder-moves` for the same trial on the local NTFS
guest. To test folder-mode settings and one release check per primary
desktop start, run the [GNOME desktop trial](gnome_desktop.py) with
`--check-startup-settings`. It observes the release hostname at a refusing
local proxy.

Run `large_folder_deletion.py /path/to/immich-folder-watch-worker` for the
257th photo in a live, paginated sync album. Also exercise the separate
`--move-unlink-guard`, `--replacement-guard` and `--restored-content-guard`
cases. Check the exact soft-trash request, the surviving rows and originals,
and the next scan. For the native desktops use `gnome_desktop.py --large-deletion trash`
or include `windows_media.py --large-folder-deletion trash` in the offline
VM procedure. If the GNOME account runs out of inotify watches, use
the [isolated deletion trial](gnome-inventory-uid.md#remove-the-257th-photo).
For the [worker trial against Immich](large_folder_immich.py), see
[the separate UID comparison](gnome-inventory-uid.md#verify-the-originals-against-immich).
The Windows test records the held file's accessible-link
count and normalized name on its volume. The ordinary watcher checks both
the first and the 257th photo with `--windows-cancel-disposition-guard`.
Verify that marking the moved file for deletion, waiting across three
inventories, and cancelling that disposition preserves the remote asset
and the original bytes. For a replacement during a transfer, run
`overlap_delete.py WORKER --case reoccupied-during-pull`. The two-source
fixture restores the original filename during a delayed download, waits
until the watcher sees it, then moves the replacement outside.

On Windows run the move-then-unlink case both immediately after the
257th download and with `--settle-before-move`. At first completion the
native process-ID query must already identify the watcher on the downloaded
file. In the workspace test archive run
`published_download_replaced_before_observation_cannot_rebind_on_retry`
to verify that a byte-identical replacement cannot take over a refused
handoff on the next scan. Put the guest's tested Python installation
first on the test process's `PATH` so the fixture can invoke `python` to
initialize a disposable SQLite database.

When correcting a guide after compilation, pass `--guide-revision` to
`package.py` with a full descendant commit holding unchanged Rust sources.
The guide identifies both revisions. The compiler receipts, executables,
license and third-party notices remain bound to the binary revision.

Current builds use Cargo's per-executable compiler receipts to select the original
notices and generate `third-party-notices.zip/portable.spdx.json`. Its manifest
links each program to its SHA-256, native imports and compiler inputs. The
desktop also identifies the five embedded fonts. For offline packaging retain
the [reviewed source inventory and notice inputs](../../../docs/rust/rw02-combined-notices.md),
the original Cargo archive cache and the verified GUI/HTTP source trees.
Older revisions reproduce their original notice archive. For a build from
the transition that already records `compilerUnits`, pass `--portable-inventory`
and a fresh output directory to package those same binaries with their inventory.
Record the packaging tools' Git revision alongside the binary revision so that
the same generation of the inventory can be reproduced later. For a local
Flatpak built from this archive, use the same packaging checkout and supply
`flatpak/build.py --notices PATH` if the original notice input is stored elsewhere.

To reproduce a Windows ZIP, retain both compiler archives, the notices ZIP
and the full guide revision used for the first build. Run the same command
in a second, empty output directory with the same Python and DEFLATE library.

```sh
python3 tools/rust-qa/prototype/package.py windows-x64 \
  --desktop "$desktop_compiler_zip" --worker "$worker_compiler_zip" \
  --notices "$notices_zip" --guide-revision "$guide_revision" --output "$output_directory"
```

Compare the SHA-256 of both ZIPs. The packager fixes member order, paths,
timestamps and permissions so local staging times, timezone and umask can vary.
When the binary revision contains the Windows portable starter, the worker
compiler archive must include `Start-Immich-Folder-Watch.exe` and
`launcher-compiler.json`. The packager verifies the launcher's image hash,
source hash and revision before adding it. Older compiler archives can
still reproduce their original two-program ZIP using the matching guide.

For [resumed uploads](../../../docs/rust/recovery-9694c2ee.md#two-data-integrity-regressions)
check a live same-size replacement with restored modification time at
inventory, on another stop and while another transfer is active. Keep
the offline replacement control separate.

On Linux run `python3 -IB tools/rust-qa/prototype/upload_new_held_reply.py PACKAGE/immich-folder-watch-worker`
with the extracted worker and its adjacent `REVISION.txt` in a private
loopback session. The peer holds the first successful upload response
while the observer edits or replaces the file, preserves its size and
modification time and requests Stop. Require no stale mapping at exit,
the new bytes and their matching asset ID on the first scan after
restart and no further upload on the second scan.

Run `python3 -IB tools/rust-qa/prototype/upload_new_held_edits.py PACKAGE/immich-folder-watch-worker`
on Linux. The six cases include an earlier upload with the same size
and timestamp as a later edit. Check the edit before transfer, after
a refusal and during a held reply. Kill only the fixture's worker while
the second response is outstanding. Check the exact bytes, transfer IDs
and request counts after restart with an edited, committed or remapped
first file. The second scan must send no additional bytes.

Run `python3 -IB tools/rust-qa/prototype/upload_new_mapping_edits.py PACKAGE/immich-folder-watch-worker`
under periodic and native Linux observation. In `locked` and
`locked-stop` check both the HTTP refusal and the SQLite busy error.
Release the writer lock before Stop in the first case and after exit
in the second. The first scan must upload the edit before the refused
file. In `album` insert a source with album A before the saved source.
Check that the first scan assigns only the new ID. In all three
cases compare the local bytes and the saved IDs after a second start.
For `rejected-live`, exhaust the first attempt and hold SQLite
exclusively during the next edit. Require the original watcher to
upload the edit once after the lock is released. Neither restart
should send the file again.

Run `python3 -IB tools/rust-qa/prototype/upload_new_incomplete_owner.py PACKAGE/immich-folder-watch-worker`
under both watch modes and on local NTFS. The [incomplete inventory trial](upload_new_incomplete_owner.py)
uses a recursive source and an overlapping nonrecursive album in both
orders. The first scan must report the depth error, upload one independent
photo and retain the original mapping without assigning it. The next
scan must upload the edit. The last scan sends no bytes. Check that the
album received only the edited asset.

To check pending `uploadNew` work, run the [normal stop and restart trial](upload_new_stop.py)
with the extracted worker path. It observes four new files in a running watch,
requests Stop after the first attempted transfer and counts the original bytes
at the peer through restart. The second scenario temporarily refuses uploads.
The third uses the same refusal, then replaces one file, rewrites another with
the same length and modification time, deletes a third and adds a file while
the watcher is stopped. Only the surviving queued original and a new arrival
after restart should reach the peer.
The last scenario finishes writing the four files during the running
watch. Their new bytes must remain eligible through Stop and restart.

Run `upload_new_stop.py CURRENT_WORKER --reorder-from PREVIOUS_WORKER` on
each x64 platform to upgrade a stopped queue. The previous worker observes
five photos in four folders while a loopback peer refuses every upload.
Before starting the current worker, the test saves three edits through its
normal editor protocol. It reverses the order of the extensions, excluded
filenames and excluded directories. It also changes one destination album
and changes another album twice before resuming the watch. Check the
accepted bytes, album assignments, saved asset IDs and local file identities
through two further starts. The original `9bada23` package used as both
arguments with `--expect-reorder-loss` reproduces the lost upload and
the revived queue entry for the restored album.

Run `upload_new_stop.py CURRENT_WORKER --legacy-scope-from PREVIOUS_WORKER`
with the packaged `9bada23` worker to check a queue left behind by its editor.
First change to a second account using the previous version, upload a new
photo there, then return to the first account using the current editor.
Repeat with the original account-free YAML restored while stopped. Finally
leave the original folder and return with the extensions reversed in the
old editor, then restore their original order with the current editor.
In each case check which bytes reach the peer, their saved account and asset
IDs, the identity of the earlier queued file and two quiet restarts. Pass
`--expect-stale-return` with `9bf70e5` as the current worker to reproduce
the outdated upload.

On GNOME, run `gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY
--pending-filters recover` with the extracted desktop and worker installed
together. The [desktop trial](gnome_pending_filters.py) stops monitoring after
the peer refuses the PNG, reverses the extensions in the open folder editor
and uses **Save and apply**. Compare the original bytes and saved asset IDs
after restarting monitoring and after relaunching the desktop. Use
`--pending-filters old-control` with the previous package at `9bada23`.

From the repository root, select a commit containing the Rust worker and
desktop and build both executables in Cargo release mode.

```sh
revision=$(git rev-parse HEAD)
out="artifacts/rust/prototype/$revision/linux-x64"
python3 -B tools/rust-qa/prototype/build_linux.py "$revision" --ubuntu --output "$out"
```

The builder extracts a fresh `git archive` of the requested commit. It uses
the native compiler from `artifacts/rust/toolchain` and checks the host and
compiler identity against that commit. The required local inputs are the
[ordinary GUI sources, reviewed registry and fonts](../gui/flatpak-accessibility/README.md),
the [reviewed workspace directory source](../storage/README.md) and the
[Linux x64 notice archive](../../../docs/rust/rw02-combined-notices.md).
Both Cargo invocations use the frozen locks. The compiler receipt identifies
the source archive, dependency inputs, release profile, executable hashes and
modes. The archive includes this receipt, the commit, the instructions from
that commit and a checksum list.

To move the build to another offline Linux x64 host, create a source kit
from the verified Ubuntu portable archive and its independently recorded digest.

```sh
python3 -B tools/rust-qa/prototype/offline/kit.py --revision "$revision" \
  --linux-package "$portable_archive" --sha256 "$archive_sha256" --output "$new_kit_tar"
```

To include the installed GNOME package in the same reconstruction, add
`--flatpak "$flatpak_bundle" "$flatpak_sha256"` with its independently
recorded digest. The rebuild from that kit produces both package formats.

Record the printed kit digest. The archive contains the selected Git commit,
original Cargo archives, text and font inputs, notices, the Rust toolchain and
the Ubuntu native build inputs. [Offline reconstruction and relinking](offline/README.md)
explains how to restore the checkout, produce the original package from an
empty build directory and link the GNOME editor with a modified dependency.

The `--ubuntu` build reconstructs the Ubuntu 24.04.5 x64 native compiler
userspace from the local base image and its 108 original compiler packages
under `artifacts/rust/gui-noble-native`. It checks their SHA-256 values
and compiles offline with Bubblewrap. The host compiler option also works
by omitting `--ubuntu`. Each variant keeps separate desktop and worker
compiler caches because their reviewed source directories differ. Read
the archive's README for each executable's GLIBC imports and linked libraries.

To verify the archive and exercise the shipped pair on a private GNOME
Wayland session, use a new directory.

```sh
trial=$(mktemp -d)
tar -xzf "$out/immich-folder-watch-linux-x64.tar.gz" -C "$trial"
bin="$trial/immich-folder-watch-linux-x64"
(cd "$bin" && sha256sum -c SHA256SUMS)
python3 -B tools/rust-qa/prototype/gnome_desktop.py \
  --exe "$bin/immich-folder-watch" --output "$out/gnome" --check-autostart --check-chooser
```

The native harness uses GNOME Shell, PipeWire, WirePlumber, GStreamer, the
Mutter RemoteDesktop and ScreenCast interfaces, Python GObject bindings
with AT-SPI, and Pillow. It starts disposable services, profiles and local
HTTP peers. The JSON report records the hashes of the two tested executables.
The native chooser trial uses the GNOME FileChooser portal backend. It
selects a directory with spaces, checks the returned edit and saves it.
During bidirectional sync the peer holds one download and one upload open.
The Overview shows each filename and its progress count while that transfer is active.
The scan completion notification is correlated to the running editor's
process ID on the private session bus.

### Open a Windows log setting on GNOME

Run the following command with the editor from the extracted Linux archive.
The [observer](gnome_log_target.py) starts GNOME with an isolated systemd
journal. It checks the original configuration before Save, the selected
Journal option, the transfer from the running worker in the native journal,
the original YAML backup and the same activity in the reopened editor.

```sh
python3 -B tools/rust-qa/prototype/gnome_desktop.py --exe "$editor" \
  --check-logs native-target --output "$results"
```

Use `--check-logs native-target-control` with `1e88621d` for the older
worker. Its private activity records the upload and reports that the system
log was unavailable. The private journal receives the independent control
message and no transfer from that worker.

### Moving a portable update with login startup enabled

Run the [GNOME update trial](gnome_portable_update.py) with the old and
new Linux archives in that order. Each run needs a fresh output directory.

```sh
python3 -B tools/rust-qa/prototype/gnome_portable_update.py \
  "$previous_archive" "$updated_archive" --output "$new_directory" --old-running
```

Before disabling login startup, wait for the old editor to show the checked,
enabled control with its click action available again. The desktop entry can
appear before the editor confirms the change. Click once and require the
unchecked control in the same process and the removal of the entry.
Opening the new copy must keep startup
disabled and preserve the original watcher. The trial then enables startup
again to check the folder change and the next background launch.

Use `--separate --remove-old --config-link` for an explicit profile, a linked
XDG configuration directory and an old executable that is already gone.

Use `--old-running --session-manager --compressed-inventory` with the
`589014bd` and `170eb55a` archives to test a named album across the update.
While the editors are closed, the fixture publishes a new original. The new
session must receive that asset ID in the compressed search response, download
the original once and upload the new local photo into the same album.
For the same package pair, use `--remove-old --imported-from DONOR --session-manager`
in a fresh run to check the registered profile, and `--literal-paths --remove-old --config-link`
to check an explicit profile through GIO and the systemd user unit.

For a registered .NET profile with the previous watcher still running, use
`--old-running --session-manager --literal-program --imported-from DONOR --check-launch-aliases`.
Check that a background launch and a different profile preserve the old
entry. Opening the update in the foreground must change the program path
and preserve every other argument, including the import token. Compare
the reopened rows and clock before the first upload in the new session.

Add `--session-manager` to observe GNOME Session itself starting the updated
editor on a private Wayland display. The installed `gnome-session-service`
reads the login entry and receives `gnome-session-ctl --signal-init`, the
command in GNOME's initialization service. The observer matches its D-Bus
launch signal to the editor PID, worker, saved database and upload while
hidden. Fedora GNOME 51 uses this application phase for XDG autostart. This
trial covers session initialization after authentication. GDM and PAM are
outside the private session.

For the `6db0f777` to `589014bd` update, use
`linux-x64/immich-folder-watch-linux-x64.tar.gz` under
`artifacts/rust/prototype/6db0f77` and `artifacts/rust/prototype/589014b`.
Run `--old-running --session-manager` for the disabled and enabled startup
settings. Run `--remove-old --imported-from DONOR --session-manager` in a
fresh directory for a registered .NET profile. Compare its four mappings
before the new login upload and its fifth mapping afterwards.

For `--imported-from DONOR`, use
`artifacts/rust/prototype/cbf4e11/gnome-guided-second-import/run/resumed-profile`
from the signed Flatpak trial. This directory contains the later
.NET transfer history. Check the original import token in the login command.
Compare the command GNOME reads from the login entry,
the running editor and worker paths, the saved profile and the next upload.
Use `--special-paths --remove-old --config-link` for
an updated directory and explicit profile containing spaces, an umlaut,
double quotes, a percent sign and an equals sign. This run starts the
desktop entry with GDesktopAppInfo and then starts the generated service
through the user systemd manager. The temporary service uses the private
GNOME environment. Check the original database and a new hidden upload
at each launch. To reproduce the earlier refusal at `d97ff1e`, add
`--check-refused-path` when testing that archive.
Use `--literal-paths --remove-old --config-link` to repeat the update with
a literal backslash, dollar sign and backtick in both the new program path
and the existing profile path. Use an earlier archive that could register
this profile. Verify the running editor and worker after each background
launch and compare the database identity, original asset IDs and upload count.
Use `--literal-program --imported-from DONOR` to check the same program
path with a registered .NET import. Compare the selection token in the
running editor's arguments with the token issued before the update.
Add `--remove-old --english-import` to use a disposable donor copy with
the .NET language preference `EN`. After removing the old program directory,
the new GNOME session uses a German locale. Check the English version label
against the revision in the new archive, the unchanged database identity
and the first background upload. The original signed test donor retains
its configuration and database hashes.

To check the local version when GitHub is unreachable, run
`gnome_profile_language.py ARCHIVE --output NEW_DIRECTORY`. The trial
refuses the release lookup on loopback, reads the version displayed by
the running editor and checks the selected language in Settings. It also
switches languages in the open window and discards that change on exit.

Add `--check-launch-aliases` to an explicit-profile trial to start the
updated package with `--BaCkGrOuNd` and `--AUTOSTART`. The test checks
that each launch runs the watcher with its window hidden, that opening
the same profile activates the existing editor, and that the saved file
identities and transfer history survive both launches.
For Windows use the [local Server 2025 trial](../windows-local/desktop-connection/README.md#updating-the-portable-directory-with-login-startup-enabled).

For the default scope of Add watched folder, use
`gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY --new-folder-scope root`.
The trial creates two files after `uploadNew` starts, observes which file
arrives at the peer and checks its SQLite mapping. It enables Include
subfolders in the editor and verifies new arrivals in the child before
and after a normal Quit and restart. Use `recursive-control` with the
older `df94325` desktop to observe its original default.
If the desktop account cannot register a single watch on an empty
test directory, repeat the [same observer with a separate inotify quota](gnome-folder-scope-uid.md).

On the local Windows x64 VM, add
`--desktop-only --direct-proxy --folder-default fixed` to the
`windows_media.py` invocation with the packaged GUI and worker. Use
`--folder-default old` for the preceding editor. The guest observes the
checkbox with Windows UI Automation and verifies each upload against the
NTFS files and their SQLite mappings.

The worker flow also exercises the upload inbox on native Windows and Linux.
It replaces a previously uploaded synthetic file with another of the same size
and modification time before reopening in `uploadNew` mode. The peer reads
the replacement bytes before the worker removes that file. An unrelated
pre-existing photo stays in the inbox. In a separate upload folder the peer
returns an incomplete acknowledgment, unavailable or different original
bytes and an inaccessible, mismatched or trashed asset. The observer
checks that each unsuccessful scan preserves the same local file and that
the worker removes it after the server supplies the matching active original.

On the disposable Windows x64 standard-user desktop, the live settings test
opens a configured profile normally and observes each child worker through
its executable, parent PID, native arguments and held process handle. The
private HTTP peer checks which file contents arrive after rejected and
accepted edits. A second normal desktop launch uploads another file from
the newly saved source and stops its watcher through the visible control.
Run it with the matching compiler executables and the
prototype test scripts from the same revision.

```powershell
python -IB tools/rust-qa/prototype/windows_live_apply.py .\immich-folder-watch.exe .\immich-folder-watch-worker.exe
```

For read-only test media, add `--live-apply` to the ordinary desktop and
worker invocation of [windows_media.py](windows_media.py). The guest writes
the three watcher PIDs, reopened source count and payload hashes to
`liveApply` in its serial result. Use `--download-order` on the same media
to exercise both download orders and overlapping sources.

### Remote timestamps without an offset

[remote_timestamps.py](remote_timestamps.py) downloads seven originals in
one-file batches, then opens the same profile again. It checks Berlin
winter and summer dates, both clock changes, explicit UTC and signed
offsets, byte hashes, file identities and SQLite mappings. On Windows the
summer original has distinct creation and last-write times. Run the Linux
worker and the shipping reader with the qualified SDK and signed Flatpak
assembly directory:

```sh
python3 -B tools/rust-qa/prototype/remote_timestamps.py "$worker" \
  --sdk "$dotnet_sdk" --signed-package "$signed_assemblies" --output "$report"
python3 -B tools/rust-qa/prototype/gnome_desktop.py --exe "$desktop" \
  --remote-timestamps --output "$gnome_results"
```

The GNOME trial waits for the seven committed rows, quits the desktop,
reopens the same folder and checks the new watcher's completed scan.
For the previous worker at `8d415dc`, add `--old` to the worker trial to
observe the four local dates sorting last. To exercise an upgrade, supply
`--upgrade-from "$previous_worker"` to the corrected worker trial with the
signed assemblies. It downloads all seven photos with the previous worker,
then opens the same profile twice with the corrected one. The observer
compares the repaired file times with .NET and checks the physical file and
SQLite identities, transfer history and original requests across both scans.
On the [local Windows guest](shipping-handover/windows/README.md#remote-file-dates-on-ntfs),
use the original MSI reader and compare both native file times.

For builds whose desktop starts its watcher with `--connection-status`,
include `--live-apply --connection-tools`. The Windows observer checks both
an invalid and a valid edited key while holding the original watcher process
and comparing the saved configuration digest. It expands the last permission
result and verifies that Explorer opens the selected private log directory.
Add `--native-worker` to the DVD to exercise the native file watcher, online
and offline status changes, removal of an asset from a single album and
operation progress across three batches.

## Optional and required Immich permissions on GNOME

For a disconnected watched folder, run `gnome_desktop.py --exe DESKTOP
--check-permission-draft offline-folder --output NEW_DIRECTORY`. The
ordinary editor checks its saved connection while the folder is absent,
shows a changed permission result, then uploads one photo after the
folder returns. Use `offline-folder-control` with `b6435a0` to see the
older folder error before a request reaches Immich. The [worker
comparison](offline_connection_check.py) also checks a revoked key, an
outdated settings revision, refused Apply and Scan, and the original
watcher. Use `--previous-worker OLD_WORKER` for the older comparison.

Start the packaged desktop in the private GNOME session with an isolated
HTTP peer that refuses `album.update`. Use a new directory for each run.

```sh
python3 -B tools/rust-qa/prototype/gnome_desktop.py \
  --exe "$bin/immich-folder-watch" --output "$out/gnome-permission-explained" \
  --check-permission-draft explained
```

The [observer](gnome_permission_scope.py) checks the cause and the effect on
**Save and apply** in English and German. It uploads a photo without an
album, then changes to a bidirectional album where the same missing right
blocks the edit. The original watcher, saved settings and history must
survive refusal and restart. The earlier `c0ad020` package uses
`--check-permission-draft unexplained-control`. Omit the argument value
to exercise delayed results while connection settings are being edited.
[Windows x64 procedure](shipping-handover/windows/README.md#optional-and-required-album-permissions-on-windows).

Repeat with `--check-permission-draft cleanup-read` and
`--check-permission-draft cleanup-download`, using a fresh output directory
each time. The editor first accepts an upload folder despite one denied
permission. Switch on **Permanently delete local files after verified upload**.
The same denial must now block Apply. Check that the previous watcher,
saved YAML, local original and single upload mapping survive. A delayed
denial for the earlier draft must disappear when local deletion is disabled.

Run the [worker comparison](cleanup_permissions.py) against a disposable
Immich server. The first command checks an offline save. The second lets the
older Rust worker at `170eb55a` apply the same settings in a new profile.

```sh
python3 -B tools/rust-qa/prototype/cleanup_permissions.py "$worker"
python3 -B tools/rust-qa/prototype/cleanup_permissions.py "$worker" --previous "$old_worker"
```

In both modes, check each missing permission separately. After correcting
the key, verify the existing server ID for an upload-all retry and add a new
photo after the upload-new watcher finishes its initial scan. Compare the
originals and active asset IDs after restarting the worker. The key for
this recovery has only `asset.upload`, `asset.read` and `asset.download`.

Run the [ordinary worker trial](permission_diagnostics.py) to compare saved
and edited checks, both final Apply results, an inconclusive endpoint and
HTTP failures. The [signed .NET comparison](permission_oracle.py) accepts
the retained HTTP observations from the 3.0.4 permission checker.

```sh
python3 -B tools/rust-qa/prototype/permission_diagnostics.py "$bin/immich-folder-watch-worker"
python3 -B tools/rust-qa/prototype/permission_oracle.py "$bin/immich-folder-watch-worker" \
  artifacts/rust/rw03-permission-requests/signed-01/observations.jsonl
```

## Edits during remote trash

Run on a private x64 NTFS volume or on Linux x64 with a file generation
supported by the worker (ext4, Btrfs or tmpfs). Leave over 1 GiB free
for the download reserve. Supply the extracted worker.

```sh
python3 -B tools/rust-qa/prototype/trash_edit.py "$worker"
```

For the separate Linux x64 refusal test use an isolated writable
OverlayFS directory with the same free space. Verify the filesystem
first. Do not select this mode after a failure on a supported volume.

```sh
test "$(stat -fc %T "$scratch")" = overlayfs
TMPDIR="$scratch" python3 -B tools/rust-qa/prototype/trash_edit.py "$worker" --expect-rollback-refusal
```

OverlayFS supplies no reviewed persistent generation to this worker.
Expect the restored mapping to stay active, the edited recovery file
to keep its identity, the restored remote original to stay intact and
two scans to report the missing local name without any transfer.

The loopback peer removes a photo from the inventory and reports it in
trash. A same-size edit with the old timestamp must stay visible. After
restoring the original bytes, write through the editor handle after the
worker exits. The recovery file must retain that identity and edit. The
test then puts the synchronized row back to simulate rollback and restores
the asset on the server. Check the completed tombstone with no extra uploads
or trash requests for a named album, library root and album subfolder.
This tests the state after rollback. Use the separate guest interruption
trials for power loss.

## Show the saved API key on GNOME

Run the [ordinary desktop observer](gnome_key_display.py) with the extracted
Linux x64 package and a fresh output directory for each trial.

```sh
python3 -B tools/rust-qa/prototype/gnome_desktop.py \
  --exe "$bin/immich-folder-watch" --output "$out/gnome-key-display" --key-display saved
```

For the import trial, add `--key-display-import` and the path to the
`run/resumed-profile` directory from the signed `cbf4e11` Flatpak
[repeat-import trial](shipping-handover/README.md#import-an-updated-net-profile-on-gnome).
The observer verifies the donor fingerprint before it imports the YAML and
SQLite history. It starts the registered Rust desktop normally. Compare
the saved value after reopening, the unsaved replacement, and the explicit
reload after an external edit. Each run uses a private GNOME session.
The earlier `8ebadc8` control uses `--key-display replacement-control`.

## Manual scan with externally saved settings

Use the [private GNOME desktop](gnome_desktop.py) with the packaged editor.

```sh
python3 -B tools/rust-qa/prototype/gnome_desktop.py \
  --exe "$bin/immich-folder-watch" --output "$out/gnome-scan-revision" --scan-revision reload
```

The [observer](gnome_scan_revision.py) stops monitoring in the editor and
saves a second folder and server through another ordinary worker. It checks
the first click against both servers' connection counters, the SQLite
mappings, transfer clocks and saved backups. After **Reload saved profile**
the editor must be idle and show the second folder and server. Only a further
**Scan once** should send that folder's new photo. Quit and reopen the editor
and compare both accounts' history and the number of transfers. For the
previous `21ace17` package use `--scan-revision stale-control`.

Use `--scan-revision folder-reorder` to select the second of two upload
folders, pause monitoring and reverse the saved sources with an external
worker. After the stale scan and explicit reload, edit the selected
folder's album. The test uploads a different photo from each folder and
checks the received bytes, album memberships and SQLite source keys.
A cold start reopens both saved folders and preserves both mappings
without another upload. Use `--scan-revision folder-reorder-control`
with `2ed9f69` to observe which folder the previous editor modified.
The [Windows trial](shipping-handover/windows/README.md#manual-scan-after-an-external-folder-change)
uses the local VM and an isolated Immich server.

## Remove a synchronized folder on GNOME

Run the [ordinary GNOME editor](gnome_desktop.py) against the private album peer.

```sh
python3 -B tools/rust-qa/prototype/gnome_desktop.py \
  --exe "$bin/immich-folder-watch" --output "$out/gnome-folder-removal" --folder-removal
```

The [removal trial](gnome_folder_removal.py) uploads one original each from
A and B to their separate albums. It selects B, cancels the confirmation,
then confirms removal and uses **Save and apply** while monitoring is active.
The trial checks the account clock, the original local files, their SQLite
mappings and both album memberships. It adds a photo to each folder before
and after a cold restart. Only the two new photos from A should upload.

Use `--folder-removal undo` to edit A's album with the keyboard, remove A
and edit B's album in the same unsaved draft. Repeated Ctrl+Z in B should
restore its own album. The editor saves that choice and uploads a new
original from B. Use `--folder-removal undo-control` with `3aa402b` to
observe B's photo assigned to the album text typed into the removed A.

The [local validation trial](gnome_folder_rejection.py) uses
`--folder-removal rejection` to remove the last watched folder in a draft.
It checks the validation message, requests to the peer, original watcher,
saved YAML, SQLite mapping and account clock. It then supplies a folder
and refuses upload permission with HTTP 403. Only this second action should
send an access notification. `--folder-removal rejection-control` records
the initial notification and the suppressed HTTP 403 warning on `3aa402b`.

Use the [removed mirror test](removed_folder_immich.py) to compare the
remaining inbox and the retired mirror against an isolated Immich server.
Run `python3 -B tools/rust-qa/prototype/removed_folder_immich.py WORKER --output NEW_RESULT.json`
with the extracted Linux worker. It publishes a new remote photo and places
a different photo in the local mirror while that source is absent. After
re-adding the same source, verify the one upload and one download, both
original file identities and all five Immich IDs and album memberships.

## GNOME first launch with Immich 3.4.2

The hosted [image preparation](pull_immich.py) retries the same pinned
image after 15, 45 and 90 seconds only for registry rate limits. The
server and PostgreSQL images get one further attempt after 180 seconds. A failed
download stops preparation before the desktop test. A completed
download provides no evidence of an application launch.

To configure the packaged application through GNOME and upload a synthetic PNG to the official server image, use the same extracted executable and a new output directory.

```sh
python3 -B tools/rust-qa/prototype/gnome_desktop.py \
  --exe "$bin/immich-folder-watch" --output "$out/gnome-real-server" --real-server
```

This case uses the [local server fixture](immich_server.py), a new account on its internal Docker network and a private GNOME desktop. It selects the source in the native folder dialog, applies the connection from the editor and checks the original bytes through the Immich API. After two normal Quit operations and a restart it verifies the saved settings, the successful transfer clock and the sole server asset ID. The fixture removes the containers and volumes when it finishes.

### Reach an IPv6 link-local server on a named Linux interface

Extract the Linux x64 package under test and the older `1869f8e1` package
into separate program directories. Use the .NET 10.0.401 SDK and the
unmodified Linux x64 payload of the signed 3.0.4 Flatpak. Set `out` to an
existing directory with two unused report names. The host needs Python,
util-linux, iproute2 and OpenSSL, with unprivileged user and network
namespaces available.

```sh
python3 -B tools/rust-qa/prototype/ipv6_link_local.py \
  "$bin/immich-folder-watch-worker" "$previous_bin/immich-folder-watch-worker" \
  "$dotnet_sdk" "$signed_flatpak_payload" "$out/ipv6-http.json"
python3 -B tools/rust-qa/prototype/ipv6_link_local.py \
  "$bin/immich-folder-watch-worker" "$previous_bin/immich-folder-watch-worker" \
  "$dotnet_sdk" "$signed_flatpak_payload" "$out/ipv6-https.json" --https
```

The fixture serves independent private API peers at `[fe80::a]:28473` on
two virtual links. It saves one profile per interface, with URLs such as
`https://[fe80::a%ifwlan1]:28473/api`. The HTTP trial enables the insecure
HTTP setting. The HTTPS trial keeps it off, checks refusal with an unrelated
CA and then supplies the CA that signed the certificate for `fe80::a`.
The signed desktop connection action and the new worker must send the same
twelve requests, with the IPv6 address and port in the Host header. Each
peer must receive its own photo once and the other link must remain idle.
A new worker process must reopen the saved mapping and report one unchanged
file. The report also records the old worker's refusal, the configured
proxy's connection count and the explicit bypass for `[fe80::a]`.

Add `--numeric` to each command and use the archived `3b70decd` worker
as the previous version to test numeric scope indices. The trial reopens
both zero-padded and ordinary indices, exchanges the interface names and
compares the two peers with the signed .NET connection action. Unknown
indices, an untrusted HTTPS issuer and a route through a proxy must leave
both peers without an authenticated request.
For a running watcher, use `--live-rename` in place of `--numeric`. The trial closes
the first peer connection, restores the interface names and adds a photo
while the same worker is running. Check which peer accepts the new upload
and whether a fresh worker reopens its mapping without sending it again.

The packaged `2c104c74` comparison against the archived `1869f8e1` worker
passed for both protocols. Under `artifacts/rust/prototype/2c104c7/checks/ipv6-link-local/`,
`verified.json` binds both reports to the archive and signed reference.
Its SHA-256 is `b465da888fcb897ad93c0576d40a8080c25312186ddc3a1110a7430677935356`.

### First upload over HTTPS with system trust

Use the extracted package and a fresh output directory for the
[GNOME first launch](gnome_https.py). The editor and worker use the system
verifier. The test exposes a private copy of Fedora's normal CA bundle in
the editor's mount namespace. Close the editor with **Quit** and reopen the
same profile to check the original, album membership, file identity and
transfer time. Run the corresponding [Windows first launch](../windows-local/desktop-connection/README.md#first-upload-over-https-with-windows-trust)
on the local disposable VM. Its test issuer is scoped to the guest account.

```sh
python3 -B tools/rust-qa/prototype/gnome_desktop.py \
  --exe "$bin/immich-folder-watch" --https-first-upload --output "$out/gnome-https-first"
```

In both cases the independent test server must see no HTTP request from the
refused first connection. After the test issuer is trusted, repeat **Save and
apply** in the open window with the HTTP exception off. Verify one upload
against the isolated Immich server and zero repeat transfers after restart.

The [Linux worker comparison](https_upload_reference.py) uses the .NET
assemblies from the signed x64 Flatpak and the packaged Rust worker. Two
leaf certificates signed by the same test issuer name different IP addresses.
The fixture checks the TLS connection, uploaded bytes and saved SQLite row
for the selected address. It uses a loopback-only network and a private
system trust store for the duration of this command.

```sh
python3 -B tools/rust-qa/prototype/https_upload_reference.py \
  "$bin/immich-folder-watch-worker" "$dotnet_sdk" "$signed_flatpak_payload" \
  --output "$out/https-upload-reference.json"
```

#### Transfer a video over HTTPS

Generate one synthetic six-second MP4 and keep the file and its receipt
together. The [generator](video_sample.py) decodes all 150 frames before
recording the size and SHA-256. Use the same file on each native desktop.

```sh
python3 -B tools/rust-qa/prototype/video_sample.py "$out/video-media"
python3 -B tools/rust-qa/prototype/gnome_desktop.py --exe "$bin/immich-folder-watch" \
  --https-video-clip "$out/video-media/prototype-camera.mp4" --output "$out/gnome-https-video"
```

The private receiver pauses during the request so the open Overview can
show the active filename before Immich acknowledges the upload. Verify one
video in the selected album and read its complete original through the API
before and after relaunch. Check the original's size and digest against
`video.json` and the local identity, database row and transfer clock
against the first launch. To compare the signed .NET worker and the Rust
worker with this clip, add `--video "$out/video-media/prototype-camera.mp4"`
to the reference command above. Pass the same MP4 to the
[local Windows video trial](../windows-local/desktop-connection/README.md#upload-an-original-video-over-https).

### Pause and resume all three folder modes

Run the extracted desktop in a private GNOME session with an empty profile.

```sh
python3 -B tools/rust-qa/prototype/gnome_desktop.py \
  --exe "$bin/immich-folder-watch" --three-modes --output "$out/gnome-three-modes"
```

In the ordinary editor, configure one folder per mode and select a distinct
named album for each. The [GNOME observer](gnome_three_modes.py) stops
the watcher, adds one photo to each upload folder and publishes a second
original independently in the mirror album. On resume, expect one upload
and one download. Add a photo to the running **Upload new files** folder
and expect a third upload in total. Both photos that were already present
at the start of an **Upload new files** session stay on disk.

The [shared Immich checks](three_modes.py) read the entire private library,
the membership of each album and every original. Compare these with the
local mappings and file identities through a second launch. The two
desktops run the same seven PNGs in separate empty accounts. See the
[local Windows procedure](../windows-local/desktop-connection/README.md#three-folder-modes).

### Named bidirectional album on GNOME

Use `--named-mirror selection-change` to change the album of an existing
folder in the editor. The private server places a photo in both albums.
Check its file identity, transfer time and both memberships after **Save and
apply** and after restarting. The [worker comparison](album_selection_change.py)
also exercises a different asset with the same name and recovery after a
temporary inventory or database failure. Pass the extracted candidate
worker and `--donor` with the previous worker to create the original mapping.
Compare the same album switch on the
[local Windows desktop](../windows-local/desktop-connection/README.md#change-the-selected-album-of-a-windows-mirror).

Use the desktop and worker from one Linux x64 package. This case starts its
own Immich 3.4.2 instance on a private Docker network and a private GNOME
Wayland session. Supply a fresh evidence directory.

```sh
python3 -B tools/rust-qa/prototype/gnome_desktop.py \
  --exe "$bin/immich-folder-watch" --named-mirror linux-backslash \
  --output "$out/gnome-named-mirror"
```

An independent API client creates the album and uploads a synthetic PNG.
The user selects an empty folder in the native chooser, chooses bidirectional
sync and names that album. The fixture checks the scope text for both an
empty and a named album. On Linux, **Excluded folders** stays editable in
both sync modes and in a root-only upload source. Switching back to upload
mode preserves the recursion preference and the exclusion. Use
`checkbox-control` with `81f5b6b` to observe the former recursion control.
For the intermediate `f1e70ff` package, use the test at commit `2657960`
to reproduce the hidden field in a named mirror.

After applying the settings, the editor downloads the remote PNG and uploads
a new PNG placed in the mirror root. A third file in a nested directory stays
local. The root also contains a file whose Linux basename is
`private-folder\inside.png`. The `private-folder` exclusion keeps this original
out of the upload requests and SQLite mappings. A loopback observer forwards
the desktop's HTTP requests to Immich and records the original-file requests.
The independent client confirms
the uploaded and downloaded bytes through the server API. After Quit and
relaunch, check both local file identities, SQLite mapping rows, the account
clock and both asset IDs in the named album. The restarted watcher must
read the album again without downloading or posting an original.

The reopened editor accepts a second exclusion and preserves both. Clearing
the field and applying the change uploads the file containing the backslash.
Immich retains its exact name and album membership. With the watcher stopped,
an independent client adds `same-album-sibling.png` and
`remote-folder\independent.png` to that album. Starting the watcher must
create both files directly in the mirror root. Quit and reopen the editor,
then verify the five original bytes and asset IDs, five saved mappings,
unchanged local file identities and zero repeated transfers. The literal
backslash in each Linux name must survive as a single filename.

Run the same command with `--named-mirror linux-backslash-control` against
the archived `18f3d65` package. Both new photos stay on Immich while the
desktop reports `remote asset has an unsafe filename` after both starts.
Use `--named-mirror explained` with that archive to exercise the earlier
recovery trial. It removes the affected album membership, keeps the original
in the library, restores the local exclusion and downloads another regular PNG.

#### Album membership changes while GNOME is closed

Run the named mirror trial with `--named-mirror offline-removal`. Repeat
with `offline-upload-removal` to remove the locally uploaded photo. Use
`offline-removal-control` with the extracted `76d04ef` package to observe
the previous behavior. Both runs use a fresh GNOME session and isolated
Immich 3.4.2.

After the editor uploads one photo and downloads another, choose **Quit**.
While the watcher is stopped, add the selected photo to a second album
and remove it from the configured album through the Immich API. Reopen
the editor. Check the Overview result, the file identity in the recovery
directory, the surviving local photo and both server memberships. Reopen
the editor again and compare the SQLite rows, account clock and original
requests from both sessions.

The [packaged-worker comparison](cold_album_membership.py) uses two named
albums and an independent local copy. It also checks a replacement file,
a recreated album, an interrupted inventory, a restored membership and a
profile first written by the previous worker. For the Linux shipping
comparison, add `--sdk` and `--signed-package` pointing to the .NET SDK
directory and the verified Linux release assemblies.

```sh
python3 -IB tools/rust-qa/prototype/cold_album_membership.py "$worker" \
  --previous-worker "$previous_worker" --output "$out/cold-album-membership.json"
```

To check persistence across a native Linux unmount, run the following
in a desktop session with UDisks and the ext4 tools. The trial creates a
sparse image in `/tmp` and verifies its backing file and filesystem UUID
before use. It detaches the image, changes the album at the private peer,
then reattaches the image and compares the recovered inode and bytes.

```sh
python3 -IB tools/rust-qa/prototype/offline_membership_remount.py "$worker" \
  --output "$out/offline-membership-ext4-remount.json"
```

### Remount in a disposable Linux guest

When the host session cannot attach a loop device, run the same Python
trial on the native x64 KVM host. Use the extracted Linux worker with
its adjacent revision file. The [guest runner](offline_membership_guest.py)
uses the [Noble image verifier](../portal-noble/installed/vm.py), a
fresh overlay, 2 GiB of RAM by default and the shared guest slot.
For the smaller Linux guest used by the power-loss trials, pass
`--memory-mib 1536`. Check the selected allocation in `receipt.json`
under `memoryMiB`. The runner checks the
signed image and its qcow2 structure before boot. Leave the slot free
until the guest powers off. No external network or host mounts are used.

```sh
python3 -IB tools/rust-qa/prototype/offline_membership_guest.py "$worker" \
  --output "$out/offline-membership-ext4-guest"
```

The guest runs the unmodified trial as root with UDisks and a private
loopback peer. Check the two mount IDs, recovered inode, surviving
album, zero remote mutations, image removal and the separate result
volume unmount. The host checks a fresh trial ID and compares worker
bytes and revision. This covers native filesystem behavior. It does
not exercise desktop permission prompts or a regular user's access.

### Interrupt the move to recovery

The [process interruption trial](offline_membership_interruption.py) uses
GDB on Linux x64 to stop its own disposable worker just before creating the
recovery directory. Use `--previous` with `5ec834d` to reproduce a new
upload and album assignment after the SQLite mark. The default expectation
for a fixed worker is recovery of the original file with zero remote writes.

Use `--after-move` to stop the worker just after the recovery rename succeeds.
Read the visible SQLite row and both local file identities before restarting.
On Linux x64 add `--check-flush` to inject an I/O failure in each of the
three directory flushes on separate starts. This needs a C compiler and
the [test observer](shipping-handover/import_flush.c). Check that each
failure preserves the mapping and recovered file. Two further starts
must finish the same move without remote writes. Repeat with
`--upgrade-from` pointing to the extracted `182d21a4` worker.

Add `--change recovery-edit` to edit the relocated file while the worker is
stopped. For a pre-move interruption, use `--change replacement` or
`--change restored-membership` to check a different inode with matching
bytes and time or a second external change to the album. With
`--after-move --change return-after-move`, restore the album membership
while the worker is stopped. Check the subsequent download and the independently
edited recovery copy through a second restart. Use `--after-move
--change new-at-vacated-name` to add a different photo after expiry and
check its own asset ID, album and single upload.

`--upgrade-from` runs the interrupted scan with an older extracted worker
and reopens its actual profile using the selected package. For an older
mark with insufficient evidence, use `--expect-retained` to require a visible
file-specific failure and no remote mutation. Add `--without-membership-record`
to remove the old worker’s observed album membership from this trial profile.
`--wait-expiry` leaves the
worker stopped through the two-minute tombstone interval.

On GNOME, use `--named-mirror interrupted-removal-control` with `5ec834d`
and `--named-mirror interrupted-removal` with the corrected package. The
private Immich 3.4.2 server observes requests from the interrupted scan
and two ordinary editor launches. Compare the returned asset ID, album
memberships, recovery file, account clock and Overview on the two launches.

### A rollback journal left before SQLite writes the database

Run the same GNOME trial with `--named-mirror interrupted-journal`. After
the worker moves the downloaded file, the observer stops it at the first
sync of its own SQLite rollback journal. Check the original file in
recovery, both album memberships and the two ordinary editor starts.
Use `interrupted-journal-control` with `7de7cdf` to check the earlier
worker's two refusals and the retained hashes of the database and journal.

To replay the recorded Windows interruption on a Linux or Windows worker,
pass its executable and the retained `native-after-move-sqlite` directory
to [rollback_recovery.py](rollback_recovery.py). Add `--previous OLD_WORKER`
to repeat the old refusal on a separate copy. The trial compares all four
tables, each SQLite row ID and each saved checkpoint. It adds a photo to a
different account after reopening the original rows. Use `--dotnet DOTNET
--reader SHIPPING_CLOCK_READER` for the shipping .NET account time readback.

### A rollback journal after SQLite writes database pages

Run the extracted GNOME desktop with `--named-mirror hot-journal-control`
on the `05fbacc` package. The observer stops its worker at the first sync
of the **main database** after the downloaded photo moves into recovery.
It checks the published journal header and opens a separate copy with
SQLite. The rolled-back main file must differ from the interrupted main
file and contain the original mapping rows and row IDs. Both normal starts
of the old worker must refuse the unchanged pair before transferring media.
To check a recovery implementation, select `--named-mirror hot-journal`
instead. The two ordinary editor starts must retain the recovery file,
the other album's original and the account time, with zero new uploads.

For four interrupted mapping writes, run the
[packaged worker comparison](hot_journal_recovery.py) with the worker
and `artifacts/rust/rw03-mapping-interruption/ea8b464`. Supply
`--previous OLD_WORKER` for direct comparison, or `--expect-refusal`
when exercising the old package alone. Check the first sealed backup
before the normal tombstone expiry and compare all four tables after a
new transfer and a further restart. Supply the same `--dotnet` and
`--reader` options as above for the signed shipping account clocks.
Add `--native-spill` to hold a real SQLite writer open, check the worker's
refusal, then stop that writer after dirty pages reach the main database.
Run the [installed WPF handover](../windows-local/desktop-connection/README.md)
on the local x64 guest to check the returning desktop and its next upload.

On Linux, use [hot_journal_space.py](hot_journal_space.py) with the worker
and the same capture directory. It fills a private 4 MiB tmpfs while the
worker stages the database, copies the YAML, writes the manifest or retains
the raw pair. Each case checks two refusals and a restart after freeing
space. Use `--strace PATH` to select the local tracer. With the
`1b217e4` package supply `--expect-incomplete-seal` to reproduce the
partial YAML and manifest left in the backup directory.

For a new synthetic database without the historical captures, run
the following from the project root as a regular Linux user. It needs
`strace`, Python with SQLite, private user, network and mount namespaces,
`ip`, `setpriv` and 4 KiB pages.

```sh
python3 -IB tools/rust-qa/prototype/hot_journal_space.py WORKER --fresh
```

This mode loads the [Linux fixture](../../../rust/tests/fixtures/legacy/linux/sqlite/sensitive.sql),
creates 384 additional account clocks and kills a disposable writer after
dirty pages reach the main database. It checks refusal with the writer
active, compares recovery against SQLite and repeats the four disk-space
trials with that pair. Each trial must refuse twice without an upload and
preserve the original pair. After freeing space, the next two starts must
upload one file and then none. Keep the fixture hash, SQLite version,
interrupted family hashes and the independent replay in the report. The
older four process captures and the signed .NET comparison remain separate.

### Unnamed library mirror on GNOME

Run the extracted desktop with a fresh evidence directory and a disposable
Immich 3.4.2 instance.

```sh
python3 -B tools/rust-qa/prototype/gnome_desktop.py \
  --exe "$bin/immich-folder-watch" --library-mirror --output "$out/gnome-library-mirror"
```

An independent API client publishes one unassigned PNG and a second PNG
in **Family archive**. The GNOME editor selects an empty folder in the native
chooser and saves a bidirectional source with an empty album name. The
worker must download one original into the root and the other into the album
subfolder. Place another PNG in each directory and check both uploads.

The test queries the complete library, the album and the unassigned photos
and reads back all four originals through the server API. Quit the editor
and reopen the same profile. The second watcher must read a fresh inventory,
report four unchanged files and repeat zero original-file requests. The
receipt includes the SQLite rows, transfer clock, local file identities
and server membership after the second normal exit.

Use `--library-mirror many-folders` to start the same GNOME flow with 513
existing direct subfolders. The test compares the directory identities
before the first launch and after restart as well as all four transfers.

For the worker comparison, run the archived package and the candidate
against the same loopback fixture on each native x64 filesystem.

```sh
python3 -B tools/rust-qa/prototype/large_album_directories.py \
  "$previous/immich-folder-watch-worker" --previous --output "$out/previous.json"
python3 -B tools/rust-qa/prototype/large_album_directories.py \
  "$bin/immich-folder-watch-worker" --output "$out/candidate.json"
```

The `5b4bdbe` worker transfers a root photo and two remote originals at
512 directories. At 513, its first scan fails before any transfer. The
candidate must complete both scans. While it watches the larger mirror,
create, rename and remove one additional directory. The fixture compares
the Immich album ID through each change and reopens the original three
file mappings after restart.

On Linux, add `--low-handles` to constrain only the worker process. Check
unassigned transfers during the shortage and the later album download. The
live replacement case also removes an independent album from the server,
restores handle capacity and follows the original owned directory through
a rename in the same watcher.

### Album names when adding a folder

Run the ordinary GNOME editor against a new disposable Immich instance. Use
`empty-control` with the `cbf4e11` package to reproduce its empty album field
after a native folder pick. Use `suggested` to check the folder-derived name.

```sh
python3 -B tools/rust-qa/prototype/gnome_desktop.py \
  --exe "$bin/immich-folder-watch" --first-folder-album suggested \
  --output "$out/gnome-folder-album"
```

The observer chooses two different folders for one source and checks that
the second path keeps the first folder's album name. Two additional sources
exercise typing a folder path, switching to bidirectional sync, explicitly
clearing the album and entering a custom name. The editor saves all three
sources and uploads one distinct PNG from each. The fixture compares SQLite
asset IDs with Immich, reads every album's complete membership and downloads
all three originals. It repeats these checks after a normal GUI restart
and reopens each saved album field. The blank album leaves its photo in
the library with no album membership.

For the local Windows x64 VM, add `--source-album fixed` when preparing
the [desktop and worker DVD](windows_media.py). Use `--source-album old`
with the earlier package. The observer reads the fields through Windows
UI Automation and checks the guest's SQLite mappings and loopback HTTP
requests. The [Windows first-launch trial against Immich](shipping-handover/windows/README.md#windows-first-launch-against-immich-342)
uses a disposable Immich instance to read back the uploaded original and
its server-assigned album and asset IDs.

Run the .NET comparison with the retained .NET 10.0.401 SDK, the
extracted signed 3.0.4 Flatpak assemblies and the built xUnit directory.

```sh
python3 -B tools/rust-qa/prototype/dotnet/check_folder_album.py \
  --sdk artifacts/flatpak-local-2.11.2/sdk \
  --signed-package artifacts/rust/yaml-assessment/startup-language-20261128/first/signed-package \
  --test-runner src/ImmichFolderWatch.Tests.Core/bin/Release/net10.0
```

The helper takes the 19 folder model test cases from the `v3.0.4` Git tag,
checks the hashes of both product assemblies, runs the cases and records
the assemblies actually loaded.

## Retrying an upload already accepted by Immich

Run the packaged Linux worker against the pinned disposable Immich 3.4.2
server. Use a new result path.

```sh
python3 -B tools/rust-qa/prototype/accepted_upload.py "$worker" --output "$out/result.json"
```

The loopback observer forwards the worker's requests to real Immich. It holds
the first successful upload reply while an independent API client checks the
asset ID and downloads its original. The test stops the worker at that point,
checks the unadvanced local database, then retries from a fresh process. For
`uploadNew`, the watcher sees the file arrive after its first inventory.
The test also covers `uploadAll`, bidirectional sync and a delete-after-upload
inbox. Count both posted bodies and check the number of remote assets, the
album membership and the following scan.

The last case returns a successful response with its ID omitted and keeps the
watcher running. The original file and local state must survive the incomplete
reply. The second successful response identifies the existing asset. The
option `--missing-id-only` selects this case for comparison with an older
program. The [Linux guest trial](shipping-handover/powercut-linux/README.md)
and [Windows guest trial](shipping-handover/windows/README.md) exercise hard
stops on imported .NET profiles with host-owned peers that retain their state
when the guest stops.

### Transfer history after Immich returns the asset ID

Use the packaged worker from `8fb49b5` for the split-commit control and
the current packaged worker for recovery. Each command creates private
profiles and a local HTTP peer. Run the tests on both native x64 systems.

```sh
python3 -B tools/rust-qa/prototype/accepted_clock.py "$previous_worker" --expected split --live --output "$out/old.json"
python3 -B tools/rust-qa/prototype/accepted_clock.py "$previous_worker" --expected split --live --recovery-worker "$worker" --output "$out/upgrade.json"
python3 -B tools/rust-qa/prototype/accepted_clock.py "$worker" --expected atomic --output "$out/current.json"
python3 -B tools/rust-qa/prototype/download_clock.py "$worker" --expected atomic --output "$out/download.json"
```

On Linux a second SQLite connection reserves the writer after the old
worker commits its account time. On Windows the [read-only NTFS observer](../windows-local/desktop-connection/README.md)
queues a lock on SQLite's reserved byte while the rollback journal exists.
Both observers require the advanced clock and the missing row before
terminating the live worker. For a
repeatable comparison of both versions, omit `--live` and select `split`
or `atomic`. A temporary inert trigger makes the synthetic mapping schema
ineligible for a write. The observer waits for the failed scan, terminates
the worker and removes the marker before recovery. The download trial
installs the marker during the original-file request. Compare the locally
published file, its identity, the saved time and its adopted mapping on restart.

On GNOME run `gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY --upload-clock atomic`.
Use `separate-control` for the original build. The editor selects a folder
and sends two PNGs to a named album on private Immich 3.4.2. The observer
installs the marker after the second original reaches the album. Check
the failed scan, terminate its watcher, then reopen the desktop twice.
Compare the created and duplicate replies, both album members and the
last scan on the overview. The [signed .NET comparison](shipping_upload_clock.py)
takes `WORKER --sdk SDK_DIRECTORY --signed-package FLATPAK_DIRECTORY` and exercises
a SQLite insert refusal with the released .NET 3.0.4 worker.
The [local Windows procedure](shipping-handover/windows/README.md#interrupt-an-acknowledged-upload-in-an-imported-wpf-profile)
also exercises the imported WPF transfer history and the ordinary editor.

### Database changes before Save

On Linux run `python3 -IB tools/rust-qa/prototype/save_changed_schema.py WORKER --output REPORT.json`
with the extracted worker and a new output file. The [observer](save_changed_schema.py)
creates a synthetic draft and changes the database before saving it.
Check the version, application ID, additional table and added column
with rollback journaling, a closed WAL database and committed WAL frames.
Require all twelve refusals to preserve settings and backup identities.
Compare the shared memory index to a separate SQLite read of the same
files. Check each successful control's receipt and original settings
backup before reopening it.

### Older databases before the first watcher

Run the [legacy Save comparison](save_legacy_schema.py) from the project
root on Linux. Use an absolute path for the extracted worker. Keep the
JSON output in a fresh private file.

```sh
bwrap --unshare-all --new-session --die-with-parent --clearenv \
  --setenv PATH /usr/bin:/bin --setenv HOME /tmp --setenv LANG C.UTF-8 \
  --ro-bind /usr /usr --ro-bind /etc /etc --symlink usr/bin /bin \
  --symlink usr/lib /lib --symlink usr/lib64 /lib64 --proc /proc --dev /dev \
  --tmpfs /tmp --chmod 1777 /tmp --ro-bind "$worker" /worker \
  --ro-bind "$PWD/rust/tests/fixtures" /test/rust/tests/fixtures \
  --ro-bind "$PWD/tools/rust-qa/prototype" /test/tools/rust-qa/prototype \
  --chdir /test python3 -IB tools/rust-qa/prototype/save_legacy_schema.py /worker
```

Test v0 and v1, with and without account history, both with a configured
account and with the key entered on Save. Before the first watcher,
Describe and Save must preserve the imported database. If the history
table is absent, show the selected account's latest successful transfer.
If the table exists, use only its stored value for that account.
Check the first backup, unchanged donor and surviving rows including
the tombstone. Reopen after startup and compare the stored time.

### Two mount paths to the same original

On Linux run `python3 -IB tools/rust-qa/prototype/upload_alias_cleanup.py WORKER`
with the extracted worker. Keep stdout in a new private JSON file.
The [observer](upload_alias_cleanup.py) uses Bubblewrap with private
temporary directories and a loopback peer. It exposes the same directory
twice, then one child under a second root. Reverse the source order
and try each cleanup choice on the recursive source.

Different absolute paths use separate SQLite keys. Expect one creation
and one duplicate response for each version, two persistent rows and
one surviving original. The observer changes the bytes through the
second path and checks both row IDs. Both restarts must be quiet.
In two independent directories with the same filename, require two
different originals and remove only the verified inbox photo.
Keep the [same-path batch comparison](upload_batch_overlap.py) separate.
It requires one request for each admitted original.

### A different subfolder during an upload

On Linux run `python3 -IB tools/rust-qa/prototype/upload_parent_refresh.py WORKER --output REPORT.json`
with the extracted worker and a new output file. The [observer](upload_parent_refresh.py)
holds the first reply while replacing the second photo's parent.
Both versions have the same size and timestamp. Check that the first
report leaves one photo pending, then the same watcher transfers the
replacement after another inventory. Compare both server originals,
the untouched photo in the moved directory and the quiet restart.

Use `--expect stalled` for the failed control at `2017a1af`. The two
extra scans must repeat the failure before a restart transfers the
missing photo. At `44fb4fa4`, `--expect immediate` checks the earlier
behavior that used the first inventory's cleanup decision.

### Retrying local deletion after a verified upload

Use the packaged desktop and worker from one revision. On Linux, run as
an ordinary user who cannot unlink a file in a directory with mode
`0500`. Use a fresh output directory for each GNOME run.

```sh
python3 -B tools/rust-qa/prototype/cleanup_retry.py "$worker" --output "$out/cleanup.json"
python3 -B tools/rust-qa/prototype/gnome_desktop.py --exe "$desktop" --cleanup-retry recover --output "$out/gnome-cleanup"
```

The worker trial sets one attempt, interrupts the first original-file
response, and removes directory write access. After observing the error
and reading the committed transfer time, it restores access. Compare
the retry with an ordinary successful upload and a second case where an
independent file replaces the original while the verification response
is in flight. Both files have the same size and modification time. The
observer holds the replacement's own upload response and checks both
file identities before allowing cleanup. It repeats that test with
identical bytes in the independent file. It also checks `uploadNew`
and a normal restart. The local Windows runner supplies an NTFS reader
that temporarily denies delete sharing to the same worker trial.

If the Linux user has exhausted their native watch quota, use
`python3 -IB tools/rust-qa/prototype/native_watch_container.py "$worker" --cleanup-retry recover`
to run these worker cases on the same kernel with a separate unprivileged UID.

Run `python3 -B tools/rust-qa/prototype/cleanup_retry_connection.py "$worker"`
to reopen an `uploadNew` profile with a recorded upload, one attempt and
a 120-second scan interval. The watcher retries a temporarily refused
original before the next scheduled scan. Use `--old-package` for the control.

Run `python3 -B tools/rust-qa/prototype/overlap_cleanup_albums.py "$worker"`
to check a replacement selected through two upload folders. The files have
the same name, size and timestamp but different contents. The peer refuses
the replacement's admission to the second album on its first attempt.
Compare the original and replacement asset IDs, the preserved file and
mapping, and both album memberships after recovery. On `aba0d93` use
`--old-package` to observe the earlier photo entering the second album.
On Linux, add `--real-immich` to retrieve both distinct originals from
disposable Immich 3.4.2 and compare each album's returned asset IDs.

The GNOME trial selects a folder through the chooser, enables local
deletion in the editor and uploads a PNG to an album on disposable
Immich 3.4.2. Compare the overview time with SQLite while the deletion
is blocked. Release the restriction and verify the duplicate response,
original bytes, album membership, watcher PID and quiet desktop restart.
For the previous package at `a4696af` use `--expected stuck-control` in
the worker trial and `--cleanup-retry stuck-control` in the desktop trial.

### Read individual transfers after restarting the desktop

On GNOME run `gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY --library-mirror activity`.
Use `activity-control` with the earlier `d11bd8f` package. Two pairs of
identically named files have distinct bytes in the root and an album folder.
Compare their direction, full local path and Immich ID in the reopened log.
The [local Windows procedure](shipping-handover/windows/README.md#per-file-upload-and-download-activity-on-windows)
checks two album folders. In each trial a further upload reaches the server
while its mapping is refused. Only the original four completed transfers
should appear as successes.

Run `python3 -B tools/rust-qa/prototype/transfer_log_settings.py WORKER`
to check the Information, Warning and None thresholds. The synthetic source
path contains the test key and a line separator. The private activity and
configured daily file must agree after restart. The same fixture reopens
an accepted upload with a refused mapping. It checks which entry appears
after a genuine upload retry or a comparison with an already present file.
For an imported .NET
profile, repeat the [signed Flatpak handover](shipping-handover/README.md#import-into-a-writable-gnome-profile-and-return-to-net)
with `--import-file-logs` and compare the old and new daily files.

## Read connection history after a server outage

To compare realtime delivery and periodic album checks in the GNOME session
log, run the packaged desktop with the [realtime history trial](gnome_realtime_history.py).

```sh
python3 -B tools/rust-qa/prototype/gnome_desktop.py --exe "$desktop" \
  --output "$new_directory" --check-logs realtime-history
```

The private Immich server issues separate scoped and realtime-capable keys.
The trial independently publishes a photo for each of the Warning,
Information and Debug levels, reads the original back from the server,
compares it with the local file and recorded asset ID, then reopens the
desktop log. Use `realtime-history-control` for the preceding `9b4e8e5d` build.

Run [the connection-history trial](connection_history.py) on the packaged
Linux x64 worker and the local Windows x64 VM. Keep `REVISION.txt` beside
the executable.

```sh
python3 -B tools/rust-qa/prototype/connection_history.py "$worker" --output connection-history.json
```

Each log level uses an empty upload folder, a private profile and its own
loopback server. The first ping succeeds. On the next 30-second check all
three routes return HTTP 503. On recovery two HTTP 404 responses lead to
a successful fallback. A final check succeeds on the second ping route.
The trial compares the live status, authenticated requests, log levels and
route names. After a normal stop and another start, the worker's `logs`
command, the profile activity and the configured daily file must agree on
the connection events. The response body, private URL prefix, response
headers and API key must stay out of those records.

The five profiles run in parallel. Use `--level warning` to repeat one
level and `--previous` on `8a37872` to reproduce the missing history.
The signed .NET 3.0.4 file logger's Information, Warning and Error
observations for HTTP 503 are recorded in
`artifacts/rust/prototype/8a37872/connection-history-control/signed.json`.

Run `python3 -B tools/rust-qa/prototype/connection_stop.py "$worker"
--output connection-stop.json` to check an orderly stop during an upload.
The peer has received the complete multipart body and withholds its reply.
With a simultaneous ping still waiting for headers, Stop must close the
ping socket while the upload remains open. After the peer returns the asset
ID, the watcher exits normally. Reopen the profile and check the same
mapping, account clock and one unchanged original. On `8a37872` use
`--previous` to observe the old worker accepting a ping response after Stop.

Run the [editor disconnect comparison](editor-disconnect.md) on both x64
packages. Let a second photo arrive during the upload. Check a normal
command-pipe closure, loss of the return pipe and loss of all three
pipes while the activity directory is unavailable. The new photo must
upload exactly once on the next launch.

Run `connection_deadline.py WORKER --output connection-deadline.json` on
each native x64 worker to exercise the actual 120-second header timeout
on the first ping and on the final fallback, plus a connection closed
before any response. The three private peers run in parallel.
On GNOME run `gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY
--check-logs connection-history`. The open session log must show the
outage and subsequent recovery in the same window and retain the original
timestamped entries after quitting and reopening the desktop.
The [Windows x64 desktop trial](shipping-handover/windows/README.md#reopen-the-session-log-after-a-connection-outage)
checks the same sequence in the session log of a standard console user.

## Upload all from a large local folder

Run the [large-folder trial](large_upload_inventory.py) against the extracted
Linux x64 worker or the worker on the local Windows x64 VM. Keep `REVISION.txt`
beside the executable. Each invocation creates a separate temporary profile,
loopback peer and photo directory on the selected filesystem.

```sh
python3 -B tools/rust-qa/prototype/large_upload_inventory.py "$worker" --case filtered --output filtered.json
python3 -B tools/rust-qa/prototype/large_upload_inventory.py "$worker" --case eligible --output eligible.json
python3 -B tools/rust-qa/prototype/large_upload_inventory.py "$worker" --case history --output history.json
```

In `filtered`, only one of the initial 100,001 files is a JPEG. Check its
original and album, a new JPEG added while the watcher is running, both
SQLite mappings after restart and one further arrival. After stopping the
watcher, a manual scan must upload a fourth arrival with the file readiness
timeout set to one second. In `eligible`, all
100,001 files are valid JPEGs with different bytes. The last file created
has the earliest modification time. With **Oldest first** and a batch of
one, the test stops monitoring after that file's confirmed upload and
checks the received bytes, album ID, mapping and account clock.

In `history`, the worker first uploads one photo from a subdirectory. The
fixture disables recursion and uses that committed row as the template for
100,000 additional rows in the stopped profile. Its historical subdirectory
holds 100,000 different JPEGs and one formerly mapped photo has been removed.
Only one new JPEG is eligible in the root. The test checks its upload, removal
of the absent photo's mapping, a digest of every surviving historical row
including its SQLite row ID, and the same history and clock after restart.

Use `--previous` with `0892ad1` to reproduce the enumeration or history read error. The
filtered control then removes exactly one excluded file and verifies that the
same JPEG uploads once and stays mapped after restart. Each result records
the worker hash, revision, free space and peak resident memory during the
observed scans. Use `--temp-root DIRECTORY` to select an existing temporary
location. The default wait for each scan or stop is 300 seconds. A slower
guest can use `--timeout-seconds 900` and retain the elapsed time in the
result. Allow 1 GiB free and 102,048 available inodes on filesystems that
report a fixed inode capacity. On tmpfs with 4 KiB pages the eligible
and history fixtures use approximately 391 MiB for file data, plus filesystem
overhead and the historical SQLite database. The reported peak belongs to the
worker process. Each observation also records system memory available at the time.

On GNOME, open the packaged editor against the disposable Immich 3.4.2
server for a separate desktop check. After choosing the folder, the trial
adds 100,000 excluded files and a PNG before **Save and apply**. On relaunch,
it checks the original file identity and waits for one unchanged file and
zero pending, failed or repeated transfers. Use a new output directory for each run.

```sh
/usr/bin/python3 -B tools/rust-qa/prototype/gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY --large-upload-folder
```

## Bidirectional folder with many excluded files

Run the [named mirror trial](large_sync_inventory.py) with the extracted
worker on Linux x64 and Windows x64. It starts with 99,999 empty files
excluded by the extension filter and one JPEG. A fresh profile then opens
the same folder after one more excluded file is added. Both profiles must
upload the JPEG. Publish a different photo in the same album and check
the downloaded bytes, local identities, both SQLite rows and transfer clock
after a failed inventory page and a cold restart. While monitoring, remove
the uploaded JPEG. The separate deletion check must retain the Immich
original when it exceeds its inspection budget. Reduce the entry count
below the limit in the same watcher and verify the single recoverable
trash request, the remaining photo and the account clock.

```sh
python3 -B tools/rust-qa/prototype/large_sync_inventory.py "$worker" --temp-root "$scratch" --output mirror.json
```

For the former behavior, pass the `87319f0` worker and `--previous`.
On Linux, add `--sdk SDK_DIRECTORY --signed-package FLATPAK_PAYLOAD` to
compare the signed 3.0.4 worker with the same filtered folder and two
originals. On the local Windows guest, add `--sync-inventory-control` to the
[guided second import](../windows-local/desktop-connection/README.md#guided-switch-from-installed-wpf-and-return)
to exercise the two packaged workers in the same standard-user NTFS session.
The ordinary GNOME editor accepts `--named-mirror large-filtered` in the
[named album trial](#named-bidirectional-album-on-gnome).

## Recent deletions across two mirrors

Use the [account comparison](account_tombstones.py) in a private
Linux x64 namespace with loopback only. Set `worker` to the extracted
worker, `sdk` to the local .NET SDK and `signed` to the extracted
3.0.4 Flatpak payload. Use fresh output files for both runs.

```sh
qa="$PWD/tools/rust-qa/prototype"
for scope in asset paths
do
  set --
  if test "$scope" = paths; then set -- --paths; fi
  bwrap --unshare-all --die-with-parent --clearenv --setenv PATH /usr/bin \
    --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib \
    --symlink usr/lib64 /lib64 --ro-bind /etc /etc --proc /proc --dev /dev \
    --tmpfs /tmp --ro-bind "$worker" /worker --ro-bind "$qa" /qa --chdir /qa \
    --ro-bind "$sdk" /sdk --ro-bind "$signed" /signed --setenv HOME /tmp \
    --setenv DOTNET_ROOT /sdk --setenv DOTNET_CLI_HOME /tmp/dotnet-home \
    --setenv DOTNET_CLI_TELEMETRY_OPTOUT 1 --setenv DOTNET_NOLOGO 1 \
    --setenv DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE true \
    python3 -IB /qa/account_tombstones.py /worker "$@" \
    --sdk /sdk --signed-package /signed > "$out/$scope.json" || exit 1
done
```

In each source order, import a stopped profile with a 120-second
deletion mark close to expiry. Keep both clocks unchanged. The other
mirror must wait for expiry when either the Immich asset ID or the full
local path matches. With no ID and only a matching basename, expect
immediate delivery. Check the original bytes, unchanged donor and saved
account time across restarts. Add `--control` for the early downloads
with the `edbe2024` worker. The signed reference still waits for expiry.

For [cleanup in an overlapping inbox](overlap_tombstone.py), use the same
private namespace and run `python3 -IB /qa/overlap_tombstone.py /worker`.
The parent watches new and existing files and removes each original
after a verified upload. Check that the independent JPEG leaves the
inbox and the nested photo stays in place. After expiry the mirror
should recognize matching content. With a local edit, check the conflict
on both starts and retain both originals.

## Interrupt the watcher before a trash response

Use the [private loopback namespace](#recent-deletions-across-two-mirrors)
with the unmodified packaged worker at `/worker` and the prototype helpers
at `/qa`. Use a fresh writable temporary directory and the worker SHA-256
from the verified package receipt. Allow ten minutes for the four profiles.
The [observer](trash_interruption.py) overlaps their two-minute deletion
intervals. Each profile has its own synthetic peer and database. On Windows
use a disconnected local x64 guest with a fresh NTFS directory.

```sh
python3 -IB /qa/trash_interruption.py /worker --worker-sha256 "$worker_sha256"
```

Upload one original and download another in a named mirror. Remove the
upload locally and stop only the watcher after the peer receives the
soft-trash request, before sending a response. Compare an active remote
original with one already in the trash. For each outcome, restart one
profile before expiry and let the other stay closed until after expiry.

Verify the original mark and account time on each early restart. After
expiry the active original must return once with its previous ID and
bytes. The trashed original must leave a vacant name. Check the independent
file identity, account time and mappings through one more quiet scan.
Expect one soft-trash request per profile and no permanent deletion.
This test cannot establish whether a real server committed a pending request.

## Replacement during the deletion interval

Use the [same private namespace](#recent-deletions-across-two-mirrors).
Run each command with fresh output. The signed comparisons use the
extracted 3.0.4 assemblies. Allow the real clock to advance across the
deadline. Do not edit the database or adjust the clock during a run.

```sh
python3 -IB /qa/live_tombstone_replacement.py /worker --sdk /sdk --signed-package /signed
python3 -IB /qa/live_tombstone_replacement.py /worker --sdk /sdk --signed-package /signed --late
python3 -IB /qa/selection_guard.py /worker
python3 -IB /qa/local_trash_replacement.py /worker
python3 -IB /qa/local_trash_replacement.py /worker --cold
python3 -IB /qa/local_trash_replacement.py /worker --after-expiry
python3 -IB /qa/local_trash_replacement.py /worker --cold --missing-receipt
```

In the [running watcher](live_tombstone_replacement.py), upload new
bytes under the old name in Summer. Winter must wait for the original
deadline before fetching the old ID. Reverse the source order. Repeat
with the old ID first visible after the new upload. Require exactly one
download, the replacement's row and the original bytes on both sides.
The running watcher remembers the replaced mark in memory. A new
process reads the committed replacement from SQLite.

For the [album switch](selection_guard.py), leave an edited photo at
the previous album's path inside a recursive upload inbox. Confirm
that cleanup removes only the independent file. Repeat with an empty
destination. Expect one download after expiry in the original watcher
and no repeat on restart.

For a [confirmed local deletion](local_trash_replacement.py), repeat
the ordinary, cold and post-expiry trials with
`--sdk /sdk --signed-package /signed` for the shipping comparison.
Require a single recoverable trash operation and a single replacement
upload. The private Rust receipt distinguishes the confirmed unlink
from an interrupted recovery move. Removing this receipt from a stopped
disposable profile must preserve the occupied file and ambiguous mark.

Use `--control` for the first two observers and `--previous` for the
local deletion observer with the original `f20c4f99` package. Keep the
missing-receipt case exclusive to the corrected Rust package.

Repeat with [an empty destination album](selection_unlisted.py).
Bind the original `5ec834d` worker read-only as `/legacy` in the
same namespace and use the [recovery interruption](#interrupt-the-move-to-recovery)
on Linux x64. Run `python3 -IB /qa/selection_unlisted.py /worker --previous /legacy`.
Add `--control` for `98a2b39f` only. In both source orders check the
edited file, Summer mapping and the server original on two starts
before and two after the deadline. The independent upload can advance
the clock once. Expiry should reveal the previous selection conflict
without assigning the original to Winter or allowing inbox cleanup.

Repeat with `--library` to switch to the whole library. Put the former
asset in trash and exclude the independent photo from this mirror.
Use `--library --control` on `11ed12c4` to reproduce cleanup after expiry.
Also run `python3 -IB /qa/overlap_empty_album.py /worker` in the same
namespace. Remove the last membership while the album stays readable.
Require both an unchanged and an edited photo to survive both orders
and a restart. Only the independent photo may be uploaded and removed.
Add `--control` to reproduce the unintended removal on `11ed12c4`.

For [an intervening startup](selection_gap.py), run
`python3 -IB /qa/selection_gap.py /worker` in the same private namespace.
Use `--control` with `7fb475ba`. Import an expired Summer deletion with
the edited file in place. Compare a direct change with starting once
without the folder, with another account, in upload-only mode or with
the filename excluded. Reopen the mirror as Winter and as a library.
In both source orders only the independent upload may be removed.
Check the donor, edited file identity, original row, conflict and unchanged
clock on restart. The control loses the local edit in 24 of 32 cases.

For [a second edit](live_replacement_edit.py), use the same namespace,
SDK and signed worker as the live replacement check. Run
`python3 -IB /qa/live_replacement_edit.py /worker --sdk /sdk --signed-package /signed`
and repeat with `--late`. Check the first and second asset IDs and bytes,
the original deadline in the other folder and the second upload time.
Use `--late --control` for the delay at `98a2b39f`.

For [a duplicate replacement](live_replacement_duplicate.py), run
`python3 -IB /qa/live_replacement_duplicate.py /worker --sdk /sdk --signed-package /signed`.
Return the old ID for the identical bytes. Check both source orders
against the signed worker. The second upload must have its own ID
before expiry and the restart must preserve that mapping. Add
`--control` to reproduce the delay at `11ed12c4`.

## Large histories in an active mirror

The [history trial](large_active_history.py) uses the current account
and source keys from a real transfer on the test filesystem. A stopped
synthetic profile receives synchronized PNG rows before the JPEG-only
mirror opens. This checks an ordinary restart. Keep the separate
[retired account import](shipping-handover/large_populated.py) for
the initial .NET handover.

Use the verified worker from `a83ecf87` as `old` and the replacement
worker as `worker`. Use a private directory on the test filesystem.
Run the following comparison on Linux x64 with assertions enabled.
On the [local NTFS guest](../windows-local/desktop-connection/ntfs-unlink.md#active-source-history-after-a-filter-change),
the single candidate package also creates its own seed. The long source
path used by `--remote` requires Linux.

```sh
qa=tools/rust-qa/prototype
python3 -IB "$qa/large_active_history.py" "$worker" --small --output "$out/small.json"
for size in boundary wide large
do
  flag="--$size"
  if test "$size" = boundary; then flag=; fi
  python3 -IB "$qa/large_active_history.py" "$old" --previous $flag --output "$out/old-$size.json"
  python3 -IB "$qa/large_active_history.py" "$worker" $flag --output "$out/$size.json"
done
python3 -IB "$qa/active_history_guards.py" "$worker" --seed-worker "$old" --output "$out/guards.json"
python3 -IB "$qa/active_history_guards.py" "$worker" --seed-worker "$old" --large-filter --output "$out/filter.json"
```

The boundary uses 100,001 short names. The wide case has only 99,999
rows but more than 64 MiB of text. The large case has 320,000 rows.
On Linux also compare `--previous --remote` against `--remote` with
10,000 excluded IDs still present in the remote album. The old worker
must report the mapping read limit before any transfer. On the new
worker verify the two originals, matching ordered row IDs and contents,
the exact account clock and two unchanged photos after another start.

The [additional checks](active_history_guards.py) place a tombstone,
duplicate ID or invalid timestamp beyond the first 512 rows. Check both
starts before expiry, the refused deletion and the absence of partial
transfers before correcting the last record. Change the extension list
and restore it with both 513 and 100,001 excluded rows. Verify all
three receipt generations, the original membership proof and the same
local photo without another transfer.

## Large album histories and local renames

Use the isolated x64 worker environment and a fresh private directory
for every command. Keep assertions enabled. Use a separate UID with
inotify capacity on Linux. On Windows use the local NTFS test guest.
Set `old` to the verified worker from `49860d2b` and `worker` to its
replacement. Keep the receipts and worker digests with each run.

```sh
qa=tools/rust-qa/prototype
python3 -IB "$qa/large_cold_history.py" "$old" --previous --output "$out/cold-old.json"
python3 -IB "$qa/large_cold_history.py" "$worker" --output "$out/cold.json"
for case in remote owned guard
do
  python3 -IB "$qa/large_album_rename.py" "$worker" --case "$case" --output "$out/rename-$case.json"
done
python3 -IB "$qa/large_filtered_move.py" "$worker" > "$out/first.json"
python3 -IB "$qa/large_filtered_move.py" "$worker" --indexed > "$out/indexed.json"
```

The [cold-start comparison](large_cold_history.py) seeds 100,001 excluded
PNG mappings under the current account and folder. On Linux repeat both
commands with `--former` and new output paths to check the earlier
underscore spelling of a title containing a backslash. Compare each
with a 16-row `--small` control. Check every historical field and row ID,
both protected locations, one download each to the root and Family,
and no repeat on restart. The reserved or disputed album remains
unavailable. The older build fails before either independent download.

Run the [album rename](large_album_rename.py) with the old worker and
`--previous` for the remote and owned cases. Compare the mapping,
directory and photo identities and the local album lease after each
rename. With the new worker an unrelated document must prevent a remote
rename until the document is moved outside the mirror. Verify the
same selected row ID, the new title and a separate root download.

For the [photo rename](large_filtered_move.py), repeat both cases with
the old worker and `--previous`. The two inventories hit the enumeration
limit beside 100,000 excluded files. With the replacement, verify that
the first and 257th photos each keep their own mapping, that the next
remote original arrives, and that no transfer repeats on restart.

## Same-folder renames without a notification

Run `large_filtered_move.py WORKER --periodic` in a private account with
16 available native watches. Sixteen empty album mirrors precede a
seventeenth mirror which receives 256 photos, then one more. Check
that exactly one source uses polling. Rename the last photo after its
completion report. Require the original row ID, a separate download,
258 unchanged rows on restart and no server mutation. In the local
NTFS guest, `--periodic --previous` checks the earlier worker's two
refusals without the separate download. Keep the watched
`--indexed` case with 100,000 excluded files in the same test plan.

On Windows the new periodic trial also holds the first album page
after the row moves to `renamed.jpg`. Verify that the worker still
holds the original photo. Move it again to `renamed-again.jpg` before
releasing the page. Check its ID, timestamp, bytes and mapping after
restart. Neither a later scan nor a reopened handle proves continuity.

The owned directory trials wait for the unassigned inventory and try
the ordinary local rename first. Windows [restricts directory moves
with open children](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information).
Only in the disposable Windows fixture, on errors 5, 32 or 33, the
observer can move its known photos outside the watched tree on the
same volume, move the original directory and put the same photos
back before the inventory continues. Verify every identity and record
`localRenames` for each step. A `parked` result checks the watcher's
response to the changed tree. It leaves the direct rename unverified.
Never use this procedure on a real library.

## Remote rename of an album with 257 active files

Run [indexed_album_move.py](indexed_album_move.py) with the packaged
worker in a private standard account. Run once with only the worker
path and once with `--hold`. Use a separate `--output` file for each.
The watcher creates the album and receives 256 photos, then photo 257.
Rename the album at the synthetic peer. Check all 257 file identities,
original bytes, persisted mapping IDs and the live album binding.

The held case opens an external reader on the last NTFS child or
temporarily removes write access on the synthetic Linux parent. Require
two failed publications with the original binding and database rows.
Release the obstruction in the same watcher. Check the new title and
binding twice, then 257 unchanged files and no inherited binding on
a cold start. A direct run must exit cleanly. After the two refused
writes the [storage worker](../../../rust/crates/ifw-persistence/tests/storage_worker/mapping.rs)
still counts both failures. Require the exact shutdown diagnostic and
exit 1 for that case, even after the rename has succeeded.

For the earlier `0b717dbc` control use `--previous --hold` on Linux
and `--previous` on NTFS. The Linux control loses ownership before
the retry. On NTFS test whether the original worker itself obstructs
both moves. Only a guest result can establish this behavior.

## A saved mapping at the rename destination

Run the [two-photo comparison](album_rename_conflict.py) with the
`635d0c64` worker as `old` and the corrected worker as `worker`. Use a
private temporary directory and a fresh output directory. Both workers
use a loopback peer and synthetic originals.

```sh
for side in owned remote; do
  python3 -IB "$qa/album_rename_conflict.py" "$old" --case "$side" --previous --output "$out/previous-$side.json"
  python3 -IB "$qa/album_rename_conflict.py" "$worker" --case "$side" --output "$out/current-$side.json"
  python3 -IB "$qa/album_rename_conflict.py" "$worker" --case "$side" --clean --output "$out/clean-$side.json"
done
```

In the owned case, create Holiday while the watcher is running and
rename the local folder. In the remote case, change the server title.
The proposed directory Moved has no files on disk. A saved mapping
at the second target belongs to another original. The earlier worker
changed the opposite side and moved only the first mapping. Require
two refusals before any such change. Compare both photos, the dormant
row, clock and live album ownership. Revert the initiating rename,
then select Recovered without restarting. Reopen the result and check
for repeat transfers. The clean control omits the dormant row and
must allow the original rename to Moved.

## In-place changes in a large recursive upload folder

Compare a recursive `uploadNew` source with the signed Linux 3.0.4 worker.
Run from the repository root.

```sh
python3 -B tools/rust-qa/prototype/upload_new_recursive.py "$worker" \
  --sdk "$dotnet_sdk" --signed-package "$signed_assemblies" \
  --directories 256 --output recursive-256.json
```

Repeat with `--directories 1024 --output recursive-1024.json`.
The test writes new bytes in place in the last child directory and restores
the original modification time before the watcher can sample it. It also checks
`chmod`, an unchanged `utime`, read-only access, opening a file for writing
without changing it, and removal of a hard link outside the source. Compare
the originals received, directory subscriptions and SQLite history across
restart. For the archived `6db0f77` worker, add `--previous` to verify its
three missing uploads. Use `--only rust` when the signed side has already run.

## Upload new arrivals in a large local folder

Run [the large uploadNew trial](large_upload_new.py) on both packaged x64
workers. The source starts with 99,999 excluded files and one existing JPEG.

```sh
python3 -B tools/rust-qa/prototype/large_upload_new.py "$worker" --case watch --output large-new-watch.json
python3 -B tools/rust-qa/prototype/large_upload_new.py "$worker" --case stop --output large-new-stop.json
```

In `watch`, a second JPEG arrives after the worker finishes the initial
inventory. It must reach the album in that same session. Check its original
bytes, file identity, SQLite row and account clock through two cold starts.
In `stop`, the folder is the seventeenth source, with the first sixteen
registered for native notifications. Immediately after its last regular scan,
four JPEGs arrive and the test stops the watcher. All four are still local
when Stop returns. While the worker is stopped, the fixture replaces one,
edits one and removes one. On restart only the remaining original should
upload. Its mapping and clock must survive another restart. Both cases
also create an offline JPEG which must stay local.

Use the previous `f44b0ae` package with `--previous` to reproduce the
live inventory refusal or the failed stop. The stop case requires capacity
for sixteen native watch registrations. Use a separate Linux test UID
if another session has exhausted the user's inotify quota. Each run needs
1 GiB free and 102,048 available inodes on filesystems reporting a fixed
capacity. Use `--temp-root DIRECTORY` or `--timeout-seconds 900` for the
local NTFS guest. Keep `REVISION.txt` beside the worker.

On GNOME, run `gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY
--large-upload-folder new` against the disposable Immich instance. In the
ordinary editor the source starts with 100,000 excluded text files and one
existing PNG. A second PNG arrives after the worker confirms its baseline.
Check that only this new photo reaches Immich.

## One original selected by two upload folders

Run `overlapping_uploads.py WORKER` on each x64 platform. It checks which
originals reach the peer, their albums and SQLite rows across two process starts,
with a recursive parent and its child in either order. The extension sets differ.
The test covers two requests for deletion on a fresh original as well as either
source requesting deletion while the other keeps the file. Supply `--sdk SDK_DIRECTORY --signed-package FLATPAK_DIRECTORY` for the
released .NET 3.0.4 comparison. Use `--old` on the earlier Rust worker.
On GNOME use `gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY
--overlapping-uploads first-source` to exercise Stop watching, Start watching,
a new arrival and Quit. Use `duplicate-control` for the older desktop.

Run `overlapping_upload_history.py PREVIOUS_WORKER WORKER --output FILE`
to create both original rows with the older program and edit the file before
opening the same profile with the new worker. The trial compares both row IDs
and checks a separate profile with conflicting saved asset IDs. On NTFS it also
changes the filename's case. For local Windows media, add
`--overlapping-uploads fixed --overlap-history-worker ORIGINAL_WORKER_ARCHIVE`.
With a GUI archive on that medium, the local guest also opens and quits the
ordinary editor twice, checks the original watcher process and verifies a new
arrival under the child folder.
Run `overlapping_uploads_immich.py WORKER --output FILE` against the disposable
Immich 3.4.2 instance to compare upload counts, server originals and membership
of both albums after restart. Select `--expect-duplicate` on the older binary.

## A tilde in the watched folder name

Run the [literal source name trial](literal_source_paths.py) against the
packaged Linux worker and its private Immich server.

```sh
python3 -B tools/rust-qa/prototype/literal_source_paths.py "$worker" --output "$results/linux-literal-source.json"
```

Three folders contain different photos named `photo.png`. Two of the
folders are named `Camera originals~edited` and `TEST~7`. Check the
originals and their separate asset IDs, remove the two sources from the
configuration, and upload another photo from the remaining folder. The
final start restores all three sources and reads the four existing mappings.
On Windows use the [local NTFS trial](../windows-local/core-worker/README.md)
to compare a literal tilde with the generated 8.3 alias of a camera folder.

## Filename and directory exclusions from a .NET profile

For list entry in the ordinary GNOME editor, run `gnome_desktop.py --exe DESKTOP
--output NEW_DIRECTORY --filter-entry separated`. Use `newline-control` to
reproduce the unintended uploads on `c4c56a7`. The test enters the filters
through the desktop, then compares saved lists, original bytes received by
the peer and SQLite mappings. It repeats the checks after reopening the
desktop with the same profile.
On the local Windows guest use `windows_media.py` with the original
GUI and worker compiler archives, `--desktop-only --direct-proxy`
and `--filter-entry fixed`. Use `--filter-entry old` on `c4c56a7`.

For the [seven Unicode filter cases](../../../docs/rust/acceptance.md#unicode-migration-at-239ac522),
use [the selection comparison](unicode_selection.py) with the extracted
Linux x64 worker and the private two-line JSON report from the signed
3.0.4 filter. Run as an ordinary user in an isolated network namespace
with only loopback, a working CA bundle, read-only inputs and a fresh
temporary home. Keep `worker_flow.py` next to the script.

```sh
python3 -IB tools/rust-qa/prototype/unicode_selection.py WORKER SIGNED_JSONL
```

The script checks the reference digest and both modes before starting
the worker. It saves three drafts per case using the raw lists, the
lists returned by the .NET loader with ICU and its lists in invariant
mode. Each draft gets two scans with a separate synthetic peer and
profile. Compare the uploads with the SQLite rows. For each .NET mode
`originalDiffers` and `normalizedDiffers` compare the respective Rust
uploads with the same recorded .NET filter result. A successful command
can report differences. This diagnostic does not read a .NET YAML file,
infer its original environment or approve a migration.

Run `python3 -IB tools/rust-qa/prototype/unicode_filters.py WORKER` on each
native x64 worker. It opens the [shipping YAML](dotnet/filter-profile.yaml)
and saves a loopback test endpoint through the ordinary settings interface.
The peer identifies each uploaded file from its bytes. The test compares
those uploads with the SQLite mappings and a second process's scan. Add
`--expect-old-mismatch` to reproduce the two extra uploads at `babaf4d`.

The [reference check](dotnet/check_filters.py) takes `--sdk` (the .NET
10.0.401 SDK directory) and `--signed-package` (the 3.0.4 Flatpak
application directory). It recreates the YAML byte for byte, asks the
shipping filter about the same six files and compares the public .NET
regex engine with the pinned invariant case mapping. It also checks the
three filter lists returned by the released shared editor for both Save
and its connection-check draft. The
[private Immich trial](unicode_filters_immich.py) takes `WORKER --output FILE`.
It checks the two admitted JPEG originals through the server API after
restart and compares all six local files with their initial bytes. A separate
camera supplies two excluded originals to the same server. A new mirror
downloads the permitted files and the test checks both remote-only
originals and their album memberships after a second scan.

For the released Windows reference, run `windows_filter_reference.py`
with `--msi` (3.0.4 x64), `--runtime` (the .NET 10.0.12 x64 runtime ZIP),
`--sdk` (the .NET 10.0.401 SDK directory) and a new `--output` directory.
Boot its generated input DVD with the local Windows guest harness. The
receipt includes the MSI assembly hashes, all six filter decisions and
the native and line-ending-normalized YAML hashes.

## GNOME Documents portal folder labels

Run the ordinary desktop with a private D-Bus session and FUSE mount.
Use the current user ID so the native GNOME chooser can select the synthetic
folder. Supply a fresh directory for the screenshots and test report.

```sh
unshare --user --map-current-user --keep-caps --mount --pid --fork --mount-proc \
  python3 -B tools/rust-qa/prototype/gnome_desktop.py --exe /path/to/immich-folder-watch \
  --output /private/new-directory --check-grant-label
```

The test reopens the saved grant with a synthetic photo ready to upload.
On a Documents service that refuses shared locks, it compares the file error
on the initial Overview with the worker's saved activity. The Overview must
show the host filename and the same error detail. The saved source and
worker activity must identify the grant. After opening Folders to check its
label, the test stops the watcher, renames the photo and checks the new
error from Scan once. It then verifies upload after explicitly selecting
the original directory. To exercise upload through a locking-capable grant,
supply `--patched-documents` with the qualified private Documents service
from the [portal comparison](../../../docs/rust/rw02-portal-upstream.md).

## GNOME transfer after importing .NET exclusions

Use the retired synthetic database from a [signed Flatpak handover](shipping-handover/README.md#import-into-a-writable-gnome-profile-and-return-to-net),
with its single `shipping.jpg` entry. Run the extracted desktop on a fresh
private Wayland session with an isolated home, PID namespace and network.

```sh
python3 -B tools/rust-qa/prototype/gnome_exclusions.py /path/to/immich-folder-watch \
  --shipping-db /private/handover/run/retired-source/sync-state.db --output /private/new-directory
```

The worker imports the original .NET writer's YAML and the retired database.
Only the fixture server URL is edited in the imported copy. The ordinary
desktop starts without arguments, transfers both eligible originals and
reopens the saved history after Quit. The trial compares both received bodies,
all six local file identities and the first .NET database row across restart.

## Read both sides of a recoverable deletion

Use the worker extracted from the portable archive, the .NET runtime and
the native `StorageReadback.dll` from the shipping comparison. Supply a
new private output directory for the synthetic media, both sealed generations
and the two independent C# readbacks.

```sh
python3 -IB tools/rust-qa/prototype/checkpoint_deletion.py /path/to/immich-folder-watch-worker \
  --dotnet /path/to/dotnet --reader /path/to/StorageReadback.dll --output /private/new-directory
```

The observer moves the uploaded file out of the watched folder, retains
a separate copy of its bytes, and removes the original. It compares the
exact trash request, tombstone lifetime, account clock and unchanged control
file across the two exports. Add `--repair-dates` to edit the surviving photo's
remote timestamps. The normal worker corrects the local file and seals a
third generation. The observer checks the file identity, the original bytes,
the transfer history and the physical mapping row in that generation.
The [installed desktop trial](shipping-handover/README.md) resumes a disposable
copy, downloads another original and restarts the shipping application.

If the Linux x64 host reports zero native registrations because its
inotify quota is full, repeat the deletion and date repair under a
separate UID with [checkpoint_container.py](checkpoint_container.py).
Supply the extracted worker, a .NET 10.0.12 host, the Release
[StorageReadback build](../storage/repair-codec/README.md) and the
versioned ICU library beside the matching data and i18n libraries.
Use a fresh private output directory. The pinned Python image from
[native_watch_container.py](native_watch_container.py) must already
be available to Docker.

```sh
python3 -IB tools/rust-qa/prototype/checkpoint_container.py "$worker" \
  --dotnet "$dotnet" --reader "$reader" --icu /usr/lib64/libicuuc.so.78 \
  --output "$results/checkpoint-private-uid"
```

The script stages copies of the inputs, then runs the fixture on
loopback as UID 65532 with one CPU and 512 MiB of memory. It retains
`inputs.json` and the three-generation `result.json` after success.
On a nonzero container exit, inspect `failure.json` for the exit status
and fixture locations. The temporary profiles disappear on exit. Use
the direct trial above to retain the databases for inspection.

For background tray status, add `--check-tray` to the GNOME desktop trial.
It observes the application's StatusNotifierItem while the editor is closed,
holds an upload to inspect the queue, and compares the completed time with
the persistent account clock.
After the first editor quits, identify the replacement by its process
and bus owner. Compare its English menu with the three enabled, visible
German entries after the language change. The root `LayoutUpdated`
signal must come from this editor and carry the revision returned by
`GetLayout`. Check `hiddenTrayStatus.menuLanguage` in the new result.
Older runs recorded only the tooltip and transfer checks.

## Unavailable originals in a one-file download batch

Run the watcher extracted from the Linux x64 package against the disposable
loopback peer. Both albums use the same one-file download budget.

```sh
python3 -B tools/rust-qa/prototype/download_retry.py "$bin/immich-folder-watch-worker"
```

The peer initially refuses two originals with HTTP 404. While the watcher
runs, three more photos appear across the two albums. Check the original
requests for each scan, the order and bytes of the three downloads, and the
fourth SQLite mapping once the peer restores one missing photo. The other
missing photo should have neither a local file nor a mapping. The
`--old` option replays the blocked queue with the `81f5b6b` worker.
On the local Windows x64 VM select `--download-retry fixed` or
`--download-retry old` when preparing the medium with `windows_media.py`.
Add `--download-order` to exercise both date orders and overlapping sources.

Compare the same three healthy photos with the signed 3.0.4 Linux worker.
The packaged Rust worker writes its private YAML. The .NET worker reads
the configuration and writes its own database. The test checks the three
downloads while the first original returns HTTP 404, then restores that
original and checks all four mappings and file contents in the same process.

```sh
python3 -B tools/rust-qa/prototype/shipping_download_retry.py "$bin/immich-folder-watch-worker" \
  --sdk artifacts/flatpak-local-2.11.2/sdk \
  --signed-package artifacts/rust/yaml-assessment/startup-language-20261128/first/signed-package
```

## A reserved original filename in a library mirror

Run `python3 -B tools/rust-qa/prototype/remote_filenames.py WORKER` with
the packaged worker. A loopback peer lists a reserved filename alongside a
downloadable photo and another album. An earlier mapped photo has entered
the peer's trash. Check both downloads, the original local file and its
unchanged mapping through a new process. Restore the earlier membership and
give the reserved original a usable name. The next complete scan must
download the missing bytes, with all four mapped files unchanged on restart.
Use `--prior` with the `18f3d65` worker to observe both sibling downloads stall.

Repeat with `--new-album` to list a 300-byte filename before its local album
directory exists. The new directory should contain the regular sibling and
the other album should retain its previously mapped photo. On the intermediate
`f073d00` worker, `--new-album --prior` checks the premature local removal.
Use `--original-path` to simulate an older Immich response that gives only
the POSIX path `/library/Roll One\Slide Two.jpg`. On Linux the complete leaf
and its regular sibling should arrive. On Windows only the sibling should
arrive, and `Slide Two.jpg` should stay absent across restart.

On Linux, use the same command with `--sdk` and `--signed-package` from
the preceding .NET test to check the shipping worker's native filename
behavior separately. The complete original `Roll One\Slide Two.jpg` and
`regular.jpg` must both reach the same directory with their own asset IDs.

To read the signed worker's SQLite database through the actual profile
import, use a private PID and network namespace. The installed-application
check then sees only the synthetic test processes. Run from the repository
root with `worker` set to the extracted Linux executable.

```sh
bwrap --unshare-all --die-with-parent --clearenv --setenv PATH /usr/bin \
  --setenv HOME /tmp --setenv LANG C.UTF-8 --ro-bind /usr /usr \
  --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --ro-bind /etc /etc --proc /proc --dev /dev --tmpfs /tmp --dir /run --dir /var \
  --ro-bind tools/rust-qa/prototype /prototype --ro-bind "$worker" /worker \
  --ro-bind artifacts/flatpak-local-2.11.2/sdk /sdk \
  --ro-bind artifacts/rust/yaml-assessment/startup-language-20261128/first/signed-package /signed-package \
  --chdir /tmp -- python3 -B /prototype/remote_filenames.py /worker \
  --sdk /sdk --signed-package /signed-package --import-signed
```

The test checks the donor's YAML and database hashes, both file identities,
the imported asset IDs and transfer clock. Two Rust processes must leave
both names unchanged and make no original requests after handover.
With `--import-signed checked`, both processes also require the revision
returned by the imported profile's `describe` command, as the desktop does
for **Scan once**.

## Named album mirrors with an independent source

The album removal fixture exercises an active upload inbox and a separate
folder mapping subdirectories to albums. The comparison with Immich 3.4.2
also uploads an original through an independent inbox while two named
mirrors follow the same asset. Removing one membership must retain its
local recovery file, the other mirror and the inbox's independent original.

For Linux alias cases use a disposable mount namespace with loopback enabled.
The file and directory bind tests introduce the alias while the worker is
checking the removed membership. A permanent ambiguous source must retain
the file without fetching the full original repeatedly.

## Reserved album titles in the library mirror

Use the packaged desktop to open an unnamed bidirectional source against
the isolated Immich 3.4.2 server. A test account contains one photo in
`.ifw-internal-test`, one in another album and one at the library root.
The [GNOME observer](gnome_reserved_albums.py) reads the actual transfer
requests, files and mappings before and after the album title is corrected
and reopens the editor to check all three originals.

```sh
python3 -B tools/rust-qa/prototype/gnome_desktop.py --exe "$bin/immich-folder-watch" \
  --output "$out/gnome-reserved-album" --library-mirror reserved
```

Use `--library-mirror reserved-control` for the older `32bf9ce` package.
The ordinary [worker trial](reserved_album.py) starts with an already
synchronized album, changes its title on the peer, and checks whether
its original file and SQLite row survive the next scan and restart.
Run `python3 -B tools/rust-qa/prototype/reserved_album.py "$bin/immich-folder-watch-worker"`.
Add `--old` for the control. On NTFS, use the
[local Windows procedure](shipping-handover/windows/README.md#downloads-alongside-a-reserved-album-title-on-windows).

The [folder change trial](reserved_album_refresh.py) covers a reserved
title seen only on the second album listing after an unrelated album
creation. A second album claims the old folder name. Check the original
file and directory IDs and the destination album of a pending local upload.
It also corrects two reserved titles at once with one destination occupied.
After the destination is freed, the same watcher must finish both renames
and preserve both originals. Run this trial separately with `--control`
on the intermediate `104e1c5` worker to reproduce the misdirected upload
request and the stalled rename.

The same trial parks one album's original directory outside the mirror and
has another album claim its former name. Verify both pairs of directory
and file IDs and the existing mapping rows. The
[owned directory test](reserved_album_owned.py) replaces a newly created
directory during an incomplete listing. After the user removes the
replacement, verify the worker has relinquished the old lease, Immich has
received zero album deletion requests and the surviving member downloads
under its original album ID.

Run the signed Linux .NET 3.0.4 worker against a fresh mirror to check
reserved components and the native spellings of ordinary album titles.

```sh
python3 -B tools/rust-qa/prototype/shipping_reserved_albums.py "$bin/immich-folder-watch-worker" \
  --sdk artifacts/flatpak-local-2.11.2/sdk \
  --signed-package artifacts/rust/yaml-assessment/startup-language-20261128/first/signed-package
```

## Backslashes in Linux album directories

Use the packaged GNOME desktop with the private Immich 3.4.2 server. Check
that `Family\2026` and `Family_2026` receive different originals of the
same name, and that each local addition reaches the intended album ID.

```sh
python3 -B tools/rust-qa/prototype/gnome_desktop.py --exe "$bin/immich-folder-watch" \
  --output "$out/gnome-album-separators" --library-mirror separators
python3 -B tools/rust-qa/prototype/album_separator.py "$bin/immich-folder-watch-worker" \
  --previous-worker artifacts/rust/prototype/c432f31/extracted/immich-folder-watch-linux-x64/immich-folder-watch-worker
```

The [worker trial](album_separator.py) creates the old directory with the
extracted `c432f31` worker. It compares row IDs, transfer clocks, directory
and file identities, and the original bytes. It also exercises local edits,
an occupied directory and a SQLite writer preventing the move. The
[substitution trial](album_separator_substitution.py) replaces the original
folder with a different same-size photo while the writer is blocked.
The [two-album trial](album_separator_retry.py) changes one Immich title
while the second old directory waits for its destination. Run both with
the same `WORKER --previous-worker PREVIOUS` arguments.
The [bind mount trial](album_separator_mount.py) uses the positional
arguments `WORKER PREVIOUS` and runs both source orders in a private mount
namespace. Use `--library-mirror separators-control` for the
earlier GNOME desktop and `--old` for its worker.

Run [the .NET handover](shipping_album_handover.py) with the same signed
package and SDK paths as the reserved-title trial above. It creates a
shipping profile with both native directories, imports it using the Rust
worker, transfers new photos in each direction and checks a fresh process.
Add `--return-to-shipping` to open a stopped copy of the six mappings with
.NET 3.0.4, receive another original in each album and verify all eight
rows through a fresh shipping process. Use `--control` for the previous
Rust worker.

## Albums sharing a local directory

Run `duplicate_album_titles.py WORKER` on a native x64 filesystem. Two
distinct album IDs claim one subfolder. The fixture checks existing rows
and bytes, an empty mirror, case-only titles, flat-album selection and new
local arrivals. Observe uploads from the root and an independent album
while the conflict persists. A failed membership query pauses those uploads.
The deferred file in the disputed directory can upload after the titles
diverge. Use `--expect-source-refusal` to check the earlier `3983dde` worker.

Use `gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY --duplicate-album-titles isolate`
or prepare local Windows VM media with `windows_media.py --duplicate-album-titles isolate`.
Both trials use Stop and Start in the ordinary editor. The `block` option
checks the earlier behavior. Run `duplicate_album_titles_immich.py WORKER --output NEW_RESULT.json`
against disposable Immich 3.4.2. Run `album_title_ownership.py WORKER` for
the second album listing after an owned album is created and for a local
directory replacement during an unrelated title conflict.

To run the additional C# comparisons against the original worker and its
test fixtures, run the following from the repository root with .NET 10.
The targets file adds the two prototype methods only to this test build.

```sh
dotnet test src/ImmichFolderWatch.Tests.Core/ImmichFolderWatch.Tests.Core.csproj \
  --artifacts-path "$PWD/artifacts/rust/prototype-album-reference" \
  -p:CustomAfterMicrosoftCommonTargets="$PWD/tools/rust-qa/prototype/dotnet/AlbumReference.targets" \
  --filter 'FullyQualifiedName~Sync_AmbiguousAlbumTitlesStillDownloadIndependentOriginals|FullyQualifiedName~Sync_OneFilenameKeepsItsSelectedOriginalAfterRestart'
```

## Different originals sharing a filename

Run `duplicate_names.py WORKER` with the extracted worker and a private
loopback peer. Each camera has distinct original bytes under the same name.
Check both transfer orders, equal or missing dates across pages, a failed
winner, an occupied name and a pre-existing mapping after restart. The case
with different letter casing uses the host filesystem's expected behavior.
Use `--expect-refusal` with the earlier `91b2f5c` worker.

Run `gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY --duplicate-names select`
or prepare local Windows VM media with `windows_media.py --duplicate-names select`
and the matching compiler archives. Both desktop trials use the ordinary
Stop and Start controls. Use `refuse` for the older archive.
Run `duplicate_names_immich.py WORKER --output NEW_RESULT.json` for the
private Immich 3.4.2 trial with three real originals.

## Local mirror deletion with independent upload inboxes

Run `mixed_mode_delete.py WORKER` against the extracted x64 worker.
The cases use a named bidirectional mirror, an upload-new inbox and an
upload-all inbox. They compare SQLite mappings, API requests and the
surviving files across restart. The independent inputs include a pre-existing
file in the upload-new inbox and a completed upload that removed its local copy.
The late-arrival cases change an inbox or a second mirror during the global
album query. Use `--expect-retained` with the older `5c2d535` worker.

On GNOME run `gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY --mixed-mode-delete trash`.
For the local Windows x64 guest, build the test media with
`windows_media.py --mixed-mode-deletion trash` and the matching compiler
archives. Both desktops stop and restart the watcher through the overview.
The Windows fixture also exercises a live NTFS hard link and a junction.

Run `mixed_mode_immich.py WORKER --output NEW_RESULT.json` for the
private Immich 3.4.2 trial. It verifies all four original PNGs through the API.
To reopen the restored three-source checkpoint, run
`mixed_mode_checkpoint.py WORKER --dotnet DOTNET --reader StorageReadback.dll --output NEW_DIRECTORY`
with the qualified .NET runtime and the native shipping reader.

On Linux, `mixed_mode_filesystem.py WORKER copy-during-hash` observes the
first access to a 32 MiB baseline file. It moves a prepared independent copy
into the previously inspected inbox while the comparison is running. Use
`directory-bind` to expose the empty mirror under another selected directory
in a private mount and network namespace. Each trial removes the conflict and
checks the ensuing recoverable trash request.

## Removing a photo from a large Immich album

Run [large_album_unassign.py](large_album_unassign.py) with the extracted
worker. The fixture synchronizes 256 photos, adds the 257th and removes
one membership at the private peer. It checks the recovery file's native
identity, original name, bytes and database row across restart. Separate
cases edit the file before comparison, replace it with an identical copy,
recreate the album under the same name, or remove membership while the
watcher is stopped. A write through an open handle after the comparison
must still reach the original file in recovery.

Use `gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY --large-album-unassign recover`
or add `--large-album-unassign recover` to the [local Windows media builder](windows_media.py)
to exercise Stop and Start from the ordinary desktop. Run
`large_album_unassign_immich.py WORKER --output NEW_RESULT.json` for the
[private Immich server](immich_server.py). It checks the other album and
downloads the server originals again after removing the first and last
memberships. For a comparison with the older `8db87c0` package use
`--expect-tail-preserved` in the worker trials and `preserve` on the desktop.

### Restoring membership before the local move

Run [restored_album_edit.py](restored_album_edit.py) with the extracted
worker on each x64 system. The private peer restores a photo to its
album after the content comparison and before the recovery move.
Use `--control` only with the earlier `b38fec32` worker. It reports both
copies unchanged even after an in-place edit with the original length
and modification time.

On the corrected worker, two new processes must each report the edit
and keep both mappings and the other album's photo. Copy the edit
outside the watch folders and restore the synthetic original bytes
to the same file. Two further starts must complete without transfers.
The unchanged control must succeed immediately. A different file with
the same bytes and time must still trigger a conflict.

## Native filesystem wakeups in the ordinary worker

Run the private worker trial with the helper and worker from the same revision.
It tests existing and newly created subdirectories, file bursts, source filters,
periodic transfers above the native provider limit, explicit Stop and stdin EOF.

```sh
python3 -IB tools/rust-qa/prototype/native_watch.py /path/to/immich-folder-watch-worker
```

On Linux, an isolated UID can exercise inotify even when the desktop account
has exhausted its watch quota. The following variant uses the locally available
pinned x64 Python image. It runs with a read-only root, no capabilities, a
private temporary directory and loopback as its only network interface. The
report records the hashes of the tested executable and both fixture files.

```sh
python3 -IB tools/rust-qa/prototype/native_watch_container.py /path/to/immich-folder-watch-worker
```

If the host already refuses native registration, use `native_watch.py` with
`--expect-no-native` to observe the OS error and a successful periodic transfer
without altering system limits. On the Windows x64 test VM, use
`python -IB native_watch.py immich-folder-watch-worker.exe` with
`worker_flow.py` beside the fixture.

The product uses the [qualified native providers](../../../docs/rust/rw02-watch-events.md)
under [safe-fs](../../../rust/crates/safe-fs/src/watch.rs). Linux binds inotify
to the held root and eligible child directories, then verifies a second
enumeration. Windows binds a dedicated asynchronous handle to the held
root and uses a kernel subtree request. Both send coalesced wakeups to the
ordinary, handle-verified scan. The worker holds at most 16 subscriptions
covering up to 256 registered directories. Extra sources and trees beyond
the Linux registration limit still receive the configured periodic scan.
