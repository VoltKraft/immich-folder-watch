# Resuming a Rust checkpoint in the installed desktop

The ordinary Rust worker uploads one synthetic file, downloads another, trashes the uploaded asset recoverably after local deletion and corrects the surviving download's timestamps. The fixture exports the generation after the date correction. It copies the verified YAML and database into an empty private profile at the installed application's usual location.

Two normal starts and exits of the original 3.0.4 desktop exercise the writable profile. The loopback HTTP fixture introduces one new remote original after stopping Rust. The first desktop must download it exactly once, record its mapping and advance the account clock. Both desktops must inventory the album. The second exit must preserve the first exit's rows and clock. After each exit the shipping readers open copies to check the values. The observer checks the corrected original's native file identity and times, the database file identity, the trash, the local byte witness and the original Rust profile and sealed generations. Only empty or invalid API permission probes may attempt other writes during the two .NET sessions.

## Linux x64

Use the packaged native Rust worker, the storage readback assembly and .NET runtime described in the [storage guide](../../storage/README.md). The [installed apphost trial](../../instance/flatpak-apphost/README.md) describes the release bundle, detached signature and native runtime deployments. Supply a new evidence directory.

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/linux.py "$worker" \
  --dotnet "$dotnet" --reader "$readback" --output "$out"
```

The launcher installs the original Flatpak inside a new user installation with private mount, network and process namespaces, X11 and D-Bus. It verifies the signed OSTree commit, compares the visible window process to the installed apphost and uses the editor's Quit button for each exit. `inputs.json` identifies the release, public key, original prototype executable and fixture source archive. `result.json` contains both process observations, the checked receipts, network requests and SQLite rows. The signing and desktop logs and the final synthetic writable profile are retained alongside the report.

This is a loopback Immich API fixture. The separate [Immich server trial](../immich_server.py) exercises an actual server deployment. The Linux handover uses X11 to identify and quit the original Avalonia editor. The [GNOME test](../gnome_desktop.py) exercises the Rust desktop under Wayland.

### Writable return with an exhausted inotify quota

When the host UID cannot register a native watch, Rust retains the remote
original on an unobserved unlink. Keep that failed run. To exercise the
full deletion and date repair under a separate UID, use a fresh output
directory, the local reviewed Platform and GL pair and the versioned ICU
library alongside its matching data and i18n libraries.

```sh
qa=tools/rust-qa/prototype/shipping-handover
python3 -B "$qa/test_uid_checkpoint.py"
python3 -B "$qa/linux.py" "$worker" --dotnet "$dotnet" --reader "$readback" \
  --local-runtime-update --checkpoint-uid /usr/lib64/libicuuc.so.78 --output "$out"
```

The [optional helper](uid_checkpoint.py) stages copies of the packaged
worker, .NET reader and runtime using the [checkpoint fixture](../checkpoint_container.py).
The pinned local Docker image runs as UID 65532 with one CPU, 650 MiB,
a read-only root, no capabilities, no privilege escalation and loopback
only. The writable test tree lives on tmpfs at `/qa/run`. After Rust exits,
the helper returns a private JSON file with the synthetic donor, witnesses,
receipts and peer history. Keep `checkpoint.json` private with the profile.
The host records its SHA-256 and the staged input hashes in `inputs.json`.

The separate desktop network binds the same loopback port. The helper
checks the account, observed upload and original requests, soft trash,
album, dates and bytes before resuming the fixture. The three exported
generations must match their sealed copies, SQLite rows and .NET readbacks.
The source path and YAML stay unchanged. The surviving original receives
the exact corrected nanosecond timestamp. Both writable starts use the
usual signed Flatpak checks above. Inspect `handover.checkpointTransfer`
and both `handover.shippingSessions` in `result.json`.

This comparison covers a stopped copy between independent filesystems
and HTTP peers. Native file identity is checked within each phase only.
The default command keeps the original single-namespace trial.

### Import the archived signed-worker profiles

Use the [Linux x64 package from 55eead68](../../../../docs/rust/candidate-artifacts.md#linux-x64-at-55eead68)
for the current comparison. Keep [239ac522](../../../../docs/rust/candidate-artifacts.md#linux-x64-at-239ac522)
and `07e3a7ef` for their earlier runs,
`a98ebe9e` for the return-copy checks,
`08551812` for the active directory
recovery checks or `182d21a4` and `a531bdfd` as controls. The worker
digest must match its own `REVISION.txt`. Set `package` to its extracted
directory and `handover` to the verified [x64 report ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733243/artifacts/16635103648).
Both paths must be absolute. Keep the synthetic configuration and database
files private. Use a Linux host with bubblewrap, OSTree, Flatpak and Python.
Run from the repository root. The temporary system installation starts empty.
The [input selection tests](test_archived_import.py) exercise both
recent revision and worker pairs, mismatched inputs and an incorrect
donor archive before the first snapshot is opened.

```sh
subject=x64
qa=tools/rust-qa/prototype/shipping-handover
bwrap --unshare-all --die-with-parent --new-session --clearenv \
  --setenv PATH /usr/bin:/bin --setenv LANG C.UTF-8 --setenv HOME /tmp \
  --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --ro-bind /etc /etc --proc /proc --dev /dev --tmpfs /tmp --tmpfs /run --dir /flatpak-system \
  --ro-bind "$PWD/$qa/archived_import.py" /test.py --ro-bind "$package" /candidate \
  --ro-bind "$handover" /handover.zip --chdir /tmp /bin/bash -ec \
  'ostree --repo=/flatpak-system/repo init --mode=bare-user-only && /usr/bin/python3 -IB /test.py "$1"' check "$subject"
```

For the optional [ARM64 donor](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733243/artifacts/16634319616),
set `subject=arm64` and use that ZIP. The worker remains x64.
The script checks both input hashes and replays five database states in
three fresh homes per state. Before the first reopen, check the exact YAML,
the standalone database hash from the import receipt and all four tables
including row IDs. Reject a leftover journal, WAL or SHM before reading an
immutable database. Compare the displayed account timestamp to the signed
worker's stored value. Repeat after two reopens, confirm the normal profile
selection and refuse a second destination. Check donor inodes, modification
times and hashes after every command.

The archived live database has an upload only in its write-ahead log (WAL).
Its shared-memory index (SHM) is absent. Require refusal with that incomplete
pair. In the positive case SQLite creates the matching index on a separate
scratch copy. The trial supplies this index alongside copies of the original
database and WAL and checks that the worker leaves all three intact.
This is a synthetic import check. Never add, regenerate or remove sidecars
in a user's profile as part of this test.

### Import into a writable GNOME profile and return to .NET

Use the Linux x64 desktop and worker from one extracted Rust package and a fresh output directory.

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/linux.py "$worker" \
  --import-profile "$desktop" --output "$out"
```

The [private Linux round trip](../../../../.github/workflows/rust-linux-import-replay.yaml)
uses this command with `--hosted-runtime` on a disposable Ubuntu runner.
It verifies the archived x64 executable pair from `182d21a4`, the signed
3.0.4 deployment and the pinned Platform and GL extension. The isolated
desktop uses synthetic originals and a loopback HTTP fixture. The compact
receipt records program hashes, starts, mapping counts, import refusals
and directory flush recovery. Raw profiles and logs stay on the runner.
This trial uses the portable Rust application and an exported copy for
the return to .NET. A signed in-place Flatpak upgrade is a separate trial.

Add `--import-file-logs` to configure the original Flatpak with a relative
`logs` folder. The signed .NET desktop creates the day's file before the
switch. After two Rust GUI launches, compare that file's bytes and inode,
the separate Rust log for the same day and the worker's resolved directory.
Check that each desktop recorded its own upload once with the source path
and asset ID. The Rust log reader must also return its new upload after restart.

Add `--ordinary-launch` to open the imported copy without a profile
argument. The fixture starts the packaged GNOME editor in the foreground
and in the background. Its worker must hold the imported SQLite file, and
secondary launches must reach that same process. The fixture enables login
in the editor and parses the generated XDG desktop entry. It uses that entry
with the stopped profile temporarily moved, checks that a queued worker
rejects a substitute at the same path and retries after restoring the original.
It also exercises a malformed claim with a separate default profile already present.

Add `--guided-import` to perform the initial handover through the foreground
editor. The GNOME observer reads both displayed paths and confirms a refusal
while the signed Flatpak is installed. After uninstall it closes the offer,
replaces the proposed donor YAML with a byte-identical file at confirmation,
and occupies the displayed destination before another confirmation. It checks
that each refusal preserves the original and the occupied name. It then
confirms a new suggestion and reads the original clock in the same process.
The observer uses the private Mutter screen capture and virtual pointer to
locate the visible dialog and match its accessible controls. It focuses an
empty part of that dialog, then verifies that the target button visibly
responds to the pointer before clicking it. It dismisses the GNOME overview
with Escape when needed.
The confirm receipt records whether Quit and path review worked directly
or needed the compositor's Alt+F4 and a fresh launch.

In another disposable account the test interrupts the worker after it writes
the import registration and before it publishes the copy. It checks missing,
edited and unrelated SQLite files, restores the original and chooses **Finish
import** while a separate profile is open. To repeat this case with an actual
older receipt, also pass `--legacy-stage-worker` and the path to the
`immich-folder-watch-worker` from the `52b44ec` Linux x64 package. The launcher
verifies that worker's digest. Both generations must preserve the donor and
return the same validated staging directory and account clock.

In the private installation the signed 3.0.4 desktop receives synthetic settings with a relative media path and uploads the first photo. The Rust worker must refuse the import while the Flatpak runs and after Quit while it remains installed. The fixture then uninstalls the Flatpak with its data retained. The ordinary `import-legacy` command copies the settings and database into one fresh destination. The observer compares the original YAML bytes, all four SQLite tables and the saved transfer time. It returns the published directory to its recorded staging name to reproduce an interrupted rename. A retry must preserve an occupied destination and publish the original staged directory once the destination is free. Repeating the command must reopen the same profile. A second destination must be refused.

The ordinary Rust desktop opens the imported profile under GNOME Wayland, automatically starts its watcher, uploads a second photo and quits through the visible editor. A second launch checks that both files are already synchronized. A later import request must preserve the new rows. With both desktops closed, the fixture exports the post-transfer checkpoint, retains the original .NET profile separately and places the exported pair at the installed application's usual location. It reinstalls the signed Flatpak, checks that the imported Rust worker refuses a scan and reopens the checkpoint in .NET. Both media files remain present. The peer must have received exactly one upload per photo across the complete switch and return.

While the returning .NET desktop still runs, the fixture uninstalls its Flatpak. It launches Rust with a separate XDG runtime whose `flatpak ps` inventory is empty. The running .NET desktop must still block the Rust scan. After the desktop quits, the replaced source generation must also block that scan. `inputs.json` identifies both Rust executables, the signed release and the test sources. `result.json` records the installed apphost, both GNOME processes and their watchers, the database rows and the recovery receipt. The protected original and the returned shipping generation are under `run/retired-source` and `run/resumed-profile`.

The import trial also runs a second copy of the retired donor in a private
home. A test-only shared library returns an I/O error when the packaged worker
flushes one selected directory. It checks refusal at creation of the registry,
publication of the claim, its retry, the final rename, the import retry with
a visible destination, and an ordinary desktop profile read. Once writes
succeed again, the original directory identity and claim must match. See the
[cold-boot trial](powercut-linux/README.md) for the corresponding guest stops.

### Prepare the .NET return in the GNOME editor

Add `--desktop-export --ordinary-launch --import-file-logs` to the Linux
import trial above. The open Rust editor cancels the first confirmation.
It then attempts a final upload while the private server refuses that
original. Check the visible failure, empty set of new return directories,
previous mapping count and account clock. Allow the same original, repeat
from Settings and compare the displayed directory with the sealed YAML
and snapshot. Reload the settings and check that the old export instructions
disappear. The reinstalled signed Flatpak consumes this pair and uploads
one further photo. Compare its rows with the Rust export and verify the
original donor, including its previously written .NET log.

Run the [pending-upload trial](../dotnet_export_queue.py) with
`python3 -B tools/rust-qa/prototype/dotnet_export_queue.py WORKER --output RESULT.json`.
It replaces the stopped upload-new source with an empty directory after a
refused transfer. An ordinary scan can see zero files there. The export
must still report the pending original. After the source returns, compare
the single accepted upload and its clock with the published SQLite copy.

### Import an updated .NET profile on GNOME

Use the packaged desktop and worker from one Linux x64 archive. Set `out`
to a fresh directory. This variation makes the returning signed 3.0.4 desktop
upload a third photo before its second retirement.

```sh
qa=tools/rust-qa/prototype/shipping-handover
python3 -B "$qa/linux.py" "$worker" --import-profile "$desktop" \
  --ordinary-launch --guided-import --repeat-import updated --output "$out"
```

The first Rust desktop enables login through Settings, verifies the generated
XDG entry and disables it before returning to .NET. On the second handover the
ordinary foreground launcher shows the donor, previous Rust location and new
destination. Quitting preserves the first registration and leaves the new
destination free. Before confirmation, create a private empty
`ifw-import-42-314` alongside the destination to simulate a stop before
the first receipt. Check the exact path and recovery advice in the editor.
Quit without a watcher and move the directory outside the data folder.
Verify that its inode survives through the next two launches.
Explicit confirmation opens the reviewed generation with the
three stored asset IDs and the clock from .NET. Rust uploads only the fourth
arrival. A fresh ordinary launch reports four unchanged and the new clock.
The observer compares all four multipart bodies with the original files.
It checks the contents and inodes of every file in the former Rust directory
and verifies the single additional retirement marker against the new linked
registration. Replaying the saved login command for the former directory
must show its retirement and leave the watcher stopped.

The observer restores the actual first desktop entry at its former XDG path.
In Settings it cancels removal, substitutes an identical file with a different
inode during confirmation, and then substitutes an independent command. It
checks the preserved files and reopens Settings with the independent command
present. After fresh consent removes the restored entry, the observer enables
the new login setting and runs the command read from that entry. Foreground
activation must reopen the new profile with the original watcher and four
unchanged photos. The results are in `importProfile.repeatImport.retiredLogin`.

Omit `--guided-import` to perform the first import through the worker and
exercise the same second switch. With the original `84103aa` pair, select
`--repeat-import blocked-control` to reproduce the prior visible refusal
after the third photo. The GNOME observations, returned .NET rows, new Rust
rows and upload digests are recorded in `result.json` under `importProfile`.

The Linux worker fixture checks that an explicit profile cannot create a
child inside a registered import. It moves the import back to its recorded
staging name to simulate an interruption before publication. While the
registration still exists, neither the missing destination nor the staging
directory may accept an independent child profile. An ordinary sibling must
open, and confirming the offer must publish the original staged directory.

The `manualImport` case starts with a link at `~/.local`. Direct import
must reject the redirected registry without populating either destination.
After the test removes that link, the same command must create the missing
registry directories and reopen exactly one copy on retry. The chosen copy
sits inside a previously initialized independent profile. Opening the parent
again must return its original revision.

With `--flush-probe`, six separate fresh homes start without `~/.local/share`
or the custom `$HOME/private/missing/nested/data` directory. For each of the
six missing path components the observer returns an I/O error when the
worker flushes its parent after creating the child. Two fresh confirmations
must fail, including the retry with the child already visible. The donor
must stay unchanged and the registry must have no claim. A new offer must
succeed after the fault is removed. Check all six entries in `parentFlushes`
for two refusals and a successful retry.

At the retirement barrier, also check an empty replacement for `active`
and a copy without the retirement record. Neither may free the staging
or destination name. With the copy in place, request another offer and
replay the original confirmation issued before interruption. Both must
fail without changing either profile. Occupy the first suggested name
and check that the next suggestion cannot start a second import. Restore
the original directory and resume in the same profile.
New import receipts bind the active directory identity as well as the
root. To include an earlier receipt, mount the original `448d53b9` worker
read-only as `/previous` and add `--upgrade-from /previous` to the
`--flush-probe` command below. Verify the retained selection and both
generations in `olderReceipt`.

Also bind the verified Linux x64 worker from `0bbaf0d7` read-only as
`/root-only` and add `--root-only-from /root-only`. Interrupt a third
import, set aside the first registration and verify `rootOnlyReceipt`
with both local records and each record on its own. Restore the first
registration before resuming the original stage. With the registration
intact and the stage temporarily offline, damage each local record in
turn. Check that the other record still protects both paths.

Check `firstUnregisteredCopyPreserved` for the first import with the
claim set aside. In `unregisteredStage`, interrupt a third import before
the first receipt and after a parent directory flush failure. Remove
the first registration temporarily in both cases. Neither the destination
nor the copy may admit a child profile. Restore the original registration,
preserve the staged directory and review a new offer.
An inaccessible link must give no advice to move it. Searches for an
unregistered copy cover the previous and proposed parent directories.
If the data location changed again, check the earlier location separately.

Before retiring the old writer the worker saves `pending-successor-v1.json`
beside `active`. The receipt binds the active directory identity and
the exact staged successor. Fail the parent directory flush twice.
The resume offer must still point to one stage after changing
`XDG_DATA_HOME`. Refuse an earlier offer issued for either data home.
Check the stage and reservation identities across both attempts.
Only a matching retirement record in `active` permits login retirement.
Move both `active` and the prepared copy aside while keeping the root
receipt. The worker must refuse a new child in either reserved path.
That receipt alone must never authorize the switch.

The worker also saves the same reservation in the registration directory
under `pending-v1`, keyed by the previous selection. Before staging,
fail the parent flush twice and check the manual import's parent identity
and settings. After staging, interrupt the new reservation flush twice.
Check the stage identity on both retries. With the whole previous root and
the stage set aside together, neither path may admit a child profile,
media source or log directory. Repeat through an alias after changing
the data home. Keep an independent numbered sibling usable and skip
the retained profile's name when suggesting the next destination.
This additional record excludes paths. Selection still requires the
previous root, its original active directory and the retirement record.
On the guided second import, compare `indexBefore` and `indexAfter`
across restart on GNOME and Windows. Verify the filename against the
old selection and the digest against the independently reconstructed
root reservation. Both directory and file IDs must survive. Keep
`0bbaf0d7` as the root-only comparison for each platform.

On the stopped synthetic pair, temporarily move the predecessor,
destination and published registry link aside on the same volume.
Repeat with the original registration also offline. The remaining
index entry must prevent a fresh offer and a child under either
reserved path in both states. Restore the original IDs before
reopening the editor. This simulates unavailable paths after a
completed switch. The separate flush tests interrupt a live switch.

To simulate an older interruption followed by an in-place restore,
temporarily set aside all three records while retaining the stage and
the original directory identities. A matching stage in the previous
or proposed parent must prevent another offer, confirmation or child
profile. Restore both records and confirm the original resume offer.

Before any import, the `ordinaryBootstrap` case creates an independent
profile at `$HOME/first/data/profile`. Flushing `first` fails twice after
`data` appears. The worker must leave the profile marker unpublished
until the fault is removed. Next, fail the profile directory flush after
`prototype-v1` appears. The original process and a second process must both
refuse admission. Check `markerFlushRefusals` and the identities, times
and contents after a successful retry. Reopening the established profile
with only the earlier grandparent fault enabled must still succeed.

The fixture also injects errors during a later handover while flushing the
retirement directory, registry directory or destination directory.
After retirement, even before the registry links to the successor, trying
to create a child profile inside the pending destination or stage must fail
without changing the home directory or the resume offer.
Temporarily move the previous `backups` and `active` directories one at a
time. Check both direct paths and an alias with another data home. The
pending destination must remain unavailable as a profile, media source or
log location. Reopen an unrelated profile and save sources with 4,097 files
and three folders of 2,000 files each. Run [profile_media.py](../profile_media.py)
to check that a later claim on the external log path leaves the original
file unchanged and records the error and shutdown in the private log.
To check durable recovery with the packaged worker,
compile the adjacent observer and keep the JSON output. Both worker
fixtures require `flatpak` and `ostree` in the isolated namespace. Initialize
a fresh, empty system repository inside the fixture so Flatpak 1.16.6
can enumerate installed applications before the import offer.

```sh
checks=$(mktemp -d)
cc -shared -fPIC -Wall -Wextra -Werror -o "$checks/import-flush.so" "$qa/import_flush.c"
bwrap --unshare-all --die-with-parent --ro-bind /usr /usr \
  --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --ro-bind /etc /etc --proc /proc --dev /dev --tmpfs /tmp \
  --ro-bind "$worker" /worker --ro-bind "$qa/successor_worker.py" /fixture.py \
  --ro-bind "$checks/import-flush.so" /probe.so --chdir /tmp \
  python3 -IB /fixture.py /worker --flush-probe /probe.so \
  > "$checks/successor-flush.json"
```

To check a newer .NET database that has committed changes only in its WAL,
run the same packaged worker with the Linux fixture from the C# reader.
The fixture updates one row in each of the four tables twice. The second
commit occurs after the worker has displayed its import offer. That offer
must be refused. After fresh confirmation, the successor must contain the
latest rows and the former Rust profile must retain the first generation.

```sh
bwrap --unshare-all --die-with-parent --clearenv --setenv PATH /usr/bin \
  --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --ro-bind /etc /etc --proc /proc --dev /dev --tmpfs /tmp --ro-bind "$worker" /worker \
  --ro-bind "$qa/successor_wal.py" /fixture.py \
  --ro-bind rust/tests/fixtures/legacy/linux/sqlite/sensitive.sql /donor.sql \
  --chdir /tmp python3 -IB /fixture.py /worker /donor.sql > "$checks/successor-wal.json"
```

#### Lose the first registration during an upload

Use the worker from `63f54660` with `--control` after the worker argument
to test for two competing writers. Run the following command separately
with the corrected package. Only the original request receives an
acknowledgement. The synthetic server waits until the checks finish.

```sh
bwrap --unshare-all --die-with-parent --clearenv --setenv PATH /usr/bin \
  --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --ro-bind /etc /etc --proc /proc --dev /dev --tmpfs /tmp --ro-bind "$worker" /worker \
  --ro-bind "$qa/first_claim.py" /fixture.py --ro-bind "$qa/../connection_stop.py" /connection_stop.py \
  --ro-bind "$qa/../connection_status.py" /connection_status.py --chdir /tmp \
  python3 -IB /fixture.py /worker > "$checks/first-claim.json"
```

Run the same command with `--case reserved --control` on `b97c7ae0`.
The original worker accepts a manual destination named `ifw-import-42-314`
but refuses the next import in both data homes. On the replacement use
`--case reserved` to check refusal before creating the registry and
to confirm the ordinary name `ifw-import-42-summer` still works. Then
add `--ro-bind "$older" /older` before the Python command with the
verified older worker. Pass `--case reserved --stage-from /older` to
open an existing profile under the reserved name. Require both offers,
the second import, its ordinary restart and the third offer. A copied
directory at the old name must block the offer before and after retirement.

During first publication the worker persists `first-import-v1.json`
beside `installed-profile-v1.json` before renaming the verified stage.
The extra record can only block a conflicting selection. An older
profile with only the original registration must still open. With the
original missing, check the normal and background launches, a fresh
offer, a child profile and another import. Change the data home and
repeat while the second record remains. With both records unavailable,
keep the published directory in the same data home. Restore the original
registration, release the upload and verify one saved mapping, its
account time and an unchanged original on restart.

Run the same command with `--case manual --control` after `/worker`
on the [9c2f5565 package](../../../../docs/rust/candidate-artifacts.md).
This first copy has a custom name. Temporarily moving both records
reproduces the loss of the single registration used by older imports.
Repeat with `--case manual` on the replacement. While the server holds
the first body, check the normal and alternate data homes. After stopping
the writer, check the original parent again with both records absent.
The imported directory must still prevent a second first import.

Use `--case crowded --control` at `9c2f5565` and `--case crowded` on
the replacement. A refused import at an occupied destination leaves
an empty registry. Check ordinary launch, background selection, the
default editor profile and a new independent profile beside 4,097 files.
Preserve the donor, the default profile and all unrelated files.

Use `--case repeat --control` on the same package and `--case repeat`
on the replacement. Start with a completed first import and put 4,097
unrelated files beside it. Reopen that profile, change the language in
the .NET donor and request another import. Compare a new profile in
the same parent with one in a different data home. After confirmation,
check both launch paths and the retained files and identities in the
first profile. The interrupted import trial still requires refusal of
an independent suggested name when its fence is unavailable and the
parent exceeds the enumeration limit.

The `successor_worker.py` trial also covers two failed directory flushes
for this extra record. Check `interruptedManual` and `interruptedDefault`
for a private stage before either record exists. Both tests must retain
the stage, refuse another profile at the destination and accept an
unrelated sibling before resuming the original registration.

#### When the system Flatpak runtime has advanced

On a Linux x64 host with a configured system Flathub remote, the following
commands obtain both reviewed public commits in a new private installation.
Run from the repository root. The helper verifies the Flathub summary and
commit, deploys the exact historical commit and records the independent
OSTree signature and metadata digest for each runtime.

```sh
cache=$(mktemp -d)
PYTHONPATH=tools/rust-qa/portal-dialog:tools/RustCompatibilityOracle/installed/launch \
  python3 -B - "$cache" <<'PY'
from pathlib import Path
import subprocess
import sys
from graphics import pinned_extension
from hosted_runtime import environment, install_signed_ref
from runtime_pin import BRANCH, COMMITS, PLATFORM

cache = Path(sys.argv[1]).resolve()
env = environment(cache)
for key in ('HOME', 'FLATPAK_USER_DIR', 'FLATPAK_SYSTEM_DIR', 'XDG_CONFIG_HOME',
            'XDG_DATA_HOME', 'XDG_RUNTIME_DIR', 'XDG_CACHE_HOME', 'GNUPGHOME'):
    Path(env[key]).mkdir(mode=0o700)
subprocess.run(['flatpak', '--user', 'remote-add',
                '--gpg-import=/var/lib/flatpak/repo/flathub.trustedkeys.gpg',
                'flathub', 'https://dl.flathub.org/repo/'], env=env, check=True)
gl = pinned_extension()
install_signed_ref(cache, f'runtime/{PLATFORM}/x86_64/{BRANCH}', COMMITS['x86_64'],
                   'platform-signature.txt', 'platform-verified.json')
install_signed_ref(cache, gl['ref'], gl['commit'], 'graphics-signature.txt', 'graphics-verified.json')
PY
```

Set `package` to the absolute path of the extracted product directory and
`evidence` to an existing absolute output parent. The private mount namespace
exposes the two verified branches at the paths the offline fixture expects.
The inner launcher supplies a private network, home, D-Bus and desktop.

```sh
qa=tools/rust-qa/prototype/shipping-handover
platform=runtime/org.freedesktop.Platform/x86_64/26.08
graphics=runtime/org.freedesktop.Platform.GL.default/x86_64/26.08
bwrap --unshare-user --unshare-pid --die-with-parent --ro-bind / / \
  --dev-bind /dev /dev --proc /proc --tmpfs /tmp \
  --ro-bind "$package" "$package" --bind "$evidence" "$evidence" \
  --ro-bind "$cache/flatpak/$platform" "/var/lib/flatpak/$platform" \
  --ro-bind "$cache/flatpak/$graphics" "/var/lib/flatpak/$graphics" \
  -- python3 -B "$qa/linux.py" "$package/immich-folder-watch-worker" \
  --import-profile "$package/immich-folder-watch" --ordinary-launch --guided-import \
  --repeat-import updated --output "$evidence/gnome-guided-second-import"
```

### Switching a running Flatpak deployment

Use `linux.py WORKER --installed-flatpak BUNDLE --output NEW_DIRECTORY`
to update the signed deployment to the complete local Rust Flatpak in a
private installation. The fixture checks the installed executable hashes,
the original signed app's deployment lock and the retained database. It
then restores the signed commit and verifies its next upload against a
loopback API peer. The package and worker must share the same build receipt.

Pass `--guarded-flatpak-updater /absolute/path/to/immich-folder-watch-flatpak-upgrade`
to exercise the host command against the 3.0.4 deployment and the private
`4a6d0d9` bundle. The command runs as UID 1000 inside a user namespace.
The trial checks refusal while the original editor is open. An OSTree
maintenance lock holds the subsequent real transaction pending while two
independent login runtimes try to launch the predecessor. After the update,
the fixture repeats the command, opens the installed Rust editor under GNOME
and reopens the original profile with the restored .NET package.

Run the same trial in a second output directory with
`--signed-origin-summary /absolute/path/to/3.0.4.summary` to check the
shipping origin's refusal of the unsigned candidate. Supply the published
`repo/summary` and its adjacent `.sig` from the
[project Flatpak repository](https://voltkraft.github.io/immich-folder-watch/).
The isolated remote verifies the summary and the original commit with the
shipping public key. The test checks the unchanged keyring, verification
settings, deployed files and donor before the original .NET editor reopens
its mappings and uploads a second photo.

For the positive signed update, use a fresh output directory and pass
`--signed-origin-update` with `--guarded-flatpak-updater`. The offline
GNOME fixture creates a temporary signing key inside its private namespace
and signs the original and candidate commit for its own per-user remote.
It independently verifies the original shipping signature and apphost.
The host command `immich-folder-watch-flatpak-upgrade --from-origin`
reads the installed origin and its public keyring, requires GPG verification
of both commit and summary, and pulls the app ref's metadata into a fresh
temporary repository. It requires the signed ref to select the pinned Rust
commit. Flatpak then performs a per-user update to that commit, with
`--no-deps --no-related`, while the updater holds the old deployment lock.
The test checks refusal of stale refs, an unsigned commit, a commit signed
only by a different key, a missing summary signature and disabled
verification. It repeats the successful
command under an exclusive maintenance lock, changes the signed ref and
checks the refusal with the Rust commit already installed. Finally it opens
the Rust editor and restores the .NET editor with the original profile.
The candidate receives only a temporary test signature in this procedure.

For the installed watcher handover, pass `--installed-profile-copy` with
`--signed-origin-update`, the matching `--installed-flatpak` and the
`--guarded-flatpak-updater` built for that bundle. The test creates a
second private installation of the signed 3.0.4 application with the same
app ID, user data and media grant. Its independently deployed `.ref` has
a different inode. The host command must refuse an active old editor.
After confirmation, the original YAML inode remains in the donor directory
as `ifw-retired-config-v1`. The directory `config.yaml` holds the host receipts.

The GNOME editor imports into its own Flatpak data directory and uploads B
after the signed editor uploaded A. A new `flatpak run` must select the same
profile without arguments. The observer identifies both running editors
and workers by executable, PID, deployment commit and transfer history.
While the second watcher runs, the test attempts to restore the original
and opens the old desktop from the separate installation. The local API
peer, the donor files and the saved asset IDs identify repeated transfers
or writes to the original database.

After Rust quits, the test exports A and B, verifies the explicitly
restored original donor, keeps that donor and gives the signed .NET
desktop the verified export. That desktop must read the exact Rust account
time, upload C and retain all three mappings on its next ordinary start.
The isolated user's Flatpak overrides grant access only to the fixture's
media directory for this test.

On the last signed start of both installed-copy trials, wait for the
upload permission check and collect the request list through Quit.
`lastSignedUploadProbe` must identify exactly one empty 84-byte .NET
multipart envelope and HTTP 400. The observer compares the quoted UUID
boundary with both delimiters and checks the length and line endings.
It records only the classification, byte count and status. Missing,
extra or malformed requests fail the check. The ordinary peer still
receives every request and counts all original bytes. Compare the
unchanged upload list and database after Quit. Earlier reports recorded
method, path and status only and cannot establish the exact request body.
Run `python3 -B test_signed_restart.py` from this directory for the
in-memory controls, including a real file part and an unrelated peer.

For the December 7 native run, the app came from `a75c82dc` and the
Ubuntu host executable from `418e5113`. Both installed GNOME starts read
the public certificate store in the Flatpak runtime. The signed .NET
session after the return read the two mappings and exact account time
before adding the third photo. The local receipt is
`artifacts/rust/prototype/a75c82d/checks/installed-handover-2/result.json`
with SHA-256 `bff3f503600f02a548b18cde1b1cd5a4ca4723057a1b95b2f1a0793121c4e943`.

Use `linux.py WORKER --retired-yaml-control --output NEW_DIRECTORY` for the
independent signed-desktop control. This keeps a valid draft open during a
fixture-controlled YAML rename so that **Save and Apply** reaches the real
.NET file writer. The footer image and native receipt record the refusal.
A later cold start with the reserved name checks the SQLite bytes, YAML
inode, saved mappings and upload count again.

### Update the installed Rust profile a second time

For the [current private comparison](../../../../docs/rust/candidate-checks.md#signed-update-at-e2845a6c),
use the signed .NET 3.0.4 fixture and two separate private origins.
First run the direct import with the current worker, bundle and host.
In the same shell as the linked procedure, use `revision`, `worker`, `bundle`,
`next_host` and `results` from that page. Add `--local-runtime-update`
to each run if using the reviewed December 2 Platform and GL pair.

```bash
handover=tools/rust-qa/prototype/shipping-handover
python3 -B "$handover/linux.py" "$worker" \
  --installed-flatpak "$bundle" --guarded-flatpak-updater "$next_host" \
  --signed-origin-update --installed-profile-copy --output "$results/direct"
python3 -B "$handover/installed_receipt.py" --revision "$revision" "$results/direct"
```

Expect three distinct uploads, the last in the signed application.
For the adjacent update set `first_worker` and `first_bundle` to the
[extracted predecessor](../../../../docs/rust/candidate-artifacts.md#wix-database-at-6860e960)
at `6860e960`. Set `first_host` to its helper from `502e6057`.
Use the original `e2845a6c` Flatpak as `bundle` and its separate helper
from `43062a49` as `next_host`. Run the successor command on the linked page with
those inputs. Then run
`python3 -B "$handover/installed_receipt.py" --revision "$revision" --upgrade "$results/installed"`.
Require the interruption, recovery and four distinct uploads described
below. Neither run has been performed locally for this pair.

Keep both JSON reports from each run. Replay checks all six signed desktop
exits, the seven origin refusals, the writer locks and the final permission
probe against the request log. The upgrade also checks the signer, interrupted
deployment and restored writer grant. Preserve incomplete reports and repeat
the trial in a fresh directory if a required observation is missing.

On hosts that deny access to the running editor's or worker's executable,
the updater can refuse restoration before it checks the profile lock.
For that result, require the exact process ID from the second installed
session and independent permission denials for both executable links
under the updater's namespace setup. Check that the marker is busy.
After Quit, hold a separate shared lock on the marker and require the
specific profile-in-use refusal. This separate control leaves the
original live refusal intact. Earlier reports still require a live
profile-in-use refusal.

To check login startup of an imported profile with the `1311dc8c` desktop,
pass its bundle as `--installed-profile-successor` and add
`--check-registered-login`. Provide the `d26da4a7` or later compatible
host helper. The observer enables login in the editor, invokes the GNOME
entry twice and checks the imported selection, database identity and the
next upload before returning the profile to the shipping desktop.

To update across an interrupted intermediate release, pass the `f0659bae`
bundle as the successor and the `1311dc8c` bundle as
`--advance-during-update`. The private origin advances after the first
installer exits. The observer withholds and restores the intermediate
commit signature, then checks the recovered grant and the final installation.
Hosts using the signed December 2 x64 runtime can pass
`--local-runtime-update` to select that Platform and GL pair.

With the `13e470e9` host or a compatible successor, add
`--unused-target-updater "$d26da4a7_host"` to stop the earlier host
immediately after it recorded the original deployment for the final update.
The origin then advertises the intermediate release. The observer checks
the old host's refusal when the final version returns, recovery with the
current host, and preservation of the unused record and its file identity.

Start with the `a75c82dc` Flatpak and its `418e5113` host executable.
Pass the later same-ID bundle and its own host executable in addition to
the ordinary installed-copy options.

```sh
python3 tools/rust-qa/prototype/shipping-handover/linux.py "$first_worker" \
  --installed-flatpak "$first_bundle" --guarded-flatpak-updater "$first_host" \
  --signed-origin-update --installed-profile-copy \
  --installed-profile-successor "$next_bundle" --profile-successor-updater "$next_host" \
  --output "$new_directory"
```

The private signing key and origin are the same for both updates in this
run. The signed .NET desktop uploads A and the first Rust installation
uploads B. The second update must wait for the first Rust watcher to
quit. The observer stops its own host process while the authenticated
Flatpak installer completes. A scan on the newly installed package must
refuse to write until repeating the host command confirms the update.
The new desktop uploads C in the same profile and reopens its saved
mapping and account time. An independent installation of the previous
Rust worker then attempts a scan while all new watchers are stopped.
The final .NET desktop receives the verified export and uploads D.

The December 7 run used successor `f0659bae` and Ubuntu host `3ec1f6a7`.
All four uploads retained distinct IDs across six signed .NET sessions
and four installed Rust sessions. The local receipt is
`artifacts/rust/prototype/f0659ba/checks/installed-rust-update-1/result.json`
with SHA-256 `a1103c5d77dc858fdfb03c7819f514b6672a8cb103a0f739e9bd4d485f0f5e29`.

Add `--portable-after-update` to uninstall the updated Flatpak while keeping
its data and confirm the import with the portable worker. Place the matching
portable editor alongside the worker. Two GNOME sessions upload one new
original and reopen its mapping. The worker exports the verified pair for
the signed desktop, which must retain both mappings and upload a third photo.

To follow the shipping-created database through both the update and the return to 3.0.4, use the [same-profile procedure](same-profile.md). It checks the second transfer in the returned WAL.

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/linux.py "$worker" \
  --deployment-switch --output "$out"
```

This Linux x64 test imports and authenticates the original 3.0.4 app, then exports the packaged Rust worker as a test-only successor with the same Flatpak ID, architecture and branch in a private offline repository. The new deployment runs the normal `describe` command against separate private settings. The running old desktop synchronizes two different local originals against the loopback peer and writes their mappings before and after the update.

The observer opens the predecessor's `files/.ref` before switching the active deployment. A separate process with UID/GID 1000, zero effective and permitted capabilities and `NoNewPrivs` reopens the retained descriptor and requests a whole-file OFD write lock. The two orders use the same executable pair.

1. With 3.0.4 running, its sandbox holds a read lock on the predecessor. After the update the successor's marker accepts an exclusive lock. The original marker continues to report the old sandbox PID, and the old desktop uploads a second original after the Rust worker has started.
2. With 3.0.4 stopped, the observer's exclusive lock on the predecessor blocks both ordinary starts from different runtime paths. After redeploying the same signed commit, the observer opens the newly installed marker and retains its lock across the update and Rust start. A second exclusive request succeeds only after the first lock is released.

The run for Rust `0184a23` and Flatpak 1.18.6 is stored in `artifacts/rust/prototype/0184a23/deployment-switch-final/`. The SHA-256 of `result.json` covering both orders is `52288c075469feed2e51c4f9838e8300701a51185bcfe7a4e795c7b91cf5d5f3`. The exact test sources in `source.zip` have SHA-256 `11b12e745ef2ffd50b97571e15d1d22555e3a131ff5d36b49337298cd375e428`.

The evidence covers one owner-writable private installation. Flatpak creates a fresh `.ref` for each checkout and passes it to Bubblewrap before the application command. Its installation-level `lock` serializes deployment changes and its separate `repo-lock` protects repository objects. Admission to a shared writable profile additionally requires a trusted predecessor descriptor, coordination of subsequent repair and rollback operations and exclusion of legacy writers from other installations or launch paths. A system-owned deployment needs an owner with permission to open its marker for writing. [Flatpak deployment implementation](https://github.com/flatpak/flatpak/blob/1.18.6/common/flatpak-dir.c) · [Flatpak launch implementation](https://github.com/flatpak/flatpak/blob/1.18.6/common/flatpak-run.c) · [Bubblewrap lock implementation](https://github.com/containers/bubblewrap/blob/main/bubblewrap.c)

## Timing the released desktop's album polling

Run the signed original Flatpak with a synthetic sync mirror and a separate
upload inbox in the private Linux fixture. The test refuses Socket.IO,
adds a server original only after the initial album query and observes
when the desktop pulls it. A new local photo remains queued during this
pull and reaches the peer on normal Quit. The observer checks both original
byte streams and the two saved database IDs.

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/linux.py "$worker" \
  --album-poll --output "$out"
```

## Windows x64

The [Windows VM procedure](windows/README.md) exercises the same checkpoint with the original installed WPF application on the disposable console.
