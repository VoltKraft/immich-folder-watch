# Clicking Start watching while Quit waits for a check

The [tray restart trial](gnome_tray_restart.py) releases its final permission
check while the last upload is still pending. This [separate trial](gnome_quit_check.py)
keeps that same check pending after the original watcher exits. It tests a
fresh click in Overview before the editor can finish quitting.

Run on Linux x64 with the private GNOME Wayland, PipeWire, WirePlumber and
GStreamer tools used by the [GNOME trials](README.md). Provide previously
verified pairs of ordinary binaries. Set `BIN` to the new editor directory
and `CHECKS` to its evidence directory. Choose fresh paths for both outputs.

```sh
prior=artifacts/rust/prototype/5f8f36445e48589207b4bf9781de56e44281070e/local-1213
python3 -B tools/rust-qa/prototype/gnome_quit_check.py \
  --exe "$prior/linux/immich-folder-watch-linux-x64/immich-folder-watch" \
  --control --output "$prior/checks/quit-check-control-01"
python3 -B tools/rust-qa/prototype/gnome_quit_check.py \
  --exe "${BIN:?}/immich-folder-watch" --output "${CHECKS:?}/quit-check-01"
```

The driver creates a private desktop, session bus, network namespace and
test profile. A loopback peer holds the saved permission check at the album
PATCH request. The driver invokes **Quit** on the editor's exported tray menu
and waits for the original watcher using its PID handle. It then puts one
synthetic photo in the watched directory and sends a left click through
Mutter. The AT-SPI bounds locate **Start watching**. The Wayland event
record must show both press and release on the product surface near the
button center while the same checker is still waiting.

The control requires the two original `5f8f3644` binary digests, a second
watcher, one upload and its exact mapping. It uses **Stop watching** to
finish the old process after releasing the check. The candidate must disable
the button, leave the photo untouched with no upload or mapping, log one
watcher start and stop, and exit normally once the check returns. Both runs
verify that the editor kept its configuration. The private network and
desktop disappear at the end of each run.

## Quit and a queued tray restart

Run both schedules with the ordinary Linux x64 package. Choose a new
output directory on each repeat.

```sh
for trial in tray-restart tray-restart-busy
do
  python3 -B tools/rust-qa/prototype/gnome_desktop.py \
    --exe "${BIN:?}/immich-folder-watch" --check-permission-draft "$trial" \
    --output "${CHECKS:?}/$trial-01"
done
```

The first launch issues Restart twice during one transfer, then stops
the replacement during another transfer. Require two starts and two
stops before relaunch. The reopened editor receives Restart and Quit
while the final upload and permission check are still pending. Require
three starts and three stops in total, the original settings and three
distinct mappings in the saved album.

The busy trial needs at least two allowed CPUs. It gives only the reopened
editor's main thread idle scheduling priority on one CPU shared with a
one-second load. The tray and worker threads can still deliver events.
This changes timing without changing the product executables. The extra
start at `659dcc94` is intermittent. Repeat the busy trial and keep the
two counts from each attempt. The Rust queue test covers both events
already waiting, including a Close that hands control to the hidden editor.

## Local results on GNOME Shell 51.2

Both observations used the packaged `5f8f3644` worker and the same driver.
The button occupied `(8,192,104,22)` in client coordinates. Both trials
recorded a press and release at `(60,203)`.

| Record below `$prior/checks` | Editor | Start button | Watch starts | Uploads and mappings | Additional Stop needed |
|---|---|---|---:|---:|---|
| `quit-check-before-09/result.json` | Packaged `5f8f3644` | Enabled | 2 | 1 | Yes |
| `quit-check-after-02/result.json` | Local `7b453da2` | Disabled | 1 | 0 | No |

Both processes exited with status zero. The first run transferred
`after-quit.jpg` before the peer released the check. Repeat with the next
matched package to qualify the packaged change. Windows requires its own
desktop observation.

## Pause during a check and restore without a tray

Use the verified pair at `a83ecf87` for the two controls. Set `old` to
its executable directory and use a separate output for each trial.

```sh
driver=tools/rust-qa/prototype/gnome_quit_check.py
for trial in paused-scan trayless-restore
do
  python3 -B "$driver" --exe "${old:?}/immich-folder-watch" --control \
    "--$trial" --output "${CHECKS:?}/$trial-control"
  python3 -B "$driver" --exe "${BIN:?}/immich-folder-watch" \
    "--$trial" --output "$CHECKS/$trial"
done
```

On Wayland, pause monitoring while the saved check waits. **Start watching**
stays enabled. The old editor offers **Scan once** but ignores the click.
The new editor disables it until the check finishes. Check one transfer
after release, no replacement watcher and normal Quit.

On the private Xwayland display, the [window manager observer](gnome_trayless_restore.py)
delays tray registration, handles the minimize request and restores
the same window. Require an unmap and map with the same XID, a live
log reader after restore and a working Language menu after registration.
The old editor loses both. Keep the original watcher and quit through
the tray. This test does not exercise a Windows taskbar or Wayland
surface recreation.
