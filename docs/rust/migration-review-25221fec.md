# Migration and writer ownership at 25221fec

This independent review covers the ordinary portable handover at
`25221fec504d627563d0a3a29d1b8dc0cbdf080f`. I inspected the implementation
and local evidence without starting either application. I found no path
to two active writers on the same registered copy under the
[documented switch procedure](prototype.md#switch-from-the-installed-net-application).
The original application must be stopped in every session and remain
uninstalled. **RI-AC03, RI-AC05 and RI-AC10 remain open.** See the
[acceptance criteria](../project.md#rust-acceptance-criteria).

## Windows x64 across sessions

The [desktop event](../../rust/desktop/src/platform_windows/instance.rs)
uses the local session namespace. Two sessions can each elect an editor.
Writer exclusion depends on the files opened by the workers.

- The [worker](../../rust/apps/immich-folder-watch/src/worker/main.rs)
  takes the imported transfer lock and the active profile writer before
  starting storage. The [writer](../../rust/crates/ifw-persistence/src/config_file.rs)
  checks the selected directory and existing lock identity. The
  [storage owner](../../rust/crates/ifw-persistence/src/initialization.rs)
  drops the storage worker before the writer lease. On the ordinary error
  path [worker drop](../../rust/crates/ifw-persistence/src/worker.rs)
  closes submission and joins the storage thread.
- [Windows admission](../../rust/apps/immich-folder-watch/src/worker/legacy_import/windows.rs)
  checks MSI registration, holds the original single-link YAML and checks
  [running WPF images](../../rust/apps/immich-folder-watch/src/windows_inventory.rs)
  across sessions after acquisition. The image check matches the executable
  name machine-wide. It can refuse an unrelated user's running WPF copy.
  The [NTFS handle](../../rust/crates/safe-fs/src/windows.rs) requests write
  data access without truncation and shares read and write, excluding delete.
  This conflicts with the shipping [loader's](../../src/ImmichFolderWatch.Core/Configuration/AppConfigLoader.cs)
  `File.ReadAllText` share mode. It cannot revoke settings already in memory.

The [older console and RDP trials](rw02-cross-session.md#installed-304-worker-in-another-session)
showed a WPF upload while a Rust probe held its endpoint and writer guard.
The separate zero-share experiment used a different configuration handle.
The [08551812 handover](../status.md#wpf-handover-with-an-interrupted-sqlite-commit-at-08551812)
observed sharing violation 32 during monitoring and access after Quit.
These results do not settle the current two-session case.

## Recovery and a size boundary

The [importer](../../rust/apps/immich-folder-watch/src/worker/legacy_import.rs)
checks the donor generation, staged identity and database family. A second
first-import receipt can veto admission but cannot select a writer. The
[successor protocol](../../rust/apps/immich-folder-watch/src/worker/legacy_import/successor.rs)
holds the previous writer lock, records the pending slot and retirement
before publishing a successor link. Disconnected receipts exclude paths
without granting recovery authority.

**Open recovery edge.** `read_record` rejects more than 65,536 bytes.
`import_checked` writes the staged receipt before `Previous::commit` and
`PendingIndex::reserve` enforce their serialized limits. Long retained
paths can exceed the byte limit before the 256-generation bound. This can
leave an unpublished copy without a pending slot. A first import also
writes its claim before rereading the stage. I did not establish that the
Windows path APIs admit a first destination large enough to hit this case.
Check the serialized sizes before publication and test the boundary with
long synthetic histories. Verify that a refusal leaves the former selection
and donor intact and a retry needs no manual removal of a new stage.

## Local Linux x64 evidence

Under `artifacts/rust/prototype/<full revision>/local-1213/checks/` the five
`import-cases/*-claim.json` reports, `reserved-upgrade/upgrade.json`,
`successor-wal.json` and `reentry-worker-01/inputs.json` identify the
extracted worker with SHA-256
`cf786657590f7a57fd92153aed735379e4eccc9c005ca4ae857673b1dc18d50e`.

- The default and manual first-import trials each withheld registration
  records during an upload. After restoration each recorded one acknowledgement
  and no duplicate on restart. The successor reopened beside
  4,097 unrelated files in both data homes. The [WAL comparison](../../tools/rust-qa/prototype/shipping-handover/successor_wal.py)
  retained all row IDs and values across four sync entries, two account
  clocks, one timestamp repair and two owned albums. The donor family and
  previous copy survived. The separate `successor-flush.json` reports three
  rejected flushes and four disconnected reservation refusals. It does
  not contain its own worker digest.
- [Signed re-entry](../../tools/rust-qa/prototype/shipping-handover/legacy_reentry.md)
  recorded 15, zero and 15 requests before, during and after the original
  YAML lock. Both applications used separate synthetic sources and peers.
  The locked launch preserved the YAML and database. A repeat import was
  refused during monitoring and returned the same receipt while stopped.
  The inotify quota was exhausted. The evidence covers state and observed
  behavior, without individual read events. A replacement inode would
  escape the Linux lock. Reinstallation and explicit saves during monitoring
  remain outside the procedure.

## Remaining checks

In the [local Windows guest](candidate-checks.md#windows-x64), use the same
standard user in console and RDP. Reverse the sessions holding a synthetic
upload. Verify that the second worker cannot transfer, save or retire the
active copy, then confirm normal drain and acquisition after Quit. Exercise
WPF-first refusal separately and check the retained settings handle from the
other session during Rust operation. Keep the standalone 0.2 MSI separate
from the pinned WPF successor recipe.

Complete the matching-package writable returns, interrupted publication,
power-loss and full-disk comparisons on both x64 platforms. Verify
mapping identities, tombstones, repairs, album ownership and clocks after
restart. A restored database cannot undo a remote operation. Final
integration review is separate.
