# Ordinary Windows x64 CPU painting on the local guest

Use the original **desktop** ZIP `rust-gui-windows-x64-<revision>` and the original **tray** ZIP `rust-tray-windows-x64-<revision>` from the same checkout. Record both SHA-256 digests from Actions. On the unlocked `IFW-QA25\ifw-test` console of the offline 3072 MiB Windows Server 2025 VM, use their common compiler revision for `$revision` and run the observer from a clean checkout:

```powershell
python -B tools/rust-qa/windows-local/cpu_painter_guest.py --desktop D:\desktop.zip --desktop-sha256 $desktopDigest --tray D:\tray.zip --tray-sha256 $trayDigest --head $revision --output C:\QA\cpu-result
```

The two compiler workflows watch the same build inputs. A change limited to the guest observer can use the existing pair. The guest records its own checkout revision and checks its observer files against that revision. It checks the GUI and worker inputs against the original compiler receipts before either process starts. Replay uses the checkout that recorded the trial.

Each GUI starts with no arguments on its own private input desktop. The tray compiler supplies the inventory worker for both trials and its explicitly marked wgpu comparison GUI for the first. The ordinary GUI comes from the separate desktop ZIP, alongside its original compiler stream, `cpu-source.zip` and `cpu-graph.json`. Both use the existing synthetic profile, two inventory passes and the test harness's DX12 shader compiler setting. Adapter and painter selection run inside the application.

The observer edits the visible German filename twice on the same native HWND and captures only the filename field. It checks the original UI Automation values and the changed screen pixels at a stationary location. In the ordinary x64 process, each edit must overlap a complete, flushed GDI transfer for actual editor meshes on the observed window and thread. Both processes must report the DX12 Microsoft Basic Render Driver. The wgpu comparison must emit zero CPU/GDI frame records. The ordinary **Beenden** button must stop the original worker and GUI while the input pipe stays open. Each supervisor restores the original console and checks cleanup.

Retain both original ZIPs, their Actions metadata and the entire guest output including the PNGs and logs. Append `--replay` to the command against that output to verify it again. The [three-trial WPF budget and device-recovery results](../../../docs/rust/rw02-windows-window.md#warp-device-recovery-on-windows-x64-at-483f053) belong to the separately compiled, historical CPU executable at `483f053`.

## Native tests and filename edits at 8357fe7

All **37 tests** passed on Windows Server 2025 x64. The original five executable
logs report 12 Windows tray tests, two foreground-request tests, four launcher
delivery tests and 19 tests across the two GUI executables. Each log matched
its guest receipt, with zero failures, ignored or filtered tests.
[Original test kit](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46176299757/artifacts/15276011731).

| Private input desktop | Editor HWND | Complete GDI transfers | During first / second edit | Changed field pixels |
| --- | ---: | ---: | ---: | ---: |
| Ordinary retained x64 editor | 524772 | 157 | 96 / 44 | 177 |
| Stock wgpu control | 852360 | 0 | 0 / 0 | 177 |

Both used the DX12 Microsoft Basic Render Driver. Each ordinary-editor transfer
contained meshes and flushed all 400 rows of the 640-pixel-wide frame. Each
**Beenden** action closed the original GUI and worker, and both supervisors
restored the Default input desktop. Detached replay used the original 39-file
guest ZIP at `artifacts/rust/local-windows-server-2025-x64/20261128/dispatch-8357fe7/original-guest.zip`,
SHA-256 `bcf2ebfd93895ec9fd061048cf5763808ee04d63e8129e319a025c725eaf1cca`.
The test kit SHA-256 is `c4fd7f4c2e01ca74e02ba2ffe8c963680450495fd534159dab4de63209bc3abe`.
[Desktop and worker compiler archives for these trials](activation.md#four-activation-routes-at-8357fe7).

## Retained ordinary editor at 4176ed7

On the 3072 MiB guest, all **35 native tests** passed in five executables.
The same compiler supplied the ordinary editor for both the resource comparison
and the physical filename edits. On WARP, the ordinary editor completed 147
full mesh-bearing GDI transfers, including 94 and 39 during the two edits.
The original field images differed in 177 pixels. The stock wgpu control
changed 209 pixels and emitted zero CPU/GDI transfers. On both desktops, the
ordinary **Beenden** button drained the worker and closed the GUI. Detached
replay verified both private desktops and the return to the original console.

The guest ZIP is `artifacts/rust/local-windows-server-2025-x64/20261128/retained-cpu-4176ed7/original-guest.zip`,
SHA-256 `0543cee75a06702a98590cd71991ce3e36be2155d5b0250c9ba5701cc4fa94ea`.
[Ordinary desktop compiler](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46169631057/artifacts/15273202690) ·
[Five native test executables](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46169631057/artifacts/15272893428) ·
[Same-host WPF measurements](performance.md#retained-ordinary-x64-editor-at-4176ed7).

## Local Windows Server 2025 result at f997ee8

The standard account ran both original x64 executables at `f997ee86395308fe1e6916e1b19881809d6282a1`. QEMU reported 3072 MiB and zero hot-plugged memory. The console trials ran without a network adapter. The five test executables passed 32 tests. The guest's original unit-test output ZIP has SHA-256 `0f144c7c1f915ff1ae9091b88e7b92c751bacb565eabf1ba1240926dcc9cc460`. [Original test kit](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46165263594/artifacts/15272060474).

| Observed on the private input desktop | Ordinary x64 editor | Stock wgpu control |
| --- | --- | --- |
| Native GUI SHA-256 | `d72dd266af384e783d20d70bdfb3086efc5c985f9f824f152e32593f3948ae52` | `7020402666a44108e5b6b80981e0de8e957c1e3aff69713d6f73a498991877ff` |
| Adapter | DX12 Microsoft Basic Render Driver | DX12 Microsoft Basic Render Driver |
| Complete CPU/GDI frame transfers | 146, with all 400 rows flushed for each 640-pixel-wide frame | 0 |
| Complete transfers during the two edits | 94 and 34 | 0 and 0 |
| Changed pixels in the filename field | 177 | 209 |

On both desktops the German **Beenden** action drained the original worker and closed the GUI. Offline replay matched the supervisor's observer PID, the console session, the two window images and all three desktop-restoration flags. The original 39-file guest ZIP is `artifacts/rust/local-windows-server-2025-x64/20261128/ordinary-cpu-01/original-guest.zip`, SHA-256 `7f799f2bf7c76bd64ddb01d03e141b8ca261924e6f8409fc6c97259596f57615`. The desktop and tray input ZIP digests were `6c231020d3b4174907438b2094829188a7e605ec9958c8ce61c15795d7d9bd45` and `a0c30917b512be7689d824c66eace3e5758a31a50c97e1e63dc3acb31134e602`. [Original ordinary GUI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46165263594/artifacts/15271069768) · [Original control and worker](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46165263764/artifacts/15271208170).
