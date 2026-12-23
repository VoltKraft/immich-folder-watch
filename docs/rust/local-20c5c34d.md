# Private package trials on December 22, 2026

The [current private record](local-43976a04.md) follows the
[Windows checkpoint failure](local-d20952e9.md#windows-power-loss),
[subfolder and import failures](local-2017a1af.md),
[mount alias and Save failures](local-44fb4fa4.md#two-local-regressions) and
[overlapping batch failures](local-98cc6afe.md#overlapping-batch-failures).
The following comparisons remain historical.

The product revision is `20c5c34db724969e0a8f744ecb28a091fcebbca8`.
The operator approved local Windows tests and the build tools.
The repository is public. Keep candidate artifact transfers disabled.
Exclude these local packages from release consideration. The
[next worker](#edits-after-an-earlier-upload) addresses five missed
edits reproduced with this version.

## Upload recovery and automation

The [held reply trial](../../tools/rust-qa/prototype/upload_new_held_reply.py)
reproduced a stale mapping at `b4922808`. With the extracted Linux x64
worker, both an in-place edit and an atomic replacement preserved size
and modification time. The peer received the first bytes once. No
mapping survived for those bytes. After restart the peer received the
edited bytes once, the saved ID matched, and a second scan sent nothing.
The offline control remained untouched. Stop, final inventory, reordered
filters, legacy scope, editor disconnect and settings races also passed.

[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51096083000)
passed. The [Linux x64 job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51096061535/job/157790115829)
reported two pending checks where the test expected one. The two files
had equal timestamps. Running the live transfer first reproduced the
failure locally. Stopping leaves the edit and the unchecked baseline
pending. Checking the baseline first leaves only the edit pending.
The revised test selects both orders explicitly, checks the unchanged
count and requires only the edited file to upload on restart. All seven
resume tests passed with the revised test. Product code is unchanged.
The [native Linux x64 repeat](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51105359900/job/157811204348)
and [CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51105372828)
passed at `0a77dce0`. Both ARM64 native jobs passed at both revisions.
Those jobs do not build either release installer.
At `c75ceba3` the [native feasibility run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51110356345)
and [CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51110379144)
passed. [CI at 510b43ef](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51114993932)
and [native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51114969394)
also passed. [CI at a2625519](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51117220180)
passed. [CodeQL at a2625519](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51117220261)
completed 40 queries per target. Both SARIF digests, the Rust tree
and 252 source hashes per target matched. Windows passed and Linux
failed on the same two lines in `digest_proxy.rs`.

At `017aa15e` [CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51122640640)
and [native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51122628337)
passed. [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51122640607)
matched all 252 source hashes and 40 queries per target. The two
Linux findings remain open. Windows had no findings.

At `1f8f01ef` [CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51128743346)
and [native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51128722703)
passed. [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51128743804)
again matched the 252 files and 40 queries per target. Windows passed.
The same two Linux Digest findings remain open.

The split Linux suite passed 723 Rust tests plus 46 filesystem tests
and 32 handle tests under a separate UID after the host exhausted its
inotify quota. The six deferred tests passed with private peers and
namespaces. Six loopback scenarios, 20 Python checks and the 320,000-row
history reconstruction passed. See the [CodeQL results](acceptance.md#linux-digest-proxy-findings).

## Local builds and replay

| Private artifact | SHA-256 |
| --- | --- |
| Linux x64 TAR | `a6525bc0168b958753f0d87dab14bab4594551df0e4e4869cb21a844d9bb4cd8` |
| Linux x64 Flatpak | `1b5f8873dd6d00a6b173204627a4ea78e60f15cdb26b0a4227df62dd66d3de2b` |
| Experimental Linux ARM64 TAR | `0174fb2d4d18e91c212acd3afee477d42c54c52d0c20a5612f3403ae7d4e3869` |
| Experimental Linux ARM64 Flatpak | `f5c7cb4901d217127b43e3d00735e716db34183d2c510425bbd93fdc2b555050` |
| Windows x64 ZIP | `f0da50eacb5c5160edad12a36410178f303939238a9e3863afc083394d2041be` |
| Experimental Windows ARM64 ZIP | `c910ecbb80a9c4de0b85648c8a2486fa8dff214fb31228161d9c5a641b1c882e` |

Anonymous retrieval supplied the project commit, 485 HTTPS inputs
and a patch. An offline reconstruction checked Git objects and 486
originals. A second Ubuntu x64 build reproduced all 12 package outputs
and 16 review files byte for byte. Flatpak import needed a private
`/var/tmp` in the test namespace. Both package audits agreed. A separate
Ubuntu relink with an edited Wayland dependency found the marker in
both the editor and Job Notebook. Neither modified program was run.

The experimental Ubuntu ARM64 release build ran under QEMU user
emulation and resumed its build cache after two interruptions. Nested
icon checks used the host's x64 Bubblewrap. Two Fedora readbacks
verified the bundle without diagnostics, including OSTree commit
`0d1d7b57f9106b80f26f5a11b14caa4d579451b12e061eecfc4df6455fb5611d`.
The guest's Flatpak 1.14.6 import returned zero and fsck verified
32 objects. The strict guest check failed on three GLib and OSTree
diagnostics even with `--no-update-summary`. A synthetic import also
produced the diagnostics seen in the [historical importer comparison](linux-public-e2845a6c.md#importer-comparison).
On the same emulated Debian ARM64 system with libostree 2025.2,
Flatpak 1.14.6 reproduced the three diagnostics and 1.16.6 imported
the identical bundle without diagnostics. Both imports yielded the
same commit and file tree. The 1.16.6 strict report SHA-256 was
`fadcaa1dff31cd8e7da93d79a04a70769a48397cbbe53ba6772a96d742ef6fbc`.
OSTree also applied the original delta directly without diagnostics.
No ARM64 runtime test was performed.

The Windows ZIPs use the LLVM-MinGW route. Repeated support file links
matched the pinned outputs. Reconstructed metadata does not establish
native compilation. Font checks passed on both x64 platforms. The
Linux x64 notice review found 1,937 records, Windows x64 1,646 and
Windows ARM64 1,642. Respectively 271, 234 and 231 records still carry
`NOASSERTION`. Source comparisons alone cannot close those conclusions.

The WiX comparison matched 1,033 editable texts, 113 preview entries
and 161 managed files on Linux. Both Windows .NET SDK archives matched
the recorded inputs. The 18 Windows reference files and nine retained
notice files were checked separately. Native SDK compilation and
product MSI binding remain open.

### Source and notice replay

The [source check](../../tools/rust-qa/prototype/offline/notice-inventory.md)
matched all 486 inputs across the local source kits. Across four
targets the review counted 269 distinct open Cargo records, 2,016
files, 2,768 ranges and 101 protocol mappings. Target rows overlap.

| Target | Cargo packages checked | Open Cargo records | Files | Ranges |
| --- | ---: | ---: | ---: | ---: |
| Linux x64 | 343 | 264 | 1,954 | 2,595 |
| Experimental Linux ARM64 | 342 | 263 | 1,953 | 2,594 |
| Windows x64 | 258 | 193 | 1,795 | 2,491 |
| Experimental Windows ARM64 | 257 | 192 | 1,794 | 2,490 |

All four notice ZIPs including SPDX were reproduced byte for byte.
The eight program inventories passed the offline cargo-deny 0.22.3
checks. All 39 duplicate warnings remain visible. Their 14 names
traced to 216 parent edges, 220 requirements and 43 disjoint version
pairs. Four Windows LLVM-MinGW relinks matched the original binaries
and compiler receipts. These checks cover source and binary identity.
The outstanding license conclusions remain open.

The Windows source kit restored 458 unchanged and 14 projected
archives. The four compiler records selected 512 Cargo RLIB inputs,
491 of them in the captured links. Matching filename and SHA-256
identified the versions for all 22 same-name comparisons. Two
`miniz_oxide` 0.8.9 inputs were absent from the links. The later
desktop compilation replaced 11 x64 and 12 ARM64 paths in the shared
cache. The worker link archives retained the original bytes and
matched the worker receipts and relinks. All 23 overwritten libraries
were reproduced byte for byte from the mixed kit.

The [excerpt index](../../tools/rust-qa/prototype/offline/notice-excerpt-index.md#replacement-shader)
at the product revision refused the replacement shader. The corrected
index matched 912 target rows, 1,272 excerpts, 85 single-range
records, five protocol-only records and a separate shader replacement.
All six changed worksheets were refused. The local ledger comparison
matched 1,041 program rows and 272 manifest variants. All 44 notice
and 97 Cargo tests passed. The `6d89e7d4` index was byte-identical.
The local worksheet and index SHA-256 values were
`46af4b5eab8fb963afbcf9e35098d6739118901134e710ce331bfa398fb12b8e`
and `bec6f79b9663c66daf6369e25782858b7561b3688d5712d0d3e2b7007a224f19`.
These comparisons do not supply the authenticated download set.

## Windows x64

The [three-folder trial](../../tools/rust-qa/windows-local/desktop-connection/README.md)
ran the x64 ZIP on a fresh offline Server 2025 guest with a standard
account. The verified system UCRT was present and no separate Visual C++
runtime was installed. All six NTFS snapshots matched isolated Immich
3.4.2 across initial setup, stop, pause, resume, live monitoring and
restart. The trial observed seven photos, three uploads, two downloads
and two inventory reads after restart. The two editor sessions ended
normally. Shutdown and disposal of the encrypted guest passed.
The trial receipt SHA-256 is
`a2ef5fcd676d128e6b1b108a4e36dd4855d8da482214978cfb5030f650998ce2`.

The [mixed Windows batch](../../tools/rust-qa/windows-local/desktop-connection/README.md#additional-offline-and-immich-tests-from-a-cold-snapshot)
passed preflight for 22 cases, including the archived NTFS kit and
the same video as on GNOME. The x64 editor and worker hashes matched
the portable ZIP and repeat receipt. The two sign-in checks use that
exact pair. A separate local device recovery diagnostic pins the
original compiler record, local builder, three observer files and
the relinked image. The verifier rejected an older revision, a changed
receipt and substitution of the ordinary editor. The 41 observer tests
include an isolated PowerShell syntax check.

The first 3072 MiB child passed [console sign-out](../../tools/rust-qa/windows-local/desktop-connection/session_end.md).
The second login used the same standard account with a new logon ID.
The peer returned the original ID for the retried photo and accepted
the later photo once. Both mappings survived Quit and a scan without
further posts. The COM1 SHA-256 was
`601781c293685fc91aaae1a37c80a98bd58bf8218633b970ca5f3e07a87799a2`.
Guest shutdown, disk removal and key destruction passed for this child.
The batch exited with signal 15 during the next copy, before boot.
It produced no overall cleanup or replay receipt. After checking that
the processes had exited, seven temporary files and four empty
directories were removed. The other 21 cases require a fresh base.

Both sets of inputs for the six installed WPF handovers passed
preflight. The offline media for performance, IME and display staged
successfully. These nine guest cases remain open.

The repeated diagnostic link matched both files byte for byte.
The executable SHA-256 was
`3e32622489e446d78981b555be576ef57ae24ccd6cf7e2ebc354da2ba652f050`.
The repeat resumed a private cache after two interrupted attempts.
It does not establish a fresh build from source.

The private MSI preparation reproduced both installer templates twice
using the full history and the corresponding portable archives. The
offline tool medium passed a readback of all six archives. Its build
scripts passed syntax checks. The separate temporary Windows guest is
for Microsoft downloads only. Keep the installation guest offline.

The download guest returned zero and shut down. Its original volume
had a dirty flag and inconsistent free space accounting. A separate
fresh FAT volume passed the filesystem check and a readback of all
590 files. All 578 package hashes matched their identifiers and versions
in the downloaded catalog. Five separately obtained VSIX files and the
bootstrapper matched. The catalog also matched two direct downloads.
Its size and SHA-256 differed from the channel listing. Only 258 package
sizes matched the catalog. Keep these discrepancies open and require
the installer's own offline verification.

The first offline build guest stopped advancing at 75 percent in
Windows Setup. The console stayed unchanged, with 17,887,874,048
bytes written to the system disk and no reported I/O errors. After
the ACPI request had no visible effect the supervisor's guest was
terminated. Disk disposal and key destruction passed. No tool
verification or MSI build ran in that guest.

Two later 4096 MiB guests reached the Visual Studio layout check.
Both returned 5007. On the second guest both expected Microsoft roots
were present and the signatures on both setup executables were valid.
The installer reported an invalid certificate for `vs_installer.opc`.
The diagnostic export matched the serial digest
`b82f0199bb0a5271abce24e31414e258c9b4aa9a9244c6fa5d922d706d803172`.
The OPC signature contains one certificate. With the Microsoft Windows
Code Signing PCA 2024 intermediate from its issuer URL over HTTPS,
OpenSSL verified the chain to the original Microsoft Root CA 2010.
The intermediate SHA-256 was
`fe229efc927f6d77b738896752a21803a59736baa17bf5be9a50c72e219cbcd2`.
With that intermediate in the temporary guest CA store, the installer
verified the unmodified layout with exit code 0. Both roots were
already present. The guest chain check separately reported missing
revocation data. On the host the two signed Microsoft revocation
lists passed verification and the complete signer chain passed
OpenSSL with `-crl_check_all`. No host trust settings changed.

The offline Visual Studio installation returned 0. After the reboot
both standard-user tasks still reported 267011 (never run). Neither
the MSI build nor Job Notebook produced a result. The encrypted disk
and its key were removed. The next guest uses the corrected package
inputs and a standard interactive account after the tool installation.

## GNOME x64

The private Wayland desktop passed autostart, tray activation, folder
selection, German settings, restart, pending filter recovery and the
release link check. With a separate UID the Shell needed over 22 seconds
to start. Two observers timed out before launch. The observer now waits
up to 45 seconds for Shell startup. Application deadlines are unchanged.
The repeat covered 16 native sources and one periodic source, one
upload across two starts, folder recursion before and after opt-in,
and upload batching. Job Notebook completed its hidden job beside the
ordinary editor. The expanded set of 59 GNOME observer tests passed.

Installed Flatpak tests passed for the tray, logs at two delays, a
single folder and an update from `8e4acc56` with rollback and trash
checks. A fresh Shell saw the menu entry, launched the application
through repair and lost the entry on uninstall while retaining the
profile. Two live refresh trials missed the entry. Only the second
reported inotify error 28. Keep the fresh-Shell result separate.
The [isolated live grid preflight](../../tools/rust-qa/prototype/flatpak/menu-guest/README.md#private-x64-packages)
verified the signed Fedora base, two runtime commits, 46,063 extracted
entries and all 15 observer files. In the Fedora guest one GNOME 51.2
Shell retained its watches through install, launch, repair and removal.
One upload and two original reads passed. Removal cleared the icon and
kept the profile. The verified report SHA-256 is
`352a7b53d6c3b9837c836b9f8789f10d83ae7da7de84b956d06b1ceffc6141df`.

The ordinary editor passed startup settings, rapid Close and Open,
connection history, Japanese composition with upload and restart,
mixed scaling and Orca in German and English. First launch with
isolated Immich 3.4.2 preserved one original through restart.

The [camera folder observer](../../tools/rust-qa/prototype/flatpak/mount-check/README.md)
initially refused the unlisted package. After checking both binaries
and the stock provider against the Fedora RPM record, the native path
and the provider with locking each uploaded two photos without repeats.
The stock 1.22.2 provider reported error 38 and zero uploads. All three
trials detached the synthetic mount on exit. Nine mount tests and 32
menu guest tests passed.

Five private Wayland sessions used separate Immich 3.4.2 servers.
The three-mode comparison matched the Windows counts and preserved
the file identities through restart. With HTTP disabled, the unknown
issuer was refused before authentication and the private issuer was
accepted. The editor displayed the pending video name and both reads
returned the same 6,078,464 bytes. After an interrupted first start,
the original SQLite identity, saved mapping and account clock survived.
The first launch logged a Documents warning. Its native chooser
result is separate from the granted folder comparison.

The [Fedora login preflights](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#private-x64-packages)
verified the ISO, both runtime exports and the upload fixture before
boot. All three local checks and 22 end-upload tests passed. Six
historical comparisons initially lacked their original packages.
All six passed after retrieval and verification. The login trial
passed across two GDM sessions on GNOME 51.0. The background owner
uploaded once, survived activation and both original reads matched.

The [held-upload logout trial](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#end-the-session-during-an-upload)
passed across three GDM sessions with a private loopback peer.
The worker was still present when the desktop connection closed.
Before the third login the database contained the mapping for
`held.png`. On login the watcher uploaded `late.png` exactly once.
The next scan did no work. Both originals were unchanged. The verified
report SHA-256 is
`fd1f2399f41e88d75cd228f42a174958459075740f22dddc15bd9a1dbd449ed6`.

### Worker recovery

The packaged worker passed the connection status, history, deadline
and Stop checks. Six more checks passed after supplying the missing
Python fixtures in a fresh container. These covered native watches,
download order, overlapping sources, album removal, guarded moves and
deletion beyond the first 256 files. The same worker resumed the saved
upload queue from both `6860e960` and `e2845a6c` with the extension order
reversed. Both original GitHub archives, their internal hashes and their
revision files matched. Three private mount tests passed for a full
volume, the streaming reserve and recovery from a partial download.

The [large inventory trials](../../tools/rust-qa/prototype/README.md#upload-all-from-a-large-local-folder)
included 100,001 eligible photos, one eligible photo among 100,000
exclusions and 100,001 saved mappings. With all photos eligible the
first batch uploaded the oldest and left 100,000 pending. The active
history tests covered 100,001 rows, 99,999 wider rows and 320,000
rows in a 259,747,840-byte database. All three passed on reopening.
The album selection comparison passed 18 cases including replacement,
unavailable originals, an ambiguous name and a busy writer.

### Additional desktop and worker trials

The private GNOME report covers 24 existing trials and one additional
server change. Its SHA-256 is
`4d731a51781e6e006f7cd6f167e67da8e48c38b3dbcbb4442457c42db2bcb76e`.
All 77 recorded observer hashes matched `510b43ef`. Changing the
server address without supplying a new key made no TCP connection
during Check or Apply. With a fresh key one original arrived. Other
passes included permission denials, undoing folder removal, recovery
after a refused save and a literal backslash in a Linux exclusion.
The same watcher recovered from HTTP 403 after a periodic scan,
with one warning and one completion. Its folder lacked an inotify
watch. This case does not establish a native notification.

The [large upload trial](../../tools/rust-qa/prototype/large_upload_inventory.py)
reported 100,001 pending files and selected the oldest original first.
The first overlap test environment lacked the first-claim helper.
The initial isolated repeat could not reach its loopback peer.
With the required files mounted read-only the empty-album and
overlapping deletion trials passed, as did the asset and path
variants of the account deletion test.

### Interrupted originals and SQLite recovery

Six [GNOME mirror trials](../../tools/rust-qa/prototype/README.md#album-membership-changes-while-gnome-is-closed)
passed with the same pair. The report matched 76 observer files at
`a2625519`. One interrupted test run was repeated in a fresh directory.
Five removal and journal cases retained the file identity, row IDs and
the other album. There were no uploads or downloads on restart.
The large filtered mirror excluded 100,000 entries, uploaded one photo
and downloaded another. Both survived restart. The combined report
SHA-256 was `91dc91c8c8a5976f1461b88f39c000b4e69989b0a911a7ad177f2c6c40ab7334`.

The supplemental report covered 16 portable and eight installed
trials, including the private logout comparison below. Its SHA-256
was `2bd077685b1d6404f224444827c20ca35d6e532c48432742d0a5981d690f0b0d`.
All 17 real-server trials in the two reports verified disposal of
the private containers, volumes and network. After the host exhausted
its inotify quota, a separate UID with native watches passed the local
removal of file 257. Only that asset went to recoverable trash.

The [installed portal trials](../../tools/rust-qa/prototype/flatpak/README.md#existing-transfer-history-after-a-path-change)
included three denied login changes and a notification replacement
after 300.8 seconds. The stock Documents provider returned error 38.
Four Undo operations preserved the grant through repair. With the
qualified provider, normal and interrupted path edits preserved two
upload rows and three mirror rows respectively across two reopens.
Neither mode uploaded its old originals again.

The first container lacked the package checksum list. With the full
verified Linux x64 package the [interruption test](../../tools/rust-qa/prototype/offline_membership_interruption.py)
passed eight cases. These covered process loss before and after the
move, all three directory flush failures with the original and an
edited recovery file, restored membership before and after the move,
a replacement and a new file at the vacated path. The expiry checks
used the stored deadline.

The [NTFS database and journal](../../tools/rust-qa/prototype/rollback_recovery.py)
were unchanged after recovery on disposable copies. The old worker
at `7de7cdf` refused the interrupted pair. The new one recovered the
four tables, retained row IDs and accepted a further transfer.
The Linux [hot journal trials](../../tools/rust-qa/prototype/hot_journal_recovery.py)
passed four recorded insert and replacement cases plus an interrupted
live SQLite writer. The .NET 3.0.4 reader on runtime 10.0.12 matched
the account times. On both a fresh and a recorded pair the
[4 MiB tests](../../tools/rust-qa/prototype/hot_journal_space.py)
filled the private filesystem during staging, retention, configuration
and manifest writes. Each case refused twice and recovered after space
was freed. These were Linux runs, including the NTFS capture replay.

### Signed profile handover

The [historical import trials](../../tools/rust-qa/prototype/shipping-handover/README.md#import-the-archived-signed-worker-profiles)
passed 115 current cases including expected refusals. The historical
worker passed 24 separate controls. Five prior results were verified
again without rerunning the tests. The private observer used the local
package pin and current QA sources for empty archived scripts.
The report SHA-256 was
`c34c8be583568325b44e0ad0655a11db889fbc66aae7afe438884cf388a0596f`.
All 122 files in the scoped checksum list matched.

The tests covered 15 imports, three missing SHM refusals, 20
interruption cases including seven large WAL files, 26 donor variants
and 16 German and English desktop sessions. Three populated databases
each held 320,000 historical points. Both the independently signed
3.0.4 reader and the source build checked all 40 batches on closed
copies. The hot rollback kept 384 unrelated account times. These
trials used a loopback adapter for the .NET uploads. They did not
run a live .NET watcher.

The [helper generator](../../tools/rust-qa/prototype/flatpak/README.md#authorize-an-installed-x64-successor)
reproduced the two files at `43062a49` from the original `e2845a6c`
receipt. All 43 generator tests passed. The local successor helper was
built in a private checkout. The product allowlist is unchanged.
The new bundle lacks the independently authenticated Actions archive
required for formal acceptance.

The direct trial and the interrupted update via `e2845a6c` returned to
the signed .NET desktop with three and four mappings respectively.
The update stopped after the package changed and resumed from
`updating` to `ready`. Each trial checked seven origin controls and
six signed sessions. The first receipt reader rejected both live
restores because the process check fired before the profile lock.

The [observer](../../tools/rust-qa/prototype/shipping-handover/installed_handover.py)
now checks the editor and worker PIDs in the second session. Both
executable links returned permission denied. The updater named the
editor PID and returned 1 while the marker was busy. After Quit a
separate shared lock produced the expected profile-in-use refusal.
The first report without the probes still fails. All 47 handover
and installer reader tests passed. The two repeated report hashes are
`d6a97dfb3e3db539a95e84da679e81cd96caaba5ec44812fb93ad6d4c22d1cc5`
and `353c5b5500a5e9142ad94665ec1c180e1af55868cd51fbd046ecf5d01862c771`.

### Graphics recovery

The [private logout comparison](../../tools/rust-qa/prototype/README.md#cancel-and-confirm-logout-on-a-private-desktop)
passed with two starts and two stops. The first request returned
after the watcher exited. After cancellation the second watcher
closed its control connection before the held reply. The original
was posted once and its mapping survived. All four observer tests passed.

The [Xwayland close test](../../tools/rust-qa/performance/product/README.md#local-pair-at-20c5c34d)
initially required an unavailable historical package, even for the
launcher unit test. The unit test now uses a fixture. The explicit local
bundle verified both images and the signed reference inputs. All 14
observer tests passed. GNOME 51.2 kept the same X11 window and watcher
across 24 ordinary and 12 rapid close trials, then quit normally.
The result SHA-256 was `b11f21a6793ca31bdf7b774375b9b90a4199d01ba187c5f9004552644e749519`.
The installed timing comparison still requires an idle host.

Ordinary Close and Open, Quit during a check, paused scans, trayless
restore and both queued Restart trials passed. First device creation
passed normally, with one refusal and with both requests refused.

The [graphics observer](../../tools/rust-qa/prototype/README.md#restore-the-editor-after-graphics-device-loss)
passed the original control and import cancellation. The other four
trials exited with SIGABRT. The single-loss stack reached the observer's
`get_device`. Its guard aborts when a function address changes. Four
new trials recorded changed addresses. This supports a test harness
cause without proving the cause of every original exit.

With the same desktop and worker hashes, dispatching the three queue
commands through the system loader passed all six cases. These covered
normal presentation, a lost submission, unavailable driver, both
confirmed import outcomes and two losses. Between the two losses the
editor presented 369 frames in 6.16 seconds. Both replacements were
automatic. The watcher stayed the same, one photo arrived and the
draft accepted another key after each recovery. An independent review
matched the four observer hashes and all twelve sets of binary inputs.
No product changes were needed for this comparison.

## Edits after an earlier upload

The [six process trials](../../tools/rust-qa/prototype/upload_new_held_edits.py)
reproduced five losses with the extracted `20c5c34d` worker. An edit
could restore the size and time of an earlier upload before transmission,
during the reply or after a refusal. The old mapping then hid the edit.
In a second failure, killing the process during the next request left
the first file's older version in the queue. The already committed
control passed.

At `107e3955` a companion journal entry identifies the previous transfer
when a queued file changes. The worker saves an edit observed during
transfer before the next request. The batch count and actual transfer
both check the previous mapping. A later SQLite commit can still
confirm the edit after a crash. Cleanup retries still require the
original before assigning a replacement to an album.

The debug worker passed all six cases using periodic inventory. The
second scans sent no photos. The 100 library tests passed with a
private runtime directory, including replacement during cleanup.
The initial sandbox run failed four Unix socket tests. Worker Clippy
passed with dependencies excluded. The anonymous source probe matched
the new Git commit and tree. Offline verification reused the 486
downloaded inputs. The reconstructed source TAR SHA-256 was
`bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a`.

### Checks at 107e3955

Revision `107e3955b6c62560ca9f5c94031367e427d46303` fixed the earlier
cases. [Edits during the mapping commit](#edits-during-the-mapping-commit)
subsequently excluded it from release consideration.
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51134825238),
the [native feasibility run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51134810618)
and the [Windows ARM64 editor check](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51134810610)
passed. [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51134824677)
matched all 252 source hashes and 40 queries per target. Windows passed.
The two Linux findings at lines 28 and 29 of `digest_proxy.rs` remain open.

| Private artifact | SHA-256 |
| --- | --- |
| Linux x64 TAR | `463566a20119601ed6cd7ebe4c6a508f7f663149b0e8ecdcd816a9254fef737d` |
| Linux x64 Flatpak | `561e3c52417636030a6feb0cd59d7f8097218c149ba3aff2b0325091653dd7d9` |
| Windows x64 ZIP | `0544d147eb00f8ad18a3740f72e341c71762dd4209c56388e45f7aefd39a529d` |
| Experimental Windows ARM64 ZIP | `3f6079b7feeffd1869ca34aa1ecd71eabf39ba69dbe72ded86e402b85edbc5a8` |

The extracted Linux x64 worker matched the compiler output. It passed
all six new trials, both previous held-reply cases and all four editor
disconnect cases. On the [separate GNOME account](../../tools/rust-qa/prototype/gnome-inventory-uid.md)
16 native sources and one periodic source remained active. Stop took
0.752 seconds. The late arrival uploaded once across two starts. The
single mapping and normal Quit passed. Report SHA-256
`9e58aa16bedee7741bdcdae94376bf163f67ff4cb4d249a8e73ee760625b6809`.

All eight isolated host runs and 14 separate-account runs passed.
With zero and one native registration the six trials recorded the
same request counts of 3, 4, 3, 5, 2 and 3. They included an edit
before the request, an edit during the reply and a restart after
the next request began. The previous queues and legacy account and
folder controls passed. The two large live inventories ran with
opposite native and periodic watch counts.

On GNOME the reordered filter trial recovered the queued file and
retained both mappings. The large upload-new folder had 100,002
entries after restart and one asset in isolated Immich. Cancellation
and confirmed logout recorded two watcher starts, two stops, one
mapping and exit code 0. Startup settings survived restart. Both
installed measurement input checks and 14 observer tests passed.
The portable Xwayland trial passed 24 ordinary cycles, 12 rapid
closes and normal Quit. These are separate from installed timings.

The clean offline Linux x64 build reproduced the 12 package outputs
and 15 profile files byte for byte. The comparison SHA-256 was
`84143ee5f2da93188eb41cf9937de83c0d54d0b502a91034b8d24b4a1f4c26e9`.
The original review matched 45 owners, 85 files, 103 ranges,
68 excerpts, six protocol grants and five embedded fonts.

Two assemblies from each Windows compiler pair matched. Both notice
and font checks passed against the recovered sources. The x64 source
kit SHA-256 was `b9435cb46accb9400d24edb0096531d0b40652cd217957d5a60947f20db0993b`.
The separate x64 graphics diagnostic matched across two links,
including the compiler receipt. The reader compared 43,464 archive
entries and 39 retained objects. The 38 observer tests included the
PowerShell parser. Input checks passed for all 22 desktop trials.
Job Notebook input checks matched 382 archives and 13 additional
inputs. The complete ISO readback passed. The local MSI reader
passed preflight with both templates, 48 tests, four altered receipts
and the historical x64 database and cabinet control. These checks do
not establish a native build or an installation.

The [NTFS comparison](../../tools/rust-qa/windows-local/desktop-connection/upload_new_in_place.py)
now stages the six queued edit cases with the original worker kit.
Review found that the rejected upload case could accept any error
on Stop. It now requires exit code 0 after the 503 response. Both
Linux runs still matched their original reports exactly. The 23
batch tests and the input check for 22 trials passed. Guest results
remain pending.

### Installed and portable GNOME checks at 107e3955

The private Wayland desktop passed the ordinary chooser, tray,
autostart and German settings checks. Both Orca traversals, Japanese
composition, two monitor scales, rapid activation and the three
initial graphics device outcomes passed. The six graphics trials
included 333 healthy frames between two simulated losses. The first
launcher failed to activate the accessibility bus in ten trials
and passed an empty argument to six graphics calls. Direct invocation
preserved the private desktop and the intended arguments.

Separate Immich servers verified the first upload, interrupted
profile creation, all three folder modes, HTTPS trust and a
6,078,464-byte video. The video did not upload again after restart.
The installed Flatpak passed the tray and both log delays, a
single folder and an update from `20c5c34d`. Rollback and reapplication
preserved history, including the tombstone after a live deletion.
Ordinary removal retained the profile.

The [camera comparison](../../tools/rust-qa/prototype/flatpak/mount-check/README.md)
recorded two uploads each through the native folder and the granted
directory with locking. The stock provider reported error 38 and
zero uploads. All three mount removals passed. The running host
Shell failed to show the installed icon after watch error 28.
A new Shell found the application and launched it before and after
repair. Another new Shell confirmed removal with the profile intact.

The [Fedora menu preflight](../../tools/rust-qa/prototype/flatpak/menu-guest/README.md#private-x64-packages)
matched all 46,063 extracted entries and the 15 observer files.
The [login and held-upload preflights](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#private-x64-packages)
matched the two runtime exports and signed installation medium.
The 32 menu tests, three private checks on each build, 22 logout
tests and nine mount tests passed. All three prepared guest reports
still have `verified=false`. Live guest checks remain open.

The offline membership change, interruption before the recovery move
and both SQLite journal interruptions passed on fresh profiles. A
previous run ended before the observer wrote its report. The local
index covers 38 records including the host menu failure. Its SHA-256
is `14da959ed4ad68641497e7b8c76984d646fcb0628b463abc0381d59cdf159850`.

The [signed profile handover](#signed-profile-handover) from .NET
3.0.4 to Rust and back recorded three uploads for the direct move and
four for the installed update. The two report digests were
`78581121a942755ff582ad463544edc674f07a69d50bebaf2b3c8127104945a1`
and `34dce31a88c588c6cbb133c92d1e0f587ca2f953a232931bfa623a7e0dd7dbd8`.
All 79 host helper tests passed. These checks used private helper
and observer pins. They provide no hosted build attestation.

### Desktop profiles and notifications

The [additional GNOME trials](../../tools/rust-qa/prototype/README.md)
at `107e3955` passed 26 cases. These included the connection log
after restart, permission changes, appearance, pending scans, source
edits and two isolated Immich runs. Two interrupted attempts at the
draft test were kept apart from the completed third run. The report
SHA-256 was `3adbfdd9e1bb9c260dfe478475237f52095b6a60db98ae9088ed4536ac5960b9`.

The [two installed writer trials](../../tools/rust-qa/prototype/flatpak/README.md#a-writer-outside-the-documents-portal)
retained the edited original and had no further uploads on restart.
All four Undo actions kept the original grant. In the
[path changes with history](../../tools/rust-qa/prototype/flatpak/README.md#existing-transfer-history-after-a-path-change),
the upload and bidirectional modes recorded four and five transfers
respectively, both with and without interruption. Both interrupted
saves kept the account clock, refused the replacement folder and
reopened twice with the original folder. They retained two and three
historical rows respectively.

The [installed notifications](../../tools/rust-qa/prototype/flatpak/installed-notification.md)
opened the original editor with the unsaved draft intact. The second
trial replaced the unread warning after 300.59 seconds. Both actions
used the portal. The [chooser and login refusals](../../tools/rust-qa/prototype/flatpak/installed-portal.md)
passed. After [two imports](../../tools/rust-qa/prototype/flatpak/retired-portal.md)
the denied change preserved the first registration. The second
registration then succeeded and was disabled. The portal returned
1, 0 and 0 in that order. All eight observer tests passed.

[Job Notebook](../../tools/rust-qa/desktop-consumer/README.md#native-checks)
completed a hidden 40-batch job beside the editor with sum 22140.
The product stayed open when the notebook quit. The Linux x64 and
Windows x64 graphs resolved 253 and 162 packages respectively. Both
used the same four shared first-party libraries. All nine Linux tests
passed including the private bind-mount check. The desktop report
SHA-256 was `8e9c728dbdb61ea5424a86b6fd5fa5ec7661cf367bd3be8daf8d1fd8c2902c67`.
The index for these 12 installed and coexistence checks had SHA-256
`67069ec137f9145de9ade29a9eaaabb627b7bf1cea8afc6692d0da7c0fb503ae`.

### Replay at 107e3955

The Linux x64 replay with import checks matched all 16 profile files
including the result. Both Windows targets reproduced the worker,
editor and compiler receipts. The three-target comparison matched
343 Cargo identities on Linux x64, 258 on Windows x64 and 257 on
Windows ARM64. It retained 26 duplicate warnings and 140 parent
requirements. All three notice archives matched after reconstruction.
The [source comparison](../../tools/rust-qa/prototype/offline/notice-inventory.md)
covered 269 open Cargo identities, 2,016 files, 2,768 ranges and
101 grants. The summary SHA-256 was
`9231ad0fca0ecb20ebe97e482ac2c012b074353b9f14f414a7c707e979da26b9`.
The experimental Linux ARM64 comparison and SPDX conclusions remain open.

The two Windows worker rebuilds matched all 11 overwritten x64
libraries, all 12 overwritten ARM64 libraries and the original workers.
The links used 184 and 186 inputs respectively. The updated summary
including both repeats had SHA-256
`0fe9f7ed24c3190ec59e68121d7c7de9c7c0c4808aa4afffa0e873b49775523f`.

At `eb9dddb0` [CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51141468030)
passed. [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51141467897)
matched all 252 source hashes and 40 queries per target. The two
Linux Digest findings remain. The Windows analysis passed.
The [native feasibility run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51141453106)
also passed.

### Linux regression at 107e3955

The Rust tree at observer `25cf97dd` matched the product tree
`d755edd843e4afd8387d32f74e41e8820a4fc2cb`. Formatting, workspace
Clippy and boundary checks passed. The split runs passed 808 Rust
tests across 331 library, 252 application, 78 filesystem, 134 desktop,
nine Job Notebook and four private TLS tests. The desktop included
the private D-Bus case. The filesystem trials ran under a separate
UID in a networkless container after watch error 28.

The first TLS setup refused an output directory outside
`artifacts/rust`. Both peers passed in fresh private directories
under that root. All six loopback trials, 36 Python tests and the
independent 320,000-row reconstruction passed. The local index
retains the initial refusals and both TLS receipts. Its SHA-256
was `cda143824c70a87e1305bf7c232a33ef99911accf446610c00e5876162f84024`.
The [CI run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51147247508)
passed. [CodeQL](acceptance.md#linux-digest-proxy-findings) still
failed on the two Linux Digest findings.

### Native folder watches at 107e3955

A single empty folder returned error 28 under the desktop account.
The [isolated GNOME trials](../../tools/rust-qa/prototype/gnome-inventory-uid.md)
ran under UID 65532 after separate preflights. All 11 observer tests
passed. The new folder first uploaded only `root.jpg`. After opting
into subdirectories and restarting, only the two new child photos
joined it in the upload log and database. Three watchers were observed.

In the batch trial Overview showed one pending file twice. The first
transfer occurred 17.31 seconds after launch. A full batch followed
4.24 seconds later and the next partial batch waited 16.02 seconds.
The restart retained all five mappings. A separate manual scan sent
the sixth photo.

After 257 downloads the worker had 256 open photos. Only the last
asset received a recoverable trash request. The other 256 remained
unchanged. A [separate Immich 3.4.2 trial](../../tools/rust-qa/prototype/gnome-inventory-uid.md#verify-the-originals-against-immich)
checked all 257 originals including the trashed photo and found 256
active album members. The desktop and server report digests were
`1843844714a69933f09b03fd033b309229ec29573e2dae27886ffb059a497a3f`
and `c5b0ddd64293afcfaa65df69d64deb0f4e8da37982e33a41ca35bf8c1a74fdaa`.

### Additional GNOME comparisons at 107e3955

The [desktop trials](../../tools/rust-qa/prototype/README.md)
at observer `25cf97dd` passed another 18 cases. The unnamed mirror
covered ordinary albums, separators, reserved names, repeated
filenames in Activity and many folders. The suggested album was
checked separately. The named mirror retained a literal Linux
backslash, handled 100,000 excluded files, changed its selection
and recovered an offline removal with uploads enabled.

The historical `explained` check timed out waiting for the old
unsafe-name error on the new worker. The original `18f3d65` pair
reproduced that error. Its report digest was
`720a246e7ea7e07977486f4b29b53b8607b3342a97b0edb19d447c48476ce1fd`.
Only the successful `linux-backslash` comparison counts for the
new behavior.

Other cases covered duplicate names and titles, recovery in a
large album, independent deletion modes, overlapping uploads,
native journal settings, upload order and remote times. The last
report identifies the Git revision and records seven originals
followed by zero on restart. The programs passed the package
checksum check before the series. The other 17 reports also
identify both executables by digest.

At observer `f18d64c7`, three [portable updates](../../tools/rust-qa/prototype/gnome_portable_update.py)
from `20c5c34d` verified both archives, executables and login stages.
The compressed inventory retained three mappings. Removing the old
installation and checking launch aliases each retained five mappings
from an imported profile. The private index for all 21 cases has
SHA-256 `a87cdfe1327aac5160f0766fb12e5902daf930f3f33f8b50ce24764de58fa686`.

The full Fedora login observer suite initially lacked six historical
archives. After checking their archive and member digests, all 37
tests passed in an offline namespace with a read-only private input
tree. The signed Ubuntu image for the ext4 comparison also passed
the image consistency check. Both are preparation for live tests.

### Worker and desktop follow-up at 107e3955

The Linux x64 worker passed 80 additional checks, 35 on the host
and 45 with a separate UID in an isolated container. The verifier
rechecked the package, fixture inputs and reports. The index SHA-256
was `142afde4b75b240148ce413c9394edfb25773d0143ae2ab802fe81ff5d45535e`.
Two setup errors preceded the successful runs. The tests included
four interrupted trash requests, remote polling, cleanup retries,
large active histories and Linux replay of recorded NTFS databases.

The [open writer comparison](../../tools/rust-qa/prototype/cleanup_open_writer.md)
at `8eb2be54` lost the synthetic edit on close. The `107e3955` worker
retained the original link during both a single scan and a live
watch. The second version uploaded after the edit despite a restored
mtime. Neither restart uploaded it again. The live test held the
writer open for almost 12 seconds. Keeping a file after blocked
cleanup, exporting it and the retry test also passed. The five
report checksums have digest
`992442f345d7883e24102c83d1ed414c6178569b39010d1c90a6211a9870e5ba`.

The stock Documents portal returned lock error 38. GNOME reported
both names and uploaded after direct selection. The qualified test
portal supported the lock and the original grant. Upload all retained
one asset for 100,001 source entries. Cleanup recovery, both disk
reserve cases, access warnings in isolation and before sync warnings,
live logs, the native log destination and realtime history passed.

[CI at f18d64c7](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51150693777)
passed. [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51150693673)
matched both SARIF digests and 252 source hashes per target against
the committed tree. Both targets ran 40 queries. Windows had no
findings. Linux reported the two existing Digest findings.

### Edits during the mapping commit

The [SQLite comparison](../../tools/rust-qa/prototype/upload_new_commit_edits.py)
holds a read transaction until the worker has created a rollback
journal. It then edits the file before releasing the transaction.
At `107e3955` the local edit survived but the remote original and the
mapping stayed at the earlier version in four cases. These covered
in-place editing, replacement, a previous mapping and continued
watching. An unchanged original and a different mtime passed.

The worker now rechecks the watched name and root after the write.
It binds a changed version to the committed row and saves the queue
before processing another request. A temporarily inaccessible file
keeps its pending token for the next inventory. Delete after upload
continues to use its separate cleanup checks.

The corrected debug worker passed all six cases with periodic
inventory and again with a native watch. The first restart sent
only the pending edit. The live case sent it before Stop. No second
scan repeated a transfer. The two report digests were
`ebbf0d9ad00ce0b45c005bd4ca3b54cb7bb82d5838d2262b883352e0c6a479ce`
and `cf71d408081f7a33c76429dbb14c6bcb1431edff0553380e0179ad8566e6894e`.
All 100 worker library tests passed. A change after the completion
report with the original size and mtime is outside this comparison.

### Historical migration controls

At `107e3955` the signed reference comparison passed 99 worker and
database cases, 16 GNOME cases and 24 historical controls. The
private report digest was
`1ecf8f5e0e3180fec21464ea3f94c34d5badbaf5506448adfae5f59ca918fcaf`.
The two five-minute notification trials also passed with a retained
warning and with a restarted notification service.

## Native MSI control at 107e3955

The private 4096 MiB Server 2025 x64 guest verified the layout,
installed Build Tools offline, rebooted and started the build in
a standard interactive account. The same guest produced both
installers for the [excluded worker](#edits-during-the-mapping-commit).
The provisioning seed was detached before the build. There was no
guest network adapter. Both encrypted disk disposal and key destruction
were confirmed after shutdown.

The nine exported files matched their serial digests. The effective
WiX comparison used 179 SDK files and repeated two synthetic bindings.
The first host reader refused a different compressed source digest.
Fedora Python 3.15 with zlib-ng produced `45c5a749859704119554c91cd509288a4e0aa53864f4e630ffa82825f0b59cf5`.
Ubuntu Python 3.12 with zlib 1.3 independently reproduced the Windows
gzip file `02a3176573cd4d41a8b88b076c816540d913ab3209448f09027fd30471afadeb`.
The complete uncompressed TARs were identical and hashed to
`128a744a4fc8f1a216165f3fcf7d4ee9c26521011eaba28c3536c0634bca85d0`.
The reader checked both receipts and all 1,029 source files before
comparing the native receipt against the matching compression.

Each inert database contained 22 tables, 27 streams, 106 validation
rows and 12 cabinet files. The readback included the process guard,
notices and a residual text comparison with `35097ab0`. One installer
package and three files per architecture still have open SPDX
conclusions. Neither MSI was installed in this build trial.

| Private result | SHA-256 |
| --- | --- |
| x64 MSI 0.2.2761 | `91ad9d55a374788ce23f0a5cc2eea5af862075ac039f8b6b4e7fa364c7b7cabe` |
| x64 build record | `3c44d36f17ca3e1917302698959e15cf80e4687fb63d39d5cb9ebb088cde76de` |
| Experimental ARM64 MSI 0.2.2761 | `dfc2de68cb68b5d1a4f47acb97cc9295ccfadc59f3bd6c155c3ce5e3e2ae91d6` |
| ARM64 build record | `5495e15b88af24fb4665c042f5070a35b21362e7121c046fd7afe607d54144d7` |
| Guest result | `d1540cc1245432d3ff9bf0aabb22250a335be3b89147c2def2e082d1a04bc8e3` |
| Independent local readback | `f345d2b686a54f0fea3a0e4b29db65e3fbfd67e2221d99b0b11afdc456437a5b` |

Both separate Job Notebook builds reached native review. Comparing
the results failed before the final runtime import check. The guest
returned 1 and exported neither copy. A second trial needs to retain
both builds and the comparison details even when they differ.

## Remaining work

Repeat the native checks against [38ed921d](local-38ed921d.md), including
the Windows x64 installer lifecycle and the remaining GNOME comparisons.
Build and verify both Windows MSI packages. Preserve the
[operator and recipient requirements](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence).
Local replay does not establish independent receipt or historical
Microsoft and WiX permissions.
