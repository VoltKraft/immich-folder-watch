# Resume a Rust checkpoint with the installed WPF desktop

Run this trial on the [disposable Windows x64 guest](../../../windows-local/README.md).
Use a new OS and UEFI overlay of the offline Server 2025 test installation, its
standard `ifw-test` console account and the single 2048 MiB guest slot.
Stage the release's original 3.0.4 x64 MSI as `shipping.msi` alongside
[install.ps1](install.ps1) on a read-only DVD. Run that script from the VM's
administrator console. It verifies the release asset hash, invokes Windows
Installer, checks the installed executable and returns the installation
receipt on COM1. Sign out of the administrator session.

For the standard user's test DVD, supply the previously verified checkpoint
input directory (with `inputs.json` and `inputs.iso`), the original Windows
x64 PowerShell 7.7.0 ZIP, and a new output directory.

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/windows/disc.py \
  "$checkpoint_inputs" "$powershell_zip" "$new_disc"
```

To reuse the same shipping readers with a newer Rust build, also pass
`--worker "$worker_compiler_zip" --worker-sha256 "$artifact_digest" --revision "$git_commit"`.
The disc builder verifies the newer executable against its native compiler receipt.

On the standard user's console, insert the new read-only DVD and run its
`run.cmd`. The trial requires an absent default application folder, the original
installed image and both writers stopped. The [shared trial](../handover.py)
reopens the packaged worker's recovered configuration and SQLite database in
the installed desktop. The Windows launcher checks the real profile location,
selects Quit from each process's own tray menu and waits for normal exit.
Both native process identities, Quit receipts, database generations and the
installed profile after shutdown are included in the guest evidence ZIP.
The isolated profile moves to this evidence directory after the writers exit.

On COM1, collect the `IFW-PROTOTYPE` JSON record whose file hashes match the
DVD manifest. Decode `result.evidenceZip`, verify its SHA-256 against
`result.evidenceSha256`, and inspect `result.json` in the returned archive.
Shut the VM down and verify that its QEMU process has released the guest slot.

Place the decoded ZIP and the JSON receipt (without the base64 field) beside
the disc as `guest-evidence.zip` and `guest.json`. Replay the retained WPF
receipts, final SQLite rows, original media bytes and the donor hashes on the host.

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/windows/verify.py "$new_disc"
```

## Remote file dates on NTFS

Use [remote_time.py](remote_time.py) with the original 3.0.4 x64 MSI,
its install/repair evidence ZIP, the Windows x64 .NET 10.0.12 runtime ZIP
and SDK 10.0.401. Prepare fresh read-only inputs on the host:

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/windows/remote_time.py prepare \
  --msi "$msi" --evidence "$install_evidence" --runtime "$windows_runtime" \
  --sdk "$sdk" --output "$shipping_inputs"
```

In the offline x64 guest, run the observer with the prepared directory,
the unpacked Rust worker and the shared `remote_timestamps.py`,
`download_order.py` and `sync_flow.py` fixtures on its test medium:

```powershell
python.exe -B remote_time.py run .\immich-folder-watch-worker.exe --shipping .\shipping
```

The observer uses the Windows Central European time zone in the disposable
guest. It compares seven originals through a second launch of each worker
and reads both NTFS time attributes with `GetFileTime`. Add `--old` for
the previous Rust worker at `8d415dc`. To test the same files through an
upgrade, pass the corrected worker as the executable and supply
`--upgrade-from .\previous\immich-folder-watch-worker.exe` with that earlier
binary on the test medium. The worker must repair the affected NTFS
timestamps while retaining file IDs, SQLite row IDs and transfer history.

## Windows x64 result for 77977c7

The original 3.0.4 x64 MSI installed with exit code 0 on the offline
Server 2025 guest. Its SHA-256 was
`419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187`.
Windows reported its Authenticode status as `NotSigned`. Both launches
used the installed WPF executable with SHA-256
`b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675`.

The first WPF process resumed generation `639316522355184084` and downloaded
the new 44-byte remote original. On the second launch the stored account clock
still read `639316522396725012` ticks and all three mapping rows matched the
first clean exit. Both processes exited with code 0 after a native click on
command 3 of their own tray menus. The corrected media file retained its NTFS
identity and timestamps. The original Rust checkpoints and deleted-file witness
also retained their hashes. ACPI shutdown released the 3072 MiB guest slot.

Retained evidence is under
`artifacts/rust/local-windows-server-2025-x64/20261130/installed-handover-77977c7/test04/`.
The ZIP SHA-256 is `852bcb5ce2899da920e3049ce52d962745f42a1f8c4361b1b7648a820272a6f6`.

## Windows x64 result for 0184a23

The final worker for this prototype run had SHA-256
`efbc948254b2838c81faa72c2da896b018b790d6337902d30a4fbf9d1039c35e`.
The guest restored its post-correction generation `639316533625966646`.
Installed WPF processes 4924 and 2492 each checked the remote album and exited
with code 0 through their own tray. Their shipping readbacks showed the same
three mappings and account clock, `639316533747363018` ticks. The new 44-byte
original was downloaded once. Both readbacks preserved the corrected media
file, the outstanding tombstone, and the earlier Rust generations.

The host replayed the original guest ZIP under
`artifacts/rust/local-windows-server-2025-x64/20261130/prototype-win-0184a23/handover/`.
Its SHA-256 is `f1b7122229b5972bbc0fb62c2284ffafde9e2dc28cd75d68a502a2a55860970f`.

## Import an installed Windows profile into the portable application

### Guided round trip on a fresh Windows desktop

The [label observer](launch_controls.ps1) reads the editor's visible
UI Automation descendants. If `FindAll` loses an element or returns
COM `E_FAIL`, the observer can read a fresh tree up to three more times
within the same 26-second wait. It never repeats a click or confirmation.
On a persistent traversal failure, record the process, phase, exception
type and HRESULT. The trial still requires the original desktop evidence.

On the current x64 worker check `rust.imported.donorAccess` and
`rust.reopened.donorAccess` in the fresh guest's handover record.
The [observer](guided_import.ps1) reads the original configuration
using .NET and requests write access without writing or truncating it.
Require success before launch, sharing violation 32 twice while the
same watcher runs, then success after Quit. The donor file ID, size,
attributes, creation and modification times and SHA-256 must agree.
This tests the configuration guard. Keep the two-session test separate.

The [fresh local Windows installer](../../../windows-local/desktop-connection/README.md)
can run the complete switch in a single disposable standard-user session.
Use the `guided-handover` trial, the original 3.0.4 x64 release MSI and
the packaged editor and worker. The guest has no network adapter. A
synthetic loopback peer records the original bytes submitted in each phase.

The installed WPF desktop creates the first transfer. The ordinary Rust
editor displays the source and proposed destination and refuses the import
while the MSI is installed. After MSI removal, confirming the same offer
imports the WPF settings and database. A second photo uploads in Rust.
Quit and reopen the editor, then export the latest completed checkpoint.

After MSI reinstallation, the returning WPF process reconciles both
existing files. The observer reads the transfer rows and Rust account time
before adding a third photo and compares the time shown in the WPF window
to the stored UTC time at the display's one-second precision. That third upload establishes that WPF can
write to the returned profile. The next WPF process must find all three
files and send zero further uploads. The retired donor and the Rust copy
remain available for a separate row and NTFS identity comparison.

Run the [host verifier](verify_fresh_handover.py) after Windows shuts down.
It binds the guest result to the original MSI and Rust ZIP, compares all
three asset IDs, the preserved rows and the exact clocks, and checks the
upload bodies for each completed phase. If the observer needed a retry,
the installation record also retains its earlier failures. A restarted
phase gets a fresh loopback peer and its own upload count.

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/windows/verify_fresh_handover.py \
  "$evidence_directory" "$shipping_msi" "$portable_zip"
```

### Separate installation, switch and rollback media

Use a new offline overlay of the same installed 3.0.4 fixture. The test spans
an ordinary Windows Installer uninstall and reinstall. It uses the real
`LocalAppData` directory of the disposable standard account. Keep the same
overlay and account across the six phases. The installer preserves this
application data. The original source, its post-transfer recovery copy and
the private Rust profile are all retained in the overlay.

Build each stage into a new directory with [import_disc.py](import_disc.py).
Supply original compiler artifact ZIPs and their Actions digests. The seed
can use an earlier package that supports `describe` and `save`. The subsequent
standard-user stages take the worker containing `import-legacy`. Supply its
matching ordinary GUI compiler ZIP and the portable package for `switch`. The
guest checks every package member and runs the extracted worker and editor.

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/windows/import_disc.py seed "$out/seed" \
  --revision "$seed_revision" --worker "$seed_zip" --worker-sha256 "$seed_sha" --powershell "$pwsh_zip"
python3 -B tools/rust-qa/prototype/shipping-handover/windows/import_disc.py installed "$out/installed" \
  --revision "$revision" --worker "$worker_zip" --worker-sha256 "$worker_sha"
python3 -B tools/rust-qa/prototype/shipping-handover/windows/import_disc.py remove "$out/remove" --msi "$shipping_msi"
python3 -B tools/rust-qa/prototype/shipping-handover/windows/import_disc.py switch "$out/switch" \
  --revision "$revision" --worker "$worker_zip" --worker-sha256 "$worker_sha" --gui "$gui_zip" --gui-sha256 "$gui_sha" --package "$portable_zip"
python3 -B tools/rust-qa/prototype/shipping-handover/windows/import_disc.py reinstall "$out/reinstall" --msi "$shipping_msi"
python3 -B tools/rust-qa/prototype/shipping-handover/windows/import_disc.py rollback "$out/rollback" \
  --revision "$revision" --worker "$worker_zip" --worker-sha256 "$worker_sha"
```

Run `run.cmd` from the original read-only DVD for each stage. The standard
user runs `seed`, `installed`, `switch` and `rollback`. For `remove` and
`reinstall` use the guest administrator after the standard account has signed
out. The test verifies the MSI and executable digests in the disconnected
fixture. Keep the serial JSON result with the phase's manifest and archive.

The initial fixture supplies a synthetic YAML draft and an empty database
location to WPF. The original WPF process initializes SQLite, uploads one
file, commits its mapping and exits through its tray. After uninstall the
ordinary Rust importer must preserve the initial settings, all four SQLite
tables and the account clock. The worker scans before and after a new upload,
restarts, retries the import, and exports its later checkpoint. For the return
trial, WPF opens that later pair after reinstall. Both originals stay in the
watched folder. One additional test file must upload through the returning
WPF process while the old and new Rust-era mappings retain their identities. The preserved .NET profile predating the Rust transfer can be
compared independently with the final .NET and Rust databases.

### Native Windows x64 result for b559a55

On the local Server 2025 x64 guest, WPF 3.0.4 created the source database,
uploaded the first file and quit through its tray. The importer refused the
installed MSI. After its ordinary uninstall, the packaged Rust pair preserved
the original YAML and NTFS identities. The first scan reused the WPF
mapping. The next scan uploaded one new original, and the third scan
recognized both files after restart. A second import into the same directory
returned the existing claim. Both another destination and a copied working
profile were refused. The packaged Rust editor opened and exited normally.

The reinstalled MSI blocked the Rust worker. WPF opened exported sequence
`639316694772980066` and uploaded a third distinct test file. Its database
retained both earlier mapping rows verbatim. The original source profile
retained its witnessed files and IDs. MSI removal and reinstallation both
returned 0. Both 2048 MiB VM sessions shut down and released the guest slot.

The user-facing ZIP has SHA-256
`1dc47565c1412368123b627f8587f950a00b15bdbbf27b1e8275217f1c0ba542`.
The six DVD and guest receipts were replayed on the host. The complete result
is `artifacts/rust/local-windows-server-2025-x64/20261130/installed-profile-import-02/verified.json`
(SHA-256 `2921ce3dc8daa3763391180e203a2c93764a7123aedd45c281bc0017b98acb83`).
The initial .NET upload is in `installed-profile-import-01/seed/guest.json`
under the same date.

### Power loss after the acknowledged import and the first Rust transfer

Use a fresh offline copy of the clean installed-WPF seed above. Remove the
MSI inside the copy and shut it down normally. Retain the seed, its serial
receipt and the MSI removal receipt. Use the resulting overlay as the
read-only parent of the first power-cut boot. The test needs the local
standard-user console, its existing `console.py` adapter, the shared VM slot
and three consecutive 2048 MiB Windows x64 boots.

```sh
tests=tools/rust-qa/prototype/shipping-handover/windows
pair=(--revision "$revision" --worker "$worker_zip" --worker-sha256 "$worker_sha" --gui "$gui_zip" --gui-sha256 "$gui_sha")
python3 -B "$tests/import_disc.py" cut-import "$out/cut-import" "${pair[@]}" --package "$portable_zip"
python3 -B "$tests/powercut_host.py" "$out/cut-import" "$retired_overlay_control"
python3 -B "$tests/import_disc.py" cut-transfer "$out/cut-transfer" "${pair[@]}" --previous-ack "$out/cut-import/ack.json"
python3 -B "$tests/powercut_host.py" "$out/cut-transfer" "$out/cut-import/runtime-control"
python3 -B "$tests/import_disc.py" recover-transfer "$out/recover-transfer" "${pair[@]}" --previous-ack "$out/cut-transfer/ack.json"
python3 -B "$tests/powercut_host.py" "$out/recover-transfer" "$out/cut-transfer/runtime-control"
```

On each boot, use the phase's runtime controls to select the disposable
standard account, then run `D:\run.cmd` from its read-only DVD. The host
supervisor accepts only the native result bound to that DVD. It records
the acknowledgement on the host and sends SIGKILL to its own QEMU child.
Both writable devices use direct I/O and honor guest flushes. Each
restart writes to a new child of the preceding, preserved disk.

Windows Server can show its unexpected-shutdown tracker on the next
sign-in. If the second abrupt stop opens Windows Recovery Environment,
select **Continue** to boot the installed Windows Server normally.

The second boot checks both import receipts before opening the product.
The first scan must reuse the WPF mapping. A separate local peer accepts
one new original before the second cut. The third boot compares both
originals and their NTFS identities, the new mapping and clock, the
host-selected recovery generation and its two digests. Two further worker
scans and an ordinary desktop launch must produce zero additional uploads.

Replay the three boot receipts and the two host cut records against the
previously captured shipping seed, the selected ZIP and each DVD.

```sh
python3 -B "$tests/verify_powercut.py" "$out" "$wpf_seed_receipt" "$portable_zip"
```

### Native Windows x64 result for 5418da6

The 2048 MiB Windows Server 2025 x64 guest recovered the original WPF
handover after the host cut power 38.3 ms after observing import success.
The first scan reused the original mapping. The host cut power again 37.0 ms
after observing the new upload and checkpoint. The next boot recovered
sequence `639316747790252066`, its profile ID and both selected hashes.
The original donor YAML, SQLite database and both media files retained their
NTFS identities and contents. Two further worker scans and the visible
desktop generated zero repeated uploads. The editor quit normally and the
guest released the VM slot after ACPI shutdown.

The tested ZIP has SHA-256
`7ade8e3c4be61d8c18e04083da49cf89f27aa62d957e396af6ca8a8f317f5b2c`.
The host replay at
`artifacts/rust/local-windows-server-2025-x64/20261130/installed-profile-powercut-01/verified.json`
has SHA-256
`8329d571f9201b44d1f60eeeb949fa85bd8e1e11d471eef0c0396657556951ee`.

### Power loss after the peer accepts an upload, before the local mapping

Use the stopped, MSI-retired WPF donor and the same compiler archive and
portable ZIP arguments as above. Each stage boots a new 2048 MiB Windows
x64 overlay. The standard account runs its `D:\run.cmd` from the sealed
test DVD.

```sh
tests=tools/rust-qa/prototype/shipping-handover/windows
pair=(--revision "$revision" --worker "$worker_zip" --worker-sha256 "$worker_sha" --gui "$gui_zip" --gui-sha256 "$gui_sha")
python3 -B "$tests/import_disc.py" cut-accepted "$out/cut-accepted" "${pair[@]}" --package "$portable_zip"
python3 -B "$tests/powercut_host.py" "$out/cut-accepted" "$retired_overlay_control"
python3 -B "$tests/import_disc.py" recover-accepted "$out/recover-accepted" "${pair[@]}" --previous-ack "$out/cut-accepted/ack.json"
python3 -B "$tests/powercut_host.py" "$out/recover-accepted" "$out/cut-accepted/runtime-control"
python3 -B "$tests/verify_accepted.py" "$out" "$wpf_seed_receipt" "$portable_zip"
```

The packaged worker imports the donor, recognizes the shipping upload and
finds one new original. Its loopback HTTP endpoint forwards the complete
multipart body to the host on a second serial port. A separate serial port
carries the native observations. The VM has no network adapter. The
[host peer](accepted_peer.py) parses the modern upload, persists the exact
bytes and its generated asset ID, and withholds the HTTP reply. The
supervisor then cuts power. Before invoking the worker on the cold
boot, the observer checks the old mapping and clock against WPF on a
temporary copy of the stopped database and any WAL, SHM and rollback
journal files. It compares original identities, lengths, modification
times and SHA-256 values before copying, after copying and after reading
the copy. SQLite can rebuild a missing or stale WAL index only on the
copy. While an upload waits for its response the live read still uses
the original database. The [host regression tests](../test_powercut_stopped_family.py)
cover both Windows and Linux observers without a guest.

The host peer matches the retransmitted original and returns HTTP 200 with the same
asset ID and `duplicate`. Two further native scans must skip both originals.
This peer models the current-server responses observed separately with the
[real Immich fixture](../../accepted_upload.py).

The recovery DVD also exercises an incomplete success reply on two isolated
album profiles. The first 201 lacks an asset ID. The worker must leave
the original, mapping and clock untouched. After the duplicate reply
identifies the asset, the same running watcher assigns it once. With cleanup enabled it
also verifies the original from the peer before removing the local file.

The Windows Server 2025 x64 trial at `7599ce2` cut its 2048 MiB guest
31.9 ms after the host committed the full original. The next boot recovered
the same asset ID from the duplicate response and advanced the account
clock. The two boots sent two originals and the peer created one asset.
Two later scans and an ordinary desktop launch sent zero further originals.
The GUI made one separate empty multipart permission probe. Both missing-ID
album tests retried inside the same watcher and assigned the asset once.
The cleanup case read back the original before removing it. Windows shut
down normally and released the VM slot. The tested ZIP has SHA-256
`97130eaa52bb179d0e89ba07d2d88d44570025d223eeaf3f111c7dc5e8d2933b`.
The host replay at
`artifacts/rust/local-windows-server-2025-x64/20261201/accepted-before-mapping-03/verified.json`
has SHA-256 `61006129323b7f3f7cfd233831322de1bc7f0f27a1f3e7dd786c952bb1365727`.

The repeat with the `11351e8` Windows ZIP cut the disconnected guest
32.86 ms after acceptance. The host committed one asset from two full
upload bodies, returned its original ID on recovery and saw zero later
uploads. The original account clock and WPF mapping survived the cut.
Both album checks passed again. One recovery attempt encountered an
occupied loopback port before sending a request. A fresh overlay from
the same cut passed with the identical recovery DVD. The replay at
`artifacts/rust/local-windows-server-2025-x64/20261201/accepted-before-mapping-11351e8/verified.json`
has SHA-256 `74f5ac8a6ef4f378f27b1d1511b5347bb24cf84aa8386f3c216e7bd67fc12a8b`.

### Interrupt an acknowledged upload in an imported WPF profile

Select the stopped synthetic WPF donor after MSI removal. Prepare the
test DVD from the Windows x64 ZIP and the receipt of the original WPF
upload. Run the new overlay with the same 2048 MiB host procedure and
standard-user console as the [guided import](#first-import-offered-by-the-ordinary-windows-desktop).

```sh
tests=tools/rust-qa/prototype/shipping-handover/windows
python3 -B "$tests/real_immich.py" "$portable_zip" "$out" --accepted-clock split --wpf-seed "$wpf_seed_receipt"
python3 -B "$tests/powercut_host.py" "$out" "$retired_overlay_control"
```

Use `split` for the older worker that commits the transfer time separately
and `atomic` for a worker that commits the mapping and transfer time in one
transaction. Both install an inert mapping-table trigger in the disposable
database to induce the worker's schema check. For a live control on the older
worker, select `split-live` on a fresh overlay. It requests a SQLite writer
reservation immediately after the clock commit and requires the new mapping
to be absent when it terminates the worker. The [Windows observer](accepted_clock_wpf.py) reads the WPF
database, imports the profile and checks its original photo and transfer
time. The [upload trial](../../accepted_clock.py) runs on the donor's private
loopback port, using a second inbox for the interrupted upload. Compare the
HTTP receipts, on-disk database and NTFS original through worker termination
and retry. The ordinary desktop then reopens the registered profile. Its
Overview must report both originals unchanged with the recovered clock.
The `atomic` trial also runs the packaged worker against fresh NTFS profiles
in upload-all, upload-new, bidirectional and delete-after-upload modes. Each
case records the accepted original, the requests during recovery and the
date, file identity, mapping and clock after the last restart.
An independent [download trial](../../download_clock.py) refuses the mapping
of a newly downloaded original and checks its local bytes and account clock
through recovery. Add `--previous-package "$previous_zip"` to the `atomic`
trial to refuse the four previous-worker mappings. The older worker publishes
its account time and is killed after reporting the refusal. The current
packaged worker reopens the same NTFS profile and reaches the same peer.
Each case records the interruption and both executable hashes.

On Windows Server 2025 x64, the original `8fb49b5` worker advanced the
account time before its mapping existed. With `d11bd8f`, the refused upload
and incoming download both left the previous mapping and account time
intact. The imported WPF photo and its SQLite row survived the successful
retry. The normal desktop reported two unchanged files on reopening.
The three receipts under
`artifacts/rust/local-windows-server-2025-x64/20261203/` are
`accepted-clock-split-01/verified.json` for the live old-worker cutoff,
`accepted-clock-split-03/verified.json` for the old upload and download
refusals and `accepted-clock-atomic-03/verified.json` for the corrected
worker. The independent Immich 3.4.2 mirror trial on the same package
is in `real-immich-d11bd8f-mirror-01/verified.json`. The four
`8fb49b5` → `d11bd8f` recoveries on the same NTFS profiles passed in
`accepted-clock-atomic-06/verified.json` using the controlled refusal.
The SHA-256 of that receipt is
`c75f5aa467672d0b5ca9346b6d9f0e3119fb841d60c30b0e3bafe0f2a9c31acc`.

### Retrying a verified upload after an NTFS sharing violation

On the local 2048 MiB Windows guest, use the retired MSI overlay, a new output
directory, and the original portable ZIP for the revision being checked.

```sh
tests=tools/rust-qa/prototype/shipping-handover/windows
python3 -B "$tests/real_immich.py" "$portable_zip" "$out" --cleanup-retry fixed
python3 -B "$tests/powercut_host.py" "$out" "$retired_overlay_control"
```

In the standard user's console run `D:\run.cmd`. The [native reader](cleanup_retry_ntfs.py)
opens the accepted photo without `FILE_SHARE_DELETE` as the in-guest HTTP
peer verifies the original bytes. With one upload attempt allowed, the
[watcher trial](../../cleanup_retry.py) checks the saved mapping and account
clock while the reader is open, then closes it. It compares the original
request, duplicate response and local removal within that same watcher.
Two cases replace the original during verification with a different NTFS
file of the same size and timestamp. One replacement also has identical
bytes. Both must survive until the worker independently uploads and verifies
the current file. A subsequent process must find the queue and folder quiet.
The [restart trial](../../cleanup_retry_connection.py) also checks an HTTP
503 during the original read after opening the profile in a new worker.
The [Windows Overview check](cleanup_retry_overview.ps1) reads the active
file error and transfer time before releasing an NTFS reader, then compares
the recovered state and second time with SQLite in the same editor session.
Use `--cleanup-retry control` to reproduce the earlier behavior with
`a4696af`.
Add `--overlap-cleanup-albums fixed` to the corrected cleanup trial to check
the [two overlapping album sources](../../overlap_cleanup_albums.py).
The peer refuses the replacement's first assignment to the second album.
The photo must stay on NTFS until both albums accept its own asset ID.
On `aba0d93` run `--overlap-cleanup-albums old` alone to observe the
former membership and removal.

The published WPF 3.0.4 application recovered in its original process
5.81 seconds after the reader closed. It sent the original a second time,
received the same asset ID and removed the NTFS file while its original
bytes and album membership remained at the peer. See
`artifacts/rust/local-windows-server-2025-x64/20261203/cleanup-wpf-03/verified.json`.
The older Rust package instead retained the file and showed ten consecutive
failed reports after the reader closed. Its one-shot result also omitted the
account time that SQLite had already saved. See `cleanup-retry-control-02/verified.json`
under the same evidence directory.

On `2261254`, `uploadAll` and `uploadNew` each recovered about five seconds
after release in the original watcher. Both replacement trials retained the
parked original. The file at the watched name survived until its own upload
and original comparison, including the byte-identical replacement. The
Windows Overview showed the saved account time and the file error together,
then cleared the error and displayed the later time. The HTTP 503 at restart
was followed by a successful original read. In the two-album case the HTTP
403 preserved the replacement locally. After recovery the parent album
contained both assets and the child album contained only the replacement.
See `cleanup-final-01/verified.json` in the same directory (SHA-256
`cef3f551ecbc5889617bfcb45811c6f34542cde002f551aeb21bf3f900d982d4`).
The older child-album membership is in `cleanup-overlap-control-01/verified.json`.

### Per-file upload and download activity on Windows

Prepare a read-only test DVD from the Windows x64 ZIP. Run it on the stopped
Windows Server 2025 overlay with the WPF MSI retired so **Open logs** can
display saved activity in the desktop. Use the existing 2048 MiB supervisor
and sign in to the disposable standard-user console to run `D:\run.cmd`.

```sh
tests=tools/rust-qa/prototype/shipping-handover/windows
python3 -B "$tests/real_immich.py" "$portable_zip" "$out" --transfer-logs fixed
python3 -B "$tests/powercut_host.py" "$out" "$retired_overlay_control"
```

For the `d11bd8f` control use `--transfer-logs control`. The
[observer](transfer_logs.py) prepares two named bidirectional folders on NTFS.
Each uploads its own `outgoing.png` and downloads an independent `incoming.png`
from its Immich 3.4.2 album. All four originals have different bytes. The
observer compares each saved path, direction and asset ID with the server and
its album. On the fixed package it requires each corresponding Information
record exactly once in both the daily file and the private profile activity.
It reopens the desktop, clicks **Open logs**, and reads the earlier lines
from the window. A final upload reaches the server while a controlled SQLite
mapping refusal blocks local completion. The failed file must have an error
and the four successful records must retain their original counts.

The local Server 2025 x64 comparison recorded zero individual transfer lines
with `d11bd8f`. With `a4696af` the saved daily file, private activity and
reopened **Open logs** window contained all four lines. Neither the restart
nor the refused mapping added a success record. The separate WPF import
trial reopened both saved directories in Explorer and retained the original
2232-byte WPF log, including its NTFS identity. The receipts are under
`artifacts/rust/local-windows-server-2025-x64/20261203/` in
`file-log-control-03/verified.json`, `file-log-fixed-02/verified.json` and
`file-log-wpf-01/verified.json`. The two candidate receipts have SHA-256
`8986b8beed7706bf0ad1076a9a59ce3c7a5a14c9380f343d3bfd136a01c1bfc3` and
`e48c87461d02b8e12783fb52e0f62b3f5e7eaff262addf3aab73c0ec44a05148`.

### Change the Windows contrast theme with the editor open

Use the offline Windows Server 2025 x64 guest, a fresh OS and firmware
overlay, the standard console account and 2048 MiB RAM. Prepare the DVD
from an exact portable desktop and worker pair and run `D:\run.cmd`.

```sh
tests=tools/rust-qa/prototype/shipping-handover/windows
python3 -B "$tests/real_immich.py" "$portable_zip" "$out" --contrast fixed
python3 -B "$tests/powercut_host.py" "$out" "$retired_overlay_control"
```

The [native observer](contrast.py) opens the ordinary desktop with an empty
private profile. While the same Connection page and window are visible,
Windows switches between ordinary colors, its installed dark `hc1.theme`,
its light `hcwhite.theme` and the ordinary baseline. The guest verifies the
foreground HWND and UI Automation bounds for the static **Immich API URL**
label, selected **Connection** tab and disabled **Save changes** button.
It compares their visible background and glyph pixels with the six selected
User32 color roles. A temporary distinct Windows button-face color distinguishes a misplaced
window fill, and the observer restores the installed color after each
capture. Windows switches to the light theme while the editor is minimized.
The candidate also opens the actual initial WPF import prompt under high
contrast and exits before importing. The ink count excludes the button outline. The original
three crop digests must match on return to ordinary mode. An overlay that
originally had an empty high-contrast scheme name can remember the last
named scheme while ordinary colors are active. The observer restores the
original Windows theme, reads the eight system colors and enabled flag
again, and leaves the original disks unchanged.

Use `--contrast control` with `7ae4fb7`. The control showed the same
light panel under both contrast themes. Its three control rasters were
identical across all four observations.
The control receipt is `contrast-control-01/verified-before-shutdown.json`
under `artifacts/rust/local-windows-server-2025-x64/20261203/`. The
candidate receipt `contrast-fixed-01/verified.json` for `9bada23` has
SHA-256 `f1d98844f98e8430edafcfd8a7db9d6908153934374aa1ef724b8a2fc03cf60f`.
Both palettes matched for all three controls, the import heading matched
the dark Windows palette, and the guest shut down normally.

### Follow a new Windows upload in the open session log

Use a fresh overlay of the stopped Windows x64 test installation that
retains the WPF MSI's registered Event Log source. The Rust desktop opens
its own disposable profile. The guest has 2048 MiB RAM. Its serial relay
connects to the isolated Immich 3.4.2 server.

```sh
tests=tools/rust-qa/prototype/shipping-handover/windows
python3 -B "$tests/real_immich.py" "$portable_zip" "$out" --live-logs fixed
python3 -B "$tests/powercut_host.py" "$out" "$installed_overlay_control"
```

Sign in on the standard test account and run `D:\run.cmd`. The
[observer](live_activity.py) places a private file at the configured log
directory so **Open logs** falls back to **Session log**. From the
**Connection** page it opens the viewer before copying the PNG into the
watched folder. It compares the timestamped transfer line with the new
SQLite mapping and the server's original bytes, asset ID and album.
Closing the viewer removes the line from the page and stops its reader.
Reopening the viewer starts a new reader and shows the same line once.
Use `--live-logs control` with `2261254` to reproduce the earlier
behavior, where reopening the viewer was required to see the line.

On separate desktop launches the observer selects a writable file log
and the MSI-registered Windows Event Log. It checks the Explorer
directory, the saved settings record in the registered channel, the
Event Viewer process and the original monitoring worker. The server
inventory and SQLite mapping must survive these restarts with a single
upload. The candidate then runs the [Windows file error trial](../../windows_file_error.py)
on a separate private profile. It checks the active Unicode filename,
the full path after the HTTP 403 and the saved error from that session.

The local receipts under `artifacts/rust/local-windows-server-2025-x64/20261203/`
include `live-activity-control-02/verified.json` for `2261254` and
`live-activity-fixed-04/verified.json` for `7ae4fb7`. The latter's SHA-256
is `8e23659db45de5f705d18a75810efe8fa82b90f7a290e3cd6b1ca0cab58160de`.
The corresponding `verified-live-window.json` records one matching saved
line, one match among six history rows and 734 ms from observing the saved
line to reading it in the open window. Event Viewer closed normally, Windows
shut down and the backing images retained their original metadata.

### Open the saved log destination on Windows

Run the `open-logs` DVD on a fresh stopped copy of the retired WPF donor.
Use the same matching compiler archives, portable ZIP and 2048 MiB Windows
x64 console as the upload recovery trial.

```sh
tests=tools/rust-qa/prototype/shipping-handover/windows
python3 -B "$tests/import_disc.py" open-logs "$out/open-logs" "${pair[@]}" --package "$portable_zip"
python3 -B "$tests/powercut_host.py" "$out/open-logs" "$retired_overlay_control"
```

Sign in on the disposable standard account and run `D:\run.cmd`. The
ordinary worker imports the shipping profile, uploads one synthetic photo
and quits. The retired MSI's Event Log source must be absent. The
[editor observer](open_logs.ps1) physically clicks **Open logs** from the
connection page in the next process and compares the visible row with the
prior worker's timestamped transfer. Closing the log must remove that row
from the connection page.

The observer then tests the stored relative path `logs` on both profiles.
On the imported copy, Explorer must show `logs` under the original WPF
configuration directory. On an ordinary portable profile, it must show
`active\logs` inside that profile. The observer reads the timestamped
settings-save entry from the new `immich-folder-watch-rust-YYYYMMDD.log`.
It verifies the original WPF day's log by NTFS file ID, size and digest.
When replaying on another date, it also places an exact copy of that old
log under the current shipping day’s filename in the disposable guest.
Each check records the visible Explorer
window handle and actual Shell folder, monitors the original worker
process and quits through the editor. The original WPF YAML, database
bytes and NTFS identities are checked after all three runs. Replay the
native result, package and shipping seed with [verify_logs.py](verify_logs.py)
after recording the clean shutdown and shared-slot release.

On the retired MSI donor, `11351e8` encountered the original WPF daily
log with a different header and fell back to the private activity history.
An offline NTFS read of that failed trial recorded the exact diagnostic in
`artifacts/rust/local-windows-server-2025-x64/20261201/open-logs-01/collision.json`.
The Windows ZIP at `5586e83` passed the three editor sessions on the same
donor. It read the earlier upload after restart and opened both relative
directories in Explorer. The same-day WPF file retained all 2232 bytes and
its original file ID. A separate Rust daily file received the settings-save
entry and subsequent worker events. All three editor processes preserved
their watcher and exited through Quit. An earlier host-terminated attempt
with the same final DVD ended before its UI result. The successful repeat
completed with ACPI shutdown and released the shared 2048 MiB slot. Its
replay at
`artifacts/rust/local-windows-server-2025-x64/20261201/open-logs-5586e83/verified.json`
has SHA-256 `ca0ee28e9a7b75a36185b2432b1883daa93b0eb1a394047ffe5933c1c97ceaa7`.

### Ordinary launch after a manual profile import

Use `ordinary-launch` with the same compiler archive pair, portable ZIP,
retired WPF donor and local 2048 MiB Windows guest as the log trial.
Sign in as the disposable standard account and run `D:\run.cmd`.
The [guest observer](ordinary_launch.py) performs a fresh handover and
starts the portable editor without arguments. Its visible overview must
show the account clock from the WPF worker and a scan skipping the existing
photo. The watcher command line must identify the imported directory. A
second ordinary launch and an explicit launch of that directory must both
exit successfully while the original window and watcher stay open. The
observer enables startup in Settings, reads the real Windows Startup
shortcut and verifies that it includes the imported directory and selection
digest. Disabling startup in the same editor must remove the shortcut.

The fixture temporarily moves the imported directory, keeps its registration
and starts the editor again. Its error window must remain available while a
separate explicit test profile opens and quits. Replaying the arguments
from the real Startup shortcut must also show the error during background
startup without starting a watcher. A second case replaces the
import receipt with invalid data in the disposable copy. The observer restores
the receipt and chooses **Try again** in the error window. The same program
must open the original profile and show the shipping account clock. The guest
checks that the default profile was never created, the peer received no further
uploads and the shipping files retained their original contents and NTFS IDs.
The host [replays the native results](verify_ordinary_launch.py) against the
original WPF seed and tested ZIP after the guest shuts down.

The control with the `5586e83` ZIP confirmed that the earlier ordinary editor
opened a new empty default profile after a successful manual import. Its
replay at
`artifacts/rust/local-windows-server-2025-x64/20261201/ordinary-launch-5586e83/verified.json`
has SHA-256 `f4f513e89565b12b25e00b32d0515d2b6ed4f8252b6f36c17be67b494647ef8b`.

The `52b44ec` Windows ZIP opened the imported copy on its first ordinary
launch. The first scan skipped the one WPF original and showed the original
account clock. Both later launches retained HWND `196964` and watcher
PID `6132`. The real Startup shortcut carried the imported profile and
selection digest. Both ordinary and login launches showed the German
error window when the target was absent, and the separate explicit profile
worked in parallel. The bound worker declined another valid profile placed
at the same path and preserved its files. Restoring the original receipt
and choosing **Try again** reopened the imported profile in the same
process. The peer received no repeat uploads. Windows shut down normally
and released its 2048 MiB slot. The replay at
`artifacts/rust/local-windows-server-2025-x64/20261201/ordinary-launch-52b44ec/verified.json`
has SHA-256 `9aa726b008bc6669e59d1bdd79325cbc7b45f4fde9fc80eed084d30d71fc90c6`.


## First import offered by the ordinary Windows desktop

Use two new offline overlays of the synthetic 3.0.4 WPF donor. The first
retains the installed MSI, and the second uses the same donor after its
ordinary uninstall. Each donor has the account clock and single mapping
created by the actual WPF instance. Start the extracted desktop without
arguments on each standard-user console. The observer uses the accessible
native controls, watches the real worker and reads the SQLite tables after
the desktop exits. It invokes no manual worker import.

```sh
tests=tools/rust-qa/prototype/shipping-handover/windows
pair=(--revision "$revision" --worker "$worker_zip" --worker-sha256 "$worker_sha" --gui "$gui_zip" --gui-sha256 "$gui_sha")
python3 -B "$tests/import_disc.py" guided-installed "$out/guided-installed" "${pair[@]}" --package "$portable_zip"
python3 -B "$tests/powercut_host.py" "$out/guided-installed" "$installed_overlay_control"
python3 -B "$tests/import_disc.py" guided-retired "$out/guided-retired" "${pair[@]}" --package "$portable_zip"
python3 -B "$tests/powercut_host.py" "$out/guided-retired" "$retired_overlay_control"
```

On each boot, run `D:\run.cmd` from the local standard-user console. Check
the source, proposed destination and action labels in the visible prompt.
While the MSI is installed, confirm once, read the refusal and exercise
**Continue without importing**. On the MSI-retired donor, quit the first
prompt, compare the original photo and WPF files, then confirm the next
prompt. During the first prompt, minimize its identified native HWND and
start the packaged desktop again. Windows must restore the same HWND and
leave the prompt unconfirmed. Verify the original clock and first scan, create one new photo and
compare its uploaded bytes at the loopback peer. Launch the same desktop
again and verify the later clock, two unchanged files, both mapping rows and
exactly one uploaded body across the full trial.

After ACPI shutdown, verify that QMP and the shared guest slot are closed
as in the [ordinary launch test](#ordinary-launch-after-a-manual-profile-import).
Replay each phase with the original WPF seed receipt and the selected ZIP.

```sh
python3 -B "$tests/verify_guided_import.py" "$out/guided-installed" "$wpf_seed_receipt" "$portable_zip"
python3 -B "$tests/verify_guided_import.py" "$out/guided-retired" "$wpf_seed_receipt" "$portable_zip"
```

With the earlier `52b44ec` package and the retired MSI, the ordinary launch
opened an empty standard profile. The peer received zero uploads, and the
WPF configuration, database and photo retained their bytes and NTFS IDs.
The replay at
`artifacts/rust/local-windows-server-2025-x64/20261201/guided-retired-52b44ec/verified.json`
has SHA-256 `2d73291f8ed58e6167277fb6d96c2951e42b89bc3dbe249fea84c159a2eb8694`.

The `56dfbd8` package passed the installed-MSI refusal and the guided
import after MSI removal. The separate `5dffb59` desktop restored the
same minimized import HWND to the foreground. An initial guest stopped
with Windows code `KERNEL_DATA_INPAGE_ERROR (0x7A)` before producing a
GUI result. Its stopped QCOW2 overlay had zero check errors. The successful
repeat used the identical DVD and a fresh copy of the retired donor. Its
replay at
`artifacts/rust/local-windows-server-2025-x64/20261201/guided-retired-5dffb59/verified.json`
has SHA-256 `0d11ff66474e4475ff8b2d48af8bd4d35ed8c13ed5443fa4192732553aad3fb2`.

### Resume an unpublished import from an earlier Windows prototype

Use an additional fresh copy of the MSI-retired WPF donor. Supply the original
`52b44ec` Windows worker archive to create the older import receipt. Before
any Rust scan, the test compares its entire private database with the WPF
database, preserves the original destination's NTFS file ID, and renames the
directory back to the outstanding staging name from its real receipt. This
models the filesystem state between writing the claim and publishing the
directory. A substituted valid SQLite database and a genuine new commit in
an active WAL must each block discovery, confirmation and manual resume.
Restoring the original retained files must recover the same mapping and
account clock with the old claim. Run the same offline host and receipt
replay with the `guided-old-stage` phase.

```sh
python3 -B "$tests/import_disc.py" guided-old-stage "$out/guided-old-stage" "${pair[@]}" \
  --package "$portable_zip" --legacy-worker "$worker_52b44ec_zip"
python3 -B "$tests/powercut_host.py" "$out/guided-old-stage" "$retired_overlay_control"
python3 -B "$tests/verify_guided_import.py" "$out/guided-old-stage" "$wpf_seed_receipt" "$portable_zip"
```

### Windows x64 result for f283d0e

The portable ZIP has SHA-256
`ca008c58baf841c7273744eaca6bbbdaecc0f65658f55e16ac36fb16001036d8`.
On the retired MSI donor, the second ordinary launch restored the first
process's minimized HWND `131562` to the foreground. Quitting left the
profile and registration absent. After confirmation the editor showed the
original WPF clock and one unchanged file. Only the added photo reached
the peer. Reopening kept both SQLite mappings and showed two unchanged
files and zero uploads. The replay in
`artifacts/rust/local-windows-server-2025-x64/20261201/guided-retired-f283d0e/verified.json`
has SHA-256 `7a2f9612ccf5c66380c93e052a92eed43d18f46f0eb9bf4ce817d2795651ada9`.

With the MSI installed, the real import button showed the uninstall
requirement. The prompt kept the destination, registration and watcher
absent. **Continue without importing** opened an empty standard profile.
The peer received zero uploads. The replay in
`artifacts/rust/local-windows-server-2025-x64/20261201/guided-installed-f283d0e/verified.json`
has SHA-256 `bbb5b016efe65fa5bc1b7d296247708fb702d1116f7d1e7f421cd5a3c62df60e`.

The original `52b44ec` worker produced an older claim before any Rust
scan. Discovery, confirmed import and manual resume each rejected the
substituted database and the active WAL. Restoring the original staging
files and their NTFS identities allowed the final worker to resume the
old claim with the WPF account clock and mapping intact. The original
database SHA-256 was
`548591c6c11b10f8f73f800971330e1ec1649f11cc3004ac018cba35d352861a`.
The replay in
`artifacts/rust/local-windows-server-2025-x64/20261201/guided-old-stage-f283d0e/verified.json`
has SHA-256 `65a0a655e876d2aa522caa55ea59b7e2bd74623594a50e64e2012950f6a86688`.
Each of the three 2048 MiB Windows Server 2025 x64 guests shut down
through ACPI and released the shared slot.

## Import again after returning to WPF

For the [changed donor comparison](repeat-import-changed-donor.md),
allow the guest to continue after the ordinary second import. Check the
separate preservation and import confirmations and the previous login
shortcut in the host's `verify_fresh_handover.py` summary.

For a fresh disposable desktop, use the [local installer](../../../windows-local/desktop-connection/README.md#guided-switch-from-installed-wpf-and-return)
with `--trial guided-repeat`. Select `--storage encrypted-local` for the
ephemeral disk on local storage with the host's memory and disk reserves.
In the first Rust profile, the observer enables
the Windows login option, reads the actual startup shortcut and disables it
through Settings. WPF then uploads its third photo and reopens it after
restart. Once the MSI is removed again, the Rust editor should show the .NET
source, the first Rust directory and a new destination. Cancel the offer.
Create an empty private `ifw-import-42-314` next to the destination and
launch the editor. Check the exact directory and the instruction to keep
the copy. Verify that no watcher started, quit, retain the directory under
the private test area and reopen the same offer. Compare its original
NTFS directory ID after the final restart.

### Missing first receipt with a local reservation

Before reinstalling WPF, inspect `repeat.firstRegistration` in the
guided repeat trial. The two registration files must have different
file IDs and the same digest. Keep the published profile in place.
Temporarily disconnect the original registration, then both copies.
Check the ordinary launch, background, bound login, offer, new import
and both attempts to open a child. Verify that the original registration
alone still selects the same profile. After restoring the two files
compare their identities, the full fixture digest, the selection and
the first profile's root and active IDs with the original evidence.

Keep those fourteen refusals separate from the next three checks. They run
automatically after the imported writer has stopped, before reinstalling
WPF, on the same disposable standard account.

- In `repeat.firstRegistration.customSibling`, the observer parks both
  registrations and renames the original profile within LocalAppData
  to `QA Archive` followed by a random suffix. Its readable receipt
  still names the former path. The default launch, import offer and
  competing import must request restoration of the missing registration.
  The moved profile cannot authorize a launch. Compare the root, active
  directory, marker and receipt IDs and the digest of the complete file
  inventory before, during and after the move. The observer restores the
  original name before putting the two registration files back.
- In `repeat.firstRegistration.transferLock`, the observer moves the
  original registry as a unit, including its persistent lock. A separate
  private registry contains just a new empty `import-transfers.lock`.
  The observer holds a Windows byte-range lock on this synthetic file.
  The same three commands must now report that the imported watcher
  must quit and its registration must be restored. Ordinary selection
  before locking and after release must instead report the missing
  registration for the published profile. Check the distinct file IDs,
  empty-file hashes and restored original registry. This exercises real
  Windows lock contention with a synthetic holder. No second watcher
  runs and no transfer takes place during these checks.
- In `repeat.firstRegistration.reservedNames`, the observer sets aside
  the original registry as a unit and substitutes an empty registry.
  A separate, empty NTFS directory under the private test area contains
  no published sibling. The worker must refuse explicit first imports
  into both `ifw-import-42-314` and `IfW-ImPoRt-42-314` with
  “Choose a different profile name. This name is reserved for an
  interrupted import.” Both the registry and destination parent must
  remain empty after each attempt. Compare their directory IDs and the
  fixture digest. Restore the original registry and verify the original
  selection and import offer before continuing the WPF return.

The same `--trial guided-repeat` command runs a separate
`repeat-local-reservation` phase after the second editor quits. Use a
fresh disposable standard account. Keep both desktops stopped during
this phase. The observer temporarily moves the whole test registry on
the same NTFS volume. It restores the original directory before the
login, fourth upload and restart checks.

The observer models the records used before `pending-v1` was introduced.
Only the current packaged worker runs. The test uses the second import's
marker and receipt to make a shadow profile with its own root and active
directory IDs under the private test area. The temporary registry starts
with only the matching successor link and never contains a reservation
index. The test models a third import using the second receipt's metadata,
a synthetic generation, a proposed destination and a private staging
directory with its own NTFS root and active IDs. Both test directories
contain only metadata. No settings or database are copied, no third
import takes place and no earlier worker runs in this phase.

Check `repeat.localReservation` in the native result. Before adding the
stage or local records, explicit selection of a child under either proposed path
must succeed without creating it. A new import offer must already fail
because the first receipt is missing. Inspect these observations in order.

1. In `visibleStage`, leave the first receipt absent and both local
   records unwritten. Check the stage beside the proposed destination
   with its linked receipt and marker, then with both files moved aside.
   Restore both and park the same directory as `offline-copy`.
2. In `checks`, keep the first receipt absent and the stage offline.
   Check both records together, the root reservation alone and the
   active retirement record alone.
3. In `connectedDamage`, reconnect the prior chain with the original
   first receipt's exact bytes. Verify the earlier login's refusal.
   Keep the stage offline. Replace first the shadow's
   `pending-successor-v1.json`, then `active/settings-transactions`
   with truncated JSON, restoring each before proceeding.

For each of the seven cases, require refusal of both `select-profile`
and `describe` with `--profile <destination>\child` and
`--profile <stage>\child`. Neither child may appear. The host checks
all 28 refusal messages, the synthetic receipt digests and the original
registry, file and directory identities. The restored selection must
match the second import. This covers the Windows path
exclusions only. The [Linux interruption trial](../README.md#import-an-updated-net-profile-on-gnome)
uses the original `0bbaf0d7` worker to create an interrupted third import.

The [host verifier](verify_fresh_handover.py) compares the second imported
database with WPF's last state. Replaying the former shortcut's exact target
and arguments must show a refusal for the retired profile. Check the original
database, backups and registration, the fourth upload in the new profile and
the four unchanged photos on the next launch. Run the same verifier command
as for the [first switch](#guided-round-trip-on-a-fresh-windows-desktop).
Use `--second-import-only` to check the second switch separately against
the returned WPF rows. Its receipt also retains the observed and expected
clock text from the first import. Omit the option for full-run acceptance.

Pass `--require-login-cleanup` to the host verifier for the Settings exercise.
The standard-user observer restores the first GUI-created shortcut from its
original bytes and enables the successor's separate shortcut. It cancels
removal, then substitutes an identical shortcut with a different NTFS file ID
and a shortcut with a foreign target during confirmation. It checks both
refusals and the foreign shortcut on reopening Settings. After fresh consent
removes the restored predecessor, the observer starts the surviving successor
command and activates its window through an ordinary launch. The report
records both shortcut paths, file identities, the new watcher and its scan.

On local Windows Server 2025 x64, the `87319f0` package completed both
imports from the 3.0.4 MSI in a standard account. After the second import,
Cancel kept the old shortcut. Replacing it during confirmation with an
identical copy or with a different command preserved the replacement.
Fresh confirmation removed the original entry after it was restored.
Replaying the successor's target and arguments opened the new profile,
which reported four unchanged files and zero transfers. The full guided
switch and login checks passed on the first attempt in that guest.
See `artifacts/rust/prototype/87319f0/checks/windows-guided-retired-login-resumed/verified.json`.

### Comparison with the earlier Windows prototype

Start with the cold guest from the six-phase installed-profile switch above.
The WPF desktop installed from the SHA-256-verified release MSI has uploaded
a third original after receiving the two earlier mappings back from Rust.
In a private overlay, run the `remove` DVD
as administrator and shut down the guest. Keep that disk as the read-only
parent of two independent 2048 MiB Windows x64 test guests. Run them in turn
under the same standard account with the network adapter absent.

Build one DVD per test with the matching compiler archives, their SHA-256
digests and the corresponding portable ZIP. Pass the original `rollback`
phase's successful `guest.json` as `--returned-wpf`. The control uses the
older portable build. The candidate uses the build that supports repeat
import. Run each DVD's `run.cmd` from the standard desktop, collect the
COM1 result, then shut down the guest through ACPI.

```sh
python3 -B "$tests/import_disc.py" repeat-control "$control/repeat-control" \
  "${old_pair[@]}" --package "$old_zip" --returned-wpf "$returned"
python3 -B "$tests/import_disc.py" repeat-import "$candidate/repeat-import" \
  "${pair[@]}" --package "$portable_zip" --returned-wpf "$returned"
python3 -B "$tests/verify_repeat_import.py" "$control/repeat-control" \
  "$candidate/repeat-import" "$returned" "$portable_zip"
```

The old desktop should show the changed-profile error. In the new desktop,
the fixture reads the WPF source, previous Rust location and proposed new
location from the visible prompt. Quitting preserves the registration.
Confirming should open the newer shipping clock and all three existing
mappings. Adding a fourth original must produce one upload with those exact
bytes. A new desktop process should then report four unchanged files.
The verifier compares both packages' observed donor state, the retained
Rust profile's original file identities and hashes, the rejected old login
selection and the startup shortcuts observed in the test account.

The `84103aa` desktop displayed the changed-profile error on the returned
WPF donor. On the same frozen donor the `cbf4e11` portable package showed
all three paths before consent. It reopened the three WPF mappings,
uploaded only `after-second-switch.jpg` and reported four unchanged files
after restart. All 23 existing files in the prior Rust copy retained their
NTFS file IDs and hashes. The added retirement record blocked the old login
selection. The test account had no Rust startup shortcut. The host verified
both compiler archives, the package and the released 2048 MiB guest slot.
The SHA-256 of
`artifacts/rust/local-windows-server-2025-x64/20261201/repeat-import/verified.json`
is `e54a1111ef6de0c8ebbbd2012aff98ff735d80ef90bc95ee591b5f58ca1a70ba`.

### Windows first launch against Immich 3.4.2

For HTTPS, use the [local Windows trust and restart trial](../../../windows-local/desktop-connection/README.md#first-upload-over-https-with-windows-trust).
To check the active filename and a complete MP4 across restart, use the
[video upload trial](../../../windows-local/desktop-connection/README.md#upload-an-original-video-over-https).

For a fresh account with three folders, follow the
[local Windows VM procedure](../../../windows-local/desktop-connection/README.md#three-folder-modes).
It exercises Stop, Start and an ordinary desktop restart, with the same
originals as the [GNOME trial](../../README.md#pause-and-resume-all-three-folder-modes).

For a fresh disposable desktop, use the [local installer and host peer](../../../windows-local/desktop-connection/README.md#first-launch-with-a-private-immich-server).
The standard Windows user enters the folder path, server URL and test key
in the packaged editor. After the empty baseline scan, the test copies one
PNG into that folder. The peer checks Immich's library and album after both
editor exits. It uses the official API worker with an internal database and
Valkey. Background media jobs are disabled to fit alongside the 2 GiB guest.
The host report and the guest's successful result and shutdown belong to the
same installation. Their package digest and test image must agree.

#### Check the language of the last scan

The [Windows observer](launch_controls.ps1) reads the next visible label
after **Last scan** or **Letzter Durchlauf** in the same UI Automation
traversal. An older line in the activity log cannot satisfy the wait.
On the German desktop check the restarted PNG with this exact row.

```text
0 hochgeladen  ·  0 heruntergeladen  ·  1 unverändert  ·  0 ausstehend  ·  0 fehlgeschlagen
```

The [host check](verify_first_scan.py) compares both raw `overview` lines
with `scanHeading`. The two launches must use the same language. When
present, the deletion count precedes failures. The imported-profile and
missing-album trials retain visible text beside English field names and
normalized values for the existing receipt readers. Worker JSON and log
files keep their original format.

Keep the portable package's `REVISION.txt` beside its executables. The
listed historical packages, including `fea47882` and `6d89e7d4`, require
English counts under either heading. Use `--previous` for the older space
and queue controls and `--expect-silent` for the old missing-album case.
Only listed legacy first-launch receipts may omit the heading.

Run the host checks with PowerShell and synthetic UI Automation responses.
Keep this result separate from the native desktop trial.

```sh
IFW_TEST_PWSH="$PWD/artifacts/rust/qa-powershell/7.7.0/pwsh" \
  python3 -B -m unittest discover -s tools/rust-qa/prototype/shipping-handover/windows -p test_launch_controls.py
```

#### Prepare the test DVD

Prepare a read-only DVD from the portable package. Select a stopped, clean
Windows test overlay as the parent. Its runtime control directory contains
the console adapter and disk-location record used by the local supervisor.

```sh
tests=tools/rust-qa/prototype/shipping-handover/windows
python3 -B "$tests/real_immich.py" "$portable_zip" "$out/real-immich"
python3 -B "$tests/powercut_host.py" "$out/real-immich" "$stopped_overlay_control"
```

Sign in to the disposable standard-user console and run `D:\run.cmd`.
The guest has 2048 MiB RAM and no network adapter. Its loopback HTTP
listener sends the desktop's API requests through COM2 to the host's
[disposable Immich server](../../immich_server.py). A local marker in
the Windows test profile selects the temporary account's API key on
the host. The server uses an internal Docker network and private volumes.

The observer adds an upload folder, configures the connection in the
desktop, waits for the initial inventory and copies a synthetic PNG into
the selected folder. After a normal Quit, the host compares the server's
only original and the complete album membership against the Windows row
and test image. A second launch must reopen its watcher and report one
unchanged file. The observer repeats the comparisons and checks the same
NTFS file ID, transfer clock and saved configuration. After ACPI shutdown,
`verified.json` contains both inventories, the package digest and the
desktop and worker process IDs. The supervisor records the unchanged VM
backing files in `stopped.json`.

At `81f5b6b`, Immich returned HTTP 201 for the 378-byte PNG and the new
album, then HTTP 200 for assigning the asset. The second Windows process
reported zero uploads and one unchanged file. Independent API reads after
each Quit returned the original PNG and the same sole asset in
**Windows Camera**. The report
`artifacts/rust/local-windows-server-2025-x64/20261202/real-immich/verified.json`
has SHA-256 `51783a27eb08bd8860031fd71318957bc68442a580e86ea66daacee4122bd07e`.

The `2261254` package repeated this first launch on a fresh Windows overlay.
Immich 3.4.2 accepted one 378-byte PNG. After the second desktop launch,
**Windows Camera** held the same single asset and its original bytes.
The saved configuration, account time and NTFS identity were unchanged.
Both editors exited normally and Windows shut down cleanly. See
`artifacts/rust/local-windows-server-2025-x64/20261203/cleanup-final-immich-01/verified.json`
(SHA-256 `3e3fe23508b9955feef1f637770db40a9d74cba279dbdf77f033ea13517bde5a`).

### Receive a newly published album original on the Windows desktop

To run the other side of this album on a real GNOME desktop, use the
[paired desktop procedure](../../README.md#exchange-photos-between-gnome-and-windows).
It uses the same Windows DVD and checks the mappings on both desktops.

Add `--mirror` when preparing the DVD for the `81f5b6b` control. For a
desktop that displays the synchronization scope for named and unnamed
albums, add `--mirror --scope-hints`. Use a new output directory and start
the same supervisor and standard-user console described above.

After the original upload and restart checks, the editor changes the same
source to bidirectional sync for **Windows Camera**. The control explicitly
enables **Include subfolders**. The revised desktop must show the scope for
an empty album and the scope for a named album, with the old checkbox absent.
Once the watcher has inventoried the selected folder, an independent host
client uploads a fresh PNG directly to the private server and adds its ID to
the existing album. The PNG begins on the host. The guest has no copy on
its DVD. The serial relay returns HTTP 404 for the Socket.IO routes, so the
running watcher uses its disconnected album poll. The desktop must download
the original, then upload another PNG created in the root. A distinct PNG
created in a child directory must stay on NTFS.

The following desktop process must report three unchanged files, zero uploads
and zero downloads. The host checks both inventories, the complete album
membership and all three originals. The guest checks the transfer directions,
NTFS identities, unchanged transfer clock and the excluded child. The
request log must contain one download of the independently published original
and two uploads from the desktop across the four sessions.

On `81f5b6b`, Windows showed **Include subfolders** as enabled for the
named mirror. Immich returned exactly three originals, and the nested PNG
kept its original NTFS identity without a mapping. The desktop reported
one download, one later upload, and three unchanged files after restart.
The native control report
`artifacts/rust/local-windows-server-2025-x64/20261202/real-immich-mirror-control-03/verified.json`
has SHA-256 `2a71d793c181821d00bdb356a3f698d2f932c5882620caaec3e10519ef35068f`.

At `18f3d65`, the packaged Windows editor displayed both scope messages.
It downloaded the independently published original, uploaded the new
root file and kept the nested PNG local. On the fourth launch the new
editor and worker reported three unchanged files, zero transfers and zero
failures. The server returned the same three asset IDs, album memberships
and original bytes. The local NTFS identities and account clock survived.
The 2048 MiB Windows guest shut down normally. The SHA-256 of
`artifacts/rust/local-windows-server-2025-x64/20261202/real-immich-mirror-18f3d65-03/verified.json`
is `d676596295ac42869ec5858aee1b9437c3b090ca881b116cf2da6950d2f3d457`.

### Sync unassigned and album originals on the Windows desktop

Use the [Windows first-launch procedure](#windows-first-launch-against-immich-342)
with a new output directory. Add `--library` when preparing the DVD, then
start the same supervisor and run `D:\run.cmd` from the standard-user
desktop. The host creates one album on the disposable Immich 3.4.2 server
and publishes two distinct originals. It adds one to the album and leaves
the other unassigned. Both start on the host.

The Windows editor adds an empty NTFS folder, selects **Bidirectional sync**
and leaves **Immich album** blank. The watcher must place the first pair in
the root and the album subfolder. While that watcher runs, the observer adds
one distinct local PNG in each directory. After each normal Quit, compare all
four server originals, their UUIDs and the membership of the album and the
unassigned library with the NTFS paths and SQLite rows. The next editor
and worker must query the server again and report four unchanged files.
The host counts the two original downloads and the two uploads across
both sessions.

On the packaged `18f3d65` desktop, Immich returned the four expected PNGs
byte for byte. The two root originals remained unassigned and the two others
belonged to **Window Archive**. Both launches showed the unnamed album
scope. After the second launch the desktop reported four unchanged files,
zero pending and zero failed. The four NTFS IDs, all SQLite mapping fields,
the transfer clock and the saved configuration matched the first session.
The guest shut down normally at 2048 MiB. The native receipt
`artifacts/rust/local-windows-server-2025-x64/20261202/real-immich-library-18f3d65/verified.json`
has SHA-256 `e54a528aa687581beb93ab28d9cbcb247aab22bdb66c37597d7dfbef2de663f0`.

### Show the saved API key on Windows

Follow the [local Windows first-launch procedure](#windows-first-launch-against-immich-342).
Use `--key-display fixed` when preparing the medium with [real_immich.py](real_immich.py).
The [observer](key_display.py) uses a fresh test profile and reads the native
controls before and after **Show API key**. It compares the explicitly copied
value, an unsaved replacement, a saved replacement after restart and the
editor's response when another worker changes the saved key. The earlier
`8ebadc8` package uses `--key-display control`.

To check the switch from WPF, select the retired synthetic WPF profile
overlay from the [installed-profile switch](#ordinary-launch-after-a-manual-profile-import).
Use `--key-display imported --wpf-seed "$seed"`, where `$seed` is the
matching `installed-profile-import-01/seed/guest.json`. The retained pair
under `artifacts/rust/local-windows-server-2025-x64/20261130/` uses
`installed-profile-powercut-01/runtime-control` as the read-only parent for
a fresh guest overlay. The [import observer](key_import.py) compares the
original NTFS file, the mapping, the account clock and the import receipt
across two ordinary launches.

### Downloads alongside a reserved album title on Windows

Follow the [local Windows first-launch procedure](#windows-first-launch-against-immich-342)
and pass `--reserved-album fixed` when preparing the medium. Use
`--reserved-album control` with `32bf9ce`. The [observer](reserved_album_immich.py)
publishes three distinct PNGs to disposable Immich 3.4.2. One is unassigned,
one belongs to **Family album** and one belongs to **.ifw-internal-test**.
The [Windows desktop](reserved_album_immich.ps1) opens a private
bidirectional folder with an empty album field. Inspect the download and
failure counts in Overview, then quit normally. The host compares the
remote memberships and original bytes with the NTFS files and SQLite rows.

The host renames the reserved album to **Recovered album** while the
editor is closed. The observer records the transfer count from Overview
and waits for the pending count to reach zero. A later scan can report
the first two files unchanged after checking their readiness. Check that
the third launch reuses the same three NTFS files, mappings and transfer
time. The same guest runs the
[mapped-album watcher trial](../../reserved_album.py) against its loopback
peer. The fixed package also exercises duplicate album titles and the
reserved, overlong and fallback original filename cases. In the
[owned-album trial](../../reserved_album_owned.py), park the original
empty NTFS directory outside the mirror and create a replacement during
the incomplete inventory. After the other title is corrected, removing
the replacement must leave the original album and its member on the server.

### A backslash and an underscore in Windows album titles

Prepare the [Windows first-launch trial](#windows-first-launch-against-immich-342)
with `--album-separators --previous-package "$previous_windows_zip"` and the
current Windows x64 ZIP. Supply the archived `c432f31` package for the
previous version. The current desktop downloads `photo.png` from the real
Immich album `Family\2026` into `Family_2026`. Its fresh profile must
reopen without creating a second album. On a separate profile the previous
desktop creates an empty album named `Family_2026`. Verify its ID and
empty membership, then publish a different `photo.png` into that album.

The [title collision trial](album_separator_immich.py) checks the first
mapping with both editions of the editor. The current editor receives an
unassigned photo and a photo in an independent album while the destination
is ambiguous. Reopen the editor before renaming the second Immich album
and once again after receiving its original in a separate NTFS folder.
Compare member IDs, original bytes, mapping rows, file and directory IDs
and the server's original requests across those starts. The same guest
runs the [single-file move trial](../../file_moves.py) and the
[257-photo rename with guards](../../large_folder_moves.py).

On `8fb49b5`, all eight desktop starts passed. The older worker created
the only extra album. The candidate kept the original mapping and both
distinct photos after the second title was corrected. The NTFS move checks
passed on the same package. See
`artifacts/rust/local-windows-server-2025-x64/20261203/album-separators-03/verified.json`.
In a separate 2048 MiB overlay the [guided WPF import](#first-import-offered-by-the-ordinary-windows-desktop)
kept the shipping photo and its clock, uploaded one new original, and
reported both files unchanged on restart. The receipt is
`artifacts/rust/local-windows-server-2025-x64/20261203/guided-import-8fb49b5-01/verified.json`.

### Optional and required album permissions on Windows

On a fresh Server 2025 x64 VM, run the
[local installer](../../../windows-local/desktop-connection/README.md)
with the selected ZIP and the receipt for its two matching package builds.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial cleanup-permissions --storage encrypted-local --guest-ram-mib 3072
```

The standard account uses separate profiles for `album.update`, `asset.read`
and `asset.download`. A private HTTP peer refuses one permission per profile.
For the last two, the only edit that makes the denial blocking is enabling
local deletion after upload. The [live settings check](../../windows_live_apply.py)
holds an earlier key's successful response while the user changes the key.
Also check the delayed denial while the folder settings change. After each
restart compare the saved folder, NTFS identity, bytes, upload count, database
row and account clock with the successful upload before the refused edit.

For the historical album-only comparison on the original disposable overlay,
use the following procedure.

Follow the [local Windows first-launch procedure](#windows-first-launch-against-immich-342)
with a new output directory. Add `--permission-report fixed` when preparing
the DVD with [real_immich.py](real_immich.py). Use `--permission-report control`
for the earlier `c0ad020` package. The [private HTTP peer](permission_report.py)
returns HTTP 403 for the `album.update` probe and accepts the other nine
permissions. It runs inside the disconnected Windows guest.

The [native editor observer](permission_report.ps1) checks an upload-only
folder with the album field empty, saves a change and reopens it. It then
selects bidirectional sync and enters an album name. Check the explanation
beside `album.update`, the status of the entire permission check and whether
**Save and apply** keeps the original watcher and saved YAML after the
required refusal. A delayed response tests changing the folder mode while
the earlier check is still running. A third launch reads the saved upload
folder and checks its permissions again. Each session records the complete
visible summary from Windows UI Automation. The older editor appends
` · API key Passed` to that summary.

### Resume a queued upload after editing the file filter

On the disposable Windows x64 console, run the [editor trial](pending_filters.py)
with the extracted desktop and worker as its two arguments. Copy
`pending_filters.py`, [its UI observer](pending_filters.ps1),
`launch_controls.ps1`, `windows_editor.py`, `windows_guest.py`,
`worker_flow.py` and `upload_new_stop.py` together when staging a test DVD.
The profile starts in `uploadNew` mode with a JPG and PNG filter. The peer
refuses an observed PNG. The trial clicks **Stop watching**, reverses the
extensions in **Folders**, confirms **Save and apply** and resumes the watch.
Compare the two accepted originals and their SQLite IDs after quitting and
reopening the editor. The original JPG and a JPG added during the pause
should stay in the local folder. The former package at `9bada23` can be
tested with `--expect-old-loss` to observe the missing queued upload.

For the [account and folder return trial](../../upload_new_legacy_scope.py),
also stage `upload_new_legacy_scope.py` alongside `upload_new_stop.py`.
Run `python.exe -B upload_new_stop.py CURRENT_WORKER --legacy-scope-from
PREVIOUS_WORKER` in the guest with `9bada23` as the previous worker.
Compare the old queued NTFS original with the transfers and stored mappings
after returning to the account, restoring its initial configuration or
returning to the previous folder. To see the stale upload, use `9bf70e5`
as the current worker and add `--expect-stale-return`.

### Manual scan after an external folder change

Follow the [local Windows first-launch procedure](#windows-first-launch-against-immich-342)
using `--scan-revision fixed` when preparing the medium. Use
`--scan-revision control` with the old `21ace17` package. The
[observer](scan_revision.py) stops the watcher, saves a different NTFS folder
through a second worker and leaves a distinct original in each folder.
The [UI check](scan_revision.ps1) reads the displayed folder before and after
the first **Scan once**. On the fixed package the host must see zero requests
on refusal and on reload. Confirm the editor is idle after reload, explicitly
scan the newly displayed folder, then quit and reopen. Compare the returned
Immich original with the NTFS source, SQLite asset ID and transfer clock.

### Receive a photo alongside a Linux-only filename on Windows

Follow the [Windows first-launch procedure](#windows-first-launch-against-immich-342)
with a fresh directory for each build. Pass `--filename-case control` to
`real_immich.py` for `18f3d65` or `--filename-case fixed` for the
corrected package. The normal Windows editor first uploads a PNG and reopens
its saved profile. The host then uploads two originals through the regular
Immich API into the same album. One is named `regular-sibling.png`, and the
other has the literal Linux filename `Roll One\Slide Two.png`. Read both
names and originals back from Immich before switching the Windows source
to bidirectional sync.

The control checks for a local file named `Slide Two.png`. The corrected
desktop must download only the regular sibling. The Linux-only original
must remain in its album with the same bytes and UUID. Compare the full
directory, SQLite rows, NTFS identities and original requests after Quit
and a normal restart. The previously uploaded file must keep its mapping
and the server must retain all three originals.

The fixed trial also runs [three native filename checks](../../remote_filenames.py)
with the same packaged worker on NTFS. They cover a reserved name, a long
name in a new album and a server returning only the original path. Each
uses a fresh profile and a loopback peer. The supervisor saves their results
in `worker-reserved.json`, `worker-new-album.json` and `worker-original-path.json`.

To exercise an existing NTFS profile, add `--filename-case upgrade
--previous-package "$previous_windows_zip"` when preparing the DVD with the
corrected package. The old editor and worker create and reopen the flattened
mapping. After both exit, the observer replaces the two portable executables
and reopens that same profile twice. The original leaf file, its server ID,
mapping and NTFS identity must survive both launches without another transfer.

On `18f3d65`, Immich returned the literal Linux filename while NTFS held
`Slide Two.png` in the selected directory. The downloaded bytes and UUID
identified the same server original. The regular sibling also arrived.
The next desktop reported three unchanged files and zero transfers. The native
control report `artifacts/rust/local-windows-server-2025-x64/20261203/remote-name-control-02/verified.json`
has SHA-256 `786b22716ec34f1124ae0b9d7c18d7581c03f351751a7af15050decae63049ab`.

On `21ace17`, the fresh NTFS mirror downloaded only `regular-sibling.png`.
The original Windows upload and the new sibling kept their bytes, mappings
and file IDs. Both desktop sessions identified the full Linux filename in
the visible sync error. The second session queried the server again with
zero original downloads. Immich still returned the three original PNGs
and their original album membership. In the separate NTFS checks, both the
reserved name and the 300-byte name allowed the two regular originals
through while preserving the previous local photo. When the peer supplied
a usable name, the same asset ID downloaded successfully. With only
`originalPath` supplied, the worker also left the unsupported photo on the
server. The 2048 MiB Windows guest shut down normally. The complete report
`artifacts/rust/local-windows-server-2025-x64/20261203/remote-name-fixed-02/verified.json`
has SHA-256 `8f02bc28e547502fdaee15984abca3eb1905ff3ea03cd8fe229e0d21344a8ad3`.

In the upgrade trial, `18f3d65` downloaded the Linux original as
`Slide Two.png`. Two new `21ace17` editors and workers reopened the same
profile. Each named the unsupported server filename, queried Immich and
transferred zero originals. All three Windows files kept their content,
NTFS file IDs, timestamps and SQLite rows, including the asset ID of the
old flattened name. The saved configuration revision and transfer clock
remained stable. The native upgrade report
`artifacts/rust/local-windows-server-2025-x64/20261203/remote-name-upgrade-02/verified.json`
has SHA-256 `cf1ae7043f39b953a8495074f5c55add8ca672ac92d657e367bb082c2b831c3f`.

## A configured album is missing on Windows

Run the [Windows Overview trial](missing_album.py) as the dedicated standard
user on the unlocked, disconnected 2048 MiB Windows x64 guest. Supply the
extracted portable pair from the same commit. The guest needs Python 3.12
or later to record NTFS creation times. Retain the prototype QA directory
structure or put the following files together on the test medium.

- From the Windows handover directory, copy `missing_album.py`,
  `missing_album.ps1` and `launch_controls.ps1`.
- From the prototype QA directory, copy `windows_guest.py`, `windows_editor.py`,
  `missing_named_album.py`, `duplicate_album_titles.py`, `duplicate_names.py`,
  `download_order.py` and `sync_flow.py`.

```powershell
python.exe -IB .\missing_album.py .\portable\immich-folder-watch.exe .\portable\immich-folder-watch-worker.exe
```

With the earlier `289cac0` pair, append `--expect-silent` to observe the
original English and German Overview after the initial album query.
The ordinary test uses two fresh profiles with a bidirectional folder
pointing to the absent album **Camera**. In the English session the peer
publishes the album and one original, withdraws it after the download
and restores it after restarting the editor. The German session adds a
local photo, allowing the running watcher to create its configured album.
The observer reads the current message above the last scan in the visible
window, checks both watchers across restart, and compares the transferred
bytes, album membership, NTFS identity and times, SQLite rows, and saved
account clock with the peer's original requests.

On `289cac0`, both languages showed a successful empty scan. On `f881c67`,
the English Overview named **Camera** and displayed all three remedies.
Publishing the album downloaded `downloaded.jpg` once. Removing the album,
restarting the editor and restoring the album preserved the original NTFS
file and SQLite row. The German Overview displayed the translated guidance.
Adding `arrival.jpg` uploaded the original, created **Camera** and assigned
the asset once. Both restarted watchers retained the transfer clock.
The native receipts are
`artifacts/rust/local-windows-server-2025-x64/20261203/missing-album-control-289cac0-02/verified.json`
and `artifacts/rust/local-windows-server-2025-x64/20261203/missing-album-fixed-f881c67-01/verified.json`.

A separate `f881c67` Windows session left the album field empty and ran
against Immich 3.4.2. The desktop downloaded two PNGs and uploaded two.
The two root originals stayed unassigned and the other two belonged to
**Window Archive**. The second launch reported four unchanged files.
The host compared the four server originals and memberships after both
sessions and confirmed the preserved NTFS identities and SQLite mappings.
See `artifacts/rust/local-windows-server-2025-x64/20261203/real-immich-library-f881c67-01/verified.json`.

## Upload order for files with equal modification times

Run the [ordinary Windows desktop trial](upload_order.py) with the portable
pair on the disconnected 2048 MiB Windows x64 console. It compares
**Oldest first** and **Newest first**. Each run admits two equally dated
photos in separate scans while an earlier batch drains and a refused upload
awaits retry. The observer reads the transfer count from the visible editor,
records its worker process, checks the HTTP bodies and SQLite mappings, and
reopens the same profile to count repeat requests.

For the shipping comparison, reuse the authenticated Windows MSI and
runtime inputs from [Remote file dates on NTFS](#remote-file-dates-on-ntfs).
Build the logging adapter against those MSI assemblies with the pinned SDK.

```sh
python3 -IB tools/rust-qa/prototype/shipping-handover/windows/upload_order.py prepare \
  --shipping "$shipping_inputs" --sdk "$sdk" --output "$queue_observer"
```

Copy `upload_order.py`, `upload_order.ps1`, `launch_controls.ps1`, `remote_time.py`,
the shared `upload_queue_order.py` and `overlapping_uploads.py`, `windows_editor.py`,
`windows_guest.py` and `dotnet/OverlapReference.cs` to the guest, along with
the portable package. Keep the directory structure or place the observer
source and the scripts in one directory. The following commands compare the
previous package and the original .NET worker, then check the current desktop
in fresh synthetic profiles.

```powershell
python.exe -IB .\upload_order.py trial .\previous\immich-folder-watch.exe .\previous\immich-folder-watch-worker.exe --previous --shipping .\shipping --observer .\queue-observer
python.exe -IB .\upload_order.py trial .\current\immich-folder-watch.exe .\current\immich-folder-watch-worker.exe
```

In the local 2 GiB Windows Server 2025 guest, both sort directions on
`f881c67` showed the queue grow to 26 and then 27 in the ordinary desktop.
The later-arriving `a-arrived-second.jpg` reached the peer first. With
`e581dd7`, the peer received `z-arrived-first.jpg` first in both directions.
The originally refused upload succeeded last. Each case had 27 committed
asset IDs and 27 matching success log entries. A second desktop process
reopened all 27 files without sending another upload.

The same packaged workers also ran `upload_queue_edits.py` with its default
case and with `--selected-batch`. They checked the current bytes, asset ID,
NTFS file ID, modified time and a cold restart after the file changed. The
default case reopened 27 mappings and the selected three-file batch reopened
three. Both sort directions kept the earlier admission on `e581dd7`.
The Windows packaging receipt is
`artifacts/rust/prototype/e581dd7/checks/windows-queue-package.json`.
The native comparison receipts are in `queue-order-prior-f881c67-02` and
`queue-order-fixed-e581dd7-01` under
`artifacts/rust/local-windows-server-2025-x64/20261203/`.

To compare the installed WPF desktop directly, use a fresh overlay of the
installed 3.0.4 WPF seed from the [installed-profile switch](#import-an-installed-windows-profile-into-the-portable-application).
The guest needs the original seed receipt, its prepared PowerShell 7 tray
helper and the current [installed WPF trial](installed_queue_order.py).
Place `quit.ps1` beside the trial. It parks the fingerprinted synthetic
donor, runs both sort orders with WPF's daily file logger, selects **Quit**
in each process's own tray menu and restores the donor. Each launch reads
only the lines appended by that WPF process.

```powershell
python.exe -IB .\installed_queue_order.py .\current\immich-folder-watch-worker.exe .\wpf-seed.json
```

The installed WPF 3.0.4 Overview showed 28 of 28 attempts after the initial
HTTP 503. During the tray shutdown on this particular guest, Windows recorded
exit `0xc0000006` in `System.Private.CoreLib.dll`. The WPF executable and MSI
matched the original release hashes. On a subsequent trial the PowerShell 7
tray helper failed inside Roslyn before it could confirm Quit. The direct
Windows WPF ordering and restart comparison is incomplete. The optional
`--record-runtime-exit` stores the observed WPF error and its matching
process event if it occurs during Quit, and allows a second launch for
comparison. The default run requires a clean exit.

The native WPF screenshot is in `queue-order-installed-e581dd7-03`.
`queue-order-installed-e581dd7-04/guest.json` contains the Windows application
error. The final `queue-order-installed-e581dd7-05/stopped-read.json` records
the original seed config and database hashes after shutdown. Two earlier
attempts using the extracted MSI assemblies ended with Windows stop code
`0x1E`. Their screenshots and incomplete-run records are in
`queue-order-control-f881c67-01` and `queue-order-msi-f881c67-01`.
All of these paths are under the same local `20261203` evidence directory.
The [guided WPF profile switch](#import-an-installed-windows-profile-into-the-portable-application)
completed with one new upload and two unchanged files on the next launch.
Its receipt is `guided-import-e581dd7-queue-01/verified.json`.

## Download recovery after freeing space on NTFS

Create a separate 1152 MiB NTFS image for the disposable test guest on the
Linux host. [The volume generator](space_volume.py) creates an ordinary new
file, labels its MBR partition `IFWRESERVE` and writes a random marker.

```sh
python3 -IB space_volume.py space.raw > volume.json
qemu-img create -f qcow2 -F raw -b "$PWD/space.raw" space.qcow2
```

Attach `space.qcow2` to the offline 2048 MiB Windows guest as a removable
USB storage device. Include `volume.json`, the shared
[download fixture](../../download_free_space.py) and its imports on the
test DVD. Reuse the ordinary Windows editor and guest helpers,
[the NTFS allocation information structure](../../windows_delete_name.py),
`launch_controls.ps1` and `missing_album.ps1`, beside [the native trial](free_space.py).

```powershell
python.exe -IB .\free_space.py .\current\immich-folder-watch.exe .\volume.json --language de
```

Repeat with `--language en`. Use `--previous` and the `e581dd7` pair for
the generic transport-error control. The standard user creates a bounded
filler in a fresh directory on the marked volume. The trial measures its
actual allocated size and the caller's available bytes. It checks the
current Overview, staged files, SQLite mappings and transfer clock while
space is below 1 GiB. It frees the filler and lets the watcher's next
request through the loopback peer. The
same watcher must commit the original and clear the error. A second
desktop session must reopen it and send no further request for its bytes.

On the local Windows Server 2025 x64 guest, the `e581dd7` control showed
`Immich request failed (Transport)` beside the actual NTFS filename.
With `27e52c1`, both English and German Overview messages named the file,
explained the reserve and recommended freeing enough space to leave 1 GiB
after the download. The guest measured 1,065,349,120 bytes available in
the German case and 1,065,353,216 bytes in the English case. Releasing
the filler made 1,190,748,160 bytes available in each case.

While the reserve blocked the download there was no original, partial
file, mapping or account clock at the completed check. The peer delivered
18 original responses over 4.149 seconds in the German trial and 15
over 3.455 seconds in the English trial. After freeing space, exactly one
further response supplied the 27-byte original in each language. The
same watcher saved the file, mapping and clock. A cold start preserved
the NTFS identity and received no additional body.
The source-matched portable ZIP was produced twice with SHA-256
`68f4080f6c70d2ce528cbe82351b08ed0b3f415529846387ddcb953098bd1ac6`.
The verified receipts are in `download-reserve-old-e581dd7-03` and
`download-reserve-new-27e52c1-01` under
`artifacts/rust/local-windows-server-2025-x64/20261203/`.
The same ZIP also passed the guided import of the retired WPF 3.0.4
profile in `guided-import-27e52c1-reserve-02/verified.json`. The first
Rust scan retained the WPF original and its NTFS identity. The desktop
uploaded one new photo, quit and reopened with both files unchanged.

### Download another photo while the destination is full

Use the same marked USB image, standard account and native pair as in the
reserve trial. Add [space_retry.py](space_retry.py) and the shared
[two-album peer](../../reserve_retry.py) to the DVD. In the first command the
ordinary desktop watches a folder on the marked volume and an independent
folder in the standard user's temporary directory. Only the marked volume
receives a filler. The two albums share a one-photo batch and a 12-second
scan interval.

```powershell
python.exe -IB .\space_retry.py .\current\immich-folder-watch.exe .\volume.json --language de
python.exe -IB .\space_retry.py .\current\immich-folder-watch.exe .\volume.json --periodic
```

Repeat the desktop case with `--language en`. Pass `--previous` to the
desktop case with the `27e52c1` package to measure its immediate retries.
Publish the later photo after the first failure and wake the independent
folder. The peer records the asset ID, byte count, SHA-256 and monotonic
time of each original it serves. The trial compares those receipts with
the files, SQLite mappings and transfer clock while the destination
remains full, after freeing it and after restarting the editor.
The `--periodic` case places the blocked destination at source 17 and
checks the packaged watcher's own counts for 16 native subscriptions and
one periodically scanned source.

On the local Server 2025 x64 guest, the `27e52c1` desktop received 74
complete HTTP 200 responses for the blocked original over 18.834 seconds.
The shortest interval was 0.188 seconds. The independent folder received
its photo 0.203 seconds after publication. With the blocked folder at
source 17, the same package requested its original once during the first
four seconds and recovered 6.019 seconds after space became available.
The HTTP receipts and the post-restart file and database identities are
in `reserve-retry-old-27e52c1-01/verified.json` in the same Windows
evidence directory.

A second run kept source 17 below reserve for 14.054 seconds. Its three
responses arrived at 0, 10.059 and 12.061 seconds. The recovered download
finished its response at 22.115 seconds. In the native desktop case of
that run, the blocked destination received 79 responses in 20.181
seconds. The receipt is `reserve-retry-old-27e52c1-02/verified.json`.

On `a46f9ad`, each desktop requested the blocked original once while
NTFS had 1,065,353,216 bytes available. The German desktop stayed below
reserve for 19.455 seconds and the English desktop for 16.967 seconds.
The other album supplied its photo 0.018 and 0.041 seconds after
publication, respectively. Both desktop sessions kept the warning,
including the blocked file's path, after the healthy transfer. The
original watcher recovered 0.596 and 3.086 seconds after the filler
was removed. Each cold start reopened both files with unchanged NTFS
identities and no further transfers.

The separate worker trial recorded one request from source 17 over
14.090 seconds below reserve. Its next request succeeded 5.969 seconds
after space was freed. The verified desktop and worker observations are
in `reserve-retry-new-a46f9ad-02/verified.json`, SHA-256
`e8584134fe3afb6dd2e1cd54d6131ed8435faf92b2f69ac54b5693404aa4ed30`.
The report also identifies the first observation in
`reserve-retry-new-a46f9ad-01/guest.json`. Its file reader encountered
an NTFS sharing refusal while the product was publishing the healthy
photo. The second observation waited for its SQLite mapping to commit
before inspecting the bytes.

The same ZIP passed the retired WPF 3.0.4 profile switch. The first
Rust scan recognized the WPF original. The next scan uploaded one new
photo, and the restarted editor reopened both files without a transfer. See
`guided-import-a46f9ad-reserve-01/verified.json`.

The local guest also synchronized with the isolated Immich 3.4.2 server
through its serial relay. Two Windows uploads returned HTTP 201 and the
independently published album original returned HTTP 200 exactly once.
All three 378-byte originals retained their IDs, hashes and album
memberships. After restarting the mirror, the editor reported three
unchanged files. The receipt is `shared-album-spot-a46f9ad-01/verified.json`.

## Open a synchronization failure from the Windows notification

Run the [notification observer](notification_action.py) as the dedicated standard
user on the local Windows x64 console. Supply the extracted portable desktop
and its sibling worker. Keep the prototype QA directory structure on the
test medium, or place `notification_action.ps1`, `notification_surface.ps1`, `notification_settings.ps1`,
`launch_controls.ps1`, `windows_editor.py`, `windows_guest.py`, `windows_tray.py`,
`download_order.py`, `sync_flow.py`, `duplicate_names.py`,
`duplicate_album_titles.py` and `missing_named_album.py` beside the observer.

```powershell
python.exe -B notification_action.py .\immich-folder-watch.exe
```

The observer starts a private mirror and hides the editor from Settings. The
current-package trial first disables HTTP in the unsaved Connection draft.
The saved loopback profile continues to permit HTTP. The guest checks the
normal Windows notification switches after the editor is hidden, then
publishes a synthetic original that consistently answers HTTP 503. It
restores the original Windows notification preferences at the end.

The [shell observer](notification_action.ps1) reads the visible generic
message and resolves the body to physical coordinates owned by the Windows
shell. It clicks the notification and reads the resulting page in the
original window. It also checks the watcher process, the detailed error for
the NTFS photo and the unsaved draft. The peer then serves the original once.
The final checks reopen SQLite and compare the file hash and saved YAML.
Pass `--previous` with `a46f9ad` to check the former message and return to
Settings. If a banner times out, the observer also checks Notification Center.
An ordinary reopen after a missing notification is recorded separately and
the click trial fails.

On the Windows Server 2025 x64 console, Explorer displayed both real banners.
Clicking the old `a46f9ad` notification reopened Settings. Clicking the
`49c8737` notification opened Overview in the original HWND `131478`.
Watcher PID `4972` remained active. Only Overview showed the full NTFS path
and HTTP 503. The draft HTTP switch remained off while the saved profile
still allowed HTTP. After 13 refused original requests, one HTTP 200
supplied the 54-byte file. SQLite held the matching asset ID, and the next
inventory reported one unchanged file. The editor discarded the draft at
Quit and exited with code 0. Both Windows notification switches returned
to their observed initial values.

The guest receipts, screen captures at the click, and powered-off overlay
checks are in `artifacts/rust/local-windows-server-2025-x64/20261203/`
under `notification-action-control-a46f9ad-10` and
`notification-action-fixed-49c8737-01`. The same physical click on
`1d00741` again opened Overview in the original window, preserved the
unsaved HTTP setting and downloaded the original after 13 refused requests.
Its receipt and screenshot are in `notification-action-fixed-1d00741-01`.

## A Windows desktop notification was refused

Run the [delivery trial](notification_delivery.py) on a fresh overlay
of the same local Windows Server 2025 x64 guest. Include the modules
listed above and [notification_delivery.ps1](notification_delivery.ps1)
on the read-only medium. The trial restarts the dedicated test user's
Explorer in the disconnected guest session.

```powershell
python.exe -B notification_delivery.py .\immich-folder-watch.exe
```

The test holds a required album permission response from the private server.
It identifies the Explorer process through the current taskbar and verifies
the process image, user and session before stopping that process. The
server releases its HTTP 403 as the old Explorer exits. The product's
specific diagnostic records a negative return from
`Shell_NotifyIconW(NIM_MODIFY, NIF_INFO)`. The observer requires that
diagnostic and verifies the replacement Explorer taskbar in the same session.

The editor must report the delivery problem separately from its healthy
mirror. The original watcher downloads a new photo and commits its mapping
while the delivery message is visible. The observer reopens Settings in
the same window and compares the unsaved log directory and the saved YAML.
It then stops the watcher, restores the original setting and requests a scan.
The restored shell must show the scan-completion banner. The delivery
message must clear in the same editor. A cold restart and a second refused
permission check exercise the regular access warning. The observer checks
the original bytes, file identity, SQLite mapping and clock. Use
`--previous` with `49c8737` to measure the former stderr-only rejection
and independent download.

The `49c8737` control recorded the native rejection while Explorer PID
3580 exited. Its replacement owned the taskbar as PID 3816. The original
watcher received the independent 65-byte photo once and committed its
Immich ID. The editor displayed no delivery guidance and retained the
unsaved log directory. The receipt and shutdown record are in
`artifacts/rust/local-windows-server-2025-x64/20261203/notification-delivery-control-49c8737-01`.

With `1d00741`, Explorer PID 1156 exited during the pending permission
check. The product recorded the native rejection. Explorer PID 2208 then
owned the taskbar. Overview showed the delivery guidance and the ordinary
media status. Watcher PID 2516 downloaded `continued.jpg` once. SQLite
recorded the 65-byte original, and Settings retained the log-directory
draft. The next scan-completion banner cleared the guidance in the original
editor. After a cold start, Windows displayed the regular connection warning
for a second HTTP 403. Both accepted banners produced a shell show callback.
The guest exited through ACPI and preserved its backing images. The receipt
and three screenshots are in
`artifacts/rust/local-windows-server-2025-x64/20261203/notification-delivery-fixed-1d00741-04`.

## File and permission warnings in either order on Windows

Run the [combined warning trial](notification_order.py) with the portable
Windows x64 desktop and its worker. Copy the modules listed for the
notification click trial and [notification_order.ps1](notification_order.ps1)
to the same test medium.

```powershell
python.exe -B notification_order.py .\immich-folder-watch.exe
```

Each order starts a new editor with a private mirror. The peer refuses the
required album-update permission with HTTP 403 and a remote original with
HTTP 503. The test hides the editor from Settings before each new problem,
reads the actual Explorer banner and clicks it. Both warnings must appear
within five minutes. Repeated file errors and a second permission check in
the same interval must produce no additional banner.

Explorer's classic notification callback identifies the tray icon. When both
problems are active, the click opens Overview with the current file error.
**View connection check** must open Connection with the individual denied
permission. The test then restores the original and verifies its bytes,
the SQLite mapping and transfer clock in the original watcher. Run with
`--previous` against `1d00741` to confirm that its shared interval suppressed
the second type in either order.

On the local Windows Server 2025 x64 guest, the `1d00741` control produced
one shell show callback per editor. The `2ed9f69` package produced two.
Explorer displayed the two generic messages 3.328 seconds apart when the
access check failed first, and 4.279 seconds apart when the download failed
first. Each running watcher later received exactly one 65-byte original.
The receipts and screenshots are in
`artifacts/rust/local-windows-server-2025-x64/20261203/notification-order-control-1d00741-02`
and the adjacent `notification-order-fixed-2ed9f69-01`.

The `3aa402b` package repeated both sequences on NTFS. The two shell
messages appeared 3.737 and 4.254 seconds apart. Each editor showed
`album.update · Failed` through **View connection check** and its original
watcher then saved the photo. The final screenshots and callback receipts
are in the adjacent `notification-order-fixed-3aa402b-01` directory.

## Keep the selected folder after an external reorder on Windows

Run the [native folder selection trial](folder_selection.py) with the
portable desktop and worker. Keep [folder_selection.ps1](folder_selection.ps1),
`launch_controls.ps1`, `notification_surface.ps1`, `windows_editor.py`,
`windows_guest.py`, `windows_tray.py`, the [shared album peer](../../gnome_folder_selection.py)
and its `missing_named_album.py` dependencies on the same test medium.

```powershell
python.exe -B folder_selection.py .\immich-folder-watch.exe
```

Stop the watcher in the test editor and select folder B. A separate worker
saves the reordered sources. The editor then refuses a manual scan using
the old revision. Reload the saved profile and verify the selected path
before editing its album. Both folders receive a different original. The
observer compares their bytes, album membership, SQLite mappings and NTFS
file identities across a cold start. Pass `--previous` with `2ed9f69` to
observe the former row-index selection and the resulting change to folder
A's album.

On the Windows x64 control, the editor showed Camera B and its album Beta
before the external save. After reload it showed Camera A and Alpha.
Changing the album at that point sent `from-a.jpg` to the edited album.
`from-b.jpg` stayed in Beta. The original bytes, two assignments and
restarted inventory are recorded alongside the screenshot in
`artifacts/rust/local-windows-server-2025-x64/20261203/folder-selection-control-2ed9f69-02`.

The `3aa402b` package kept Camera B and Beta selected after reloading the
same reordered profile. It uploaded `from-b.jpg` to the edited album and
`from-a.jpg` to Alpha. After a cold start both originals kept their NTFS
file IDs and their saved mappings. The first inventory reported two
unchanged files. Compare the receipt and screenshot in the adjacent
`folder-selection-fixed-3aa402b-01` directory.

## Remove a folder while the Windows watcher is running

Run the [native removal trial](folder_removal.py) with the portable x64 desktop
and worker in the same directory. Put [folder_removal.ps1](folder_removal.ps1)
on the test medium with the same PowerShell and Python dependencies as the
[folder selection trial](#keep-the-selected-folder-after-an-external-reorder-on-windows).

```powershell
python.exe -B folder_removal.py .\immich-folder-watch.exe
```

The initial watcher uploads one file from each of two folders into separate
albums. In **Folders**, select the second source, choose **Remove from watched
folders**, then **Keep folder**. Open the dialog a second time and confirm.
The saved profile, both mapped originals and the running watcher must survive
both the cancelled edit and the unsaved draft. **Save and apply** starts a
watcher for the remaining source. Create one new photo in each folder, reopen
the desktop normally, and repeat with another pair. Compare every original's
NTFS file ID and bytes, the full SQLite mappings and the exact upload and album
requests. Each new A photo advances the account clock once the transfer is
committed. The two new B photos remain local, and the original B photo keeps
its existing album membership.

### Undo an album edit after removing its neighbor

Run [folder_undo.py](folder_undo.py) with [folder_undo.ps1](folder_undo.ps1)
and the dependencies of the removal trial. The native editor changes folder
A's album to `aardvark album`, removes A, changes the remaining folder B's
album from `Beta` to `bravo album`, and sends Ctrl+Z to its focused album
field. Compare the displayed and saved album name, the server's membership
for one new B photo and its SQLite mapping after an ordinary cold restart.
On `3aa402b`, add `--previous` to check the former cross-folder undo.

```powershell
python.exe -B folder_undo.py .\immich-folder-watch.exe
```

### Distinguish a local rejection from an Immich permission warning

Run [folder_rejection.py](folder_rejection.py) and
[folder_rejection.ps1](folder_rejection.ps1) with the same dependencies.
Remove the last folder and select **Save and apply**. Compare the visible
local validation reason with the HTTP request log and Explorer's actual
notification callbacks. In the same editor, add the test path again and
make the private peer return HTTP 403 to the upload permission probe.
Check the specific `asset.upload` reason, the visible Explorer banner,
its ordinary click, the running watcher and the preserved original.
Use `--previous` with `3aa402b` to observe the local validation warning
consuming the cooldown before the real refusal.

```powershell
python.exe -B folder_rejection.py .\immich-folder-watch.exe
```

For a saved Windows proxy configuration, run the
[PAC draft test](routing_rejection.py) with the existing
[per-user proxy fixture](../../../realtime/windows_system_fixture.py),
its `verify.py` dependency and `windows_guest.py` on the test medium.
It proposes a valid folder edit and temporarily points the test user's
proxy setting to a loopback PAC URL. Compare the structured URL failure
from `check-draft` and `apply` with the diagnostic from `check`, then verify
the saved YAML and restoration of the original proxy settings.

```powershell
python.exe -B routing_rejection.py .\immich-folder-watch-worker.exe
```

The `3aa402b` Windows control uploaded B's photo to `aardvark album` after
one Ctrl+Z. The reopened editor displayed the same incorrect album. In the
independent last-folder trial the local rejection made no HTTP request, but
Explorer displayed the access warning. A genuine `asset.upload` denial
12.15 seconds later produced no second banner. The two control receipts
and screen captures are in `artifacts/rust/local-windows-server-2025-x64/20261204/folder-undo-3aa402b-01`
and the adjacent `folder-rejection-3aa402b-02` directory. The ordinary
removal trial in `folder-removal-3aa402b-02` preserved all six local files
through restart and recorded exactly four original uploads.

On `0892ad1`, four consecutive native Ctrl+Z inputs left the surviving album
at `Beta`. Immich's peer accepted B's original for that album, and the cold
editor displayed `Beta`. The empty draft made no HTTP request or Explorer
warning. Within 10.05 seconds, the real upload probe returned 403 and Explorer
showed the access warning. The same watcher stayed active and the original
photo, mapping and clock survived both rejections. With the test PAC set,
`check-draft` and `apply` returned a failed URL result and `check` named
`HTTPS_PROXY` in its diagnostic. The PAC peer received zero requests and the
original proxy setting was restored. The four results and five screenshots
are in `artifacts/rust/local-windows-server-2025-x64/20261204/folder-review-0892ad1-01`.

## Reopen the session log after a connection outage

On the offline Windows x64 Desktop Experience guest, extract the package
and run the [connection history observer](connection_history_ui.py) as
the standard console user. The [local installation procedure](../../../windows-local/desktop-connection/README.md)
can create the guest from the test ISO with 2 GiB of guest RAM and a separate
compressed in-memory disk. Keep [its PowerShell observer](connection_history_ui.ps1)
alongside it and retain the repository layout for `windows_editor.py` and
`worker_flow.py`. The trial uses an empty private folder and a loopback peer.

```powershell
python.exe -B connection_history_ui.py C:\ifw-ui\app\immich-folder-watch.exe --output C:\ifw-ui\result.json
```

In the ordinary editor, **Open logs** should show the first successful
ping, two HTTP 503 warnings, the final fallback error and the following
successful ping. After **Quit** and a second launch the viewer must show
the five original timestamps and messages. The test checks the peer's
requests and the empty transfer history.

## Read a failed connection check before the first transfer

Run the local Windows installer fixture with `--trial connection-details`.
The standard user's portable editor opens a configured, empty inbox with
logging set to None. On Overview, the observer reads **Server unreachable**,
the local check time and the HTTP 503 from the final fallback route. The
loopback peer then accepts the second ping route. The same Overview must
show **Server reachable**, a new time and a cleared error. The observer
compares both times with the native peer clock, confirms the original watcher
through Quit and reads the empty mapping and account tables.

To run this check after a portable directory update in the same guest, add
`--check-login-connection` to the `--portable-update-from` trial. The native
sign-in result is retained in `portable-signin.json` before the observer
starts a separate profile with the updated executable. The result for that
profile is saved as `connection-details.json`.

On GNOME use `gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY --check-logs connection-details`
for the same private peer and the German Overview.

On December 7, 2026 the `6a25a83` Windows editor displayed the failed
check at 07:53:02 and recovery at 07:53:32 in the same standard-user
session. Watcher 4236 stayed active until Quit. The preceding sign-in had
started the updated editor from `Portable Größe 50%=Fotos` with its original
profile and five asset IDs. The 2 GiB guest shut down normally. The local
receipts are in `artifacts/rust/prototype/6a25a83/checks/windows-portable-update/`.
On GNOME Shell 51.1, the German Overview displayed 08:53:17 and 08:53:47.
Each value stayed fixed during a second reading between requests. The two
screenshots and result are in `checks/gnome-connection-details-3/` under
the same revision. Both private diagnostic profiles had zero transfer
mappings and account clocks.
