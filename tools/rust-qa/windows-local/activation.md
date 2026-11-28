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
