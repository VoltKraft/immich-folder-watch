# WPF and the ordinary Windows x64 editor on the local console

Use the dedicated Windows Server 2025 VM with its 3072 MiB memory allocation. Compare three launches of the installed 3.0.4 WPF application with three launches of the ordinary Rust desktop executable on the same unlocked console. The inventory worker comes from the tray compiler at the desktop compiler's revision. The eleven metrics and their [predeclared tolerances](../windows-performance/metrics.py) apply to this guest and this run.

## Prepare the original inputs

In a checkout containing the original compiler commits, extract the two native ETW observers into a new directory for the read-only input disc.

```sh
python3 -IB tools/rust-qa/windows-local/performance_guest.py prepare \
  --file-archive artifacts/rust/hosted-msi-interop/45902089309/x64-Rust.zip \
  --present-archive artifacts/rust/hosted-windows-transitions/45979619561/windows-x64.zip \
  --msi artifacts/rust/legacy-installer-inputs/v3.0.4/immich-folder-watch-3.0.4-win-x64.msi \
  --output artifacts/rust/windows-painter-ordinary/performance-observers
```

The preparation verifies the original ZIP against its Actions SHA-256 and hashes its exact executable member. It compares the C++ and header bytes with the historical compiler commits. The receipt identifies both [file observer run 45902089309](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45902089309) and [presentation observer run 45979619561](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45979619561). Use the original x64 MSI with SHA-256 `419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187` and install it on the disposable guest before signing in to the measurement account.

For the ordinary compiler at `f997ee86395308fe1e6916e1b19881809d6282a1`, use desktop artifact `15271069768` and tray artifact `15271208170`. Retain both unmodified ZIPs and their Actions metadata. Include the observer checkout, its Git objects and the compiler commit in the offline source bundle. The new recorder reads the original inventory observer blob at the requested compiler commit and verifies its digest against the authenticated tray ZIP. This identifies the file in the old compiler receipt separately from the local measurement script. [Desktop compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46165263594) · [Tray compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46165263764)

## Run under the standard account

Sign in to the console as `IFW-QA25\ifw-test` with the network disconnected. Exit the installer administrator session first. The product's Local AppData directory and Startup shortcut must be absent, and the shipping application must be stopped. Use a fresh writable output directory outside the test profile. The full scan needs at least 4 GiB free for the sequential ETL and empty media corpus.

```powershell
python -IB tools/rust-qa/windows-local/performance_guest.py run --observers D:\observers --desktop D:\desktop.zip --desktop-sha256 6c231020d3b4174907438b2094829188a7e605ec9958c8ce61c15795d7d9bd45 --tray D:\tray.zip --tray-sha256 a0c30917b512be7689d824c66eace3e5758a31a50c97e1e63dc3acb31134e602 --head f997ee86395308fe1e6916e1b19881809d6282a1 --output C:\ifw-qa\performance-result
```

The observer checks the current token, native architecture, VM, input desktop, MSI registration and installed executable. The WPF process uses the standard account’s genuine Known Folders. The observer creates its settings directory exclusively and pins its identity throughout the run. The Rust worker uses a private directory with its own marker and config. Both subjects point at an exclusive, unserved loopback socket. Cleanup removes owned data and checks the original desktop, settings directory, Startup shortcut and WPF process state.

The WPF medians establish the budget before the first Rust launch. Each idle trial includes two 15-second intervals, two deliberate reopens and eight measured close/reopen pairs. The scan observer follows a single PID across two passes over 100,000 empty files and checks window responses against the observed file operations. The Rust presentation reader verifies each ordinary window generation, its mesh-bearing GDI transfers, calibration intervals and the independent DXGI/D3D9 trace. [GDI reader](../windows-performance/cpu_frames.py) · [Inventory coverage](../windows-inventory/scan.py)

When the verified compiler receipt declares a retained window, the reader follows
the original HWND, UI thread and WARP device across all ten close/reopen pairs.
It checks for full mesh transfers after both calibration reopens and counts
GDI and DXGI/D3D9 calls in the idle intervals. The earlier teardown reader
continues to measure the separately created window and device generations.

Retain the complete output, including `inputs.json`, `etw-admission.json`, the original subject and observer logs, `reference-budget.json` and `result.json`. A standard token that receives `START_ERROR 5` keeps its existing privileges. When file ETW is unavailable the two scan limits stay open. When presentation ETW is unavailable the two present rates stay open. Startup, job CPU, working set and idle window responses can still qualify. A metric enters the comparison only with measurements from all three trials on each side. `within-limits` returns zero. A partial result or a measured limit violation returns one and identifies each affected metric.

## Retained ordinary x64 editor at 4176ed7

The ordinary x64 editor at `4176ed7` met all eleven limits on the
3072 MiB Windows Server 2025 guest. The installed 3.0.4 WPF application ran first
in three fresh processes. The `1e9722f` observer froze their medians and
limits before the first of three Rust launches. Each subject completed two
100,000-file inventories per run. The Rust trials retained one HWND and one
WARP device across all ten idle close/reopen pairs. Their deliberate reopens
produced 6/3, 3/3 and 3/1 full mesh transfers during calibration.

| Metric | WPF median | Rust median | WPF-derived maximum |
| --- | ---: | ---: | ---: |
| Startup to first visible window, ms | 1387.50 | 509.63 | 1665.006 |
| Visible CPU, % of one core | 3.31 | 0.00 | 4.312 |
| Hidden CPU, % of one core | 4.45 | 0.00 | 5.447 |
| Visible job working set, MiB | 129.04 | 55.13 | 141.948 |
| Hidden job working set, MiB | 127.09 | 53.99 | 139.795 |
| Idle close p95, ms | 10.89 | 18.19 | 20.886 |
| Idle reopen p95, ms | 8.38 | 10.73 | 18.378 |
| Scan close p95, ms | 33.21 | 16.53 | 43.207 |
| Scan reopen p95, ms | 17.47 | 18.32 | 27.467 |
| Visible presentation calls/s | 0.0662 | 0 | 0.133 |
| Hidden presentation calls/s | 0 | 0 | 0.067 |

Both programs ran as the standard test user. The guest recorded both startup
counter values, the PID, process creation time, HWND and all twenty idle
requests per process. The original 39-file guest ZIP is
`artifacts/rust/local-windows-server-2025-x64/20261128/retained-performance-4176ed7/attempt-1/original-guest.zip`,
SHA-256 `bc46e722182f894764afc6c5ddea3dd71354b29d27e8826b0f30110f63b03108`.
The desktop executable has SHA-256
`702deec4939a6536aa2da171d43bc862ceb4ef4085e72d91b8fc18c1475a30c7`.
[Desktop compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46169631057/artifacts/15273202690) ·
[Inventory worker and wgpu control](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46169630895/artifacts/15273682385).

## Retained ordinary x64 editor at 6eb3a12

The local Server 2025 x64 guest repeated all three installed WPF trials
and all three Rust trials at `6eb3a12`. Each completed both 100,000-file
passes. All eleven Rust medians met the limits derived from the preceding
WPF runs. Visible working set was 57.53 MiB (limit 142.96 MiB). Idle and
scan reopen p95 were 18.64 and 19.28 ms (limits 22.22 and 29.31 ms).
Visible and hidden idle CPU and presentation rates were zero.

The three Rust scans had 342, 241 and 244 file-qualified reopens bounded
by another Close. All 827 intervals included a full GDI mesh transfer.
In 826 intervals a transfer also met the independent file-activity
condition at both the start and the finish of the transfer.
In the remaining interval the observer saw HWND 983654 become visible
6.77 ms after the request. Frames 498, 499 and 500 each flushed the full
640 × 400 client before the next Close at 148.85 ms. Their timestamps
fell outside the observer's 500 ms tolerance for nearby file events.
Among transfers meeting the file-activity condition, request-to-flush
p95 was 21.16, 17.24 and 16.91 ms.

The original 39-member guest ZIP at
`artifacts/rust/local-windows-server-2025-x64/20261128/entrypoints-6eb3a12/perf/attempt-1/original-guest.zip`
has SHA-256 `cfb750b09b7aa17a0a0525cb584face2630912ce518f535e40ef0e996b83722d`.
Independent replay with the archived GUI and worker reproduced all eleven
decisions, both passes per trial and the individual transfer intervals.
The adjacent `root-verified.json` has SHA-256
`3833156da52474be4b1dc9fe78e490e7294437139d9df806a2ea58dad4f3ba1a`.
[Native GUI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46173698080/artifacts/15274578118) ·
[Worker and recorder](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46173698046/artifacts/15275291276).

## Retained ordinary x64 editor at 8357fe7

On the 3072 MiB local Server 2025 guest, three installed WPF trials fixed the
limits before the three ordinary Rust trials. Eight limits passed. Idle reopen
p95 was 18.6807 ms against a 17.603 ms limit. The visible and hidden idle
presentation rates had no qualified value.

| Metric | Rust median | Same-host limit |
| --- | ---: | ---: |
| Startup, ms | 286.68 | 1972.10 |
| Visible / hidden working set, MiB | 57.36 / 56.20 | 143.08 / 140.31 |
| Idle close / reopen p95, ms | 10.66 / 18.68 | 19.37 / 17.60 |
| Scan close / reopen p95, ms | 14.18 / 20.91 | 45.80 / 29.51 |

Each of the six subjects completed both 100,000-file passes. The three Rust
scans recorded 308, 255 and 235 bounded reopens. All 798 contained three
complete editor transfers that also satisfied the file-activity timing check.
The two deliberate calibration reopens in each Rust trial each produced
three full frames. All three frames in the first control followed the
observer's visible-window response. In the second control the final transfer
ended 0.20, 0.72 and 0.14 ms before that response in trials one, two and three.
The recorder requires a full frame after independently observing visibility
in both controls. The successful ETW traces and zero GDI transfers in the idle
intervals alone do not qualify the two missing rates.

The original 39-file `dispatch-8357fe7/perf/attempt-1/original-guest.zip`
has SHA-256 `39c91a2376f6babc26d622879c2934b71d85a7b13fb654b8a70f47f93bbeccc1`.
The independent `root-verified.json` has SHA-256
`39bded4d64f9848c58d823b8dba62c8f4df8b3f5b49db60c510cfa89cb12af0c`.
[Ordinary GUI compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46176299757/artifacts/15276036908) ·
[Worker and recorder](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46176299691/artifacts/15276495985).

### Direct observation of the same HWND during the two calibration reopens

Observer `1b64f3e` takes a second visibility reading during each deliberate
Rust calibration. A separate thread first checks that the retained top-level
HWND is hidden. It then samples `IsWindowVisible` until the call returns true.
The observer verifies the HWND's owning PID, UI thread and root before and
after the change. It records both endpoints of each native call on the
performance-counter clock. A complete mesh-bearing GDI transfer must start
after either the positive call returned or the independent enumeration
confirmed the visible editor. The eight timed close/reopen pairs continue
to use the original enumeration. [Visibility sampler](../windows-performance/calibration_visibility.py)

In a separate native calibration on the original `8357fe7` executable, HWND
`262704` belonged to GUI PID 732 and UI thread 2264. Two threads of observer
PID 1068 saw it become visible 6.4203 and 7.5763 ms before the corresponding
enumerations returned. Three complete mesh-bearing transfers followed each
direct reading. The original guest ZIP has SHA-256
`79efa0781c6fa46905b2903d2e7b8ffc8d8aec89823bdd1032a9a12c9d79c4da`.

The subsequent single comparison on a 3072 MiB Server 2025 VM completed
three WPF and three Rust trials. All eleven metrics met the limits calculated
from that run's WPF reference. Each application completed both 100,000-file
passes in each scan. Across the six Rust calibration reopens the direct
visible reading preceded enumeration by 4.8321 to 11.7507 ms. Three
complete editor transfers followed the direct reading in every control.

| Metric | Rust median | Same-run WPF limit |
| --- | ---: | ---: |
| Startup, ms | 261.34 | 1627.18 |
| Visible / hidden CPU, % of one core | 0 / 0 | 5.140 / 5.554 |
| Visible / hidden working set, MiB | 57.30 / 56.20 | 143.57 / 140.86 |
| Idle close / reopen p95, ms | 14.6602 / 12.5284 | 18.221 / 18.683 |
| Scan close / reopen p95, ms | 10.9266 / 16.3746 | 35.259 / 25.943 |
| Visible / hidden presentations per second | 0 / 0 | 0.133 / 0.067 |

The original 39-file `direct-calibration-8357fe7/perf/attempt-1/original-guest.zip`
has SHA-256 `423e59dfa60306a541b0e7bf6bfc15a13fe226c4d1ae25077f363ae12f10c57d`.
The detached replay of all six trials produced `host-verified.json`,
SHA-256 `150fad8281237e692c66dd091cdbf59c8eb50b8cdc516770717e85b6105b8486`.
The earlier comparison on the same executable recorded an idle reopen p95
of 18.6807 ms against its independently frozen 17.603 ms limit.

## Ordinary x64 result at f997ee8

### Complete repeat with the file observer

The same standard user repeated all six trials after the guest administrator
enabled the Kernel-File provider for that synthetic user's SID. Both
PID-filtered observers completed. Each WPF and Rust run completed two verified
passes over 100,000 files. The three Rust scans yielded 174, 123 and 124
window responses during confirmed file activity. The benchmark froze the WPF
limits before starting Rust.

| Metric | WPF median | Rust median | Maximum | Result |
| --- | ---: | ---: | ---: | --- |
| Startup to first visible window, ms | 1393.28 | 412.48 | 1671.94 | Pass |
| Visible CPU, % of one core | 4.86 | 0.00 | 5.86 | Pass |
| Hidden CPU, % of one core | 8.99 | 0.00 | 10.79 | Pass |
| Visible job working set, MiB | 129.06 | 183.80 | 141.97 | Exceeded |
| Hidden job working set, MiB | 126.79 | 38.14 | 139.46 | Pass |
| Idle close p95, ms | 12.24 | 25.28 | 22.24 | Exceeded |
| Idle reopen p95, ms | 16.22 | 228.25 | 26.22 | Exceeded |
| Scan close p95, ms | 35.63 | 23.78 | 45.63 | Pass |
| Scan reopen p95, ms | 20.92 | 363.67 | 30.92 | Exceeded |
| Visible presentation calls/s | 0.0662 | 0 | 0.133 | Pass |
| Hidden presentation calls/s | 0 | 0 | 0.067 | Pass |

The original 39-member ZIP is
`artifacts/rust/local-windows-server-2025-x64/20261128/ordinary-performance-01/attempt-2/original-guest.zip`,
SHA-256 `89a4821825555c1a5b38e919363c45be23754805f1029151dea4a44a6288ac19`.
The independent readback compared all returned members and reproduced the
eleven decisions, including both application and file-observer clocks,
job samples, GDI controls and the frozen WPF reference. Its output is
`artifacts/rust/windows-painter-ordinary/performance-readback/attempt-2.json`,
SHA-256 `f2fd9394acfe6074619e7d91331d4a604fc72b5caacb51ffe52c7f7c1cfc2b46`.
The WPF startup check uses three reported durations. Only the Rust subject in
this observer version also retained both startup counter values.

### First run with partial ETW access

On the 3072 MiB Server 2025 guest, the `bcd26da` observer ran the installed 3.0.4 WPF application three times, froze the reference budget, then ran the ordinary Rust executable three times. Seven limits passed and two were exceeded. The original standard account received Windows error 5 starting both traces. With membership in the guest's Performance Log Users group, the same non-elevated account could record DXGI/D3D9. The Kernel-File provider still refused activation. These six trials therefore have no measured scan limits. [Microsoft's ETW session permissions](https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-starttracew).

| Metric | Installed WPF | Ordinary Rust | WPF-derived maximum |
| --- | ---: | ---: | ---: |
| Startup to first visible window, ms | 1,855.74 | 286.29 | 2,226.89 |
| Visible job working set, MiB | 129.94 | 186.06 | 142.94 |
| Hidden job working set, MiB | 127.68 | 40.60 | 140.45 |
| Idle close p95, ms | 10.39 | 13.26 | 20.39 |
| Idle reopen p95, ms | 8.22 | 190.14 | 18.22 |

Rust used zero core-percent and recorded zero presentation calls in the visible and hidden idle intervals. Each Rust run created eleven window/device generations. Both deliberate calibration reopens in each run produced five full editor frames. The GUI alone used over 172 MiB while visible in every trial. The reopen measurement runs from the request to the first visible new window. It includes all activity between those observations.

The original 21-file ZIP in `artifacts/rust/local-windows-server-2025-x64/20261128/ordinary-performance-01/attempt-1/original-guest.zip` has SHA-256 `f23508b1e148e4e3ab5adf94cb758e6121fb31624a7e29643ec8e044e4fa23b1`. Independent readback matched every file, the original WPF budget (`ae850a26c18b6ad84238f7cd89704079f7061150355b0e8717adc618804d7274`), the six idle observations, job samples and individual visibility intervals. The WPF startup median uses three recorded durations. The Rust records also retain their individual start/end counter samples. [Original ordinary executable](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46165263594/artifacts/15271069768) · [Original inventory worker](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46165263764/artifacts/15271208170).

## Replay the returned guest archive

Supply the original guest ZIP, both original compiler ZIPs and their independently
recorded SHA-256 digests. The replay reads the guest ZIP one member at a time.
It verifies the images and compiler receipts with the observer's recorded Git
revision in a temporary local checkout. Both revisions must be ancestors of the
checkout running the replay. Use `--observer` to require a specific recorded
observer revision.

```sh
python3 -IB tools/rust-qa/windows-local/performance_replay.py \
  --guest "$GUEST_ZIP" --guest-sha256 "$GUEST_SHA256" \
  --desktop "$DESKTOP_ZIP" --desktop-sha256 "$DESKTOP_SHA256" \
  --tray "$TRAY_ZIP" --tray-sha256 "$TRAY_SHA256" \
  --head "$COMPILER_COMMIT" --observer "$OBSERVER_COMMIT" --output replay.json
```

The report recomputes the sealed WPF limits and the paired Rust results and
identifies any unavailable measurement per trial. For a completed active scan
it checks both inventory passes against the original decoded PID-bound file
events and actual window requests. The fixture records the native ETL digest
and byte count before cleanup. Historical WPF trials recorded elapsed startup
and individual visibility durations. The newer observer also supplies their
original QPC endpoints, GUI creation time and HWND for independent replay.

### Full editor transfers during an active scan

For the Rust runs, `trials.rust-N.observations.scan.meshDelivery` joins the
HWND returned on reopen to full-height GDI transfers containing triangles on
that same process and window. A transfer must finish before the next close
request. Both endpoints of the request and of the transfer must coincide with
file activity in the original worker's first pass. The readback times the
first full GDI flush after the reopen request when that flush has file
evidence. A second value times the first full transfer starting after the
independent observer has seen the window. The scan records the renderer's
thread and surface dimensions.
Independent measurements of client dimensions, UI thread ownership, physical
pixels and WPF frame delivery during the scan would require additional
observations.

In the complete `f997ee8` run, all 87, 61 and 62 eligible reopens had a full
transfer before the next close, with 435, 305 and 310 full transfers across
their intervals. The request-to-first-flush p95 was 355.92, 373.70 and
390.75 ms. In six of the 210 reopens the first transfer began before the
observer reported the HWND visible. The installed WPF window became visible
at p95 values of 20.90, 28.36 and 20.92 ms. The sealed comparison uses those
window timings. [Window and renderer clocks](performance_scan_frames.py)

With the retained window at `4176ed7`, the three Rust scans recorded 290,
213 and 225 file-qualified reopens. Two final reopens had no following
close. Each of the other 726 had a full mesh transfer before the next close.

| Scan trial | Reopens with a following close | Full transfers | Request to first flush, p95 | Reopens with a full transfer starting after observed visibility | Request to that flush, p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 289 | 1,136 | 15.60 ms | 267 | 32.66 ms |
| 2 | 213 | 639 | 14.18 ms | 107 | 18.00 ms |
| 3 | 224 | 893 | 13.94 ms | 217 | 31.75 ms |

The first transfer began before the visibility poll on 203, 172 and 162
reopens. Each process kept one device and reported its transfers on one UI
thread with a 640 × 400 surface. The installed WPF reference's request to
observed visibility took 17.22, 17.99 and 17.47 ms at p95. The original
39-member guest ZIP has SHA-256
`bc46e722182f894764afc6c5ddea3dd71354b29d27e8826b0f30110f63b03108`.
The full replay with all individual window intervals is
`artifacts/rust/windows-painter-ordinary/performance-readback/retained-4176ed7.json`,
SHA-256 `2f2954078e6d2efb32c0a77f8bf5585cf29de5ac546c922f2cb8375ffec97da7`.
