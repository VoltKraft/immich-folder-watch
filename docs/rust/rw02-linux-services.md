# RW-02 Linux desktop services

## Tray watcher that exports its interface late

An Ubuntu x64 run observed a watcher that owned its well-known D-Bus name
before exporting `/StatusNotifierWatcher`. The ordinary GUI at `d4641e5`
retries while the same unique owner reports an unknown object, interface or
method. The first retry follows after 100 ms. The delay doubles up to 30 s.
The GUI keeps its visible startup fallback, and an owner change interrupts
the wait. A successful acknowledgement or an explicit refusal puts the
observer back to waiting for an ownership change.
[Original Ubuntu observation](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46141403406) ·
[Private D-Bus and X11 comparison](../../tools/rust-qa/gui/delayed-watcher/README.md).

The Linux GUI now calls the timer in the already linked `async-io` 2.6.0
directly. The four regenerated GUI package and feature reports differ from
the preceding reports only in the lockfile digest. The existing registry
archives, compiler sources and licenses were used for the comparison.
[Target digests](../../rust/audit/gui-profile.json).

On Fedora x64 the retained GUI (`87013387…`) made one call. It missed
the export after 2.009 s and remained unregistered five seconds later.
The corrected GUI (`65851a15…`) received five errors from the same
owner and an acknowledgement on its sixth call, 3.109 s after its first.
The owner selected Open and reopened X11 window 4194306. The original
worker inventoried the second file while hidden. Quit drained that worker,
closed the GUI and released its bus name. The raw results are
`artifacts/rust/delayed-watcher-fedora/{control-04,candidate-01}/result.json`,
with SHA-256 `b4f18dbcead550c4e6be290c242a5c43826f07744f9791b4e8306799bf5a46dd`
and `75aac6fcab00e78ee5024ac506c3bc2b5a0cac1ac5823c6ca5ed1dbb4b9a014d`, respectively.

At `e81d712` both native Ubuntu 24.04 desktops reproduced five missing-method
replies and an acknowledgement 3.105 s after the first call. Each recorded
one watcher owner, menu calls 13 and 17, the same original and reopened XID,
a new file seen by the original worker, and a clean Quit. Both archives matched
their published Actions digest. Their ELF files matched their native compiler
receipts (310 x64 units and 309 ARM64 units).
[Ubuntu run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46145759452).

| Target | Original archive SHA-256 | Delayed watcher result SHA-256 |
| --- | --- | --- |
| [Ubuntu x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46145759452/artifacts/15264066331) | `5e250eb166b24634cbf09b7ead713bff6cc57cb8a24627c3000596a4e943a688` | `5a46142076d9157d59b97c661815f5aeb883079dd70fc8dca33ca0f9467a191f` |
| [Ubuntu ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46145759452/artifacts/15263554147) | `eda06c098e42a8cfc13a409a6a9c013eb65fb7742829127c8e37d05170839620` | `85b0c1c465783a04cd1774f923e0390beba3c6ed6cb936a93623f2eb5512d97a` |

On 2026-11-20 a Fedora 45 x86-64 Documents portal granted a real directory,
accepted handle-relative downloads and refused the shared lock needed for uploads.
The shipping .NET reader and the Rust reader both returned Linux error 38
(`ENOSYS`) for the same media entry. The independent tray trial kept the
application reachable across watcher loss, refused registration and replacement.
The Linux upload feasibility gate remains open for this distribution.

## StatusNotifierItem and desktop activation

A standalone Rust service exported `org.kde.StatusNotifierItem` and
`org.freedesktop.Application` on a private session bus. It used the existing
desktop lifecycle policy and sent actions to a separate native eframe process.
An external X11 client observed the actual mapped window. A synthetic watcher
checked that the registration sender owned the item service name. It accepted,
delayed and refused registrations under separate D-Bus unique names.

| Observed sequence | Native result |
| --- | --- |
| Background launch with an accepting watcher | No mapped window. Calling the registered item's `Activate` mapped the GUI. |
| Close, then remove the watcher | The GUI stayed hidden. Freedesktop `Activate` reopened it without a watcher. |
| Stall one registration, replace that watcher with a refusing owner, then an accepting owner | The service accepted the new owner. The stalled first owner replied afterwards and the service retained the new registration. Its item reopened the window. |
| Lose the final watcher while visible, then invoke desktop Quit | Both native processes drained and exited with status zero. |
| Start with registration refused | The GUI opened. Desktop Quit remained reachable. |

The service subscribes to `NameOwnerChanged` before reading the current owner,
addresses registrations to the unique owner and confirms ownership before
accepting the result. The observed panel was the controllable protocol peer.
Visual integration with GNOME, Plasma and released Flatpak packages is outstanding.
At `11e4e6f` both native Ubuntu architectures passed all eight steps. Each
observed the window after registration refusal, loss, replacement, delayed
acknowledgement and final Quit. Both completed the SNI test independently
of the later Documents reference-build failure.
[Native Ubuntu jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44825008977).
The separate GUI assessment covers native window close and Wayland presentation.
[Native GUI evidence](rw02-native-gui.md)

### Watcher handover in the original background GUI

On Fedora x64, five separate owners requested or released the watcher name
while the same Rust GUI stayed hidden. The first owner delayed its reply.
The second accepted registration before that delayed reply arrived.
Another delayed reply arrived after the fourth owner had already refused
registration. The GUI accepted only the second and fifth owners. D-Bus
serials 7, 9, 20, 23 and 27 identify the requests and their matching replies.
The original GUI exited on desktop Quit without mapping a window.

The executable SHA-256 was
`9ffe6349d5d7a56ef652ef823bd174ff9ef366a50e21c3708f3b8bdb47f4d3fc`.
The report under `artifacts/rust/linux-services/gui-watcher-9ffe634/replay-01/`
has SHA-256 `2512d739db79b7765dc915800f5f0f994c0555548f5af5b14bdf4597392d6c7f`.
The original bus trace has SHA-256
`5da695ecdf97b8d1cd72abaeaff3bacbb1f8fdda3d1fe3cef96533a17c5c033e`.
Run the observer against a matching native build and a fresh output directory.
[GUI observer](../../tools/rust-qa/linux-services/gui_watcher.py) ·
[Panel test](rw02-plasma.md#open-restart-and-quit-from-the-plasma-menu).

```sh
python3 -B tools/rust-qa/linux-services/gui_watcher.py \
  --gui artifacts/rust/gui-build/release/native-gui-assessment \
  --output artifacts/rust/linux-services/tray-gui-handover
```

## Actual Documents grant

The driver ran the packaged `xdg-document-portal` 1.22.1-2.fc45, its real
permission store, libfuse 3.18.3 and kernel 7.3.4-300.fc45.x86_64. The
independent test producer exported a temporary directory descriptor with
`Documents.AddFull`, the directory flag and a read-only grant to
`org.example.IfwServices`. The interface reported version 5. In run
`documents-pfbubzh8`, it returned the opaque document ID
`w6cpph3b65cm8Uzpe9s_8g`. The kernel mount was `fuse.portal` at
`/run/user/0/doc`. The backing directory was `/tmp/producer/source`.
`GetHostPaths` independently reported that backing location.

The Rust consumer requested the mount point and opened
`/run/user/0/doc/by-app/org.example.IfwServices/w6cpph3b65cm8Uzpe9s_8g/source`.
It received only the document ID and directory basename. A second mount
namespace covered the producer tree with an empty filesystem and dropped all
capabilities. This scope also applied to the grant-view .NET caller and independent
native lock contenders. The mount service's namespace root mapped solely to the
invoking user's UID 1000. Creating the private FUSE mount required
`CAP_SYS_ADMIN` inside that user namespace. All test processes used fresh
network, PID, mount, IPC and user namespaces, a private bus and a synthetic home.

| Grant state | Observed filesystem operations |
| --- | --- |
| Read only | Enumerated the album and opened its directory. Shared media reads returned `ENOSYS`. Creating download staging returned `EACCES` (13), with no new backing entry. The adapter rejected `..` and a symlink to an external fixture. |
| Read and write | Published a synthetic download. A second no-replace commit returned `AlreadyExists` and preserved the destination. Cancellation removed its payload. The backing observer verified the bytes, the empty mode-0700 transaction container and the unchanged outside sentinel. Shared media reads still returned `ENOSYS`. |
| Revoked | A fresh consumer could no longer open the granted root. The producer deleted the transient document. |

Independent review identified that a hidden target could also explain the original
external-link refusal. Three stronger runs exercised a second link inside the
grant. An ordinary open followed that link and verified 31 known bytes. The
handle-bound adapter refused both existing links with its policy error and
rejected parent traversal as invalid input. Creating staging at read-only access
returned `EACCES`. A fresh consumer got `ENOENT` after revocation.
These results held on the packaged daemon (`documents-p53fojfi`), the pristine
1.22.1 build (`documents-wpog1n7i`) and the upstream backport
(`documents-uo8auzxl`). Independent rereview closed the finding after checking
the controls, both source trees and the three native records. The evidence index
includes the input, observations, lock results and daemon trace for each run.
[Reviewed grant probe](../../tools/rust-qa/linux-services/src/bin/grant.rs)
and [run hashes](../../tools/rust-qa/linux-services/evidence.sha256).

The granted directory was real. The producer supplied its synthetic selection
directly using `AddFull`. This run exercised the per-application FUSE view in a
private Linux namespace. Installed Flatpak identity and an interactive chooser
require separate tests.

## Independent shipping reference and writer controls

The offline .NET 10.0.401 SDK built a small caller using a project reference to
the unchanged shipping Core. It called `SecureWatchRoot.Open` and
`OpenRead("album/original.jpg")` on .NET runtime 10.0.12. The native adapter
uses a nonblocking shared `flock` on the media handle. A second process
attempted an exclusive nonblocking `flock` before writing and syncing the known
fixture bytes. The D-Bus service, FUSE daemon and both contenders used independent
processes and open handles. [Shipping Linux adapter](../../src/ImmichFolderWatch.Core/Services/SecureFileSystem/SecureNativeFileSystem.Linux.cs)

| Test on the packaged daemon | Result |
| --- | --- |
| Uncontended .NET backing read | Acquired and verified the source bytes. |
| .NET backing read held, backing writer requests exclusive lock | Writer received `EAGAIN` (11) without writing. |
| Backing writer holds exclusive lock, .NET opens backing source | Reader received `EAGAIN` (11). Both reader and writer succeeded after release. |
| .NET opens uncontended grant source or a backing writer is already active | `Acquire shared media read lock failed.` Inner native error 38. Native shared and exclusive grant-view `flock` also returned 38. The daemon trace records `FLOCK -> error 38`. |
| Whole-file POSIX record locks (`lockf`) | A backing POSIX writer acquired and wrote despite the shipping backing `flock` reader. A second grant-view POSIX writer also acquired and wrote while another process held a grant-view POSIX shared lock. This mechanism fails the required exclusion. |

Uploads through this installed portal must retain the safe capability refusal.

## Private daemon comparison

On the same machine the same driver ran against a private build of the 1.22.1
release containing the upstream native `flock` implementation from commit
`caa5ae9e21e44c70c0cf3e7fa78de557acd3ea57`. The binary's SHA-256 was
`d58417869c6961c5ea318744b563ec728fa6101af9e228a83dd332ac371f90b6`.
[Reference build](../../tools/rust-qa/portal-reference/build.py)

In run `documents-zcmtpflz` the daemon returned document ID
`p8U1OwBjzQ_t4E2nkKRKrw`. Safe Rust reads through both grant scopes returned
the verified fixture bytes and current handle identity
`{ volume: 97, file: 2955573752479479400 }`. The compiled shipping .NET
reader read those bytes through the grant as well.

| Competing processes on this build | Observed result |
| --- | --- |
| .NET shared reader held on either backing or grant view | A consenting exclusive writer on either view received `EAGAIN` (11) without writing. |
| Exclusive writer held on either view | New shipping .NET readers on both views received `EAGAIN` (11). |
| All handles released | Independent writers acquired, wrote and synced fixture bytes through both views. Fresh .NET readers succeeded through both. |
| Read-only, read-write and revoked grants | Write refusal, publication, no-replace collision, cancellation, stable sentinel and post-revocation denial passed as in the distro trial. |

The result establishes a working cooperating-lock path on this specific build.
The installed Fedora package still reproduces the refusal above. Distribution
support and deployment with a released implementation remain open.
Three builds of the backport produced the same executable. The pristine
upstream release built with the identical toolchain and options reproduced
the distribution's lock refusal through the same FUSE harness. [Source,
build identities and control run](rw02-portal-upstream.md).

## Reproduction and evidence

Both native Ubuntu 24.04 runners at `2e7ed89` passed the tray and Documents
cases. Each mounted `fuse.portal`, checked the private per-app view, refused a
read-only write, published and cancelled staging work, protected both links
and the outside sentinel, and observed `ENOENT` after revocation. Both the
shipping .NET 10.0.15 reader and Rust received `ENOSYS` for the required shared
media lock through the distribution's portal. Direct backing-file contention
returned `EAGAIN`, and the backing writer succeeded after release. The separate
folder chooser jobs failed when the older frontend lacked the host Registry.
Downloaded archive SHA-256 was `08ea99fc1afb7ad5b5692f51fbb357269a7922afc46c9d98ba22d52076db4959`
for x64 and `beabdb7315e2eb4f754585696275468f16c532706ad19fa0e7de94e41b0094b5`
for ARM64. [Native job and artifacts](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44828363871).

The standalone workspace uses Rust 1.100.0, edition 2024 and frozen inputs.
All 85 registry lock records match the GUI assessment. The Linux normal/build
tree activates 67 third-party packages. The build driver compared their feature
sets against the GUI tree and verified 3,254 unpacked files against the exact
archives. The product workspace keeps its independent lockfile.
[Service workspace](../../tools/rust-qa/linux-services/Cargo.toml) ·
[GUI dependency assessment](rw02-gui-dependencies.md)

Use the repository's pinned toolchain and public Cargo registry cache, the
native Linux GUI assessment executable, the .NET SDK selected by `global.json`
and the offline Core NuGet cache. The distro trial additionally requires
bubblewrap, an independent Xvfb or Xvnc server, the session D-Bus daemon, PyGObject
with GIO, a native software Vulkan implementation, and user-namespace FUSE mounting.
On this Fedora system the launcher used the portal services under `/usr/libexec`.

The first clean Ubuntu checkouts lacked the shipping project's generated
`bin` and `obj` directories. Bubblewrap refused to create mounts for them
inside a read-only source tree before either Documents test ran. The revised
builder individually mounts the tracked source and project files, and places
all generated files under its private output. A fresh Fedora offline build
reproduced both the previous shipping Core and caller DLLs byte for byte
from the same 81 inputs.

```sh
python3 tools/rust-qa/linux-services/native.py build
python3 tools/rust-qa/linux-services/native.py lint
python3 tools/rust-qa/linux-services/native.py oracle
python3 tools/rust-qa/linux-services/native.py tray
python3 tools/rust-qa/linux-services/native.py documents --expect-lock enosys
sha256sum --check tools/rust-qa/linux-services/evidence.sha256
```

To exercise a separately reviewed reference daemon, supply
`documents --portal-binary artifacts/rust/portal-reference-build/PATH --expect-lock supported`.
The launcher resolves and bounds the source path, records the executable's SHA-256
and mounts it read-only at `/probe/xdg-document-portal` in the private namespace.
Each run creates a distinct directory under ignored `artifacts/rust/linux-services`.
The input manifests bind the driver, product and test sources to the executable
hashes. The local hash index covers both daemons' inputs, grant operations,
cross-view lock outcomes and traces, as well as the watcher run's inputs,
observations and late reply. [Evidence index](../../tools/rust-qa/linux-services/evidence.sha256)
