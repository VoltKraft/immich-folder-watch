# Private x64 acceptance at 07e3a7ef

Use `07e3a7efc245916cccf2236985b6cb91d56fd93c` for **all four product
packages**. Keep the current `rewrite/rust` checkout for the observers,
diagnostic build selection and host upgrade helper. Record both commits.
`56a25007` is excluded. Its only role in a new upgrade trial is as the
previous installation. Never substitute it for missing inputs.

**Local status — not run.** All native cases on this page remain pending.
Cloud runs are recorded in [acceptance](acceptance.md#candidate-build-evidence).
Repeat on Windows x64 and GNOME x64. ARM64 is experimental with package
builds only. Preserve hashes, native logs, the original inputs, failed
attempts and independent replay alongside each new result. Never reuse
a personal account, directory, library, live server or credentials.
Use new private profiles, generated media and disposable private Immich
3.4.2 instances. Avoid personal paths and API keys in the reports.

## Prepare the private inputs

From the repository root on the Linux host use Bash, Git, Python 3.13,
unzip, GNU tar and coreutils. Obtain the original Actions ZIPs in the
[package record](candidate-artifacts.md#upload-stop-at-07e3a7ef). Use the
original filenames from the [digest list](candidate-07e3a7ef.sha256).
Keep the workspace and diagnostic ZIPs in `extra`, separate from the
20 product archives. Use a new private directory on healthy local storage.
If using the private Cloud transfer ZIP, extract it into the empty
`$area` after setting that variable below, before checking the digest
list. It already contains `archives/`, `extra/`, the listings and the
receipt. The transfer omits OS media, old controls and installed profiles.
Retain the original receipt separately if regenerating it.

```bash
set -euo pipefail
umask 077
revision=07e3a7efc245916cccf2236985b6cb91d56fd93c
test "$(git branch --show-current)" = rewrite/rust
git merge-base --is-ancestor "$revision" HEAD
git rev-parse HEAD
controls=artifacts/rust/prototype
area=$controls/$revision/cloud-1219
mkdir -p "$area"/{archives,extra,checks}
# Put the original ZIPs in archives and extra before continuing.
list="$PWD/docs/rust/candidate-07e3a7ef.sha256"
(cd "$area/archives" && sha256sum --strict --check "$list")
while read -r digest file; do
  dest="$area/${file%-$revision.zip}"
  mkdir "$dest"
  unzip -q "$area/archives/$file" -d "$dest"
done < "$list"
mkdir "$area/linux"
tar -xzf "$area/rust-portable-x86_64/immich-folder-watch-linux-x64.tar.gz" -C "$area/linux"
package="$area/linux/immich-folder-watch-linux-x64"
(cd "$package" && sha256sum --strict --check SHA256SUMS)
test "$(cat "$package/REVISION.txt")" = "$revision"
results=$(mktemp -d "$area/checks/native-XXXXXXXX")
```

All lines must pass. If any input is missing, retain the incomplete
attempt and use an authenticated original. A rebuilt archive needs its
own evidence. Keep the review and public release decisions separate.

### Recreate the offline archive receipt

For the offline Windows and licensing checks, use GitHub CLI with read
access to Actions. Retain the two original listings with the private
ZIPs before expiry. For a disconnected replay, transfer the verified
listings and ZIPs unchanged and run just the Python step. It checks all
20 sizes, names, hashes, run boundaries and source revisions. Compare
the resulting receipt digest to the [package record](candidate-artifacts.md#upload-stop-at-07e3a7ef).

```bash
for run in 50489928469 50489928554; do
  gh api "repos/VoltKraft/immich-folder-watch/actions/runs/$run/artifacts?per_page=100" \
    > "$area/checks/$run.json"
done
python3 -IB tools/rust-qa/prototype/offline/candidate_receipt.py "$revision" \
  "$area/archives" "$area/checks/50489928469.json" "$area/checks/50489928554.json" \
  > "$results/verified.json"
echo "5063c9e3576038b20f6f4248a66b76a5a8a7266ea9cebb61235c68e531c241e1  $results/verified.json" | sha256sum --strict --check -
if test -f "$area/verified.json"; then
  cmp "$area/verified.json" "$results/verified.json"
else
  cp "$results/verified.json" "$area/verified.json"
fi
```

Keep the [source attribution supplement](candidate-07e3a7ef-notices.md)
with the existing notices in this private test area. The original packages
are unchanged. Distribution review and integration of missing credits are
pending.

## Windows x64

Use the [local VM setup](../../tools/rust-qa/windows-local/README.md)
with KVM, Python 3.13 with Pillow on the host, a fresh Windows Server 2025 x64 Desktop Experience guest,
the pinned ISO, embedded Python and VC++ redistributable. Set
`windows_iso`, `python_zip` and `vc_redist_x64` to those verified inputs.
Use encrypted disposable disks, one guest at a time, at most 4096 MiB
and the host reserve from the VM guide. Keep off the previously affected
Btrfs storage. Give each trial a new, absent evidence path. Keep COM1
receipts and all original controls until replay completes. Use the original
`ebfbe9f5` portable ZIP and `windows-package.json` in the peer directory
below and the original clock control at
`$controls/8fb49b5/windows-x64/immich-folder-watch-windows-x64.zip`.

```bash
vm=tools/rust-qa/windows-local/desktop-connection
windows_package="$area/windows-payload-x64/immich-folder-watch-windows-x64.zip"
windows_receipt="$area/windows-payload-x64/windows-package.json"
product_zip=$windows_package
package_receipt=$windows_receipt
notebook_compiler_output="$area/desktop-consumer-windows-x64"
new="$area/private-rust-msi-x64"
export IFW_NTFS_PEER_CONTROL="$controls/ebfbe9f5d7c3e378711365d47216f0a448ed8cdc/local-1216/windows-payload-x64"
new_evidence="$results/ntfs"
workspace_zip="$area/extra/rust-workspace-windows-x64-$revision.zip"
actions_sha256=61350220f015c828d56c674cdbb361d885c464e1b331d666d7554bc9a4d321ad
echo "$actions_sha256  $workspace_zip" | sha256sum --strict --check -
python3 -B "$vm/install.py" "$windows_iso" "$python_zip" "$windows_package" \
  "$windows_receipt" "$new_evidence" --storage encrypted-local --guest-ram-mib 4096 \
  --trial ntfs-unlink --unlink-workspace "$workspace_zip" "$actions_sha256"
```

1. Follow the [NTFS observer](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md)
   through shutdown and replay. Require actual passes with zero ignored
   tests. Check rename, a surviving link, pending deletion, replacement,
   path case, junctions and a final unlink. Only the last confirmed unlink
   may trash a remote asset. Include both 320,000-row histories and all
   three interrupted Save positions with a newer donor.
2. Run the [18 cold cases and replay](../../tools/rust-qa/windows-local/desktop-connection/README.md#additional-offline-and-immich-tests-from-a-cold-snapshot)
   with `new_evidence="$results/mixed"`, verified in-place inputs, historical
   control, synthetic video and local Docker images. Follow with the
   [four additional cases](../../tools/rust-qa/windows-local/desktop-connection/README.md#sign-out-clock-recovery-album-names-and-graphics)
   and [Job Notebook](../../tools/rust-qa/windows-local/desktop-connection/README.md#job-notebook-on-a-separate-cold-desktop).
   Use the separate device fixture only for device loss.

```bash
device_zip="$area/extra/windows-device-recovery-2507487f1b9b52620a4eb63839a48be9ee4b0c46.zip"
echo "d630db03af2e74ec331661df1f3d587df3949c1496b3cb217b67852788991da9  $device_zip" | sha256sum --strict --check -
mkdir "$area/windows-device-recovery"
unzip -q "$device_zip" -d "$area/windows-device-recovery"
export IFW_QA_DEVICE_INPUT="$PWD/$area/windows-device-recovery"
export IFW_QA_DEVICE_COMPILER_SHA256=29046e1304a256d9eaba8261b22ae771ede7cb1d487de4da543063c6b7f090ce
cases=(session-end clock-notifications album-names device-recovery desktop-consumer)
inputs=("$windows_package" "$windows_receipt" "$results/windows-desktop")
python3 -B "$vm/snapshot_batch.py" "$windows_iso" "$python_zip" "${inputs[@]}" \
  "${cases[@]}" --controls "$controls" --ram 3072
python3 -B "$vm/verify_snapshot_batch.py" "${inputs[@]}" "${cases[@]}" \
  --controls "$controls" --ram 3072
```

Require 23 native results and successful replay. Check sign-in after the
[private sign-out](../../tools/rust-qa/windows-local/desktop-connection/session_end.md),
no repeated POST after losing the editor, one late arrival, stable row
and asset IDs, recovery of the clock, independent settings and a single
tray owner. A successful diagnostic run only covers the injected failure.

3. Set `new_evidence="$results/portable-login"` and
   `consumer_evidence="$results/consumer"` before the portable login
   commands. In separate clean guests perform the [portable login move and standalone MSI upgrade](candidate-checks.md#current-windows-procedure)
   from 0.1.4 and the [private upgrade](candidate-checks.md#repeat-the-private-msi-upgrade)
   from 0.2.2420. Set `old` to that extracted MSI directory and
   `msi_evidence="$results/upgrade"`. Confirm refusal while either editor
   or watcher runs, clean upgrade after Quit, both repairs, all twelve
   [installed file hashes](candidate-checks.md#verify-the-windows-installation),
   Start menu, Event Viewer and profile preservation after removal.
4. Repeat [WPF import and return](../../tools/rust-qa/windows-local/desktop-connection/README.md#guided-switch-from-installed-wpf-and-return),
   the retired service import, cross-session writer exclusion, SMB,
   IME and RDP display cases from the same guide on separate installations.
   Run the [offline build comparisons](../../tools/rust-qa/prototype/offline/windows/README.md)
   with independently measured media. Compare both program images, ZIP
   and MSI bytes. Never reuse older disc hashes for this revision.

## GNOME x64

Use the [native harness](../../tools/rust-qa/prototype/README.md)
on a disposable unprivileged Wayland account with GNOME Shell, Mutter,
PipeWire, WirePlumber, AT-SPI, Python GObject bindings, user namespaces,
Flatpak, OSTree, the verified Freedesktop 26.08 runtime, Documents,
Nautilus, journald and D-Bus monitoring. Use GNOME Shell 51 for the
app grid test. Run each command in its own new test session and retain
failures. An unavailable desktop service is a missing prerequisite.

```bash
qa=tools/rust-qa/prototype
fp=$qa/flatpak
bundle="$area/rust-flatpak-x86_64/immich-folder-watch.flatpak"
worker="$package/immich-folder-watch-worker"
python3 -IB "$qa/editor_stop_boundary.py" "$worker" > "$results/stop.json"
python3 -B "$qa/editor_disconnect.py" "$worker" > "$results/disconnect.json"
/usr/bin/python3 -B "$qa/gnome_desktop.py" --exe "$package/immich-folder-watch" \
  --output "$results/gnome-desktop" --check-autostart --check-chooser --check-tray
/usr/bin/python3 -B "$qa/gnome_release_link.py" --exe "$package/immich-folder-watch" \
  --output "$results/release-link"
/usr/bin/python3 -B "$fp/gnome_trial.py" --mode installed-tray --output "$results/installed-tray" "$bundle"
/usr/bin/python3 -B "$fp/gnome_trial.py" --mode menu-repair --output "$results/menu" \
  --receipt-sha256 8cacbd4de654d40915e564479139d37e72978320c03aaf4eab11f8bade525009 "$bundle"
/usr/bin/python3 -B "$fp/gnome_trial.py" --mode installed-logs --logs-delay 0 \
  --output "$results/immediate" "$bundle"
/usr/bin/python3 -B "$fp/gnome_trial.py" --mode installed-logs --logs-delay 2 \
  --output "$results/delayed" "$bundle"
```

- Require four recovered Stop and four disconnect cases. In both blocked
  pipe cases, SQLite must already contain the held upload. Expect one
  late arrival and zero uploads on the next restart. A missed timing
  target is inconclusive. Keep the original result and try a fresh run.
- Verify chooser, restart, hidden operation, tray recovery, app grid,
  activation and restored files. In both [log tests](../../tools/rust-qa/prototype/flatpak/installed-logs/README.md)
  require the matching portal response, Nautilus URI, journal PID and
  exact session entry after reopening. The immediate case has no
  intentional delay. The delayed case needs an empty location list
  after at least two seconds. A warning or fallback alone is a failure.
- Repeat the [native and Documents mount trials](../../tools/rust-qa/prototype/flatpak/mount-check/README.md)
  with the pinned stock and patched providers. Check file locks,
  interrupted recovery, rejection of stale grants and unchanged originals.

### Real login and logout

Prepare the [signed Fedora Live image, runtime and guest](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#inputs-and-preparation).
The original staging directory below is intentional. Reserve the exclusive
guest slot and check the RAM and disk budget. Keep the host signed in.
Use unused attempt numbers and inspect each preflight before its launch.
Do not log out a personal session.

```bash
guest=$fp/login-guest
out=artifacts/rust/prototype/00ef48f4fca976135323ff8f360a69aab3244cb1/local-1214/checks/login-guest-prepare-01
python3 -IB -m unittest discover -s "$guest" -p test_login.py -k test_stop_candidate
python3 -IB -m unittest discover -s "$guest" -p test_end_upload.py
env HOME="$PWD/$out" TMPDIR="$PWD/$out" python3 -IB "$guest/launch.py" \
  --revision "$revision" --attempt 1
# After checking the ordinary preflight
python3 -IB "$guest/launch.py" --revision "$revision" --attempt 1 --launch
env HOME="$PWD/$out" TMPDIR="$PWD/$out" python3 -IB "$guest/launch.py" \
  --revision "$revision" --attempt 1 --logout-upload
# Check logoutUpload=true and the signed inputs before launching
python3 -IB "$guest/launch.py" --revision "$revision" --attempt 1 --logout-upload --launch
```

The ordinary private Immich run must resume the same profile and show the
editor again. The [held reply](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#end-the-session-during-an-upload)
uses its own loopback peer. Require one saved mapping before login three,
then exactly one POST for `late.png` within the original 55 seconds.
The next scan must send nothing. Compare journal generations, both row
and asset IDs, account time and unchanged originals. Preserve
`events.jsonl`, `prepared.json`, `inputs.sha256` and `verified.json`.
Record the last confirmed state even on timeout.

### Installed transition and return

Use the [qualified Ubuntu host compiler](../../tools/rust-qa/prototype/README.md)
with the archived Ubuntu 24.04.5 base and 108 pinned native compiler
packages. The separate host helper is built from `7f3802cd`. Its target
remains the original `07e3a7ef` bundle. Prepare the private signed origin,
shipping .NET Flatpak and initial package and host as described in the
[two-update procedure](../../tools/rust-qa/prototype/shipping-handover/README.md#update-the-installed-rust-profile-a-second-time).

```bash
python3 -B "$qa/build_linux.py" 7f3802cdbb1c4a9dcb7cfe669ce0487244bfdf8f \
  --ubuntu --host-only --output "$results/helper"
next_bundle=$bundle
next_host="$results/helper/immich-folder-watch-flatpak-upgrade"
python3 -B "$qa/shipping-handover/linux.py" "$first_worker" \
  --installed-flatpak "$first_bundle" --guarded-flatpak-updater "$first_host" \
  --signed-origin-update --installed-profile-copy \
  --installed-profile-successor "$next_bundle" --profile-successor-updater "$next_host" \
  --output "$results/installed"
```

Verify refusal while the old watcher runs, recovery after interruption,
the correct imported profile and unchanged IDs after returning to .NET.
Repeat [installer recovery and rollback](candidate-checks.md#return-to-the-signed-linux-desktop)
and [resource comparisons](../../tools/rust-qa/performance/product/README.md#run-locally)
with the signed controls. Keep the full-volume, power-loss, removable
media and stock portal results separate.

## Both x64 systems

Complete the [paired exchange and shared checks](candidate-checks.md#both-x64-desktops)
and record each of the [ten parity areas](candidate-56a25007-parity.md)
again for this revision. The linked table supplies historical cases only.
Check DE and EN, keyboard, screen reader, mixed DPI, input methods, high
contrast, GPU recovery, notifications, permissions, video, trash,
timestamps and all three folder modes. Verify each transfer by original
bytes, account, row and asset ID, including retry and a second restart.

For [profile handover](../../tools/rust-qa/prototype/shipping-handover/README.md)
repeat both database casing rules, changed donors, interrupted saves,
WAL, exhausted space and restore. In fresh synthetic donor copies mutate
one repair account, one normalized root or relative key, or one required
identity to whitespace. Require refusal before registration, no new
active profile and an unchanged donor. A matching case-insensitive repair
without a mapping remains valid. Existing receipted imports are outside
this new-copy check. A local database rollback cannot reverse a remote
change. Report missing prerequisites and unexecuted cases individually.
