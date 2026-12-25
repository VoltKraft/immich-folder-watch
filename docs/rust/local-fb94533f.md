# Windows x64 checks at fb94533f

The [initial scan label](../status.md#show-the-first-scan-without-continuous-repainting)
was tested with commit `fb94533fff7482d5709aed8e736c2e95787b60e7`, tree
`1c2bc7dde84580b5e53b860dd61c147d674b24d1`, first-parent count 2,852.
The private GNU LLVM build on Linux produced a single x64 compiler
pair. Both ZIP assemblies matched. Both program links replayed and the
two starter links matched. The offline source kit passed readback of
all 500 entries. This run produced no MSI.

| Record | SHA-256 |
| --- | --- |
| Package | `721ae4c0abf6b95f8d094c7a2277585fccd1fe4f29ccf26a5a547f83e785c714` |
| Package receipt | `b4b5f494c498ce81a9c4f4006fdae019789c4fa0b2935802ed72d9834f65da54` |
| Editor | `8ecc943a1bf2703279be5b56decd2d88f2d460d52989ef198107098034c325fd` |
| Worker | `aab216b0775f5f88b8cbcc6df1a47fcee064cb1866b7f1ed58b07887608a9369` |
| Source TAR | `6696de0af046537f9d2675165a8624fe38cf6df650c04637aeb5dfe6f0b6ede2` |
| Build verification | `25b03ab1c8821b47396d9ce530f08869da6104cd217148fb2af3d1c0488d528e` |
| Measurement binding | `e94df4856e8694430e297693972235f9641e2919938be583a498486c18970e5e` |

## Windows resource comparison

A fresh disconnected guest compared the ordinary package with the
installed WPF 3.0.4 application. The [existing observer](../../tools/rust-qa/windows-local/desktop-connection/product_budget/README.md)
measured all eleven limits. Replay confirmed that idle Open failed.
Exclude this package. The previous [scan Close failure](local-1d31288e.md#windows-resource-comparison)
used a different editor and a separate reference session.

| Metric | .NET 3.0.4 | Rust | Limit |
| --- | ---: | ---: | ---: |
| Hidden CPU (% of one core) | 3.627 | 0.311 | 4.628 |
| Hidden presentations per second | 0.000 | 0.000 | 0.067 |
| Hidden working set (MiB) | 126.813 | 71.996 | 139.494 |
| Idle Close, p95 (ms) | 18.250 | 23.115 | 28.251 |
| Idle Open, p95 (ms) | 18.932 | **30.979** | 28.933 |
| Scan Close, p95 (ms) | 33.179 | 39.112 | 43.179 |
| Scan Open, p95 (ms) | 23.166 | 32.118 | 33.167 |
| Startup (ms) | 1125.512 | 439.184 | 1350.615 |
| Visible CPU (% of one core) | 3.620 | 0.207 | 4.620 |
| Visible presentations per second | 0.066 | 0.000 | 0.134 |
| Visible working set (MiB) | 129.543 | 74.387 | 142.498 |

Each trial contributed eight measured Open requests after calibration.
The three Rust idle Open p95 values were 20.8263, 30.9792 and 33.0146 ms.
Four of the 24 requests took longer than 28.933 ms. The median of
the three percentiles exceeded that limit by 2.0462 ms. The observer
records when it detects visibility. Separating delivery, rendering
and observation delays requires additional timing data.

| Record | SHA-256 |
| --- | --- |
| Native observation | `c7c6c17f12ec280cac6c4df13b91c04526ba7aef6006062235f89a2774ef59ef` |
| Installation | `eadd962efa0bf09130a13703c5a1d5da4aadea46bbf6c6f6476bf11c606ea161` |
| Result | `856eb7b403f4e60c95b9da089d8a638d915fdeb81202e12a5c3641d8d48a5ccb` |

## Three Windows desktop checks

The offline Windows x64 guest ran the three checks from a fresh
installation. Each used its own cold copy and passed on its first
attempt. A separate replay of the native receipts verified the package,
observer and results. The guest shut down and the supervisor confirmed
removal of the encrypted disks, keys and scratch directories.

- The [three-profile tray trial](../../tools/rust-qa/prototype/shipping-handover/windows/tray-minimized.md)
  restored the minimized editor with the same window, watcher, draft
  and keyboard focus. Two Restart requests left one replacement watcher.
  Quit from both the editor and Explorer stopped the watcher before
  the pending connection check returned. After closing a visible
  editor, the background launch kept it hidden and the ordinary second
  launch restored the original window.
- On a separate desktop without a tray, the ordinary application
  handled background startup, minimization, reactivation from a second
  process and Quit. The original settings file survived.
- The [graphics check](../../tools/rust-qa/windows-device-recovery/README.md)
  exercised ordinary typing with the original editor. Two separate
  builds of the diagnostic editor matched. They retained the original
  worker. The diagnostic retried on WARP after a refused first request
  and exited with code 1 after two refusals. Removing the device
  returned `0x887A0005` with the window visible and hidden. In both
  cases the callback ran and a second WARP device attached. All five
  cases preserved the configuration.

| Record | SHA-256 |
| --- | --- |
| Device diagnostic | `a49a05dce1d06098764fdb574b2e0ce1563fd2b57a68e94a1d08ac8b11c965bb` |
| Diagnostic compiler receipt | `85dd0533b52c9a93ad45850b2a0ebe1b6665493ea9726c1cfb786a7cc057bf29` |
| Trial binding | `290241776945d7c2ba2a805b8befedcc99b722907982d7e6c9bc68b1a50eb849` |
| Base installation | `1ff97cab5336986a2e08e647c1f5e4ee5286c1e4e9c9102fcf772eaa54c3dd2b` |
| Tray result | `ac7cfeab1ae81836ed6f57ec9b42c3d16fce750c486182d98614f580e124766e` |
| No-tray result | `be74f23287fc087e1a19081051e1a0b8906ae2dd812b9ac986615105aa698c2e` |
| Device result | `b9575464ed6c2ab7d65c1cbff10b4abdbdea443ae2ef9f51980779b84a68d205` |
| Verified replay | `cae7408ec8c99d268b0ccb5516f2d8f0e95ec9ac316310ba26cea82e64956d81` |

The three checks cover this revision only. Keep the full desktop
matrix, performance comparison and MSI acceptance separate.
