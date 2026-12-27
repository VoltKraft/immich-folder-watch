# New GNOME folders with a separate inotify quota

Use the [separate UID launcher](gnome-inventory-uid.md) when a private
single-directory watch fails with `ENOSPC` for the desktop account.
Keep that error with the original timeout. A failure to register a watch
does not identify the process using the other watches.

Use the same Fedora x64 prerequisites, local image and verified Linux
package as the final inventory trial. Set `bin` to the extracted Linux
program directory and `checks` to a private evidence directory. Choose
fresh output names. Allow for the container's 2 GiB memory limit.

```sh
set -eu
umask 077
qa=tools/rust-qa/prototype
(cd "$bin" && sha256sum --strict -c SHA256SUMS)
python3 -B -m unittest discover -s "$qa" -p test_gnome_inventory_uid.py
python3 -IB "$qa/gnome_inventory_uid.py" --exe "$bin/immich-folder-watch" \
  --new-folder-scope root --preflight --output "$checks/gnome-scope-uid-preflight-01"
python3 -IB "$qa/gnome_inventory_uid.py" --exe "$bin/immich-folder-watch" \
  --new-folder-scope root --output "$checks/gnome-scope-uid-01"
```

The preflight imports the [folder observer](gnome_folder_scope.py)
and checks 16 temporary inotify registrations under UID 65532. The
full run starts the ordinary `gnome_desktop.py --new-folder-scope root`
trial in a private Wayland session. It checks the initial root watch,
the absence of a child watch and the new child watch after opting in.
Both editor sessions must exit cleanly. The observer compares the
originals with their synthetic bytes before writing its report.

Keep `inputs.json`, `preflight.json` and `result.json` from the full
run. Require three distinct watcher processes. Only `root.jpg` should
upload initially. After opting in and restarting, require the same
root file and exactly `child/after-opt-in.jpg` and
`child/after-restart.jpg` in the uploads and SQLite mappings.
The earlier child stays outside both lists. The result covers the
software-rendered desktop and loopback peer only.
