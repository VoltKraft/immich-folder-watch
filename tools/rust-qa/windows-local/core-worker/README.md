# Offline Windows Server Core worker trials

Use this route for Windows x64 worker checks on NTFS. It installs Windows Server 2025 Standard Evaluation Core from the supplied German x64 ISO in a new private tmpfs directory. QEMU uses the project's local guest slot, two CPUs, fixed 2048 MiB RAM, UEFI and one new standalone 42 GiB sparse disk. The guest has no network adapter. The test HTTP peers run on guest loopback.

The host needs KVM, QEMU, the 4 MiB OVMF QCOW2 firmware files, xorriso and Python 3.11 or later. Installation requires at least 12 GiB available host RAM and 10 GiB available on /tmp, which must be tmpfs. The supervisor stops the guest below 4.25 GiB available host memory, below 3 GiB free tmpfs space or above 9.5 GiB allocated to the guest disk. Keep the supervisor running throughout a trial. The embedded Windows Python archive and installation ISO are verified by SHA-256 before use. The installer generates a fresh local provisioning credential for each guest installation. The tested worker runs under LocalService in a dedicated writable directory.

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

For connectivity history, select `--case connection-history`. Use the 8a37872 package with `--previous` to observe the former behavior. Add `--case connection-stop` to check a ping when an upload is still in progress. On the current package, `--case connection-status` also checks an unanswered ping without a concurrent upload. Use `--case connection-deadline` for the first endpoint timeout, fallback timeout and immediate transport failure.

For a library mirror with many local album directories, submit
`--case large-album-directories --previous` with the original `5b4bdbe`
package. Submit the same case with the corrected package and omit
`--previous`. Compare the transfers with 512 and 513 directories, the
recorded album ownership and the result of reopening the profile.

Each job has its own read-only DVD digest and temporary profiles. The host writes the exact fixture and worker digests to inputs.json. It saves the selected JSON results and serial output only after the guest job has exited. Once all selected jobs have exited, request a shutdown, wait for the installer command to exit, then collect the process, QMP and resource receipts. The cleanup command verifies the free VM slot and standalone scratch disk before releasing the entire task directory, including its answer file and guest credential.

```sh
touch "$scratch/finish"
# After the installer command exits
python3 -B "$core/cleanup.py" "$scratch" "$shutdown_evidence"
```

The host sends a fixed shutdown request over a separate private serial port. A provisioned guest helper acknowledges it and runs the Windows shutdown command. The worker keeps its limited account throughout. The host falls back to ACPI if the helper does not acknowledge the request or if the guest remains active for another 45 seconds. Read shutdown-request.json, the job's exit and QMP's shutdown reason separately. The supervisor ends a remaining guest after 240 seconds. A fresh installation is required for another session.
