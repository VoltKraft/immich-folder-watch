# Offline Windows Server Core worker trials

Use this route for Windows x64 worker checks on NTFS. It installs Windows Server 2025 Standard Evaluation Core from the supplied German x64 ISO in a new private tmpfs directory. QEMU uses the project's local guest slot, two CPUs, fixed 2048 MiB RAM, UEFI and one new standalone 42 GiB sparse disk. The guest has no network adapter. The test HTTP peers run on guest loopback.

The host needs KVM, QEMU, the 4 MiB OVMF QCOW2 firmware files, xorriso and Python 3.11 or later. Installation requires at least 12 GiB available host RAM and 10 GiB available on /tmp, which must be tmpfs. The supervisor stops the guest below 4.25 GiB available host memory, below 3 GiB free tmpfs space or above 9.5 GiB allocated to the guest disk. Keep the supervisor running throughout a trial. The embedded Windows Python archive and installation ISO are verified by SHA-256 before use. The installer generates a fresh local provisioning credential for each guest installation. The tested worker runs under LocalService in a dedicated writable directory.

By default the disk also lives on tmpfs. For an anonymous local LUKS
disk, append `--storage encrypted-local` to the install command. This
uses the [desktop storage helper](../desktop-connection/encrypted_disk.py)
and keeps firmware, setup files and job DVDs in private tmpfs. Admission
requires 8.05 GiB available memory, 3.95 GiB free tmpfs and 51 GiB free
on the local filesystem. The running memory, tmpfs and allocation limits
above still apply. Keep 8 GiB of disk space free. The maximum image
length is 11 GiB. Keep the supervisor alive through the final integrity
check, storage counter comparison and disposal of the image and key.

From the repository root, choose the supplied ISO and a new scratch name. Run the installer in its own terminal.

```sh
core=tools/rust-qa/windows-local/core-worker
scratch=/tmp/ifw-core-upload-new
python_zip=artifacts/rust/local-windows-server-2025-x64/20261128/rw03-workspace/python-input.zip
python3 -B "$core/install.py" "$scratch" "$windows_iso" "$python_zip"
```

The supervisor updates setup-screen.ppm in the scratch directory until the limited worker account is ready. If the Windows Boot Manager displays **Windows Setup [EMS Enabled]** as the selected entry, create the empty file `continue-setup` in the scratch directory. The supervisor sends one Return key. Windows Setup selects image index 1 and partitions the disposable guest disk. At the first logon, the seed DVD provisions the restricted worker task. Its serial line starts with `IFW-CORE READY S-1-5-19`.

In a second terminal, submit a test DVD containing the revision-checked worker, its commit marker and the test scripts. Pass the JSON receipt from the double-packaging check. The output directory must be new. A previous-mode trial uses the original f44b0ae worker. A current-package trial exercises the regular monitoring and stop cases. The legacy options add the original 9bada23 worker that writes the earlier pending journal.

```sh
python3 -B "$core/trial.py" "$scratch" "$previous_package" "$previous_receipt" "$old_results" --previous
python3 -B "$core/trial.py" "$scratch" "$current_package" "$current_receipt" "$new_results" \
  --case watch --case stop --case restart --case final-inventory --case reorder --case legacy-scope \
  --legacy "$journal_donor_package" "$journal_donor_receipt"
```

For [upload-all with 100,001 entries](../../prototype/README.md#upload-all-from-a-large-local-folder),
use the original `0892ad1` ZIP and its double-build receipt with `--previous`.
The three cases run sequentially in independent directories on the same
Core installation. Supply a new evidence directory for each DVD.

```sh
old=artifacts/rust/prototype/0892ad1
python3 -B "$core/trial.py" "$scratch" \
  "$old/windows-x64/immich-folder-watch-windows-x64.zip" "$old/checks/windows-reserve-package.json" \
  "$old_results/upload-all" --previous --case filtered --case history --case eligible
python3 -B "$core/trial.py" "$scratch" "$current_package" "$current_receipt" \
  "$new_results/upload-all" --case filtered --case history --case eligible
```

In `filtered.json` compare the first two uploads, both mappings and the
account clock on cold restart, then the third arrival and the manual scan
of the fourth JPEG. The previous worker must refuse 100,001 entries and
admit the selected JPEG after removal of one excluded file. In
`history.json` compare the digest of all 100,000 retained rows, including
row IDs. Only the missing photo should lose its mapping. The new mapping
and clock must survive restart. In `eligible.json` require 100,001 pending
JPEGs and `selected.jpg` first by timestamp. Stop after that first batch
with 100,000 pending. Check each report's worker hash and `tempRemoved`.

Allow 1 GiB free on the guest NTFS volume before each case. The host
supervisor still limits total disk allocation to 9.5 GiB. Deleting a
fixture inside Windows need not reclaim its host allocation. Check
`resources.jsonl` between DVDs and use a fresh Core installation if the
remaining space is too small. The [earlier eligible run](../../../../docs/status.md#upload-all-from-a-large-local-folder)
needed about 768 seconds. The driver allows 900 seconds per scan or
Stop and the host waits up to 90 minutes per DVD. On a slow guest,
submit `--case eligible` separately in a new output directory.

For connectivity history, select `--case connection-history`. Use the 8a37872 package with `--previous` to observe the former behavior. Add `--case connection-stop` to check a ping when an upload is still in progress. On the current package, `--case connection-status` also checks an unanswered ping without a concurrent upload. Use `--case connection-deadline` for the first endpoint timeout, fallback timeout and immediate transport failure.

For realtime history, run `--case realtime-history --previous` with the
9b4e8e5 archive, then `--case realtime-history` with the current archive.
Both workers contact a guest-loopback Socket.IO peer. The case checks
namespace refusal and a server ending the subscription at Warning, connection
and local Stop at Information, and a subscribed album event at Debug. After
Stop, it compares the reopened profile history and both daily log files with
the expected levels and messages.

For a library mirror with many local album directories, submit
`--case large-album-directories --previous` with the original `5b4bdbe`
package. Submit the same case with the corrected package and omit
`--previous`. Compare the transfers with 512 and 513 directories, the
recorded album ownership and the result of reopening the profile.

For compressed Immich album inventories, run the archived `589014bd` package
and then the candidate in the same private Core guest.

```sh
python3 -B "$core/trial.py" "$scratch" "$previous_package" "$previous_receipt" "$old_results" \
  --case encoded-inventory --previous
python3 -B "$core/trial.py" "$scratch" "$current_package" "$current_receipt" "$new_results" \
  --case encoded-inventory
```

The guest checks gzip, deflate and Brotli with negotiated and fixed server
responses, plus an uncompressed control. Each profile receives a new original
after restart. Compare the returned bytes, NTFS file identity, SQLite mapping
and request headers in `encoded-inventory.json`. A separate control damages
an empty inventory while Immich reports the tracked asset is in its trash.
Only the complete empty inventory may remove the local file. The archived
worker receives uncompressed inventories from the negotiating peer and
refuses all three fixed encodings before downloading an original.

For a Windows workspace test under a short temporary directory name, use the
original `rust-workspace-windows-x64-<commit>` compiler ZIP and its Actions
SHA-256. Run the two commands in turn on the same guest, with distinct result
directories and full Git revisions.

```sh
python3 -B "$core/short_temp.py" "$scratch" "$old_workspace" "$old_sha" "$old_revision" "$old_results" --previous
python3 -B "$core/short_temp.py" "$scratch" "$new_workspace" "$new_sha" "$new_revision" "$new_results"
```

The guest runs every upload-worker library test first with the long name,
then with the 8.3 alias of the same private NTFS directory as `TMP` and
`TEMP`. Compare each case, its exit code and its panic location in
`short-temp.json`. Both versions also run the complete application library
under short `TEMP`. The control must reproduce the 18 original mapping
failures, and the corrected library must pass both paths. A separate
diagnostic records a single test under a long name containing a literal tilde.
For versions with the literal-name correction, add `--literal-history`
to the new workspace command. This requires the application test for the
unavailable source and its neighbor, and the storage test that reopens a
mapping and pending repair for the existing NTFS directory `TEST~7`. It
also runs the complete upload test set under the literal tilde TEMP name.

To compare ordinary production workers, pass the
`rust-prototype-worker-windows-x64-<commit>` compiler artifact instead.
The test saves a normally named source, sends a synthetic original to the
guest's loopback peer, reopens the profile and selects the verified 8.3
alias of the same directory. It compares the original bytes, asset ID,
stored source path, SQLite file identity, mapping row ID and account time
through restart and reselection. A second private profile uses the literal directory
name `Camera originals~edited` and reopens its saved mapping on the next scan.
The corrected worker also watches that directory beside an independent
upload folder. The running watcher uploads from the neighbor during a
disconnect and from the returned directory after its original NTFS
identity is available again. A separate cold scan records the result
while the source is missing. If path validation refuses this scan, the
test removes the disconnected source from the settings and checks the
pending neighbor upload. After restoring both sources it checks two more
starts for stable mappings and account time. The drive receipt records
the detach method and release of its private test letter.

```sh
python3 -B "$core/short_temp.py" "$scratch" "$old_worker_zip" "$old_worker_sha" "$old_revision" "$old_results" --worker-only --previous
python3 -B "$core/short_temp.py" "$scratch" "$new_worker_zip" "$new_worker_sha" "$new_revision" "$new_results" --worker-only
```

Each job has its own read-only DVD digest and temporary profiles. The host writes the exact fixture and worker digests to inputs.json. It saves the selected JSON results and serial output only after the guest job has exited. Once all selected jobs have exited, request a shutdown, wait for the installer command to exit, then collect the process, QMP and resource receipts. The cleanup command verifies the free VM slot and standalone scratch disk before releasing the entire task directory, including its answer file and guest credential.

```sh
touch "$scratch/finish"
# After the installer command exits
python3 -B "$core/cleanup.py" "$scratch" "$shutdown_evidence"
# For a completed encrypted-local trial, verify the six retained records offline
python3 -B "$core/verify_cleanup.py" "$shutdown_evidence"
```

The host sends a fixed shutdown request over a separate private serial port. A provisioned guest helper acknowledges it and runs the Windows shutdown command. The worker keeps its limited account throughout. The host falls back to ACPI if the helper does not acknowledge the request or if the guest remains active for another 45 seconds. Read shutdown-request.json, the job's exit and QMP's shutdown reason separately. The supervisor ends a remaining guest after 240 seconds. A fresh installation is required for another session.
