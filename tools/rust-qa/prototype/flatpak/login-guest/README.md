# Fedora Workstation login check

Use the [private x64 package at `55eead68`](#private-x64-packages)
for the local login and upload shutdown checks. Retain the
[`e2845a6c` procedure](../../../../../docs/rust/candidate-checks.md#gnome-at-e2845a6c)
for that package.
`56a25007` is excluded because of the earlier shutdown failure.
Historical controls include `00ef48f4`, `bb98cf11`, `37a79e77`,
`2d37d918`, `58d54666`, `f6ca516c`, `83b43f00`, `ebfbe9f5`, `9bd98eb0`,
[the `3c272064` tray build](../../../../../docs/rust/candidate-artifacts.md#windows-tray-activation-at-3c272064),
[the `eb9e9adb` rendering build](../../../../../docs/rust/candidate-artifacts.md#windows-scan-rendering-at-eb9e9adb),
[the `89770be3` software redraw build](../../../../../docs/rust/candidate-artifacts.md#windows-software-redraws-at-89770be3),
[the `586c6c36` activation build](../../../../../docs/rust/candidate-artifacts.md#windows-retained-activation-at-586c6c36),
[the `bc7b7918` hidden editor build](../../../../../docs/rust/candidate-artifacts.md#windows-hidden-editor-at-bc7b7918),
[the `d0e8d92e` upload fix](../../../../../docs/rust/candidate-artifacts.md#editor-disconnect-at-d0e8d92e),
the `bcb582c1` session monitor, the `6db1b8ec` Documents portal fix, the
`56a25007` recovery path change and the `07e3a7ef` upload fix. Retain the `af03720d`,
`c77a5a00`, `35097ab0` and `6860e960` bundles for their own upgrade checks.
The original observers and historical output directory stay at `00ef48f4`. The
[private menu check](../menu-guest/README.md) covers the app grid.
The [two-profile comparison](../README.md) launches a GNOME login
entry through GIO. This guest checks that GDM actually closes one
graphical session and starts another, and that GNOME starts the selected
Flatpak before any foreground launch in the second session.

## Inputs and preparation

Use a normal x64 Fedora account. Keep everything below the private
`checks/login-guest-prepare-01` directory for this package. The public
Fedora inputs are the [Workstation Live 45-1.4 x64 ISO](https://dl.fedoraproject.org/pub/fedora/linux/releases/45/Workstation/x86_64/iso/Fedora-Workstation-Live-45-1.4.x86_64.iso)
and the [signed checksum](https://dl.fedoraproject.org/pub/fedora/linux/releases/45/Workstation/x86_64/iso/Fedora-Workstation-45-1.4-x86_64-CHECKSUM).
Keep their original filenames. [sources.py](sources.py) pins both hashes,
the ISO length and the original kernel and initrd extents. It uses
the already checked Fedora 45 public keyring in the menu guest's
`fedora-cloud` directory. Require the complete signing fingerprint
`4F50A6114CD5C6976A7F1179655A4B02F577861E`.

Keep the original private Flatpak, its build receipt and the menu test's
input record. Both Flathub runtime commits, detached signatures, deployed
metadata and installation trees must match the earlier checks. The host
exports the two commits through disposable local OSTree archives. The
preflight imports each bundle into a fresh archive for a filesystem check
and compares its commit and signed metadata with the original. The guest
also checks the runtime signatures during installation. No remote fetch
or personal profile is needed. Use a new attempt number from 1 to 99.

```sh
umask 077
qa=tools/rust-qa/prototype/flatpak/login-guest
rev=00ef48f4fca976135323ff8f360a69aab3244cb1
out="artifacts/rust/prototype/$rev/local-1214/checks/login-guest-prepare-01"
python3 -IB -m unittest discover -s "$qa" -p test_login.py
# Only for initial preparation when the bundles directory does not exist.
env HOME="$PWD/$out" TMPDIR="$PWD/$out" python3 -IB "$qa/launch.py" --export
# Preflight only. No QEMU or Docker.
env HOME="$PWD/$out" TMPDIR="$PWD/$out" python3 -IB "$qa/launch.py" --attempt 1
```

Keep `runtime-receipt.json`, `preflight-01/prepared.json` and the input
manifest. `verified` in the preflight is always false. Check capacity
before launch. The runner includes the ISO, local inputs, temporary boot
files, read-only seed, 2048 MiB scratch disk and 4 MiB for reports in its
6 GiB limit. Compare `storeMiB` and `projectedBytes` in the preparation
record. Leave Flatpak's free-space reserve intact. The original 1664 MiB
volume ran short during the GL import after the Platform installation.

## Another reviewed package on the same runtime

The candidate receipt and held-upload controls can be checked without
a guest. The full `test_login.py` suite also needs the older local package
archives and the original menu receipt. From the repository root run

```sh
qa=tools/rust-qa/prototype/flatpak/login-guest
python3 -IB -m unittest discover -s "$qa" -p test_login.py -k test_named_candidate
python3 -IB -m unittest discover -s "$qa" -p test_end_upload.py
```

Check the OSTree commit and both image digests in the receipt.
The held-upload inputs must be byte-identical to `d0e8d92e`.
For the guest, keep the same `qa` and `out` values from preparation above
and reuse the verified runtime export. Run a separate preflight for each
candidate. When the checkout has less free space than OSTree requires,
set `TMPDIR` to a private directory on a filesystem with enough room for
the temporary runtime repository. Keep `HOME`, both original bundles and the persistent
evidence in the same locations. Check both sets of detached metadata
against the signed deployment and verify the OSTree objects before launch.

```sh
candidate=e2845a6cfe4b4f342c2170cfa41317ab2933a243
env HOME="$PWD/$out" TMPDIR="$PWD/$out" python3 -IB "$qa/launch.py" --revision "$candidate" --attempt 1
```

The `PACKAGES` entries in [sources.py](sources.py) use full Git commits. The
pair contains the SHA-256 of `build.json` followed by the SHA-256 of
`immich-folder-watch.flatpak`. The two files must be together under
that commit's `cloud-50667456778/rust-flatpak-x86_64` for `e2845a6c`,
`cloud-50641816357/rust-flatpak-x86_64` for `6860e960`,
`cloud-50623587776/rust-flatpak-x86_64` for `35097ab0`,
`cloud-50553290308/rust-flatpak-x86_64` for `c77a5a00`,
`cloud-50549451511/rust-flatpak-x86_64` for `af03720d`,
`cloud-1219/rust-flatpak-x86_64` for `07e3a7ef`,
`local-1218/rust-flatpak-x86_64` for `bcb582c1`, `6db1b8ec` and `56a25007`,
`local-1217/rust-flatpak-x86_64` for `d0e8d92e`,
`local-1216/rust-flatpak-x86_64` for `83b43f00`, `ebfbe9f5`,
`9bd98eb0`, `3c272064`, `eb9e9adb`, `89770be3`, `586c6c36` and `bc7b7918`,
`local-1215/rust-flatpak-x86_64` for `37a79e77`, `2d37d918`, `58d54666` and `f6ca516c`, or
`local-1214/rust-flatpak-x86_64` for earlier inputs. The launcher verifies
the receipt, application ID, x64 ref, runtime branch, bundle size,
editor and worker hashes and installed OSTree commit. It keeps the
same signed runtime commits, Workstation image and observer sources.

Pass `--revision FULL_COMMIT` to both preflight and launch. The output
names include the new short commit. Keep the application revision and
`driverRevision` separate in the evidence. There is no flag for
unreviewed packages or a different runtime.

### Private x64 packages

Use `55eead68` for the current checks. Match the private x64 application
to OSTree commit `07c19bfdd5742ad16f528ab7ac3e83a8997e3cb76aaa2ff3819c83d655152d51`.
Keep the [two completed trials at `239ac522`](../../../../../docs/rust/acceptance.md#fedora-login-and-logout)
with their original package and guest reports.
The [1e7ddbf0 preflights](../../../../../docs/rust/local-1e7ddbf0.md#fedora-guest-preparation)
used their own application and preparation directory.
Keep [089b679d](../../../../../docs/rust/local-089b679d.md#linux-x64-package),
[04b07ae3](../../../../../docs/rust/local-04b07ae3.md#linux-x64-package),
[45924d7e](../../../../../docs/rust/local-45924d7e.md#fedora-login-inputs),
[d20952e9](../../../../../docs/rust/local-d20952e9.md),
[44fb4fa4](../../../../../docs/rust/local-44fb4fa4.md),
[98cc6afe](../../../../../docs/rust/local-98cc6afe.md),
[0e273981](../../../../../docs/rust/local-0e273981.md),
[38ed921d](../../../../../docs/rust/local-38ed921d.md),
[107e3955](../../../../../docs/rust/local-20c5c34d.md#checks-at-107e3955)
and `20c5c34d` as excluded controls. To repeat a control, select its own
private root and set `candidate` to the full commit from [sources.py](sources.py).
Each revision has its own receipt and bundle digests.

Set `IFW_LOGIN_PACKAGE_ROOT` to the absolute path of the private build
outside the checkout. Use the same user and mode `0700` for this root,
its `checks` directory and the preparation directory. Keep the original
`flatpak/build.json` and `flatpak/immich-folder-watch.flatpak` together
under the root. Keep the original menu record and Fedora keyring at
`00ef48f4`. Copy the ISO, checksum and both exported bundles only once
into an unused directory. Leave the historical receipts in place.

```sh
umask 077
export IFW_LOGIN_PACKAGE_ROOT="${IFW_LOGIN_PACKAGE_ROOT:?}"
qa=tools/rust-qa/prototype/flatpak/login-guest
rev=00ef48f4fca976135323ff8f360a69aab3244cb1
original="artifacts/rust/prototype/$rev/local-1214/checks/login-guest-prepare-01"
out="$IFW_LOGIN_PACKAGE_ROOT/checks/login-guest-prepare-01"
candidate=55eead6822509b025979cf925052a50540d51928
mkdir -m 700 "$out" "$out/bundles" &&
  cp --reflink=auto "$original/Fedora-Workstation-Live-45-1.4.x86_64.iso" \
    "$original/Fedora-Workstation-45-1.4-x86_64-CHECKSUM" "$out/" &&
  cp --reflink=auto "$original/bundles/org.freedesktop.Platform.flatpak" \
    "$original/bundles/org.freedesktop.Platform.GL.default.flatpak" "$out/bundles/"
python3 -IB -m unittest discover -s "$qa" -p test_login.py -k test_private_candidate
python3 -IB -m unittest discover -s "$qa" -p test_end_upload.py
env HOME="$out" TMPDIR="$out" python3 -IB "$qa/launch.py" --revision "$candidate" --attempt 1
env HOME="$out" TMPDIR="$out" python3 -IB "$qa/launch.py" --revision "$candidate" --attempt 1 --logout-upload
```

Check the regenerated `runtime-receipt.json` against the pinned
SHA-256 `4c749c8ccb76b941edf1a6ca440be45e0fa87eee83556b611a44b7bc12cedfbb`.
Inspect `preflight-55eead68-01` and `preflight-logout-upload-55eead68-01`
for a fresh run. The earlier pair at `45924d7e` used attempt 02. Use the selected
revision prefix for each earlier control.
Both must have the same application, signed runtimes and original
observer revision. Only the latter should have `logoutUpload=true`
and the four extra observer inputs from `d0e8d92e`. Both leave
`verified=false`. When the guest slot is free, use the normal host home
and keep the exported root and candidate from the private preflights.
Run each launch separately and preserve both sets of results.

```sh
python3 -IB "$qa/launch.py" --revision "$candidate" --attempt 1 --launch
# Check the first result and confirm the guest slot and host reserves again.
python3 -IB "$qa/launch.py" --revision "$candidate" --attempt 1 --logout-upload --launch
```

## One disposable boot

Wait until the shared VM slot is free. The same guest lock, three
preinstalled container images and private Immich fixture used for the
menu test are required. Run the launch with the normal host home.
Leave the host account, system installation and desktop unchanged.

```sh
# Select the same revision and attempt as the candidate preflight.
python3 -IB "$qa/launch.py" --revision "$candidate" --attempt 1 --launch
```

QEMU uses 4096 MiB, a virtual graphics device, no NIC, no host shares
and the original read-only Live ISO. Direct boot uses the ISO's original
kernel and initrd with the Live root label and media test. The standard
systemd command-line service mounts the read-only QA seed and runs
[boot.py](boot.py). It starts the distribution's multi-user and graphical
targets and powers off when the supervisor finishes. The guest must
create its own `liveuser`. A fresh ext4 filesystem holds just that
user's otherwise empty Flatpak directory. The private Immich relay uses
one virtio serial port, restricted to the menu fixture's requests.
Every application operation runs as the Live user. No password, external
SSH connection or adjustment to GDM or SELinux is part of the test.

1. Expect GNOME 51 and an active local Wayland session on seat0 from
   GDM. Check the original runtime commits, installed app commit and
   both image hashes. After installation, check the exact original
   session again. On attempt 04 the GDM greeter owned the foreground
   while the Live session was online. That report lacked a lock hint.
   Only if the original local Wayland autologin is still online,
   `LockedHint=no` and the only other seat0 session is the active local
   Wayland GDM greeter, request `loginctl --no-ask-password activate`
   once with the original ID. Allow 15 seconds for the same unlocked
   session to become active. Never send input, unlock the session or
   answer a prompt during this step. Stop if the session changed.
   Enable toolkit accessibility in the disposable
   Live account so AT-SPI is available to the next session at startup.
   Configure an empty synthetic camera folder.
   Open Settings and enable **Start in background at login** using the
   existing [login observer](../login_profiles.py). Quit the editor.
2. Request logout through GNOME SessionManager. Require the first
   session and its Shell process to disappear. Place one synthetic PNG while signed out.
   When logind reports only the unlocked local Wayland GDM greeter on
   seat0, QEMU may send Return up to three times to select the Live user.
   Wait four seconds before the first press, then 15 and 25 seconds
   between attempts. Restart the current delay if the greeter changes.
   Stop sending keys on login and stop the trial on any other login
   requirement. No automatic retry changes the account or policy.
3. Require a different local graphical session ID and GNOME Shell bus
   owner for the same UID.
   Before any foreground activation, check the `--portal-login` process,
   its watcher, profile identity, registered entry, saved mapping and
   first server original. Then run the [activation check](activation.py)
   described below. Compare the second original and quit.
4. Keep `events.jsonl`, `relay.json`, `inputs.sha256` and `prepared.json`.
   Inspect the last fixed stage on failure. The first `supervisor` event
   requires the Live boot, read-only seed mount and matching trial ID.
   The guest's `failed` event collects only selected unit states and exit
   codes for livesys, livesys-late, logind, GDM and the two targets, plus
   session classes, services, seats, types and states. No journal text,
   command lines, account names or environment are part of this diagnostic.
   On failure of a Flatpak install, `observer-failure.install` identifies the
   bundle and classifies both output streams using [fixed values](bundle_install.py).
   Check user access to the bundle, public key and temporary directories,
   mount ownership, free-space range and inode exhaustion. The error category
   is a hint from CLI text. An unknown error stays `other`. No command
   output leaves the guest. The two runtime installations still require
   the original Flathub key and the pinned deployed commits and metadata.
   At enable, logout and reopen, require `foreground=true`,
   `sessionCheck=active` and the expected session ID. `activation=true`
   means the first session required a foreground request. Logout and
   reopen never request activation. A failed check records a fixed
   reason such as `locked`, `changed`, `unexpected-greeter` or `timeout`.
   On failure,
   [editor diagnostics](editor_diagnostics.py) report the innermost known
   observer function and line, an error category, database and autostart
   entry presence and fixed signal flags from the first 16 KiB of the
   initial editor log. A flag only indicates a matching word. Neither
   exception text nor editor log lines are copied to the report.
   There is no guest diagnostic if it cannot start the supervisor.
   Only count `verified.json`
   after the guest exits and the input digests match again. Require
   exactly one successful transfer and two matching originals.
   Discard the temporary storage automatically after each trial.

## Prove that the second launch reopens the editor

The [desktop lifecycle](../../../../../rust/crates/desktop-lifecycle/src/lib.rs)
shows the initial editor when no tray is available. Require the stock
Workstation session to have no `org.kde.StatusNotifierWatcher` owner.
After the login upload and first readback, find the sole
`immich-folder-watch` AT-SPI application. Require a single visible,
showing frame with positive bounds and the package's revision in the
header. These observations measure the accessible window. Focus and
compositor pixels remain outside this check.

Send the running editor's public Close action once. On Wayland this
retires the window. Require its frame to disappear while the original
editor, worker, profile and unique session bus owner remain. Check again
immediately before the ordinary `flatpak run --user` launch. An
unreadable tree cannot establish absence. Require the restored frame
and revision, open **Settings** and read the checked **Start in
background at login** box. Restrict each lookup to that product's
AT-SPI bus address. Check the original process pair, session bus owner,
entry and mapping again. The host checks `reopened.activation` in the
final serial event.

The earlier `run-bb98cf11-05` proved two sessions, transfer, readbacks
and the retained process pair. It did not establish the window state
or scope the Settings lookup. Replay its five pinned files separately.
The [historical check](launch.py) reports `activationVerified=False`.
New launches always require the full window checks.

```sh
python3 -IB - "$qa" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import launch
print(launch.historical_transfer())
PY
```

The launch uses the existing editor observer for the initial Settings
change. The separate menu test remains necessary for live app-grid
discovery. This exercise cannot establish hardware display behavior
or startup in a personal desktop profile.

## End the session during an upload

Run this additional test on `e2845a6c`. The pinned earlier session-end
packages are historical controls. Use the same signed Live image, runtime
bundles and storage budget. The guest supervisor provides a synthetic peer on its
own loopback interface. This mode runs without Docker or an application
relay. The seed includes the three
pinned [editor disconnect](../../editor-disconnect.md) Python inputs
and the [shared permission checks](../../shipping-handover/windows/product_ime.py)
from `d0e8d92e`. Require at least one full sequence of eight probes
and no unexpected requests. Only the exact empty multipart probe can pass
without the original upload parser. A closed ping alone cannot distinguish
an orderly stop from a terminated process.
The ordinary two-session transfer with real Immich remains a separate test.

For the historical `e2845a6c` trial below, select unused attempt numbers and
run from the project root. Retain the original values of `qa` and `out`.
Check that the preflight contains the expected signed inputs and
`logoutUpload=true`. Reserve the same exclusive guest slot and host
resources as the ordinary trial. Launch with the normal host home.
Only the automatically created GNOME Live account inside the disposable
guest is logged out.

```sh
candidate=e2845a6cfe4b4f342c2170cfa41317ab2933a243
python3 -IB -m unittest discover -s "$qa" -p test_login.py -k test_named_candidate
python3 -IB -m unittest discover -s "$qa" -p test_end_upload.py
env HOME="$PWD/$out" TMPDIR="$PWD/$out" python3 -IB "$qa/launch.py" \
  --revision "$candidate" --attempt 1 --logout-upload
# Only after checking the new preflight and the host reserve
python3 -IB "$qa/launch.py" --revision "$candidate" --attempt 1 --logout-upload --launch
```

The preflight and run directories use the suffix `-logout-upload-e2845a6c-01`.
Preserve `prepared.json`, `inputs.sha256`, `events.jsonl` and the final
`verified.json`. Inspect the last confirmed stage if the guest stopped early.

1. Enable login startup on an uploadNew profile with one existing PNG.
   Quit and sign out. Wait for a different unlocked GDM session.
2. Answer both initial pings and let the second session finish a full
   saved permission check. Hold the next periodic ping from the watcher.
   Before writing held.png, read Last scan through AT-SPI on the automatically
   opened editor. Require one unchanged original and zero pending, failed,
   uploaded and downloaded items. Recheck the same editor and worker.
   After the peer receives the exact original, add late.png. Check the
   original processes, database and empty mappings. Request logout through
   GNOME while the upload reply is still held. Wait for the worker's ping
   to close and release the reply. Check the original worker's process
   state and the upload socket immediately before release. Reject a zombie,
   an already readable socket or a disconnected response. Check that the session and its three processes
   disappeared and exactly one mapping persisted before another login.
3. In a third GDM session confirm automatic startup with the same profile.
   Require one additional upload, then quit and run the installed worker's
   scan again. Check both row IDs, asset IDs, account time, original file
   identities and bytes, and no repeated transfers. The upload receipt and
   the connection closure come from the guest fixture. There is no claim
   about an external server's retention policy. A failed trial with no
   mapping may continue through login to diagnose a missing arrival. The
   peer returns the same ID as a duplicate for a replay of the exact first
   original. Record the rows after the 55-second wait and Quit. A missing
   checkpoint or an additional POST still fails validation.

The `saved` event records both uploadNew journal slots after logout and
before the third login. Compare the highest valid generation with the
slots after Quit. For each synthetic name the observer compares the root
identity and the file stamp, including Linux change time. A name match
alone cannot identify a replacement. The diagnostic checks the slot
format, sequence and checksum. The worker owns source and account checks.
On timeout, distinguish a missing first mapping from a missing arrival
and compare the worker state before Quit, answered pings, probes and
refusals. Keep the 55-second limit and the original transfer assertions.
