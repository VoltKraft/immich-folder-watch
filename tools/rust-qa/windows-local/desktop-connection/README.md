# Connection history in a fresh Windows Server desktop

The supervisor installs the German Windows Server 2025 x64 Desktop Experience
evaluation from the supplied ISO in a new private directory on the host's
`/tmp` tmpfs. The guest has two virtual CPUs, 2048 MiB RAM, a standalone
sparse 42 GiB logical system disk and guest loopback networking. The existing
[guest slot](../guest_slot.py) covers the entire installation and desktop test.

Use the Windows package and JSON receipt from the double build. From the
repository root, pass the verified ISO, embedded Python archive, ZIP, receipt
and a new evidence directory.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence"
```

The default QCOW2 trial selects image index 2 with compact system files.
Pass `--storage ram-zstd` to install the same image with normal files on a
42 GiB logical NBD volume. The host compresses its blocks in memory with
the nbdkit memory plugin's zstd allocator. This requires a user systemd
manager with delegated memory, swap and PID controls. The supervisor reads
the kernel's actual limits before attaching the disk. Its backend service
has swap disabled and an independent hard physical memory cap of at most
11.25 GiB. The budget also reserves 4.8 GiB for the host, 2 GiB for the
guest and 0.75 GiB for QEMU and setup overhead. A separate process checks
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

The supervisor requires at least 12 GiB available host RAM and a 9 GiB
scratch-disk budget at launch. It samples available RAM and free tmpfs space
twice per second. It stops upon reaching 4.65 GiB available RAM or 3.35 GiB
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

After the standard account confirms that the credential medium is gone,
`python3 -B console.py SCRATCH snapshot` captures the current display on
the second private QMP Unix socket. `click X Y` addresses the original
pixel coordinates and `key alt-tab` selects a window through Windows.

If the UI observer exits with an error, inspect `observer-failure-N.json`
while the supervisor continues to enforce the resource limits. After correcting
the four observer inputs in the checkout, create an empty `retry-ui` file in
the printed scratch directory within four minutes. Each retry mounts a
uniquely labeled read-only DVD of just those inputs, whose hashes are
recorded separately. The standard user runs up to four total attempts with
the original packaged binaries and a fresh synthetic profile per attempt.
