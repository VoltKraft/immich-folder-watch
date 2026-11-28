# Ordinary Windows ARM64 editor against WPF at 483283e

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
