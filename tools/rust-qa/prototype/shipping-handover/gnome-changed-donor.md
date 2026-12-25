# Keep an interrupted copy and import the updated profile on GNOME

Run the [GNOME trial](gnome_changed_donor.py) alongside the
[worker comparison](changed-donor.md). Set `bin` to an extracted, verified
Linux x64 portable directory and `checks` to a private directory under
ignored artifacts. Each run needs a fresh output directory. Use a host with
Bubblewrap, GNOME Shell with headless Wayland, a software Vulkan driver,
D-Bus, AT-SPI, Flatpak, OSTree, a C compiler and Python 3.11+ with PyGObject,
Pillow and SQLite. Run from the repository root.

```sh
set -eu
umask 077
for language in en de
do
  for phase in claim witness retirement registry
  do
    python3 -IB tools/rust-qa/prototype/shipping-handover/gnome_changed_donor.py \
      --exe "$bin/immich-folder-watch" --language "$language" --phase "$phase" \
      --output "$checks/changed-donor-gnome-$language-$phase-01"
  done
done
```

The driver checks both executables against the release compiler receipt
and `REVISION.txt`. For a development pair, add `--local`. Those results
record the executable hashes and a null revision and cannot qualify a package.

Each run uses its own home, Flatpak installation directories, session bus,
GNOME Shell and loopback network. The worker first uploads one synthetic
photo to a local test peer. The driver adds its mapping and account clock to
the [synthetic .NET database](../../../../rust/tests/fixtures/legacy/linux/sqlite/sensitive.sql).
It moves the fixture's expired tombstone deadline to 2099 so ordinary
cleanup will retain that row for comparison. In the first two trials
interrupt the first import after the registry claim or its second
record. The first dialog has no previous profile. In the last two
trials, after one successful import,
the driver changes the YAML and commits changes to all four tables in the donor WAL.
During the second import the [flush probe](import_flush.c) returns EIO
after writing either the previous profile's retirement record or the
registry link. Both failures precede publication of the staged directory.
The driver changes the YAML and all four tables again, leaving the main
database bytes unchanged. The probe applies only to the setup import.

1. Launch the editor and read the changed-profile dialog through AT-SPI.
   Check the source, proposed directory and any previous profile. Choose **Keep copy
   and review** or **Kopie behalten und prüfen**. The preserved directory
   must retain the staging inode and original files, with a permanent
   marker tied to the registry link.
2. Read the updated-profile dialog. The preserved directory is now the
   previous destination and the proposed one must be new. Neither prompt
   may start a watcher or send a request to the peer. Choose **Import
   updated profile** or **Aktualisiertes Profil übernehmen**. A temporary
   launcher records worker arguments before replacing itself with the
   original worker. Check one preservation, one confirmed import and one
   watcher for the selected destination and receipt.
3. Check one unchanged photo and zero uploads, downloads, pending items
   and failures. Quit, restart directly with the original pair and repeat.
   After each Quit compare the selected profile, exact YAML bytes, SQLite
   integrity and all eleven rows including row IDs with the latest donor.
   Check the previous and preserved copies, the donor and the original photo.

Keep `inputs.json`, `result.json` and the session logs. The row digest covers
the four table names and their ordered rows including row IDs, encoded as
compact Python JSON with sorted keys. This isolates the editor and worker
recovery path. The signed .NET handover, live Immich and Windows trials
remain separate.
