# Windows x64 tests on the local VM

For `rewrite/rust` and its draft PR, run Windows x64 tests in a disposable
copy of the local Windows Server 2025 Desktop Experience guest. Use the
configured display snapshot and a synthetic user profile. Build new
workspace inputs on Linux x64 with LLVM-MinGW. Retain the full source
revision, original input ZIP, its independently recorded SHA-256,
guest result and logs together. Use a fresh output directory for each trial.

On December 4 the host reported Btrfs checksum failures in the retained
`prototype-dqucjn_x/overlay.qcow2` backing image. A fresh overlay using
that backing also recorded virtual disk read errors. Use a verified healthy
backing on reliable storage for Desktop Experience trials. The
[package and shutdown evidence](../../../docs/status.md#remove-a-watched-folder-without-changing-its-neighbors-album)
identifies the affected image and the completed application checks.

On December 7 a separate Windows x64 Combined trial also recorded Btrfs
checksum failures on direct reads of
`writer-handover-b9beb3c-4psqnett/test-base.qcow2` and its fresh writable
overlay. Before boot, a full buffered SHA-256 read and `qemu-img check`
had succeeded for all three backing files. QEMU then reported six disk read
errors and the guest restarted during the independent assessment. Retire
this backing chain from further tests. The original guest events and
kernel records are in
`artifacts/rust/prototype/1e88621/combined-native-windows/7660ed35/guest/storage-failure.json`.

The [large-folder worker trials](../prototype/README.md#upload-all-from-a-large-local-folder)
and [upload-new stop and restart](../prototype/README.md#upload-new-arrivals-in-a-large-local-folder)
also run on Server 2025 x64 Core. The [offline Core guest setup](core-worker/README.md)
starts from the original x64 installation media. For the December 4 comparison, a fresh
offline installation and its disposable NTFS overlays ran on tmpfs with
2 GiB of guest RAM and no network adapter. The test peer listened on
Windows loopback. Keep the desktop session tests on Desktop Experience.

For SQLite and the legacy C# store, use the [native storage readback](storage.md)
with the original compiler ZIP and a private Windows x64 .NET 10.0.12 runtime.
The shipping worker restart tests also use the original .NET SDK 10.0.401 win-x64 ZIP.

For the eleven desktop resource limits, run the [installed WPF and ordinary x64 editor comparison](performance.md) on the same standard-user console.

For an ordinary retained x64 GUI, use the matching native compiler archives
for [activation by second launch, keyboard and Explorer](activation.md) and
[device loss with the editor visible or hidden](../windows-cpu-paint/recovery/README.md#ordinary-retained-editor-on-the-local-windows-x64-console).

Run one local Windows guest at a time. The desktop connection trial uses
2 GiB by default. A trial that needs more RAM can request a fixed size of
up to 4 GiB (`-m 4096M` or `-m 4G`). This ceiling also covers disposable
overlays for the workspace, MSI, tray and proxy trials. The local starters
share the [host launch helper](guest_slot.py). It checks the RAM argument and reserves the same
slot for the lifetime of QEMU, including daemonized guests.
When adapting an old launcher, set its RAM limit and route its QEMU call
through the installed helper. On a new QA host, copy `guest_slot.py` to
the existing private VM directory before using the launcher.

```python
import runpy
from pathlib import Path

vm_dir = Path.home() / ".local/share/ifw-qa/server2025-x64"
run_guest = runpy.run_path(str(vm_dir / "guest_slot.py"))["run"]
run_guest(args, cwd=work, check=True)
```

Stage new DVDs, result disks and writable guest overlays on the local SSD.
On this test host `/tmp` is a RAM-backed filesystem. On November 28, 2026,
moving three closed overlays for the workspace, proxy and contrast trials
to the private VM directory released 3.38 GiB from that filesystem.
Each original path resolves to its SSD copy. SHA-256, the QEMU backing
image and virtual size matched for each disk.

For the standalone YAML loader, run the [native YAML guest driver](yaml.md).
It uses the original compiler ZIP for both Rust test harnesses and the
C# export, Rust comparison and C# readback.

## Compare two native x64 portable builds

The worker, editor and starter use the COFF linker shipped in the pinned
Windows Rust distribution. The release recipe sets the PE timestamp to zero,
omits the debug directory and maps the checkout, Cargo target directory and
the editor's reviewed registry to stable source names. Each compiler receipt
records the linker checksum and flags, native toolchain versions and the
observed PE header. The earlier portable archives retain their original
compiler settings.

Use the same commit of `rewrite/rust` for two runs of each compile workflow.
A branch push that selects both workflows can supply the first run. For
another pair, dispatch each workflow while the branch still points to that
commit. Each run uses a fresh GitHub-hosted Windows x64 compiler workspace.

```sh
gh workflow run rust-windows-x64-build.yaml --ref rewrite/rust
gh workflow run rust-windows-x64-gui-build.yaml --ref rewrite/rust
```

Once all four compiler artifacts are available, compare the two original
worker/starter pairs, the two editors and their complete portable packages.
Run the following command on the packaging host with the reviewed Windows
notice archive available. It downloads the exact artifacts, verifies their
GitHub digests, reads each PE and creates both ZIPs in a fresh directory.

```sh
python3 -B tools/rust-qa/prototype/compare_windows_builds.py --revision "$full_revision" \
  --desktop-runs "$desktop_run_1" "$desktop_run_2" \
  --worker-runs "$worker_run_1" "$worker_run_2" --output "$new_directory"
```

The report records all four run and artifact IDs and both package digests.
Exercise the resulting package on the local Windows guest for runtime evidence.

## Workspace and network

For new workspace tests use a private Linux x64 checkout prepared as for
the [Windows product](../../../.github/workflows/rust-candidate-windows.yaml).
Keep the reviewed workspace vendor tree, hyper-util archive, Rust toolchain
and verified `llvm.tar.xz` and `x86_64.tar.xz` together. Use Python 3.13
or later, a fresh absolute work path without spaces or commas, and an
absent private output ZIP outside it. Run from the repository root.

```bash
mkdir -m 700 "$work"
bash tools/rust-qa/prototype/offline/windows/gnullvm_build.sh \
  "$inputs" "$work" x64 "$PWD" workspace
zip -qj "$archive" "$work/workspace/"*
sha256sum "$archive"
```

Keep the archive private. Carry the digest separately to the local VM and
use the first guest command below with this ZIP. The Linux source review
checks the host graph and vendor files. The two Cargo streams identify
the test executables and optimized Windows snapshot reader separately.
The host builds without running the Windows code. Check the guest result
for `x86_64-pc-windows-gnullvm` and the selected revision.

For earlier MSVC inputs download the original ZIP without extracting or repacking it.
Take the digest from the artifact metadata for the same run and revision.
Check out that revision in the guest. The historical [build workflow](../../../.github/workflows/rust-windows-x64-build.yaml)
produced the following inputs. Run these commands inside the guest.

| Artifact prefix | Guest command |
| --- | --- |
| `rust-workspace-windows-x64-` | `python -B tools/rust-qa/windows-local/workspace.py run C:\QA\workspace.zip $digest C:\QA\results\workspace --disposable-windows-user` |
| `rust-realtime-build-x86_64-pc-windows-msvc-` | `python -B tools/rust-qa/realtime/guest.py --archive C:\QA\realtime.zip --archive-sha256 $digest --head $revision --source-root . --output C:\QA\results\realtime` |
| `rust-msi-session-endpoint-x86_64-pc-windows-msvc-` | Use the [installed MSI session fixture](../instance/cross-session/msi_sessions.py) in two active logons of the same synthetic standard user. |

The workspace runner enumerates test executables from Cargo's original
compiler messages, checks each digest and records each process exit and
output. The workspace archive also includes the ordinary release build of
`snapshot_rows.exe` and its own Cargo compiler messages. The local guest
verifies the executable and runs the [snapshot comparison](../storage/README.md#rw-03-product-snapshot-reader).
Keep `product-snapshot.json` and its log with the workspace result.
The workspace runner also selects the normal application's TLS test from the
same compiler stream. Its first TLS test uses the Windows verifier with an
untrusted signer on the private loopback peer. The authenticated connection test
also requires a disposable account where the user can confirm the temporary
public CA in the native Windows dialog when prompted. The observer verifies
removal afterwards. Keep both results, the peer observations and
`windows-trust.json` with the workspace archive.
[Native HTTP procedure](../config-validation/apply-connection/README.md).
The network fixture uses private loopback endpoints. A compiler
receipt and a guest result identify different events.

### Workspace, Realtime and Combined on the same Server 2025 guest

On November 28, 2026, the native x64 guest ran the following compiler
archives offline in console session 1 as its dedicated standard user.

| Original compiler input | Local result |
| --- | --- |
| [Workspace at `a2e54f5`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46103806236/artifacts/15246667821) | Nine harnesses, 35 tests passed, zero failed or ignored. |
| [Realtime at `a2e54f5`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46103806236/artifacts/15246019059) | 18 unit tests, 49 wire cases and 16 Windows system proxy cases passed. The fixture and its supervisor both confirmed restoration. |
| [Combined at `6c4a364`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46103222392/artifacts/15246850971) | The native smoke test and all five held-file upload retries passed after the original paths were replaced. |

For Realtime, restore the checkout with `core.autocrlf=true` and its
checked-in attributes to reproduce all 35 compiler source digests. Run
the command above with `--system-proxy` in the disposable account. Put the
offline OpenSSL CLI on `PATH` for the loopback peers' temporary certificates.
With embedded Python, add the checkout's `tools/rust-qa/realtime` directory
to a private copy of its `python*._pth` file so child interpreters can load
the fixture's sibling modules. The first run lacked OpenSSL on `PATH`.
The repeat used OpenSSL 3.5.9 and exited zero for all four driver steps.

The guest generated the Combined SPDX inventory from 250 compiled packages
in 281 compiler units. Independent host generation produced the same bytes
and validated 258 SPDX packages and 615 relationships against the pinned
schema. Its SHA-256 was
`2b2c737909bed78f8cb40195ac52a8e05fa7c56e103e83247ed7496d3df26591`.
The 47 original result files, the 667,721-byte ZIP, and the independent
replay are under
`artifacts/rust/local-windows-server-2025-x64/20261128/local-suite-a2e54f5/attempt-2/`.
The ZIP matched the guest's serial SHA-256
`eedd46bbedb9a333e3723008a7ed27fdfd2d0b37c46d635e2fbaf8b157531e05`.

## Ordinary GUI and native GUI test executables

The [x64 GUI compiler](../../../.github/workflows/rust-windows-x64-gui-build.yaml)
uses the reviewed GUI lockfile, reconstructed source trees and fonts. It
builds the ordinary GUI and all Cargo test executables for the library,
application and integration targets. Changes to the Rust product sources
trigger both prototype compilers, including changes confined to the worker.
The portable package verifies the desktop and worker revision. Download both original ZIPs for the
same revision and check their Actions digests. The
`rust-gui-tests-windows-x64-` archive is the input to this guest command.

```powershell
python -B tools/rust-qa/windows-local/workspace.py run C:\QA\gui-tests.zip $digest C:\QA\results\gui --suite gui
```

The guest compares its checked-out revision and GUI lockfile with the
compiler receipt, checks all executable digests and runs each harness
sequentially. For an interactive assessment, the separate
`rust-gui-windows-x64-` archive contains the ordinary executable,
native dependency graph and build receipt. Its `testHarnessReceiptSha256`
identifies the companion test kit. For the ordinary x64 editor with the
WARP painter, the desktop archive also includes `cpu-graph.json` and
`cpu-source.zip`. The former describes the packages and features selected
for this build. The latter contains the patched renderer, its original
archives and notices, and the editor inputs. The `painter` entry in
`build.json` identifies both files and the manifest and lock used by Cargo.
[Local WARP and editor comparison](cpu-painter.md).

### Visible Quit when the Windows tray is unavailable

On the standard account's unlocked Server 2025 console, use the ordinary
`rust-gui-windows-x64-<revision>` desktop ZIP and the inventory worker in the
`rust-tray-windows-x64-<revision>` ZIP. Supply their shared compiler commit and
both original Actions SHA-256 digests. The observer authenticates the ordinary
editor's compiler, painter sources, lock, graph and PE, and verifies the
worker against the inventory in the second archive.

```powershell
python -B tools/rust-qa/windows-local/window_quit_guest.py --archive D:\tray.zip `
  --archive-sha256 $trayDigest --desktop D:\desktop.zip --desktop-sha256 $desktopDigest --head $revision
```

The supervisor temporarily selects a private input desktop without Explorer.
After native tray registration fails, the observer finds the visible
German **Beenden** button on the original GUI window and invokes it through
Windows UI Automation. It records both inventory passes, the GUI and worker
exits, job closure and return to the original desktop. Keep the original
`artifacts/rust/gui-native/x86_64-pc-windows-msvc/windows-quit-private/`
directory with the guest and compiler archives.

The historical `245a921` trial used the ordinary image then packaged under
`canonical/` in the tray ZIP. Use its original checkout, single ZIP and
original `--archive`, `--archive-sha256` and `--head` arguments for that run.

On November 28, 2026, the offline 3072 MiB guest ran the ordinary GUI at
`245a921` on two fresh input desktops in standard-user console session 1.
The initial native tray add failed on each desktop and the editor opened.
Windows UI Automation invoked the enabled, on-screen **Beenden** button
after the worker had scanned the same synthetic file twice. The second
observation identified a 70 × 22 button on HWND 328098, owned by GUI
PID 4336. Worker PID 5152 exited successfully. The GUI returned exit
code 0, logged `DRAINED passes=11` and left no inventory process. The
supervisor closed its job and restored the original unlocked Default desktop.
The [paired compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46127111221/artifacts/15256855970)
had SHA-256 `8f5355ecae8a0b913ccf0d15a6fd9833910b29e9f031b6630dfe1445420347f3`.

The first observer rejected the successful shutdown because it expected
tray cleanup before worker exit. Its original log shows worker exit first
and both operations before the final drain. The corrected observer at
`07c0d70` verified this log and passed the second native trial with the
same GUI and worker binaries. The first and second guest ZIPs have SHA-256
`3962c30c2ca77ade66bfba1f7c0c108e48d942a991dd5a876bb2cb056a043f09` and
`789291feb07f3e24781f30562ed3e22f234bc2ba303e88cfb8f4f76fbd7016e6`.
Both originals and the host replay are under
`artifacts/rust/local-windows-server-2025-x64/20261128/window-quit-245a921/`.

In the same guest the five native harnesses passed all 30 cases, including
12 Windows tray tests. The host verified the individual test logs, the
companion build receipt and both original Actions digests. The guest then
shut down and released its private SSD overlays.
[Native GUI test kit](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46127111182/artifacts/15256302590)
· [Companion GUI receipt](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46127111182/artifacts/15256029030).

### GUI tests on Server 2025 at 1660aeb

The offline 4 GiB VM ran all five original x64 test executables from
[`1660aeb` compiler run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46099044960).
The foreground-request tests passed 2 cases, the GUI library 3, the
Windows tray 8, launcher delivery 4 and the GUI application 3. All
twenty cases passed, with zero ignored or filtered. Each original test
log matched the guest report. Real Explorer interactions have separate
[desktop observations](../../../docs/rust/rw02-windows-services.md).

| Original archive | SHA-256 |
| --- | --- |
| [Five test executables and compiler stream](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46099044960/artifacts/15244223677) | `22dbf4faaada4456a20d18752bae854545745363007478ae650949e6e4190d04` |
| [Ordinary GUI and compiler receipt](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46099044960/artifacts/15244358084) | `f6d7f5e21b9b723f5582ebb5a131356dbeeacb5bb463401da467c448e865021d` |
| Guest output in `artifacts/rust/local-windows-server-2025-x64/20261128/gui-1660aeb/original-guest-results.zip` | `c14401996f4afb3af1c7b13120e18e46089e194a57229ce818b77f31b69b49d0` |

### GUI worker Quit during restart at 02d4460

On the 4 GiB Server 2025 VM, the five native test executables at
`02d4460` passed 27 of 28 cases. The ordinary worker restart and recovery
after an unsuccessful child exit passed. The Quit-during-restart test
received Winsock error 10035 within 0.05 seconds. Its listener was in
nonblocking mode. The early return left the test image in use during
cleanup. All 11 tray delivery cases passed separately.

The corrected observer explicitly restores blocking mode on the accepted
test socket before its bounded reads. Dropping the tray owner also waits
for its thread while other senders are still alive.
The original [compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46112078964/artifacts/15249986728)
has SHA-256 `24b045b356a44d39390ef27c8579dfeabf3c81fe6154af3741355fce6b1e63da`.
The original guest ZIP under
`artifacts/rust/local-windows-server-2025-x64/20261128/gui-02d4460/`
has SHA-256 `e56cf7779fd1222c841b18c7d3d5c606dd1be680f05b0849fac6b24ec9ee23cf`.

On the local Server 2025 x64 guest at `cdb69d4`, all 29 tests in five
native executables passed. The previously failing case completed its
worker drain. The new test also observed the owner thread exiting while
a command sender survived. QEMU reported 4 GiB of base memory. The host
reader verified each original test log and the serial transfer. The
first successful execution exposed an empty-output handling issue in the
host export script. The complete archived repeat also exited zero.
[Original compiler artifact](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46113325781/artifacts/15250224209).

The compiler archive has SHA-256
`0735d389e814ebf1fed674a24cd0a97ad06b5a0bacfa723d65eab8efab132fd5`.
The original guest ZIP in
`artifacts/rust/local-windows-server-2025-x64/20261128/gui-cdb69d4/`
has SHA-256 `190ccc11c3de3dacd4cf94aab9d202a1837645beeac2d021d2e348960b15c6f8`.

### GUI tests and focused filename edits at 03b0b8e

The local Server 2025 x64 guest ran both original compiler outputs from
`03b0b8ea10a27434fbe8ea1376b277ed2c9258d5`. The host checked the original
ZIP sizes, Actions digests, binary and compiler receipts, dependency graph
and Git source digests. The ordinary GUI receipt identified its companion
test kit. [Original compiler run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46117148186).

| Original input | SHA-256 |
| --- | --- |
| [Five Cargo test executables](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46117148186/artifacts/15252353325) | `8a495982b451398905377621504f955e93e617ad985e6f6ceeccceeaa9eddcd8` |
| [Ordinary GUI archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46117148186/artifacts/15252213846) | `25f34748b164edaf09cabe13021b6bce80e0ac9487c34d1a99e5de692956549c` |

The standard user ran 29 passing cases in the offline 3072 MiB guest.
The Windows tray contributed 11, the foreground-request controller 2,
the GUI library 5, launcher delivery 4 and the application 7. The host
checked all five original logs. The two foreground-request cases exercise
the controller's decision to request focus. The separate
[editor observation](../windows-text/run.py) started the ordinary
`native-gui-assessment.exe` and measured its actual foreground window.
The initial observer launch stopped during Python import. A repeat on the
same desktop supplied the observer directory to the embedded interpreter.

UI Automation confirmed keyboard focus in the ordinary German filename
editor of PID 952, HWND `0x70212`, on the unlocked Default console
desktop in session 1. The physical field contained eight distinct glyph
masks. Native cursor movement, selection and deletion passed for `界` in
`あ界⬟.jpg`, `ث` in `L-بتث-R.jpg` and `ت` in `L-ب12ت-R.jpg`. Both
UI Automation text interfaces returned the expected filename after each
deletion. The host independently checked the PNG and its raw pixels,
the three edit records and the original window and executable identities.
These measurements cover the visible window before shutdown. Selection
restoration across a close and reopen remains unmeasured in this trial.

The evidence is under
`artifacts/rust/local-windows-server-2025-x64/20261128/gui-03b0b8e/`.
The Cargo results in `original-guest-results.zip` have SHA-256
`a14699d32cf9813d01f59e85d6878e9c77186ce0c31b709d129255a56443c95d`.
The separate editor results in `ifw-text2/original.zip` have SHA-256
`f776bcdd0e9cbe9792264a79d8bffb819c6bb09ce7cd6a3a476f7a7479e930f5`.
QMP reported 3,221,225,472 bytes of base memory and zero hot-plugged
bytes. Windows shut down through ACPI, the QEMU process exited and the
host released the temporary SSD layers.

### Native GUI tests at 446fc1f

The local Windows Server 2025 x64 guest ran all 30 tests from
`446fc1f7cd0b2ac7f0cfb3d7df79b4ecfb4770c1` in the standard account's
console session 1. All five test executables exited zero. The host
independently read their logs and checked the 29 cases observed at
`03b0b8e` plus the added case for a rejected tray icon version. That
case verifies that the background launcher asks to show the window
and that an outstanding icon remains tracked when removal fails.
The 30 cases comprise 12 Windows tray tests, two foreground-request tests,
five GUI library tests, four launcher-delivery tests and seven application
tests. All ran without filtering or skips.

The original test kit and ordinary GUI archives matched their Actions
digests. The host verified five x64 test executables and the ordinary GUI
image, the Cargo compiler stream, the dependency graph, and 32 test and
30 ordinary-build source entries against Git. The ordinary GUI receipt
identified the test kit receipt by SHA-256.

| Original compiler archive | SHA-256 |
| --- | --- |
| [GUI test kit](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46138706497/artifacts/15261705063) | `b67740951337c769dd45df341ce92de622a3397740a6de7cc8850feecc045dac` |
| [Ordinary GUI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46138706497/artifacts/15260833003) | `453cb7710500a034a717437d3084f558ab6eac1ccaf40c87ec9501cd06244e64` |

The guest returned its eight original result files over the serial port.
The 3,659-byte `original-guest-results.zip` matched the guest's SHA-256
`bf07bb41e595221e24e83a2252ef3719eafbd292bddf724f605270c76c36ae2c`.
It is under `artifacts/rust/local-windows-server-2025-x64/20261128/gui-446fc1f/`
alongside the original compiler archives, per-executable replay and
shutdown record. QEMU reported 3,072 MiB of base RAM, zero hot-plugged
memory and the guest ran without a network adapter. Windows shut down
through ACPI. The host verified the original backing-image metadata and
released the temporary SSD layers.

### Native GUI tests at f0f1b61

The offline Server 2025 x64 VM repeated all 30 GUI tests from
`f0f1b619dfb1b15807daf5e8cbf9287a56c22f5f` in the standard account's
console session. The five native executables passed 12 tray, two foreground,
five GUI library, four launcher delivery and seven application tests.
QMP reported 3072 MiB, zero hot-plugged memory and no PCI network controller.
After ACPI shutdown the host checked the backing-file metadata and released
the shared slot and the disposable SSD layers.

| Original input | Actions SHA-256 |
| --- | --- |
| [GUI test kit](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46146598006/artifacts/15263782606) | `35517414ac2fc92c941def4cafc3be940625ed6f195256739ca1e0cae36e83c1` |
| [GUI and compiler receipt](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46146598006/artifacts/15263782614) | `4b790e2c540d77f387d30c8090541e6a797dfe6b22f92e0d4cf870ed7234edbe` |

The host verified all eight guest output files. Their original archive in
`artifacts/rust/local-windows-server-2025-x64/20261128/gui-f0f1b61/original-guest-results.zip`
has SHA-256 `c4a6162c28268fb89706d3de47459f3122ecfe14c37e21c9a538d85769fa2b02`.

## Combined native profile

The [x64 profile compiler](../../../.github/workflows/rust-windows-x64-combined-build.yaml)
reconstructs the locked sources, links the executable, captures the compiler
units, and records the Clippy diagnostics and native imports. It saves these
with `compiler.json` in `rust-combined-windows-x64-<revision>`. Check out
that revision in the local guest and supply the original Actions ZIP and
its SHA-256. Choose a new output directory.

```powershell
python -B tools/rust-qa/windows-local/combined.py C:\QA\combined.zip $digest C:\QA\results\combined
```

The guest checks the original compiler inputs and executable, then exercises
the SQLite, YAML, GUI mesh, Shell and WebSocket paths and all five legacy
upload cases. The guest report binds these observations to the original
compiler archive. The same report directory is an input to
[`sbom.py`](../combined-profile/sbom.py) for the Windows x64 target.

### Ordinary editor and transport/storage from one Windows x64 build

The ordinary compiler builds `native-gui-assessment.exe` and `ifw-combined-assessment.exe` from one lockfile. Save the Actions metadata and original dual-build and tray ZIPs from the same full revision of `rewrite/rust`. Use their recorded SHA-256 digests. The guest checkout must contain that Git revision and the observers below. Run these commands as `IFW-QA25\ifw-test` on the unlocked disposable console, with a fresh output directory for each command. [Compiler source selection](../combined-profile/ordinary/windows/source-index.json)

```powershell
python -IB tools/rust-qa/windows-local/ordinary_combined_guest.py --archive D:\dual.zip --archive-sha256 $dualDigest --head $revision --output C:\QA\dual-smoke
python -IB tools/rust-qa/windows-local/cpu_painter_guest.py --combined --desktop D:\dual.zip --desktop-sha256 $dualDigest --tray D:\tray.zip --tray-sha256 $trayDigest --head $revision --output C:\QA\dual-editor
```

The first command runs the combined executable against a temporary profile and the five shipping upload vectors. Keep `result.json`, `smoke.json`, `legacy-upload.json` and the five `upload-*.log` files. To verify inputs offline on either OS, append `--stage` to the first command and select a new output directory. This checks the original ZIP against its Actions digest, reads the pinned selection from the compiler's Git commit, verifies the archived sources and native toolchain identity, reproduces the Cargo units and compares the import tables of both x64 PEs with their original dumpbin reports.

The second command uses the dual-build editor for the CPU painter and the tray archive for its wgpu control and common inventory worker. It checks real filename edits on both private desktops, WARP/GDI transfers on the ordinary editor, worker shutdown and restoration of the console. Keep the complete output with both original archives. Add `--replay` to the second command to read the captured images and logs again from the same observer checkout. [Editor and pixel checks](cpu-painter.md)

### Ordinary editor, combined programs and short log paths at 7660ed35

On December 7 a fresh German Windows Server 2025 x64 Desktop Experience
installation ran the two independently compiled assessment executables
and the ordinary editor from `7660ed35ffcf7e09bc66690bdd41801d0eea7a39`.
The guest used 3072 MiB, an anonymous encrypted disk and the non-elevated
local console account `IFW-QA25\ifw-test`. Each assessment passed its
SQLite, YAML, shell, tessellation and WebSocket checks and all five native
NTFS upload cases. Two independent runs generated the same baseline SPDX
document with 258 packages and 615 relationships.

The ordinary editor and the same-revision wgpu control each opened a
640 × 400 window on the Microsoft Basic Render Driver. Editing the filename
changed 177 pixels in each observed field. Undo restored the exact original
field image in both windows. The ordinary editor recorded 170 mesh-bearing
GDI transfers. Both inventory workers exited and both private desktops
returned to the original Windows desktop.

In the same account, the original workspace worker test executable ran
both `activity::tests::file_view_` cases with one test thread. Windows
supplied the real NTFS short name
`C:\Users\ifw-test\NATIVE~1\WINDOW~1` for the process-local temporary
directory. Open handles for both names reported the same volume serial
and the same 128-bit file ID. Both tests passed.

The 54,374-byte guest archive (56 members) has SHA-256
`72b7400437d30fc60f1caa8008dea84ba9a939bd5ace6d196cba34cfcb60ef58`.
The raw archive, independent replays, process results and cropped images
are in `artifacts/rust/prototype/1e88621/combined-native-windows/7660ed35/guest-fresh/`.
`shutdown-control.json` records the standard user's refused shutdown
request (exit 5), the host ACPI request and Windows' acknowledged shutdown.
The anonymous disk, its key and the private workspace were removed.
The earlier storage failure in the reused guest is recorded separately
in the [December 7 backing note](#windows-x64-tests-on-the-local-vm).

### Ordinary editor and both combined programs at 9bada23

On the offline 2048 MiB Windows Server 2025 x64 guest, the standard account
tested the dual build and the independent combined build at `9bada23`.
Both passed the SQLite, YAML, Shell, mesh and WebSocket checks. In all five
shipping upload cases, Windows renamed the original after the first body
was read. Both programs retried from byte zero and sent the original bytes.

The ordinary editor changed 209 pixels in the edited filename field and
performed 139 full GDI transfers. The wgpu control changed 177 pixels.
Both observers verified the inventory worker's exit and returned to the
Default desktop. Windows shut down through ACPI and the backing disks kept
their original metadata. The 52-file guest archive has SHA-256
`0ba54d4e5b296cc170221b753fa069a7b2995f007af4129422e5425c4aa32efa`.
The image replay and transfer comparison are in
`artifacts/rust/local-windows-server-2025-x64/20261203/ordinary-dual-9bada23-02/verified.json`
with SHA-256 `f3fdb51cf05b26cd4edf7a94f91c91c85d8803f308719eb796f71a039a3b5815`.

During an earlier attempt Windows restarted in the wgpu control's first
field capture. Guest System event 1001 recorded bug check `0x1E` with
first parameter `0xC0000006`. The virtual disk reported I/O status `ok`
after restart. The successful run used a fresh overlay, saved both smoke
receipts before the editor test and exercised the ordinary editor first.

The `independent-full` directory contains the independent program's native
receipt and all 23 authenticated outputs. The SPDX generator at this
revision rejected a witnessed `ifw-http` manifest outside the 250 compiled
packages. The source and native output checks preceding SPDX assembly passed.

### Editor, uploads and Explorer menu at 3c89efc

The standard user on the offline 3072 MiB Server 2025 x64 guest ran the
editor, storage and transport checks from the original x64 compiler outputs
at `3c89efc3fc5d4d84b5fe41b3e761b88472ef6b07`. SQLite and the WebSocket
ping passed. After the original path was replaced, all five upload retries
read from offset zero on the held file. The ordinary CPU editor and the
wgpu control each changed 177 pixels in the filename field. The CPU editor
performed 139 full GDI transfers and zero partial transfers. Both private
desktops returned to Default.
[Dual build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46319793080/artifacts/15334071532) ·
[Tray build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46319793166/artifacts/15333454692).

On the same guest Explorer delivered Open, Restart and Quit. Restart
stopped worker 5856 and started worker 4088. Quit stopped that worker.
All three observers exited successfully. The 49-member original guest ZIP
has SHA-256 `c32ead21e2fc310a60e034af06fdc3b12677d98b7c578c792b240780e500f5cf`.
The host replay in `artifacts/rust/local-windows-server-2025-x64/20261129/ordinary-dual-3c89efc/verified.json`
has SHA-256 `4368d6fad39d2a97ea0513a0b4c6d3c3395ea6fb994ec3b4b55b3fec164c7866`.
After shutdown the host verified slot release, overlay removal and
preservation of the base disk metadata.

### Ordinary dual build on Server 2025 at ecd4ed4

The standard user ran both commands in console session 1 on the offline 3072 MiB guest at `ecd4ed442b4f558a834e9f450b74a0289c463339`. The guest verified the original compiler ZIPs against their Actions digests. A separate host replay reproduced the dual build's 255 packages and 287 Cargo units, both PE identities and their imports. The combined executable's SHA-256 was `3b873c9d102e62a0bea2f3890eddb440a841b35534bf130473e9b3919a1c9cad`. The ordinary editor's SHA-256 was `3a6322c6c1055ccce70a85298139cf326d8d3503e33d50ef56ed16c93fc6b2e8`. [Dual compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46184824224/artifacts/15279014541) · [Tray compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46184824182/artifacts/15279274391)

The smoke test passed the SQLite identity and extension-loading check, YAML timestamp round trip, mesh and native eframe checks, Windows Shell binding and WebSocket ping. For all five shipping upload vectors, Windows allowed renaming the held file and replacing its original path. Each retry started at offset zero and returned the original contents and device asset ID.

The ordinary editor and the wgpu control each changed 209 pixels in the observed filename field. Both selected the Microsoft Basic Render Driver. The ordinary editor completed 151 full, mesh-bearing GDI transfers, including 91 and 42 during the two input intervals, with zero partial transfers. The wgpu control emitted zero CPU/GDI frame records. In each trial the visible Quit button stopped the original GUI and inventory worker and the supervisor restored the Default desktop. [Native WARP and pixel observer](cpu-painter.md)

The original guest ZIP has SHA-256 `ded272e270dbd69ff9da0ef1081cee11bdbf3f41b4c45a6515066f635be9795e` (37,575 bytes, 41 members). The input media, original byte stream, replay, ACPI shutdown and slot records are under `artifacts/rust/local-windows-server-2025-x64/20261128/ordinary-dual-ecd4ed4/`. After shutdown the host verified release of the exclusive slot, removal of the temporary overlays and preservation of the original disk identities, sizes and modification times.

### Windows x64 on the common four-target revision 0bd198c

On `0bd198cfb81c4369b71f6641672f2d49f503479a`, the Server 2025 x64 guest ran the ordinary editor and combined storage/transport executable from the same revision used by the other three native builds. The offline check reproduced 255 packages and 287 Cargo units. The editor PE had SHA-256 `788c209071a6434e06b7af5380330f203720f457cbd2cea40346637f60ec8983` and its companion `ddf654c5e9fc07b309208de5d57cd11a7429c6a09962af7c7ebd8ec234c1008f`. The two PEs and native imports matched the compiler receipts. [Dual build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46186484076/artifacts/15280995280) · [Baseline inventory](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46186484076/artifacts/15280047827) · [Same-revision worker and wgpu control](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46186484035/artifacts/15280072037)

Both guest commands exited zero in standard-user console session 1. The combined smoke passed, and after a rename and replacement all five shipping upload retries returned the original contents from offset zero. Each editor changed 209 filename-field pixels. The ordinary editor completed 152 mesh-bearing GDI transfers, including 95 and 43 during its two observed inputs, with zero partial transfers. The wgpu control emitted zero CPU/GDI records. Both workers exited and both private desktops returned to Default.

The 37,544-byte original guest ZIP (41 members) has SHA-256 `29cd4006b39b8dec51618602d8308e7ee69422e1f9e3f0929fe9ece169f77174`. The input receipts, original logs, PNGs, independent replay and shutdown evidence are in `artifacts/rust/local-windows-server-2025-x64/20261128/ordinary-dual-0bd198c/`. The single offline VM used 3072 MiB. ACPI shutdown released its slot and temporary disks, and the original drive identities, sizes and modification times matched the preflight.

### Combined profile on Server 2025 at 36190f1

The standard user on the offline 4 GiB Windows Server 2025 VM ran
`36190f153aa8aee50ec1d9b471cd3b44df5f0522` in console session 1.
The compiler ZIP matched its published SHA-256
`a7a5b052b65fbbc0d87e38d59adf2594047907ad304edcfe5dc9c299a6c746ac`.
The guest restored the same Git revision from the read-only input DVD and
verified the 82 source witnesses, lockfile and native executable. The executable
SHA-256 was `dec5ce6416b1513077738a2b69f3973c70d5b1eb70ce85b903788034fe4eb253`.
[Original x64 compiler artifact](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46101078394/artifacts/15245916256).

The smoke test read back the pinned SQLite source with extension loading
omitted, the YAML timestamp including its seventh fractional digit, one
tessellated GUI primitive and the WebSocket ping payload. It also resolved
the native eframe entry point and checked the Windows Shell notification
icon layout. In all five shipping upload cases, Windows permitted a rename
and a replacement at the original path. Each retry started at byte zero and
returned the original held file's identity and body digest.

The guest generated an SPDX 2.3 inventory covering 250 compiled Cargo
packages in 281 compiler units. Its 258 SPDX packages and 615 relationships
passed the pinned SPDX schema and target-specific checks on the host. A
second generation from the restored source and original guest files
produced identical bytes, SHA-256
`13319a30cd53aee23cc4b6fb5c6e11518587fa6ed7912eb1445f14c834cec777`.
The guest exited zero and shut down normally. Its 653,680-byte original
result ZIP matched the serial SHA-256
`75d63e781abe2b2d080c4de415f75048d8afa3e2cce26a046e3a1081da0f4888`.
All 28 member CRCs and all 23 output digests passed readback. The original
compiler ZIP, guest archive, native logs, SPDX documents and readback
receipt are retained in
`artifacts/rust/local-windows-server-2025-x64/20261128/combined-36190f1/`.

## Shipping .NET solution and installer checks

In a fresh guest checkout, select the x64 SDK from `global.json`, Git for
Windows with `bin/bash.exe`, Python and PowerShell 7.3 or later. Stage the locked Avalonia
source and upstream inputs in `artifacts/reduced-avalonia/inputs`.
Pass the guest path of the offline public NuGet feed. The launcher keeps the
private Avalonia packages mapped to the feed it builds from the pinned sources.

```powershell
./tools/rust-qa/windows-local/dotnet.ps1 -OfflineNugetFeed D:\public-packages
```

The launcher runs the PowerShell and installer regression tests, builds the
solution, verifies package provenance and writes the .NET test logs under
`artifacts/rust/local-dotnet/<revision>/`. Select `-BuildInstallers` with the
WiX and runtime pack inputs staged when candidate packages are needed. To
exercise the installed upgrade on a clean, elevated guest desktop, supply
the published 3.0.3 MSI. The test checks its pinned hash before installation.

```powershell
./packaging/windows/Test-InstalledUpgrade.ps1 -LocalQaVm `
    -BaselinePackage D:\immich-folder-watch-3.0.3-win-x64.msi `
    -CandidateMsi artifacts/windows/msi/immich-folder-watch-3.0.4-win-x64.msi `
    -CandidatePublishDirectory artifacts/windows/msi/publish/win-x64 `
    -EvidenceDirectory artifacts/windows/upgrade-evidence
```

### Local shipping reference at `343ebd3`

On 2026-11-28, the standard user in the offline 4 GiB Windows Server 2025
x64 guest ran the solution at `343ebd315d92699d00443d52fb09bc18b214b27b`.
The fixture checked SHA-512 for 127 input files, including 120 public NuGet
packages and the four upstream Avalonia inputs. The guest used .NET SDK
10.0.401, PowerShell 7.7.0, Python 3.13.17 and Git for Windows 2.56.1.
Its private embedded Python path file included the checkout's `tools`
directory for sibling module imports. A short physical checkout at
`C:\Users\ifw-test\i\r` kept the longest extracted framework path below
the guest's 260-character limit. Python resolves substituted drive letters
to their physical locations during that extraction.

All 39 workflow and installer regression cases passed. The guest rebuilt
both private Avalonia packages, restored and built the Release solution,
verified the assemblies' provenance and produced three original TRX files.

| Test assembly | Passed | Skipped | Failed |
| --- | ---: | ---: | ---: |
| ImmichFolderWatch.Tests | 36 | 0 | 0 |
| ImmichFolderWatch.Tests.Core | 564 | 9 | 0 |
| ImmichFolderWatch.Tests.Linux | 46 | 19 | 0 |
| **Total** | **646** | **28** | **0** |

The skipped rows identify 27 Linux D-Bus cases and one Unix file-mode case.
The separate installed MSI upgrade has its own guest procedure above.
The original transcript, standard output and errors, three TRX files, guest
receipt and independent per-row readback are under
`artifacts/rust/local-windows-server-2025-x64/20261127/dotnet-343ebd3/attempt-3/`.
The guest returned exit code zero. Its archived results have SHA-256
`23e3b24f55a92aad19fd21b750e41aa4311e9af9451475502557cd5393650752`.

## Other native suites

| Scope | Local execution and evidence |
| --- | --- |
| RDP and mixed DPI | From the Linux host, run the VM's provisioned `tests.py`. Its two RDP monitors use 96 and 192 DPI. Retain both observations from the actual guest. [Display procedure](../../../docs/rust/rw02-windows-display.md#local-windows-server-2025-x64-display-trial) |
| Console appearance, notifications, Shell, tray and text | Use the original guest desktop and standard user. Retain the HWND, observed pixels, callback or visible text required by each test. [Contrast](../../../docs/rust/rw02-appearance.md) · [Toast sender and observer](../windows-services/toast-history.md#original-sender-on-a-disposable-windows-x64-vm) · [Tray](../../../docs/rust/rw02-windows-services.md) · [Text](../../../docs/rust/rw02-windows-text.md) |
| File guard and installed launch order | Use the console and RDP under the same standard account for the guard. Use separate overlays for the two installed start orders. [Cross-session instructions](../../../docs/rust/rw02-cross-session.md) · [Installed WPF primary](../windows-msi-interop/reverse/README.md) |
| Graphics, accessibility and same-host resource budgets | Run the WPF reference and native GUI on the same guest, collecting the window, file-worker and frame evidence. [Measurement procedure](../../../docs/rust/rw02-windows-window.md) · [Transition comparison](../windows-warm-window/dwm-transitions.md) |
| Native feasibility, storage and reference compatibility | Use synthetic legacy fixtures, an owned guest volume for VHD/FAT recovery and the original offline backups. [Native commands](../../../docs/development.md#rust-feasibility-workspace) · [Local VHD command](../storage-faults/README.md#local-windows-x64-vhd-trials) · [Reference corpus](../../../docs/development.md#rust-rewrite-reference-corpus) |
| .NET, installed worker, MSI and upgrade | Use an isolated overlay for each install and the original hash-pinned package. Retain the installed payload, backup/rollback observations and uninstall logs. [Windows build and upgrade](../../../packaging/windows/README.md#upgrade-process-safety) · [Installed worker backup](../../../docs/development.md#installed-windows-worker-backup) |

Some older entry points require a GitHub-hosted machine. Their x64
acceptance checks stay open until a guest-capable entry point produces the
required evidence. Preserve the original fixture preconditions and identify
the host truthfully. Previously captured hosted runs remain historical evidence.

## Workspace execution on Server 2025 at 30e2a9c

The dedicated standard account ran all nine original Windows x64 test
executables from [artifact 15230663783](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46066266349/artifacts/15230663783)
in an offline copy of the Windows Server 2025 VM. The artifact SHA-256 was
`2a778d9090ea4829975bd3ea473f36bbb91acb0df073dd097f7456e67422ae45`.
All processes exited with zero. The six harnesses containing tests passed
35 cases, with zero failed, ignored or filtered. This covered 11 handle
integration cases, 11 legacy cases, five safe filesystem cases, three
Immich cases, three platform logging cases and two desktop lifecycle
cases. The two examples and the legacy probe executable contained zero
tests. The Windows short-name requirement was enabled for the run.

The original Cargo compiler JSON stream, binary hashes, artifact metadata,
guest execution receipt, nine test logs and independently counted results
are retained under
`artifacts/rust/local-windows-server-2025-x64/20261127/workspace-30e2a9c/`.
The measured guest had Python 3.13.17, Git 2.56.1 and VC++ x64 runtime
14.52.37029.0. Its pre-test inventory found no installed Rust or .NET SDK,
Visual Studio C++ tools or Windows SDK.
