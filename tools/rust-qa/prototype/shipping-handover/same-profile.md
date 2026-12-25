# Resuming the original Linux Flatpak database in Rust

This private Linux x64 test starts the signed 3.0.4 desktop, updates the same Flatpak ID to a deployment containing the selected native Rust worker, and returns to the signed 3.0.4 desktop. Use the release bundle, signature and runtime from the [installed Flatpak fixture](../../instance/flatpak-apphost/README.md). Select a new output directory.

```sh
python3 -B tools/rust-qa/prototype/shipping-handover/linux.py "$worker" \
  --same-profile --output "$out"
```

For the [reviewed December 2 runtime](README.md#update-the-installed-rust-profile-a-second-time)
add `--local-runtime-update`. Use a new directory for each attempt.

The 3.0.4 desktop receives synthetic settings and an empty data directory. It creates its own SQLite database and uploads the first original to a loopback peer. Normal Quit leaves a WAL-format database with no companion files.

On workers with `inspect-legacy`, the trial reads the shipping profile immediately
after Quit, checks its one configured folder and verifies the original file identities,
digests and absence of SQLite companions before the controlled handover.

The fixture retains the marker of this specific verified deployment and acquires the predecessor lock after Quit. A second Flatpak launch must fail before the fixture moves the entire profile directory into the `active` slot of a private profile created by the ordinary Rust executable. This same-filesystem rename preserves all data and directory inodes. The test uses the app's own private storage for the same pinned public CA bundle used by the outer test namespace. The media grant covers only this run's synthetic directory.

Current Rust writers require the persistent lock created during profile setup.
The first attempt must refuse the exchanged directory while its lock is
missing. Check the original files, rows and absence of WAL companions.
With the predecessor excluded, the fixture moves the original prototype
lock into the selected directory and verifies its identity across both scans.
Both the automatic startup backup and the explicit checkpoint must contain
the shipping rows, account clock and YAML. The first successful scan sends
zero uploads and the next adds one original.

After the writer exits, the fixture returns the lock to the stopped prototype
and moves the same directory back with the WAL and SHM. A separate copy of
the main database must contain only the shipping transfer. The signed
desktop must reconcile the folder, read both transfers and the advanced
clock, and send zero further uploads. This fixture controls the directory
exchange. Use the supported import for an installed profile.

`result.json` contains both process observations, pinned identities, backup digests, scan reports, account rows and peer transfer hashes. The test fixture controls all starts, active deployment changes and the profile namespace. An installed migration needs an installer that can establish those conditions and admit the first writer. A read-only `describe` on a clean shipping WAL expects the persistent writer lock from an earlier Rust writer session.

The `4807f00` run is recorded under `artifacts/rust/prototype/4807f00/same-profile-final/`. Its `result.json` SHA-256 is `9670479aecae9946f5da63ea1e6f1ab4938d3a62ace3a23e75cf5b258eb2847f` and its `source.zip` SHA-256 is `71473f4d7e0185c24f96335babf5032cbd7e3c80f39e9d2572c37cae4b2304d3`. The second transfer existed only in the returned 16,512-byte WAL. A separate copy of the main file confirmed that it still contained only the first transfer, and 3.0.4 recovered both.
