# Confirmed settings after loss of the Ubuntu guest

This trial publishes settings through the release-built Rust storage example on an x64 Ubuntu Noble guest. It uses the Ubuntu x64 compiler outputs and synthetic DELETE/WAL controls from revision `3c89efc`. Each journal has its own new cloud-image overlay and ext4 data disk. The first and second boot for that journal use those same two disks, the same virtio device order and the same filesystem UUID.

From the repository root, run the following on the native x64 KVM host. Supply the original Ubuntu x64 worker-backup ZIP from [feasibility run 46319793296](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46319793296/artifacts/15333388036). Its SHA-256 is `015dbfe129cb634f094bed9cc0593b12a4400e848659c4bd7623aac9162d7cb1`. The [Noble fixture](../../portal-noble/installed/README.md) supplies the signed base image and Ubuntu keyring. The launcher acquires the existing shared local VM slot. Each guest uses 1536 MiB, two virtual CPUs and no network adapter.

```sh
python3 -B tools/rust-qa/storage/publication-powercut/test_supervisor.py
python3 -B tools/rust-qa/storage/publication-powercut/run.py --archive /path/to/15333388036.zip
```

Before the first boot, the host authenticates the image, verifies the Actions ZIP digest and packages the two native executables and independently approved input and output YAML on a read-only ISO. Its approval contains the original host's absolute synthetic source paths. The guest mounts a new ext4 disk at the matching path. The synthetic ordinary user commits a file-size edit to SQLite. The WAL case keeps its original connection open and demonstrates that the edit changed only the WAL before storage startup.

The first guest publishes settings, keeps its original configuration descriptor open and emits the application receipt over virtio-serial. It also records the six native identities bound by the intent, the two backup generations and a separate guard. After checking the acknowledgement and synchronizing the host-side evidence file, the supervisor sends `SIGKILL` to its directly owned QEMU child. Both virtual disks use `cache=none`. The host retains the original console and JSON stream.

The second guest boots from the same disks. A fresh process tries an incorrect proposed digest, then confirms generation 402 using the independently recorded digest. The observer reopens the editor and verifies the active and archived YAML, the original inode, both generations through the independent recovery verifier, the live SQLite schema and each row including its rowid. It compares the intent to the filesystem device and inode of all six referenced objects and checks the guard. The host's `result.json` binds the original streams, the disk images and the native receipts for both boots.

The result covers abrupt guest termination with this virtual storage configuration and stable device numbering. The host and its storage remain powered throughout.

For an independent read of the final raw disks, run `python3 -B tools/rust-qa/storage/publication-powercut/verify_disk.py EVIDENCE --archive /path/to/15333388036.zip`. It reads ext4 inodes and file bytes with read-only `debugfs` and opens disposable SQLite copies. It compares the live file and both backups with the original archive's donor after applying the one fixture edit.
