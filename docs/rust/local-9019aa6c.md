# Linux writer handoff at 9019aa6c

Exclude [9019aa6c](https://github.com/VoltKraft/immich-folder-watch/commit/9019aa6c20dea3a2a4b05d8e2a22b65e3e9d2ed0).
Two Linux library tests accepted a clock read with missing SQLite files.
No duplicate transfer was observed on the ordinary desktop at this revision.
The [earlier export](local-04b07ae3.md#return-to-net-and-early-exits)
repeated an upload on a different revision.

## Interrupted startup

The independent review followed the desktop from its saved revision and
profile checks through watcher shutdown and the export result. The ordinary
desktop launches a new worker. It requires a successful exit and one receipt.
The [in-process restart](../../rust/apps/immich-folder-watch/src/storage_session.rs)
is used in an example and tests. Its callback runs after the old
connection closes and before the new worker starts.

The first reproduction moved both original SQLite companions during that
callback and created a settings reservation. The reservation caused startup
to fail before the identity check. After removing only the reservation,
the next reader returned `Ok(None)` instead of refusing the read. The
saved clock was still in the WAL. The second reproduction dropped an
initialized private writer after moving the pair, without starting its
thread. Here too, the reader accepted the main file alone.

## Regression tests

The initialized writer now retains the original lease before thread
startup. The restart holds the old session's guard across the callback
and the next initialization. A first change retained two metadata handles
per file during restart. The existing handle-count assertion caught this.
Sharing the original observations restored one handle per file.

The [startup tests](../../rust/crates/ifw-persistence/tests/stopped_wal.rs)
cover both an abandoned writer and an explicit start failure. The
[restart tests](../../rust/apps/immich-folder-watch/src/storage_session/published_restart_tests.rs)
remove the reservation before checking the blocked read and the marker.
Returning both originals restores the saved clock. The YAML stays published
and no third backup appears. All 24 journal, eight restart and 42 recovery
tests passed. These are included in the 620 workspace tests outside safe-fs.

The debug worker passed the ten export and error cases, 19 shutdown
cases and export queue trial. Formatting, Clippy and 41 workflow guard tests passed. The pinned
hyper-util dependency warned about its unused timer parameter.
Repeat the package tests with the corrected sources.

| Private comparison | SHA-256 |
| --- | --- |
| Abandoned startup | `81a96e2cd2c195e4fdeb7486bcdfa8862d253cac1e714113762eb66228ad75b3` |
| Interrupted restart | `88fd171fa2e85b088652fd3175932c56faedb35369dcb77ab494b3cbe943994e` |
| Extra handle | `00a80f7baf0d3bb21cd13ec1cdda15fa4b9952b2c82257ccb2831f69ceb3234d` |
| Rust patch | `3eccd9a21e52f8b946d3968a5823f9f7b31207dc592fd9655b6c7bbe199e67c5` |
| Debug worker | `d4d6754601128ecb70610da9d6ce632e2d9bab45a127c32f617b9087ba2460b3` |
| Export | `cb1362fed165484e9dfa008679612f836da1ad84121feaf5664e4da6badf8c01` |
| Shutdown | `847e8afe5fcce85e28d40bf2557566b305d9cba967caaaae72bdbe71f21c04e3` |
| Export queue | `35913009541d88c09e3fa3ecd81026318480180df2ff17ca23efabe76d7d428f` |
| Evidence checksums | `b4f7cf2d9130bd4e5f44f5925905936de536a08d224f8af67a28af5f678c07e3` |

## Source and portable checks

The anonymous source import matched all 3,756 tracked files. The
combined review covered 486 original inputs and 14 modified archives.
All 29 portable checks passed, including the 320,000-row history
comparison. The [CI run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51722798661)
passed. Four private VM jobs skipped in the public repository.

The Windows x64 portable archive matched its second assembly. Both
programs matched the compiler files and the ZIP passed all 11 member
checks with 1,649 entries in its notice archive. This is a private
cross-build with reconstructed starter data. It establishes neither
a Windows installation nor the separate offline reconstruction.

| Private record | SHA-256 |
| --- | --- |
| Project pack | `7d3dc25cb0bdb2744b241765a04c4205e8172ee1564fd799d3e47d71ef42e6ac` |
| Build inputs | `2778654d9c4529255d35aeea712ef2d22ecfcbaab3453bd6071ccd1c450c0183` |
| Portable checks | `626afde8222ca37cc2cfe1a1eff47fd6889116a0ffab4f4de902746411ab27dc` |
| Windows x64 ZIP | `6138bfb24278e8c594fe0f6f11bb5e35db80bde3316cf6eedbfac9e27bf40d60` |
| Windows portable check | `287e196f97149dde510d124789b2cb435210245b322c6567e0aae01755aac96b` |
