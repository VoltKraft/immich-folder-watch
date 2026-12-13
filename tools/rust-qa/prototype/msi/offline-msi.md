# Disconnected x64 installer assembly at 77569b9f

This private comparison starts at the boundary between the payload and link
jobs in [run 49057694082](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49057694082).
It accepts the original portable ZIP, message DLL and message compiler
receipt. It rebuilds the Rust guard and links the MSI twice in the native
Windows guest. The reference installer and guard DLL are absent from this
input disc. The final comparison requires both the original MSI SHA-256 and
the original `build.json` SHA-256.

The [separate cold build](../offline/windows/native-guest.md) handles
compilation of the portable programs. Its source kit restores a shallow
checkout. [The candidate builder](candidate.py) derives version 0.2.1948
from a full first-parent history. The [preparation script](offline_msi.py)
therefore packs the selected commit and all reachable Git objects from
the local repository. It restores them in a temporary directory, verifies
the first-parent count and runs the original recipe comparison there.
Linux can reproduce the WiX XML and package UUID. The last step requires
native Windows, WiX 6.0.2 for .NET Framework and Windows Installer's
summary-information API in `msi.dll`.

## Prepare on Linux

Run in the complete local repository. Supply the original WiX SDK NuGet
package as `wix` and a fresh private destination under ignored artifacts
as `work`. The control uses the verified tools and Python from the
`170eb55` compiler disc. Keep this medium private. It contains the native
tools, libraries and full repository history.

```sh
set -eu
umask 077
revision=77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e
inputs=artifacts/rust/prototype/$revision/local-1213
compiler=artifacts/rust/prototype/170eb55/offline/windows-current/guest-media/files
qa=tools/rust-qa/prototype/msi
python3 -B "$qa/test_offline_msi.py"
python3 -B "$qa/offline_msi.py" "$inputs/archives/windows-payload-x64-$revision.zip" \
  "$inputs/private-rust-msi-x64/build.json" "$compiler" "$wix" "$work/files"
xorriso -as mkisofs -quiet -iso-level 3 -J -R -V IFWMSI -o "$work/msi-inputs.iso" "$work/files"
xorriso -indev "$work/msi-inputs.iso" -compare_r "$work/files" /
sha256sum "$work/msi-inputs.iso" "$work/files/inputs.json" "$work/files/offline_msi.ps1"
```

Record the three hashes with the run. The temporary Linux check uses the
guard receipt from the original build to recover the recipe. A matching
recipe alone leaves the native link and the complete MSI digest unverified.

## Run the archived disc in the local Windows x64 guest

Follow the [local VM checks](../../windows-local/README.md) first. Set
`windows_iso` to the verified Windows installation ISO. Use the existing
MSI input DVD in `msi-offline-02` and fresh output directories. The
[guest supervisor](../offline/windows/guest_vm.py) pins this ISO, its
manifest, the bootstrap script and the original build receipt independently
of the compiler DVD for the same revision. A newly assembled disc requires
its own reviewed pins.

```sh
set -eu
umask 077
inputs=artifacts/rust/prototype/77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e/local-1213
media="$inputs/checks/msi-offline-02"
supervisor=tools/rust-qa/prototype/offline/windows/guest_vm.py
python3 -B "$supervisor" --prepare-only --msi-only --windows-iso "$windows_iso" \
  --compiler-iso "$media/msi-inputs.iso" --python "$media/files/python.zip" \
  --output "$inputs/checks/msi-offline-prepare"
```

Check `inputs.json` and `preparation.json` for the expected media and
`guestStarted: false`. Then run the disconnected guest separately.

```sh
python3 -B "$supervisor" --msi-only --windows-iso "$windows_iso" \
  --compiler-iso "$media/msi-inputs.iso" --python "$media/files/python.zip" \
  --output "$inputs/checks/msi-offline-guest-01"
```

The standard user runs the checked bootstrap on the read-only `IFWMSI`
disc. The host compares the serial report with the bound output volume
after a clean shutdown. Inspect `returned/` for the guest build logs,
rebuilt `prototype.msi` and `build.json`. A successful `verified.json`
requires `nativeMsiByteIdentical: true`, the exact receipt and a matching
portable input digest. This comparison covers installer assembly only.
Run the portable compiler comparison separately with `--revision`.

## Run manually on a fresh Windows x64 test desktop

Use the [local VM checks](../../windows-local/README.md) before provisioning
a disposable, disconnected Windows x64 guest. Present the verified ISO
read-only. Use an ordinary test account and a short fresh path on local
NTFS, under a parent writable by that account. Supply the host's two
file hashes as `$scriptHash` and `$manifestHash` in Windows PowerShell.

```powershell
$disc = @([IO.DriveInfo]::GetDrives() | Where-Object {
    $_.IsReady -and $_.DriveType -eq 'CDRom' -and $_.VolumeLabel -eq 'IFWMSI'
})
if ($disc.Count -ne 1) { throw 'Expected one IFWMSI disc.' }
$script = Join-Path $disc[0].RootDirectory 'offline_msi.ps1'
if ((Get-FileHash -LiteralPath $script).Hash -ine $scriptHash) { throw 'Unexpected bootstrap.' }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script -InputsSha256 $manifestHash -Work C:\q\m
if ($LASTEXITCODE) { throw 'Offline installer build failed.' }
Get-FileHash C:\q\m\rebuilt\prototype.msi, C:\q\m\rebuilt\build.json
```

Retain both outputs for host comparison before discarding the encrypted
guest. Verify the [installer inventory](inventory.md#first-party-process-guard)
from the matching checkout using the original payload. Installation,
upgrade, repair and rollback are separate VM checks. This driver neither
installs nor publishes the package.
