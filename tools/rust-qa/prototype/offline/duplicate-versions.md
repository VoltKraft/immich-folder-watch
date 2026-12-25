# Duplicate Cargo versions at 473eca1e

The [private packages](../../../../docs/rust/candidate-artifacts.md#interrupted-backup-publication-at-473eca1e)
use separate [worker](../../../../rust/Cargo.lock) and
[editor](../../../../rust/desktop/Cargo.lock) lockfiles. The eight target and
program combinations produced **39 warnings across 14 crate names** with
`cargo-deny 0.22.3`, development dependencies excluded. Each warning has
at least two parents whose requirements do not overlap. Keeping the current
parents and active dependency edges rules out a lockfile-only consolidation.
Keep the warnings enabled when reviewing subsequent revisions.

| Target | Worker warnings | Editor warnings |
| --- | ---: | ---: |
| Linux x64 | 1 | 12 |
| Linux ARM64 (experimental) | 1 | 12 |
| Windows x64 | 1 | 5 |
| Windows ARM64 (experimental) | 2 | 5 |

## Which parents require separate versions?

Each cell pairs the resolved version with a representative direct parent
and its Cargo requirement. A caret allows changes below the next major
version for these 1.x and later dependencies, or below the next minor
version for the 0.x dependencies shown. An equals sign pins one version.

| Crate | Scope | Older version and parent | Newer version and parent |
| --- | --- | --- | --- |
| `getrandom` | All workers | `0.2.17` ← `ring 0.17.14 ^0.2.10` | `0.4.3` ← `rand 0.10.4 ^0.4.0` |
| `miniz_oxide` | All editors | `0.8.9` ← `png 0.18.1 ^0.8` | `0.9.1` ← `flate2 1.1.11 ^0.9.0` |
| `rustc-hash` | All editors | `1.1.0` ← `naga 30.0.2 ^1.1` | `2.1.3` ← `type-map 0.5.1 ^2` |
| `syn` | All editors | `2.0.119` ← `zerocopy-derive 0.8.63 ^2.0.46` | `3.0.10` ← `bytemuck_derive 1.12.1 ^3` |
| `hashbrown` | All editors | `0.16.1` ← `gpu-allocator 0.28.0 ^0.16.0` | `0.17.1` ← `wgpu 30.0.0 ^0.17` |
| `hashbrown` | Linux editors also require a third version | `0.15.5` ← `petgraph 0.8.3 ^0.15.0` | Both versions above |
| `foldhash` | Linux editors | `0.1.5` ← `hashbrown 0.15.5 ^0.1.2` | `0.2.0` ← `hashbrown 0.16.1 ^0.2.0` |
| `smithay-client-toolkit` | Linux editors | `0.19.2` ← `winit 0.30.13 ^0.19.2` | `0.20.0` ← `smithay-clipboard 0.7.3 ^0.20.0` |
| `calloop-wayland-source` | Linux editors | `0.3.0` ← `smithay-client-toolkit 0.19.2 ^0.3.0` | `0.4.1` ← `smithay-client-toolkit 0.20.0 ^0.4.0` |
| `calloop` | Linux editors | `0.13.0` ← `winit 0.30.13 ^0.13.0` | `0.14.5` ← `smithay-client-toolkit 0.20.0 ^0.14.0` |
| `rustix` | Linux editors | `0.38.44` ← `winit 0.30.13 ^0.38.4` | `1.1.6` ← `calloop 0.14.5 ^1.0.0` |
| `linux-raw-sys` | Linux editors | `0.4.15` ← `rustix 0.38.44 ^0.4.14` | `0.12.1` ← `rustix 1.1.6 ^0.12` |
| `thiserror` | Linux editors | `1.0.69` ← `smithay-client-toolkit 0.19.2 ^1.0.30` | `2.0.21` ← `smithay-client-toolkit 0.20.0 ^2.0.12` |
| `thiserror-impl` | Linux editors | `1.0.69` ← `thiserror 1.0.69 =1.0.69` | `2.0.21` ← `thiserror 2.0.21 =2.0.21` |
| `windows-sys` | Windows editors | `0.52.0` ← `winit 0.30.13 ^0.52.0` | `0.61.2` ← `eframe 0.37.0 ^0.61.2` |
| `windows-sys` | Windows ARM64 worker only | `0.52.0` ← `ring 0.17.14 ^0.52` | `0.61.2` ← `ifw-http 0.0.0 =0.61.2` |

The Linux window and clipboard paths split at `smithay-client-toolkit`.
Updating that pair alone could still leave the direct `winit` requirements on
`calloop` and `rustix`. Both newer `hashbrown` versions already share
`foldhash 0.2.0`. Recheck the `petgraph` edge when that dependency changes.

On Windows, `arboard 3.7.0` and `rustls-platform-verifier 0.7.1` each permit
either observed `windows-sys` version via `>=0.52.0, <0.62.0`. Both resolve
to `0.61.2`. Moving either flexible edge would still leave the conflicting
parents in the table. The `ring` edge applies only to little-endian Windows
AArch64. The x64 worker uses just `0.61.2`.

## Evidence and limits

The preliminary local run is under
`artifacts/rust/prototype/473eca1e0359b33561aef7531243c9dc78895991/local-1213/checks/deny-02/<target>/<role>/`,
where the role is `worker` or `desktop`. For each `duplicate` in
`report.jsonl`, compare `fields.graphs[].Krate` and its immediate parents
with the names and versions in `list.json`. In `metadata.json`, match each
parent's `resolve.nodes[].deps[].pkg` to the child package ID. Match dependency
kind and target to the parent's declaration before reading its `req`.
Count each crate name once per graph, including the three-version Linux case.

The same preliminary policy rejected the BSL-1.0 declarations of
`clipboard-win 5.4.3` and `error-code 3.4.0` in both Windows editors.
The [receipt comparison](cargo-inventory.md) under `checks/deny-05/`
confirmed both notice texts, identical metadata, license lists and
the same warnings. This comparison covers duplicate versions only. It grants no policy
exception and leaves the [notice inventory](notice-inventory.md) and
[RDS-07](../../../../docs/rust-desktop-standard.md#rds-07-dependencies-and-licensing)
review separate. No parent upgrades or changes to product features were tested.
