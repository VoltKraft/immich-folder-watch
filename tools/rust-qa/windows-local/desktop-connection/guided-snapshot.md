# Installed WPF handovers from a cold snapshot

Use [guided_snapshot.py](guided_snapshot.py) only for the six offline WPF
handover cases below. Each batch builds its own disposable Windows desktop
from the verified x64 ISO. The setup account installs the pinned 3.0.4 MSI
from a read-only DVD. Windows ejects the unattended setup disc and shuts
down before the standard user signs in. Only the closed system disk and
firmware are copied. The shared [snapshot checks](README.md#offline-desktop-tests-from-one-cold-snapshot)
apply to every copy. The standard snapshot suite remains free of installed
products.

The repeat-import task performs an extra MSI removal. It needs its own
pre-login installation. Use separate fresh guests for RDP, service migration,
power cuts and the two cases with a nonce-bound, writable NTFS test volume.
Keep the existing installation and update lifecycle checks separate.

From the repository root, set `windows_iso`, `python_zip`, `windows_package`
and `windows_receipt` to the verified original inputs. For `07e3a7ef`,
use its [pinned x64 ZIP and executable pair](candidate_pair.py) with
the double-build receipt from the same revision. Keep both batch outputs
separate from historical `56a25007` results. Use new private output paths for
both batches. Run one command at a time after the host storage,
slot and memory checks in the [local VM guide](../README.md).

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/windows-local/desktop-connection
artifacts="$PWD/artifacts/rust"
inputs=("$windows_iso" "$python_zip" "$windows_package" "$windows_receipt"
  "$artifacts/legacy-installer-inputs/v3.0.4/immich-folder-watch-3.0.4-win-x64.msi"
  "$artifacts/local-windows-server-2025-x64/tool-inputs/PowerShell-7.7.0-win-x64.zip")
reader="$artifacts/local-windows-server-2025-x64/20261130/prototype-win-77977c7/checkpoint/inputs.iso"
first=("$first_output" return rollback batch contrast --checkpoint-iso "$reader")
repeat=("$repeat_output" albums sync)
python3 -B "$qa/guided_snapshot.py" "${inputs[@]}" "${first[@]}"
python3 -B "$qa/guided_snapshot.py" --verify "${inputs[@]}" "${first[@]}"
python3 -B "$qa/guided_snapshot.py" "${inputs[@]}" "${repeat[@]}"
python3 -B "$qa/guided_snapshot.py" --verify "${inputs[@]}" "${repeat[@]}"
```

Use `--artifacts` with the original artifacts/rust directory if the QA
checkout has no local controls. Both invocations default to 3072 MiB.
Capture the verifier JSON separately for each batch. The runner seals each
observer DVD before boot. It needs no load-observer marker. The retry path
retains the original guided DVD until the child exits.

Check the base's original `native-com1-install.json` against each restored
desktop's MSI receipt. The base records setup-media ejection. Each child
proves an unattended-media-free standard login and returns its own native
COM1, installer, desktop, shutdown and disk retirement evidence. The
verifier also checks the worker controls, journal family, checkpoint reader,
contrast and the two independent second-import comparisons. Reusing the
same pre-login MSI installation counts as one installation for that batch.
On any failure keep the evidence and check disk and key cleanup before
starting another batch. Never reuse an earlier test disk.
