# Edit an uploaded photo through an open writer

The [review](../../../docs/rust/safe-fs-review-8eb2be54.md) identified a
gap between the last byte comparison and removal. A writer could modify
an already unlinked file and lose the changes on close. The
[observer](cleanup_open_writer.py) uses a private loopback peer and
synthetic JPEG bytes. Only the affected Linux package should pass
`--open-writer control`.

On Linux use the [isolated UID](native_watch_container.py) with the
locally pinned Python image, private tmpfs and loopback only. Set
`old` to the verified worker from `8eb2be54` and `worker` to its replacement.

```sh
set -eu
runner=tools/rust-qa/prototype/native_watch_container.py
python3 -B "$runner" "$old" --open-writer control
python3 -B "$runner" "$worker" --open-writer scan
python3 -B "$runner" "$worker" --open-writer live
python3 -B "$runner" "$worker" --cleanup-retry recover
```

In the control the writer can read its changed bytes, but closing it
loses the edit. The server sees a single original. In the corrected
trials the worker must record the first transfer and keep both the
mapping and original inode. The live trial spans two five-second retry
intervals with no additional upload or original read. After the edit
and close, restore the modification time and require the second set of
bytes and its own album membership before removal. A new process must
find no transfer work.

## Keep the photo after a blocked cleanup

Run the four `--keep-after-upload` cases with the replacement worker.
Each case uses a separate temporary profile, inbox and loopback peer.
The Linux runner passes the flag to the observer inside the same
isolated container as the live trial.

```sh
python3 -B tools/rust-qa/prototype/native_watch_container.py "$worker" --open-writer keep-after-upload
```

After the first transfer, leave a writer open through the failed deletion.
Write through that handle, close it and restore the old modification time.
Turn off **Delete after upload** through a fresh settings draft and compare
the next scan with a separate process restart.

| Case | Required observations |
| --- | --- |
| `unchanged` | Rewriting identical bytes leaves the original asset, mapping and clock unchanged. The peer receives only one upload in total. |
| `edited` | The equal-size edit uploads once. The new ID and clock persist, both remote originals remain in the album and the local inode retains the edit. |
| `refused` | An HTTP 503 on the edit's album assignment leaves the original mapping and clock intact. The retry receives the edited asset's duplicate ID and completes the assignment. |
| `baseline` | Move the original outside the inbox and put a different file of the same size and timestamp at its old name before switching to `uploadNew`. Both files survive, and neither of the next two starts uploads the unseen baseline. |

## Export the selected files after a blocked cleanup

Use the Linux runner for the separate `--export-after-cleanup` comparison.

```sh
python3 -B tools/rust-qa/prototype/native_watch_container.py "$worker" --open-writer export-after-cleanup
```

In the original Rust profile, disable deletion and exclude the edited
filename. Run [the .NET export](../../../docs/rust/prototype.md#recover-a-saved-state-after-transfers)
against the saved revision. Its final scan must skip the excluded photo.
Keep the original mapping and account clock and verify the edited local
bytes. Remove the exclusion in Rust and export again. Only the second
scan may upload the edit. Check the newer asset and clock, the untouched
first copy and a quiet restart. A separate control keeps identical bytes
selected throughout and must preserve the first transfer time.

Every `dotnetExport` receipt must report `scanScope` as
`activeAccountAndSelectedFiles` and `cleanupHistoryIncluded` as `false`.
Verify each configuration and database digest against the two exported
files and compare their mappings and clocks with the active profile.
This tests export selection and the SQLite copy. Running a returning
.NET application requires its own handover trial.

## Platform checks

On Windows the [NTFS trial](../windows-local/desktop-connection/ntfs-unlink.md)
stages the same live observer with the package and matching test workspace.
Its writer requests read and write with all three sharing flags.
The [sharing contract](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew)
must reject a conflicting writer even when that writer allows deletion.
Capture both original IDs and require the same clock, retention and retry
checks in the standard guest account.

Linux holds a [read lease](https://man7.org/linux/man-pages/man2/F_GETLEASE.2const.html)
on a separate description through the digest comparison and quarantine.
It selects [SIGURG](https://man7.org/linux/man-pages/man7/signal.7.html)
before acquisition and clears the [notification owner](https://man7.org/linux/man-pages/man2/F_GETOWN.2const.html).
A refused lease or a detected break must retain the file. The retry
probe releases its guard before contacting the peer. Neither a probe
nor a previous successful transfer authorizes deletion.

The tmpfs trial covers access through the same inode. Repeat on the
[Documents portal comparison](flatpak/README.md#a-writer-outside-the-documents-portal)
with the writer on the host path and the watcher on the chooser grant.
Record whether the provider refuses the operation or excludes the
writer. A successful lease on a proxy inode alone cannot establish
writer exclusion on the backing file.
