# Disconnected Windows x64 installer assembly

This private comparison starts at the boundary between the payload and link
jobs in the private Windows workflow.
It accepts the original portable ZIP, message DLL and message compiler
receipt. It rebuilds the Rust guard and links the MSI twice in the native
Windows guest. The reference installer and guard DLL are absent from this
input disc. The final comparison requires both the original MSI SHA-256 and
the original `build.json` SHA-256.

The [separate cold build](../offline/windows/native-guest.md) handles
compilation of the portable programs. Its source kit restores a shallow
checkout. [The candidate builder](candidate.py) derives the MSI version
from a full first-parent history. The [preparation script](offline_msi.py)
therefore packs the selected commit and all reachable Git objects from
the local repository. It restores them in a temporary directory, verifies
the first-parent count and runs the original recipe comparison there.
Linux can reproduce the WiX XML and package UUID. The last step requires
native Windows, WiX 6.0.2 for .NET Framework and Windows Installer's
summary-information API in `msi.dll`.

## Independent event message comparison

The current driver adds a native check before the MSI build. It uses the
restored revision's [message builder](../../platform-logs/build_message_dll.py)
to compile `Messages.mc` in a separate guest directory. The private Rust
toolchain moves into that checkout's `artifacts/rust/toolchain` directory.
The driver checks the SHA-256 values of the staged x64 `mc.exe`, `rc.exe`
and `rust-lld.exe` against the authenticated message compiler receipt
before invoking the builder. The builder reads the original Git blob and
checks the generated message table without loading the DLL.

The rebuilt DLL must match the original byte for byte. The complete JSON
receipt must also match after substituting just the three verified tool
paths for their hosted locations. This covers the source and converted
input, command lines, compiler and SDK versions, tool hashes and parsed
resource. A mismatch stops the trial before MSI assembly. The MSI builder
still consumes the original read-only payload, including the hosted
receipt whose digest contributes to the package code.

For a new control using this driver, retain the single `IFW-MSI-MESSAGE`
JSON line in `returned/stdout.log` beside the MSI comparison. Check the
revision, DLL and original receipt digests against `build.json`, the tool
digests against `message-resource/compiler.json` and
`matchedExceptToolPaths: true`. The rebuilt receipt's hash can differ
because its paths are local to the guest. The synthetic host checks in
[`test_offline_msi.py`](test_offline_msi.py) exercise failures in the tool,
receipt, DLL and assembly checks. A native guest run is still required.

## Archived inputs

| Revision | MSI version | Original Windows run | Disc directory under `local-1213/checks/` |
|---|---|---|---|
| `77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e` | 0.2.1948 | [49057694082](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49057694082) | `msi-offline-02` |
| `dab7a4d5637924fb013f96e0e300b31bbb11ae06` | 0.2.1965 | [49061683255](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49061683255) | `msi-control-prep` |

Both controls use the same verified PowerShell bootstrap. They predate the
independent event message comparison and reuse the original message DLL.
Preparation verifies the archived Python driver from Git commit `54b2613e`
for 0.2.1948 and `53c8d1c9` for 0.2.1965 against each original disc's
driver digest. Omitting `--revision` during preparation or the value after
`--msi-only` on the supervisor retains the 0.2.1948 control.

For 0.2.1965 the payload, linked and final archives matched the
[retained Actions checksums](../../../../docs/rust/candidate-dab7a4d5.sha256).
The MSI and receipt in both installer archives were byte identical.
The host restored the 1,965-commit first-parent history, matched the
original packaging recipe and compared the input disc with the staged files.
The supervisor prepared the seed and returned `guestStarted: false`.

| 0.2.1965 input or expected output | SHA-256 |
|---|---|
| `msi-inputs.iso` | `d3b77f655ad85cf6934e76ed570908fc8e63e92fe84c5b4b8987475c7d90b9be` |
| `files/inputs.json` | `09e206567bace801af6e9548e63699560e1dc8532ce1f35346623c6af97386bd` |
| Expected `prototype.msi` | `3e5a4490672dc6015ab6a664a424b008bf5df647857e415df917db96730d40ce` |
| Expected `build.json` | `0a75f092a6e7fee82c5d37e9a3259c9164e2f555a9df324e026c43bb502db1e3` |

## Prepare on Linux

Run in the complete local repository. Supply the original WiX SDK NuGet
package as `wix` and a fresh private destination under ignored artifacts
as `work`. The control uses the verified tools and Python from the
`170eb55` compiler disc. Keep this medium private. It contains the native
tools, libraries and full repository history.

```sh
set -eu
umask 077
revision=dab7a4d5637924fb013f96e0e300b31bbb11ae06
inputs=artifacts/rust/prototype/$revision/local-1213
compiler=artifacts/rust/prototype/170eb55/offline/windows-current/guest-media/files
qa=tools/rust-qa/prototype/msi
python3 -B "$qa/test_offline_msi.py"
python3 -B "$qa/offline_msi.py" --revision "$revision" "$inputs/archives/windows-payload-x64-$revision.zip" \
  "$inputs/private-rust-msi-x64/build.json" "$compiler" "$wix" "$work/files"
SOURCE_DATE_EPOCH=$(git show -s --format=%ct "$revision") \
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
MSI input DVD for the selected revision and fresh output directories. The
[guest supervisor](../offline/windows/guest_vm.py) pins this ISO, its
manifest, the bootstrap script and the original build receipt independently
of the compiler DVD for the same revision. A newly assembled disc requires
its own reviewed pins.

```sh
set -eu
umask 077
revision=dab7a4d5637924fb013f96e0e300b31bbb11ae06
inputs=artifacts/rust/prototype/$revision/local-1213
media="$inputs/checks/msi-control-prep"
supervisor=tools/rust-qa/prototype/offline/windows/guest_vm.py
python3 -B "$supervisor" --prepare-only --msi-only "$revision" --windows-iso "$windows_iso" \
  --compiler-iso "$media/msi-inputs.iso" --python "$media/files/python.zip" \
  --output "$inputs/checks/msi-offline-prepare"
```

Check `inputs.json` and `preparation.json` for the expected media and
`guestStarted: false`. Then run the disconnected guest separately.

```sh
python3 -B "$supervisor" --msi-only "$revision" --windows-iso "$windows_iso" \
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
