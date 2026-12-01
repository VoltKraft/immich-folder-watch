# Resume a Rust checkpoint with the installed WPF desktop

Run this trial on the [disposable Windows x64 guest](../../../windows-local/README.md).
Use a new OS and UEFI overlay of the offline Server 2025 test installation, its
standard `ifw-test` console account and the single 3072 MiB guest slot.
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
supervisor then cuts power. The cold boot reads SQLite before invoking the
worker and checks the old mapping and account clock against WPF. The host
peer matches the retransmitted original and returns HTTP 200 with the same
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
