# Private package checks at bd979833

[bd979833](https://github.com/VoltKraft/immich-folder-watch/commit/bd9798332cc12308db7448045c2e31b10edc296b)
retains the original SQLite file identities across shutdown and settings
changes. Its Rust tree is `55be197d282f514a5dd64dad70188e3ed952d752`.
The [previous packages](local-f685f996.md#replacement-during-shutdown-or-settings-restart)
are controls only. Exclude this revision after the [ordinary Linux stop](#ordinary-linux-shutdown).
Keep these builds private. Both ARM64 targets are
experimental.

## SQLite shutdown

The four Linux regression tests failed against the earlier Rust sources.
Both names lost their replacements at checkpoint. The settings handoff
accepted a different shared index. Removing both files on restart
produced two empty clock callbacks. The corrected sources passed
[the storage and restart tests](local-f685f996.md#replacement-during-shutdown-or-settings-restart).

A separate process comparison used the synthetic HTTP peer from
[worker_flow.py](../../tools/rust-qa/prototype/worker_flow.py).
Start with a saved uploadAll source, close its database in WAL mode
and put one synthetic photo in the folder. Run `watch --checkpoint`.
After the upload report move one open sidecar to a private holding
directory. Put a new file under the old name, then send `stop`.
Repeat with both names, using identical bytes and unrelated data.

The earlier packaged worker returned zero and a checkpoint in all four
cases. Each replacement was gone. The new debug worker exited with
status 1, preserved the replacement, issued no checkpoint and added
no backup generation. Restoring the original pair recovered the
reported clock. A scan checkpoint found one unchanged photo, no
additional upload and a clean close. The first observer expected an
internal error string. The repeat checked the public
[close error](../../rust/crates/ifw-persistence/src/recovery.rs).

| Private result | SHA-256 |
| --- | --- |
| Observer | `b98e80a208595e72c94db5555316ab3e14f88ae05bf0a679de19de68977a0468` |
| Earlier packaged worker comparison | `5aff25edbfc968c41417eb558629d3b077e9a512286f3e1df39fa1be3049a09d` |
| Debug worker | `6336469a70079e0684e4de08ba58d659473102330945d0b32496f11e6b99744d` |
| Debug worker comparison | `0e3617e9a57a9ec6e919cfe0f8736276552e256fb0deae8ee49ca41e0e5edad5` |

## Local tests

Formatting, Clippy and the [offline compile check](codex-cloud.md)
passed. The sandbox denied loopback sockets. On the host the filesystem
tests exhausted the account's inotify quota. The separate runs passed
612 workspace tests and all 78 filesystem tests under a separate
offline UID. The total of 837 Rust tests includes 134 desktop, nine
Job Notebook and four additional native HTTP tests. One desktop test
and one Notebook test ran in separate namespaces. The private D-Bus
reported a failed inotify registration during the successful portal test.

All 36 Python tests, six loopback trials and the 320,000-row reference
calculation passed. The separate 29-test worker preflight overlaps
this group. An initial observer used the wrong shape for three album
cases. Reviewing the original reports with the corrected reader gave
SHA-256 `be5e0cb890cc1b02d29bcbabc8cd67cf965be1cd20d83fa740f1533c6e46cbba`.
All 41 upload guard tests passed.

## Automated checks

[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51694045590)
passed. Both [CodeQL reports](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51694045452)
matched the source and YAML trees, all 253 file digests, the extraction
inventory, 40 queries and 20 security rules per target. Windows reported
zero findings. The [Linux job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51694045452/job/159799263120)
failed on `rust/weak-sensitive-data-hashing` at lines 28 and 29 of
[digest_proxy.rs](../../rust/crates/ifw-http/src/digest_proxy.rs#L28-L29).
The [existing decision](acceptance.md#linux-digest-proxy-findings)
still applies. The two SARIF digests are
`f2616d3903293334c7d2f6c5e3f35a81554deaf4366512fcbafed2cb6151b0d8`
on Linux and `45f0dbabcd941e7711e524ecec6558f65f1f1e47a05428fcdcbb2bef97185743`
on Windows.

## Build inputs

The regular checkout and anonymous one-commit import matched tree
`321ad5b866aaa6e342b9a87fb4cdca916ddac355`.
The local source comparison verified all 486 cached inputs and
14 projected archives. The one additional tracked file compared
with the prior product is its package record. The comparison uses
3,749 tracked paths. The early pack SHA-256 is
`ae515735f4ab6b03f675316776c5a49323c7892b5de1cb5c3ed036af574c7236`.
The regular TAR retained SHA-256
`bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a`.
The public workflow guards skipped the private x64 uploads. Keep the
[separate operator and transfer checks](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence)
open.

## NTFS startup and close

The existing Rust and LLVM-MinGW route compiled both x64 test programs
on Linux. The three new Linux-only cases leave the Windows test names
unchanged. A fresh [offline Server Core guest](../../tools/rust-qa/windows-local/core-worker/README.md)
used two virtual CPUs and 2,048 MiB RAM. Its restricted LocalService
task ran all 35 handle tests and 16 stopped WAL tests on NTFS.
The host matched both complete lists with zero failures and no skips,
then repeated the readback. The guest acknowledged shutdown. The host
verified the disk, free guest slot and removal of the temporary tree.

| Private result | SHA-256 |
| --- | --- |
| Test build | `0e5ed444d6b39f75b3ea5a647f107dff9ba1bae9a79ec625a90d70380e3d3160` |
| Verified harnesses | `00793c9756581f17a1320880025488d04782dab812ef639f57f4575b39e3a6c3` |
| Cleanup | `0e5df292e93d78254e6bad3239554d8a815c0a791bf5e6ad198e8f5857ef9538` |

## Windows archives and installer inputs

The local LLVM-MinGW links and both repeated ZIPs matched their original
programs, compiler records and notices. The x64 editor has SHA-256
`32de11e31399bee380313888d332fc99bf294df2adf03da85512b3dba809d753`.
Its worker has SHA-256
`cc8477c6625e1335e9f412814a11af35d1418d7f39b4c872ad0ff9416c4e2a9a`.
The private reader checked both installer recipes at version
`0.2.2805` from 2,805 first-parent commits. The preflight covered 48
repository tests, four receipt mutations and historical database and
cabinet controls. A second read confirmed the preserved result. These
are inputs for [local binding](wix-candidate-rebuild.md). Neither MSI
has been built. The [operator checks](microsoft-operator-e2845a6c.md#local-compiler-media-and-build-tools-2026)
remain open.

| Private result | SHA-256 |
| --- | --- |
| Windows x64 ZIP | `7b6ea2c81b4ca5267daa3d8fb44ec28a085555e9857491d8caf1af2dd3838eb6` |
| Experimental Windows ARM64 ZIP | `bf74c28a7846d82365de9de95fae94b79d5a9492e6969fb2657228d2d3ad53a8` |
| Ten installer inputs | `c8b5b6ef5772e2afcc6e0970fb261b1cd672e53982988ce23478d8b5c91d6c62` |
| Full project bundle | `0782c3df834acff6524d57dc50ebf29dcd4cb3241f7ca1231da503dbe45b198e` |
| Linux installer preflight | `fe1dc46040a84645d4ea8b366ba7806db91e14d905d4cf2008fa3bf053b2d6c3` |

## Linux x64 package

The Flatpak commit is
`32892e47cf2c7fe0f981a6cc9479eeef0c711b10516b8642fffa9bd9edf99d27`.
All 20 entries in the initial comparison matched. The release worker
repeated the four [shutdown cases](#sqlite-shutdown) with the same
outcomes as the debug worker. The schema comparison covered 63 calls,
42 expected refusals, 139 database snapshots and ten SHM controls.
Checkpoint trials covered independent .NET readers, scan and watch,
mixed modes, two mount refusals and eight recovery cases.

| Private result | SHA-256 |
| --- | --- |
| Portable TAR | `d9fbbac72f17aaf128b846c8a2eb1f5bf8d2f12a45aba2769f7feb04b25e0a36` |
| Flatpak | `fc664f3731eff78b27a988b01887bfd2ab11b4715997602ebe8eee524eeb397c` |
| Initial comparison | `b814015c908472d57d00aaa1a1a80edf35351715bbdb334e1aac400231b6cad6` |
| Packaged worker comparison | `339fcd51b694af36f0fb5ef706281c706178696ec69370cc60f072e9a06806af` |
| Schema manifest | `5e23fc7a132aaef674683d207ac9793e4e417bfde0a4200988893e1f12a60c5f` |
| Checkpoint manifest | `ff5a659dc1b513d6ad45c9f5db117cf0509e3edd85569aee392870b52fc1a353` |

### Offline filesystem checks

Two [power loss trials](local-f685f996.md#linux-power-loss) on the
packaged worker used six separate starts of a disconnected Ubuntu
guest. Each trial cut power after the import. The first then cut power
after the transfer acknowledgement. In the second the host accepted
the body and withheld the response. The restored worker found one
previous row before retry and the peer received two bodies for the
same new asset. Both trials ended with two unchanged items and zero
further uploads. The host replayed all six boot records.

The [separate ext4 trial](../../tools/rust-qa/prototype/offline_membership_guest.py)
downloaded two copies and mounted the same filesystem under two
different mount IDs. Cold scan and restart recorded no failure or remote
mutation. The guest detached the loop device and removed the test image.

| Private result | SHA-256 |
| --- | --- |
| Transfer acknowledged | `b7c7bfb2e6a3a4999b09d8e2f7fa2d56b5e3b04cfb15dd42982b67439e24e17d` |
| Response withheld | `19c58f371020b69796c4ee705e334f9ad34f42639b15435fabaa1935b3e7a5a3` |
| Power loss replay | `dcdb9d668ecffdf5b67d33a482c8e38e174ef8b0ec9a7bc88e177b710063c432` |
| Remount receipt | `e7b02e33cda6f26995b2586488140f4ea0bf47a661524bdd35b859baf1e59290` |
| Remount result | `3b3680e46ab00cc00089f46cd084bc1482c84fa87efe92f4b752c8989ab1513f` |

### Offline rebuilds

The second Linux x64 build reproduced the twelve compared files
and fifteen review records. Both relinks matched. A separate import
comparison verified all four selected inputs. The launch tests use
the first Linux package.

The disconnected Windows x64 portable reconstruction used the early
project, regular archive, host and target tools in separate Linux
namespaces. Four application files, two links, eleven package members,
1,649 notice entries and five summary hashes matched. The starter
metadata was reconstructed. No Windows program ran in the reconstruction.
The installer and native starter checks are separate.

| Private result | SHA-256 |
| --- | --- |
| Linux comparison | `026b346e2c988b9ffb271b6a7609528226cf95b817b43e5c2e1be518725314e9` |
| Relink | `8a74090ec85a393061bd9f780c6506383018aafeb2f7b5872574aef696a6364e` |
| Separate imports | `89d988e7202bc67135760b5fcb521210e3eeda85af872b9af05c303fd4303338` |
| Windows portable comparison | `ed98b7968b78adabfa1ec354fb1fa01dd17ded5dafc6ed9e95d8ebcfe0ee96d3` |
| Windows replay manifest | `9fd8efa0c20f02a10c7b2caad6d0dc97f458562b2ccd1ce08602a926c5b7415c` |

## Experimental Linux ARM64 package

The private build used QEMU user mode 11.1.4. The earlier builder's
Ubuntu importer printed three GLib and OSTree diagnostics. Separate
strict imports on Fedora and emulated Debian matched the files, notices
and OSTree commit. Both import checks and the readback produced empty
error logs. This checks packaging only.

| Private result | SHA-256 |
| --- | --- |
| Portable TAR | `81d870f445ccdb38d83a0c85a800627fa48a29eff76deec274a36308874456da` |
| Flatpak | `de1b83882e3d7bf4e1dde78ca08f3c1aff6c745a1fa5ef20719c72d358bb0e64` |
| Flatpak commit | `dd63f7cedf7e69239c7635ccf4f4611600eb59ebb269a83e64cc83d19085bac6` |
| Manifest | `e1a54a025a303fc47fc7d42c327db28be78f2c5e21b9a72f846c361815346413` |
| Strict comparison | `e08eb6819ca0b9b4518fdf0e1604c90bf59efe8f54f932666f47a9b7bd75cca9` |

## Ordinary Linux shutdown

Exclude this revision. The explicit checkpoint refused replacement,
but a normal watch reported success after either companion was
replaced with identical or unrelated bytes. The replacement survived
in all four cases. Moving the WAL aside without replacing it also
returned success. An editor waiting to apply settings or start another
watch could proceed without the committed WAL.

The [controller](../../rust/desktop/src/controller.rs) reports a nonzero
exit as a failure. The [desktop](../../rust/desktop/src/app.rs) takes the
queued action on watch completion and starts it only on success.
This is a source review. Repeat the failure on the packaged desktop.

Independent review also found that the settings restart retained
numeric identities after closing SQLite. Those identities can be
reused once the last handle closes. The old callback tests moved the
originals aside, keeping the objects alive. No reuse was observed.
The new tests detected missing metadata handles in both the rollback
and WAL callbacks on the earlier sources.

The correction retains metadata handles across close, checks the
names before handing over the profile and leaves the committed WAL
available on ordinary Linux shutdown. Windows keeps its terminal
checkpoint. A Linux control using the former implicit drop failed the
new ordinary close test. All 20 stopped WAL and seven published restart
tests passed after the change. The Windows callback test still needs
native execution.

The first observer expected an upload in the first report. The
[corrected observer](../../tools/rust-qa/prototype/worker_wal_close.py)
waited for the upload. The development worker refused all twelve
changed or absent companions. Restoring each original recovered the
reported clock and yielded a clean checkpoint with no repeat upload.

| Private result | SHA-256 |
| --- | --- |
| Four ordinary stops at bd979833 | `6b5b678531e97bc02940f1b11f0ea98488fd30528b3ecaf0bce8c6475c834170` |
| Corrected debug worker | `daa52e1ebfb27d2587ef8aaf0387aa1bd1507bd7adc6b31a68bc6b9c45c34fdd` |
| Twelve cases | `928dd72cb45a1caaf1953bc58092e1768e0100770f1574d18147c8f26888b2ad` |

## Remaining controls after exclusion

All 80 worker cases and the first 67 GNOME comparisons finished on
the excluded package. The GNOME queue stopped before the next group.
The disconnected NTFS test cut power after the host had accepted
the upload and before it returned the first response. Two complete
bodies produced one asset and one duplicate response. The recovered
desktop closed normally with no later upload. Host verification
confirmed that the encrypted disk, key and scratch directory were
removed. None of these observations qualifies `45924d7e`.

| Control | SHA-256 |
| --- | --- |
| Worker aggregate | `01b35dd08fbf615c2704b179b3a11840a17d4ad336d7507afc46f8c2e5418afb` |
| GNOME comparison | `598757467af717f6f5dd3fac8b3c70b480de0c8b5e9f50757deed778b870bead` |
| NTFS replay | `962e742f443428c25619280412302df56377071055b42c9355d1c94df63434ab` |
| Guest installation and cleanup | `be14909ee1e914349a0ab88d50c032069d3e3bb83cdf7a6bb6e8bb491d0da9eb` |

## Desktop assessment

On both [Ubuntu x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51694035641/job/159799313218)
and [Ubuntu ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51694035641/job/159799313226)
the installed handover stopped before execution. The test still expected
the worker source list from `56a25007`. On ARM64 the earlier private
GNOME session also timed out before Mozc composition. The next GNOME
session started. [ac00fb9b](https://github.com/VoltKraft/immich-folder-watch/commit/ac00fb9b19ed3ffd6af1a3e3ad2b4009226898cd)
checks the compositor while waiting for up to 20 seconds. Simulations
covered a terminated process, timeout and a later start. The workflow
prints the checked worker digest with the input manifest and receipt.

Three isolated Fedora 45 x64 builds verified each of the 24 source
entries against the appropriate working files. The first reproduced
the historical manifest with a different executable on this host.
Keep the original measurements for the historical runs. The current
worker and the intermediate Linux-only change produced identical bytes.
These are test executables. They are separate from the packaged worker.

| Revision | Manifest | Fedora SHA-256 on December 25 |
| --- | --- | --- |
| `56a25007` | `2032d7103c376fcdf13a45ee52cbf8b1dc569336a96a141f189f2215fb0cbf17` | `fb18ff5014490dbf0d6b732c53a8dbffcc480600654083e3a10083da057943d4` |
| `fe02c947` | `3f69fe40f359b9b842ebc2908e831abace3cb46529b2aa2c417519bb89f11029` | `9e8d3ebdccfaa4ed47881a094ff45c4816955351f0ae3c874ae93eb98a39da74` |
| `bd979833` | `064812983d3d67031f72b9aefd77c98f4cc193aa5e142d16cadb20460f4c31fe` | `9e8d3ebdccfaa4ed47881a094ff45c4816955351f0ae3c874ae93eb98a39da74` |
