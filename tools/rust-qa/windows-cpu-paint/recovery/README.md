# WARP device replacement while the automatically selected CPU painter is active

The original hosted Windows x64 trial used the two executables from its
CPU timing comparison. New x64 trials run on the [local Windows console](#ordinary-retained-editor-on-the-local-windows-x64-console).
The GUI starts its original inventory worker against
an empty synthetic directory and an exclusively bound loopback port. The
observer holds both original process handles. It enumerates their job and
matches both executable paths and creation times. The Windows launcher
observer also recognizes a direct console host of either process by its
full path in the native system directory. Each worker sample retains the
complete job membership and parent PIDs. The observer sends `G` over the GUI's private fixture pipe
after entering `recoverydraft` in the foreground editor. This destroys the
application's own logical wgpu device.

The reader follows the first device's loss callback, the CPU-policy retry and
the second ready WARP device. For each generation it matches CPU mesh records
and full GDI transfers to the independently observed HWND, process, thread and
client dimensions during the field edit. The input observer checks the
replacement's focus and restored text, types `after` and reads the changed pixels
from the unobscured field on the input desktop. The original worker must finish
another inventory after the recovered edit. Both processes must exit through
the GUI's ordinary Quit with status zero, and the owned profile must be removed.
The original trial exercised a visible window on the hosted console.

The archived [native CPU comparison](../README.md) used the following commands,
with `$cpu` set to its target-specific `cpu-paint` directory.

```powershell
python -B -m unittest discover -s tools/rust-qa/windows-cpu-paint/recovery
python -B tools/rust-qa/windows-cpu-paint/recovery/run.py $cpu
python -B tools/rust-qa/windows-cpu-paint/recovery/readback.py $cpu
```

Keep the original `cpu.exe`, `ifw-performance-worker.exe`, measurement,
library and source archives and the entire `recovery/` output. The detached
reader reconstructs the native build and checks the observation against the
recorded revision, raw process log, window events and inventory counts. It
validates the native pixel-difference report against the input observer's
source, both PNG hashes, physical crop dimensions and reported changed rows
and columns. The pixel counts are measured by System.Drawing on the native host. The [texture handoff](../handoff/README.md) exercises a supported
device that switches drawing back to wgpu on an unsupported sampler.

## Ordinary retained editor on the local Windows x64 console

Run the ordinary observation as the standard test user on the unlocked Default
desktop of the disposable Windows Server 2025 x64 VM. Supply the original
ordinary desktop and tray compiler ZIPs from one revision, with their
respective Actions archive SHA-256 values. The desktop compiler receipt must
identify the integrated CPU painter and retained window lifetime. The tray
archive supplies the original inventory worker. The observer checks both
native PE images and records the compiler receipts and its own checkout.

```powershell
$trial = @(
    '--desktop', $desktopZip, '--desktop-sha256', $desktopSha256,
    '--tray', $trayZip, '--tray-sha256', $traySha256,
    '--head', $compilerCommit, '--output', $observationDirectory
)
python -B tools/rust-qa/windows-cpu-paint/recovery/ordinary.py @trial
```

Use a fresh observation directory. The subject receives an isolated profile
with a saved German editor preference and a private loopback inventory.
The test destroys the first WARP device while the field is visible, edits the
recovered field on the replacement HWND, waits for the original worker's next
inventory and quits. The report records the input desktop before the trial and
after cleanup.

For the hidden case, supply another fresh output directory and add
`--hidden-loss` to both the recording and replay commands. After the first
field edit, the observer delivers WM_CLOSE to the owned editor, checks the
original hidden HWND and destroys the actual device. The window must stay
hidden through teardown and another completed inventory before an explicit
Open. The original job, WinEvents, device log and screen crops bind the
subsequent replacement window and edit to the same GUI and worker.

To exercise device loss during delivery of the visible editor's own Close
request, add `--close-loss` to recording and replay and use a fresh output
directory. The observer delivers `WM_CLOSE` to the verified original HWND.
The isolated GUI's `IFW_QA_GRAPHICS=close-loss` mode destroys its first WARP
device inside that root's event handler and waits for the real `Destroyed`
callback. The reader matches the request and applied `HiddenByUser` intent to
the same HWND, followed by retry and release. Before sending Open it verifies
the first HWND's destruction, the absence of an intervening show or second
device, and another completed inventory from the same worker. Use this mode
with an ordinary x64 compiler containing the close-loss fixture.
An incomplete close records the original HWND's current Win32 existence,
visibility and owner, the collected window events and the SHA-256 of the
complete log prefix inspected before the job is cleaned up.

Preserve both ZIPs and the complete observation directory, including
`result.json`, `subject.log`, and the original field reports and PNGs. On
the recorded observer checkout, pass the same inputs and add `--replay`.
The reader works on Linux or Windows and verifies the archives, native PE
types, recorded sources, job membership, device sequence, frame transfers
and physical field evidence.

```powershell
python -B tools/rust-qa/windows-cpu-paint/recovery/ordinary.py @trial --replay
```

The visible trial for compiler `4176ed7` used observer `1e9722f`.
At that revision two local Python helpers used the Windows checkout's CRLF
line endings. To reproduce their exact recorded bytes on Linux, make a
fresh checkout with `git clone --no-checkout --config core.autocrlf=true`,
then check out the full observer commit before replay. Current checkouts
pin both helpers to LF.
