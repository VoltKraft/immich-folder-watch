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

## Upload accepted before its local mapping

Add `--lost-upload-response` to the same command to cut power after the remote side accepts a new photo and before its HTTP response reaches the worker. The import boot uses the same signed desktop donor. On the other two boots a loopback HTTP relay forwards the worker's request body and content type through a private virtio serial port to one host process. The guest still has no external network connection.

The host reads the complete multipart request, extracts the original and commits it and its acceptance receipt to separate files before killing QEMU. It withholds the first response. Before the recovered guest starts *any* Rust process, it compares all SQLite rows with the shipping baseline and records the old clock, both media identities and the absence of the new mapping. A retry sends the multipart upload again. The same host peer compares the original bytes and metadata, then returns HTTP 200 with the first asset ID and `status: duplicate`. This models Immich’s created and duplicate upload responses.

The pre-retry comparison opens only a temporary copy of the stopped
destination database and any WAL, SHM and rollback journal files. The
observer checks the original file identities, sizes, modification times
and SHA-256 values before and after copying and again after reading the
copy. The worker encounters the original index state on cold start.
Run both guest observers' synthetic checks on the host without an image.

```sh
python3 -IB tools/rust-qa/prototype/shipping-handover/test_powercut_stopped_family.py
```

The worker must map the existing asset, advance its clock and create a readable checkpoint. A further worker process must report two unchanged photos and make no new upload request. The final result records both POSTs, one new server asset, its bytes and all other request methods. A destructive request fails the trial.
