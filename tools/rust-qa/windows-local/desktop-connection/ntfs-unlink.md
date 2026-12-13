# Check final unlink and cancelled deletion on local NTFS

Use the [fresh Windows desktop recipe](README.md) and follow the
[local storage checks](../README.md) before starting a guest. Keep the
original Windows x64 double-build ZIP and JSON receipt. Download the
`rust-workspace-windows-x64-<full revision>` artifact from the Windows
compiler job on that same commit and record its Actions SHA-256. Keep
the original artifact ZIP intact. Use a new evidence directory.

From the repository root, run the following command on a host with
enough healthy local storage for the encrypted disposable disk.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$windows_package" "$windows_receipt" "$new_evidence" \
  --storage encrypted-local --trial ntfs-unlink \
  --unlink-workspace "$workspace_zip" "$actions_sha256"
```

The supervisor compares the workspace archive, compiler stream, target,
revision, lockfile and two library test executables with their receipts.
The standard account uses a temporary directory on fixed NTFS. The
observer refuses an SMB fixture because it would skip the local test.
Each selected Rust test must report one pass and zero ignored tests.
The first follows the original object through a rename and two unlinks.
The second checks a replacement between publication and observation.

The [native name observer](../../prototype/windows_delete_name.py) records
the link counts, volume, names and query results for each operation.
In `names.delete-both-links.before.alignment54` compare both 12-byte
queries on the same handle. Keep the aligned status block and compare
offset zero with offset four, the returned sizes and raw NTSTATUS values.
Older trials predate this optional comparison. The
[packaged worker](../../prototype/large_folder_deletion.py) runs seven
independent trials with synthetic originals and a guest loopback peer.
Compare an outside hard link, immediate and delayed removal after a move,
an independent replacement, an offline edit, and cancellation of a pending
deletion on the first and 257th photos. Check that the worker holds the
new download immediately. Only confirmed final removal should cause one
recoverable trash request. Check the same mappings again after restart.

Keep `inputs.json`, `native-ntfs-unlink.json`, `result.json` and
`installation.json` together. The raw report includes each Rust exit code
and log even if the remaining trials pass. If a query fails, record the
native error, panic location and operation from the tested revision of
[unlink_windows.rs](../../../../rust/crates/safe-fs/src/unlink_windows.rs).
For example, on `a531bdfd` lines 177, 179, 183 and 185 check the object
before the rename, after the rename, after removing the first name and
after removing the final name. Compare the corresponding native samples
before attributing an error to a particular Windows call. The supervisor
retains a failed report, requests normal shutdown and fails the run.
Check the recorded guest shutdown, scratch cleanup and
`ntfsComparisonAccepted` before recording a pass.

To exercise just the host checks with synthetic receipts and no VM, use

```sh
python3 -B -m unittest discover -s tools/rust-qa/windows-local/desktop-connection -p test_ntfs_unlink.py
```
