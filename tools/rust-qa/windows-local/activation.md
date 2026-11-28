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
