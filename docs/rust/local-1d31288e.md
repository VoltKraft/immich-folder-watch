# Windows x64 timing check at 1d31288e

The [editor scheduling change](../status.md#windows-editor-scheduling-after-1e7ddbf0)
used product `1d31288e1a35ca6270e434211a85de1b2122ebbc`, tree
`4ab7212334bf904850b92c496b3f03d26c24d431`, first-parent count 2,850.
The local Linux host rebuilt the ordinary Windows x64 editor and
worker with the existing GNU LLVM recipe. It verified the early Git
selection, four source graphs and 15 combined profile outputs.
Both linker replays and both starter links passed. Two ZIP assemblies
from one compiler pair matched. The offline source kit passed readback
of all 500 entries. This private timing check produced no MSI.

| Record | SHA-256 |
| --- | --- |
| Package | `b64b464156395a99629f5c88d51dc325d11ec8433ee9a4f3a6be43626ad73709` |
| Package receipt | `7a88e3d4b202bf0e4ef21eac4abe8d4c562f8eaf83e7964dd485747bf1a6fdc0` |
| Editor | `7c907a32eed0a70976c1b2377e7bd6502c163707ff1a0fba46df01076a9afba0` |
| Worker | `17d3cfbfe6dcef81d7684bb5f995532f4047bcb8f92ea82e757bb1ed8643b131` |
| Source TAR | `5707833bb322b50f4d2aac5ff19fefc928678ef6e33430eefa20ffbb695191ff` |
| Build verification | `92a0a62e8d7f64d00cdccaf832cbc604cf653e0fdf983649b955234cfe77d5bc` |
| Measurement binding | `ba0829ecc5bbced0d9ed08fe32c73a6bcbef5e1c7871cc6bc30fc711e16117bd` |

## Windows resource comparison

A fresh disconnected guest ran the [ordinary measurement](../../tools/rust-qa/windows-local/desktop-connection/product_budget/README.md)
with the shipping WPF 3.0.4 installation. All eleven observations were
available. Host replay after shutdown and cleanup confirmed one failure.
The limit uses the same session's WPF median. Keep the two
[previous measurements](local-1e7ddbf0.md#windows-resource-comparison)
separate. Exclude this package from acceptance.

| Metric | .NET 3.0.4 | Rust | Limit |
| --- | ---: | ---: | ---: |
| Hidden CPU (% of one core) | 4.448 | 0.104 | 5.449 |
| Hidden presentations per second | 0.000 | 0.000 | 0.067 |
| Hidden working set (MiB) | 126.695 | 71.887 | 139.365 |
| Idle Close, p95 (ms) | 27.590 | 24.114 | 37.591 |
| Idle Open, p95 (ms) | 24.151 | 32.016 | 34.152 |
| Scan Close, p95 (ms) | 19.612 | **34.522** | 29.613 |
| Scan Open, p95 (ms) | 18.008 | 27.148 | 28.009 |
| Startup (ms) | 2129.234 | 325.767 | 2555.081 |
| Visible CPU (% of one core) | 5.067 | 0.103 | 6.081 |
| Visible presentations per second | 0.066 | 0.000 | 0.133 |
| Visible working set (MiB) | 128.918 | 74.176 | 141.810 |

The three Rust scan Close p95 values were 34.5215, 29.4103 and
38.6513 ms. Their median exceeded the limit by 4.9085 ms. An
independent analysis reproduced 265, 282 and 281 qualifying Close
requests. Of these, 57 took longer than the limit. The limit applies
to the median of the three percentiles. The scan trace records file
activity and window transitions. Presentation samples from the
separate idle trace cannot identify a slow scan frame.

| Guest record | SHA-256 |
| --- | --- |
| Native observation | `34d1139ded8a2c80ade8f59a33921dc064d49b4df2d02b87aa0d05cd6e5d3ef9` |
| Installation | `0e563b518f54aa23486924b557d3114b4a93bd6e951c7ecc0638ccdb2fc489dd` |
| Result | `b9d736e3c2ff05afd3c781e9537afc909f15665d4fb88c0a9e794adfd6d39217` |

The [first watcher inventory](../../rust/desktop/src/app.rs) displayed
a spinner until the first full report. Each visible spinner asked egui
for another frame even when no file transfer was active. A unit test
confirmed the zero repaint delay. This is a source of unnecessary
paint requests. Its contribution to the measured latency is unknown.
