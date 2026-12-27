# KDE Plasma tray integration

On 2026-11-21 the native Linux x64 Rust GUI started hidden, opened from
two actual Plasma panel clicks, hid after each native X11 close, and drained
on Quit. The KDE watcher removed the exited application's item. KWin and
Plasma Shell ran as separate Ubuntu 24.04.5 processes on the local Fedora
7.3.4-300.fc45.x86_64 kernel. KWin used llvmpipe on an isolated 1280 × 900
Xvfb display. The application rendered with Vulkan llvmpipe. [Native observer](../../tools/rust-qa/plasma/observe.py)
and [previous watcher lifecycle controls](rw02-linux-services.md).

Ubuntu x64 repeated two actual X11 pointer clicks on the Plasma-owned tray
in `a66e045`. Both delivered `Activate` from the shell's bus connection to
the Rust item, reopened the same window and were followed by a native close.
Quit drained the application and removed the item. The result SHA-256 is
`c4d3ac2c06725eb072249bc3da929cb5cd287ddaf684af18bd48b9b8a85d2d50`.
[Verified archive](rw02-native-gui.md#native-follow-up-at-a66e045).

## Native Ubuntu ARM64 panel at 6af7100

At `6af71006c17e4f3014f6046ccd32b2f9dd192c72`, two X11 pointer clicks on
the branded item in the Plasma panel reopened the hidden Rust GUI on a
native ARM64 runner. The shell's D-Bus messages 248 and 250 carried the
observed screen coordinates (163, 878) to the application's registered
item. Both openings mapped window `0x1a00002`. Two window-manager close
requests hid it. Quit drained after 12 UI passes and KDED removed the item.
[Native ARM64 job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45144662858/job/137590852330) · [Original archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45144662858/artifacts/14805991978).

Independent decoding of the two 22 × 28 button images counted 303 and
294 colors, including 277 and 259 gold pixels. The neighboring button
had seven colors each time. The first button image matched the same region
of the full 1280 × 900 screenshot byte for byte after RGB decoding.
KWin, KDED, the watcher, Plasma Shell and the GUI reported AArch64 ELF
machine 183. KDED owned the watcher. The loaded Qt Core, Qt Quick and XCB
objects in the shell and the watcher plugin in KDED matched the actual
ELF files extracted from the four authenticated ARM64 packages.

The GUI executable SHA-256 was
`aed7d2f2e5d9e67c5f249710e25de72090df8d0ad60433d4ad8f7ec132899b3c`.
The archive bound its native build to 23 application inputs and seven
observer sources. All five embedded icon frames matched the project
artwork. The original result had SHA-256
`f754c5637396732b2bdab1dfe38ecd36142e9d43368cc5be8c838dc941a6bf00`,
the Actions archive `39953a567e721e356eeb54a8587848e94cfe117c6ecdc88e6e875ea366fd9015`,
and the independent readback `24a65cb2bea2f7ad609d5d226067973f77e8f4058f7220baf2cab7d5bfced522`.
The 21 original panel files are under `plasma/runs/plasma-yb6be126/` in
that archive.

Ubuntu x64 repeated the two panel clicks in the same run. D-Bus serials
248 and 250 carried the click at (163, 878). KWin mapped the same
`0x1a00002` window each time. Two native closes hid the window, Quit drained
after 11 UI passes, and the watcher removed the item. The original panel
result SHA-256 is `2f5821b945108573fe5467a5c0215b192b9c13778b3ffe1389c421c797e5c673`.
Independent image, executable and library readback produced SHA-256
`7ed39ec64ce3eee3a4b3be11bc98ffa8a4b405c1678b4a7ebd731e54569d715a`.
[Original x64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45144662858/artifacts/14806677718).

### Two panel activations with the current GUI at 6cd7757

In the hosted desktop run at `9313f39`, the Plasma step failed on both
Ubuntu architectures. Both architectures had passed the preceding run at
`cd15d1c`. The Plasma sources, package manifests and Linux GUI sources were
identical between those revisions.
[Hosted run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46017375691) ·
[Preceding run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45980883765).

At `6cd7757` a local offline build used the reviewed Rust compiler, the
Noble linker environment and the current GUI sources. In a private Plasma
desktop using the prepared Noble x64 guest on the Fedora kernel, its real
panel delivered two `StatusNotifierItem.Activate` calls at (163, 878).
Both opened GUI window `0x1a00002`. The two icon crops contained 277 and
259 gold pixels. Both neighbouring control crops contained zero. The
watcher list was empty before registration and after Quit.

The executable SHA-256 is `4bc5c47e538b581c9341298387f27370015a9a8ee7b0dae8a2b4b461b655a6a1`.
The raw report, screen crops and activation log are in
`artifacts/rust/plasma/noble-6cd7757-33gatgnn/observations/plasma-ivr6h9xb/`.
The report SHA-256 is `e0be6958ef823fcefe5d120852bcb018805f43b9d35c77a073b178a6d348f5a8`.
This replay used the previously authenticated packages already present on
disk. The hosted step starts by downloading and checking its package set.

Both completed Ubuntu job logs identify HTTP 503 during package acquisition.
The x64 request was for `python3-gi_3.48.2-1_amd64.deb`. The ARM64 job was
fetching the architecture-independent `plasma-workspace-data_5.27.12-0ubuntu0.1_all.deb`.
Neither reached the panel observer. Fresh downloads from the same snapshots
matched the signed package tables at 232,016 and 6,684,718 bytes respectively.
The acquisition helper now retries a same-origin 503 within its existing
three-attempt limit and honours bounded `Retry-After` values. The original
SHA-256, size and archive-origin checks apply to each download.
[x64 failed step](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46017375691/job/140567849334#step:31:1) ·
[ARM64 failed step](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46017375691/job/140567849548#step:31:1) ·
[Acquisition controls](../../tools/rust-qa/portal-noble/test_control.py).

## The visible tray entry

The original Rust GUI registered `org.example.IfwGuiProbe/StatusNotifierItem`.
The shell exposed a push button named **Desktop input probe**, yet its entire
22 × 28 screen rectangle was the panel background. The item exported its
title and status without an icon. The installed Plasma applet uses the
item's icon pixmap or theme name when drawing this button.
[Plasma 5 system tray implementation](https://invent.kde.org/plasma/plasma-workspace/-/blob/v5.27.12/applets/systemtray/package/contents/ui/items/StatusNotifierItem.qml).

The Linux item now exports the project's folder artwork in `IconPixmap`.
The D-Bus property has signature `a(iiay)`. Its 16, 22, 32, 48 and 64 pixel
frames use straight-alpha ARGB32 in network byte order. The test guest
recreates all 32,656 bytes from the canonical SVG and checks each frame
returned by the application. The application embeds those bytes and uses
its existing zbus dependency. The artwork SHA-256 is
`402073a5d81779a92c54629de7fb16a511c0764391bcdec060095c691b3d0a31`.
[Project artwork](../../assets/branding/logo.svg), [reconstruction](../../tools/rust-qa/plasma/brand.py)
and [StatusNotifierItem icon specification](https://specifications.freedesktop.org/status-notifier-item/latest-single/#icon-pixmap).

| Native x64 observation | Original item | Branded item |
| --- | ---: | ---: |
| Colors in the button before the first click | 1 | 303 |
| Gold-colored pixels before the first click | 0 | 277 |
| Colors / gold pixels before the second click | 1 / 0 | 294 / 259 |
| Colors in the neighbouring tray arrow | 7 | 7 |
| Panel activations opening the actual Rust window | 2 | 2 |

The original native binary `a94b3ffa9545` and the first corrected binary
`156655d94247` produced these counts in `plasma-eyruvb9v` and
`plasma-k1odgpap`. A freshly reconstructed guest repeated the original
control in `plasma-cl0sinbp` and observed the same counts for the integrated
binary `afb90507e465` in `plasma-acgjk77x`. Both final runs used the same
observer and rebuilt the icon bytes from the project SVG.

The matching probes began with an empty registered-item list. The D-Bus
watcher belonged to KDED, and the panel's `org.kde.plasma.systemtray`
applet belonged to the observed Shell PID. The driver obtained the
button's bounds from that PID through AT-SPI. Immediately before each
XTEST click it verified the actual pointer position and the Shell-owned
X11 dock beneath it. The private bus monitor saw two `Activate(163, 878)`
calls from the Shell to the Rust item. The external X11 observer verified
the window title, owning PID and mapped state through KWin. Both native
closes hid the window. Quit removed the registration and the GUI logged
`DRAINED`. [Source-bound observations](../../tools/rust-qa/plasma/evidence.sha256).

The frame check requires at least eight colors and twelve gold-colored
pixels in the actual button. AT-SPI supplies the button name and the screen
capture supplies the visible pixels. The negative control accepts only the frozen
original binary and build receipt, requires missing icon properties and
demands exactly one color in its screen crop. The ARM64 inputs and native
test are described below. Plasma Wayland and installed-candidate behavior
have separate evidence requirements.

## Private Noble runtime

The x64 guest contains the signed Ubuntu Base 24.04.5 image and 696
Ubuntu binary packages. The release, updates and security InRelease
signatures validated against Ubuntu's archive keyring. Every selected
package's name, version, architecture, pool path, size and SHA-256 matched
the signed binary index. The separate CD image key authenticated the base
image checksum. Reconstruction checks each downloaded archive, every
package's complete copyright-file digest, and the KWin, KDED, Shell,
watcher and applet payloads before execution. The runtime uses a temporary
home, two private buses, a private X server and separate user, PID, mount,
network, IPC and UTS namespaces. The accessibility, artwork conversion and
shell packages are external QA inputs. [Image checksums](https://cdimage.ubuntu.com/ubuntu-base/releases/24.04/release/SHA256SUMS),
[release and executable pins](../../tools/rust-qa/plasma/ubuntu-amd64.json)
and [package and notice inventory](../../tools/rust-qa/plasma/ubuntu-amd64.tsv).

| QA package | Exact Ubuntu version | Licensing of the reviewed code |
| --- | --- | --- |
| plasma-workspace | 4:5.27.12-0ubuntu0.1 | Default GPL-2.0-or-later. The displayed StatusNotifierItem QML declares LGPL-2.0-or-later. The package notice covers its other components. |
| kwin-x11 | 4:5.27.11-0ubuntu3 | Default GPL-2-or-later. The package notice records the BSD, LGPL, documentation and other component terms. |
| kded5 | 5.115.0-0ubuntu5 | Default LGPL-2. The notice also identifies LGPL-2-or-later files. |
| libgdk-pixbuf-2.0-0 | 2.42.10+dfsg-3ubuntu3.3 | The main notice combines LGPL-2-or-later, LGPL-2.1-or-later and CC0-1.0. |
| librsvg2-2 | 2.58.0+dfsg-1ubuntu0.1 | Default LGPL-2-or-later with additional file-specific terms. |

## Reproduction

### Open, Restart and Quit from the Plasma menu

The shipping Linux application exports three menu entries in the order
Open GUI, Restart and Quit. A right-click asks the Plasma panel to show
them. The Rust fixture exports the same IDs and supplies the current
editor language through the StatusNotifierItem's `Menu` property and
`com.canonical.dbusmenu`.
[Shipping exporter](../../src/ImmichFolderWatch.App.Linux/Platform/StatusNotifierItem.cs) ·
[Rust exporter](../../tools/rust-qa/gui/src/linux_tray_menu.rs).

With the audited Noble userspace, the offline Rust GUI build and the
reviewed worker sources available, stage the paired executables and run
the menu trial from the repository root. Use a new name for each build.

```sh
python3 -B tools/rust-qa/performance/build_worker.py --name plasma-menu
subject=artifacts/rust/performance/subjects/plasma-menu
python3 -B tools/rust-qa/plasma/run.py --binary "$subject/native-gui-assessment" \
  --worker "$subject/ifw-performance-worker" --restart-watcher
```

The observer uses a fresh private X server, D-Bus and synthetic media
directory. It unloads and reloads the guest KDED watcher module, observes
the original GUI's registration, then selects the three commands on the
panel. It checks the foreground window, the language change, both worker
processes and the final removal of the tray entry. The `plasma/runs`
directory retains each run's inputs, screenshots, bus trace and results.
[Launcher](../../tools/rust-qa/plasma/run.py) ·
[Menu observer](../../tools/rust-qa/plasma/menu.py).

#### Native Linux x64 menu and watcher reload

Two fresh private Plasma sessions on x64 completed all three physical menu
selections. KDED unloaded and reloaded the watcher plugin on its existing
bus connection. In the second trace the watcher name lost owner `:1.5`,
regained that owner and received a new registration from the original
background GUI. The GUI stayed hidden with its original worker until Open.

| Selection | Observation on the second desktop |
| --- | --- |
| GUI öffnen | KWin activated the original editor window `0x1a00002` of PID 94. Clicking its English language button changed the menu revision from 1 to 2. The next popup displayed Open GUI, Restart and Quit. |
| Restart | Worker 100 exited normally before the GUI announced its new child 299. Its first inventory found two new files and the next found both unchanged. |
| Quit | Worker 299 exited normally. The primary drained and exited with code 0. KDED's item list was empty afterwards. |

The panel's own popup received all three clicks. The observations bind the
drawn rows and pointer coordinates to its X11 window and to each menu event
on the original bus. The panel exposed no accessible child rows for this
popup. The German and English popup images were byte-identical across the
two sessions.

All 31 GUI source inputs in the compiler receipt match `c1171b9`.
Both sessions used the same Ubuntu-linked executable
`8c8bfba1496d0b74424e6c316de6f8d58a488e6ebec6e89643384de88aecfb12`
and inventory worker `1df5522e13556332eb87523337eb4178f28765e4caa67d5945c3a4b38d94f5b0`.
The reports in `artifacts/rust/plasma/runs/plasma-oyacr1cj/` and
`plasma-18cgqlq_/` have SHA-256
`0081520fcacec4d932f3ee14a7f527da3ae1a4fdd7ccf00622f82a979815258c`
and `c094cea2e7c1797357077a2221dc4d796f8e45aa1d9f5495bd5afb48f712e728`.
The second menu bus trace has SHA-256
`641ecc655075fb3a3849206026aedfbc91fa71bce19f09c72496341a538c990b`.
The subsequent hosted run below repeated all three selections on ARM64.

In a third x64 session the observer checked the first two inventory
records after the original worker exited. New worker 300 reported two
changed files on pass 0 and zero changes among the same two files on
pass 1. It exited on Quit with the original GUI. The report in
`artifacts/rust/plasma/runs/plasma-ghqmldfd/` has SHA-256
`0d9a7bb71e9b863bd1bf1437cdc68c1d818362523dd32203b4ad863c887dfccc`.

### Native Ubuntu tray menu and worker restart at 9487dbe

On both Ubuntu architectures the physical panel reopened the same X11
window (`0x1a00002`) on two ordinary clicks. On a separate desktop for
each menu trial, the original KDED released and reacquired the watcher
and the same GUI registered again. The panel delivered menu IDs 1, 2
and 3. Open focused the original editor. The German and English labels
were visible in the panel's popup. Restart waited for the old worker to
exit. Each new worker found two new files on its first pass and the
same two files unchanged on its second. Quit drained the GUI and the
replacement worker, and KDED's final list was empty.

| Native runner and original archive | SHA-256 of the Actions ZIP | Worker PID before and after Restart |
| --- | --- | --- |
| [Ubuntu x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46114279356/artifacts/15251410283) | `34f94681826182e1656b614b99abfaad01c61d6821867eb54e019be514c692cd` | 102 → 316 |
| [Ubuntu ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46114279356/artifacts/15251093019) | `d508aa5b89f6acc1091e7947bf144593dc0ca2880e99a7a12abba237c557cd2c` | 100 → 291 |

Independent readback matched the two original ZIPs to their Actions
digests and verified the GUI, worker, their compiler inputs, the native
desktop executables and four loaded libraries per target. It checked the
six original popup images, the panel's bus calls and the worker exit and
inventory records. In the separate five-owner trials on both runners,
the hidden GUI accepted only the two current consenting watchers.
The per-target readbacks, original job logs and archives are under
`artifacts/rust/plasma/hosted-46114279356/`.

### Native Ubuntu menu at da032b2

At `da032b2` both native desktops completed the menu trial. Open restored
the original window. Restart replaced worker PID 102 with 298 on x64
and 100 with 294 on ARM64. Each replacement saw two file changes and then
zero. Quit drained the replacement, removed the tray entry and exited the
original GUI with code zero. Both archives bound the same eight observer
scripts and the selected GUI and worker sources to their native binaries.
The downloader logged no package-pool fallback in this successful run.
The paired readback is `artifacts/rust/rw02-plasma-da032b2/two-native-menus.json`,
SHA-256 `fa7e26aaf786aa2389a2969bba15d25f50d93751ea5b032cea37feca8b22c9a7`.
[Ubuntu x64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46343338478/artifacts/15344162057) ·
[Ubuntu ARM64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46343338478/artifacts/15344147108).

### Panel activation and artwork

In the desktop runs at `549066f` and `ba02f8b`, the public binary-pool
request received HTTP 403 on both architectures after fetching Ubuntu Base.
The corresponding Noble source acquisitions also received HTTP 403. The
logs omit the affected package names. Both Plasma package manifests now
name the dated Ubuntu snapshot corresponding to their signed review.
Independent retrieval matched all six original InRelease files including
their archive signatures, and the architecture-specific `libxcb-keysyms1`
files matched their frozen sizes and SHA-256. The snapshot times are
`20261121T210000Z` for x64 and `20261123T100000Z` for ARM64. The package
and notice checks still apply to every file at reconstruction.
[Ubuntu Snapshot Service](https://snapshot.ubuntu.com/) · [First native run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45167710471) · [Second native run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45172804405).

At `f0f1b61`, the ARM64 snapshot returned HTTP 503 for
`libnspr4_4.35-1.1build1_arm64.deb` and HTTP 504 for
`libappstream5_1.0.2-1build6_arm64.deb` on the subsequent job attempt.
Both failures occurred after the native GUI tests and before Plasma started.
HTTPS downloads from the Ubuntu Ports binary pool reproduced the exact
114,244 and 239,600 bytes and corresponding SHA-256 values in the signed
package records. The ARM64 package table was rechecked against all 691
original index entries.
[First acquisition](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46146597982/attempts/1) ·
[Second acquisition](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46146597982/attempts/2).

For frozen Plasma packages, three HTTP 500, 502, 503 or 504 responses
from the requested snapshot URL allow a download of the same member from the official
Ubuntu archive for amd64 or Ubuntu Ports for ARM64. A corrupt or wrong-sized file
fails verification before it enters the cache. The cached file must also
match the signed size and SHA-256 on offline replay.
[Package acquisition and table selection](../../tools/rust-qa/plasma/prepare.py) ·
[Transfer regression cases](../../tools/rust-qa/plasma/test_package_fetch.py).

At `86b95dc` the Ubuntu snapshot returned HTTP 503 for the amd64 desktop's
`kwin-data_5.27.11-0ubuntu3_all.deb`. A separate transfer trial injected the
three snapshot failures, downloaded the actual package from the amd64 pool
and reopened it from the offline cache. The 5,509,584 bytes matched the
reviewed SHA-256 `e51da453336650d813fb53add65820329d2b5b8aee84efe0e2d5495292134f1e`.
[Original native job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46338582954/job/141584588704) ·
[Ubuntu package pool](https://archive.ubuntu.com/ubuntu/pool/universe/k/kwin/).

At `aa7c895`, the snapshot returned HTTP 502 for the ARM64 `kinit` package
and HTTP 500 for the amd64 `libappstreamqt5-3` package. Both physical
Plasma menu tests were skipped. A transfer replay simulated each observed
status on the original snapshot and fetched both actual packages from
their matching Ubuntu pools. Their lengths and SHA-256 digests matched
the pinned entries, including on offline readback. The later snapshot
requests also returned both intact packages. The extra retry statuses
apply only to the reviewed Plasma downloads. The transfer receipt is
`artifacts/rust/rw03-ntfs-plasma-aa7c895/snapshot-acquisition-readback.json`
(SHA-256 `17ef17c6152619cede439076dbcdae4242dd711af6452e6bafb66380fe0540f4`).
[Original x64 and ARM64 jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46341707721).

Run `46149741404` at `0397d58` reconstructed the complete desktop on
each native host. All 696 x64 and 691 ARM64 packages came from the dated
archives. The GUI and worker binaries on each target matched those at
`f0f1b61` byte for byte. Two physical panel activations reopened the
original window. The real Open, Restart and Quit menu selections replaced
the worker and then drained it. Both hosts also passed the late export and
four startup argument cases. Independent readback verified the original
archives, panel captures, bus and process observations.
[x64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46149741404/artifacts/15265617672) ·
[ARM64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46149741404/artifacts/15265233403).

The separate Fedora acquisition replay simulated the two HTTP errors only
at the snapshot endpoint and downloaded both actual packages from Ports.
The packages matched the signed sizes and hashes and reopened offline.
Its `results.json` under `artifacts/rust/plasma/arm64-ports-replay-t18k4qrm/trial-s7rlkju0/`
has SHA-256 `4eed1e3bf1cd022d823bdc156ec14c563a1575c9be4ba46696fbe7784f4664cd`.

The local x64 guest rebuilt offline from Ubuntu Base and all 696 reviewed
archives. Its first probe used a Fedora-linked binary. The Noble loader
reported missing GLIBC_2.43 and GLIBC_2.44 before the application started.
The matching Noble-linked Rust binary `e346e5e7` then registered its icon
and reopened through two real panel clicks. The panel list was empty after
Quit. The new result in
`artifacts/rust/plasma/snapshot-native-check/plasma-qrvees5k/result.json`
has SHA-256 `746f9f2ebd381b513296ec64e3f92e9944d77128ff3437ba159998972eab6878`.

The private ARM64 guest uses the Ubuntu Base 24.04.5 ARM64 image and 691
packages totalling 415,479,768 bytes. APT resolved them against the ARM64
image's installed-package database. Independent verification authenticated
the Base checksum with the Ubuntu CD image key and all package fields
against the three signed Noble releases and their six ARM64 main/universe
indexes. Of these packages, 598 target ARM64 and 93 are architecture
independent. The review checked all 691 archive checksums and complete
copyright files. The shared package names have the same versions and notices
as x64. The two ARM64-specific C preprocessor packages carry the same
version and notice as their x64 counterparts. The GUI uses these tools as
external test inputs. [Ubuntu Base image](https://cdimage.ubuntu.com/ubuntu-base/releases/24.04/release/) · [Ubuntu Ports repository](https://ports.ubuntu.com/ubuntu-ports/dists/noble/InRelease) · [ARM64 runtime review](../../tools/rust-qa/plasma/ubuntu-arm64.json) · [Frozen package records](../../tools/rust-qa/plasma/ubuntu-arm64.tsv).

The native launcher checks the ELF architecture of the Rust executable,
Python, KWin, KDED, Plasma and the selected binary libraries. During the
panel run the observer reads the running service executables and the
Qt Core, Qt Quick, XCB and watcher libraries mapped in the shell and KDED.
Both the frozen x64 blank-icon control and a fresh x64 build from
`725f1cd` passed the new observer on an isolated local display.
The ARM64 run above also passed on Ubuntu's own kernel.
[Native Plasma workflow](../../.github/workflows/rust-linux-plasma.yaml).

On an Ubuntu Linux x64 or ARM64 assessment runner with Python 3.11 or newer,
Bubblewrap and tar, run the ordinary audited GUI build, then run these
commands from the repository root.

```sh
python3 tools/rust-qa/plasma/prepare.py --acquire
python3 tools/rust-qa/plasma/run.py --binary artifacts/rust/gui-build/release/native-gui-assessment
```

The first command creates `artifacts/rust/plasma/guest-amd64` or
`artifacts/rust/plasma/guest-arm64` and populates its private cache.
With the cache present, omitting `--acquire` reproduces
the guest offline in a fresh output directory. Package data is unpacked
inside Bubblewrap. Each assessment creates a fresh run directory. Retain
`artifacts/rust/plasma/runs/**` for the JSON receipts, the target-limited
bus trace, the GUI and desktop logs, and the panel and window images.
[Guest preparation](../../tools/rust-qa/plasma/prepare.py) and [launcher](../../tools/rust-qa/plasma/run.py).

The dedicated Plasma job builds the native GUI and its inventory worker
on both Ubuntu architectures. Each runner records the five-owner D-Bus
trial, the two ordinary panel clicks and the three menu selections after
the watcher reload. Its artifact contains the original executables and
their compiler receipts alongside the desktop observations. The same
job installs that GUI in a private Flatpak profile. A separate protocol
peer sends Open and Quit through the installed proxy after watcher
replacement. The artifact retains the signed Platform and GL deployment
receipts, both metadata files and the native GUI process evidence.
[Installed Flatpak procedure](rw02-instance.md#tray-watcher-replacement-and-menu-delivery-through-the-installed-flatpak) ·
[Native jobs and source inputs](../../.github/workflows/rust-linux-plasma.yaml).
