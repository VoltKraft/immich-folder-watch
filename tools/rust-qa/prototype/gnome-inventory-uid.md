# GNOME final inventory with a separate inotify quota

Use [gnome_inventory_uid.py](gnome_inventory_uid.py) for the private
[uploadNew Stop and Start trial](gnome_final_inventory.py) when the Linux
desktop account has exhausted its inotify quota. The GNOME observer, editor
and worker must share the same UID and process namespace. The observer
identifies the editor's actual worker and compares its inotify descriptors
with the first 16 source directories. The 17th source uses periodic scanning.

Use an authenticated, extracted Linux x64 package from one commit. Verify
the archive independently. Keep the two executables, `REVISION.txt` and
`SHA256SUMS` together. Use a Fedora x64 host with the native
[GNOME prerequisites](README.md#local-x64-linux-prototype), Mesa software
rendering and the local Docker image pinned by
[native_watch_container.py](native_watch_container.py). The launcher
requires support for nonrecursive read-only bind mounts. It does not pull
images or change the host's watch limits.

From the repository root, set `bin` to the extracted program directory and
`checks` to an existing private evidence directory. Choose fresh output names.

```sh
set -eu
umask 077
qa=tools/rust-qa/prototype
(cd "$bin" && sha256sum --strict -c SHA256SUMS)
python3 -B -m unittest discover -s "$qa" -p test_gnome_inventory_uid.py
python3 -IB "$qa/gnome_inventory_uid.py" --exe "$bin/immich-folder-watch" \
  --output "$checks/gnome-final-preflight-01" --preflight
python3 -IB "$qa/gnome_inventory_uid.py" --exe "$bin/immich-folder-watch" \
  --output "$checks/gnome-final-uid-01"
```

The preflight checks CLI and Python dependencies, the GNOME settings schema,
the software renderer path, loopback isolation, UID 65532, process privileges
and 16 real watch descriptors. It closes the descriptors before the desktop
trial. With `--preflight`, the run stops here without starting a desktop.

The full run starts [gnome_desktop.py](gnome_desktop.py) with
`--check-final-inventory` on a private headless Wayland display. It uses
the host's GNOME tools, libraries and data under `/usr/bin`, `/usr/lib64`,
`/usr/libexec` and `/usr/share`, plus `/etc/fonts` and `/etc/ld.so.cache`.
Those mounts are read-only and exclude nested mounts. Only disposable
copies receive container labels. Account and machine identities are
synthetic. The container has two CPUs, a 2 GiB memory limit, no added
capabilities, no host desktop sockets and only loopback networking.
Allow for that memory alongside other work. Profiles, synthetic media,
screenshots and private logs disappear with the container.

Keep `inputs.json` and `preflight.json` with the full run's `result.json`.
Require a normal Quit with three distinct workers, Stop before the
120-second interval, zero uploads before the first restart and exactly
one matching upload across the two starts. The sole mapping must identify
`arrival.jpg`. A preflight alone provides no desktop result. For a failed
session, inspect the fixture frame names and line numbers in `failure.json`
when present. Repeat with a new output directory after addressing the cause.
Keep this software-rendered result separate from measurements on an idle
desktop and from physical display or login checks.

## Observe the upload batch interval

The [batch observer](gnome_upload_queue_order.py) needs a native watch
to measure the full batch before the next periodic scan. Run the
ordinary packaged editor against the loopback peer under UID 65532.

```sh
python3 -IB "$qa/gnome_inventory_uid.py" --exe "$bin/immich-folder-watch" \
  --upload-batch-interval --preflight --output "$checks/batch-preflight"
python3 -IB "$qa/gnome_inventory_uid.py" --exe "$bin/immich-folder-watch" \
  --upload-batch-interval --output "$checks/batch-uid"
```

In `result.json`, check the two Overview readings with one pending
photo. The first photo waits for the configured 16-second interval.
The next three fill a batch and transfer early. The next partial batch
waits for the interval again. Require the same five mappings in the
second session with no repeated upload. The sixth upload is a separate
manual scan after the editor exits.

## Remove the 257th photo

The [ordinary GNOME deletion observer](gnome_large_deletion.py)
removes the last file after all 257 downloads have settled. The Linux
worker uses an inode watch to establish the unlink of an original beyond
its first 256 open files. If the editor reports that it could not observe
the absence and retained the server original, check whether a single
inotify watch on an empty private directory also fails with `ENOSPC`.
Record both results. Leave the host's limits and other applications alone.

With the package and prerequisites above, run the same observer in the
private session. Use fresh output directories for both steps.

```sh
python3 -IB "$qa/gnome_inventory_uid.py" --exe "$bin/immich-folder-watch" \
  --large-deletion trash --preflight --output "$checks/gnome-deletion-preflight-01"
python3 -IB "$qa/gnome_inventory_uid.py" --exe "$bin/immich-folder-watch" \
  --large-deletion trash --output "$checks/gnome-deletion-uid-01"
```

Check the package hashes, 256 open photos and no open handle on
`photo-256.jpg` before unlink. Require exactly one recoverable trash
request for `photo-256`, the original mapping ID with its expiry, and
the other 256 originals unchanged. The second watcher must report no
pending or failed transfers. Keep the two quota conditions separate.

## Verify the originals against Immich

The [worker comparison](large_folder_immich.py) uploads 257 synthetic
PNGs to a new album on the [disposable Immich server](immich_server.py).
It unlinks the last file while the watcher is running. Run it on Linux
x64 with the extracted package above and a fresh output file.

```sh
umask 077
python3 -B "$qa/large_folder_immich.py" "$bin/immich-folder-watch-worker" \
  --output "$checks/live-unlink.json"
```

If the worker reports an unavailable watch and retains the original,
keep the error and the failed private watch measurement. Repeat with
[the isolated worker launcher](large_folder_immich_uid.py). It uses
the pinned local Python image, UID 65532, a read-only copy of the
worker and observers, and a private tmpfs. The launcher checks the
temporary Compose project, internal network and server address before
joining that network. Only this test needs the network. The GNOME
deletion observer above still uses loopback. The server uses the
low-memory API configuration and a fresh database and library.

```sh
python3 -IB "$qa/large_folder_immich_uid.py" "$bin/immich-folder-watch-worker" \
  --output "$checks/live-unlink-uid.json"
```

Match `workerSha256` to the package. Check the initial open files and
whether they included the last photo. Require 257 verified original
downloads including the trashed photo, 256 active members and 256
unchanged files after restart. A successful retry under another UID
does not establish that the original desktop has free watches.
