# Ordinary Windows ARM64 editor inputs

On a native Windows ARM64 runner, run the ordinary GUI compiler after the pinned
toolchain setup. The optional offline flag uses the pre-fetched crate archives.

```powershell
python -B tools/rust-qa/build-gui-probe.py aarch64-pc-windows-msvc --offline
```

Keep `arm64-source.zip`, `build.json`, `graph.json`, `compiler.jsonl`,
`registry-sources.json`, the release PE and its `gui-unit-tests.log` together.
The authenticated Actions ZIP identifies the originals for offline replay.
`gui.windows_build.verify_release_sources` checks those compiler sources and
Cargo units against the checkout of the recorded revision. The build receipt
selects `rendererProfile=ordinary-arm64-dx12`, `windowLifetime=retained` and
records the archive, actual manifest, actual lock and resolution digests under
`retained`.

The compiler starts from the ordinary GUI, including the current activation,
language, focus and device-loss code. It applies the shared Windows retention
patch and the ARM64 surface selection in this directory. Healthy Close hides
the original HWND and stops hidden paints. Open shows that HWND. Confirmed
device loss tears down the failed window and its renderer. The published
eframe 0.37.0 and winit 0.30.13 archives, their patches, original notices and
reconstructed tree hashes are in the nested `eframe-source.zip`. Replacing their
registry locations is the only change to the Cargo lock. The stock ARM64
egui-wgpu renderer comes from the reviewed registry directory. The base GUI
graph contains 154 packages. All feature sets and 361 normal/build dependency
edges match the selected ARM64 resolution in `arm64-source.zip`.

The adapter keeps its normal DX12 selection. Each new generation records the
DX12 wait policy and `MemoryUsage` from the actual descriptors. On a DX12 CPU
adapter the application queries surface capabilities for its HWND. It requests
Mailbox with a maximum frame latency of one only when the adapter advertises
that mode. Unsupported modes and hardware adapters keep the existing surface
configuration. The native observations must bind the device log, its surface
offer and mode selection to that editor.

The earlier ARM64 measurements compare a separate, frozen editor and an
ordinary teardown control. For a new explicit teardown control use
`--comparison-wgpu`; replay archived runs with their recorded checkout and
original archives. See the [same-host native measurements](../../../../docs/rust/rw02-windows-window.md#native-results-at-5efe1f1).

The [ARM64 display workflow](../../../../.github/workflows/rust-windows-arm64-display.yaml)
accepts the manual `compare_resources` input or a `Measure-ARM64-Resources: true`
Git trailer in a push to `rewrite/rust`. The three shipping WPF trials run
before the three ordinary Rust trials on the same runner. Inspect
`windows-performance/native-aarch64-pc-windows-msvc/reference-budget.json`
and `result.json` in the display artifact. Each ordinary trial records its
original HWND and DX12 presentation policy during idle input and two full
100,000-file inventories. The display observers separately exercise native
editing, healthy Close, resource cleanup and restoration of the input desktop.
The [first ordinary ARM64 comparison](performance.md) records the eleven
same-host limits, native controls and the evidence available at `483283e`.

New paired recordings also keep each subject's PID-filtered idle ETW trace,
native startup and window-response counter samples, and the two calibration
intervals. On a CPU surface that selected Mailbox, the scan additionally
records the successful DXGI calls from the original GUI against file activity
in the first inventory. The matching `rust-N-scan-presents.log` and
`rust-N-scan-files.log` use the same performance-counter clock.
