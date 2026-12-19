# Ordinary retained editor activation on Windows x64

Use the unlocked Default console of the disposable Server 2025 guest as
`IFW-QA25\ifw-test`. The observer and its worker use a clean Git checkout
containing the compiler commit. Supply the two original ZIPs of that commit
and their SHA-256 values from the Actions artifact catalog.

```powershell
python -IB tools/rust-qa/windows-local/activation_guest.py `
  --desktop D:\desktop.zip --desktop-sha256 $desktopDigest `
  --tray D:\tray.zip --tray-sha256 $trayDigest --head $compilerRevision `
  --output C:\QA\ordinary-activation
```

The original desktop ZIP supplies the GUI, and the corresponding tray ZIP
supplies the inventory worker. The recorder pins their bytes in each synthetic
profile. The normal editor and its no-argument second process use a real
v4 Explorer registration. A separate foreground F24 handler starts the
same executable on a newly created input desktop. The two Explorer cases
use an observed accessibility provider and native callback to reopen a
previously visible editor and to open a hidden autostart editor. Each case
retains the original GUI and worker identities through activation and Quit.
The child uses its usual adapter and presentation settings.

Copy the complete output directory back to the host. Run the same command
in the observer checkout with local archive and output paths and append
`--replay` to validate the original artifact pair, activation logs and
recorded identities.

## Four activation routes at 8357fe7

The 3072 MiB Server 2025 guest ran the ordinary editor
`40b0936a3cbbdf90d8d19e8fc6753f779a2f442b3eec4a9172ea6dbee0a66949` and worker
`370a378be55fc7000824f5dffe0956c65bfacda5dcaac85b4800e4da297b5919` as
`IFW-QA25\ifw-test`. Each route observed foreground keyboard focus on the
primary, verified its original inventory worker through activation and
confirmed cleanup after Quit.

| Activation | Primary PID | Worker PID | Focused editor HWND |
| --- | ---: | ---: | ---: |
| Second launch with no arguments after Close | 5232 | 5464 | 655844 |
| F24 launch from the foreground test window after Close | 1152 | 5248 | 1180042 |
| Explorer notification icon after Close | 4536 | 5844 | 655944 |
| Explorer notification icon after hidden `--autostart` | 1968 | 5884 | 1179920 |

Both second launches received a foreground grant and the primary accepted it
on its original HWND. Both Explorer trials recorded the accessible provider's
action and the matching native callback from the primary's registered icon.
Detached replay verified all 13 files in
`artifacts/rust/local-windows-server-2025-x64/20261128/dispatch-8357fe7/activation/attempt-1/original-guest.zip`,
SHA-256 `e9e0f8e5379bfff29f9f9a2503ec2ee155cf3eb043ebf2ce049f78f1c5189e54`.
The desktop and tray ZIP SHA-256 values matched the Actions catalog at
`49c6158791f7b4dff827fc1d7d7632d5d15a4934942fa48719966b8901a48eeb` and
`067db5e4ca732f697c8c5ea579d4e639fbcb4f30a56b4a7477b6ca20953eafde`.
[Desktop compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46176299757/artifacts/15276036908) ·
[Tray and worker compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46176299691/artifacts/15276495985).

## Local Server 2025 result at 6eb3a12

The 3072 MiB guest ran the ordinary editor with SHA-256
`72d9ea5c49d705d4b1d526f88e3001d6200323767a5e008df00579c52c393fea`.
The no-argument second process restored the original HWND 327726 and the
F24 launch from a foreground window restored HWND 393310. Both received a
foreground grant and the primary accepted activation. Through the actual
Explorer overflow button, the registered icon reopened HWND 787138 after
Close. Explorer also opened the hidden autostart process on HWND 458786.
Each of the four synthetic trials identified its original worker through
activation, completed Quit and removed the profile.

The detached reader verified both compiler archives and all thirteen
guest files. The original ZIP under
`artifacts/rust/local-windows-server-2025-x64/20261128/entrypoints-6eb3a12/activation/attempt-1/`
has SHA-256 `b98b6a5b38711ea78ca12b0aba28361c41242e0de77685707463b5af690622ee`.
[Ordinary compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46173698080/artifacts/15274578118) ·
[Inventory worker archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46173698046/artifacts/15275291276).
