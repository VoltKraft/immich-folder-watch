# Native graphics initialization and recovery

On 2026-11-20 the Fedora x86_64 runner presented the frozen desktop probe on both an Intel Iris Xe and Mesa llvmpipe. A private build of the same supervisor recovered from two kinds of post-frame device loss on X11 and Wayland. Fourteen scenarios reached their expected outcomes. The tests include two deliberate crashes and the stock application's missing-driver exit. The canonical integration and subsequent native runner findings appear below. RI-AC06 remains open. [Desktop acceptance](../rust-rewrite-plan.md#gui-acceptance-before-full-commitment) · [Native GUI](rw02-native-gui.md) · [Evidence checksums](../../tools/rust-qa/graphics/evidence/linux-x64.sha256)

## Executed cases

| Scenario | Desktop and adapter | Observed result |
| --- | --- | --- |
| Stock startup, two separate controls | X11, Intel or llvmpipe | Both drew a 114-colour sampled framebuffer and completed four successful Vulkan presents before Quit, exit 0. |
| Stock startup, unavailable driver | X11, deliberately missing ICD library | Zero maps and presents. The original supervisor returned its first-UI-pass error, exit 1. |
| Fallback during initialization | X11, only llvmpipe exposed | The preferred hardware selector returned an actual initialization error. Attempt two selected CPU, presented four times and exposed the localized status through AT-SPI. |
| All renderers unavailable | X11, missing ICD | Two attempts, zero maps and presents. StatusNotifierItem signalled `NeedsAttention` and advertised activation to retry. A new JPEG reached the inventory with the same worker. One explicit activation authorized two further attempts. Quit completed with exit 0. |
| Unhandled loss control | X11, llvmpipe | After a drawn frame and a keyboard edit the test destroyed the active logical device. wgpu delivered `Destroyed`. With the recovery guard disabled the original index-buffer staging operation panicked, exit 101. |
| Loss during a GUI frame, two cases | X11 and Wayland, llvmpipe | The callback and the original failing egui-wgpu staging path ran. A new surface displayed the retained draft. A subsequent key produced four successful presentations on X11 and three on Wayland. |
| Controlled driver loss during queue submit, two cases | X11 and Wayland, llvmpipe | wgpu delivered `Unknown` after receiving `VK_ERROR_DEVICE_LOST`. The bounded device drain reported `QueueEmpty`. The new editor took input and produced four additional presents on X11 and three on Wayland. |
| Intel-to-CPU fallback, two cases | X11 and Wayland, both real ICDs available | The supervisor released its private Iris Xe logical device and selected llvmpipe. X11 independently read 133 colours from the replacement window. Mutter committed buffers for the replacement titled toplevel. A new keystroke produced one XDamage event on X11 and two buffer commits on Wayland. |
| Second loss and user retry | X11, llvmpipe | Two consecutive `Destroyed` callbacks exhausted the automatic attempts. The worker processed the injected file while headless. Explicit activation created generation three with the retained draft. The item signalled `Active` and restored its normal title. |
| Unrelated application panic | X11, llvmpipe | The control produced its own assertion and exit 101. The device-loss callback and recovery counter both stayed clear. |

After each successful recovery from post-frame loss, AT-SPI read the previously edited `rw02`, the restored filename-field focus and the localized graphics notice. Sending a native `x` changed the field to `rw02x` and caused new drawing. The driver also checked the original child PID and kernel process start time, added a synthetic JPEG, observed directory access with inotify and waited for the same worker's new inventory result. It used the existing development inventory worker. The shipping synchronization engine is a later rewrite stage. [Graphics observer](../../tools/rust-qa/graphics/scenarios.py) · [Inventory workload](rw02-performance.md)

## Failure paths and integration

The shared supervisor at `6c953e32c0b2710bfe06b19805214946653480af` can detect initialization ending before its first UI pass. Once a frame has already drawn, a cumulative pass count cannot classify a renderer exit. The experiment records the device and a fresh generation for each renderer. Its wgpu callback atomically marks that generation lost and requests a redraw through a weak window reference. On the event-loop thread it exits the affected renderer, retains the supervisor, draft, semantic focus and worker, and builds a fresh surface. A late callback from a released generation has no effect. Recovery makes at most two attempts per episode. Only an explicit activation starts another episode after exhaustion. [Supervisor overlay](../../tools/rust-qa/graphics/supervisor.patch) · [Device state and adapter selection](../../tools/rust-qa/graphics/graphics.rs)

Calling the real `Device::destroy` between frames and during `Window::ui` exercises the wgpu `Destroyed` callback. For the in-frame case the pinned egui-wgpu 0.37.0 renderer panics when its index staging allocation fails. The experiment catches that single diagnostic at the eframe dispatch boundary only after the active device's loss callback. A different UI panic propagates. A fallible staging result in the pinned renderer would remove this dependence on diagnostic text. Adoption of a dependency patch or replacement archive requires its own source review. [Pinned index staging operation](https://github.com/emilk/egui/blob/7c0b40402271e8d40cda69f87cf3c2617c2e4382/crates/egui-wgpu/src/renderer.rs#L1033)

The original software-driver experiment forwards a real `vkQueueSubmit` to llvmpipe. Once the private driver sees a successful return and consumes its one-shot marker, it returns `VK_ERROR_DEVICE_LOST` to wgpu for that call. This exercises the backend's driver-error branch with the original submission and fences still able to complete. In the first experiment wgpu delivered `Unknown` and subsequently panicked in `wgpu-hal 30.0.2` while tearing down a swapchain that still owned an acquired semaphore. The final supervisor calls `Device::poll` with a 500 ms timeout after confirmed loss before eframe releases the surface. Both measured driver-loss runs returned `Ok(QueueEmpty)` and reached a usable replacement. Permanent GPU hangs, timeout paths and physical GPU resets are outside this observation. The experiment leaves unexpected teardown panics visible. [Original software-driver source](https://github.com/VoltKraft/immich-folder-watch/blob/27462474116603be88e476ed32a943b4fa1126c7/tools/rust-qa/graphics/submit_loss.rs) · [Locked graphics inputs](rw02-gui-dependencies.md)

The first mixed-adapter build also left focus on the replacement frame. The final build remembers which of the three controls held focus and reapplies that logical focus when its replacement window gains native focus. The probe sends no focus-navigation key after the loss. The private StatusNotifierItem exposes a title and emits `NewStatus` and `NewTitle` on entering or leaving headless failure. The test reads those properties and both signals on its private bus. Desktop-shell rendering of that indicator remains a separate observation. Keep the test-only destruction action, one-shot driver and raw control confined to QA when integrating this approach.

## Inputs and isolation

The builder applies a zero-context patch with zero fuzz to a source-hash-verified private copy of the frozen GUI. It runs Clippy with warnings denied and an offline Release build with the original Cargo graph, native toolchain, features and fonts. The base executable SHA-256 was `5bd230d24989fc251b789bb152afdf78e5a4353fda1150e809f6a250ef61af3f`. The private executable was `277c9a7021031f249d57a03ad22d51fb0610caf46278d1e3ae6d8d8ac0ceff3c`. The worker was `170a630b582ff3fc91716992632792c3dad7dc969aa84986617de0a60ed8aec4`. All 14 cases used the same driver files. Seven existing observation helpers came from local Git object `9e189bf06662a2286a1cbadd2efc14ac4a8e22e4`. Each run retained its sources, selected ICD manifest hashes, executable and observer bindings, process output and independent observations. [Private builder](../../tools/rust-qa/graphics/build.py) · [Input pins](../../tools/rust-qa/graphics/inputs.py)

Each run created new mount, PID, user, IPC and network namespaces, a private D-Bus session and a fresh synthetic home and media root. X11 used TigerVNC Xvnc 1.16.2. Wayland used Mutter 51.1 with a headless virtual monitor and the established Mesa Mailbox setting. The software runs had no DRM device. Hardware runs exposed a single DRM render node `226:128` and read-only PCI identification `8086:a7a0`. They presented through the real i915/Intel Vulkan stack into a private display. The personal desktop, its sockets, DRM primary node and monitor were outside the namespace. The Intel loss was limited to the application's logical device.

On X11 the observer sampled window pixels using `XGetImage` and counted XDamage. On Wayland it counted non-null buffer commits for the titled application surface and tracked each toplevel's life separately. Single-ICD cases also counted successful `vkQueuePresentKHR` returns. Two-ICD cases used the system Vulkan loader and external compositor evidence. The single-ICD observer rejects mixed dispatch tables. The host supplied Vulkan loader 1.4.350.0, Mesa 26.2.7 and GNU patch 2.8. All additional observation and build code stays in development tooling. [Private launcher](../../tools/rust-qa/graphics/probe.py) · [Presentation counter](../../tools/rust-qa/performance/present.rs)

## Replay

Stage the native GUI, worker and original presentation observer using the performance guide. The graphics builder defaults to the retained `native-map-confirmed` subject. Pass `--base-subject` to select an equivalent source-bound native build on a second machine. Each build and measurement needs a new label. The following commands run from the repository root with the pinned offline inputs and the helper Git object available locally. [Build the baseline and worker](rw02-performance.md#replay)

```sh
python3 tools/rust-qa/graphics/build.py recovery-replay
subject=artifacts/rust/graphics/recovery-replay/subject
python3 tools/rust-qa/graphics/probe.py --name stock-replay --case stock --driver mesa
python3 tools/rust-qa/graphics/probe.py --name loss-replay --case driver-loss --driver mesa --subject "$subject"
python3 tools/rust-qa/graphics/probe.py --name paint-replay --case during-paint --driver mesa --backend wayland --subject "$subject"
python3 tools/rust-qa/graphics/probe.py --name exhausted-replay --case repeated-loss --driver mesa --subject "$subject"
python3 tools/rust-qa/graphics/probe.py --name unavailable-replay --case unavailable --driver absent --subject "$subject"
sha256sum --check tools/rust-qa/graphics/evidence/linux-x64.sha256
```

For the hardware cases use `--driver intel` with `--case stock` and `--driver intel-and-mesa` with `--case recover`. The launcher verifies the Intel render-only node before binding it. For the remaining cases use `--case init-fallback`, `--case raw-loss` or `--case unrelated-panic` with the private subject and `--driver mesa`. Each raw report names the exact arguments' case, backend and driver. The checked-in digest file identifies the original measured artifacts retained under `artifacts/rust/graphics`.

## Native coverage still required

Replay the software lane on native Linux ARM64 with the same reviewed inputs and ARM64 Vulkan loader and ICD. Record the actual adapter and each display's frame evidence. A hardware run requires an independently available render node and that device's reviewed loader configuration.

On native `windows-2025` x64 and `windows-11-arm` ARM64, exercise the synthetic GUI job's private control channel and UI-thread event loop. Use a disposable interactive account and capture the actual DXGI adapter LUID, vendor/device ID, software flag, native architecture and FXC selection. The previous runs presented on the Microsoft Basic Render Driver. A separate isolated hardware-equipped runner is required for a hardware-to-WARP observation. [Existing Windows probe](../../tools/rust-qa/observe-windows-gui.py) · [Native runner matrix](../../.github/workflows/rust-desktop-assessment.yaml)

On each Windows architecture first establish a drawn HWND and an edited, focused UI Automation field. Exercise both logical `wgpu::Device::destroy` and a process-local DX12 removal on a disposable device. The pinned `windows 0.62.2` bindings expose `ID3D12Device5::RemoveDevice` and `ID3D12Device::GetDeviceRemovedReason`. Capture the HRESULT and callback, record the replacement adapter, then independently observe its HWND, actual DWM/DXGI presentation or captured frame, accessible status, restored focus, real input, live worker identity and new inventory. Repeat no-adapter, second-loss, explicit reactivation, ordinary Quit and unrelated-error controls. A physical reset or machine-wide TDR change is unnecessary. DX12 removal, timeout behaviour on other drivers and the full four-target graphics gate remain open.

## Canonical GUI integration

The native assessment now owns the same generation-scoped callback, UI-thread recovery, bounded device drain and semantic focus restoration in its normal GUI sources. The diagnostic destruction action requires an explicitly selected isolated fault scenario. Ordinary Linux launches reject it. The Windows QA pipe reserves byte `G` for this opt-in action after the existing tray-state byte and actual first frame. Its normal first attempt uses the platform DX12 adapter choice. Linux and Windows use the same winit callback boundary. An isolated Cargo A/B comparison of the Windows direct winit 0.30.13 import found identical sets of 134 package/feature rows before and after on each Windows architecture. The existing `desktop-lifecycle` and QA application are included in that count. [Canonical graphics state](../../tools/rust-qa/gui/src/graphics.rs) · [Native event loop](../../tools/rust-qa/gui/src/native_window.rs) · [Current text and graphics inputs](rw02-gui-dependencies.md)

At `8b071ab` the GUI selected Mailbox for a Vulkan Wayland surface when Mesa llvmpipe advertised support. The integrated selector now queries each selected Vulkan adapter and enables Mailbox on each Wayland surface that offers it. eframe applies the selected mode before painting. Three subsequent native Intel-to-software runs verified restored editing and idle rendering. [Surface configuration](../../tools/rust-qa/gui/src/graphics.rs) and [recovery and idle results](rw02-wayland-recovery.md).

The original isolated evidence and builder are preserved at `27462474116603be88e476ed32a943b4fa1126c7`. The historical replay now reads its exact base GUI, fonts, workspace and build scripts from `6c953e32c0b2710bfe06b19805214946653480af` before applying the frozen overlay. For current integration checks, stage the canonical build with the existing worker, then attach the same independent observers. New integrated Wayland graphics trials use the application's own presentation choice without a Mesa mode override. [Stage the integrated subject](../../tools/rust-qa/graphics/stage_integrated.py)

```sh
python3 tools/rust-qa/gui/build.py --clippy
python3 tools/rust-qa/gui/build.py
python3 tools/rust-qa/performance/build_worker.py --name graphics-current
python3 tools/rust-qa/graphics/stage_integrated.py graphics-current artifacts/rust/performance/subjects/graphics-current
subject=artifacts/rust/graphics/graphics-current/subject
python3 tools/rust-qa/graphics/probe.py --integrated --name current-driver --case driver-loss --driver mesa --backend wayland --subject "$subject"
python3 tools/rust-qa/gui/native.py --backend wayland --binary "$subject/native-gui-assessment" --wayland-ime --monitor-changes
```

### Local integrated observations

The current integrated Linux and Windows performance subjects use one
[reviewed inventory source list](../../tools/rust-qa/performance/worker-inputs.json).
It includes the handle-bound filesystem at `88fd180`. The historical
graphics control still verifies its original worker source digest. A fresh
offline Fedora x64 build matched all thirteen current source hashes and
rejected the older worker at `a66e045`. Under X11 the real Mesa driver-loss
case restored the draft and editor focus, presented four frames after the
next key and processed another file on the same worker. The process exited
successfully after 48 presentations. The native report
`graphics/x11-recovery-current-88fd180/results.json` under `artifacts/rust/`
has SHA-256 `3efbeb0bb9bc915f825c69ff39811bca5f71f39250d8a788465a9e5ff0954aa8`.

The 11 recorded first-party GUI source hashes of release binary `80898c73bf97c9d6622ef837cd5361810b041e5d007a1fe742d32ad7921c1002` match both `417a897` and `8b071ab`. Its text source profile was `68d5585d27f45449e3382a96afc6e17bc37f625cae1ef153fb81c9ffde399f48`. X11 and Wayland independently observed actual logical-device destruction during a GUI pass, renderer replacement, the restored focused filename and a new native key. An absent software ICD exhausted two automatic attempts on each desktop. The worker processed a new file while the tray advertised the failure. Additional X11 controls covered real Intel-to-CPU recovery, a second loss, explicit reactivation, diagnostic rejection on ordinary startup, and propagation of an unrelated panic. The historical overlay replay reproduced the original executable byte for byte. [Local artifact checksums](../../tools/rust-qa/graphics/evidence/integrated-linux-x64.sha256)

Three runs scanning 100,000 synthetic files each passed all eleven pre-established same-host .NET resource thresholds. Startup was 177.910 ms. The full subject tree used 127.355 MiB median RSS both visible and hidden. Idle samples recorded zero CPU ticks, XDamage events and successful Vulkan presents in both states. During the scan, the 95th percentiles for opening and closing were 1.50 and 10.66 ms. The measured GUI, development worker and ordinary resource driver have separate input receipts. [Reference, workload and thresholds](rw02-performance.md)

The same executable passed ordinary four-case lifecycle checks and real Orca speech on X11 and Wayland. On the private GNOME Wayland desktop, IBus Anthy delivered `commit_string("あ")` to the actual focused field with the normal presentation policy, and the surface traversed 120, 240, 150 and 120 scale units per 120. These runs used synthetic inputs and private session services. [Input evidence and monitor transitions](rw02-wayland-input.md)

### Native Close during device loss

The integrated observer can deliver `WM_DELETE_WINDOW` on X11 or Alt+F4
via Mutter's private input session while the ordinary filename editor
has focus. With `--case close-loss`, the first real native root close
destroys the GUI's own Vulkan device in the event handler. The observer
reads the device-loss callback and window intent, checks that the original
surface disappears, and waits for the original worker to inventory a
new file while the editor stays closed. Explicit desktop activation must
then create the replacement. A second key and file change verify the
recovered editor and the original worker. The Windows ARM64 desktop uses
the same [ordered trace reader](../../tools/rust-qa/graphics/close_trace.py)
with the observed HWND. The local x64 test additionally verifies the job
members, original worker identity and GDI transfers.

At `5228e8c`, loss with the editor visible passed on both Fedora x64
desktops. X11 recorded four successful presents during the recovered edit
and Wayland recorded two. Each worker observed another filesystem change
and exited on Quit. In the separate Close trial at `c15b0aa`, X11 retired
window 6291458, stayed closed while worker PID 26 inventoried the new
file, and reopened window 6291463 only after explicit activation. On
Wayland Mutter delivered the native close, the application recorded the
destroyed device and hidden intent, and its worker completed another pass.
Surface 21 remained mapped past the eight-second observation. The result
and failure are retained under `artifacts/rust/graphics/close-loss-{x11,wayland}-c15b0aa/`.
Their respective SHA-256 digests are
`34bdfda6ebb21aa13b91eeadf5e4b2eff7545f8418176d01d41625c926e7ac3a` and
`d4f72ba356bd111759af392dc32cd501d6450d46aede42ab6aadf2e3a3a91e6b`.
[Native fault and ownership](rw02-gui-dependencies.md#native-device-loss-during-a-delivered-root-close) ·
[Linux observation](../../tools/rust-qa/graphics/scenarios.py).

At `1e769b4` the owner event loop dispatched destruction of the closed
Wayland root before the supervisor waited for another Open. Mutter unmapped
surface 21 after Alt+F4. Worker PID 77 inventoried the first new file while
the editor was closed. Only explicit application activation mapped surface
135. The editor restored its focused draft and presented four frames during
the next key. The same worker inventoried a second file and drained on Quit.
On X11 the same executable passed the corresponding trial with windows
6291458 and 6291463 and worker PID 30. Each original log prefix through the
closed interval recorded one device generation and a successful return from
the window loop. Separate visible-loss controls recovered the focused draft
and presented four frames during the next key on each desktop.

All 42 source digests in executable
`85da251c074f57dcf8a032abbc7b55df47e5e8d45a7f2b59f24a24330746320f`'s
receipt matched the commit. The original `results.json` files under
`artifacts/rust/graphics/` have these SHA-256 digests.

| Trial directory | Report SHA-256 |
| --- | --- |
| `close-loss-wayland-retired-01` | `299c0136df3ba6ceee021c85af3947bbeba12b2d2e1052ca086fae8300ffdd3f` |
| `close-loss-x11-retired-01` | `451ed0a74b3cf345c27b493983819439f5732aba8a7b628048b00dea92402b9e` |
| `recover-wayland-retired-01` | `57779c23310fa6489df7245deeae50e1a46991c1f25ad1c13a22cda11a110c43` |
| `recover-x11-retired-01` | `b96b28f133f244c26a0465bd8948f4277d442af9230b5b4763c67a78f98ff205` |

The same executable also passed a Wayland Close during loss of its Intel
Iris Xe logical device. Mutter unmapped surface 21. Worker PID 52 processed
a file before explicit activation and another after reopening. The new
surface 68 rendered on llvmpipe, restored the focused draft and committed
two buffer updates during the next key. This run observed drawing through
Mutter's protocol log. Its report in `close-loss-wayland-intel-retired-01`
has SHA-256 `a2373e600fb42da4b30de107445ccf5247411de0d64b7e79816f550d95d14d59`.

### Controlled submit on native Linux runners

At `8b071ab`, both Azure Linux jobs drew the native GUI on llvmpipe with LLVM 20.1.2. Both missing-driver controls passed including worker progress, native tray feedback, explicit retry and clean shutdown. The x64 Wayland run completed the original controlled submit case and recorded four successful Vulkan presents after the recovered editor accepted a key. The x64 X11 run and both ARM64 display runs terminated by SIGSEGV after wgpu's `Unknown` callback. None of those three reached the device-drain marker or a second renderer. The archives contain process output, window events and the accessible tree. They contain no crashing native stack. [x64 job 136631860365](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44835826452/job/136631860365) · [ARM64 job 136631860438](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44835826452/job/136631860438)

The old interposer let a healthy software driver accept real work and immediately changed the status to `VK_ERROR_DEVICE_LOST`. Vulkan permits the ICD to access submitted command buffers and semaphores until completion. wgpu could therefore start releasing resources while this particular test driver was still executing them. This timing explains a defect in the fault model. A crashing stack or a native rerun is needed to attribute an individual hosted signal to it. The integrated interposer now waits for the same externally synchronized queue to report `VK_SUCCESS` from `vkQueueWaitIdle` before reporting its one-shot error. It leaves the original submission, arguments and rendering intact. The isolated observer requires both successful Vulkan calls and the exact following callback order. A missing completion or callback fails the five-second observation. Ordinary resource runs use the system loader directly. [Scoped interposer](../../tools/rust-qa/graphics/submit_loss.rs) · [Vulkan submit lifetime](https://docs.vulkan.org/refpages/latest/refpages/source/vkQueueSubmit.html) · [Vulkan queue completion](https://docs.vulkan.org/refpages/latest/refpages/source/vkQueueWaitIdle.html)

Fedora x64 recorded the real queue idle after 2,223 µs on X11 and 1,454 µs on Wayland. Both runs then received `Unknown`, created generation two, restored the draft and focus, accepted the next native key, and processed a new file on the original worker. The key produced four and two additional successful Vulkan presents respectively. Independent in-frame `Device::destroy` runs on both desktops delivered `Destroyed` and also recovered the editor. The missing-ICD controls passed on both desktops. The integrated stage and fresh raw observations identify the exact interposer, GUI, worker and runner. The first hosted results above remain bound to the original interposer. [Native case assertions](../../tools/rust-qa/graphics/scenarios.py) · [Local artifact checksums](../../tools/rust-qa/graphics/evidence/integrated-linux-x64.sha256)

### Intel input on a virtual Mutter output

The private Fedora session exposed only its Intel render node and one 1280×900 Mutter virtual monitor. A GStreamer consumer received actual 4,608,000-byte BGRx frames from that monitor through private PipeWire and WirePlumber. The observer matched the monitor connector `Meta-0` to the Wayland output entered by the title-bearing surface. It timestamped every nonempty buffer and each injected key edge. The monitor produced frames on content changes. Its intervals describe recorded content during the experiment. [Monitor observer](../../tools/rust-qa/graphics/monitor_capture.py)

| Initial Intel presentation | Result | Distinct buffer timestamps | Frames during keyboard input | Median interval |
| --- | --- | ---: | ---: | ---: |
| Default, first complete capture | Intel-to-CPU recovery, new key and worker progress | 33 | 13 | 33.514 ms |
| Default, next capture | Last key missing from accessible text | 12 | 10 | 32.858 ms |
| Default, client and main-thread trace | Final key delivered, accessible field remained `rw0` | 12 | 10 | 33.384 ms |
| Diagnostic Mailbox, same trace | Intel-to-CPU recovery, new key and worker progress | 33 | 15 | 33.298 ms |

In the traced default run the client requested `wl_surface#21.frame` at 23:16:56.343011 UTC. The Mesa queue attached a buffer, requested presentation feedback, issued FIFO barriers and committed. The server and client then recorded the final evdev key 3 press and release. Neither trace recorded completion of that outstanding frame callback before the timeout. The accessible filename retained focus. The private main thread's pre-debugger samples after the key showed `epoll_pwait`; the attached stack identified `polling::Poller`, calloop and winit's Wayland event loop. The client disabled its text input about 250 ms after the last frame request. The pinned winit 0.30.13 defers redraw delivery while a requested frame callback is pending. eframe 0.37.0 switches to a logic-only pass after 250 ms. Those paths are consistent with the observations. The trace does not establish why the private compositor ceased completing that surface's frames. [Pinned winit event dispatch](https://docs.rs/crate/winit/0.30.13/source/src/platform_impl/linux/wayland/event_loop/mod.rs) · [Pinned eframe redraw handling](https://github.com/emilk/egui/blob/7c0b40402271e8d40cda69f87cf3c2617c2e4382/crates/eframe/src/native/run.rs)

The standard-mode success and failures occurred with an active consumer on the same virtual output. The diagnostic Mailbox run followed both replacement surfaces on that output and passed on the same GUI. The observations cover a hardware-backed virtual compositor session. A physical monitor and other compositor/driver versions remain open. Hardware presentation at `8b071ab` followed the platform default. The [subsequent Wayland surface policy](rw02-wayland-recovery.md) passed three native recoveries. To repeat the pair, add `--monitor-capture --trace-waits` to an integrated private `recover --driver intel-and-mesa --backend wayland` run and add `--diagnostic-mailbox` only to the control. The optional capture uses GStreamer GI, the PipeWire GStreamer plug-in, `pw-cli`, WirePlumber and gdb. The ordinary CI software cases require none of these optional observers. [Trace and capture evidence](../../tools/rust-qa/graphics/evidence/integrated-linux-x64.sha256)
