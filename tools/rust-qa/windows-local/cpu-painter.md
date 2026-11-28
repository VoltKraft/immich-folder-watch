# Ordinary Windows x64 CPU painting on the local guest

Use the original **desktop** ZIP `rust-gui-windows-x64-<revision>` and the original **tray** ZIP `rust-tray-windows-x64-<revision>` from the same checkout. Record both SHA-256 digests from Actions. On the unlocked `IFW-QA25\ifw-test` console of the offline 3072 MiB Windows Server 2025 VM, use their common compiler revision for `$revision` and run the observer from a clean checkout:

```powershell
python -B tools/rust-qa/windows-local/cpu_painter_guest.py --desktop D:\desktop.zip --desktop-sha256 $desktopDigest --tray D:\tray.zip --tray-sha256 $trayDigest --head $revision --output C:\QA\cpu-result
```

The two compiler workflows watch the same build inputs. A change limited to the guest observer can use the existing pair. The guest records its own checkout revision and checks its observer files against that revision. It checks the GUI and worker inputs against the original compiler receipts before either process starts. Replay uses the checkout that recorded the trial.

Each GUI starts with no arguments on its own private input desktop. The tray compiler supplies the inventory worker for both trials and its explicitly marked wgpu comparison GUI for the first. The ordinary GUI comes from the separate desktop ZIP, alongside its original compiler stream, `cpu-source.zip` and `cpu-graph.json`. Both use the existing synthetic profile, two inventory passes and the test harness's DX12 shader compiler setting. Adapter and painter selection run inside the application.

The observer edits the visible German filename twice on the same native HWND and captures only the filename field. It checks the original UI Automation values and the changed screen pixels at a stationary location. In the ordinary x64 process, each edit must overlap a complete, flushed GDI transfer for actual editor meshes on the observed window and thread. Both processes must report the DX12 Microsoft Basic Render Driver. The wgpu comparison must emit zero CPU/GDI frame records. The ordinary **Beenden** button must stop the original worker and GUI while the input pipe stays open. Each supervisor restores the original console and checks cleanup.

Retain both original ZIPs, their Actions metadata and the entire guest output including the PNGs and logs. Append `--replay` to the command against that output to verify it again. The [three-trial WPF budget and device-recovery results](../../../docs/rust/rw02-windows-window.md#warp-device-recovery-on-windows-x64-at-483f053) belong to the separately compiled, historical CPU executable at `483f053`.
