# RW-02 Windows display scaling and RDP

The existing native evidence at `8a8adaa400abc7303335c624ea68abed197158da` covers one 1024 × 768 monitor at 96 DPI on each Windows architecture. Both Rust processes selected DX12 and the Microsoft Basic Render Driver. The observed client area was 640 × 400 physical pixels on both hosts. Their process and active console sessions were both 2. The earlier observer did not query the WTS transport or move either HWND between displays. The x64 accessibility trial passed and the ARM64 trial stopped during foreground activation. [Native run 44941845642](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44941845642) · [Prior desktop observations](rw02-windows-desktop.md)

| Native archive | SHA-256 of `windows-input/input.json` | SHA-256 of `windows-desktop/original/observation.json` |
| --- | --- | --- |
| Windows x64 | `45bf0b4692000ee767a86e48ab9af9c49acc32d22e596836eb1c0396ba75a3f4` | `515a84bba5cb6e2d846ab8cefab15412da080edc09f4162e90edd5ecc7dd2b5d` |
| Windows ARM64 | `438eec56d536f6f6feeacc18d904532757b20b3888dfe46652e2259deec18f5c` | `98baf7647253448f20d9707efcf1a99a3d785c7f28955721c0d7af8ddb569579` |

## Hosted console results

Two subsequent source revisions measured the WTS protocol and active display
paths. All four observations found one addressable 1024 × 768 monitor at 96 DPI,
one active CCD path and WTS console protocol 0 in session 2. Each subject
used DX12 on the Microsoft Basic Render Driver and drained normally.
The real x64 filename retained focus and showed changed pixels. The ARM64
field was readable, but could not acquire foreground focus on the original
console. For both architectures the mixed-DPI and RDP rendering results are
unmeasured. [Run at 45dc03b](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44950398558) · [Run at d403fee](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44953046306)

| Revision | Windows | Source frame changed pixels / columns / rows | Display result SHA-256 |
| --- | --- | --- | --- |
| `45dc03b` | x64 | 681 / 86 / 18 | `25059ccb2cf2cb08ccf072f5321dd3e4f0a83172a83eb4fb2de6741aeb9e1cd6` |
| `45dc03b` | ARM64 | Focus unavailable | `d67433cbde6707ca71fa37c4c1b0ab148df3e179c6affb1a9bd0ac7169a88f73` |
| `d403fee` | x64 | 645 / 84 / 18 | `4aafa8175d8e2bb0f8741c1bd034eeb9bd140ee2bf4cc630de09694ca6bb4d43` |
| `d403fee` | ARM64 | Focus unavailable | `27fe8068d687abb9504b4b537ade3a4db6e33a74df47be1d117606d23dce163b` |

The archived SHA-256 manifests covered the native reports, logs and retained
field images. Replaying the two original x64 PNG pairs reproduced all six
pixel counts. All fourteen observer input hashes per report matched the
revision, including Windows checkout line endings on three shared scripts.
[Four-target archive identifiers](rw02-native-gui.md#native-follow-up-at-d403fee).

GitHub documents the two standard VM labels and their CPU, memory and disk
specifications. The observed jobs supplied a console already in use by the
test, with one active output. Windows can reconfigure existing display paths.
The indirect display model for an additional virtual monitor needs a display
driver to announce its arrival. A second configured display and an active RDP
session therefore remain external prerequisites for the observations below.
The older receipts did not inventory inactive targets. [GitHub-hosted runner specifications](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) · [Windows display configuration](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setdisplayconfig) · [Indirect display monitor arrival](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/iddcx-objects)

## Native observation

At `a66e045` Windows Server x64 and Windows 11 ARM64 each enumerated one
1024 × 768 monitor with a 1024 × 720 work area and 96 DPI. The all-path
DisplayConfig query returned one available, active target on each VM.
Both used the DX12 Microsoft Basic Render Driver and WTS console session 2
(protocol 0). Neither host exposed a second addressable target or an RDP
session. The mixed-DPI and RDP frame results are unmeasured on both hosts.

| Windows host | Filename field on the source display | Display result SHA-256 |
| --- | --- | --- |
| x64 | The edit changed 681 pixels across 86 columns and 18 rows. The observer restored the text. | `233acf7cb17f6e7cf05e52d939291f69a39c8541f29d43a3a5b41df55fd1658f` |
| ARM64 | UI Automation read the field and its 280 × 22 pixel bounds. It could not focus the field for the edit, so this run captured no field frames. | `a47e08ccf16b1e44f76b0a1a1722ef587c13dec6fc096bc1f5044f398e1a1aca` |

[Native archives](rw02-native-gui.md#native-follow-up-at-a66e045).

Run after the canonical Rust GUI build on the matching Windows target. Output goes to the new `artifacts/rust/gui-native/<target>/windows-display/` directory. The fixture verifies the PE architecture, Git revision, binary digest, compiler sources, audited dependency graph and fonts. It pins the verified image, starts it in its own kill-on-close job, and limits the application profile to fresh temporary directories. [Display runner](../../tools/rust-qa/windows-display/run.py) · [Build verification](../../tools/rust-qa/windows-text/run.py)

```bash
python3 tools/rust-qa/build-gui-probe.py "$NATIVE_TARGET"
python3 tools/rust-qa/windows-display/run.py "$NATIVE_TARGET"
```

### Both retained Windows display inventories at 6084b23

Both hosts supplied one 1024 × 768 monitor with a 1024 × 720 work area at
96 DPI in a console session. Each retained Rust process presented through
the DX12 Microsoft Basic Render Driver with Mailbox, one queued frame and
the Wait policy. A close hid the original HWND. Quit drained the worker
and the host removed the private profile.

| Host | Retained display observation | Retained result SHA-256 |
| --- | --- | --- |
| [Windows x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45242083236/artifacts/14864735127) | Process 7676 retained HWND `0x240174` and one device generation. The filename edit changed 681 screen pixels on the source monitor. | `8c160b7131304f4ff429cf0e6e1e2310e8392cc09585923e715c412304b69e5a` |
| [Windows ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45242083236/artifacts/14864132829) | Process 10576 retained HWND `0x14016e` and one device generation. The source-monitor field did not receive focus during the UI Automation step, so the capture recorded no edited frame. | `e966cb0b664091ae850c9fe47d6c694ab66989ab64d1cd78c333532d7149a0b3` |

The hosted displays could not exercise a move to a monitor with different
DPI or a connected RDP session. The [separate filename test](rw02-windows-text.md)
has its own keyboard and glyph evidence.

### Hosted display and field capture at f155b65

Both Windows hosts again reported a single 1024 × 768 monitor at 96 DPI
and WTS console protocol 0. The original and retained GUIs used the
recorded native binaries. On x64 both source-display captures reached
the filename editor but failed to resolve `Get-FieldPngHash`. The field
observer imported the capture function without the digest helper it
called. The same error stopped the canonical and reopened filename
observers on both architectures. The separate reader and IME trials
passed. The original topology and session observations remain usable.
[x64 originals](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45525937295/artifacts/14991846627) · [ARM64 originals](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45525937295/artifacts/14990910738).

The shared capture function now includes its PNG digest operation. A
regression test runs each actual importer in a separate PowerShell
process with an empty module path and autoload disabled. Both reproduced
the missing helper from the earlier source and both corrected importers
returned the independently calculated digest of the test PNG.

### Source-monitor capture at 5efe1f1

Both x64 display observers again captured an actual edited
field on the source monitor. The canonical and retained GUI ran on the
same single 96-DPI console display. The two ARM64 display observers
reported the same topology and protocol. Neither obtained foreground
focus for its source-monitor picture. The separate ordinary and reopened
filename trials passed on both hosts. Each architecture still requires
a mixed-DPI desktop and an actual RDP session.
[x64 original](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45548715758/artifacts/14996554328) · [ARM64 original](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45548715758/artifacts/14996337844).

### ARM64 source-monitor focus at 3d55500

On the Windows 11 ARM64 runner at `3d55500`, the canonical and retained
GUI each reported one available and active 1024 × 768 target at 96 DPI,
on the unlocked console in WTS session 2, protocol 0. Both field readers
found the normal filename on the original window. Both initial focus
trials failed at the guarded pointer click before the first image. The
earlier reports did not record whether the point was covered, whether
the cursor moved there, or whether Windows accepted the click. Their
SHA-256 values were `020f5bfa5e7c4b00e1ed0a848eef787ad5f59fb58f8591cc95c2faf400e0becb`
and `f8c9ff0a88db569821e26691c3df9c8e55ffe91846baf25a63a8d1da404c6135`.
[Original ARM64 reports and logs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46043105348/artifacts/15244658835).

The display supervisor now reads the window under the verified field
center. If another window covers it, the supervisor can temporarily put
the test window in the topmost band while the initial observer takes
focus. It requires the same visible window, PID, input desktop, WTS
transport, geometry and monitor. The supervisor restores the original
non-topmost band before the frame capture, including on observer failure.
Restoration requires a successful window-style read and the same owner
after the read. A destroyed window or a Win32 read error fails that check.
The field observer records whether the foreground request and guarded
click succeeded. The PNG comparison still requires focus, the real UI
Automation text and unobstructed field pixels on the original HWND.
[Display supervisor](../../tools/rust-qa/windows-display/run.py) ·
[Field observer](../../tools/rust-qa/windows-display/field.ps1).

The focused native ARM64 job compiles the canonical and retained GUIs
from the same revision, then requests a source-frame edit from each on
the supplied input desktop. It keeps both result directories, including
failed observations. The archive includes the two actual executables,
the original retained compiler stream and library outputs, the eframe and
winit sources, and the paired native inventory worker. The filename edit
exercises the GUI on its synthetic profile. The worker is a compiler
artifact in this trial. [Native ARM64 display workflow](../../.github/workflows/rust-windows-arm64-display.yaml).

At `60ea5e2`, the original ARM64 console supplied one 1024 × 768 display
at 96 DPI in WTS session 2, protocol 0. The canonical window's field
center at (234, 149) and the retained window's at (260, 175) both belonged
to another window, including after the topmost request. Both original
windows returned to their previous non-topmost band. The guard stopped
before sending input or recording a frame. Both processes closed to their
supervisors, drained and exited with code 0. Their temporary profiles were
removed. The original 43,174,065-byte ZIP has SHA-256
`b2724277b5d7806d00e4748fd5ba86797dd284432c880d1830e8055d795703cc`.
Independent replay verified both raw reports, their manifests, three ARM64
PE images, the retained native compiler stream and libraries, and 86 source
files against the recorded revision. [Original ARM64 display and compiler evidence](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46103890970/artifacts/15247316470).

For the separate private-desktop measurement, the supervisor switches
from the original unlocked console to a newly created input desktop.
The child verifies its desktop and enumerates the owned GUI and its
hidden witness before and after capturing the actual filename edit.
The supervisor checks restoration of the original input desktop and
session after the worker exits. This trial requires a stationary source
frame and leaves the mixed-DPI and RDP results unset.
[Private source-frame supervisor](../../tools/rust-qa/windows-display/private_source.py).

At `595019f` both GUIs completed the private source-frame trial on the
single 1024 × 768, 96-DPI ARM64 console display. Both sampled fields
were already visible. Each supervisor observed its original GUI HWND
and hidden witness before and after the edit, ended the worker job,
and verified the return to the unlocked Default desktop in session 2.
Independent comparison of the original 276 × 18 pixel PNG pairs gave
the following results.

| GUI | Changed pixels | Changed columns | Changed rows |
| --- | ---: | ---: | ---: |
| Canonical | 681 | 86 | 18 |
| Retained | 645 | 84 | 18 |

In the two separate Default observations on that host, another window
still covered each field center. Both reverted the temporary topmost
request and exited cleanly. Those two required measurements failed the
workflow while its two private measurements passed. The original archive
has 43,198,814 bytes and SHA-256
`1a88aee3bab886f989b8fec8837536430824259369865befac94c8ef1575f3a8`.
Its three ARM64 executables, original compiler evidence, four result
manifests, both session receipts and 89 Git sources verified.
[Original ARM64 frames, session receipts and builds](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46105469235/artifacts/15247554601).

The same focused ARM64 job reads the effective `AllowTSConnections` setting,
its local or group-policy source, the TermService state, and the TCP
listeners on the configured RDP port. The listener class is `none`,
`loopback-only` or `other-or-any`. Unavailable settings and listeners
whose owning process cannot be correlated with TermService are recorded
as `unavailable`. A shared service-process PID can establish correlation
only. The receipt contains the service settings, listener class and WTS
session counts grouped by state and protocol. RDP rendering requires a
separate verified frame from a connected session.
[Read-only venue observer](../../tools/rust-qa/windows-display/venue.py) ·
[Terminal Services settings](https://learn.microsoft.com/en-us/windows/win32/termserv/win32-terminalservicesetting) ·
[TCP listener state and owner](https://learn.microsoft.com/en-us/windows/win32/fwp/wmi/nettcpipprov/msft-nettcpconnection) ·
[WTS protocol values](https://learn.microsoft.com/en-us/windows/win32/api/wtsapi32/ne-wtsapi32-wts_info_class).

At `0ae5d1c`, the Windows ARM64 runner reported that its server setting
allowed new Remote Desktop connections. TermService was running. A TCP
listener on the configured port matched its service PID and had class
`other-or-any`. The WTS enumeration returned four entries with protocol
0, one active, one disconnected and two in the listen state. It returned
zero entries with protocol 2. The venue receipt SHA-256 is
`fe745d44fa6b2b2bef73f5578981da02b1525d5332baf05835d2c14f4cad05c2`.
An authorized, connected native ARM64 RDP desktop and two displays with
different DPI remain prerequisites for the respective rendering trials.

The two private ARM64 frame measurements repeated on this second runner
at 96 DPI. The canonical edit changed 645 pixels in 84 columns and 18
rows. The retained edit changed 681 pixels in 86 columns and 18 rows.
Both crops again measured 276 × 18 pixels, and each supervisor verified
the return to the unlocked Default desktop. Both Default fields remained
covered. Independent replay verified the original PNGs, session receipts,
compiler outputs and 92 source files. The 43,199,735-byte archive has
SHA-256 `e74aa06b2df05d101a540d54ce05f5744dc3101c4141a5193f20743402523107`.
[Original ARM64 repeat and venue receipt](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46105893287/artifacts/15247523506).

### Native ARM64 editor frames after the selection fix

At `b0fb23c`, both the ordinary and retained ARM64 GUI compiled from the
updated editor sources. On each private input desktop the native edit
changed 645 field pixels across 84 columns and 18 rows. The original
text was restored, both processes exited with code zero and both
supervisors returned to the original desktop. Independent replay bound
96 source files to the revision and recomputed the raster differences.

Both original Default-desktop observations timed out waiting for their
own HWND under the field center. The entire display workflow consequently
ended with a failure. The hosted console again exposed one 1024 × 768
monitor at 96 DPI. WTS reported one active console session, one
disconnected console session and two listeners. A connected RDP session
and different monitor scales remain outstanding. The original archive
SHA-256 is `ca7f1e67e246548a663f39939969f380184d3bbb67e94bb22140285ae35c6f1f`.
[Original ARM64 display archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46120848150/artifacts/15253874143).

At `0b006b9` all five ARM64 display and selection observers reached
their actual windows with the settings reader in the native build. On
the private input desktop the selected `üße` survived close and reopen.
Shift+Left extended it to `rüße`, and typing produced `Gx – Sommer.jpg`.
Independent comparison of the original field images counted 645 changed
pixels for the ordinary GUI and 681 for the retained GUI. Each private
observer restored the original desktop. On the default desktop UI
Automation found both filename fields, but the native hit at each field
center belonged to another window. Both observers restored the window
order and stopped before sending input. The workflow therefore reports a
failure. Its console again had a single 96-DPI monitor. The archive
SHA-256 is `dd6e672ccb31c82b95bb1f2dd3d8db35fc89fc46475bdf5da90f8762b3ba56d6`.
[Original archive with images and selection](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46156576183/artifacts/15268811494).

At `f997ee8` both Windows ARM64 editors again displayed the edited filename on their private input desktops. Each original 276 × 18 filename crop changed in 645 pixels across 84 columns and 18 rows. On the Default desktop both runs read the filename, found a different window at the field center, restored the original window order and stopped before sending input. Neither identified the covering window. All four observations saw one active 1024 × 768 display at 96 DPI. WTS recorded one active console and no RDP session. The original ZIP has SHA-256 `e959c7a5361e3a5ba0aabbd177a59953a08895c6e2fa1426c7576dacac2c4ed5`. [Original ARM64 images and observations](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46165263655/artifacts/15272430519).

At `4176ed7` the private ARM64 input desktops passed the ordinary and retained
filename edits. Independent comparison of the 276 × 18 PNG pairs found 645
changed pixels for the ordinary editor and 681 for the retained editor. The
original selection survived reopen. Both the visible Quit button and keyboard
Quit stopped the GUI and its worker. All three startup language cases passed.
On Default, a different window continued to cover the field after each test
raised its own window. Both runs restored the original window order and exited
cleanly. Windows again reported one active 1024 × 768, 96-DPI console display.
The original 121-file ZIP has SHA-256
`e4db37323a7ad500310657d6dc1af75ab6e52fc8d1daee0e33796695c8eaffff`.
[Native ARM64 display archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46169631022/artifacts/15273935632).

At `6eb3a12` the native ARM64 runner again reported one active 1024 × 768
monitor at 96 DPI and an active console session. The canonical and retained
editors each rendered the edited filename on a private desktop. The
backwards selection survived reopening, then extended with Shift+Left and
was replaced through the keyboard. The button and keyboard Quit trials
both drained their original worker. On Default, the physical field centers
still belonged to another window after raising the respective editors.
Those two observations failed and both restored the original window order.
The 121-file ZIP has SHA-256
`c382a5603a39ad1148f610ee39b40e685d94add93b18082c56f15d3e594111c2`.
[Original ARM64 archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46173698010/artifacts/15275471970).

The local Intel x64 KVM host has a Windows Server x64 guest. For native
Windows ARM64 mixed-DPI and RDP measurements, Microsoft documents local
Windows 11 guests on Arm hardware and Windows Arm64 VMs on Azure that
accept a Remote Desktop connection. No such dedicated host or subscription
has been provided for this project. On 2026-11-28 the user confirmed that
they currently have no separate ARM64 test system. GitHub documents the native Windows
ARM64 runner label. The original observations above capture the display and
transport actually supplied to this job.
[Microsoft Windows on Arm VM options](https://learn.microsoft.com/en-us/windows/arm/iso) ·
[Azure Arm64 VM and RDP](https://learn.microsoft.com/en-us/windows/arm/create-arm-vm) ·
[GitHub runner specifications](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).

### Stationary frames from the ordinary retained ARM64 editor

Two native ARM64 jobs exercised the ordinary DX12 editor and the separately
compiled retained comparison. Both runners supplied one monitor at 96 DPI
in console session 2. On each private input desktop the original filename
field showed `IFW MMMM 27.jpg`, changed to `IFW IIII 27.jpg` and restored
the first value. Rechecking all eight original 276 × 18 PNGs against their
SHA-256, then comparing their decoded pixels at the same coordinates, gave
the following results.

| Revision | Subject | PID / HWND | Changed pixels | Distinct columns × rows |
| --- | --- | --- | ---: | ---: |
| `483283e` | Ordinary DX12 | 10572 / 918140 | 681 | 86 × 18 |
| `483283e` | Retained comparison | 960 / 1180138 | 681 | 86 × 18 |
| `3478f92` | Ordinary DX12 | 1248 / 1049048 | 645 | 84 × 18 |
| `3478f92` | Retained comparison | 3376 / 1376874 | 681 | 86 × 18 |

In all four private trials Win32 recorded one creation and a hide on
the original HWND. The renderer kept DX12 generation 1 at Close. Each process drained
and its supervisor restored the original input desktop. On each runner's
Default desktop the center of each editor field belonged to another HWND
both before and after raising the editor. Those four observations stopped
before editing, restored the window order and drained. Mixed-DPI movement
and RDP rendering still require a suitable native ARM64 display session.

The original ordinary executable SHA-256 values were
`45658d01f0c7e26ce625400fec23a7715d6de0bcad1bb9451f777467d328896b`
and `3e2b976155e6a8dfdb9d6bef31616abeb6987dd9614ce5e3f2f6080b523c8231`,
respectively. Both executables matched their native compiler receipts.
The first Actions ZIP had SHA-256
`4e8712a085565f27f777e269a3f242a4380bd536c7ac30d869b7356ac4963ceb`.
The second had SHA-256
`be26980c33d7b8d0186eb1599e049f822e472679ca3d73fb7c02232c5039f43e`.
[First original](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46179142872/artifacts/15278270259)
· [Second original](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46179696322/artifacts/15277702366)
· [Backward selection after an ordinary second launch](rw02-windows-text.md#backward-selection-on-the-ordinary-retained-arm64-editor).

### Required observations on a disposable native desktop

On the local Windows x64 guest, use the original `rust-gui-windows-x64-<revision>` archive from the GUI compiler. Verify its Actions SHA-256 and extract it into `artifacts/rust/gui-native/x86_64-pc-windows-msvc/` in a checkout of the same revision. Copy its `native-gui-assessment.exe` to `artifacts/rust/gui-build/release/` and verify the copy against `binarySha256` in `build.json`. Stage the pinned text trees and fallback fonts under `tools/rust-qa/gui/artifacts/` and verify them with `source_profile.validate()`. Keep `cpu-source.zip`, `cpu-graph.json` and the compiler receipts with the executable. Native Python and the system UI Automation PowerShell host run the checks in the desktop session. [Ordinary x64 compiler package](../../tools/rust-qa/windows-local/README.md).

On a dedicated native ARM64 Windows VM with MSVC, Windows SDK and Git Bash, the following commands build the ordinary and retained subjects for the same revision. Use native Python and a working system UI Automation PowerShell host for the observations.
[Native prerequisites](../development.md#rust-feasibility-workspace) · [Compiler installer](../../tools/rust-qa/install-toolchain.sh)

```bash
target=aarch64-pc-windows-msvc
bash tools/rust-qa/install-toolchain.sh "$target"
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
python3 tools/rust-qa/build-gui-probe.py "$target"
python3 tools/rust-qa/windows-warm-window/build.py "$target" --isolated-vm
```

Run the observer from a terminal in the active, unlocked Default input
desktop. Keep the test window visible and unobstructed. For mixed DPI the
desktop must extend across two independently addressable monitors with
different Windows scaling, for example 100% and 150%. Allow enough usable
space on both screens for the scaled 640 × 400 logical client and its frame.
For the RDP trial use an already connected session to the disposable host
and launch the observer inside that session. A single monitor is sufficient
for the RDP rendering check. A client that presents multiple monitors can
supply both trials in one session when Windows actually reports two DPI values.
[Remote Desktop multimonitor behavior](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/mstsc) · [WTS protocol values](https://learn.microsoft.com/en-us/windows/win32/api/wtsapi32/ne-wtsapi32-wts_info_class)

```powershell
$target = 'x86_64-pc-windows-msvc'
python tools/rust-qa/windows-display/run.py $target --isolated-vm --require mixed-dpi
python tools/rust-qa/windows-display/run.py $target --isolated-vm --require rdp
```

Run each command in its corresponding desktop. Repeating `--require` on
one command requires both results from that session. Each required run prints
a fresh result path under `artifacts/rust/gui-native/<target>/windows-display-runs/`.
For the separately built retained subject on ARM64, set `$target` to `aarch64-pc-windows-msvc` and add `--retained`. Its results go under `windows-display-retained-runs/`. Preserve the full run and the selected GUI compiler package. The retained comparison also uses its original `build.json`, `compiler.jsonl` and `eframe-source.zip`. A requested observation that
could not run returns a nonzero exit and lists the missing qualification.

### Display checks with the measured x64 CPU executable

Use the original [Windows x64 performance and recovery ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45979619561/artifacts/15191997288)
to run the same executable tested at `483f053` on another disposable x64
desktop. Preserve a local copy for use after Actions retention expires. Its
SHA-256 is `2338eba8784f413b77493bc2d9499d2d2127b5895a748115aaf46ef20407a16b`.
This route requires a checkout of the observer, native x64 Python and system
PowerShell. It runs the archived GUI directly without a new compiler build.

```powershell
$target = 'x86_64-pc-windows-msvc'
$zip = 'C:\QA\windows-x64.zip'
python -B tools/rust-qa/windows-display/run.py $target --isolated-vm --cpu-archive $zip --require mixed-dpi
python -B tools/rust-qa/windows-display/run.py $target --isolated-vm --cpu-archive $zip --require rdp
```

The observer checks the ZIP and matches the GUI and benchmark worker to the
original compiler, timing and recovery records. It stages only the GUI in a
temporary profile. Each result under `windows-display-archived-cpu-runs/`
identifies the test checkout and original binary separately. The observed
filename edit includes the actual presenter route and the native pixel
captures. A `--require source-frame` run on one console can establish that
edit. Mixed DPI and RDP each require their own observation as described above.
[Archive verifier](../../tools/rust-qa/windows-display/cpu_archive.py) ·
[Original WARP recovery](rw02-windows-window.md#warp-device-recovery-on-windows-x64-at-483f053).

At `9313f39` the x64 runner launched the measured executable with SHA-256
`b84080b16e365d5297e5d2eb93be9f647f43b57b21bd80332b9917e85dfa36ec`.
The field edit changed 646 pixels across 84 columns and 18 rows. Replaying
both original PNGs reproduced all three counts. CPU frame 25 completed a
640 × 400 GDI transfer during the interaction on the same HWND. The hidden
window retained its device, the GUI exited normally and the profile was
removed. This console had one 96-DPI monitor and WTS protocol 0. The
mixed-DPI and RDP results remain unmeasured.
[Original report, log and field images](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46017375691/artifacts/15207180592).

### Local Windows Server 2025 x64 display trial

The disposable KVM guest used image 2 from the German Windows Server 2025
Standard Evaluation x64 ISO (Desktop Experience, ISO SHA-256
`64bd88c4cc99068ffc9727cc08f2e56ddc5707d175323f5aa0a8ab1d63d0815f`).
A local standard user ran the observer at `db1f126` with the archived
CPU executable from `483f053`. Windows reported an unlocked Default input
desktop in RDP session 2 (WTS protocol 2). It measured the primary display
at 1600 × 1000 and 96 DPI and the second at 2560 × 1600 and 192 DPI.

On the fresh guest both initial launches exited with `0xc0000135` before
creating a window. The guest lacked the system `VCRUNTIME140.dll`.
Windows verified the Microsoft signature on the x64 Visual C++ v14
Redistributable (installer SHA-256
`9c02c9ed120f671b900e6b9471d890e3b2414117a7e53f4ae2e855466fa2b7c9`).
The installer returned 0 and the system DLL then reported version
`14.52.37029.0`. The two original failure reports are preserved alongside
the subsequent trials.

| Post-install run directory | Required observation | SHA-256 of `result.json` |
| --- | --- | --- |
| `rdp-4rc1sljv` | RDP rendering passed | `b8a88524cfd98bbcacf99cb23d6d795df1fce42fe543ebbce533d2697047a1f0` |
| `mixed-dpi-pr7d_jze` | Mixed-DPI rendering passed | `a91a760650aa0f8b6e35c27f735ebfae0d903e79449c02037bb43a832c9b27f7` |

After an orderly shutdown, QEMU booted the same disk without installation
media. A fresh RDP connection repeated both observations. The RDP report
`rdp-cre_k4v6` had SHA-256
`4e6d932e8ce9d891f3194901549e6b79757de375b3c2b113203c6377095f5ad9`.
The mixed-DPI report `mixed-dpi-mqunrxfm` had SHA-256
`e10e2dd3f4243edf5ca4f5ddb308b34b5726ea5f5c70c2d4c7210d6a4846ae52`.
Both manifests and all four before/after image comparisons verified after
copying the results back to the host. Setup failures, successful trials and
cold-start repeats are archived locally under
`artifacts/rust/local-windows-server-2025-x64/20261127/`.

In each run the same application window moved between the two displays.
Its client grew from 640 × 400 to 1280 × 800 physical pixels. The focused
filename field grew from 22 to 43 pixels high and its three-character prefix
from 23 to 46 pixels wide. Both edits used the CPU/GDI presenter on the
DX12 Microsoft Basic Render Driver. Independent replay of each run's two
PNG pairs reproduced 682 changed pixels across 86 columns and 18 rows on
the source display and 2,313 across 168 columns and 39 rows on the
destination. Both evidence manifests verified. Both GUI processes closed
to their supervisors, exited with code 0 and released their temporary profiles.
These observations cover Windows Server 2025 x64. The ARM64 trials still
require a native desktop with the corresponding displays and RDP session.

### Ordinary x64 editor on two RDP displays at f997ee8

The 3072 MiB local Windows Server 2025 guest ran the ordinary x64 editor, SHA-256 `d72dd266af384e783d20d70bdfb3086efc5c985f9f824f152e32593f3948ae52`, in an active Remote Desktop session. WTS reported protocol 2. Its original window (HWND 459318) moved from a 96-DPI display to a 192-DPI display. The physical client grew from 640 × 400 to 1280 × 800. The filename field grew from 22 to 43 pixels high and its three-character prefix from 23 to 46 pixels wide. The same editor drew both edits on the Microsoft Basic Render Driver. The changed field pixels numbered 646 on the first display and 2,157 on the second. The process drained, exited with code 0 and released the test profile.

The original 14-file guest ZIP is `artifacts/rust/local-windows-server-2025-x64/20261128/ordinary-cpu-01/display-share/original-guest.zip`, SHA-256 `c411ff1a18cb35e659b7d7345ecb03d1265e23851728688fe918f6764bd57e67`. It includes the result, subject log, four field images and their evidence manifest. Both requested qualifications passed on x64. Windows ARM64 still needs native mixed-DPI and connected RDP observations. [Ordinary GUI and native compiler source](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46165263594/artifacts/15271069768) · [Local WARP and wgpu controls](../../tools/rust-qa/windows-local/cpu-painter.md#local-windows-server-2025-result-at-f997ee8).

### Retained ordinary x64 editor on two RDP displays at 4176ed7

The same editor that passed the eleven WPF limits ran on the local 3072 MiB
Server 2025 guest in connected RDP session 1 (WTS protocol 2). Its original
HWND 328346, PID 6704, moved from the 96-DPI to the 192-DPI monitor. Its
physical client grew from 640 × 400 to 1280 × 800. The two filename edits
changed 646 and 2,157 physical pixels. The ordinary WARP painter completed
40 GDI transfers with zero partial transfers. Closing the editor hid the
original window with its first graphics device retained. Quit drained the
process, which exited with code zero.

The original guest ZIP is
`artifacts/rust/local-windows-server-2025-x64/20261128/retained-cpu-4176ed7/display-share/original-guest.zip`,
SHA-256 `069455c5980280f116b059088c2dbe13fc933eb54292a0abaec180c2942eaaff`.
The embedded result has SHA-256 `a138956e6913f8adc20ea218ef9b6656abc6423169b2dbd17a3861a183b144b1`.
[Native compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46169631057/artifacts/15273202690) ·
[Local console and control](../../tools/rust-qa/windows-local/cpu-painter.md#retained-ordinary-editor-at-4176ed7).

### Local x64 RDP and both displays at 6eb3a12

In standard-user RDP session 2, HWND 131868 of the ordinary GUI (PID 3844)
kept its per-monitor-v2 awareness as it moved from 96 to 192 DPI. Its
physical client grew from 640 × 400 to 1280 × 800. Independent comparison
of the two original PNG pairs found 682 changed pixels on the first
monitor and 2,157 on the second. The WARP painter completed 45 full
GDI transfers with zero partials. The original window hid on Close and
the GUI drained on Quit with exit zero. The profile was removed.

The original 14-file guest ZIP at
`artifacts/rust/local-windows-server-2025-x64/20261128/entrypoints-6eb3a12/display-share/original-guest.zip`
has SHA-256 `fd78e7e61ce9059306bf2349213843275ea969b8a6f2d2d179959f3d46b6cbc1`.
The native result has SHA-256
`59eaebc51dbc49af5923cde45b4525d5d0612873ea064616387b2e6adb1a82e4`.
[Ordinary GUI compiler input](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46173698080/artifacts/15274578118).

### Local x64 RDP and both displays at 8357fe7

The same ordinary executable used for the local resource and device-loss
trials drew the edited filename on both monitors of connected RDP session 2
(WTS protocol 2). PID 4660 kept HWND 131722 and per-monitor-v2 awareness.
The 640 × 400 client at 96 DPI became 1280 × 800 at 192 DPI. Re-reading
the 276 × 18 and 556 × 39 PNG pairs gave 646 and 2,157 changed pixels.
The WARP painter completed 52 GDI transfers with zero partials. Close hid
the original HWND, Quit drained the worker, and the GUI exited zero. After
profile cleanup the host removed the RDP adapter and shut down the guest.

The original `dispatch-8357fe7/display-share/original-guest.zip` under
`artifacts/rust/local-windows-server-2025-x64/20261128/` has SHA-256
`0d61231fe017bb7e022e538db82215c932dd4a3ac8b93fbe7b3b951608d28444`.
The embedded result has SHA-256
`957257e6d2b68a5d2042b637a4be4ba3fc023fbcbb016cd1e7ca292a844dc440`.
[Native compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46176299757/artifacts/15276036908) ·
[Same executable on the console](../../tools/rust-qa/windows-local/cpu-painter.md#native-tests-and-filename-edits-at-8357fe7).

### Retained build observations

For the ordinary x64 executable, the native desktop compiler receipt identifies
whether the GUI retains its window. When it does, the display observer checks
the original HWND and first DX12 device after Close and reads the device's
`MemoryUsage` hint. The executable chooses its presentation policy at startup.
On the WARP CPU painter, each measured field edit must also produce a full
mesh transfer to that HWND at the observed physical client size.

The retained observer selects the paired executable from the native compiler
output, verifies its first-party sources and keeps the image pinned while the
test runs. On a DX12 CPU adapter advertising Mailbox it verifies the requested
maximum of one queued frame and the Wait policy from the device log. Hardware adapters use their
normal presentation policy. The report records the actual adapter and leaves
unobserved mode and queue depth empty. After closing, the native hide event,
HWND owner and object lifetime must show the original hidden window, with its
original device still alive. Quit must then drain the process. Each hosted
Windows runner collects the available topology for both builds. A positive
mixed-DPI or RDP result requires the corresponding real display or session.
[Retained build and observer](../../tools/rust-qa/windows-display/retained.py).

| Field in `result.json` | Observation |
| --- | --- |
| `inventoryPassed` | The source-bound DX12 process, visible HWND, window DPI and real German filename field occupy the same measured display. The report includes the addressable HMONITORs and work areas, active DisplayConfig paths where available, physical client and DWM bounds, WTS protocol and session state. |
| `possibleTargets` | One read of all CCD source-to-target combinations groups duplicate paths by adapter LUID and target ID. It records the native target-available and path-active flags separately. An available inactive target has no demonstrated window DPI or frame. |
| `sourceFrameObserved` | The current input desktop allowed the observer to focus the owned filename, change its synthetic text, verify two distinct physical field frames and restore the control text. An unavailable foreground or obscured field can leave a valid one-monitor inventory. |
| `mixedDpiPassed` | The same foreground Rust HWND moved between two addressable displays with independently measured different DPI. Its focused field retained the fixed text across the move. The window DPI, physical field height and fixed three-character range followed the new scale. Another field edit changed the drawn pixels on that monitor. |
| `rdpSessionObserved`, `rdpRenderer`, `rdpRenderingObserved` | WTS protocol 2 identifies an existing RDP session. The application adapter and HWND are bound to that session. The raster proof runs on the source display before any mixed-DPI move. Console sessions and unmeasured raster results retain their own status. |

The observer queries active DisplayConfig paths and maps their GDI sources to the enumerated monitors. Windows can deny the CCD query inside an RDP session or when the graphics driver lacks this capability. The raw result retains the failing API and Win32 status. To establish an addressable display and its DPI, the observer creates a hidden, nonactivating, per-monitor-aware window at the center of each work area. It checks `MonitorFromWindow`, reads `GetDpiForWindow` and destroys the witness. Each visible app observation independently reads the Rust window’s own HMONITOR and DPI. [Topology observer](../../tools/rust-qa/windows-display/topology.py) · [QueryDisplayConfig](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-querydisplayconfig) · [GetDpiForWindow](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getdpiforwindow) · [WTS protocol](https://learn.microsoft.com/en-us/windows/win32/api/wtsapi32/ne-wtsapi32-wts_info_class)

All text operations resolve the fixed process’s `Dateiname` editor through UI Automation. The physical crop is limited to the verified synthetic field. The recorder checks every point against the owned HWND before and after capture. Two same-position screenshots, matching hashes and changed row and column counts witness a new drawn frame. The mixed-DPI comparison allows pixel rounding at both measured scales. The fixture changes only its observer thread’s DPI context and the position of the owned test window. It closes the GUI through its native close message, observes the hidden window and renderer release, drains the supervisor and removes the temporary profile. [Field observer](../../tools/rust-qa/windows-display/field.ps1) · [Existing ownership and hit tests](../../tools/rust-qa/windows-text/Pointer.cs)

A null qualification and its recorded prerequisite indicate an unmeasured case.
Ten portable checks cover Win32 layouts, active and possible paths, input
eligibility, geometry, focus, frame evidence and retention of failed qualification
attempts. PowerShell 7.7 parsed the field observer and compiled its shared native
bridge. Both hosted inventories exercised the possible-target query. The
local x64 guest supplied the displays and RDP session for the [archived CPU
executable](#local-windows-server-2025-x64-display-trial).
[Regression checks](../../tools/rust-qa/windows-display/test_display.py) · [Windows active and possible paths](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-querydisplayconfig) · [Target identification and availability](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/ns-wingdi-displayconfig_path_target_info)

```bash
python3 -B -m unittest discover -s tools/rust-qa/windows-display -p 'test_*.py'
```
