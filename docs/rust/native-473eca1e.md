# Native and source checks at 473eca1e

These December 13 checks used the [private packages](candidate-artifacts.md#interrupted-backup-publication-at-473eca1e)
at `473eca1e0359b33561aef7531243c9dc78895991`. The paths below are
relative to `artifacts/rust/prototype/473eca1e0359b33561aef7531243c9dc78895991/local-1213/checks/`.
All profiles and media were synthetic. Repeat the checks on any
replacement build, including the large-import correction.

## Windows handover

The [two-session trial](../../tools/rust-qa/windows-local/desktop-connection/README.md#wpf-and-rust-in-two-sessions-of-the-same-windows-account)
passed with the 3.0.4 MSI and the portable Rust pair in a fresh encrypted
Windows Server 2025 x64 guest with 3,072 MiB RAM. Both sessions used
the same standard account. After MSI removal, the retained WPF copy
held the donor open in the console. Rust refused the import in the other
session. After WPF quit, the guided import succeeded. While the Rust
watcher held both locks, WPF could not load the configuration.

There were four distinct asset IDs, one upload each from the initial
WPF session, guided Rust import, RDP watcher and returning WPF session.
The refusal, checkpoint and both restarts produced zero uploads. WPF
displayed the restored account time. The standalone verifier with
`--guest-ram-mib 3072 --require-wpf-rdp` reproduced the recorded report
byte for byte. It confirmed the original COM1 report, MSI receipts,
shutdown and removal of the scratch directory, disk and key. There were
no observer retries. The [separate NTFS trial](../status.md#ntfs-restart-and-transfers-at-473eca1e)
covered unlink, restart and transfers in a second guest. Neither run
tested power loss or a Rust MSI upgrade.

## GNOME sessions

All 13 results matched the extracted Linux x64 editor and worker hashes
on GNOME Shell 51.2. Run `sha256sum --strict -c gnome-session-13.sha256`
from the evidence directory to check the retained reports. To repeat,
use [gnome_desktop.py](../../tools/rust-qa/prototype/gnome_desktop.py)
with `--exe "$bin/immich-folder-watch" --output "$new_directory"` in
each private Wayland trial. Use a fresh directory per invocation and
one value per run for the two multi-value rows below.

| Options | Observed result |
| --- | --- |
| `--check-autostart --check-chooser` | Native folder selection and both XDG startup changes passed. The previous watch resumed after the second refusal. German settings and the folder survived restart. |
| `--check-permission-draft` with `explained`, `offline-folder`, `cleanup-read`, `cleanup-download`, `tray-restart`, `draft` | An optional denial allowed upload. Required denials preserved the watcher and YAML. With either read or download denied, cleanup stayed off on restart. The disconnected folder received two permission probes and its photo uploaded once after reconnection. A changed URL required an explicit key. |
| `--check-logs` with `native-target`, `connection-history`, `connection-details`, `realtime-history`, `live` | The native journal recorded one transfer. The editor reopened connection and realtime history. The live viewer showed the transfer, opened the file manager and quit normally. |
| `--check-album-failure` | One durable failure appeared in English and German without repeated notifications. With no native inbox registration, periodic scanning delivered the corrected photo in the same watcher. |

## Linux checkpoint readback

Use the [shipping reader](../../tools/rust-qa/storage/repair-codec/README.md)
with .NET 10.0.12. Run [checkpoint.py](../../tools/rust-qa/prototype/checkpoint.py)
and [mixed_mode_checkpoint.py](../../tools/rust-qa/prototype/mixed_mode_checkpoint.py)
with `"$worker" --dotnet "$dotnet" --reader "$reader" --output "$new_directory"`
in separate directories. The two ordinary generations passed. Restore
refused a duplicate, a different generation and an active watcher. The
mixed-mode export retained three current mappings and one 120-second
tombstone. The reader and Core hashes matched across all six readbacks,
including the three deletion generations.

The [recovery](../../tools/rust-qa/prototype/checkpoint_recovery.py) and
[bind mount](../../tools/rust-qa/prototype/checkpoint_mount.py) trials take
only the worker path. Recovery preserved the inputs in eight cases,
including missing live files and malformed YAML. Export through the
watched mount failed, then succeeded after unmount.

The host had exhausted its inotify quota. The direct deletion run
retained the remote original without a native unlink observation. The
first [separate UID trial](../../tools/rust-qa/prototype/README.md#read-both-sides-of-a-recoverable-deletion)
lacked ICU. With the host's ICU 78.3 libraries copied into the trial,
the rename retained the original. The last unlink sent one
`DELETE /api/assets` with `force=false` for the mapped asset alone.
The .NET reader verified the states before deletion, after deletion and
after date repair. Row IDs 1 and 2 and the account clock survived the
repair without another media request.

## Source attributions

The [file review](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
matched all 271 original crate archives for the open records across
the four targets. It verified 2,648 ranges in 1,982 files against
1,188 distinct excerpts, plus 613 crate notice paths and 19 repository
paths. Of the cited files, 309 in 22 packages contained SPDX identifier
strings. The 101 protocol records include 18 LGPL-2.1-or-later assignments
across Plasma and misc. The report without `fileReview` matched the
[previous inventory](../status.md#offline-inputs-at-473eca1e). All 271
aggregate conclusions remain `NOASSERTION`.

## Local report digests

| File | SHA-256 |
| --- | --- |
| `win-wpf-rdp-02/native-com1-result.json` | `e2c96007ab266133a6a20c71d82b586b5d72e6907e45d1c03850a8f4fb6627be` |
| `win-wpf-rdp-02/verified-repeat.json` | `3f2979099941deff079e96b5058f2cda64b7a529b242babbcbba0a3a51f785fe` |
| `gnome-session-13.sha256` | `5903557d7bc65c3b685230a0ff23c1e027a69e6ecb6ebec26ebbd454a27c93ce` |
| `checkpoint-01/checkpoint-result.json` | `03ff28984af98e0b027f462ac3a9b4cf60e938bbd266cd302da5618d9da2577e` |
| `mixed_mode_checkpoint-01/result.json` | `bff2333b1e1804803c0679f0367efc07366006dc98a13e5006f5dda69e74d3bf` |
| `checkpoint_recovery-01.json` | `bc6b8114fb93069fd51b58375d172b5c8dd3ca1d67b9163c2f94d703cc206fa6` |
| `checkpoint_mount-01.json` | `727d665fd1b278e9d9c3d37d902503d8fdeb947d75ff93987d476dc5f9057f0c` |
| `ckpt-uid-02/inputs.json` | `9c9fb1d9c1cfd00e7778344f664fa13e3fc692a6da5c57071f434c331ac4dc12` |
| `ckpt-uid-02/result.json` | `ee44c14b9bb2d7aee68c94706652ae87dc03cd96bb0985bcb361c792e6c56568` |
| `notice-files-01.json` | `42ee9167286a543bb6afb76cbd41b35732cf01ccf0792c3469e4e1aa8f10ac5e` |
