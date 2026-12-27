# Private package checks at f685f996

The [package revision](https://github.com/VoltKraft/immich-folder-watch/commit/f685f996f37dac4c818e0c3bd62e5eeeccef16cd)
includes the [Windows startup correction](local-2953deb7.md#windows-startup-correction).
The old Windows worker twice failed during the first scan after
server acceptance and loss of the upload response.
Keep these trials private. The [tool and transfer review](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence)
remains outstanding.

## Replacement during shutdown or settings restart

Exclude this revision. On Linux, moving either open sidecar aside and
putting a byte-identical copy in its place let the terminal checkpoint
report success and delete the copy. A settings handoff also accepted
a different shared index. Moving both files away in the startup status
callback after a save exposed the older main database. The next status
still had no clock despite a committed value of 123 ticks.

Run the [storage tests](../../rust/crates/ifw-persistence/tests/stopped_wal.rs)
with `cargo test --frozen -p ifw-persistence --test stopped_wal` from
`rust/`. Run the [callback test](../../rust/apps/immich-folder-watch/src/storage_session/published_restart_tests.rs)
with `cargo test --frozen -p immich-folder-watch --lib published_restart_tests`.
Use only their synthetic directories. Keep the original name displaced
until after SQLite closes and check the shared index lock before closing.

The correction retains both identities from admission. All 18 Linux WAL
tests and seven restart tests passed. Each name was tested with an
identical copy and unrelated bytes, with and without a final backup.
The originals and replacements survived. Restoring the original pair
recovered the latest clock. Discard retained the lease for a retry.
After publication, removing both files or replacing both with copies
during the callback stopped startup before generation 3. Generation 2 and
the saved configuration remained intact. The checks require control of
the directory while SQLite itself is running.

## Initial WAL index on NTFS

[5076c06d](https://github.com/VoltKraft/immich-folder-watch/commit/5076c06d7559d3fa3f8d232b0f2024686d83ee26)
and the package revision share Rust tree
`e40aeb3a419c097c3129b9796dcc58b98c96fc99`.
The four later changes cover two Windows source indexes, their
instructions and the performance input list. Two
[offline resolutions](../../tools/rust-qa/combined-profile/ordinary/windows/README.md#reproduce-or-update-the-source-index)
matched, as did 25 Windows comparison tests and 41 workflow tests.

The isolated test build used Rust 1.100.0 and LLVM-MinGW. The first
adapter expected Cargo's previous output path and stopped before the
guest. The second compared both compiler messages to the actual
per-crate build paths. The first installation reached the host
memory reserve before the guest was ready. The supervisor stopped
the guest and the cleanup tool verified removal. After moving two
inactive build caches off tmpfs, the repeat used the same limits.

A fresh [local Server Core guest](../../tools/rust-qa/windows-local/core-worker/README.md)
had two virtual CPUs, 2,048 MiB RAM and no network adapter. The
LocalService account ran both harnesses on NTFS. The host matched
the test lists, individual names, exits and totals to the sources.
All 35 [handle tests](../../rust/crates/safe-fs/tests/handles.rs)
and 16 [WAL tests](../../rust/crates/ifw-persistence/tests/stopped_wal.rs)
passed without skips. The three short-name observations were present.
The cases covered write sharing, prefix bounds, truncation,
replacement, a second hard link, SQLite's shared lock, refused
write access to either file and a blocked directory flush. A zeroed
shared index still failed admission. Replay matched. The guest
acknowledged shutdown and the temporary disk was removed. These
tests exercise the primitives separately from a sudden power loss.

| Private result | SHA-256 |
| --- | --- |
| Test build | `e05b42b22f34ae4f9fe4ee242a756280d5146fd3340c09e245f7b99d764c48e2` |
| Interrupted installation | `49c2c81694a8a8fcee0215dd4235e27250a9e4dc9d4781eef1146e8b4f7858fa` |
| Second installation | `485382d734019baa62233e6597b20388fa62dab014d4d045b4e6374f98ac3c7a` |
| Test comparison | `2fd523079c272e354627c4351f015ecde8c854ca463413355c4b169ed47d5d6a` |

## Build inputs

The local full clone and independent single-commit fetch matched Git
tree `33e6401f8c4206ad634c34da63e7554291220ec1`. The branch has
2,801 first-parent commits. The private checks covered 486 original
downloads, 1,053 retained Windows inputs and the combined dependency
inventory. The original source archive and inventory match
[2953deb7](local-2953deb7.md#build-inputs).

| Private result | SHA-256 |
| --- | --- |
| Git pack | `386257513bd99fe7d9913ee311943a70bb115e801a3952294762173bb77cac81` |
| Git bundle | `b29ebbdfd32dac24b37a146eab4cd6f90d2a07e6839a950d7538f6ef55d76e31` |
| Source archive | `bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a` |
| Combined profile | `ad4c6d5203e2631184cc9764787585353a821c3a63177c0a592c44fac2466bf4` |
| Inventory | `ec4198467af9b5a3f0c5c6887ab419869cdb3c977059017bd588fd47266596d9` |

## Automated checks

[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51481144074),
[native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51481135427),
[Windows ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51481135408)
and [Ubuntu](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51481135386)
passed. On [Plasma ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51481135359/job/159093712001)
the Ubuntu snapshot returned HTTP 503 for version
`13.3.0-6ubuntu2~24.04.1` of cpp-13. The fallback returned 404.
Both snapshot inputs were available again when checked from the
notebook. The [repeat](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51481135359/attempts/2)
passed with the same pins.

The [optional Windows activation comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51481135557/job/159093711310)
stopped at the same WPF shutdown check as
[fe02c947](local-2953deb7.md#follow-up-at-fe02c947).
The readback before Quit confirmed the original window and Rust
exit code zero. Foreground information was unavailable at all three
observations. The run did not establish a clean WPF worker stop.

Both [CodeQL summaries](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51481144096)
matched the source hashes for all 253 paths and ran 40 queries per
platform. Windows had no findings. The two Linux findings at lines
28 and 29 of `digest_proxy.rs` keep the check red under the
[existing decision](acceptance.md#linux-digest-proxy-findings).

## Package preparation

The [package record](candidate-artifacts.md#local-packages-at-f685f996)
lists the local archives. Both Windows ZIPs matched their repeats.
The MSI input comparison rejected both older source notes at
[43976a04](local-43976a04.md#windows-preparation). The two new
notes matched. The independent reader, both MSI payloads and Job
Notebook media passed preflight. The experimental Linux ARM64 build
passed the Fedora and separate Debian checks. The Ubuntu readback
logged three diagnostics. No Linux ARM64 runtime trial was required.

| Private result | SHA-256 |
| --- | --- |
| Both Windows inputs and historical controls | `235cad304eff2a381d47d071202dd279c80d3a8abbcf3326ceeb608328def80a` |
| Windows media | `911d5dcbafbee8d9a06ec580a8088ef20730453d950cfc57bb0a2ebdadb9abf9` |
| ARM64 strict readback | `982efa8aa5b3181c2e71a9a8f4205413733f2cf5ec95c1e890bd928e8a50f7ef` |
| Linux x64 package inputs | `222800666d995727786ae8130299731667ecf0a44dd4e4982925bc1b0b4e57fe` |

### Interrupted MSI build

At 05:06 CET on December 24, systemd stopped the local build service
and killed the Windows VM during session shutdown. The last serial
marker was `IFW stage native`. The output volume was empty. There was
no completion receipt for the build or cleanup. Neither Windows target
has an MSI result from this attempt.

### Offline rebuilds

The independent local Windows x64 reconstruction reproduced the
portable ZIP and the original combined inventory. The Linux x64
repeat matched all 12 outputs and 15 review files. The relink
matched the original binaries. The separate comparison reproduced
the expected difference in `microsoftImports`. All of these trials
used the operator's inputs. The owner [waived the external trial](../project.md#external-recipient-test).

| Private result | SHA-256 |
| --- | --- |
| Windows ZIP verification | `785d798306ef665de98c17e0ea0e92ea55fec5254c31a7f635dac658dbe334c6` |
| Windows ZIP comparison | `a2025015e1c74630208be8f6c403b9c607b28792dc03ee98709acee16de42a50` |
| Linux x64 repeat | `fad39ea37eb312103304093d9d747c5cb08ac7285c7d77c49a410950b4a8c86e` |
| Linux x64 relink | `6bbe90e8f66a91fa31875a56e3ea03ae2c1f9fbdcfe375c223f8698391d1f510` |
| Import comparison | `1154250bb9d23bdc23c1ac8671df0dce509f556f0e745a8edee48228e973a592` |

## Windows transfer with a lost response

All 102 host tests passed before the
[abrupt stop](../../tools/rust-qa/windows-local/desktop-connection/powercut/README.md).
The first fresh guest used 3,072 MiB RAM. It stopped 29.13 ms after the observer reported
acceptance, before the reply. The disk recorded 466 flushes.
The previous mapping survived. The worker reopened the profile on
the third boot. Two complete upload requests created one asset and
one duplicate response. A later scan sent no upload. The editor
exited successfully. The supervisor removed the encrypted disk
and scratch directory and destroyed the key.

A second fresh guest with the same memory allocation stopped after
27.52 ms and 470 flushes. Both comparisons matched the expected
asset IDs, retries and later scan. Both guest disks were removed.

| Private result | SHA-256 |
| --- | --- |
| Preflight manifest | `f754ead0b1e4d0f15085908de6f5a41109b71e969988ae05318d154abe0f5779` |
| First comparison | `6ba749dcef8543b145e1f997793128ad3621172f42d6062f8a242d1ce8e8857d` |
| First cleanup | `b06b191a2f630493ef718d538642de8abfd7c4a6f6d8ba9ee73d63c64437ecf3` |
| Second comparison | `74d56c140b917ca40adf9d52900224a01636b3ccc78a68eef7b3edd13df48e4e` |
| Second cleanup | `651976efc3bf024239d5f69c8fac0d206a4bcd7e59a4847d489ea703fb5b3cc9` |

### Windows checkpoints

A third offline Windows x64 guest used 3,072 MiB for four boots.
The first cut followed the import acknowledgement by 27.45 ms
after 498 disk flushes. The second followed the transfer acknowledgement
by 28.33 ms after 473 flushes. The last start retained the import
and transfer. There was one new upload and no repeated upload.
The editor exited with code zero. The encrypted disk, key and
scratch directory were removed.

| Private result | SHA-256 |
| --- | --- |
| Checkpoint comparison | `93b122b2c90b901864f07c7c5b2e2c6ea01fa7c176a5f5205f73309418ef017d` |
| Cleanup | `52c707f31ecb4671a5035fb93975114ecbf2b4e0965b71547bbd1a02c866c367` |

### Windows test inputs

The [desktop batch](../../tools/rust-qa/windows-local/desktop-connection/README.md#additional-offline-and-immich-tests-from-a-cold-snapshot)
uses the original portable ZIP and a separate device diagnostic.
Two builds of the diagnostic matched. The comparison SHA-256 is
`1d1398c7597be4adee33b0cc1a90c6d1494d120860ce7529ccabd79ea5b32fee`.
The [NTFS procedure](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#check-the-initial-wal-index)
requires five test programs for this revision. Earlier media retain
their original selection.

## Linux x64 checks

All 29 portable Python tests passed. The independent history
reconstruction matched 320,000 row identities and 143,680,000
bytes of text. The result SHA-256 is
`5bb0ce273e4097f7a62472db10c30aec94f1e60c084b03ec04912f7cdb108d5a`.
The scan and watch checkpoints, mixed modes, mount refusals,
recovery controls and independent .NET readback passed.

| Private result | SHA-256 |
| --- | --- |
| Checkpoints | `f8b222a85166d9b7a0a599f47ea9936cc32e2b38a2fd3a6a32cd182aa0047d80` |
| Mixed modes | `94e314466cb0c10ca8e5de4a8d2a24c08f52ace8f41055d3231194a3d04cd21d` |
| Mount checks | `910c3b01b283077e0393590598f0a20b2061ab5b146b9d6eaf3739594c29a6a6` |
| Recovery | `a04e4769f5442753e77ac0733f55a3d08ac2123c6bbac5f43466d5075d2f869f` |

### Worker recovery and older databases

The packaged worker passed the 80 cases. A separate schema comparison
covered 63 invocations with 42 expected refusals. The reader verified
139 database snapshots. All ten shared memory observations matched
the standalone read.

| Private result | SHA-256 |
| --- | --- |
| Worker, recovery and mapping manifest | `b5ca400e54f181cc60a30aa2721baf77c9b71170f50d6b440a233451c3863b5b` |
| Schema comparison | `a4d101ddf2122406f53b8ad97eb477601cbdf8e67c0f883b0dc2db010cc949aa` |

### Linux power loss

The two ext4 runs covered six separate boots in the signed Ubuntu
guest. The first stopped 1.06 ms after the import acknowledgement
and 1.45 ms after the transfer acknowledgement. Both mappings
survived. The second stopped 1.98 ms after import and 0.24 ms after
the server accepted an upload while withholding the response.
The original row survived. The server received two complete bodies
and created one asset. The next scan found two unchanged files in
both tests and sent no further uploads. The host replay matched on
a separate invocation. These results cover the measured points.

| Private result | SHA-256 |
| --- | --- |
| Acknowledged transfer | `ed645fcb9646fdcddb9f840c8260035abc4f86c54fc35fee6b8b0dcb737bdd30` |
| Lost response | `a4125e62eb1c15ee64e1705ab698bde733ed170857f33600de350af0db6bb9e5` |
| Host replay | `fbc56411e99f42ea14a3124e67f61dd402866ae5502ea534792e23f6c2ae0757` |

### GNOME desktop

Separate reads confirmed the 67 local cases and 31 cases with
isolated services. The two folder grant comparisons passed.
The eight installed local cases also passed twice through verification,
including the replacement notification and both portal writer checks.
The signed update observer passed 62 tests and its private
comparison helper passed 79. The helper is restricted to testing.

| Private result | SHA-256 |
| --- | --- |
| Local cases | `00e161ccc5f48515143b23d7db1fa82a5578edbc74de0fbd3f4bb18480e78be1` |
| Cases with isolated services | `cc9116675d8a82750c48d2c8dabb1d3abdd124403c926cede6cd901bfb561fd8` |
| Stock provider | `e20b2e1eba8c226369b892b73e0be18f8082e082bf7f535cbcfe953f95062972` |
| Locking comparison | `76fd23419e1b5a3d31abb703e676f6ec2e6c27a2c3f58cfe1457206c9e5f7318` |
| Installed local cases | `6dd0ff21ed32f6313e16048eaf6b1b626a2ed35d111f6c4cc2596e87f6115d66` |

### Additional historical controls

Eight installed GNOME service cases passed, bringing the observed
total to 116. The menu observation used a new Shell session. The
desktop account could not register an inotify watch for live refresh.
In the offline ext4 guest the mount ID changed from 94 to 361.
The worker recovered the original file and preserved its neighbour.
Restart required no further transfer. The Linux x64 comparison
reproduced both links and 12 assembly outputs, checked 22 SQLite and
391 ring files and traced 1,041 program entries across eight roles.
The Windows archives supplied comparison data only.

| Private result | SHA-256 |
| --- | --- |
| Installed service cases | `b8db5b3c64dee8c574d9ad21b97096ceae9a68653b18da6af0c121b25798c8e9` |
| ext4 guest receipt | `704cedcf1e7e3d02c165126c630c8dd84be70feff70dcbb1e5762d2d44b72af6` |
| ext4 remount | `7edf616ebeff0485b8ae5f1ca3973d769129af8f8259ae90ac432fd0c6da5700` |
| Historical source and link comparison | `4c91cd14f4d778b7b7681b2ae007868ce991734c5c1d5796c662c34e9fa5d0d4` |
