# Private x64 candidate checks

Use build `cf96c667483b4b6d4bffa360eac7872e8fbd4976` with disposable
accounts, synthetic photos and an isolated Immich server. The
[acceptance record](acceptance.md#candidate-build-evidence) distinguishes
the automated results from the outstanding checks. This is a private
test build. The Flatpak uses the shipping ID. Never point either build
at a production profile or server.

Save the [original Actions archives](candidate-artifacts.md) and their SHA-256 values before the
14-day retention period expires. Verify each download against the Actions
digest before extraction. Match the Git revision in the receipts, then
compare the installed files with the package inventory. Keep the results
under a fresh directory per run. Record OS, session, storage, GPU, scale,
build, timestamps, expected and actual outcomes. Keep credentials, settings,
database contents and raw desktop recordings out of issue reports.

## Windows x64

Use the [Server 2025 Desktop Experience VM guide](../../tools/rust-qa/windows-local/README.md)
and a healthy backing on reliable storage. Exclude both backing chains
with recorded Btrfs errors. Use a standard account for desktop operation.
Keep MSI administration in the disposable VM.

1. Extract the x64 [payload, compiler, sources and final MSI](../../tools/rust-qa/prototype/msi/README.md#compile-a-current-x64-and-experimental-arm64-pair).
   Keep the package receipt with the ZIP and use the separate
   `desktop-consumer-windows-x64` build for Job Notebook. Run the
   [disconnected reconstruction](../../tools/rust-qa/prototype/offline/windows/README.md)
   against the original digests.
2. Follow the [portable login update](../../tools/rust-qa/windows-local/desktop-connection/README.md#updating-the-portable-directory-with-login-startup-enabled).
   For the command below use the `170eb55a` control ZIP with SHA-256
   `b8fa6dcfc16b6400d06d31f4da1ab8de7a82872d492c2953077ff629b9643db8`,
   its original double-build receipt and the pinned VC++ installer. Set
   the input paths as in the VM guide. Run from the Linux host checkout.

   ```sh
   driver=tools/rust-qa/windows-local/desktop-connection/install.py
   python3 -B "$driver" "$windows_iso" "$python_zip" "$product_zip" "$package_receipt" "$new_evidence" \
     --trial three-folders --storage encrypted-local \
     --portable-update-from "$previous_zip" "$previous_receipt" "$vc_redist_x64" \
     --check-launch-aliases --check-portable-login-peer --check-cleanup-permissions \
     --consumer-build "$notebook_compiler_output"
   python3 -B "$driver" "$windows_iso" "$python_zip" "$product_zip" "$package_receipt" "$consumer_evidence" \
     --trial desktop-consumer --storage encrypted-local --consumer-build "$notebook_compiler_output"
   ```

   Verify the relocated Startup shortcut, one writer after sign-in, all
   five asset IDs and a new upload. Check the hidden job, independent
   settings, tray activation, Quit and restart of both applications.
3. Exercise the [installed update](../../tools/rust-qa/prototype/msi/README.md#exercise-an-installed-update)
   from the [previous standalone 0.1.4 MSI](../status.md#private-windows-x64-installer)
   with SHA-256 `229326ecac51f4f6ad9d2dad862c733888819040630ac8cee1e45757c9e46374`.
   Confirm refusal during
   active monitoring, repair of a missing worker, a clean upgrade after
   Quit, the expected Start menu entry and [Event Viewer messages](../../tools/rust-qa/prototype/msi/README.md#native-messages-in-the-windows-event-viewer).
   Disable login startup, uninstall and check that registration and
   binaries are gone while settings, photos and transfer history remain.
   The private 0.2 series does not upgrade the published WPF product.
   Keep the separate WPF and service migration recipes bound to their
   approved packages. Never substitute this MSI for a pinned helper input.
4. Check NTFS junctions, mixed-case paths, alternate spellings of the
   import staging name and the retired service profile. Exercise a second
   session belonging to the same user, including old and new processes.
   Verify [writer exclusion](rw02-cross-session.md) and graceful stop.
5. On local NTFS run the workspace test
   `unlink_windows::tests::query_the_original_object_through_move_and_removal_of_both_names`.
   Confirm that the held object reports a remaining accessible link until
   the final name disappears. Record any OS error and the operation that
   triggered it. Run the [large album tests](../../tools/rust-qa/prototype/README.md)
   with immediate and delayed move, a surviving link and cancellation of
   a pending deletion. Only a confirmed final unlink may trash the asset.

### Verify the Windows installation

After the upgrade and again after repairing the new version, run this
read-only comparison in 64-bit PowerShell from the directory containing
the verified x64 MSI and `build.json`. Check the version and product code
in Windows Installer separately. Keep the older test helpers pinned to
their respective historical packages.

```powershell
$ErrorActionPreference = 'Stop'
$record = Get-Content -LiteralPath .\build.json -Raw | ConvertFrom-Json
if ($record.revision -ne 'cf96c667483b4b6d4bffa360eac7872e8fbd4976' -or
    $record.productCode -ne '{A68F03A1-A3CA-5523-953C-2751BB8E7862}' -or
    $record.version -ne '0.2.1870' -or $record.architecture -ne 'x64') {
    throw 'Unexpected installer receipt'
}
$installed = Join-Path $env:ProgramFiles 'Immich Folder Watch Rust Prototype'
$expected = @($record.files.PSObject.Properties)
if ($expected.Count -ne 11) { throw 'Incomplete file inventory' }
foreach ($entry in $expected) {
    $file = Join-Path $installed $entry.Name
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $entry.Value) {
        throw "Unexpected file content in $file"
    }
}
$dll = Join-Path $installed $record.eventMessages.name
if ((Get-FileHash -LiteralPath $dll -Algorithm SHA256).Hash -ne $record.eventMessages.sha256) {
    throw 'Unexpected event message library'
}
'All twelve installed files match the verified build receipt.'
```

## Linux x64 with GNOME

Use a fresh GNOME Wayland account with the signed Freedesktop Platform
and GL extension 26.08. Retain the matching portable tarball, Flatpak,
`build.json`, original source inputs and separate Job Notebook.
Verify `SHA256SUMS` inside the extracted program directory and compare
`REVISION.txt` with the candidate commit. Follow the [offline reconstruction](../../tools/rust-qa/prototype/offline/README.md)
and record the first differing input or file on a mismatch.

For the update trial, use the [earlier x64 Flatpak and receipt](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48992419851/artifacts/16624686589)
from `480342ef` as a control. Save this separate archive before
2026-12-26 15:44 UTC. Its ZIP SHA-256 is
`7fde82365125723d641865825da2a0fe0cfc412bd5ffa397b657fb0ad3741da6`
and the bundle SHA-256 is
`57c45b00722e42be3196aa9445b11f281369a9fbf223d31e137af613b87c36e2`.
Set `older_bundle` and `newer_bundle` to the extracted Flatpaks at
`480342ef` and `cf96c667`, each beside its own `build.json`. Both have
the same Rust sources and different executable hashes and OSTree commits.
This tests replacement and retention. Use the separate migration trials
for older application formats.

1. Run the [native GNOME harness](../../tools/rust-qa/prototype/README.md#gnome-first-launch-with-immich-342)
   and [second desktop application](../../tools/rust-qa/desktop-consumer/README.md#native-checks)
   with the same revision. For each check use a fresh output directory.
   Run the storage test on a Linux host with `strace`, Python SQLite,
   `setpriv`, `ip`, private user and mount namespaces and 4 KiB pages.
   Set `bin` to the extracted program directory and `results` to an
   empty evidence directory.

   ```sh
   qa=tools/rust-qa/prototype
   python3 -IB "$qa/hot_journal_space.py" "$bin/immich-folder-watch-worker" --fresh > "$results/recovery.json"
   python3 -B "$qa/gnome_desktop.py" --exe "$bin/immich-folder-watch" --output "$results/first" --real-server
   python3 -B "$qa/gnome_desktop.py" --exe "$bin/immich-folder-watch" --output "$results/modes" --three-modes
   python3 -B "$qa/flatpak/gnome_trial.py" --mode single-folder --output "$results/direct" "$newer_bundle"
   python3 -B "$qa/flatpak/gnome_trial.py" --mode update --output "$results/update" "$older_bundle" "$newer_bundle"
   ```

2. Follow the [installation and update guide](../../tools/rust-qa/prototype/flatpak/README.md#install-in-the-test-account).
   Start from the application menu, sign out and back in with startup
   enabled, activate a second time and restart the tray during a transfer.
   Check the portal denial, journal, notification action and file manager.
   Check the stock Documents portal's file locking limitation. Follow
   the [single-directory grant](../../tools/rust-qa/prototype/flatpak/README.md#use-an-external-test-folder)
   and verify both originals, retained mappings and restart. Leave other
   folders inaccessible. Keep the installed signed successor and rollback
   checks pending until those exact package identities are approved.
3. Verify file and database identities after update, repair and removal.
   Confirm that the app disappears from the menu and the profile remains.
   Test mounts and unavailable folders with both native and portal paths.
4. Repeat `gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY --check-appearance`.
   Confirm all five appearance states, especially a fast switch from
   high-contrast dark to high-contrast light. Keep the same watcher and
   check a single upload. Use a GNOME session with the Settings portal
   and Nautilus for the log location check.

## Both x64 desktops

- Verify the [operator flows](prototype.md) with all three folder modes,
  an interrupted transfer, remote trash, simultaneous local edits,
  album removal and timestamp repair. Check original bytes, asset IDs,
  mapping counts, repaired times, tombstones and retry after restart.
  Confirm the original can be recovered. A database restore cannot undo
  uploads, deletions or changes on another computer.
- Change the API URL without supplying a new key. Check local refusal
  before any request to the new address. Deny original downloads and
  verify the inbox file remains. Reject a draft while watching and
  confirm that Overview still shows saved values until Apply succeeds.
- Repeat the [late import comparison](../../tools/rust-qa/prototype/README.md)
  with disposable profiles. Verify that a directory claimed during a
  running watch stops it before upload or removal of private settings.
- Verify DE and EN, keyboard, screen reader, IME, high contrast, mixed
  DPI, GPU failure and recovery, resume and hidden operation. Record
  same-machine resource measurements against the shipping application.
- Exercise shutdown during transfer, full disk, interrupted Apply, restore
  and supported old/new profile handovers with WAL. Check exact retained
  files and mappings on both sides. Retain recovery generations for review.
