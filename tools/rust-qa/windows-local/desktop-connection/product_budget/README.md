# Measure the packaged Windows x64 editor

Follow the [local VM precautions](../../README.md) before running the
[fresh desktop supervisor](../README.md). Use a new, offline Server 2025
guest for each comparison. The input pair is the ordinary Windows x64
package and its authenticated repeat-build receipt.

~~~sh
python3 -IB tools/rust-qa/windows-local/desktop-connection/install.py \
  "$WINDOWS_ISO" "$PYTHON_ZIP" "$PACKAGE" "$RECEIPT" "$NEW_OUTPUT" \
  --trial product-budget --storage encrypted-local --guest-ram-mib 3072 \
  --msi artifacts/rust/legacy-installer-inputs/v3.0.4/immich-folder-watch-3.0.4-win-x64.msi
~~~

Staging reruns the [original ETW input verification](../../performance.md)
on the two archived Actions ZIPs in the documented locations. It requires the
historical compiler commits locally. The supervisor installs the original
shipping MSI before the standard user's first login. The observer checks
the registered WPF version and executable, the unlocked console and the
packaged editor and worker. Each launch uses a new private uploadNew profile
and an exclusive, unserved loopback port. Idle launches watch an empty
directory. Scan launches watch a shared corpus of synthetic JPEG names.
The installed application uses its real Known Folders only while the observer
owns the newly created data directory.

Each subject runs three idle and three scan trials. The recorded WPF medians and
[original tolerances](../../../windows-performance/metrics.py) are frozen
before the first Rust launch. Both applications receive WM_CLOSE and their
native Open signal. The observer records the first visible window, two
calibration reopens, visible and hidden job samples over 15 seconds each,
and eight timed close/reopen pairs. After sampling it terminates the owned
process tree and checks for surviving processes. This trial does not measure
Quit or persistence.

For both Rust measurements wait for a single direct worker child of
the editor in the measured job after the watcher logs startup. More
than one matching child can exist during startup. Retry within the
original readiness deadline and reject a persistent ambiguity. Keep
the first visible window timestamp from before this wait. The idle
and scan checks retain the selected process handle throughout sampling.

After each idle and scan trial wait one second after the process has
exited and its job has drained. This gives pending file closes time to
finish before the first cleanup lookup. The delay applies to both
products outside the measurements. A sharing violation on that first
lookup still fails the run.

The WPF profile and the shared scratch
area use the same [held-directory cleanup](../../../windows-performance/native.py).
The observer allows up to five seconds per held entry for Win32 error
145 on an empty directory or error 5 on a regular file. It checks the
volume, file ID and type again before each retry on the original handle.
It never reopens a name, changes permissions or removes a new child on
retry. Inspect `cleanupWaits` for the initial error and the outcome.
If cleanup fails, the report retains any preceding measurement error.

Between measurements, require the same unlocked console and an empty
subject list. After the owned job drains, allow up to five seconds
for its PID and image to disappear from Toolhelp snapshots and record
`processWaits`. A different subject or a changed console fails the
comparison immediately. Check the original user's activation state
again before launching any subject.

The supervisor retains the COM1 evidence in `native-com1-result.json`.
The host recomputes the comparison using the recorded clocks and job
samples. Presentation rates require both PID-filtered ETW calibration
reopens. Direct ETW admission under the original user token is recorded
separately. The [ETW controller](etw-controller.md) records the specified
process from its own session. Both applications and the decoder run under
the standard test account.
A partial comparison or measured excess makes the supervisor fail after
normal shutdown.

Allow up to 240 minutes for setup and the complete guest run. An outer
supervisor can use `RuntimeMaxSec=250min` to leave shutdown margin. The
200-minute observer limit covers six idle runs, six two-pass recordings,
three Rust baselines, decoding and removal of the shared corpus. These
ceilings apply only to `product-budget`. They do not set sample duration.

## Diagnose DX12 presentation latency

For a separate diagnostic run, prefix the supervisor command above with
`IFW_QA_DX12_VISUAL=1`. Use a fresh guest and a different output directory.
The host records the digest of `product_budget/dx12-visual.diagnostic`.
The observer supplies `WGPU_DX12_PRESENTATION_SYSTEM=Visual` only when
launching the packaged Rust editor. It leaves the WPF and profile setup
commands unchanged. The result carries the requested override in
`diagnostic`. The PE hashes and measured limits still come from the normal
comparison. Keep the unmodified run alongside it.

To isolate the wait before acquiring another swapchain image, use a second
fresh guest with `IFW_QA_DX12_VISUAL=dont-wait`. This retains the Visual
setting and adds `WGPU_DX12_USE_FRAME_LATENCY_WAITABLE_OBJECT=DontWait`.
The two variants have distinct marker hashes. Compare their first successful
Present after Open as well as all eleven measurements. The second setting
does not guarantee a nonblocking Present.

The host checks the marker, replays the clocks and samples and rejects a
diagnostic run for qualification even if every metric passes. Check the
diagnostic message after normal shutdown. The idle trace records successful
Present events. Those events cannot identify the DXGI swapchain type.
The scan trace measures file operations and window transitions.

## Active scan coverage

The [historical file observer](../../../windows-inventory/file-observer.cpp)
assigns each file open to the last completed enumeration of its directory.
The [development workload](../../../performance/worker/src/main.rs)
collects every name before opening files. The [packaged watcher](../../../../../rust/apps/immich-folder-watch/src/upload_worker.rs)
opens each selected file from inside the directory callback. On
[Windows](../../../../../rust/crates/safe-fs/src/windows.rs) that callback
runs before the query returning the end-of-directory status.

For WPF, the controller attaches before resuming the suspended GUI. Two
reconciliation log entries bound its two inventories. For Rust, the
observer waits for a quiet interval after the initial uploadNew baseline
and records the next two periodic passes by the original worker. Process
I/O counters select recording boundaries. The ETL proves coverage.

The [WPF worker](../../../../../src/ImmichFolderWatch.Core/Services/FolderWatchWorker.cs)
calls `ReconcileExistingFilesAsync` twice on startup, with a remote pull
between the calls. The [original reader](../../../windows-inventory/scan.py)
counts complete lines ending in
`: Persistent reconciliation for uploadNew queued 0 changed file(s) from <media>.`
for the exact synthetic directory. A failed initial scan invalidates the run.
Use the original independent 480-second allowance for each inventory, also
for the preliminary Rust baseline. Keep the 16,000-response ceiling and
the 25 ms delay after each response. These limits do not alter the WPF
medians or the Rust budget.

The earlier `win-budget-04` report on `77569b9f` ended in
`wpf-0-scan` during the first inventory. It retained the first idle
sample and no scan metric. Its 120-second observation loop did not save
the log counts or distinguish a deadline from the response cap. For a
failed observation, inspect `observationFailure` under the affected
trial's `scan` for the request count, QPC tick, process operations and
WPF marker counts. When the original recorder can finish, `diagnosticTrace`
also shows partial file counts per sweep. These diagnostics cannot qualify
a scan. The report excludes raw application logs.

The [streaming decoder](../../../windows-inventory/StreamDecoder.cs)
compiles with the guest's x64 .NET Framework compiler and first checks its
own positive and negative fixtures. It reads the completed Rust ETL and
binds each successful file lease to the active directory cursor. Its D
record marks the first data batch and E marks the final end-of-directory
status. Both sweeps need all 100 directories and 100,000 distinct successful
file leases, without loss, ambiguity or overlap. The original decoder must
report exactly the 100,000 first-pass ordering differences on Rust and none
on WPF. The two readers must agree on native create and operation counts.

The host replays the losslessly compressed ledgers and QPC requests through
the [original coverage check](../../../windows-inventory/scan.py). At least
five responses in each direction must begin and end during the first pass
with file activity within the original half-second bound. The report retains
the trace digest and byte count. The controller removes each raw ETL before
starting the next recording. An unavailable or unqualified scan leaves its
metrics open.

Run the portable evidence tests without a guest. The decoder self-test
uses the local .NET 10 SDK when available.

~~~sh
python3 -IB tools/rust-qa/windows-local/desktop-connection/product_budget/test_observer.py
python3 -IB tools/rust-qa/windows-local/desktop-connection/product_budget/test_scan.py
~~~
