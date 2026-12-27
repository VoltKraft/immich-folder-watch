# Windows x64 power loss on a fresh encrypted disk

Use one [local Desktop Experience guest](../README.md) at a time.
The [historical Windows receipts](../../../prototype/shipping-handover/windows/README.md#power-loss-after-the-acknowledged-import-and-the-first-rust-transfer)
used a different account and overlay chain. This route accepts no backing
disk or existing Windows installation.

## Inputs and resource checks

Use the verified Server 2025 x64 ISO, embedded Windows Python ZIP, release
3.0.4 x64 MSI, PowerShell 7.7.0 x64 ZIP and the double-built portable
candidate with its original receipt. Obtain the full Git revision and
portable ZIP SHA-256 from the [candidate record](../../../../../docs/rust/candidate-artifacts.md).
Review the host's storage health and historical Btrfs counters before
starting. Set `known_corruptions` to that previously reviewed cumulative
count. Stop and investigate any increase. The supervisor compares direct
and buffered ISO reads and rejects storage counter changes.

Run from the repository root as the normal desktop user. The host needs
KVM, QEMU, the usual firmware and DVD tools, tmpfs at `/tmp` and the
[anonymous encrypted disk](../encrypted_disk.py) reserve at `/var/tmp`.
The guest has 3072 MiB of fixed RAM, two virtual CPUs and no network
adapter. Choose a new private evidence directory outside the temporary
guest storage for each run. Allow space for the read-only observer DVDs.

```bash
tests=tools/rust-qa/windows-local/desktop-connection/powercut
python3 -IB "$tests/test_powercut.py"
python3 -IB "$tests/supervisor.py" checkpoint \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" \
  "$shipping_msi" "$powershell_zip" "$new_evidence" \
  --revision "$revision" --package-sha256 "$package_sha256" \
  --known-corruptions "$known_corruptions"
```

Repeat with `accepted` and a fresh output directory. Both modes install
Windows from scratch, create a synthetic WPF transfer, verify a normal
tray Quit, remove the original MSI and shut down Windows. Each subsequent
start uses the same anonymous disk and firmware bytes. The supervisor
checks the stopped disk and firmware at both ends of each transition and
refuses a mismatch or failed image check. A new read-only DVD supplies
the previous host receipt. Each QEMU process uses the existing shared
VM slot, parent-death handling and independent reserve watcher.

## Console

Use the private scratch path printed by this invocation only. The supervisor
refreshes `screen.ppm` there during the first three minutes of setup and
before each manual sign-in. If the Windows Setup boot option is highlighted,
create the empty `continue-setup` marker. Allow ordinary installation and
the first automated standard-user session to finish without further input.
The observer disc is already present.

After each cold start, inspect the current screen in that same scratch
directory. Use only the following empty marker files when the corresponding
Windows prompt is visible. The supervisor consumes them once.

| Current screen | Marker in scratch | Effect |
| --- | --- | --- |
| Windows Recovery Environment with **Continue** selected | `continue-windows` | Press Enter |
| Lock screen asking for Ctrl+Alt+Delete | `unlock-console` | Send Ctrl+Alt+Delete |
| The disposable **ifw-ui** account with its password field focused and empty | `enter-standard-login` | Complete that one standard sign-in |

Never request sign-in at a different screen. The supervisor keeps the
temporary standard login in memory across cold boots. The setup DVD is
ejected and removed before the first desktop session. Windows clears its
one-time logon configuration. No setup DVD or password is retained in
the evidence. If a prompt cannot be identified, stop the supervisor
normally and allow it to remove the disposable disk and key.

## Evidence

In `checkpoint` the host cuts power after the import acknowledgement,
then again after one new upload and checkpoint. The final boot compares
the installed-profile registration and import receipt, the expected
originals and NTFS identities, the transfer clock and both hashes of
the restored checkpoint. In `accepted` the independent host peer retains
the original before the first response. The second complete upload must
receive a duplicate reply for that exact asset. COM1 carries observations,
COM2 requests normal shutdown and COM3 carries the private upload relay.
Both modes require two subsequent scans and a visible editor with ordinary
Quit and no further upload.

The supervisor records the signal and positive disk flush count at each
cut. It also checks the fixed memory and direct I/O of both writable
devices. The final verification requires normal shutdown and cleanup of
the scratch area, encrypted disk and key. To replay from saved inputs,
run the following command and compare with `verified.json`.

```bash
python3 -IB "$tests/verify.py" "$new_evidence" "$windows_package" "$windows_receipt" \
  --revision "$revision" --package-sha256 "$package_sha256"
```

A missing receipt, failed comparison or incomplete cleanup leaves the
run unqualified. Retain the phase evidence for diagnosis. When the worker
exits unsuccessfully during `describe` or `scan`, the guest records the exit code,
a fixed error category, the database header mode and file sizes after
the call. The upload relay loads its own copy of the command helper.
The guest checks both helpers and only reports commands against the
test destination. For a WAL refusal or failed WAL scan it checks the
first two index headers and, when the WAL header is complete,
lets SQLite open a temporary copy of the main file and WAL without the
shared index. It records only fixed categories and boolean comparisons.
The original files stay closed to SQLite. The observer never forwards
worker output or retries a failed call. A successful diagnostic copy
cannot qualify a failed trial. Unknown errors stay unclassified. Restart only
from fresh installation media. The lightweight tests use synthetic ZIP
members, reports and a simulated serial peer. Native execution is required
to qualify Windows behavior.
