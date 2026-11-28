# Ordinary Windows ARM64 editor against WPF

## First resource comparison at 483283e

All eleven resource limits passed on the Windows 11 ARM64 runner in
[run 46179142872, attempt 1](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46179142872).
The runner first measured three trials of the shipping WPF sources at
`19dcbaf63be583c4cf9071302abeb9ccdc2bd3dc` and froze their limits. It then
measured three trials of the ordinary retained Rust editor at
`483283ef29eea22ed3fcfbf9b6fb84e3eb550dbb` on the same four-core host.
Windows reported build 26200, 1024 × 768 pixels, 96 system DPI and a 10 MHz
performance counter.

| Measurement | WPF median | Rust median | Frozen maximum |
| --- | ---: | ---: | ---: |
| Startup (ms) | 776.8161 | 210.1731 | 932.180 |
| Visible idle CPU (% of one core) | 3.3251 | 0 | 4.326 |
| Hidden idle CPU (% of one core) | 3.3246 | 0 | 4.325 |
| Visible working set (MiB) | 134.7539 | 70.0977 | 148.230 |
| Hidden working set (MiB) | 132.9570 | 68.6836 | 146.253 |
| Idle Close p95 (ms) | 3.1308 | 2.7578 | 13.131 |
| Idle Reopen p95 (ms) | 3.4136 | 3.3956 | 13.414 |
| Inventory Close p95 (ms) | 4.2268 | 4.4293 | 14.227 |
| Inventory Reopen p95 (ms) | 5.1248 | 4.4021 | 15.125 |
| Visible idle presentations/s | 0.06650 | 0 | 0.134 |
| Hidden idle presentations/s | 0 | 0 | 0.067 |

The table uses the median of the three trial values for each subject. For
Close and Reopen each trial first takes its own 95th percentile. Each idle
trial observed eight complete timed visibility cycles. Two positive
presentation controls bracketed the idle samples. Each Rust control observed one DXGI presentation.
Each WPF control observed two D3D9 presentations. The visible and hidden
15-second idle intervals counted zero and zero for Rust, one and zero for WPF,
in each trial. Working sets include the processes in the measured job.

Both inventory passes in all six trials completed 100,000 distinct file
operations apiece. Replaying the six decoded, PID-filtered file traces with
the original requests qualifies 1016/1021, 1015/1019 and 1026/1030 WPF
responses during first-pass file activity. Rust qualifies 409/418, 426/435
and 420/429. The retained editor used its original HWND and worker throughout
each Rust inventory trial. The six Rust idle and inventory logs record DX12 on
the Microsoft Basic Render Driver, the `Wait` policy, a Mailbox surface with
maximum frame latency one, and one device generation. The three Rust inventory
workers exited successfully after Quit.

## Archive readback

The [original Actions artifact](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46179142872/artifacts/15278270259)
is 46,040,769 bytes with SHA-256
`4e8712a085565f27f777e269a3f242a4380bd536c7ac30d869b7356ac4963ceb`.
Its measurements are under `windows-performance/native-aarch64-pc-windows-msvc/`.

- `inputs.json` binds the WPF build, benchmark worker and ordinary editor.
  The ARM64 PE under `windows-display-inputs/canonical/` hashes to
  `45658d01f0c7e26ce625400fec23a7715d6de0bcad1bb9451f777467d328896b`.
  Its compiler receipt identifies the retained ordinary ARM64 DX12 profile.
  The performance worker has a separate build receipt in `inputs.json`
  recording SHA-256 `730aaccbfd1cdc073a8bc6fdabec47fe20d637d63c9ae429abd116d5ceda9317`.
- `reference-budget.json` hashes to
  `e88fef3a261c3ba52cea61d838daa562728b6e52bec11c5d214cc4b216ca13a1`.
  The historical [metric rules](../../windows-performance/metrics.py) reproduce
  all eleven frozen maxima from the WPF trials. The job CPU and memory
  samples, idle intervals, visibility durations, six `*-scan-requests.json`
  files and six `*-scan-files.log` files reproduce the resource and response
  summaries. For startup, the archived evidence is the six measured elapsed
  values. For idle presentation, it is the provider identity, interval counts
  and positive-control counts. The source-bound recorder at this revision
  predates exporting their individual startup counter pairs and presentation
  events.
- The inventory timing measures the response of the window to Close and
  Reopen. Physical display scanout during inventory remains open. This run
  also predates recording per-presentation DXGI times during an active scan.

## Native presentation and window clocks at 19bcd33

The second 3+3 comparison passed all eleven limits. It used its own three WPF
trials and rebuilt the ordinary Rust editor at
`19bcd335ba57ca19f64134443d18a57ea698815f`. The runner image, 10 MHz
performance counter, WPF reference revision and reviewed editor sources match
the first comparison. The new ARM64 editor SHA-256 is
`4c2a68521c21be270c5a8de644f962543cb3717a7948bc98ce1055ce734de301`.
The two comparisons have separate compiler receipts and budgets.

| Measurement | WPF median | Rust median | Frozen maximum |
| --- | ---: | ---: | ---: |
| Startup (ms) | 816.0940 | 223.4445 | 979.313 |
| Visible idle CPU (% of one core) | 3.1158 | 0 | 4.116 |
| Hidden idle CPU (% of one core) | 3.7366 | 0 | 4.737 |
| Visible working set (MiB) | 134.3086 | 70.1094 | 147.740 |
| Hidden working set (MiB) | 131.8906 | 68.7500 | 145.080 |
| Idle Close p95 (ms) | 3.1311 | 2.7617 | 13.132 |
| Idle Reopen p95 (ms) | 5.4172 | 5.1829 | 15.418 |
| Inventory Close p95 (ms) | 4.2499 | 5.7743 | 14.250 |
| Inventory Reopen p95 (ms) | 5.2057 | 4.3825 | 15.206 |
| Visible idle presentations/s | 0.06647 | 0 | 0.134 |
| Hidden idle presentations/s | 0 | 0 | 0.067 |

For each of the six starts, the archive identifies the GUI process, creation
time, first visible HWND and both startup counter readings. Each of the six
idle traces reproduces its two calibration results and its visible and hidden
counts. Across the three Rust trials, both deliberate reopens produced one
DXGI presentation each, with zero during either idle interval. WPF produced
two D3D9 presentations per deliberate reopen and one during each visible idle
interval. Both subjects completed two 100,000-file inventories per trial.

| Rust inventory trial | Successful Mailbox calls during measured first pass | Present call p95 (ms) | File-qualified reopens with a complete present after visibility | Visible to first completed present p95 (ms) |
| --- | ---: | ---: | ---: | ---: |
| 1 | 191 | 0.1028 | 174 / 191 | 1.2269 |
| 2 | 191 | 0.0959 | 188 / 191 | 1.5123 |
| 3 | 200 | 0.0882 | 199 / 200 | 1.4004 |

The DXGI traces identify the original GUI PID and a single producing thread
per trial. Each counted call completed successfully with sync interval zero
and without tearing. The stricter reopen count requires a complete present
after the external visibility observation and before the next Close request,
with native file activity near both ends. Of the other 21 reopens, 17 presents
finished before the visibility observation and three spanned it. One final
reopen had no subsequent Close request to bound that interval. The traces
recorded zero presentations during the acknowledged hidden intervals. Physical
display scanout during inventory remains unmeasured.

The [original Actions artifact](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46181261409/artifacts/15278214893)
is 46,050,135 bytes with SHA-256
`a713983de185b051f06c7ff3458724eaf1d4b0d3b374f7dd6504221613f598cc`.
Replay the window clocks and presentations directly from the original ZIP.

```sh
python3 -IB tools/rust-qa/gui/windows-arm64/replay_performance.py original.zip \
  --sha256 a713983de185b051f06c7ff3458724eaf1d4b0d3b374f7dd6504221613f598cc
```
