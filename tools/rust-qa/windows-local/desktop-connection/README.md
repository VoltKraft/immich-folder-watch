# Connection history in a fresh Windows Server desktop

The supervisor installs the German Windows Server 2025 x64 Desktop Experience
evaluation from the supplied ISO in a new private directory on the host's
`/tmp` tmpfs. The guest has two virtual CPUs, 2048 MiB RAM by default, a standalone
sparse 42 GiB logical system disk and guest loopback networking. The existing
[guest slot](../guest_slot.py) covers the entire installation and desktop test.

Use the Windows package and JSON receipt from the double build. From the
repository root, pass the verified ISO, embedded Python archive, ZIP, receipt
and a new evidence directory.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence"
```

For a trial needing more RAM, add `--guest-ram-mib 3072` or
`--guest-ram-mib 4096` to that command. The supervisor reserves the selected
memory before launch and records QEMU's measured base and hot-plugged memory
in `installation.json`.

The default QCOW2 trial selects image index 2 with compact system files.
For the [independent desktop check](../../desktop-consumer/README.md), pass
`--storage encrypted-local` to keep the 42 GiB logical system disk on
local storage. The supervisor creates an anonymous LUKS-encrypted QCOW2
file in a new private directory under `/var/tmp` and gives QEMU a fresh key
through a sealed anonymous file descriptor. This mode requires 51 GiB of
free local disk space at startup. Its
setup DVD and control sockets stay on tmpfs. The supervisor records disk
allocation, free host resources and cleanup in `installation.json`.

Pass `--storage ram-zstd` to install the same image with normal files on a
42 GiB logical NBD volume. The host compresses its blocks in memory with
the nbdkit memory plugin's zstd allocator. This requires a user systemd
manager with delegated memory, swap and PID controls. The supervisor reads
the kernel's actual limits before attaching the disk. Its backend service
has swap disabled and an independent hard physical memory cap of at most
11.25 GiB. The budget also reserves 4.8 GiB for the host, the selected guest
RAM and 0.75 GiB for QEMU and setup overhead. A separate process checks
the host every 200 ms and terminates the dedicated guest group below 4.8 GiB
available host RAM or 3.45 GiB free tmpfs space. Kernel usage, peak,
memory events and backend teardown are part of the receipt. Use
`--ram-cap-bytes BYTES` to repeat a previously measured hard limit.

The local trial used the host's nbdkit 1.48.1 and its BSD-3-Clause memory
plugin. The plugin runs as a separate test process.
[nbdkit memory plugin reference](https://libguestfs.org/nbdkit-memory-plugin.1.html)

The first local Administrator
login provisions the embedded Python runtime and registers the interactive
test task. The supervisor ejects and removes the setup DVD before Windows
reboots into the local standard `ifw-ui` account. A SYSTEM logon task clears
the one-time logon password and cached answer files. The observer starts
after confirming the cleanup and reads its inputs from a separate DVD.
The [ordinary editor trial](../../prototype/shipping-handover/windows/connection_history_ui.py)
starts in its Explorer session, opens the session log, waits for an HTTP 503
outage and recovery, quits and reopens the desktop. It reads the saved rows
through UI Automation and compares their original timestamps. The QA process
adds the embedded runtime's directory to its own PATH for VCRUNTIME140.dll.
Windows Setup maps the answer file's Users group to the local group on the
German installation. [Microsoft's LocalAccount group reference](https://learn.microsoft.com/en-us/windows-hardware/customize/desktop/unattend/microsoft-windows-shell-setup-useraccounts-localaccounts-localaccount-group)

The tmpfs system-disk modes require the selected guest RAM plus 10 GiB of
available host RAM and a 9 GiB scratch-disk budget at launch. The supervisor
samples available RAM and free tmpfs space twice per second. It stops upon
reaching 4.65 GiB available RAM or 3.35 GiB
free tmpfs, leaving headroom for the 4.25 GiB and 3 GiB operating reserves.
The file-size limit also bounds a burst of writes to the system disk. Its
limit is the smaller of 11.25 GiB and the space available after the tmpfs
reserve. The installation and trial have a combined 35-minute deadline.

The launcher prints the fresh temporary directory. If the Windows Boot
Manager pauses on **Windows Setup [EMS Enabled]**, inspect its current
`screen.ppm` and create an empty `continue-setup` file in that directory to
send one Return key. The boot image, answer file and generated credentials
expire with the temporary directory. The nonsecret package and script
digests go to `inputs.json`, resource samples to `resources.jsonl`, and the
outcome and measured peak to `installation.json`. A successful GUI run also
returns its JSON over the virtual serial port. The supervisor records the
UI result before shutdown. Installation completion also requires a normal
helper exit and a QMP guest-shutdown event.

## Check the desktop driver on the Linux host

From the repository root, run the driver tests before starting a guest.
Use PowerShell 7 (`pwsh`), `xorriso` and `7z` for script and replacement
DVD checks. The optional disk tests require a healthy local Btrfs store
under `/var/tmp`, tmpfs under `/tmp`, `qemu-img`, `qemu-io`, `dd` and a
separate private 8 MiB tmpfs mounted at `$reserve_tmpfs` for the
low-space test. Exclude both [known damaged backings](../README.md).
The [historical recovery tests](test_verify_guided_recovery.py) also need
the original 3.0.4 MSI and archived `f6ca516c` inputs and receipts in
`local-1215`. Keep them separate from the current product.

```bash
set -euo pipefail
umask 077
vm=tools/rust-qa/windows-local/desktop-connection
# Set these only on the prepared local QA host.
export IFW_TEST_PWSH="$(command -v pwsh)"
export IFW_TEST_RUSTC="$PWD/artifacts/rust/toolchain/bin/rustc"
export IFW_ENCRYPTED_SNAPSHOT_TEST=1
export IFW_RESERVE_TEST_TMPFS="$reserve_tmpfs"
python3 -B -m unittest discover -s "$vm" -p 'test_*.py' -v
```

Expect no errors or failures. Record each skipped test as unexecuted.
With the optional variables unset, the same discovery command runs
the available host checks. No run of this suite qualifies a Windows
installation or an interactive desktop trial.

The [restart simulation](test_upgrade_reboot.py) compiles the upgrade
client's result handling on Linux with synthetic installer and registration
responses. It checks full exit values before the host can truncate them.
For WPF, 1641 and 3010 require a registered successor and removal of
the predecessor. The historical minor update instead reports a required
restart and stops before accepting the installed files. Keep the clean
install observer strict. Record any actual reboot and the post-restart
installation state separately in the disconnected guest.

The low-space test can also run alone on Linux x64 with Python 3.13
under `/usr`, Bubblewrap and permission to create user namespaces.
From the repository root use a temporary private 12 MiB volume.

```bash
vm=tools/rust-qa/windows-local/desktop-connection
bwrap --unshare-all --die-with-parent --ro-bind /usr /usr --ro-bind /lib /lib --ro-bind /lib64 /lib64 \
  --ro-bind "$PWD" "$PWD" --proc /proc --dev /dev --tmpfs /tmp --size 12582912 --tmpfs /reserve \
  --chdir "$PWD" --setenv IFW_RESERVE_TEST_TMPFS /reserve /usr/bin/python3.13 -IB -m unittest discover \
  -s "$vm" -p test_encrypted_guard.py -k test_disk_reserve_crosses_after_confirmation
```

Expect one pass. The independent watcher must stop the synthetic sleep
process after the free space drops below its reserve. This test starts
no VM and leaves the Btrfs snapshot checks outstanding.

## Offline desktop tests from one cold snapshot

For the installed 3.0.4 WPF handovers use the [two dedicated pre-login
setups](guided-snapshot.md). Keep the standard desktop free of an installed
product.

Use [snapshot_batch.py](snapshot_batch.py) for independent offline tests
with identical provisioning. Select one or more distinct trials. For example,

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/snapshot_batch.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  offline-membership membership-interruption connection-history connection-details \
  cleanup-permissions tray-restart log-target screen-reader --ram 3072
```

The supervisor checks the double build and the installation media. It creates
a new encrypted disk, ejects the setup DVD and waits for Windows to shut down
before the first standard-user login. The base has no product DVD. A cold
snapshot includes the system disk and UEFI variables. Each test boots a
separate copy with its own encryption key and observer DVD. Only one guest
runs at a time. Allow space for both the base and one restored disk.

The host checks QCOW2 consistency, compares the restored guest sectors and
UEFI contents, reads the encrypted disks with direct I/O and checks for new
Btrfs errors. A changed baseline, QEMU block error or guest panic stops the
batch. Check the per-test `installation.json` for the disk comparison,
standard desktop, accepted result, shutdown and cleanup. The batch receipt
must list every requested trial under `passed`, with `verifiedAfterBatch`,
`completed`, `scratchRemoved`, `keyDestroyed` and `removed` all true.
Both encrypted images and their keys expire within this run. Keep the
original ZIPs and receipts for the three historical worker controls in
`artifacts/rust/prototype` or specify their common root with `--controls`.

After the final shutdown, replay the batch in the original trial order.
The [verifier](verify_snapshot_batch.py) reads the original packages,
snapshot and host resource records, QMP logs and native COM1 results.
It checks each result again with the trial's own observer. Save the JSON
output only after a successful exit.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/verify_snapshot_batch.py \
  "$windows_package" "$windows_receipt" "$new_evidence" \
  offline-membership membership-interruption connection-history connection-details \
  cleanup-permissions tray-restart log-target screen-reader --ram 3072
```

Use separate installations for changed provisioning, installed upgrades,
RDP, network peers and power cuts. Never import an archived VM disk.
For a small clone and interruption test without Windows, set
`IFW_ENCRYPTED_SNAPSHOT_TEST=1` when running
`python3 -B -m unittest discover -s tools/rust-qa/windows-local/desktop-connection -p test_encrypted_snapshot.py`.

### Sign-out, clock recovery, album names and graphics

Use the original `07e3a7ef` x64 ZIP and its double-build receipt.
The upload worker in `56a25007` can miss a late arrival on shutdown.
Retain that package only as a historical control. Keep its receipts
separate from all acceptance results.
Follow the [session change procedure](session_end.md) for the isolated
`ifw-ui` account. Check the [clock control](clock_notifications.py) at
`$controls/8fb49b5/windows-x64/immich-folder-watch-windows-x64.zip`.
Set `controls` to `artifacts/rust/prototype` for the default layout.
Verify the [separate graphics build](../../windows-device-recovery/README.md)
before setup. Export `IFW_QA_DEVICE_INPUT` and `IFW_QA_DEVICE_COMPILER_SHA256`
as described there. For `07e3a7ef` the expected `compiler.json` SHA-256 is
`29046e1304a256d9eaba8261b22ae771ede7cb1d487de4da543063c6b7f090ce`.
For the earlier `d0e8d92e` comparison use
`49a35fc05ef73e8338b7749af3a98b0deb0ea8c8a13265bf134f4b01fadbb088`.
Retain the verified diagnostic pair through replay.

```bash
umask 077
vm=tools/rust-qa/windows-local/desktop-connection
controls=artifacts/rust/prototype
cases=(session-end clock-notifications album-names device-recovery)
inputs=("$windows_package" "$windows_receipt" "$new_evidence")
python3 -B "$vm/snapshot_batch.py" "$windows_iso" "$python_zip" \
  "${inputs[@]}" "${cases[@]}" --controls "$controls" --ram 3072
```

During `session-end`, inspect the private guest screen before allowing
the second login. Follow [the sign-in steps](session_end.md#prepare-and-launch)
only when the password field for `ifw-ui` is visible. The other children
start from separate cold copies before first login. Clock recovery uses
only the pinned older worker alongside the package. The album checks
use synthetic originals on guest NTFS. The graphics trial uses the
unchanged pair for ordinary startup and a separate diagnostic editor
with the same worker for both initial refusals and visible and hidden
device loss. Record those four observations as diagnostic evidence.

Each child uses the standard console, embedded Python and its own sealed
observer DVD. Keep the 1 GiB staging reserve in addition to the guest
and host budgets. Allow up to 30 minutes per clock, album or graphics
observer and 50 minutes per child including startup and shutdown.
Replay from the same checkout in the same shell after a successful batch.

```bash
python3 -B "$vm/verify_snapshot_batch.py" "${inputs[@]}" "${cases[@]}" \
  --controls "$controls" --ram 3072
```

Require all four native results, unchanged provisioning, the original
clock control, the exact diagnostic compiler receipt and the verified
shutdown and cleanup of every copy. Keep results for `bc7b7918` and
`d0e8d92e` separate from those for `07e3a7ef`.

### Job Notebook on a separate cold desktop

For `e2845a6c` follow the [transfer verification](../../../../docs/rust/candidate-e2845a6c.md#verify-the-transfer)
and [current procedure](../../../../docs/rust/candidate-checks.md#current-windows-procedure).
The transfer extracts the [Windows Job Notebook archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456759/artifacts/17382527683)
(SHA-256 `5423cdd66b135aed05fdab17b71e83cfb2a38ae3e92855bee74541bd3cfa6862`)
to `$controls/e2845a6cfe4b4f342c2170cfa41317ab2933a243/cloud-50667456778/desktop-consumer-windows-x64`.
Keep the workspace ZIP under `extra` in the same transfer. Earlier instructions
used the workspace run number for the directory. If you used that layout,
repeat transfer verification in a fresh directory and preserve earlier evidence.
Use the four selected cases in the current procedure. Run
[device recovery](../../../../docs/rust/device-recovery-e2845a6c.md)
separately with its verified LLVM-MinGW diagnostic.

To verify the portable ZIP, compiler receipt and Job Notebook before
provisioning a guest, keep `controls`, `product_zip` and `package_receipt`
from the current procedure. Run from the repository root on Linux.

```bash
vm=tools/rust-qa/windows-local/desktop-connection
python3.13 -IB - "$vm" "$controls" "$product_zip" "$package_receipt" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import verify_snapshot_batch as replay
pin, entries = replay.package(Path(sys.argv[3]), Path(sys.argv[4]))
if (pin["revision"] != replay.batch.candidate_pair.REVISION
        or pin["packageSha256"] != replay.batch.candidate_pair.PACKAGE):
    raise ValueError("Expected the current Windows candidate")
print(pin["revision"], replay.batch.consumer_build(Path(sys.argv[2]), pin, entries))
PY
```

Expect the full `e2845a6c` revision and the Job Notebook SHA-256
`3290d66911c854baaeb355db29b06791b4e7ac07056546c50f149cf923f5b813`.
The separate clock comparison still needs its original `8fb49b5` control.

#### Earlier Job Notebook controls

For `6860e960` keep its own [archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641816130/artifacts/17372547914)
(SHA-256 `e4efb60d551063185ccb405f61e720b532a7672caf877b0c1474226daab1cbc1`)
in `$controls/6860e9607a6d1a4e52ca5ead4f8699ad35b927c0/cloud-50641816357/desktop-consumer-windows-x64`.

Append `desktop-consumer` to the preceding `cases` array before starting
the batch. Use the same order during replay. The child can also run alone
without any diagnostic build. Place the [verified Job Notebook files](../../desktop-consumer/README.md#native-checks)
in `$controls/07e3a7efc245916cccf2236985b6cb91d56fd93c/cloud-1219/desktop-consumer-windows-x64`.
The original Actions archive has SHA-256
`816eba647eafdf107bdaacad805f27680f3e93ab64f2274a48e3940dbd1c3ce7`.
For `d0e8d92e`, keep its own files in
`$controls/d0e8d92e854256ad7416fcade700aa41049c9293/local-1217/desktop-consumer-windows-x64`.
The earlier Actions archive has SHA-256
`98494caf0dbaf759952e2d50a5404956cfbf49c6ad6c0f1f2fb42f2a6fa101e7`.

```bash
python3 -B "$vm/snapshot_batch.py" "$windows_iso" "$python_zip" \
  "${inputs[@]}" desktop-consumer --controls "$controls" --ram 3072
python3 -B "$vm/verify_snapshot_batch.py" "${inputs[@]}" desktop-consumer \
  --controls "$controls" --ram 3072
```

The standard-user guest runs both applications with fresh, separate
profiles. Keep `consumer-compiler.json` beside the native COM1 result.
Check one hidden job, the restored setting, both starts and stops,
tray ownership and the unchanged product state. The portable
[three-folder login update](#updating-the-portable-directory-with-login-startup-enabled)
still needs its own runtime setup and private Immich peer. IME servicing,
the RDP display test and SMB setup also require separate installations.

### Additional offline and Immich tests from a cold snapshot

For [1e7ddbf0](../../../../docs/rust/local-1e7ddbf0.md#windows-desktop-inputs),
[089b679d](../../../../docs/rust/local-089b679d.md#windows-desktop-inputs),
[04b07ae3](../../../../docs/rust/local-04b07ae3.md#windows-desktop-inputs),
[45924d7e](../../../../docs/rust/local-45924d7e.md#windows-desktop-inputs),
[f685f996](../../../../docs/rust/local-f685f996.md), `d20952e9`,
[44fb4fa4](../../../../docs/rust/local-44fb4fa4.md#windows-preparation),
[98cc6afe](../../../../docs/rust/local-98cc6afe.md#windows-portable-checks),
[0e273981](../../../../docs/rust/local-0e273981.md#windows-portable-checks),
[38ed921d](../../../../docs/rust/local-38ed921d.md#windows-x64-portable-inputs)
and the [earlier portable builds](../../../../docs/rust/local-20c5c34d.md#checks-at-107e3955),
use the matching `windows-package.json` and both images
from the repeated x64 ZIP. Use the complete 22-case command below
for both execution and replay. Set `IFW_QA_DEVICE_INPUT` to the separate
local diagnostic directory. Select `IFW_QA_DEVICE_COMPILER_SHA256` by revision.

| Revision | Diagnostic receipt SHA-256 |
| --- | --- |
| `1e7ddbf0` | `4a0bca87f07fc4c9ac656cbf62ec515846e088a9a38f0d80dad9540b2b6c5dbe` |
| `089b679d` | `a52f828cacedb76ee8ae363e054f38634dcea0ea9cdf294a7ffa03525c9716a9` |
| `04b07ae3` | `863667c3b3a99179e6c3cc4fdbf664f5fa7f7d8b87854e81e18f095692f62a60` |
| `45924d7e` | `b59ac3b7c32e36d791de6faeeb7633ca2dce774754d17781202cc9298b90ba84` |
| `f685f996` | `1c55ce4fe41ca70f0ab9632ac829cea1c556aceb24699339e5fd5f457d722272` |
| `d20952e9` | `653fb4b618c74592716eb4e2d863c0fa9ad22697d3168d9f786f2775fdfbb36c` |
| `44fb4fa4` (historical control) | `9fcd08c235fa6c2ac5ce37c0e6ae3ab61a5c1c553e07ff1594102a463ae00c19` |
| `98cc6afe` (historical control) | `185221e04674e417576842517746e2029a74dcda32cac9d3abe7d892f959c2b7` |
| `0e273981` (historical control) | `730c9c8c2be4fefd22de416d5b94bc1ee60974d942de34f192ce55e4b609303a` |
| `38ed921d` (historical control) | `f0fd346b74653809cc70811414edd3bbdb1077a03d11827ac32cef26e34b4cdd` |
| `107e3955` (historical control) | `f01d86cd49cf51ebcb178a670afc0d7090b3058718bafca8ec758655e619bca8` |
| `20c5c34d` (historical control) | `38724ce9a03558fa8143e8949427072d5d7a02a38b1758000a92864af9f764fa` |

Keep both files and variables for replay. The [diagnostic reader](device_recovery.py)
checks the original editor, compiler, builder and diagnostic link.
If these inputs are missing, omit only `device-recovery` and leave it open.
Follow the [second sign-in check](session_end.md#prepare-and-launch)
before resuming the first child. Replay all selected cases in the same order.
The portable pin does not supply an MSI or Job Notebook.

For the original `44fb4fa4`, `d20952e9` and `089b679d` sign-outs, the
reader accepts the archived
`candidate_pair.py`, `session_end.py` and `session_end.ps1` only together
with their corresponding ZIP. Use the current scripts for `f685f996`,
`45924d7e`, `04b07ae3` and `1e7ddbf0`.
An individual sign-out or NTFS replay
does not complete an interrupted batch.

The full batch combines 18 [offline cases](snapshot_batch.py) and
four private Immich comparisons. The earlier 18-case batch at
[e2845a6c](../../../../docs/rust/candidate-e2845a6c.md#windows-x64)
omits `session-end`, `album-names`, `clock-notifications` and
`device-recovery`. Keep that selection for its own replay.
For each archived revision keep `windows-x64/immich-folder-watch-windows-x64.zip`
and `checks/windows-package.json` under `artifacts/rust/prototype/<revision>`.
Preflight checks the revision, ZIP, repeat hash, worker and revision
marker of each selected control before provisioning the guest.
For `screen-reader`, keep the [pinned NVDA input](../../prototype/shipping-handover/windows/screen-reader.md)
under `artifacts/rust/windows-reader/input` in the checkout running
the observer. The batch checks the file before provisioning and
again when staging the reader. The `--controls` path selects earlier
products and does not change the reader input directory.

| Trial | Extra input |
| --- | --- |
| `clock-notifications` | `8fb49b5` |
| `device-recovery` | Separate diagnostic pair and compiler receipt above |
| `screen-reader` | Verified portable NVDA input in the observer checkout |
| `offline-membership` | `76d04ef` |
| `membership-interruption` | `5ec834d` |
| `log-target` | `1e88621` |
| `offline-connection` | `b6435a0` |
| `upload-new-in-place` | Original `3a7713c` worker kit and [in-place input check](#migrate-the-original-windows-service-profile) |
| `real-immich-video` | [Synthetic clip](#upload-an-original-video-over-https) and `video.json` |

If those inputs are unavailable, use this twelve-case subset. Set
`windows_package` and `windows_receipt` to the verified product ZIP and
receipt, `new_evidence` to a fresh path and `windows_iso` and `python_zip`
to the same original installation inputs. Require all twelve results
and replay. Leave all omitted cases open. Keep this evidence separate
when repeating the full batch in another fresh directory.

```bash
set -euo pipefail
umask 077
vm=tools/rust-qa/windows-local/desktop-connection
inputs=("$windows_package" "$windows_receipt" "$new_evidence")
cases=(pipe-loss ntfs-unchanged no-tray connection-history connection-details
       cleanup-permissions tray-restart screen-reader build-language
       real-immich album-selection real-immich-https --ram 3072)
python3 -B "$vm/immich_snapshot.py" "$windows_iso" "$python_zip" "${inputs[@]}" "${cases[@]}"
python3 -B "$vm/immich_snapshot_verify.py" "${inputs[@]}" "${cases[@]}"
```

For [55eead68](../../../../docs/rust/candidate-artifacts.md#windows-x64-at-55eead68)
use the separate diagnostic compiler receipt with SHA-256
`dce8d528c77dfcc75461a7e2d2e4e0014ca2abac4aa453defc84674b8143ae36`.
Check both the original editor and the [diagnostic](device_recovery.py).
Regenerate the in-place input report for that ZIP. Require all batch
scripts for NTFS and the matching session-end observer. Archived
helpers are eligible only with the products they tested.

For the full batch use all inputs in the table. Set `private_checks`
to this revision's private test directory and `clip_dir` to the folder
containing the clip and `video.json`. Export both diagnostic variables.
Run from the repository root in Bash. The input check
records the selected ZIP, worker and original kit in a new directory.
The check runs without starting either worker. Keep the receipt for replay.

```bash
set -euo pipefail
umask 077
vm=tools/rust-qa/windows-local/desktop-connection
kit=artifacts/rust/prototype/3a7713c/checks/upload-new-in-place/windows-in-place-kit
checks=$(mktemp -d "$private_checks/mixed-inputs-XXXXXXXX")
python3 -IB tools/rust-qa/prototype/shipping-handover/windows/upload_new_ntfs.py \
  "$windows_package" --shipping "$kit" --observer "$kit" --check-inputs \
  --output "$checks/in-place-inputs.json"
inputs=("$windows_package" "$windows_receipt" "$new_evidence")
cases=(session-end pipe-loss ntfs-unchanged no-tray offline-membership membership-interruption
       connection-history connection-details cleanup-permissions tray-restart log-target
       screen-reader build-language offline-connection upload-new-in-place
       real-immich album-selection real-immich-https real-immich-video
       album-names clock-notifications device-recovery
       --ram 3072 --upload-new-ntfs-inputs "$kit" "$checks/in-place-inputs.json"
       --video "$clip_dir/prototype-camera.mp4")
python3 -B "$vm/immich_snapshot.py" "$windows_iso" "$python_zip" "${inputs[@]}" "${cases[@]}"
python3 -B "$vm/immich_snapshot_verify.py" "${inputs[@]}" "${cases[@]}"
```

For an offline batch use `snapshot_batch.py` and
`verify_snapshot_batch.py` with the selected names. Supply the NTFS
inputs only when comparing in-place edits.
For a mixed batch the [supervisor](immich_snapshot.py) starts a separate
local Immich peer only for each server trial. It checks the Docker images,
available memory and original clip before setup. Keep the guest offline.
The host relays requests through COM3. The prepared observer discs are
available at first login, so no `load-observer` marker or manual peer
process is needed. The test stops on the first failure.

The [replay](immich_snapshot_verify.py) checks the standard setup,
unchanged observer files, independent project IDs, original transfers,
temporary trust roots and Docker cleanup receipts. Keep the per-test
evidence, including the small originals required by replay. The guest
copy of the shared video and the temporary keys expire with the scratch
directory. A prepared disc alone cannot qualify a native trial.

## Restart after an unexpected watcher exit

Use the [watcher exit trial](watch_exit.py) on a fresh encrypted-local
test console without a network adapter. Supply the original portable ZIP
and its matching receipt. The trial uses a private loopback peer and a
separate copy of the login script. Keep the observer revision for replay.

```bash
vm=tools/rust-qa/windows-local/desktop-connection
python3 -B "$vm/install.py" "$windows_iso" "$python_zip" "$windows_package" \
  "$windows_receipt" "$new_evidence" --trial watch-exit --storage encrypted-local --guest-ram-mib 3072
python3 -IB "$vm/watch_exit.py" --verify "$new_evidence" "$windows_package" "$windows_receipt" --ram 3072
```

After the first mapping commits, the [console observer](watch_exit.ps1)
checks the exact watcher, profile, parent and desktop before stopping
that child. Verify the visible error and exit code, then restart watching
in the same window. Require a different worker, two distinct committed
mappings, one upload per file and the original settings.

## Watching the isolated desktop

After the standard account confirms that the credential medium is gone,
`python3 -B console.py SCRATCH snapshot` captures the current display on
the second private QMP Unix socket. `click X Y` addresses the original
pixel coordinates and `key alt-tab` selects a window through Windows.

For a snapshot batch, retain `observer-failure-N.json` and the incomplete
batch receipt. A retry in the same login cannot qualify as a clean restore.
After a failure in `Find-Control`, check the generated script against the
[shared editor observer](../../prototype/windows_editor.py). UI Automation
reads the current name from the live control on each access. Use one read
per node for both the empty-name check and the prefix comparison. Repeat
the batch with fresh observers and the same original package.

For a standalone run, if the connection-history observer exits with an error, inspect `observer-failure-N.json`
while the supervisor continues to enforce the resource limits. After correcting
the four observer inputs in the checkout, create an empty `retry-ui` file in
the printed scratch directory within four minutes. Each retry mounts a
uniquely labeled read-only DVD of just those inputs, whose hashes are
recorded separately. The standard user runs up to four total attempts with
the original packaged binaries and a fresh synthetic profile per attempt.

## Loss of the editor during upload on Windows

Run [the four pipe cases](../../prototype/editor-disconnect.md) in one
standard console with the Windows x64 ZIP at `07e3a7ef`. Use the original
double-build receipt. The [observer](pipe_loss.py) starts each case with
an empty temporary profile and a new loopback peer. Each peer holds a
different request open while the worker detects the editor's exit.
Check the console and Explorer before and after the four cases. Compare
the raw requests, mapping rows and account clocks with both synthetic
originals after exit and after each of two new starts. Require one late
upload on the first restart and none on the second. The earlier
`bc7b7918` ZIP is a failure control for this comparison.

The three trials below share a cold installation. Each runs in a separate
encrypted copy. Keep the same trial order for replay.

## Unchanged download on NTFS

The [metadata check](ntfs_unchanged.py) and [tray fallback](#start-without-a-notification-area)
can use separate restores of the same [cold snapshot](#offline-desktop-tests-from-one-cold-snapshot).
Use the [pinned Windows x64 package](candidate_pair.py) and a fresh output directory.

```sh
qa=tools/rust-qa/windows-local/desktop-connection
python3 -B "$qa/snapshot_batch.py" "$windows_iso" "$python_zip" \
  "$windows_package" "$windows_receipt" "$new_evidence" pipe-loss ntfs-unchanged no-tray --ram 3072
python3 -B "$qa/verify_snapshot_batch.py" "$windows_package" "$windows_receipt" \
  "$new_evidence" pipe-loss ntfs-unchanged no-tray --ram 3072
```

The first worker downloads an 8 MiB synthetic photo from guest loopback.
An independent handle then locks the entire data range. Require Windows
error 33 on a separate read of the first byte before a fresh worker scans,
and again on the last byte afterwards. The third worker scans with the
lock released. Both rescans must report one unchanged file and no pending
work, failure or transfer. Compare the NTFS identity, size, modification
time, mapping row and account clock at all three stops. Verify the original
SHA-256 before locking and after unlocking. The lock checks ordinary reads.
Windows memory-mapped access is outside this observation.

## Start without a notification area

Use the [fresh guest checks](../README.md) with the original Windows x64
ZIP at `07e3a7ef` and its double-build receipt. Run the offline trial with
one standard console account.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial no-tray --storage encrypted-local --guest-ram-mib 3072
```

The [observer](no_tray.py) leaves Explorer on Default and switches input
to a temporary desktop in the same session. It checks for the absence of
`Shell_TrayWnd` and starts the packaged editor with `--background` and
empty English settings. The editor must appear in front with a usable
**Quit** button. After minimizing it, launch the same profile normally.
Require the original window and process in front again, invoke **Quit**
through UI Automation and check both exit codes. Compare the NTFS file
identity and SHA-256 of the settings before and after the two launches.

Check `result.json` for the same Explorer process on return to Default,
closed desktop handles and removal of the temporary profile. Require the
accepted native result, guest shutdown and disk and key cleanup in
`installation.json`. This trial covers an unavailable tray at startup.
The [delivery check](#interrupted-uploads-and-explorer-notifications-on-one-offline-console)
in `clock-notifications` covers losing an existing notification area.
The `tray-restart` trial restarts the watcher from the tray.

## Interrupted uploads and Explorer notifications on one offline console

Use the [fresh guest checks](../README.md) and a new encrypted disk. Run the
[observer](clock_notifications.py) with the `07e3a7ef` Windows x64 ZIP
and its matching double-build receipt. Keep the original `8fb49b5` control
at `artifacts/rust/prototype/8fb49b5/windows-x64/immich-folder-watch-windows-x64.zip`.
The supervisor checks its archive, revision and worker digest before boot.
It stages only the older worker alongside the current product. The DVD
copies of the older Python and PowerShell console checks use the fresh
`IFW-DESKTOP-QA\ifw-ui` identity. Both compare the process session with
the active Windows console even if Explorer supplied no `SESSIONNAME`.
A conflicting session name, session zero or an inactive console fails
the check. The original source files stay unchanged.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial clock-notifications --storage encrypted-local --guest-ram-mib 3072
```

Leave the console idle. The standard user exercises four upload cases on
private profiles with loopback peers. Check both workers and the upgrade
after a refused mapping. Then compare the original two-commit interval
with recovery by each worker. For the live control only, the Windows
observer starts a read transaction before releasing the upload response.
The disposable database must use SQLite's delete journal mode. Once
the journal appears, the observer queues a shared NTFS lock on SQLite's
reserved byte using a read-only handle. The lock must be pending before
the observer ends its read transaction. This lets the old worker commit
the account time and blocks the next writer until inspection and process
termination finish. Require the journal to disappear, the account time
to advance and the initial rows and original file to survive.
Only SQLITE_BUSY can retry during the bounded clock read.
Run the [host controls](../../prototype/test_accepted_clock.py) with
`python3 -B -m unittest discover -s tools/rust-qa/prototype -p test_accepted_clock.py`.
Only an explicit missed interval in that
live control can repeat, up to eight observations per case. The report
retains each miss. Exhaustion or any other failure fails the comparison.

The same user clicks the hidden editor's failure warning and checks
both orders of the file and permission warnings. The final observer
interrupts its own Explorer process in the disposable guest and checks
the delivery warning, remaining watcher, accepted notification and cold
restart. The original observers restore the notification switches.
No desktop observation is retried. The serial report omits screenshots.
On failure, inspect `orderFailure` separately for the access-first and
sync-first directories. The fixed stage names indicate which markers
and screenshot files existed before cleanup. The guest keeps only the
PowerShell line numbers and numeric error code when available. The
staged order script adds one opening line before the original source.
Check the full stack against the staged scripts. Neither the marker
names nor the diagnostic record establish successful notification delivery.

Inspect `native-com1-result.json` for `clocks`, `missedIntervals`,
`notices`, `profilesRemoved` and an empty `errors` object. Require
`productObserverAccepted`, normal shutdown and cleanup in
`installation.json`. To replay the original serial report from the
repository root without launching a VM, run

```sh
python3 -IB - "$new_evidence" <<'PY'
import hashlib, json, sys
from pathlib import Path
sys.path.insert(0, 'tools/rust-qa/windows-local/desktop-connection')
import install
root = Path(sys.argv[1])
read = lambda name: json.loads((root / name).read_bytes())
raw = (root / 'native-com1-result.json').read_bytes()
stats = read('installation.json')
assert hashlib.sha256(raw).hexdigest() == stats['nativeDesktopSha256']
assert stats['desktop'] == read('desktop-ready.json')['desktop']
assert stats['completed'] and stats['scratchRemoved'] and stats['shutdownAcknowledged']
inputs = read('inputs.json')
assert inputs['trial'] == stats['trial'] == 'clock-notifications'
install.validate_result(inputs, stats['desktop'], json.loads(raw))
install.require_combined_checks(inputs, stats)
PY
```

## First launch with a private Immich server

Pass `--storage ram-zstd --trial real-immich` to the same installer to run
the first-launch trial on a fresh NTFS desktop. It places one generated
PNG on the read-only job DVD and saves its matching host copy as
`NEW_EVIDENCE/sample.png`. The two packaged executables and every observer
input are bound to the DVD manifest. The ordinary standard-account session
checks the manifest before starting the editor.

Connect the [host peer](../../prototype/shipping-handover/windows/first_launch_peer.py)
to the additional private serial socket as soon as the installer prints its
scratch directory and `immich.sock` exists:

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/windows/first_launch_peer.py \
  "$scratch/immich.sock" "$new_evidence/sample.png" "$peer_output"
```

The guest's COM3 handshake signals that the standard account has finished
setup. Once the host has checked its resource reserve and started its private
Immich 3.4.2 instance, it releases the waiting observer. Windows uses a
loopback listener for the product API connection. COM2 still serves the
separate guest-shutdown request. The host peer stays connected until QEMU
exits. A fresh guest READY after an observer retry starts another private
server for that attempt. If the peer itself has exited, verify its cleanup
and connect a new peer with its own output directory before mounting the
corrected observer medium.

Compare the peer's original and album after both editor exits with the
guest's saved asset ID, original bytes, NTFS identity and transfer time.
The reopened Overview must show one unchanged file. Keep the final host
server report with the guest's `result.json` and `installation.json`.

### First upload over HTTPS with Windows trust

Start the same fresh desktop with `--storage ram-zstd --trial real-immich-https`.
When the [HTTPS observer](../../prototype/shipping-handover/windows/https_first.py)
is ready, create an empty `load-observer` file in the installer's private
scratch directory. Wait for `observerDiscSha256` in `inputs.json`, then
start the host peer with the same socket, sample PNG and output arguments
as above.

The supervisor generates a one-day CA and a server certificate for
`localhost` in tmpfs. The DVD carries its public root and the TLS endpoint's
leaf certificate and key. The CA's signing key is discarded before the DVD
is mounted. The standard account first attempts Save and apply with the
HTTP exception off. The host checks its request count and empty Immich
library before acknowledging the refusal. The guest then adds the public
root to its own Windows certificate store and retries through the ordinary
editor. The test removes its root after the restart check. The serial relay
connects the loopback TLS endpoint to the isolated Immich container.

Compare the two editor launches and guest TLS report with the host's
`untrusted.json`, `upload.json` and `restart.json`. Check the photo,
album, NTFS identity and transfer time across restart. The guest and the
read-only test DVDs expire with the supervisor's private storage.

### Upload an original video over HTTPS

Use the [shared video generator](../../prototype/video_sample.py) to create the
synthetic 1280 × 720, 150-frame MP4. Pass that same file and keep its sibling
`video.json` for both desktop trials.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial real-immich-video --storage ram-zstd --video "$media/prototype-camera.mp4"
```

Use `load-observer` as in the photo trial. Once the verified DVD is mounted,
connect the video peer from another terminal.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/video_peer.py \
  "$scratch/immich.sock" "$new_evidence/prototype-camera.mp4" "$new_evidence/immich"
```

The guest checks four 32 KiB round trips over its private COM3 connection
before opening the editor. If their total exceeds 2.1 seconds, it sends
each real data chunk through a 32 KiB file on the dedicated 8 MiB RAM-backed
USB disk. The guest flushes the file and reports its digest and index over
COM3. The host reads only the verified preallocated extent, validates that
digest and acknowledges it before the guest overwrites the slot.
On the faster serial path the chunk bytes travel directly in COM3 frames.
The host prepares this test volume with dosfstools 4.2 and mtools 4.0.50,
separate GPL-3.0-or-later command-line tools. The HTTPS trial uses the host
OpenSSL CLI to issue the test certificates. The portable Windows package
contains the editor and worker from the double build.
The guest holds the first multipart chunk at its TLS listener until the
Overview shows the filename and upload progress. The peer sends the real
request body to Immich incrementally, acknowledges each ordered chunk,
and matches the multipart digest and embedded original before returning the
server's response. The video-specific multipart limit is 8 MiB. The usual
API and serial frame limits still apply to every other request. After each
editor exit it verifies the server's `VIDEO` type, asset ID, album and complete
original against the guest's NTFS file and persisted mapping. Read the
per-attempt `probe.json`, `stream.json` and `server.json` with the guest's
`result.json` and `installation.json`.

## Exchange photos with a private GNOME desktop

Use the same verified installation media and Windows x64 inputs as above.
Set `linux_desktop` to the extracted Linux x64 `immich-folder-watch` executable
from the same full revision. Keep both binaries, `REVISION.txt` and
`SHA256SUMS` together. Use a new evidence directory and a separate, unused
`peer_output` directory. Run one guest and one private GNOME session.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial paired-desktops --storage encrypted-local --guest-ram-mib 3072
```

In a second terminal, set `scratch` to the fresh installation's temporary
directory. As soon as `immich.sock` and `$new_evidence/inputs.json` exist,
connect the COM3 peer. Windows uses loopback only. COM2 remains available
for shutdown. The peer checks the two Linux executable hashes, revision
and three synthetic Windows inputs before starting a disposable Immich
3.4.2 instance. It reserves another GiB for GNOME beside the host reserve
and server limits.

Start the peer in the logged-in user's terminal. With systemd, use
`systemd-run --user --scope` from that terminal. A separate service
can lose access to the accessibility bus needed by the private GNOME
session. If the peer stops, confirm its disposable server was removed
before reconnecting with a fresh output directory.

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/windows/first_launch_peer.py \
  "$scratch/immich.sock" "$new_evidence/sample.png" "$peer_output" \
  --paired-gnome "$linux_desktop"
```

The standard account starts the first upload automatically. After the
first restart, the Windows editor selects bidirectional sync, checks the
unnamed and named scope hints and keeps an excluded child file on NTFS.
The [paired desktops](../../prototype/README.md#exchange-photos-between-gnome-and-windows)
then exchange the other two originals. After both commands exit normally,
select the completed peer attempt and check its receipts against the
original packages, native COM1 result and Windows shutdown.

During this exchange, the Windows relay holds the first album list
response after each successful original download or upload for two
seconds. A local file change can immediately start another scan.
Read the transfer counts before that scan replaces them. Require one
download with one unchanged file, one upload with two unchanged files
and three unchanged files after restart. A timeout reports the expected
and last visible counts. Keep failed attempts and compare a retry's
`retryInputs` with its actual scripts and synthetic photos.

```sh
python3 -IB tools/rust-qa/prototype/paired_desktops.py \
  "$new_evidence" "$peer_output/attempt-1" "$linux_desktop" "$windows_package" \
  > "$new_evidence/verified.json"
```

Retain `verified.json` only after a successful check. The replay compares
all three originals and album IDs, the two hosts' mappings and both
post-restart inventories. It reports the invalid-ID permission probe
separately from original downloads and requires removal of the encrypted
disk, its key and the guest's temporary directory.

## Folder scope and a manual scan after an external edit

Use the [pinned portable pair](candidate_pair.py), a new private evidence
directory and the [local Immich fixture](#first-launch-with-a-private-immich-server).
Run the installer on the host from the repository root.

```sh
vm=tools/rust-qa/windows-local/desktop-connection
python3 -B "$vm/install.py" "$windows_iso" "$python_zip" "$windows_package" \
  "$windows_receipt" "$new_evidence" --trial folder-scope --storage encrypted-local
```

Connect the peer in a second terminal when the printed scratch directory
contains `immich.sock`. Keep the output directory under the same evidence
root so that the peer can check both sealed originals.

```sh
vm=tools/rust-qa/windows-local/desktop-connection
python3 -B "$vm/folder_scope_peer.py" "$scratch/immich.sock" \
  "$new_evidence/external-original.png" "$new_evidence/immich"
```

This trial needs a fresh login. Only its seed copy of `session.ps1`
includes the additional dispatch entry. The [observer](folder_scope.py)
checks the standard script and derived copy against separate SHA-256
values. The verifier regenerates the copy and compares it with both
the recorded seed and the file read by the standard account.
The shared snapshot seed remains unchanged.

If the first profile fails, check the guest's error record in the private
installer log. A complete `IFW_SCOPE_V1` line adds a `folder` object with
the phase, step, combined script line, HRESULT, window and process
observations and receipt count. A missing count means the directory
could not be read. Other error text is discarded. The peer may see EOF
before the second profile contacts it. Preserve both logs and use a
fresh guest for another attempt. To exercise the PowerShell failure
paths in `test_folder_scope.py`, set `IFW_TEST_PWSH` to the local
`pwsh` executable.

On the first profile the [folder observer](../../prototype/windows_folder_default.py)
posts two root photos to a local fixture. The pre-existing nested photo
stays local. The observer uses UI Automation Invoke for the footer
buttons Save and apply and Quit. It checks the visible, enabled button
and foreground editor first. The editor enables subfolders and uploads a new child photo
before Quit and another after reopening. On a separate profile the
[manual scan observer](../../prototype/shipping-handover/windows/README.md#manual-scan-after-an-external-folder-change)
pauses monitoring and uses the packaged worker to change the source.
The first scan must fail and reloading must leave the editor idle.
Neither action may contact Immich. The explicit scan after reload must
upload only the externally selected original. The peer checks the same
asset and original bytes again after restart.

After both commands exit successfully, compare the ZIP, original COM1
report, five COM3 observations, NTFS identities, SQLite mapping, server
cleanup and normal Windows shutdown. When using `--guest-ram-mib 3072`
for the installer also pass `--ram 3072` to the verifier.

```sh
python3 -B "$vm/verify_folder_scope.py" "$new_evidence" "$windows_package" \
  "$windows_receipt" "$revision"
```

Use a new guest after a failed observation and retain the original
evidence. Run `python3 -B tools/rust-qa/windows-local/desktop-connection/test_folder_scope.py`
for the synthetic checks without a guest or server.

## Change the selected album of a Windows mirror

Start the portable editor trial on a fresh NTFS guest. Use a new evidence directory.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial album-selection --storage ram-zstd
```

Once the installer prints its scratch directory and creates `immich.sock`,
connect the peer in a second terminal. The test image is the sealed
`sample.png` next to `inputs.json`.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/album_selection_peer.py \
  "$scratch/immich.sock" "$new_evidence/sample.png" "$new_evidence/immich"
```

The host puts one PNG into two albums of a private Immich 3.4.2 instance.
The standard user's editor receives it from the first album, changes that
folder to the second album with **Save and apply**, quits and starts again.
Check the three phases in `result.json` against the host's
`immich/attempt-1/server.json` and the shutdown in `installation.json`.
The original download and the byte comparison each read the same asset once.
The restart preserves its NTFS file ID, SQLite row ID, transfer time and both
memberships with zero additional reads of the original and zero uploads.
The [GNOME trial](../../prototype/README.md#named-bidirectional-album-on-gnome)
uses the same Immich setup and checks.

## Three folder modes

Start a fresh desktop and use one standard-account profile for Upload all,
Upload new and a named bidirectional mirror against private Immich 3.4.2.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial three-folders --storage ram-zstd
```

In another terminal, set `scratch` to the private directory printed by the
supervisor. When the [desktop observer](../../prototype/shipping-handover/windows/three_folders.py)
is ready, create an empty `load-observer` file in that directory. The host
hashes the packaged binaries, observer scripts and five local test photos
and attaches the read-only DVD. The two photos published to the mirror
are staged separately on the host. Once `inputs.json` records all seven
photo digests and `observerDiscSha256`, connect the host peer.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/three_folder_peer.py \
  "$scratch/immich.sock" "$new_evidence"
```

The standard-account session releases the host peer over COM3. The host checks
the RAM reserve before creating the isolated server. The editor connects to
guest loopback and the peer forwards its HTTP requests to that server.
The host checks the uploads, original downloads, bytes, IDs and album membership
against the NTFS snapshots before stopping, while paused, after resuming,
on a new live arrival and after an ordinary desktop restart. A retry in the
same guest starts with a fresh server and profile. Each server attempt has
its own directory under `immich`. Compare its six phase receipts and
`server.json` with the guest's `result.json`. Check the project's container,
network and volume cleanup in `cleanup.json` and the guest shutdown in
`installation.json`.

### Updating the portable directory with login startup enabled

Use the previous and current Windows ZIPs and their matching double-build
receipts. To exercise the switch to LLVM-MinGW, take
`immich-folder-watch-windows-x64.zip` and `windows-package.json` from the
`windows-payload-x64-0caf81653c615fa148419f7e68d19b46aa8a39ba` artifact as
the previous version. The pinned redistributable supports that MSVC
predecessor. Expect System32 VCRUNTIME140 in the original editor and
watchers, then System32 UCRT in each relocated editor and watcher during
update, login and restart. Run the separate [fresh desktop
trial](#portable-start-on-a-fresh-windows-desktop) to prove startup in
the absence of that installation. Both LLVM-MinGW trials await local execution.

The standard account enables login startup in the old editor.
Check the native Startup shortcut's target, arguments and working directory
after opening the update, then compare the running processes and watched
photos with the original profile.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial three-folders --storage encrypted-local \
  --portable-update-from "$previous_zip" "$previous_receipt" "$vc_redist_x64"
```

For the update from `6db0f777` to `589014bd`, use
`windows-x64/immich-folder-watch-windows-x64.zip` and `checks/windows-package.json`
under `artifacts/rust/prototype/6db0f77` and `artifacts/rust/prototype/589014b`,
respectively. The previous ZIP has SHA-256
`53fa0808f207b2d5c1ebc031c69f288641c7d3649094e9e0b2f504eb1de4b9be`.
The [accepted archive hashes](runtime_disc.py) also cover earlier controls.

For the update from `170eb55a` to `e9113400`, add
`--check-launch-aliases --check-portable-login-peer --check-cleanup-permissions`.
Pass the [Job Notebook build](../../desktop-consumer/README.md) from the
new revision with `--consumer-build DIRECTORY`. The console signs in again
and Explorer starts the relocated editor. Check the original profile, all
five asset IDs, the unchanged transfer clock and one subsequent upload.
After the editor quits, the guest runs the
[permission checks](../../prototype/shipping-handover/windows/README.md#optional-and-required-album-permissions-on-windows)
from that same executable in three separate test profiles. A fourth
[URL change trial](../../prototype/shipping-handover/windows/changed_url.py)
checks that the new endpoint receives no connection before explicit
key entry, then verifies Apply and one original on the new endpoint. Compare
`cleanup-permissions.json` with the logged-in editor path and session.
The host records the login and permission checks separately. A failure in
the second check leaves the login result available for inspection.

Repeat this check for each candidate in a fresh interactive session. Leave
the mouse and keyboard idle. Before clicking or scrolling, the observer
rechecks the original process, foreground window, pointer and UI Automation
bounds. If the editor stays in the background after sign-in, the observer
can ask the shell once per action to activate the original process by ID.
After eight foreground refusals it can also request one switch to
the original window on the active console. Before the first action only,
after 12, 24 and 48 consecutive refusals, it can ask UI Automation for
focus on the unique visible **Folders** or **Connection** button in that
window. It checks the button's name, role, owner and keyboard availability.
None of these requests proves focus. The observer discards the old control
and repeats the ownership, foreground and control checks before
input, including keyboard events. Keep the action number, foreground
category and activation results if the original editor remains unavailable.
A missing target after 120 attempts or 18 seconds of retries fails
the phase. Keep the error, phase and login receipt. Do not retry with a
blind click or use an earlier session's permission report.

To compare a server that compresses its album inventories, use the
`589014bd` ZIP as the previous package and add
`--check-portable-login-peer --check-encoded-inventory`.
The post-login relay returns the real private Immich JSON with gzip and
records the asset ID in its compressed upload reply. Match that ID with
the sixth local mapping and the server's original. After the editor quits,
the same standard user runs both packaged workers on new NTFS profiles.
The [worker comparison](../../prototype/encoded_inventory.py) checks seven
valid responses across restarts. Truncated and damaged inventories must
preserve the mapped file until the peer supplies a complete inventory and
confirms the asset is trashed. The native receipt includes both worker
hashes, the local file identities, mapping rows and response hashes.

Use the signed offline runtime below and the private Immich peer above. With login
disabled, the observer opens the new program while the original still runs
and verifies the shortcut list, disabled setting and original watcher. The
editor then enables its original shortcut and repeats the foreground launch. For a second comparison,
it closes the old program, restores the original shortcut bytes, moves the old
folder away and opens the new version. The first launch through the updated
shortcut uploads a new original. The next launch compares all five mappings.
The updated Windows package is extracted under `Portable Größe 50%=Fotos`.
Check that the shortcut target, working directory and running editor retain
that exact name after the second sign-in.

Add `--check-portable-login-peer` to keep the same private Immich instance
through sign-out. After the second Explorer login, the standard account
reopens the relay on the saved loopback port. Its autostarted watcher must
read an album and retain the five asset IDs and account time. The observer
then places `all-after-login.png` in the original upload folder. Immich must
return its original bytes from the same account and place it in `QA All`.
The observed upload/download totals must move from 3/2 to 4/2. Cross-check
the native and server receipts with the following command.

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/windows/portable_login_peer.py \
  --verify "$new_evidence/inputs.json" "$new_evidence/native-com1-result.json" \
  "$new_evidence/immich/attempt-1/login-server.json"
```

In a new trial, `windowsLogin.processLifetime` in the native receipt
records Explorer, the editor and its worker before and after the transfer.
The observer keeps handles to all three until the upload completes. Check
their executable paths, creation times, parent processes and the complete
profile argument. The two logon SIDs must differ. Windows can reuse a PID
after a process exits. The server receipt must show exactly one new upload
request and the corresponding asset ID and original bytes.

The local Windows Server 2025 x64 trial on December 7 upgraded `1869f8e1`
to `d5d06cb0`. Login startup remained off when the new executable first
opened. With startup enabled, the new Explorer process launched the editor
from `Portable Größe 50%=Fotos` with the original profile argument.
The signed-in watcher retained all five asset IDs and the account time.
The independent server observed three uploads and two downloads before the
new photo, then four uploads and two downloads. The new original and its
album membership matched the native worker receipt. Job Notebook passed in
the same guest. The full receipt is
`artifacts/rust/prototype/d5d06cb/checks/windows-portable-update-2/verified.json`,
SHA-256 `dcd68c9edb4ec980f1e78f22690ec5990ea9671109e32c014bd6b9da39f44d7e`.

On December 10, the same trial upgraded `d5d06cb0` to `233e8242`.
Opening the new editor with login startup disabled left the Startup folder
empty. With login startup enabled, the next Explorer session started the
relocated editor from `Portable Größe 50%=Fotos` with the original profile.
All five existing mappings and the account time survived sign-in. Immich
confirmed the next photo in `QA All`, bringing uploads from three to four
with downloads still at two. Job Notebook passed and the guest shut down
normally. See `artifacts/rust/prototype/233e824/checks/windows-portable-update/verified.json`
(SHA-256 `40bdb40588ea30814e2451a3665dceebe890e7ea4c5d8b51d117a4a25265c32b`).

The guest then signs out of the standard account. After
`relogin-requested.json` appears, inspect `console.py "$scratch" snapshot`,
send `console.py "$scratch" key ctrl-alt-delete` when Windows requests it
and inspect another snapshot. When Windows shows the password field for
`ifw-ui`, create an empty `enter-standard-login` file in the scratch directory.
The supervisor types the temporary account password from memory. The second
interactive logon checks the Explorer session, image and arguments started by
Windows, child watcher, shortcut command, original asset IDs and account clock.
For an independent tray and hidden-job check in this same guest, also pass
`--consumer-build DIRECTORY` with the verified Job Notebook compiler output
from the same commit. Its result is recorded separately under `jobNotebook`.

Add `--check-build-language` to open the relocated editor after the login proof
using a synthetic .NET profile imported with `language: eN`, then an explicit
profile with `language: DE`. The observer checks the selected language and
the local version shown before and after the manual update check. A loopback
proxy refuses the release requests. Compare `build-language.json` with
`portable-signin.json` for the executable and Explorer session.

### Manual scan in two languages on Windows

Run the standalone language checks with `--trial build-language`,
the ISO, embedded Python, repeated Windows package and receipt, and a fresh
evidence directory. Create the empty `load-observer` marker in the guest
scratch directory after `desktop-ready.json` appears. This trial uses one standard account and a
refusing loopback HTTPS proxy. Its observer reads the selected text from
the native language control and the header before and after the manual
update check. The guest SHA-256 report binds both program files to the
portable archive. A new observer disc can retry in the same guest after a
reported failure. The observer checks the original donor directory, settings
file and database against its private fixture identity before reusing them.

The standalone trial also runs a [manual scan](../../prototype/shipping-handover/windows/pending_scan.py)
in a third private profile. It enables notifications and turns off Do Not
Disturb for this disposable account, then restores both switches. Leave
the console unlocked and the pointer idle. After the empty scan, the
[Windows observer](../../prototype/shipping-handover/windows/pending_scan.ps1)
stops watching and requests a scan while a synthetic JPEG grows every
50 ms past the three-second readiness deadline. The popup check refreshes
the list of Shell processes in the test session on each sweep. The first
notification can arrive from a process absent at the start of the scan.
Retain the observed process IDs and both visible messages. A callback
alone cannot confirm which message was visible. In the same window,
check **Sync error**, the diagnostic and the pending row under **Last
scan** in English, German and English again. The observer discards the
language draft by reloading the saved settings while still paused. Check
the original configuration file, unchanged history and zero uploads
before requesting a second scan of the stable file.

Read `pendingScan` in `native-com1-result.json`. Compare the raw labels
in `phases`, the warning and completion banners, the single upload hash,
the original NTFS file ID, the mapping and the account clock. In
`phases.languages`, require both `toGerman` and `toEnglish` to report
Collapsed, Expanded, Collapsed and Expanded in order. Each expansion must
show the target choice. This checks Windows UI Automation directly.
Use the [pointer observer at 9a9fe755](https://github.com/VoltKraft/immich-folder-watch/blob/9a9fe755/tools/rust-qa/prototype/shipping-handover/windows/pending_scan.ps1)
only to repeat the earlier pointer control. The
cumulative `shown` counts should be 0 after Stop, 1 after the pending
scan, 1 after reload, 2 after retry and 2 after Quit. These count
Explorer show callbacks only. Banner text comes from the visible Shell
surface. Hidden or timed-out callbacks cannot establish a display, and
Windows can suppress a submission before display.

For both forms of the language trial, leave the local x64 console unlocked
and the keyboard idle. In each editor the observer uses UI Automation to
focus Overview while Settings is open. It sends Tab twice to reach Folders
and Connection, then Space to open Connection. It focuses the Immich API
URL field, sends Tab to the masked API key field and Shift+Tab back to the
URL. Each input requires the original foreground window. No key value is
entered or read. Compare the localized names, roles, password flags, focus
and editor PID in each case's `navigation` array. The standalone result is
in `native-com1-result.json`. The portable sign-in result is in
`build-language.json`.

Use the [portable NVDA trial](../../prototype/shipping-handover/windows/screen-reader.md)
on a separate fresh guest to check speech requests, keyboard focus and
the protected API key field in both editor languages.
Use separate guests for [Japanese composition](../../prototype/shipping-handover/windows/product-ime.md)
and [mixed DPI](product-display.md). Only the latter uses a restricted
loopback RDP connection.

The host requires both keyboard traces. For offline replay of archived
language-only reports, pass `legacy=True` to `build_language.py`'s
`verify` function. Those reports cover the earlier checks only. UI
Automation focus and keyboard navigation leave screen-reader speech and
IME input to separate native trials.

Add `--check-realtime-history` to compare the two packaged workers on the
same NTFS guest after the transfer checks. Each worker connects to a
loopback Socket.IO fixture in its own temporary profiles. The host checks
the saved events from each process and its package digest in
`native-realtime-result.json`. A separate failure report preserves a failed
comparison while Windows continues through sign-out and the login check.

Add `--check-launch-aliases` to run two more launches in the signed-in
session. The observer starts the editor with `--AUTOSTART` and the packaged
starter with `--BaCkGrOuNd`, each with the previously selected profile. It
counts visible editor windows before foreground activation, then opens and
quits the same editor with its original watcher. Both observations are saved
under `windowsLogin.launchAliases` in the native report.

### Portable start on a fresh Windows desktop

Run this LLVM-MinGW acceptance test locally. Windows execution is pending.
Use a fresh German Windows Server 2025 x64 Desktop Experience guest with
the verified ISO, embedded Python, repeated x64 ZIP and matching
`windows-package.json` from the same revision. Reserve 51 GiB for encrypted
local storage. Use a new evidence directory, the isolated standard account
and synthetic PNGs. Leave the VC redistributable and previous ZIP out of
this trial.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial three-folders --storage encrypted-local --system-ucrt
```

[Load the observer and connect the private Immich peer](#three-folder-modes)
as soon as the desktop is ready. Python keeps its own DLLs outside the
product PATH. The packaged starter must open the editor twice, first
with an explicit profile and then using the saved default. Expect both
exits to be zero without a prerequisite dialog or installation. In
`result.json`, compare `runtimePrerequisite.before` and
`runtimePrerequisite.after`. Both must show identical launcher and system
UCRT hashes, no installed VC runtime and empty registry views.
Each editor and watcher in `sessions[].runtimeImages` must load
`C:\Windows\System32\ucrtbase.dll`. Check the six Immich observations,
normal Quit, shutdown and cleanup as in the three-folder trial.

#### Archived MSVC starter

Use the following comparison only with a historical MSVC candidate.

Use the Microsoft x64 v14 Redistributable whose SHA-256 is
`9c02c9ed120f671b900e6b9471d890e3b2414117a7e53f4ae2e855466fa2b7c9`.
Pass the archived `232be0d` ZIP and its double-build receipt as the control.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial three-folders --storage encrypted-local \
  --runtime-control "$previous_zip" "$previous_receipt" "$vc_redist_x64"
```

Attach the observer and private Immich peer as in the three-folder trial.
The standard user's product processes inherit the normal Windows PATH.
The QA account runs its separate Python interpreter by absolute path.
Both programs from the older ZIP must report loader status `0xc0000135`.
The new starter must show its native prerequisite dialog and exit when the
user cancels. Check the private profile path and Downloads directory at this point.
A second launch selects OK and records the exact Microsoft address if it is
visible in the default browser or the launcher's fallback dialog.
The test then requests one installation of the pinned, signed Microsoft file
from the guest's administrator-owned directory. Windows records its signature,
exit code and the version and hash of the newly installed system DLL.
The standard account starts the new launcher twice from a directory with
spaces. Its first invocation passes a profile path with spaces. On each launch
the observer identifies the child editor from the starter PID and executable
path. It records the DLL actually loaded by the editor and each live worker.
Compare `runtimePrerequisite` and both `sessions` in the guest report with
the six Immich checkpoints and the shutdown record.

## Guided switch from installed WPF and return

Use the fresh 2 GiB desktop to exercise the installed 3.0.4 application, its
removal, the portable editor's guided profile switch and the return to WPF.
From the repository root, reuse the ISO, embedded Python and Rust ZIP/receipt
arguments above:

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial guided-handover --storage ram-zstd \
  --msi artifacts/rust/legacy-installer-inputs/v3.0.4/immich-folder-watch-3.0.4-win-x64.msi \
  --powershell artifacts/rust/local-windows-server-2025-x64/tool-inputs/PowerShell-7.7.0-win-x64.zip
```

The host verifies the MSI against the recorded release digest and places it
on its own permanently read-only DVD. The Windows provisioning account installs
the release with Windows Installer. The standard account runs the installed WPF
and packaged Rust applications in its Explorer session. When the [observer](../../prototype/shipping-handover/windows/fresh_guided.py)
is ready, create an empty `load-observer` file in the installer's printed
scratch directory. The supervisor hashes the sources listed in
[guided-observer.json](guided-observer.json) and inserts the complete job DVD.
It records the package, PowerShell and disc digests in `inputs.json`.
The guest checks each member before proceeding. Its HTTP peer uses guest
loopback. This trial has a 50-minute upper bound.

The standard observer closes all product processes before requesting ordinary
uninstall and reinstall. A SYSTEM task checks two fixed marker filenames in
order. It ignores their contents, uses the pinned release DVD and records
the Windows Installer exit, product state, installed executable digest, MSI
log digest and Authenticode status in the administrator-owned runtime
directory. The session sends the three MSI receipts separately over COM1,
followed by the original UTF-8 bytes from the desktop observer. The host
checks the MSI records against the observer's copies. This preserves the
seven fractional digits of the account clock in each transfer record.

### Windows contrast before confirming a WPF import

Use a fresh offline console with the same guided handover inputs.
Pass `--trial guided-handover --contrast --storage encrypted-local --guest-ram-mib 3072`
instead of the RAM storage options above. Load the observer after
`desktop-ready.json` confirms the standard account and absent preparation
disc. Keep the two-session test separate.

The [contrast observer](guided_contrast.py) checks the Connection tab,
URL label and disabled Save button in the ordinary editor. Compare
the rendered colors with Windows in both contrast themes and check
the original pixels after restoring the previous theme. Open the
guided import prompt with the dark palette, then quit without accepting.
Require unchanged WPF files and an unclaimed profile before starting
the ordinary import and return. The host checks both the pixel evidence
and the Windows Installer receipts.

### WPF and Rust in two sessions of the same Windows account

Use one fresh encrypted guest, the archived 3.0.4 MSI and the matching
portable x64 ZIP and receipt. This opt-in variant requires `sdl-freerdp`
on the host. The [RDP client](service_rdp.py) checks the listener certificate
against the console receipt and forwards one host loopback port to the
restricted guest. The shipping installer checks the sole expected emulated
adapter and the protected peer scripts at each MSI operation. Ordinary guided
trials still require zero adapters.

```sh
msi=artifacts/rust/legacy-installer-inputs/v3.0.4/immich-folder-watch-3.0.4-win-x64.msi
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial guided-handover --wpf-rdp-guard --storage encrypted-local --guest-ram-mib 3072 \
  --msi "$msi" --powershell artifacts/rust/local-windows-server-2025-x64/tool-inputs/PowerShell-7.7.0-win-x64.zip
```

After `desktop-ready.json` arrives, create the empty `load-observer` marker
in the printed scratch directory within 12 minutes. Keep both sessions
connected until the result arrives. Use a fresh guest for another attempt.
The [observer](wpf_rdp.py) requires all of the following in one pass.

1. Installed WPF uploads a synthetic photo. The Rust editor refuses the
   installed MSI. Before uninstall, the observer retains a byte-checked copy
   of the installed WPF executable and its dependencies in the private profile.
2. With the MSI removed, that copy opens the original donor in the console.
   A fresh startup reconciliation log and the displayed account time must
   match the live window before the RDP worker tries to import. Require the
   specific all-sessions refusal, unchanged database and WAL during the
   attempt, no transfer and ordinary WPF Quit. WPF initializes SQLite even
   on reopen. Compare the database file identity, all four tables and config
   across that restart, then pin the stopped donor bytes for the whole switch.
3. Perform the ordinary guided import, upload and restart. The packaged
   RDP watcher now holds both NTFS locks. A second console WPF start must
   display its configuration-load failure. Check sharing violations before,
   during and after that launch, a normal Quit and zero WPF uploads.
   The same watcher uploads one new photo, exits on `stop` and releases
   both locks and the original configuration.
4. Restore the checkpoint and reinstall WPF. Require the third transfer's
   displayed time, a fourth transfer, unchanged history on reopen and
   normal guest shutdown. Inspect the two session IDs, PIDs, creation times,
   original COM1 report and MSI receipts with the standalone verifier.
   It also requires shutdown acknowledgement, scratch removal and disposal
   of the encrypted test disk and its key.

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/windows/verify_fresh_handover.py \
  "$new_evidence" "$msi" "$windows_package" --guest-ram-mib 3072 --require-wpf-rdp
```

### Recover the imported database after a write is interrupted

For an additional 3 GiB comparison, select `--guest-ram-mib 3072` at
launch and pass the same argument to [the verifier](../../prototype/shipping-handover/windows/verify_fresh_handover.py).
It checks the fixed base memory and rejects hot-plugged memory. Record
the measurement separately from the default 2 GiB trial.

Use the guided-handover command above with `--storage encrypted-local` and
`--hot-journal-control "$zip_05fbacc" "$receipt_05fbacc" artifacts/rust/rw03-mapping-interruption/ea8b464`.
After the first Rust upload and editor shutdown, a separate SQLite process
updates a mapping in the private import, flushes uncommitted pages to NTFS and
is terminated. The observer checks the changed database, published rollback
journal and a copy recovered independently with SQLite. The earlier worker
must refuse twice and preserve both files. Reopening the Rust editor must
recover the original mapping rows and account clock, retain the two interrupted
files and preserve the original database and photo file identities.

The reinstalled WPF application reads the checkpoint, uploads a third photo
and reopens it without repeating the transfer. In the same guest, both packaged
workers then open copies of four recorded interruptions and a freshly
interrupted NTFS database with several published journal headers. Compare each
recovery with SQLite, the initial checkpoint, a new upload and the following
restart in the returned `native-com1-result.json`. The two packaged workers,
the original capture hashes and the uploaded bytes are recorded in the result.

Add `--hot-space-control "$zip_1b217e4" "$receipt_1b217e4"` to compare a
failed recovery copy on a separate 32 MiB NTFS removable volume. The host
formats a new file under its private tmpfs and writes a random marker. The
guest checks the removable drive type, filesystem, label, size and marker
before reserving space. Each worker receives a private copy of the same
interrupted database and a 224 KiB configuration. With about 128 KiB free,
check the two failed attempts, their unfinished backup files and both original
database files. Release the reservation and reopen the same profile twice.
The first start uploads one photo and the second must preserve its transfer
clock. The returned `boundedRecoverySpace` record contains the remaining
space, generation contents, native file identity and both package revisions.
An observer retry resumes the successful guided phases on the same NTFS
volume. Read the native startup, import, transfer and return results together
with the installation receipt, guest shutdown and RAM-disk cleanup.

### Replay the guided recovery comparisons

After shutdown, use the [host verifier](verify_guided_recovery.py) with
the original 3.0.4 MSI and the directory containing the portable x64 ZIP
and its double-build receipt. Keep the archived control ZIPs, receipts
and interrupted SQLite files. Run one command for each fresh guest.

```sh
vm=tools/rust-qa/windows-local/desktop-connection
revision=bc7b7918849bf5d16f182fd3b583315599b774b5
payload=artifacts/rust/prototype/$revision/local-1216/windows-payload-x64
python3 -B "$vm/verify_guided_recovery.py" "$hot_run" "$msi" "$payload" "$revision" hot-space
python3 -B "$vm/verify_guided_recovery.py" "$first_run" "$msi" "$payload" "$revision" first-start
python3 -B "$vm/verify_guided_recovery.py" "$rollback_run" "$msi" "$payload" "$revision" membership-rollback
```

The verifier checks the original COM1 records, staged workers, captured
database and journal pairs where applicable, the WPF return, encrypted
disk disposal and normal shutdown. The replay requires the exact controls
for the requested case. A power cut requires the [separate guest
procedure](powercut/README.md).

### Prepare the WPF return in Settings

Use the guided-handover command above with `--trial guided-return` and a new
evidence directory. If the host cannot reserve the compressed RAM disk,
use `--storage encrypted-local` with the same pinned media. The guest
has no network adapter. After normal shutdown the verifier checks the
removal of the scratch directory and encrypted disk and the destruction
of its key. Keep the host memory and disk reserves in place.

The private peer refuses a new photo from an upload-new
folder. Use the ordinary editor to prepare the return copy, verify the refusal,
then allow that photo and repeat from the same window. Compare the two files
in the displayed directory with the sealed generation. Reinstall WPF in the
guest, reopen the exported pair, transfer one further photo and restart WPF.

For the second return after a transfer, deletion and date repair, add
`--checkpoint-iso "$reader_iso"` to the encrypted-local guided-return
command. Use the original `prototype-win-77977c7/checkpoint/inputs.iso`
under `artifacts/rust/local-windows-server-2025-x64/20261130/`.
The [checkpoint observer](../../prototype/shipping-handover/windows/guided_checkpoint.py)
checks the ISO and extracts only the pinned .NET reader and runtime.
The packaged Rust worker supplies the new history. After both ordinary
WPF starts finish, the observer sets the stopped synthetic profile aside
and checks three generations with the reader. Compare the upload,
download, recoverable trash and corrected NTFS times. Reopen the last
generation twice with the installed WPF application. Only the first
start should download the extra original. The observer restores the
previous test profile and compares its identity and rows.

Add `--require-checkpoint-return` to the
[`verify_fresh_handover.py`](../../prototype/shipping-handover/windows/verify_fresh_handover.py)
command with the same guest RAM setting. Require the separate
`checkpointReturn` summary. The supervisor saves the original COM1 report,
checks the additional return independently and records `checkpointReturnAccepted`.
A failed extra return permits normal guest shutdown and fails the run.
The installed WPF visits use the same local tray Quit scripts after
checking all three files against the read-only medium.

### Repeat the import after WPF transfers

Use the same command with `--trial guided-repeat` and a new evidence
directory. This runs the entire first switch and return on a fresh NTFS
volume. After WPF uploads the third photo and quits, the standard account
requests one final uninstall of the original MSI. Only the read-only setup
medium selects this additional `remove-again` stage during provisioning.
The host verifies all four MSI operations against the guest's serial records.
Follow the [second guided import](../../prototype/shipping-handover/windows/README.md#import-again-after-returning-to-wpf)
to compare the original Rust profile, the WPF account clock and the next
upload across another ordinary Rust restart.

To check a large album mirror on the same NTFS guest, pass
`--album-control PREVIOUS_PACKAGE PREVIOUS_RECEIPT` with `--trial guided-repeat`.
Use the double-built `5b4bdbe` package for the control. After completing the
desktop switch, the standard account starts each packaged worker on separate
synthetic 512- and 513-directory mirrors. The supervisor compares the
reported worker revisions and digests, and saves
`large-album-directories-previous.json` and `large-album-directories-current.json`.

### Compare a large filtered sync folder on NTFS

Run the current Windows x64 package through the second guided import, then
compare its worker with the double-built `87319f0` package in the same standard
account. This trial uses the default 2048 MiB of guest RAM.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial guided-repeat --storage encrypted-local --msi "$shipping_msi" --powershell "$powershell_zip" \
  --sync-inventory-control "$previous_windows_package" "$previous_windows_receipt"
```

Supply the observer DVD as for the guided import. The
[worker comparison](../../prototype/large_sync_inventory.py) counts 100,000
and 100,001 entries before scanning each fresh profile. At the larger size
the current worker must upload and download the two originals, preserve the
mappings after an interrupted remote inventory and reopen without a repeat
transfer. A subsequent local deletion must wait for a complete inventory
before trashing the mapped photo. The previous worker must reproduce its
original refusal. Each fixture and its NTFS temporary directory are removed.

The host checks the job nonce, both packaged worker hashes and the exact
guided desktop receipt over COM1. Find the per-worker results in
`large-sync-inventory-previous.json` and `large-sync-inventory-current.json`.
Check `inventoryComparisonAccepted`, normal guest shutdown and scratch cleanup
in `installation.json`. Use a separate run for the 512-directory album comparison.

## Live membership changes and Windows naming rules

Use the [fresh guest checks](../README.md) with the original `07e3a7ef`
Windows x64 ZIP, its matching double-build receipt and an empty output
directory. The [worker observer](album_names.py) runs on a separate
encrypted NTFS console without a network adapter. It shares the package
pins and standard-account preflight of the clock trial. No older package
or real Immich instance is required.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial album-names --storage encrypted-local --guest-ram-mib 3072
```

The standard user runs the [257-photo worker](../../prototype/large_album_unassign.py)
against a private loopback peer in six fresh profiles. Compare the first
and last memberships, an edit, an identical replacement, a recreated
album and a write through the original open handle after recovery.
Check the native IDs, hashes, mapping rows and errors after restart.
Keep the stopped-worker case in `offline-membership` and the restoration
before the move in `ntfs-unlink`.

The same guest checks three unsafe remote filenames, the twelve
filename collisions, seven album title cases, directory ownership and
the reserved-title suite. The separate `separators` report follows
`Family\2026` into `Family_2026`, then introduces an underscore title.
Check independent downloads, both original IDs and stable rows through
a title correction and restart. This worker test uses a synthetic second
album. The [real Immich desktop upgrade](../../prototype/shipping-handover/windows/README.md#a-backslash-and-an-underscore-in-windows-album-titles)
remains a separate observation.

Replay the raw serial bytes from the repository root. Keep the original
failure report if `errors` names any case. Require the complete set of
observations, profile cleanup, normal shutdown and scratch removal.

```sh
python3 -IB - "$new_evidence" <<'PY'
import hashlib, json, sys
from pathlib import Path
sys.path.insert(0, 'tools/rust-qa/windows-local/desktop-connection')
import install
root = Path(sys.argv[1])
read = lambda name: json.loads((root / name).read_bytes())
inputs, stats = read('inputs.json'), read('installation.json')
raw = (root / 'native-com1-result.json').read_bytes()
assert inputs['trial'] == stats['trial'] == 'album-names'
assert hashlib.sha256(raw).hexdigest() == stats['nativeDesktopSha256']
assert stats['desktop'] == read('desktop-ready.json')['desktop']
assert all(stats[k] for k in ('completed', 'uiResultAccepted', 'shutdownAcknowledged', 'scratchRemoved'))
install.validate_result(inputs, stats['desktop'], json.loads(raw))
install.require_combined_checks(inputs, stats)
PY
```

## Album membership changed while Windows was offline

Use the fresh encrypted local disk with the German Server 2025 x64 ISO,
the archived Python runtime and the two verified portable packages.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$current_zip" "$current_receipt" "$new_output" \
  --trial offline-membership --storage encrypted-local \
  --membership-control "$zip_76d04ef" "$receipt_76d04ef"
```

In the standard account the [portable comparison](../../prototype/cold_album_membership.py)
reopens two named albums after removing one membership on a private HTTP
peer. It also checks a replaced local file, a recreated album, a profile
from the previous worker, an incomplete inventory and a restored membership.
For a locally uploaded photo it stops the watcher immediately after the album
assignment. It compares both workers again after changing the membership.
The [257-photo comparison](../../prototype/large_album_unassign.py) downloads
the last photo in a second batch, stops the worker and changes its album
membership. The next worker recovers that original and retains the other 256.
The [desktop observer](offline_membership_ui.py) quits the ordinary editor
and waits for its watcher to exit before changing the membership. On the
next launch it reads the visible Overview, the recovery file's NTFS identity,
the surviving local copy and its mapping.

Compare `result.json` with `native-com1-result.json`. The report records both
worker hashes, the job nonce, the album and asset IDs, and the original file
hashes. The `desktop` section contains the two Overview reports, editor and
watcher process IDs, and the recovery path relative to the first folder.
Verify guest shutdown and disk, key and scratch cleanup in `installation.json`.

## Interrupt a local album recovery

Run the packaged x64 worker and its 5ec834d control in the same disposable
NTFS standard account. Use the same ISO, Python runtime and encrypted local
storage as the offline membership trial.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$current_zip" "$current_receipt" "$new_output" \
  --storage encrypted-local --trial membership-interruption \
  --membership-control "$zip_5ec834d" "$receipt_5ec834d"
```

The [guest observer](membership_interruption.py) reads the old worker's own
tombstone through SQLite. It terminates the child scan when that row becomes
visible. If the file has already moved, the observer applies just the three
observed tombstone values to a second, previously synchronized profile. That
profile retains its own original NTFS objects, account clock and membership
history. The report identifies the actual process exit and which state each
packaged worker reopened. The old worker receives the original ID from the
duplicate upload and re-adds it to the album.

The upgrade also compares the most recent recovery database with the original
two synchronized rows and account clock. With their saved membership records
available, the candidate must recover the same NTFS file. A separate profile
retains the backup but has its two-slot membership history taken aside before
restart. That case checks for a visible filename-specific failure and
preservation of the local photo and remote membership across two scans.

For the corrected release the private HTTP peer pauses the original response
while the observer reserves a SQLite writer. The test stops the watcher after
its pending record exists and the original file is still in place. In a second
profile it releases the reservation and stops the watcher when the original
leaves the mirror. If the watcher has already committed, the observer restores
the previously saved pending record and synchronized row and retains the actual
moved file. Compare `sourceMode`, `atProcessExit` and `afterCut` for the
precise boundary reached. Both subsequent scans use the packaged worker.
Check the recorded file identities, surviving album, account clock, original
responses and all mutating HTTP requests. Compare the guest's complete COM1
payload with the parsed result and check guest shutdown and resource release
in `installation.json`.

To check the installed WPF profile switch in the same standard account, use
`--trial guided-handover --storage encrypted-local --membership-control "$zip_5ec834d" "$receipt_5ec834d"`
and the pinned `--msi` and `--powershell` inputs from the guided switch above.
Create `load-observer` as for the original guided job. After the WPF handover,
the worker uses separate temporary profiles. Compare the original
COM1 reports `native-com1-membership.json` and `native-com1-result.json`
against their hashes in `installation.json`, then run
`verify_fresh_handover.py` on the guided result.

The paired run also exercises `album_unassign.py --case occupied-recovery-cleared`.
It blocks the private recovery directory, observes the filename-specific
error, and frees the destination in the same watcher. Check its ordinary
Stop, readable checkpoint, recovered NTFS file and next startup in
`refusedMove` inside the membership report.
Each `membership-trace-N.json` records the size and header digest of each
SQLite companion immediately after the selected process ends and before a
cold scan. Stopped-state reads use a copy of the complete SQLite family.

### Replay the interrupted Windows SQLite commit

To compare the actual database and journal retained from the `7de7cdf`
Windows run, add the following arguments to the guided handover with
`--membership-control`. Use the original `7de7cdf` ZIP and package
receipt as the first two arguments. The last argument is the preserved
`checks/windows-guided-handover/native-after-move-sqlite` directory.

```sh
--rollback-control "$zip_7de7cdf" "$receipt_7de7cdf" "$capture_directory"
```

The standard account runs the [worker comparison](../../prototype/rollback_recovery.py)
on fresh NTFS copies. Compare the previous worker's two startup refusals
with the current worker's first two scans, the upload of one new photo
and a fourth scan. `rollbackReplay` in `native-com1-membership.json`
contains the worker identities, logical database digests and transfer
counts. The separate live interruption trial records which part of the
commit the process reached. Its completed control also scans the original
profile twice and a copy twice.

### Check a saved connection with a detached folder

Run the standalone Desktop Experience installer with the usual ISO, embedded
Python, candidate ZIP, package receipt and a new result directory. Select
`--trial offline-connection --storage encrypted-local --connection-control "$zip_b6435a0" "$receipt_b6435a0"`.
Load the observer DVD using the same `load-observer` marker as the guided test.
The [standard-account observer](offline_connection_ui.py) presses **Check
saved connection** while the original watcher runs and its watched
directory is unavailable. The trial first attempts to rename the directory.
If NTFS refuses that operation, it removes its own temporary SUBST drive
letter and reattaches the same directory. Check `mediaDetach` for the
method, Win32 error and directory identity on return. The observer reads
the configured source back from the saved profile and records its
availability before detachment, during the checks and after reattachment
in `ui.configuredSource`. It compares an accepted account with a denied
key at the same loopback server, restores the directory, uploads
one photo and reopens the editor to verify its asset ID and transfer time.
The paired [worker comparison](../../prototype/offline_connection_check.py)
runs the previous and current workers on separate private profiles.
Wait for Overview to report one failed source before checking the two
keys. The original watcher must remain alive through the first upload.
For the current worker, remove the private drive letter for a complete
inventory even if NTFS would permit a rename. Check the failed scan in
`workers.current.steps.detachedScan` and the editor counts in
`ui.sessions[0].detachedScan`.

In `workers.current.independentInbox`, verify the upload from another
drive during the outage. Map the test letter to a different directory
containing a different photo under the same name for two scans. Require
both refusals, then check the original file ID, both uploaded bodies
and the two saved rows after reconnecting the original directory.
The complete native report is in `native-com1-result.json`.

### Upload interval and batch size on Windows x64

Run `--trial guided-handover` with the release MSI and PowerShell inputs above.
Add `--batch-control OLD_PACKAGE OLD_RECEIPT` from the archived `0b2bb7c`
Windows package. After the ordinary switch and return to WPF, the disposable
standard user watches a private NTFS folder with a batch size of three and a
16-second interval. Compare the archived worker, the candidate worker,
the candidate's visible Overview and the reinstalled WPF desktop. Each run
uploads a single waiting photo, a full batch and another waiting photo.
Check the recorded HTTP times, five mappings, transfer clock and a cold
restart. The Rust runs also request a manual scan while the watcher is stopped.
The WPF run restores the verified handover profile before the guest shuts down.

### Interrupted creation of a fresh NTFS profile

Run `--trial guided-handover --first-start-control OLD_PACKAGE OLD_RECEIPT`
with the original Windows package at `86e5544` and the MSI/PowerShell inputs
above. Before WPF creates its donor, run the packaged editor twice without
arguments in the standard account. Check its empty folder list and the same
configuration, database and marker in the account's default LocalAppData
profile. The observer uses the visible Folders control's UI Automation
action on each launch. Retain that disposable profile before the import
trial. If an observer retry precedes the donor, the replacement DVD
must carry the same PowerShell archive from the verified original disc.
The guest can retain one incomplete observation of an empty default
profile. Compare the three new NTFS file identities with the retained
ones and require a complete pair of launches.
The standard desktop then performs the installed WPF round trip, observes
the ordinary workers during profile creation, then uses a separate 32 MiB NTFS
volume. A filler leaves 24 KiB available for each first start. The guest records
the error, file sizes and NTFS identities, releases the space and opens the
candidate profile twice in the ordinary Windows editor. Compare its visible
empty folder list, one new upload and the saved history on the next scan.
The former worker's unfinished profile is retained during both refusal checks.

## Installing and updating the private x64 prototype MSI

The fixture builds the 0.1.1 and 0.1.2 installers from the verified Windows
portable packages for `37e3c37` and `d97ff1e`. It uses the two offline WiX
6.0.2 packages and the verified Microsoft x64 Visual C++ Redistributable.
The guest has 2048 MiB RAM. Its standard user runs both versions from the
all-users Start Menu shortcut against a loopback HTTP test peer.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$new_package" "$new_package_receipt" "$new_evidence" \
  --trial prototype-msi --storage encrypted-local --guest-ram-mib 2048 \
  --prototype-msi-inputs "$old_package" "$wix_sdk_nupkg" "$wix_util_nupkg" "$vc_redist"
```

As in the other deferred desktop trials, create `load-observer` in the
reported private scratch directory once `desktop-ready.json` exists.
The build inputs are provisioned in the administrator-owned runtime.
The observer DVD supplies the standard-user scripts. A fixed SYSTEM task
runs install, repairs a deliberately removed worker, tries to upgrade with
the old watcher running, then upgrades after Quit and removes the package.
The standard account checks three synthetic uploads, existing mappings, file
identities and its saved profile across these actions and a second launch.

After shutdown, `installer/{old,new}/` holds each MSI, its two compiler logs
and its build receipt. The five native Windows Installer logs and their
operation receipts are in `installer/`. The interactive observations are
in `native-com1-result.json`. Check `installation.json` for the RAM, shutdown
event, storage cleanup and overall result. The private prototype MSIs use
their own product and upgrade identifiers.

Run `python3 -B tools/rust-qa/windows-local/desktop-connection/prototype_msi_disc.py "$new_evidence"`
after shutdown. It reads both MSI cabinets using 7-Zip, checks all contained
file digests, compares the SYSTEM receipts with the standard user's copies
and records the released VM slot in `verified.json`.

### Update an installation with native event messages

Use the [original private 0.1.3 installer and build receipt](../../prototype/msi/README.md)
and the complete Windows x64 ZIP from `170eb55a`. Supply the message DLL and
its compiler receipt from that same revision. The two versions have identical
message bytes, so the trial also checks which installed product owns the
component and which path Windows uses to render its messages.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$new_package" "$new_package_receipt" "$new_evidence" \
  --trial prototype-msi --storage encrypted-local --guest-ram-mib 3072 \
  --prototype-event-update-inputs "$old_msi" "$old_build_json" "$wix_sdk_nupkg" \
    "$wix_util_nupkg" "$message_dll" "$message_compiler_json" "$vc_redist"
```

Follow the same desktop and observer steps as above. The guest builds 0.1.4
twice and installs the archived 0.1.3 package. Each repair removes the test
worker and message DLL first. After the live update refusal, check that the
same watcher uploads the second photo. Quit, complete the upgrade and launch
the updated desktop from the Start menu. Check the third transfer, then
repair the update and reopen its profile before uninstalling.

Run the same host verifier after shutdown. Compare the six operation receipts
with the standard user's report. Check all twelve files in each cabinet,
the message component's owner after each operation, and its removal at
uninstall. Check that the database, all three original files, their asset
IDs and the account time survive the final repair and uninstall.

### Test the two private x64 candidate installers

For [55eead68](../../../../docs/rust/candidate-artifacts.md#windows-x64-at-55eead68)
use the original 0.2.2862 and 0.2.2930 work directories in the UCRT
command below. The [installed checks](prototype_msi_installed_2930.ps1)
bind the new MSI, receipt, product code, writer and database.
Use a separate fresh guest for the direct 0.1.4 comparison with
`--prototype-candidate-inputs` and its archived VC++ redistributable.

For the [corrected pair](../../../../docs/rust/candidate-artifacts.md#windows-x64-at-239ac522)
use the original 0.2.2858 and 0.2.2862 directories from the Linux driver.
Keep the earlier 0.2.2857 to 0.2.2858 comparison historical. Stage the original
successor portable ZIP and its matching kit receipt. In the following
command `old` and `new` refer to the two driver work directories.

```bash
python3 -B "$vm/install.py" "$iso" "$python_zip" \
  "$new/payload/immich-folder-watch-windows-x64.zip" "$new/payload/windows-package.json" \
  "$output" --trial prototype-msi --storage encrypted-local --guest-ram-mib 3072 \
  --prototype-ucrt-inputs "$old/linked/prototype.msi" "$old/linked/build.json" \
                          "$new/linked/prototype.msi" "$new/linked/build.json"
python3 -IB "$vm/prototype_msi_disc.py" "$output"
```

Follow the desktop-ready and observer instructions below during the
first command. Keep the system UCRT and seven-stage checks. Verify
the Linux helper links and [new installed checks](prototype_msi_installed_2862.ps1).
Retain the original receipt and companion separately for each version.
Run rollback and WPF migration separately.

For direct comparisons with archived WiX products, the
[pair verifier](candidate_msi_pair.py) also accepts the following
predecessors for 0.2.2862. Run each comparison on its own fresh guest.
Preserve the original installer and receipt. Never substitute a rebuilt
predecessor or use the excluded 0.2.2858 as the successor in these cases.

| Archived predecessor | Inputs for the direct comparison |
| --- | --- |
| 0.2.2526 at `e2845a6c` | Use the same four arguments to `--prototype-ucrt-inputs` with the archived MSI and receipt in the first two positions. |
| 0.1.4 at `170eb55a` | Use `--prototype-candidate-inputs` with the archived MSI and receipt, successor MSI and receipt, then the pinned historical VC++ redistributable. This cannot establish a clean system UCRT result. |

Passing the offline pair checks only qualifies the inputs. Verify the
advertisement, seven installed stages and retained profile separately
for each direct transition. Keep the 3.0.4 WPF product family separate.

#### Install the successor on a clean system

For 0.2.2862 to 0.2.2930 add `--prototype-clean` to the UCRT command
above. Verify that 0.2.2862 refuses the downgrade with status 1603,
the successor product code in `IFW_NEWER` and the matching message.
The earlier WiX predecessor uses `WIX_DOWNGRADE_DETECTED` instead.

Use the 0.2.2526 and 0.2.2862 pair with `--prototype-ucrt-inputs`,
`--prototype-clean`, `--storage encrypted-local` and a new output
directory on the disconnected x64 guest. Do not select a restart
or supply a VC runtime. Load the observer once at desktop readiness.

The [additional observer](prototype_msi_clean.py) first checks that
neither product, shortcut nor event resource is present. It installs
0.2.2862 directly, checks the refusal of 0.2.2526, removes the worker
and event resource for repair, and uninstalls 0.2.2862. Check both
the expected 1603 and the downgrade condition in the installer log.
The installed files and event provider must still match after the
refusal and after repair. Only after removal can the original
seven-stage upgrade trial start.

Use the same [offline verifier](prototype_msi_disc.py) on the completed
output. Match all four extra JSON and log pairs to the digest in the
ordinary install receipt and inspect the separate `clean.returnCodes`.
Previous upgrade receipts cannot establish a clean successor install.

#### Restart after an upgrade

Use a new disconnected x64 guest for this optional diagnostic after
the ordinary seven-stage check. Use the same command with the original
0.2.2862 and 0.2.2930 UCRT inputs, a new output directory and
`--prototype-reboot`. Load the checked observer disc once when
`desktop-ready.json` arrives. The [installer observer](prototype_msi_reboot.py)
holds the old installed `REVISION.txt` open for reading during upgrade
after the editor and worker have quit. Both MSIs remain unchanged.
For the earlier comparison use the original 0.2.2526 and 0.2.2862
pair. Keep each guest report with its own observer revision.

The [host](msi_resume_host.py) records the first transfer and actual
installer status in `native-com1-before.json`. Only a successful upgrade
requiring restart (3010) qualifies. Keep other results as diagnostics.
Never force a restart or change the Windows pending file queue.
After a guest reset, wait for `relogin-requested.json` and follow the
[standard login checks](session_end.md) in this guest. Confirm the
test account and its password field on the isolated console before
creating the one empty `enter-standard-login` marker. Stop if the
account, guest, disk or expected login state differs.

After shutdown run `python3 -IB "$vm/prototype_msi_disc.py" "$output"`.
The [reader](prototype_msi_reboot_verify.py) matches the two console
reports to the protected installer logs, cabinet contents, runtime,
single guest reset and second boot. Check the original database, first
mapping, one further transfer and final removal. Retain the report
separately from ordinary maintenance and the client simulations.

#### Earlier WiX pair

Use the [candidate checklist](../../../../docs/rust/candidate-checks.md#repeat-the-private-msi-upgrade)
to obtain the 0.2.2518 and 0.2.2526 installers and receipts. Use
`6860e960` as the predecessor. The successor and its matching portable
ZIP must both be from `e2845a6c`. Both retain the same source-built WiX
SDK, compiler, template and modified generator digests. The successor
requires the named guard import and matching definition hashes.
After upgrade and repair, require `installedCheck.msiExportMatched` to be
true in both exported results. The guest compares the address of
`MsiSetPropertyW` with ordinal 145 in the same system `msi.dll` without
calling the function. Verify all thirteen installed attribution entries, including
the Rust runtime credits, IETF Trust reference and [division notice](../../../../docs/rust/windows-division-notice.txt).
The 0.2.2518 predecessor and the successor must each
contain exactly one matching `repository/docs/rust/windows-division-notice.txt`
inside its installed `third-party-notices.zip`. Require a single exact entry
for that path in `NOTICE.txt` as well.
Both upgrade paths still await local execution.

For this LLVM-MinGW pair select `--prototype-ucrt-inputs` on a fresh
VM without a VC++ redistributable. Require a clean `runtime.json` before
installation with `vcInstalled` false and no x64 VC registration in either
registry view. Compare the system `ucrtbase.dll` digest with the
`systemUcrtSha256` recorded after each of the seven stages.
This trial reuses the event-message checks above and both prebuilt MSIs.
The guest needs no WiX packages. The host checks both MSIs and both receipts before
creating the evidence disk. The protected guest checks them again
before installation.

Compare all three installed executable hashes in each generation with
that generation's authenticated build receipt. Check the new editor and
worker against the portable package too. An editor-only change can leave
the worker identical. A Linux-only change can leave both identical.
The revisions and product codes must still change. If the desktop report
fails verification, retain its bytes and finish normal guest shutdown.
The failed report cannot establish an upgrade pass.

After `desktop-ready.json` appears, create `load-observer` as above.
Earlier pairs use six stages. They install and repair the old version,
refuse a live upgrade, upgrade after Quit, repair the new version and
uninstall. The two generation directories contain only `prototype.msi`
and `build.json`.

When the authenticated successor receipt includes `processGuard`, the
same command requires a seventh stage, `blocked-worker`. After the first
refusal the original editor transfers the second synthetic photo and quits
with its watcher. The standard user starts just the installed old worker
with `watch` on that profile. Check its two unchanged originals. The
installer must refuse the update again with code 1603 and the same Quit
message. Compare the worker PID in the SYSTEM and user observations
before and after this attempt. Both check that no editor is running.
Check the worker start time, shortcut, installed files, event provider,
mapping history and account clock. The observer sends `stop` and requires
exit code zero before requesting the successful upgrade.

Run `python3 -IB tools/rust-qa/windows-local/desktop-connection/prototype_msi_disc.py "$msi_evidence"`
after shutdown. Both the upgrade and event log observers require Python
assertions. Omit `-O` and `-OO` and unset `PYTHONOPTIMIZE` before provisioning
or replay. Check the original media hashes, every operation receipt
and both cabinets. For guarded updates retain both `blocked.log` and
`blocked-worker.log` with their respective receipts and `verified.json`.

For the separate standalone upgrade use the [archived 0.1.4 MSI and
receipt](../../../../docs/status.md#private-windows-x64-installer) in the
two predecessor positions. Set `standalone` to the directory containing
both files. Use the second checklist command with `--prototype-candidate-inputs`
and the pinned VC++ runtime installer for the old MSVC binaries. Run it on
a fresh VM with the same 0.2.2526 successor and portable ZIP. The old
receipt predates the target field. Both predecessor files must match
their specific pair of pinned hashes before staging or verification.
To check the [replacement build](../../../../docs/rust/candidate-artifacts.md#replacement-build-at-a531bdfd),
pair 0.2.1877 or 0.1.4 with 0.2.1895 and use the matching `a531bdfd`
portable ZIP and receipt. The two upgrade paths require independent guests.

For the [native NTFS unlink tests](ntfs-unlink.md), use a separate guest
with the matching x64 workspace and portable ZIP.

### Exercise a private UNC share on the fresh Windows guest

Follow the [storage and image checks](../README.md) first. Use the original
`rust-workspace-windows-x64-<full revision>` ZIP and its Actions SHA-256
from the same commit as the x64 portable ZIP. The workspace must include
the `smb_final_unlink_refused` observation. From the repository root run

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --storage encrypted-local --trial smb-loopback \
  --smb-workspace "$workspace_zip" "$actions_sha256"
```

Start without a QEMU network device. A separate SYSTEM task verifies the
inbox INF and adds one signed Microsoft KM-TEST loopback in the guest.
Check the IPv6 listener and absence of default routes before creating
the temporary encrypted share for the single `ifw-ui` SID. Match the user's
encrypted SMB 3.1.1 connection to the server's open of
`\\localhost\IfwRustQa<nonce>$\probe.txt` from `::1`. Verify removal of the
share, marker, empty backing directory and exact device instance. Check
that the guest again has zero adapters. If SMB or 8.3 names
are unavailable, keep the failure evidence and leave guest policies unchanged.

Check `probeOpenWinErrors` in the native result. The final zero records
the successful read-only open. Only a missing network path or share
(Windows errors 53 and 67) can precede it. The observer allows up to
five attempts during startup and stops retrying after ten seconds.
On an interrupted probe, inspect `finished.diagnostics` when present.
The controller reports service states, local loopback and port 445
listener observations, and up to four event IDs and numeric statuses
per SMB channel between share creation and failure. Null means the
observation was unavailable. An empty list means no event was found.
Never count these diagnostics as an encrypted connection.

The same handle must remain open while the controller observes the
encrypted session. Preserve the native error on failure. A successful
share creation alone does not demonstrate a working SMB session.

The standard account runs the original `safe-fs` handle tests and two
explicitly selected `ifw-persistence` settings recovery cases on synthetic
profiles. Verify the four refused file operations, junction and short-name
checks, refusal before staging a new settings change, reconciliation of the
older remote backup and cleanup in `native-com1-result.json`. The portable
executable hashes bind this workspace evidence to the package revision.
Desktop transfers and the separate local NTFS trial have their own results.

### Verify the advertisement without assigning the product

For the x64 successor at `55eead68` use the ordinary private candidate
pair on a fresh disconnected guest. Before installing either product,
the SYSTEM observer asks [Windows Installer](https://learn.microsoft.com/en-us/windows/win32/api/msi/nf-msi-msiadvertiseproductw)
to write an advertisement script to its private working directory.
The observer reads the script with the Windows Installer API. It never
runs the script or requests machine or user assignment. Check the
product code, version, name, language, package filename and selected
MSI digest in the first stage. Require an empty product list and no
installed directory or shortcut before continuing. Only the script
size, digest and product information leave the disposable working disk.

### Rehearse WPF rollback with the Linux-built Rust installer

Use the [GNU LLVM client](../../prototype/msi/wpf/README.md) from
`55eead68`, the original Windows x64 portable ZIP and its matching
receipt. The [separate test writer](../../../rust-msi/examples/wpf_trial.rs)
accepts only the x64 MSI from that revision. Run it twice on Linux with
the reviewed Cargo cache. Keep the two outputs in a fresh private
directory. Set the checked msitools paths as for the
[original writer](../../prototype/msi/linux/README.md).
For [239ac522](../../../../docs/rust/candidate-artifacts.md#wpf-rollback-inputs-at-239ac522)
use the corrected observer at `928ef3e5`. The rehearsal at `ac066754`
uses the observer and example at `9472ee36`. Keep each trial's
package code, file list and compiler receipt with its original pair.

```bash
export CARGO_TARGET_DIR="$private_target"
cargo build --manifest-path tools/rust-msi/Cargo.toml --release --frozen --example wpf_trial
for name in successor repeat; do
  "$CARGO_TARGET_DIR/release/examples/wpf_trial" "$original_msi" "$trial/$name.msi"
done
python3 -IB tools/rust-qa/prototype/msi/wpf_trial.py "$original_msi" \
  "$trial/successor.msi" "$trial/repeat.msi"
```

Check all database rows against the allowed changes. The twelve files
inside the cabinet and the embedded Rust process guard remain identical.
The private 3.0.5 database selects exactly the x64 WPF 3.0.4 predecessor,
uses the disposable desktop name and provides a rollback action after
InstallExecute. The privileged client checks the WPF process and holds
the old installed file during the transaction. Rehearse this only on
the fresh disconnected local x64 guest. Never distribute this database
or use it as the candidate MSI.

From this directory use the original 3.0.4 installer and PowerShell ZIP.
The SYSTEM task binds the prebuilt client twice via the Windows resource
API. It checks system UCRT without installing a VC redistributable.

```bash
python3 install.py "$windows_iso" "$python_zip" "$portable_zip" "$portable_receipt" "$new_evidence" \
  --trial installed-cutover --storage encrypted-local --guest-ram-mib 3072 --installed-profile \
  --msi "$shipping_304_msi" --powershell "$powershell_zip" \
  --rust-cutover-inputs "$client/immich-folder-watch-upgrade.exe" "$client/build.json" "$trial/successor.msi"
python3 -IB cutover_disc.py "$new_evidence"
```

Use the boot and observer checks below. Compare the active application
and wrong-package refusals, WPF file identity after rollback, donor
profile locks, transfer history and downgrade refusal. Verify shortcut,
worker component and event provider ownership before and after the
return to WPF. Retain the local compiler receipt instead of a hosted
compiler archive for this trial.
Check the restarted editor's localized scan row under its own heading.
Compare two unchanged files and zero uploads, downloads, pending items,
failures and any reported deletions. If the check fails after the
confirmed import, keep the failure receipt and use a fresh guest.

### Upgrade the installed WPF desktop with the private Rust client

For historical evidence only, use the original x64 3.0.4 release MSI, the repeated portable build from
`8c1996c2` and the authenticated GitHub compiler ZIP containing the x64
upgrade client and its build receipt. Keep the verified GitHub `origin.json`
beside that ZIP. Run the test on the disposable
Windows Server 2025 x64 desktop. It installs its own synthetic WPF profile.

```sh
python3 install.py "$windows_iso" "$python_zip" "$portable_zip" "$portable_receipt" "$new_evidence" \
  --trial installed-cutover --storage encrypted-local --guest-ram-mib 2048 \
  --msi "$shipping_304_msi" --powershell "$powershell_zip" \
  --cutover-inputs "$compiler_zip" "$wix_sdk" "$wix_util" "$vc_redist"
python3 cutover_disc.py "$new_evidence"
```

Confirm the installation boot screen and load the observer DVD after the
standard user's Explorer session appears, as described above. The provisioning
task builds the candidate twice, binds the client to its SHA-256 and calls
Windows Installer through that executable. The native receipts cover a
different package, an active WPF session, a requested rollback after
InstallExecute and the committed replacement. Compare the registered WPF
component path and NTFS identity before and after the rollback, its next
normal launch, and the eleven installed Rust files after the commit.
The standard user also starts the installed Rust editor with a separate
private profile, uploads a photo, and reopens its saved mapping. The
original WPF profile, account clock and test photo are checked again.
The rollback receipt identifies the new Windows Installer event 1013 for
the requested failure after InstallExecute and the following product result
1033, or the successful RemoveExistingProducts and InstallExecute actions
before the failure in the verbose MSI log. The host checks both event
record IDs against the captured Application log XML when it provides the
receipt. A retry of the standard-user Rust session checks each completed
privileged stage against its protected receipt and uses a fresh test profile.

#### Import the original profile with the installed successor

For the successor archive with registered-worker profile support, add
`--installed-profile` to the command above and pass its repeated x64 ZIP and
matching build receipt. Choose an empty evidence directory and a fresh guest.
The host verifies the archive against the specific test mode and the builder's
pinned successor packages.

The standard user opens the installed editor without arguments, checks the
displayed WPF source and Rust destination, and confirms the import. The first
scan retains the WPF account time and photo. The observer adds a second photo,
checks its single upload and reopens the editor to verify both mappings.
A copied worker at an unregistered path must refuse the same offered import.

During a further ordinary launch the observer opens the original configuration
with the access and sharing modes used by .NET readers and writers. Both must
report a sharing violation. A share-compatible reader hashes the original.
The standard user also opens an intact second copy of the retired WPF apphost
and quits it through its own tray menu. The receipt records the window, any
visible configuration-read warning, both sharing checks and the upload count.
The fixed provisioning task then tries to install the older release and
records the successor found by the Windows Installer downgrade check. After
Quit, both nontruncating test opens must succeed.

The installed worker exports a .NET copy. The provisioning task uninstalls
the successor and reinstalls the authenticated 3.0.4 MSI. The standard user
retains the original WPF directory, gives WPF a copy of the export, and
opens its normal desktop. The host checks both saved mappings and the exact
exported account time before WPF uploads a third photo. A second WPF launch
must retain all three mappings with zero additional uploads.
Run `python3 cutover_disc.py "$new_evidence"` to check the receipts
after guest shutdown. They include the package downgrade and return logs.

On December 7, the 2048 MiB Windows Server 2025 x64 guest completed this
round trip with `e3342ff6`. The retained WPF desktop reported that it had
opened default settings because the original configuration was in use.
Both test opens returned sharing violation 32 during monitoring and
succeeded after Quit. The returning WPF desktop read the Rust transfer time
`2026-12-07T03:14:40.6239792+00:00`. Its next launch retained all three
asset IDs and made zero uploads. The host verified the guest shutdown and
scratch removal. The local receipt is
`artifacts/rust/prototype/e3342ff/checks/windows-installed-profile/verified.json`
with SHA-256 `a3bb9893debb5e540ae71dfc1dc19fec9e9595fbd36e30fb163a31a86facf929`.

If Windows Installer rejects the package before the rollback action, the
running guest can compare its DOS path and volume-GUID path. After the failure
receipt arrives, create `observe-cutover-paths` and `retry-ui` in the printed
scratch directory. The standard account opens both paths for hashing and
calls `MsiOpenPackageW` on each. Its read-only results appear in the next
observer failure receipt. This diagnostic leaves the trial marked failed.
Use `observe-cutover-log` with `retry-ui` to read the current installer
events and list accessible MSI logs from the failed guest instead.

#### Update the installed Rust desktop and return to WPF

Use the `e3342ff6` compiler client, portable ZIP and package receipt.
The second ZIP supplies the `585aef44` application files. The last
directory contains the archived predecessor MSI and its original build receipt.

```sh
python3 install.py "$windows_iso" "$python_zip" "$portable_e3342ff_zip" "$e3342ff_receipt" "$new_evidence" \
  --trial installed-cutover --storage encrypted-local --guest-ram-mib 3072 --installed-profile \
  --msi "$shipping_304_msi" --powershell "$powershell_zip" \
  --cutover-inputs "$e3342ff_compiler_zip" "$wix_sdk" "$wix_util" "$vc_redist" \
  --minor-update "$portable_585aef44_zip" "$e3342ff_evidence/installer/candidate"
python3 -B cutover_disc.py "$new_evidence"
```

On December 7, a fresh Windows Server 2025 x64 guest with 3072 MiB RAM
refused the update while the standard user's hidden watcher was running.
After Quit, a forced failure following InstallExecute restored 3.0.5.
The next installation completed. Both subsequent Start menu launches
ran the 3.0.6 editor and worker. The original profile directory, database
file and registration retained their identities. The updated watcher
uploaded one new photo and kept all three mappings on restart. The
returning WPF desktop read the exported time `2026-12-07T05:23:47.6903544+00:00`,
uploaded a fourth photo and reopened all four mappings without another upload.

The host verified both MSI cabinets and the three installer action logs
after normal shutdown. The local receipt is
`artifacts/rust/prototype/585aef4/checks/windows-installed-minor-2/verified.json`
with SHA-256 `42e9f57da32192d945e2d3c2fd9ea70a645c40395dc09a185f510546133525f6`.

#### Run the package-bound Rust minor update client

Use the preceding installed-profile command with a fresh evidence directory.
Keep the original `e3342ff6` compiler ZIP under `--cutover-inputs` for the
WPF-to-Rust installation. Add `--minor-guard-client "$minor_client_zip"` for
the subsequent 3.0.5-to-3.0.6 update. The second ZIP comes from the
`rust-shipping-msi-client-x64-81b3af89278cf804581a8604ff3ecffd017ebf2d`
compiler artifact. Place its verified `origin.json` beside the ZIP. The
offline guest binds two copies of that executable to the SHA-256 of the
rebuilt 3.0.6 MSI and compares the resulting bytes.

The test starts the package-bound client as LocalSystem. The standard
account first keeps its installed watcher open. After Quit the test requests
a rollback and checks the restored package. The user then opens the
normal editor on the console during another update attempt. A separate
Task Scheduler batch logon for the same account opens the imported profile
with the installed worker. The observer records the two Windows session
IDs, the console result and the worker's exit status. The guest registers
this limited batch task during setup with the test account's disposable
credential. If Windows cannot start the second logon, the report records
that result and continues the ordinary update. The test checks the installed
files after the commit, a new transfer, a restart and the return to WPF.
Run `cutover_disc.py` on the
completed evidence directory to verify the two MSI cabinets, the sealed
client, the Windows Installer events and the user's transfer history.

On December 7 the Server 2025 x64 guest refused the update while the
imported watcher held its installation directory (Win32 error 32). After
Quit, Windows Installer reached the requested failure after
`InstallExecute`. All eleven original file hashes and the 3.0.5 package
registration were restored. The next call returned 0 with all eleven
3.0.6 hashes in place and no installation paths queued for a reboot.
The profile directory and database retained their NTFS identities, and
the import receipt retained its SHA-256. The updated watcher uploaded one new original and reopened
three mappings. WPF read the exported clock `2026-12-07T07:05:50.8058325+00:00`,
uploaded a fourth original and reopened all four mappings.

The additional batch task did not signal readiness within 30 seconds.
The concurrent console launch depended on that signal, so both late
user starts remain unverified. A SYSTEM observer measured error 32 on
the reserved directory during the actual rollback and commit.
The guest then shut down normally. The host verified the receipts,
cleanup and release of the 3072 MiB VM slot. The result is
`artifacts/rust/prototype/81b3af8/checks/windows-bound-installed-update-1/verified.json`
with SHA-256 `45aa5e72e6324dc5df97829e7388f48db6b6a5f7e84100d37241a05b893aa4cc`.

#### Open the installed Start menu shortcut during the minor update

Add `--minor-shortcut-starts` to the package-bound minor update command.
The existing standard user's desktop opens the installed Start menu
shortcut once during the requested rollback and once during the update.
The observer uses the ordinary Windows shell and records the request
time, Explorer session, editor, watcher, imported profile and normal Quit.
The host compares each request with the matching Windows Installer
begin and end events (1040 and 1042). The editor process creation time
shows whether Windows launched it during or after the transaction.
On a completed run the result is stored under `minorUpdate.shortcutStarts`
in `verified.json`. If the installer requests a restart, the existing
`observe-cutover-log` diagnostic can also read the installed file hashes,
registration, queued installation paths, imported asset IDs and any shortcut
receipts written by the ordinary desktop before the guest shuts down.

On December 7 the installed editor appeared in Windows Installer event 1025
in both transactions, under PID 2752 during rollback and PID 3956 during
update. The rollback returned 1603. The update returned 3010 and the
package-bound client exited with 1 and instructed the user to restart.
Before shutdown the guest reported version 3.0.6, all eleven expected file
hashes, no pending renames in the installation directory and both imported
asset IDs. The guest then shut down normally. A boot of the updated system,
the per-launch watcher and Quit receipts, and a second concurrently logged-in
desktop remain open. The local observation is
`artifacts/rust/prototype/81b3af8/checks/windows-minor-shortcut-1/shortcut-restart-required.json`
with SHA-256 `52e3f61acd71f0ec0c8b8a81454cff10b1e9e86b6e89ffb1bb719cdca51a50fb`.

## Migrate the original Windows service profile

For the released 1.6.3 service and 3.0.4 WPF reference, extend the command
above with `--trial prototype-msi --storage encrypted-local --guest-ram-mib
3072 --service-reference "$service_msi" "$wpf_msi"`. The
[observer](service_migration.py) checks both release SHA-256 values before
installing the originals. The synthetic configuration has a distinct watched
path, album and exclusions. Windows Installer runs as LocalSystem. The
explicit WPF migration runs as the ordinary user signed in to Explorer.

On December 7 the two released MSIs installed successfully on Windows Server
2025 x64. The upgrade removed the service registered with a manual start type.
ProgramData kept the same configuration bytes and NTFS file ID through both
upgrade and uninstall. Immediately after the upgrade, both the standard user
and LocalSystem had empty user configuration and startup paths. Invoking the
installed WPF program with `--migrate-legacy-user` in the standard session
copied the 682-byte service YAML to the empty user location and added a
shortcut to the installed EXE with `--autostart`. When the user already had a
different YAML, WPF retained the file ID and bytes and recreated the missing
shortcut. Neither explicit call created a user database. Windows reported
`NotSigned` for both MSIs and the WPF EXE. The service start attempt returned
1053. Its runtime log was outside this reference capture.

The independent receipt is
`artifacts/rust/prototype/6dc7046/checks/windows-service-migration-reference/verified.json`
with SHA-256 `6e69f87d79df65e5748681a9a50a960a92f7fcc36438033d4cd8f8818e83d15a`.
The guest's Windows Installer logs and the two accounts' separate observations
are recorded beside it. Interactive UAC elevation was outside this run.

The [installed Rust successor trial](service_migration_candidate.py) uses the
same original service MSI. Supply the verified NuGet package files for WiX
and its Util extension, the Microsoft x64 redistributable and the SHA-256 of
the portable package receipt passed to the supervisor.

Use the original authenticated x64 payload receipt. The
[service builder](../../prototype/msi/build_service_update.py) accepts the historical
`standardPackaging` format and the [offline kit's receipt](../../prototype/offline/windows/kit.py).
For the kit it checks both compiler archive digests are present,
compares all ten file hashes with the extracted ZIP and verifies the
SPDX digest and the three executable hashes in the embedded notices.
An explicit false packaging flag remains a refusal. Do not edit the
receipt or substitute the private 0.2 series installer.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial prototype-msi --storage encrypted-local --guest-ram-mib 3072 \
  --service-successor-inputs "$service_msi" "$wix_nupkg" "$util_nupkg" \
  "$vc_redist" "$receipt_sha256"
```

In the new standard desktop, the observer requests a verified runtime and
the protected task builds the MSI twice. It checks refusal before backup,
an intentional Windows Installer rollback, successful replacement and
eventual uninstall. The ordinary editor is invoked with
`--migrate-legacy-user` in the same standard account that created the
recovery copy. For a direct [portable migration](service_migration_portable.py),
use `--service-portable-inputs "$service_msi" "$vc_redist"` in place of
`--service-successor-inputs` and its values. This trial uninstalls the
original 1.6.3 MSI, checks a temporary file permission on its retained
synthetic donor, restores the exact original permissions and opens the
verified archive from a user-writable directory.

Add `--check-upload-new-replacement` to the portable trial to run the extracted
worker with a separate NTFS profile. The observer replaces an existing file
while preserving its size and write time, then verifies both new uploads and
the transfer history after restart. The host saves the standard user's report
in `native-ntfs-upload-new.json` and records `uploadNewReplacementAccepted` in
`installation.json`. A failure produces `ntfs-upload-new-failure.json` and
the service handover still reports its own outcome.

To compare edits to the **same NTFS file** with the Windows 3.0.4 MSI worker,
run the standalone trial in a fresh guest. Pass the original worker kit and
the JSON from `upload_new_ntfs.py --check-inputs` for the candidate ZIP.

```sh
python3 -B install.py "$windows_iso" "$python_zip" "$windows_package" \
  "$windows_receipt" "$new_evidence" --trial upload-new-in-place \
  --upload-new-ntfs-inputs "$msi_worker_kit" "$checked_inputs" \
  --storage encrypted-local --guest-ram-mib 3072
```

The standard account runs each worker with its own local HTTP peer and test
profile. The observer retains file IDs, sizes, restored modification times,
uploads and SQLite history across restart. Both worker reports are saved in
`native-ntfs-upload-new-in-place.json`, including when the file selections differ.

At `107e3955` and `38ed921d` also inspect `heldEdits` in the same report. The
[six queue trials](../../prototype/upload_new_held_edits.py) use
separate directories on the same NTFS volume. Require one native
watch per trial. After a refused upload, require a clean Stop even
when the next launch recovers the edit. The host checks each body
in order, the saved relative paths and asset IDs, and zero uploads
on the repeated scan. Keep the two intentionally terminated batches
and the interrupted remapping separate from normal Stop.

#### Edit during an upload mapping commit

At `38ed921d` require `commitEdits` as well. The
[commit observer](../../prototype/upload_new_commit_edits.py)
holds a read transaction until SQLite journals the previous pages.
Use the [retained file comparison](../../instance/cross-session/retained-rename/README.md)
for the NTFS rename behavior. Replace the open target in one
`FileRenameInfoEx` call with replacement and POSIX semantics.
Check the donor identity before releasing the SQLite reader.
Use one native watch per test. The host checks both file IDs,
timestamps and digests before accepting the report. Only replacement
changes the file ID. Only the new-time control changes the mtime.
The unchanged control sends one original in total. The live watcher
sends the edit before Stop. Each other edit uploads once on the
first scan after Stop. Check the mapped asset ID immediately after
Stop and on both scans. No second scan may upload a file.

At `0e273981` require both earlier sets and the four
[mapping trials](../../prototype/upload_new_mapping_edits.py) in `mappingEdits`.
Release the SQLite lock before Stop in one trial and after Stop in the
other. Both must upload the edit before retrying the refused photo.
With an overlapping album, the first scan must assign only the edited
asset. After a final refusal and a busy lookup, the original watcher
must send the edit before Stop. Check both restart scans and require
one native NTFS watch in each trial.

At `98cc6afe` retain all three sets. Check both source orders in
the [incomplete inventory trial](../../prototype/upload_new_incomplete_owner.py)
under `incompleteOwner`. The failed scan must leave the original
mapping untouched while uploading the independent file. Require the
edited bytes exactly once after recovery, only the edited asset in
album requests and no further upload on the third scan.

At `44fb4fa4`, `d20952e9`, `f685f996`, `45924d7e` and `04b07ae3`
require all earlier checks plus the
[overlapping batch trial](../../prototype/upload_batch_overlap.py).
The two successful mapping scans must agree on album A and the edited
row's timestamp, with one album assignment in total. Check this in
both source orders after an incomplete scan and in the busy lookup
suite's album case. Inspect `overlapBatches` for six one-file waits
and six early two-file batches. Each full batch needs a single report
with two uploads. Run on the checked NTFS volume. Compare the two
native watches, HTTP times, names, 18 originals and album memberships.
Check the same 18 row IDs and timestamps after restart. Require zero
new transfers and no repeated album requests for this single named album.
Earlier observers cannot establish this result.

Add `--service-profile-guards` to either Rust command to exercise the ordinary
first launch before import, refusal with the default window open or login
enabled, and the saved YAML, database, backup and pending-file controls.
The observer also places a separate SQLite database with one synthetic account
clock in the empty per-user WPF directory under a quarantine filename. It checks
the specific refusal, original bytes and NTFS identity before removing its fixture.
If that check stops, inspect the exit code and diagnostic in the private
observer failure record. A refusal for a different reason cannot confirm
quarantine handling. An editor already present before either login toggle
also stops the run. Check its process and session IDs, package match and
autostart flag. Preserve the failure and use a fresh guest for another
attempt. Record any delay between desktop readiness and loading the disc.
After the same successful import and transfer, the observer tests explicit login
repair against an empty slot and a foreign shortcut. The host checks both
`firstStart` and `loginRepair` in the standard-account result.

For the [simultaneous console and RDP trial](service_rdp.py), add
`--service-rdp-guard --service-profile-guards` to the portable migration
command. It requires `sdl-freerdp` on the host. The supervisor forwards one
loopback TCP port into the disposable guest and pins the guest's RDP
certificate from the console channel. Explorer in the RDP session launches
the migration as `ifw-ui` while its console editor holds the unused default
profile. `firstStart.enabled.otherSession` records the two active WTS session
IDs, protocols, Explorer processes, editor digest and migration exit status.
The ordinary successful migration, login shortcut and transfer after closing
the console editor are checked in the same trial.

Use a new guest and the exact portable build for the worker handover.
Keep the standard console and the supervisor's pinned RDP client connected
until the result arrives.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --trial prototype-msi --storage encrypted-local --guest-ram-mib 3072 \
  --service-portable-inputs "$service_msi" "$vc_redist" \
  --service-profile-guards --service-rdp-guard --check-upload-new-replacement
```

In another terminal, use the new scratch directory printed by this invocation.
Start the peer once `immich.sock` and the sealed sample exist. After
`desktop-ready.json` appears in the evidence directory, create the empty
`load-observer` marker in the scratch directory. Keep both terminals open
through normal guest shutdown.

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/windows/first_launch_peer.py \
  "$scratch/immich.sock" "$new_evidence/sample.png" "$new_evidence/immich"
```

The [worker observer](service_rdp_workers.py) uses the imported service
profile after migration. The RDP watcher must report lock contention during
the console watcher's first inventory. That same console process then uploads
the photo and exits on `stop`. The RDP watcher takes over, completes its own
inventory and excludes a console watcher before stopping normally. The
ordinary console restart must reacquire the profile with the original mapping,
file identity and account time. The private server must still have one upload.
The optional `--check-upload-new-replacement` uses its own profile.

Check `desktop.transfer.writerHandover` in `native-com1-result.json`. Both
participants check the packaged worker digest, registered selection and NTFS
identities of `import-transfers.lock` and `active/writer.lock`. Independent
nonblocking probes must return Windows error 33 on both files during each
refusal and succeed on both after each normal stop. No probe holds a lock
across a worker launch. Older editor-only records can be inspected with
`service_rdp.verify(..., legacy=True)`. They cannot satisfy the worker check.
This tests two Rust workers after retiring the service. It leaves concurrent
launches of a shipping WPF process to the separate old/new comparison.

For either Rust route, release the observer at `desktop-ready.json` and
attach the [private Immich peer](../../prototype/shipping-handover/windows/first_launch_peer.py)
to `$scratch/immich.sock` with `$new_evidence/sample.png` and
`$new_evidence/immich`. The two ordinary editor starts use the original
folder settings. Afterward the [transfer test](service_migration_transfer.py)
connects the imported profile to this disposable Immich instance, checks the
first new original in its configured album and compares the mapping after
the watcher restarts. The service YAML and any separate user recovery file
are checked again after the transfer.

On December 7, Windows built the private MSI from `02211ab1` twice identically
(SHA-256 `dfbeb760efba2fce81e863510ac27cc060c1636531c4c61fda172490b94482a2`).
The rollback returned 1603 and restored the registered service. The next
installation committed the new package. The positive user import then
refused a registry receipt that granted full control to SYSTEM and
Administrators and read access to Users. Windows returned length 50 for an
SDDL string containing 47 UTF-16 code units before the first terminator.
The installed prototype compared beyond that terminator. The guest recorded
both the managed and native ACL observations, uninstalled the new MSI, and
shut down. The partial result is
`artifacts/rust/prototype/02211ab/checks/windows-service-successor/verified-partial.json`
with SHA-256 `f74028e2c52ade391619b4fb612d6c019695406438df2078b95e592f671a5e53`.

The corrected candidate at `8823dadd` passed the same trial. The native
double build produced MSI SHA-256
`d3eaa208d7ab0249139c60faa737f7b69b1ac6f3ba7fd71be729c3c220cd1308`.
Windows Installer restored the old service after the forced rollback.
After the successful installation, the standard account selected the new
private profile, kept the separate WPF shortcut and opened the editor twice.
Both conflicting user configurations retained their original contents and
NTFS identities. One 378-byte photo reached `Legacy Album FromService`.
The worker retained its asset ID and account time after restart. The guest
uninstalled the private MSI and shut down. The result is
`artifacts/rust/prototype/8823dad/checks/windows-service-successor/verified.json`,
SHA-256 `8b8812c25b46749e4d0077ae9c7bf546adcac0f9af58c3aefc15fd19e54ed41e`.

To use one isolated Immich account from the original service through the
installed Rust watcher, add `--connected-service` to the successor command.
The protected task supplies a one-day root certificate to the guest's
machine store and removes it when the trial finishes. The standard account
provides the loopback HTTPS connection and saves a photo after the released
service registers its watcher. Compare the three server reports
`service-old`, `upload` and `restart` against both originals and their album.
