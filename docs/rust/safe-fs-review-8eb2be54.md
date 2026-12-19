# Filesystem review at 8eb2be54

**Open finding with potential local data loss.** I reviewed revision
`8eb2be544443f9dd3c2e6e286bc47cfd100f2144` by reading the native adapters,
selected worker and HTTP call sites, regression tests and recorded results.
I performed no build or native trial. This review is independent of the
media cleanup implementation. I previously contributed to import recovery
and its fixtures. Those changes still need review by another contributor.

[RW-03](../rust-rewrite-plan.md#staged-implementation-proposal) requires
independently reviewed adversarial filesystem tests. The
[security gates](../rust-rewrite-plan.md#security-and-data-loss-gates)
include native unsafe code. The [watch-root contract](../watch-root-security.md#acceptance-evidence)
also requires checking the actual worker and API callers. [RI-AC04](../project.md#rust-acceptance-criteria)
requires both review and adversarial native passes. This record covers
part of the [open gate](acceptance.md#work-package-gates).

## P1. A writer can change the verified upload before local deletion

With **Delete after upload** enabled, the [worker](../../rust/apps/immich-folder-watch/src/upload_worker.rs)
opens one file at line 2122. [HTTP upload](../../rust/crates/ifw-http/src/upload.rs)
uses that held reader, including for the legacy identifier retry. The worker
requires an exact asset ID, fetches the original, checks trash status and
compares the local digest again after committing the mapping (lines 1949–1969,
1998–2054 and 2244–2256). The final digest and deletion are separate operations.
The [identity check](../../rust/crates/safe-fs/src/lib.rs) at lines 254–259
compares file kind and identity. An in-place write preserves both.

- On [Linux](../../rust/crates/safe-fs/src/linux.rs), lines 746–777 move
  the name into private quarantine and verify link count and identity before
  unlink. A descriptor opened for writing before the move can still change
  that inode. Once the last descriptor closes, those bytes can be lost.
- On [Windows](../../rust/crates/safe-fs/src/windows.rs), lines 631–645
  share the upload reader with writers. Lines 1064–1085 open the deletion
  handle with `SHARE_READ_WRITE` and submit a delete disposition. A writer
  requesting write access and sharing read, write and delete is compatible
  with both opens. The upload reader's mutex only serializes its own users.

This is a source finding. For a deterministic native comparison, hold a
writer on a synthetic photo through the upload and delay disposal after
the final comparison. On Linux pause before the quarantine unlink. On NTFS
pause before setting the disposition. Write different bytes through the
held writer, flush, and resume. Check the original returned by the peer,
both digests, the local name and recovery area, and the mapping on restart.
Require preservation of the newer bytes. With no writer, repeat normal
verified deletion. Test a new file arriving at the original name separately.

For irreversible cleanup, exclude concurrent writes **before** the last
digest and through disposal, or retain the file when exclusion cannot be
established. A fresh digest before unlink alone leaves another interval.
Keep this separate from [recoverable album removal](../../rust/apps/immich-folder-watch/src/upload_worker/reconcile.rs)
at lines 2503–2557, which deliberately preserves the object for a writer
that still has it open.

## Checks and boundaries

- [Root and child admission](../../rust/crates/safe-fs/src/lib.rs) at
  lines 390–435 treats ancestors of the initial absolute root as part of
  the grant. Linux `openat` uses the held parent and `O_NOFOLLOW` (lines
  184–210). Windows `NtCreateFile` receives the parent handle, a checked
  counted name and `OPEN_REPARSE_POINT` (lines 388–450). The worker compares
  a reopened root with the pinned directory at lines 1682–1710. A missing
  child requires the specific native absence error (lib.rs lines 298–305).
- [Download publication](../../rust/crates/safe-fs/src/staging.rs) at
  lines 227–301 consumes the stage before rename submission. A lost
  acknowledgement cannot trigger cancellation of a published payload.
  The worker retains the staged identity across publication (reconcile.rs
  lines 1927–1976). [Timestamp repair](../../rust/apps/immich-folder-watch/src/upload_worker/repairs.rs)
  at lines 198–235 rechecks digest, link count, parent and root.
- Local unlink reconciliation checks live evidence, other sources,
  membership and final absence before requesting [recoverable trash](../../rust/crates/ifw-http/src/albums.rs)
  (reconcile.rs lines 2158–2324). The request uses `force: false`.
  This inspection did not establish crash recovery at every boundary.
- The [handle suite](../../rust/crates/safe-fs/tests/handles.rs) exercises
  private import publication, leaf substitution, timestamp sentinels,
  ordinary root replacement, junctions or symlinks, competing stages,
  cancellation and aliases. The deletion test at lines 1578–1600 covers
  replacement and a second link. The [earlier cleanup trial](../status.md#retrying-local-cleanup-after-an-acknowledged-upload)
  used a Windows reader denying delete sharing. Neither establishes the
  compatible-writer case above.

## Evidence still needed

The [separate-UID Linux run](../status.md#portable-linux-startup-protection)
reported 46 unit and 27 handle tests. The [NTFS and Linux comparison](../status.md#windows-ntfs-and-linux-transfer-comparison-at-63f54660)
covered cancellation, a surviving link, replacement and overlap. The
[protected Windows transfer trial](../status.md#ntfs-alignment-and-protected-transfers-on-windows-x64)
also checked unsafe profile admission. These are earlier controls.

Repeat the adversarial operations on both replacement x64 workers. Record
outside sentinel existence, bytes and timestamps before and after each
root, intermediate and leaf substitution, including retries, cancelled
downloads and album renames. Record an actual Windows sharing refusal
when the directory cannot move. Keep SMB and portal results separate from
local NTFS and Linux results. Complete the remaining native and integrated
review, including watcher overflow and unlink fallback, private ACL and
migration callers, and publication failures. RW-03 and RI-AC04 remain open.
