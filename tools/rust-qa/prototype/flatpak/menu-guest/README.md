# Live GNOME grid on an isolated Linux x64 boot

Use this check when the [ordinary menu test](../README.md#open-the-installed-app-from-the-gnome-grid-and-repair-it)
reports inotify error 28 or the running Shell retains the icon after removal.
The guest has its own kernel and inotify accounting.
The test uses the GNOME 51 headless Wayland compositor with software rendering.
It exercises the exported AppIcon in the **same running Shell** before installation,
across repair and after uninstall. Keep any host failure and fresh-Shell result.
This run does not cover a physical click, a display manager login or the host's watch quota.

## Required local inputs

* For the private x64 builds at `d20952e9`, `44fb4fa4`, `98cc6afe`, `0e273981`, `38ed921d`, `107e3955` and `20c5c34d`, use the
  [local package and desktop medium](#private-x64-packages).
  For historical runs use the original x64 package at `00ef48f4`, `bb98cf11`, `37a79e77`,
  `2d37d918`, `58d54666`, `f6ca516c`, `83b43f00`, `ebfbe9f5`, `9bd98eb0`,
  `3c272064`, `eb9e9adb`, `89770be3`, `586c6c36`, `bc7b7918` or `d0e8d92e`.
  Keep each `rust-flatpak-x86_64` directory and the host run's unmodified
  `checks/flatpak-menu-repair-01/inputs.json`. Its checked digest binds
  both runtime commits, the observer, helper files, receipt and images.
  The guest receives the original input record and application bundle.
  The desktop image stays at `00ef48f4`. The two earlier runs use its 15
  QA scripts. For `37a79e77`, `2d37d918`, `58d54666`, `f6ca516c`,
  `83b43f00`, `ebfbe9f5`, `9bd98eb0`, `3c272064`, `eb9e9adb`, `89770be3`,
  `586c6c36`, `bc7b7918` and `d0e8d92e` use that revision's scripts, including its updated GNOME
  runner and AT-SPI error handling.
  Keep the original `checks/flatpak-menu-cold-01/result.json` for offline
  unit tests. It supplies the observed report structure. The tests reject
  the unmodified cold run as evidence of live refresh.
* The host needs x64 KVM, QEMU, e2fsprogs, xorriso and the
  [shared guest slot](../../../windows-local/README.md). Only the launch
  phase uses KVM, QEMU and Docker. It requires the three local images
  pinned in `prototype/immich_server.py` and the local default daemon.
  Reserve 4 GiB of RAM for the guest, 1,264 MiB for the three fixture
  limits and additional host overhead. Allow about 14 GiB of temporary
  space for the 8 GiB overlay, result disk, ISO and full medium comparison.
* For `--fedora-cloud` keep the original Fedora Cloud 45 Generic x64
  QCOW2, signed checksum file and public release keyring under
  `checks/menu-guest-prepare-01/fedora-cloud` at `00ef48f4`.
  The filenames, sizes, SHA-256 values and release fingerprint are pinned in
  [fedora.py](fedora.py). The Fedora base has 5 GiB virtual capacity.
  The host verifies the signature, exact image and standalone QCOW2
  header before using it. The launch phase checks the image structure
  with `qemu-img` and uses only a disposable overlay. The original signed
  image is rechecked after the boot.
* Prepare on the Fedora 45 test system with GNOME Shell and Mutter 51,
  the Python RPM bindings, squashfs-tools and the two reviewed system
  Flatpak deployments of Freedesktop Platform and GL.default 26.08.
  The test uses the installed RPM database as its local source of
  package records. It filters on the Fedora signing key ID and compares
  each selected regular file with its recorded SHA-256 and each symbolic
  link with its package target. It does not reauthenticate downloaded RPMs.
  OSTree verifies the two signed commits. The only extra deployment files
  permitted are the pinned deploy records, empty placeholders and the
  standard resolver link. The guest builds desktop caches from its own copies.

## Preparation without booting

Run from the repository root with assertions enabled. Keep the results
directory private. Retain the original `media` and `run-01` for diagnosis.
The first Shell exited before the editor appeared. Its image had a dangling
XKB link and lacked the AT-SPI bus configuration. The replacement uses
`media-02` and includes the Fedora keyboard data, the accessibility bus
configuration, GVFS daemon, Wacom database and Flatpak export triggers.
Retain `media-02` and `run-02` as well. This Shell reached the virtual
monitor but failed to load the private GJS typelib. The offline startup
check of `media-03` loaded the private GJS repository, then failed while
initializing the date menu. With the GWeather location database and
time zone data in `media-04`, `run-03` reached the installed worker's
`describe` command. The guest then reported zlib errors at blocks
`0x54adccf4` and `0x54aebf5d`. Strict host extraction also failed even
though the image digest matched. **Keep all four former images for
diagnosis only. Never boot them or run the Shell from them.**

Use only a freshly verified `media-06` or `media-07` for historical packages
and `media-08` for the private build. The builder stages regular files,
directories and symbolic links directly from the checked originals.
It uses the zstd SquashFS format with compression of data, metadata and
IDs disabled. It also disables fragments, hard link merging and duplicate
removal. Allow about 9 GiB for initial preparation and about 5 GiB
of temporary space for subsequent comparisons. The builder refuses
to overwrite an existing directory.

The Noble trials `run-04` and `run-05` failed when Bubblewrap tried
to mount `/proc`, including after installing the distribution's Flatpak
and Bubblewrap packages. Keep both runs for diagnosis. The launcher
now requires `--fedora-cloud` for preflight and boot.

In `run-06` Fedora Cloud booted kernel `7.2.11-300.fc45.x86_64` with
SELinux enforcing. The same nested mount failed. The guest log placed
the desktop in the cloud-init provisioning context. To compare with the
unprivileged host launch, the next Fedora boot starts the outer
Bubblewrap from a dedicated user session. Keep the failed results.
The earlier failures do not establish the cause of the refused mount.
In `run-07`, systemd rejected the transient service start with a
connection reset before the guest could record a login. Retain the
guest log and boot receipt. Use the distribution's local login path
below for the next trial.

In `run-08` logind confirmed the `runuser-l` session for UID 1801.
The inner Flatpak ran and the live grid displayed the installed icon.
The SELinux context was unchanged. Shell activation failed because
`media-05` omitted Fedora GLib's `/usr/libexec/gio-launch-desktop`.
Retain that image and the logs. Prepare `media-06` from the originals
with the missing launcher and require the complete list of checked
launchers to be regular files executable by the test user. Confirm
these modes again in the extracted image before the guest starts.

```sh
umask 077
qa=tools/rust-qa/prototype/flatpak/menu-guest
rev=00ef48f4fca976135323ff8f360a69aab3244cb1
out="artifacts/rust/prototype/$rev/local-1214/checks/menu-guest-prepare-01"
mkdir -p "$out"
python3 -IB -m unittest discover -s "$qa" -p test_menu_guest.py
systemd-run --user --scope -p MemoryMax=760M -p MemorySwapMax=0 -p CPUQuota=75% \
  ionice -c 3 nice -n 15 python3 -IB "$qa/media.py"
sha256sum "$out"/media-06/{media.json,rpm.json,contents.json,system.sqfs}
```

At preparation, preflight, before every boot and again after the guest
stops, the host rechecks the RPM inventory and both signed runtime trees.
It extracts the **entire** image with `unsquashfs -strict-errors` into
a new private directory beside the medium. It compares all paths,
types, normalized modes, regular file lengths and SHA-256 values with
the originals. Directories use mode `0755`. Regular files retain the
original read, write and execute permissions with setuid, setgid and
sticky bits removed. A directory read or stat error stops the comparison.
For links the hash covers the target text without following it. The
signed RPM link target text must also match exactly. `contents.json`
records these entries and `media.json` is written only after a complete
successful comparison. A changed local source or a failed extraction
requires investigation before another run.

### Desktop packages updated on December 15

The original `media-06` preflight passed at `f6ca516c`. Before boot,
the installed inventory differed in 15 of 1,319 package headers, including
gettext, Samba libraries and SDL. Of the 24,987 RPM paths, 36 entries
changed in place and the versioned SDL library changed names.
Keep the earlier image and receipt together. The original receipt SHA-256
is `57fbce29742d801b6be047678ebdfff287a5892c765c458de628763994d28812`.

To prepare the separate image in an unused directory, use the same
resource limits as above with `media.py --medium media-07`. Check the
four hashes in the new directory. The reviewed December 15 SquashFS
SHA-256 is `896ec1ea8686d0212a26275715f2620f69802cc4eb04dcc15e76acd236ac5046`.
The receipt below covers the new RPM inventory, both signed runtime
trees and all 45,903 extracted entries. Use the same medium and receipt
for preflight and launch. The launcher never falls back to another image.

## Select the application and check the existing medium

The [launcher](run.py) defaults to `00ef48f4`. Set `--revision` to the
full application commit for both preflight and launch. The package,
host record and output directories follow that commit. All three media
use the same signed Fedora base. The default remains `media-06`.
The [login guest](../login-guest/README.md) keeps its own package
selection. The standalone Shell and relay diagnostics below use the
original control.

The `bb98cf11` bundle and receipt matched the
[x64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49470146352/artifacts/16845828722).
The live host record has SHA-256
`6673478e50ba184f5f952aa28dd0dcc449325ff178c6812be82780c7bce763c3`.
The host returned watch error 28 before the installed icon appeared.
Keep that failure and the separate cold report as controls.

The [next x64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49513187018/artifacts/16866351838)
at `37a79e77` has the same sandbox metadata. Its original live host record
has SHA-256 `dc16809abfe2344be8dba563477bff70ec3c55d60d1e05242f1ef1bc6719dc46`.
The icon did not appear before timeout on the host with exhausted
inotify watches. The fresh Shell trial passed separately.

The [source credit build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49523439254/artifacts/16869054986)
at `2d37d918` has live host input digest
`dba173105b91727cd51cce5dbf31b2037e9c5e5afc424178aef29235ba06e651`.
The [retry build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49532564435/artifacts/16876576488)
at `58d54666` has live host input digest
`0a175819189bd61180213a3d06e48a42d0605ee731a833aa2cbef74eeee3bdb9`.
The [drive recovery build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49690454714/artifacts/16951186654)
at `83b43f00` has live host input digest
`b3ce3368b7c9ee54e671ac7334424a13ea739cb1d6deaf81bae7a6d14f74674c`.
The [login checkbox build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49539230153/artifacts/16880363021)
at `f6ca516c` has live host input digest
`64b972dc27566d31a062bb48de714d2e8dd0de9ea9c45c150c6a27f9ba3e97a4`.
The [interrupted album removal build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49699942423/artifacts/16954848265)
at `ebfbe9f5` has live host input digest
`d0727a07d506483719e52c58b9136f4f9cee516208000e7de3016bdb46433075`.
The [peer deletion build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49710369259/artifacts/16960081093)
at `9bd98eb0` has live host input digest
`d7ec15333aa0ea4922c304344bef553783ed40388aa1c7c2daf4cf7efd36b40d`.
The [tray activation build](../../../../../docs/rust/candidate-artifacts.md#windows-tray-activation-at-3c272064)
at `3c272064` has live host input digest
`ab0b803642ecd09863986cc2b8e782e6ea7baf34f71a976b8b974b600ebbd0dd`.
The [scan rendering build](../../../../../docs/rust/candidate-artifacts.md#windows-scan-rendering-at-eb9e9adb)
at `eb9e9adb` has live host input digest
`b74248c3550fde93495b2f869e1a281279855bfe68538c7275237465e8dce956`.
The [software redraw build](../../../../../docs/rust/candidate-artifacts.md#windows-software-redraws-at-89770be3)
at `89770be3` has live host input digest
`8aba8aef78978f4244235ebf47afdab60578cf74c5cd33d64b6be4bf31575ff4`.
The [retained activation build](../../../../../docs/rust/candidate-artifacts.md#windows-retained-activation-at-586c6c36)
at `586c6c36` has live host input digest
`a24eddf0c125b466a3595870ad182304a87951ccf1bc097c8e49b4623cb0c00a`.
For `9bd98eb0`, `3c272064`, `eb9e9adb`, `89770be3` and `586c6c36`, the
private GNOME host session registered the export watch and verified live
refresh through repair and uninstall.
The [hidden editor build](../../../../../docs/rust/candidate-artifacts.md#windows-hidden-editor-at-bc7b7918)
at `bc7b7918` has live host input digest
`cc5c8eee059b59d09da2bab17a72aa97dcecde3e2adbf35a49a3d356832742e4`.
Its host reported watch error 28. A fresh Shell saw the application.
Use the matching observer tree for each package.

Record and compare the receipt digest before running the preflight.
It also checks the Fedora signature and image digest, rehashes
the original inputs, and creates a temporary NoCloud ISO. It compiles
the US and German layouts for `pc105` and `pc105+inet` with the matching
libxkbcommon and only the extracted keyboard data. This requires
neither a display nor a running VM. In `prepared.json`, `mediaBefore`
records the full comparison and `verified` remains false. Check
`revision`, `driverRevision`, `liveInputsSha256` and `buildSha256`
under `local-1215/checks/menu-guest-prepare-01/preflight-NN` for `37a79e77`, `2d37d918`, `58d54666` and `f6ca516c`.
Use `local-1216/checks/menu-guest-prepare-01/preflight-NN` for `83b43f00`,
`ebfbe9f5`, `9bd98eb0`, `3c272064`, `eb9e9adb`, `89770be3`, `586c6c36` and `bc7b7918`.
Use `local-1217/checks/menu-guest-prepare-01/preflight-NN` for `d0e8d92e`.
Its first live host input digest was
`65861ad5375a15c2aecf4c24438c3d318ad7dc0e3b14b8faed4ab0c4f721271d`.
The host watch probe reached error 28 after nine watches. The first
live Shell did not show the icon. The fresh Shell comparison passed.
Earlier applications use their own `local-1214` directories.
Use an unused attempt number.

```sh
qa=tools/rust-qa/prototype/flatpak/menu-guest
revision=d0e8d92e854256ad7416fcade700aa41049c9293
medium=media-07
media_sha256=28bc0572c957cad0243b13517e571b2cb541cf298cf1f033f4f59a474f5097c7
python3 -IB "$qa/run.py" --fedora-cloud --medium "$medium" --media-sha256 "$media_sha256" \
  --revision "$revision" --attempt 2
```

### Private x64 packages

For `55eead68` use the command below. Compare all 15 guest drivers
with that revision. The host trial used observer `f4729067`.
The change to `gnome_desktop.py` is separate from the menu helpers.
The host input record has SHA-256
`38ff8700d94a658a57d88940c9cdeeb866b5436e68415d14a4dabbde7aaf9244`.
The host could not register its export watch. Keep the failed live
refresh separate from the independent trial in the Fedora guest.

For `239ac522` use that revision and its own 15 drivers.
The live host input record has SHA-256
`ad0e1ba100b2184bbf78953d86345ccfd6ddadd39d0fac10fad0b82fba03ebf5`.
The first host trial registered its watch but timed out after uninstall.
Keep that result separate from the guest and any later host trials.
Keep the [1e7ddbf0 preflight](../../../../../docs/rust/local-1e7ddbf0.md#fedora-guest-preparation)
with its own host record and application.
The [089b679d preflight](../../../../../docs/rust/local-089b679d.md#gnome-tray-and-menu)
used its own package and drivers.

At `1e7ddbf0` the host refreshed the grid in the same GNOME Shell.
Keep the separate guest preflight distinct from a guest login.

For the [04b07ae3 preflight](../../../../../docs/rust/local-04b07ae3.md#gnome-restart-and-fedora-menu-inputs)
select that earlier revision and check its own 15 drivers,
including the host input digest and corresponding build receipt.
The host test failed to register the export watch.

For the [45924d7e preflight](../../../../../docs/rust/local-45924d7e.md#fedora-menu-guest-inputs)
use its own 15 driver files and `media-09`. This is an excluded
package. Two driver files changed since the preceding trial. The
Fedora inventory now has 25,134 paths. Nine were added, five removed
and 43 changed. The new image uses the same signed runtime commits.
Its SquashFS SHA-256 is
`68cb4add93d5112093ec8ce21a26156d399024734b8154de316ef17dc2175747`.
The strict comparison covers 46,067 entries.

Keep [d20952e9](../../../../../docs/rust/local-d20952e9.md),
[44fb4fa4](../../../../../docs/rust/local-44fb4fa4.md),
[98cc6afe](../../../../../docs/rust/local-98cc6afe.md),
[0e273981](../../../../../docs/rust/local-0e273981.md),
[38ed921d](../../../../../docs/rust/local-38ed921d.md),
[107e3955](../../../../../docs/rust/local-20c5c34d.md#checks-at-107e3955)
and `20c5c34d` as excluded controls. For these older controls set `revision`
to its full commit from [run.py](run.py) and select its own private root,
build receipt and live menu record. The 15 driver files match
the earlier observer byte for byte. Check the same `media-08`
against the original receipt before boot.

Set `IFW_MENU_PACKAGE_ROOT` to the absolute path of the private build
directory outside the checkout, owned by the test user with mode `0700`.
Keep `flatpak/immich-folder-watch.flatpak`, `flatpak/build.json` and
`checks/menu-live2/inputs.json` together under that root. The launcher
checks the live host record and both package hashes. Earlier hosts exhausted
their inotify watches (error 28). Keep the successful fresh-Shell control
separate. Only the older controls use the scripts from Git at
`0a77dce020dacd7389b5f6ec2570b6cfeb3e86ec`, including the extended
GNOME startup timeout used on the host.

The local Fedora inventory changed since `media-07`. Of the 25,130
paths at that time, 4,050 were new or changed. Another 81 old paths were
absent. Keep the old image intact. The separate `media-08` uses the
same signed runtime commits. Its SquashFS SHA-256 is
`e44b249d4b089405f79fb40c5ab603b3164aa9ba3f9663606789f2f625fa46e7`.
The receipt binds all 46,063 extracted entries. To build a comparison
image in a new private area, create `checks/menu-guest-prepare-01`
under that root and use the preparation command above with
`media.py --medium media-09` for the newer comparison. Keep
different receipts separate. The earlier `media-08` receipt is
`1ef7a6eb98e948252ae89e63c2353bf970f47bb059f9300e53faef7a54de865e`.

Run the preflight against the reviewed image with an unused attempt
number. Keep the same environment and arguments for the separate
[live launch](#run-only-with-the-guest-slot-free).

```sh
umask 077
export IFW_MENU_PACKAGE_ROOT="${IFW_MENU_PACKAGE_ROOT:?}"
qa=tools/rust-qa/prototype/flatpak/menu-guest
revision=55eead6822509b025979cf925052a50540d51928
medium=media-09
media_sha256=d7ce72b841b99d1ded35d637d93f712e226b29144499de0b8cea6a964796e0cc
python3 -IB "$qa/run.py" --fedora-cloud --medium "$medium" --media-sha256 "$media_sha256" \
  --revision "$revision" --attempt 1
```

Inspect `checks/menu-guest-prepare-01/preflight-01/prepared.json` and
`inputs.sha256` under the private root. A preflight leaves `verified`
false. Only the live run can establish refresh in the same Shell.

## Check GNOME startup in a private namespace

Use the unprivileged Fedora host with Bubblewrap. The startup check
uses the same private extraction immediately after the full comparison.
Keep the receipt and full command output. Only the
extracted system files, synthetic account and fixed QA code enter the
namespace. It has its own loopback interface, session bus, private system
bus, Wayland compositor and temporary runtime directory. The check calls
the same GNOME startup function as the guest and verifies the GJS Gio
overrides, the compositor's socket, its bus owner and AT-SPI. No product
or server runs during this step. A successful startup cannot establish
whether live grid refresh works or whether a watch can be registered.
The host probe has no FUSE device and still shares the host's watch
quota. The reduced system tree omits the Evolution calendar service
and IBus daemon. Record their startup warnings separately from the
Shell startup marker. Keep shutdown diagnostics with the same run.

```sh
systemd-run --user --scope -p MemoryMax=880M -p MemorySwapMax=0 -p CPUQuota=75% \
  ionice -c 3 nice -n 15 python3 -IB "$qa/shell_smoke.py" \
    --media-sha256 57fbce29742d801b6be047678ebdfff287a5892c765c458de628763994d28812
```

## Diagnose the transfer separately

In `run-09` the live icon opened the editor. Its first transfer timed
out. The editor starts the saved connection check and watcher together.
The previous relay rejected the check's empty multipart upload as a
failed photo, closing the channel before the actual PNG could arrive.
The same worker reproduced this with the private loopback peer.

To exercise just the relay with a fresh disposable Immich instance,
first stop the guest and reserve the fixture resources. Use a new
attempt number. This command uses Docker on the host. The original
worker runs in a separate Bubblewrap namespace with loopback only.
Its digest must match the Flatpak input record. It uses a temporary
profile, the checked runtime's public trust bundle and the original
transfer observer. No desktop or VM runs in this comparison.

```sh
python3 -IB "$qa/relay_trial.py" --attempt 1
```

Check `relay-peer-01/relay.json` for one empty permission request
(400), one created upload (201) and two matching originals (200).
The relay accepts only the worker's exact empty multipart frame as
that permission request. The additional permission probes use fixed
empty or invalid inputs from `ifw-immich/src/access/request.rs`.
They must be refused by the server. They count as neither an upload
nor an original download. Only a nonempty `menu.png` part in a valid
form can be the upload. The diagnostic records only fixed stages and
HTTP statuses for the last 64 exchanges. The guest trial stores its
own `relay.json` even after a failure. Neither a worker-only run nor
a successful relay exchange proves that GNOME refreshed its live grid.

## Run only with the guest slot free

Use the normal host user and home directory for the shared guest lock.
Choose a new attempt number from 1 to 99 on each repeat. Preflights
and launches use separate directories and independent numbering.

```sh
python3 -IB "$qa/run.py" --fedora-cloud --medium "${medium:?}" --media-sha256 "${media_sha256:?}" \
  --revision "${revision:?}" --attempt 2 --launch
```

The launcher checks the base image structure and refuses a backing chain.
It uses a disposable qcow2 overlay, read-only ISO and desktop SquashFS,
and a separate 128 MiB ext4 result disk. No host paths are exported to
the guest. A single virtio serial port carries the bounded HTTP requests
for the test to the internal private Immich 3.4.2 instance. The guest has
no NIC. The application uses the existing transfer observer and a loopback
endpoint. Docker stays on the host. The desktop has a synthetic account,
an isolated bus and a private installation inside the guest.

For Fedora Cloud, keep `fedora.json` with the boot evidence. Require the
assigned trial ID, Fedora 45 x64 kernel and enforcing SELinux before and
after the desktop session. If the base lacks Bubblewrap, the outer
launcher comes from the checked Fedora medium. Its hash is compared
with the RPM inventory. A failed launch does not switch the launcher
or change the guest's security settings.

Cloud-init creates the locked test account `ifwmenu` (UID 1801) with
no added groups. Provisioning uses `runuser --login` with the stock
Fedora `runuser-l` PAM stack. A successful account switch alone is
insufficient. Require `loginctl show-session self` to identify a local
session for that user and service. On failure check `guest.log` for the
login diagnostics and the last guest runuser and logind messages.
Retain `session.json` with
`fedora.json`. Check the local logind session, UID, private runtime,
SELinux context and mode, launcher path and digest, loopback-only
interfaces, read-only media and ordinary access to `/dev/fuse`.
The session must have no access to the result disk or serial port.
Only provisioning opens the serial peer, stores the checked input
record, collects bounded regular files from fixed paths on the overlay
and writes the completion marker.

The outer Bubblewrap process runs under the login UID without guest
capabilities. Its private namespace follows the original host observer.
It uses synthetic UID 0 inside that namespace, a fresh `/run/user/0`,
empty device directories in a private `/sys` and only the FUSE device
from the guest. The synthetic user owns the separate test output and
cache copies. The signed desktop files, pinned runtimes, bundle and
observer sources stay read-only. This PAM session does not exercise
graphical login or the application's login startup preference.

The guest limits a serial request and response to 30 seconds. On failure
the relay closes the channel. The host retrieves the fixed diagnostic
files after the guest stops, including after a timeout. It compares the
single successful upload and both original downloads with the saved
asset ID, file length and SHA-256. The receipt contains only the synthetic
transfer metadata. Keep HTTP headers, API keys and bodies out of logs.
The host also checks the pinned deployment, both images, desktop path,
grid state, editor and watcher PIDs, file identities, mapping and
account clock against the guest report.

The host runs the post-boot comparison even if the guest fails.
Keep `media-after.json` alongside the initial receipt. A guest SquashFS
error, missing completion marker or failed post-boot comparison prevents
acceptance. Only count `run-NN/verified.json` after the launcher exits successfully.
Require zero watch errors, one Shell PID, two editor lifetimes with the
original watcher retained across second activation, a single synthetic
PNG upload, both original readbacks, and retained profile data with
no icon after removal. Keep `result.json`, `inputs.json`, `inputs.sha256`
and `prepared.json`. On failure inspect `console.log`, `guest.log`,
`gnome-shell.log` and `last-grid.json` when available. Do not count
a guest lacking FUSE, a failed extension load or a cold Shell as a pass.
