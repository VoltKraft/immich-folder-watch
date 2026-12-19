# Journal and log directory in the installed Flatpak

Use the [private GNOME harness](../README.md) with a verified x86_64 bundle
and its adjacent `build.json`. The test needs the local Freedesktop runtime,
GNOME Shell, Nautilus, systemd-journald, systemd-cat, journalctl and a
dbus-monitor that prints directory descriptor metadata. From the repository
root, choose a new output directory.

```sh
qa=tools/rust-qa/prototype/flatpak
python3 -IB "$qa/installed-logs/test_installed_logs.py"
/usr/bin/python3 -B "$qa/gnome_trial.py" --mode installed-logs \
  --output "$results" "$bundle"
```

The test uses a synthetic non-root account in a private Wayland session,
an isolated volatile journal and one loopback HTTP peer. It installs the
original bundle and keeps the camera and profile inside the application's
own data directory. No filesystem override or Documents grant is needed.

Check `result.json` for one journal entry with the watcher's PID, priority 6
and the private machine ID. An independent control checks journal delivery.
The editor must show the exact saved transfer in **Session log** on both
starts. The profile log must contain no system-log fallback for this transfer.

A third start uses the installed worker's saved relative file target. The
private Nautilus service must report no open location before **Open logs**.
Compare the directory inode in `open-uri.log` with `fileManager.directoryInode`.
The portal passes that directory to Nautilus, which must report exactly the
expected URI. The photo, mapping, database inode and account clock must
survive all three starts with one upload. This check covers the local app
directory. Test external Documents grants and file locking separately.

## Compare immediate and delayed Open logs

For the [intermittent Nautilus timeout](../../../../../docs/status.md#flatpak-and-profile-handover-at-56a25007),
use two fresh private desktops with the same bundle. Keep each output even
if a command fails. Run the two commands separately on native GNOME.

```sh
/usr/bin/python3 -B "$qa/gnome_trial.py" --mode installed-logs --logs-delay 0 \
  --output "$results/immediate" "$bundle"
/usr/bin/python3 -B "$qa/gnome_trial.py" --mode installed-logs --logs-delay 2 \
  --output "$results/delayed" "$bundle"
```

The optional flag records `logsDelaySeconds` in `inputs.json` and
`result.json` and enables the same extra D-Bus tracing for both controls.
With the flag omitted the ordinary trial runs without the added trace or
delay. The output path never selects the delay.

After Nautilus reports no open location and the monitor starts, the
observer measures the wait before selecting **Connection** and **Open logs**.
Check `fileManager.delayNs` and `fileManager.settled` in the result. For 0
expect `false` and no intentional sleep. For 2 require at least 2,000,000,000
nanoseconds, an empty `fileManager.afterDelay` and `true`. Missing timing
evidence leaves the comparison incomplete. A delay alone cannot establish
Nautilus readiness.

Compare `open-uri.log` across runs. Match the OpenFile sender and serial
to the reply destination and reply serial. Use its request path to identify
the corresponding Response and compare sender departure in NameOwnerChanged
with the Nautilus Open call. Retain any portal errors and timeouts. A
returned handle alone does not establish that the expected directory opened.
