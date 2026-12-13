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
[stock Documents portal](flatpak/README.md#use-an-external-test-folder)
with the writer on the host path and the watcher on the chooser grant.
Record whether the provider refuses the operation or excludes the
writer. A successful lease on a proxy inode alone cannot establish
writer exclusion on the backing file.
