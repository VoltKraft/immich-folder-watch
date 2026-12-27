# Quit during a portable GNOME login change

Run the [observer](gnome_login_quit.py) from the repository root on Linux x64.
Use the [private GNOME Wayland prerequisites](README.md), a C compiler and
two previously verified editor and worker pairs. Each run needs a fresh output
directory. Set `BIN` to the directory of the new pair and `CHECKS` to its
private evidence directory.

```sh
prior=artifacts/rust/prototype/5f8f36445e48589207b4bf9781de56e44281070e/local-1213
python3 -B tools/rust-qa/prototype/gnome_login_quit.py \
  --exe "$prior/linux/immich-folder-watch-linux-x64/immich-folder-watch" \
  --control --output "$prior/checks/gnome-login-quit-control-01"
python3 -B tools/rust-qa/prototype/gnome_login_quit.py \
  --exe "${BIN:?}/immich-folder-watch" --output "${CHECKS:?}/gnome-login-quit-01"
```

The driver binds only the two product binaries from the supplied directory
into the [disposable namespace](../performance/linux.py). It starts a private
GNOME Shell, session bus and loopback HTTP peer. The editor uses a fresh
profile, a separate XDG configuration home and an empty media directory.
The host login files and running desktop are outside this namespace.

The driver uses the editor's AT-SPI actions to check **Start in background at
login** and immediately choose **Quit**. The [small observer](gnome_login_quit.c)
holds the successful return from the real `fsync` on the first private staging
file. It matches the PID, device and inode of the file before publication.
The observer removes its preload setting before the editor starts any workers.
It times out with an error after about 30 seconds if the driver stalls.

The watcher must still be running at the file barrier. Its original PID handle
must signal exit after **Quit** and before the barrier is released.

- `--control` requires the exact two SHA-256 values from `5f8f3644`. The
  original editor must exit successfully while the write is held. Only the
  temporary file remains and the final login entry is absent.
- The new editor must remain alive through that watcher exit. After release,
  it must exit with status zero and leave one private desktop entry with the
  original inode, mode `0600`, exact executable and explicit profile. A second
  launch without the observer must show the checked setting and quit normally.

`inputs.json` identifies both binaries and the observer. `result.json` records
the observed outcome, PIDs and file identities. A local development pair can
exercise the fix. Record its hashes separately from packaged acceptance.
The trial covers portable entry publication. Actual login dispatch, installed
Flatpak portal responses and Windows shortcut changes need separate checks.

## Local comparison on GNOME Shell 51.2

The private Wayland runs in `$prior/checks/login-before-01/result.json` and
`$prior/checks/login-after-01/result.json` used the same packaged `5f8f3644`
worker. The original editor exited with status zero while the write was held
and left only the temporary file. The locally built `7b453da2` editor
(`69f324919b73e83001ebef32717ac88e904cbe9c371fac2ff8ff39bd73b8e6cb`)
waited beyond the watcher exit, published the staged inode after release
and left no temporary file. The entry SHA-256 matched the control's staged
bytes. The second launch showed **Start in background at login** checked.
Both editor exits returned zero. Repeat with the next matched release pair
for package evidence.
