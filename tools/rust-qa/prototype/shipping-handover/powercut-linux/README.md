# Power loss after importing the installed GNOME profile

Run the packaged Linux x64 worker against a retained, synthetic .NET profile. The signed Flatpak originally uploaded `shipping.jpg` under GNOME Wayland and committed its mapping and account clock. The observer copies that donor's exact YAML, database, original bytes and file timestamp onto fresh guest storage. The new upload goes to a private HTTP peer on loopback. The guest has no network interface other than loopback.

Run this command on the native KVM host with the ordinary Linux package and its full Git revision.

```sh
python3 tools/rust-qa/prototype/shipping-handover/powercut-linux/run.py \
    artifacts/rust/prototype/<revision>/linux-x64/immich-folder-watch-linux-x64.tar.gz \
    <full-git-revision>
```

The runner uses the repository's [signed Noble base and Flatpak test packages](../../../portal-noble/installed/README.md), the retained `b559a55/installed-profile-gnome-guard-tests` fixture and the [shared local VM slot](../../../windows-local/README.md). It starts one 1536 MiB guest at a time. A private root overlay and two ext4 disks keep the per-user import registry and the chosen portable destination on independent filesystems. It records the actual device UUIDs and boot IDs. All application commands run as a regular user.

1. The first boot verifies the shipping rows, makes the donor and its existing media durable, then imports to a new destination. The host reads the worker's success receipt over virtio-serial and kills its owned QEMU process.
2. The second boot reads the claim and destination receipt from disk before opening the worker. It verifies idempotent import, refusal of a second destination and the unchanged first scan. It places one durable new photo in the watch folder. After a successful upload and acknowledged checkpoint, the host cuts power again.
3. The third boot receives the host's independently retained checkpoint selection. It compares all four restored SQLite tables and their row IDs with the live profile, checks both original files and the unchanged shipping donor, then verifies a new worker's account clock and zero repeat uploads.

Each abrupt stop uses a pidfd for the original QEMU child and `cache=none` on all writable disks. The recover boot powers off normally. Evidence beside the package includes each console and event stream, the host kill receipts, the external checkpoint selection, compiler and fixture hashes, and the final `result.json`. This trial exercises worker and filesystem recovery. The [installed-profile switch](../README.md) separately covers the graphical GNOME session.
