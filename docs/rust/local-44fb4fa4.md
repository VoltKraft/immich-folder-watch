# Private package checks at 44fb4fa4

Exclude this revision after the [two local regressions](#two-local-regressions).
Keep all successful results below as historical controls.

The [product revision](https://github.com/VoltKraft/immich-folder-watch/commit/44fb4fa42b348de1486359c37bc80fbe2d0d8920)
counts each eligible upload path once. The [failed control](local-98cc6afe.md#overlapping-batch-failures)
sent 30 requests for 18 originals. With matching absolute paths a
retaining source prevented removal by an overlapping inbox. The journal tracks
edits against the previously committed row even when a nested source
owns it. The on-disk format has not changed.

The public repository remains separate from the private build area.
Keep the [permissions, delivery and recipient checks](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence)
open. Neither an isolated build nor a source match establishes access
for an independent recipient.

## Source reconstruction

The single-commit anonymous checkout and full-history local checkout
agreed on tree `514b580c3f4bf049af83fcc5b705fe679d382ae9`. The latter
contained 2,776 first-parent commits. The plan covered 486 inputs.
The four-target inventory matched the earlier review byte for byte.
All 1,053 retained Windows inputs matched their archived copies.

| Private input | SHA-256 |
| --- | --- |
| Git pack | `62c83cd8374d5be4ed8d2ced7dffbde0d845351e0480dc22948301c10837fa80` |
| Full-history Git bundle | `39f174cfe565a154992314dd998d86c11f577a2563cd0cb95630d6a61ae4399f` |
| Download plan | `168db92d7537aa04508c75c64dfe2247619aa9a99fcf1eb822d32b41c4eef80d` |
| Original source archive | `bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a` |
| Worker inputs | `8a24e17ecbcfbb3fd004cac9ab5d8a8ab96bd4ef2b1efa5da4a8bac5031f621c` |
| Four-target inventory | `ec4198467af9b5a3f0c5c6887ab419869cdb3c977059017bd588fd47266596d9` |

## Automated checks

[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51203858001),
[native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51203847539)
and the [Windows ARM64 build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51203847495)
passed. [CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51203857901)
matched all 252 source hashes for both targets. Each completed 40
queries. Windows reported zero findings. Keep the two [Linux Digest
proxy findings](acceptance.md#linux-digest-proxy-findings) open.
The Linux SARIF digest is
`b86c6b5393394e8c9edb3e25501d387e071f632b2473f255991bb4cdf3aec3fa`.
The Windows digest is
`52d218bbe9508d307e9de47e5fea02c7e6cae2d64f9adde21e0e24693bebbd8b`.

The [Windows observer update](https://github.com/VoltKraft/immich-folder-watch/commit/d9a96cb3e126a1d85a83c9ace76297e53f551bc7)
kept the same Rust tree and passed [CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51208528228).
The [two CodeQL reports](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51208528335)
again matched 252 files each and completed all 40 queries per target.
The Linux findings still refer to lines 28 and 29 of
`digest_proxy.rs`. Windows reported no findings.

The Linux observer update at `228fa512` also passed
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51212154486).
The [source and query comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51212154152)
again matched both file sets. Linux reported the same two findings.

The expanded offline checks at `5ef6307b` passed
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51215656118)
and [native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51215646006).
The [CodeQL run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51215656233)
failed with the same two Linux findings. Both reports matched all 252
source files and completed 40 queries each. Windows had no findings.

The [NTFS replay update](https://github.com/VoltKraft/immich-folder-watch/commit/181525a19d0671861697a6a27bd0d48c9f70e918)
passed [CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51226453569)
and [native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51226442978).
The [CodeQL gate](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51226453543)
again failed on both Linux Digest proxy findings. Windows had none.
Each analysis covered 252 verified source hashes and 40 queries.

All 27 local regression steps passed. The 817 Rust checks comprise 331
library tests, 261 application tests, 134 desktop tests, 78 filesystem
tests, nine Notebook tests and four TLS cases. The filesystem trials
ran under an isolated unprivileged user. The 36 Python tests and six
loopback checks also passed. The local verification record has SHA-256
`509b9ced4df415b7fd8aff423850e887456b23577b6bcd8cbf394b004b2aa77a`.

## Linux x64 package

| First build | SHA-256 |
| --- | --- |
| Portable TAR | `c631f81621602931b876e3e94d4795c2869e1cfd7d50a6868985243e3359874b` |
| Worker | `ad55c527660a2306d919dfcdce3ada7dd525558ffbbd62e627cebbb778d595c2` |
| Desktop | `eea3f8e574208be21cd6c4eec733096f32c0d5083909f869e9a420cb072c1c40` |
| Job Notebook | `e446edaed9c9a1856e673cae249cdcc1f5f9bfaae52a3affe8b9a64ea4f1f295` |
| Flatpak | `05cae82b6d10a037db0f9c3e577fb2798100a53f689ee3998451c04b4640deee` |
| Flatpak build record | `66c60b206f866aee0ca0cf153835fa45f4c2422ac5d2b2739c0a30f95425bc55` |

The second offline build matched all 12 outputs and 15 review files.
The portable directory, Flatpak bundle, build record and worker inputs
also passed a separate byte comparison. The Ubuntu relink trial used
the marker `ifw_local_relink` in the desktop and Job Notebook.
The modified images were not executed. Both trials used local inputs.

| Private result | SHA-256 |
| --- | --- |
| Offline comparison | `83183823010ce535cf8af6923484376f0554ec34a896373bece64c014ec29981` |
| Relink comparison | `661cb0dd91802f7142292a60ac6db338edfe6cf2ec3f6fb495d7a767e870e935` |

### Linux upload batches

The [overlap trial](../../tools/rust-qa/prototype/upload_batch_overlap.py)
ran 12 cases with the extracted x64 worker. Each case used two native
watches. The 18 originals produced 18 requests, 18 mappings and no
repeat uploads on restart. The first request for a single photo came
16.034 to 16.088 seconds after launch. With two photos the first
request came after 1.043 to 1.084 seconds. Both source orders kept
the named album. The host independently checked the report against
the same timing and mapping requirements used for NTFS. Its SHA-256 is
`7710dcbf46b23c9e42aca4da0863419083927817df0f58c2131016bdfec779be`.

A second run with the signed .NET reference issued 18 requests for
each engine. This run did not reproduce the [earlier duplicate in the
reference](local-98cc6afe.md#overlapping-batch-failures). Retain that
failure separately. The paired report has SHA-256
`d07c22782f0a45f817de6894694602223b73790e214685c92f2aa0233f6f80b5`.

A stricter repeat rejected two separate one-file reports for a full
batch. All six full batches completed with two uploads in one report.
With one named album, all 18 row IDs and synchronization timestamps
survived a fresh scan without additional assignments. The result has
SHA-256 `2ebd7b28dd8a6eb0773b2ef3f53519afc871696e1dceebfb509140aeb3ac15aa`.

The next paired comparison failed in the signed .NET reference.
With two sources at the same path and the unnamed source first,
the peer received `first.jpg` twice, 16.065 and 16.172 seconds after
arrival. The database contained one row. Both this run and the
earlier passing comparison used the one-request assertion. Keep the
failure separate from the successful Rust-only checks. The failure
log SHA-256 is
`0b438a656ec4dcde4f4d68f561734dc2747b77d08451fa4a9456aba303a22a8d`.

### Two distinct named albums

The separate Linux comparison used two `uploadNew` sources with
different album names, both source orders and no local removal.
Both workers repeated album requests for the same path. Each cell
below counts PUTs during the first watch and the next two starts.
The signed .NET worker performed two inventories per restart.

| Folders | Rust | .NET 3.0.4 |
| --- | --- | --- |
| Same path | 2 / 2 / 2 | 1 / 3 / 4 |
| Parent and child | 2 / 1 / 0 | 1 / 4 / 4 |

Across eight cases, eight originals produced eight uploads and 52
album requests. Both memberships survived. The 44 updates to existing
rows changed the album label and synchronization timestamp. The row
ID, asset ID, account clock and original stayed intact. The timestamp
alone therefore cannot identify a new upload. The private report has
SHA-256 `ba6a015953251b9a91d9077c3f480f861de7513871c119c5dd33ee7940280da8`.

#### Conflicting choices about deleting the original

A separate loopback comparison ran 16 Rust and 12 signed .NET cases
with periodic scans. Each had two restarts. Both source orders were
tested for a shared directory and for a parent and child.

* With both sources requesting removal, Rust checked the original
  and active status and assigned both albums while the file still
  existed. After removal both restarts were quiet in all four cases.
* With either source retaining the original, all eight Rust cases
  preserved its identity, bytes, timestamp and mapping ID across
  both restarts. Album requests repeated as above.
* A 403 on the second assignment left the original intact with no
  mapping or account clock in all four Rust cases. After access
  returned the next start sent another POST, verified the original
  and both assignments, then removed the file. The last start was quiet.

The reference removed the original in several mixed-choice cases,
including the shared directory when the second source requested
retention. The private verification report has SHA-256
`bd5be2f1e1f886c9f43c7b986675bbd54704f1bc7db137bf3b48be949e48ab51`.
These observations cover periodic Linux scans only.

### Worker recovery

The packaged worker passed 80 additional checks, 24 recovery checks
and 12 mapping checks. All three evidence manifests passed a separate
digest check. The active 320,000-row history occupied 259,747,840 bytes.
With a locked database, both source orders kept album A on the
edited row across the next scan. The same held after an incomplete
inventory. The edited asset received one assignment. In the combined
lock case the additional assignment belonged to a different file.

#### Edits after a successful upload

One separate control still leaves a later change local. The periodic
Linux worker had already reported success when the test edited the
same inode and restored its previous modification time and size.
The server and the saved row retained the original through two more
scans. Local removal was disabled. The report SHA-256 is
`eea637ef932a538926283cc12d296dddc40dbe2d19cf36cad298d975af73e1f6`.

The native Linux comparison covered nine cases and 18 restarts.
The Rust worker reported one native watch and no periodic-only sources.
An independent observer saw the write, close and attribute events.
The result was the same with and without a SQLite reader during the
first upload. The signed .NET 3.0.4 reference also had a registered
watch and reported polling. Each case kept its local file.

| After the first success | Content received during the watch | Further uploads on two starts |
| --- | --- | ---: |
| Same length, previous modification time restored | Original only | 0 |
| Same length, modification time advanced by one second | Original and edit | 0 |
| Unchanged file | Original only | 0 |

Both workers compare the saved length and modification time after
success. A native wakeup by itself does not establish a new version.
The earlier tests of edits while an upload was still pending cover
a different interval. The native report SHA-256 is
`c8886ba47078189e0a2f3c2b57bad31d5deb0c585ccc6168fcef8a49eaafee56`.
The evidence manifest SHA-256 is
`73d8a52fdf2f33a13f346f6a3ab0a47dc16d01b8fe483603431a3c53f6caba8c`.

| Private result | SHA-256 |
| --- | --- |
| Worker summary | `5b2a3cba8fa9d4e87eaab2a2795f49e0bc2f1ca0f05511f37b73986771f91ff5` |
| Recovery manifest | `478283db57f5d8634189429c73cf977347951e185da9b223c3345493cc55d921` |
| Mapping manifest | `39226ba758be51650f2c2b6c6c25b3080698d9b00596623c42ab5a6747275194` |
| Combined manifest | `c6bb6c6bd28a672353ad583a9cb2570b470066b42219d1055a700ecd25401a53` |

The separate schema trial covered 63 Linux CLI profiles and 42
expected refusals. The reader rechecked 139 database snapshots. All
ten changes confined to SQLite shared memory matched a separate
SQLite read. The summary SHA-256 is
`e8b657c43f368b6b3627abca173881f620b8a3d18b0c6b0c7c6caa8f2bd2868b`.
The evidence manifest covers 989 trial files through its nested list.
Its SHA-256 is
`7daba8dc66095fd609df437ee6475091ca450d628772455be0e3c7fd9ec55d93`.

### Historical migration

The migration replay passed 99 worker and 16 GNOME trials plus 24
historical controls. The desktop trials covered eight confirmations,
four refusals and four saves. The comparison checked 223 reader files.
Each reader examined 320,000 rows in 40 batches. The next insert
received row ID 320001. A separate digest check matched all 126
evidence files.

| Private result | SHA-256 |
| --- | --- |
| Historical summary | `160f4fae16962cebe93e3a25c4cd41662e1e7f64693930073a6f187296d60ec5` |
| Individual evidence manifest | `b9f0c45bea2445e6cd733758af497a130baa811bd966cd62840ff11328e93df6` |

The signed .NET handover passed with three uploads in the direct
trial and four in the installed update. The separate host helper
selected the exact package in an isolated checkout. The retired portal
trial observed one background refusal followed by two grants.

| Private result | SHA-256 |
| --- | --- |
| Direct receipt | `f98aa4feb9ad922b3a894ef466f1db09aef09684214c06f28477e0db3e5fe4a3` |
| Installed update receipt | `9158181a3f7a98cb2b1db897eab5014f46b0805dac4477afcc90f2fef0c15cc2` |
| Host helper | `11d612ef6fc4af516437c0d14f1abf546222da5b5b5dbd330991c460594e2200` |
| Retired portal result | `b3a2898f8aecf1a3106099a36407dfdd5f45c601ffc3a5da6df8a0ff40c93d1a` |

### GNOME desktop

The first upload, interrupted first launch, HTTPS first launch, video
upload and three folder modes passed against isolated Immich. Both TLS
cases refused the unknown issuer, kept the HTTP exception disabled
and transferred no further originals after restart.

The first chooser, tray and autostart trial failed during cleanup.
Tracker wrote a cache file after the private bus closed. The
[desktop driver](../../tools/rust-qa/prototype/gnome_desktop.py)
now retries a nonempty directory under its private cache up to five
times. The five driver tests include a late write during an unrelated
test failure, a persistent error and errors outside the cache.
The full trial passed in a new profile with the original package hashes.

| Private result | SHA-256 |
| --- | --- |
| Report before the cleanup failure | `8cec2f4a30118b72acff7e42e0c57b38d9098e190e324d8acccde70bd51dc1c9` |
| Revised driver | `74cde81049494236aa9f49c06d156061a96d17d7e04ada0e25397bde849eaae6` |
| Complete repeat | `32d288520bfefbcabb9e96287bfa65df4eb05199204b6713e6974eebe3b6bec7` |

All four membership and SQLite interruption trials passed, including
the hot rollback journal. The editor passed Orca traversal in English
and German, mixed display scales, IBus composition and rapid activation.
The nine graphics trials covered initial device refusal, device loss,
an outage, completion or cancellation of a pending import and a
second loss.
Six further checks covered pending work, including a large upload
folder and the separate inventory preflight. Five Quit and restart
checks passed. Counting the successful replacement of the failed
cleanup trial once gives 34 result files and one preflight.

Another 31 GNOME cases passed across six groups. They included
overlapping sources, duplicate names, remote timestamps, folder
access, retained files and a worker restart. Three more groups
passed 24 cases including failure and recovery of an album query,
removing and restoring folders, connection history, translated
scan results, URL validation and imported exclusions.

Even an empty test directory returned inotify error 28 under the
desktop account. With a separate test UID the deletion, batch interval
and new folder scope checks passed after their three preflights.
The [isolated Immich comparison](../../tools/rust-qa/prototype/gnome-inventory-uid.md#verify-the-originals-against-immich)
checked 257 uploaded originals including the one moved to trash.
The album retained 256 active members. Job Notebook also passed
beside the product on GNOME Wayland with a private tray host.

| Private result | SHA-256 |
| --- | --- |
| All 257 originals | `a9f9da9a757a12f34534c45e4b5bc9f9b66160b5bb0b316e47b89fd1592dd767` |
| Job Notebook with product | `c94e94a6820751b230518080593511bbf2b563ac5683158995c0b8c46fa2e26b` |

The installed Flatpak passed tray activation, two log timing cases,
the single-folder trial and the update from `20c5c34d`. The update
included rollback and reapplication before and after the trash
operation. The profile survived uninstall. The update report has
SHA-256 `50c1b60e295cb5294c758b672993a4ce2dcc8b573d2b85630b38cfce98d4a7e3`.

The installed app passed seven portal trials. They covered writer
cleanup with the stock and qualified providers, undo and path changes
with existing history in both modes. The qualified provider also
covered interruption while saving each path change. All four mount
controls passed, including the expected lock refusal with the stock
provider. The three notification and portal trials passed. An unread
warning was replaced after 300.212 seconds.

Three portable updates passed, including a compressed inventory,
an imported profile and launch aliases. The portable Xwayland
comparison passed 24 cycles and 12 rapid closes, then quit normally.
The [installed comparison](../../tools/rust-qa/performance/product/README.md)
requires its own measurements. The private GNOME manifest covers
119 reports and retains the cache and live menu failures separately.
Its SHA-256 is `3bec1ac026cea5fe4402c3967881bfa7cd24a20efaa26dbeb5cf31304e4c298c`.
The installed Xwayland smoke test passed with both render probes.
All retained measurement inputs matched their checksums. The smoke
report has SHA-256
`86f943db69c4b692d06858965ec63b5bd52bca22eccc67f8c5369676d8fcf2ec`.
It does not measure resource use.

#### Installed Xwayland comparison

After both installer guests shut down, the signed 3.0.4 Avalonia
Flatpak and the Rust Flatpak each completed three trials on the same
private Xwayland display. All 11 decisions were within the measured
limits. The comparison covered the two applications on Xwayland.
Keep native Wayland behavior and Windows performance separate.

| Metric | Rust | Limit |
| --- | ---: | ---: |
| Startup (ms) | 313.172 | 1,196.005 |
| Visible CPU (% of one core) | 0.133 | 2.466 |
| Hidden CPU (% of one core) | 0.133 | 2.466 |
| Visible median RSS (MiB) | 140.227 | 251.828 |
| Hidden median RSS (MiB) | 140.230 | 253.361 |
| Visible damage rectangles per second | 0 | 0.067 |
| Hidden damage rectangles per second | 0 | 0.067 |
| Visible render passes per second | 0 | 0.067 |
| Hidden render passes per second | 0 | 0.067 |
| Close during scan, p95 (ms) | 7.966 | 18.884 |
| Show during scan, p95 (ms) | 8.803 | 19.784 |

All retained evidence hashes matched. The comparison report has
SHA-256 `2a7b64f5a346f610bb715e38d76c40e8b113c2755cad32a0b6bf188e82fd4b30`.

#### Installed menu and login

The running GNOME Shell could not register an export watch for the
installed Flatpak (inotify error 28).
The [fresh Shell control](../../tools/rust-qa/prototype/flatpak/README.md#open-the-installed-app-from-the-gnome-grid-and-repair-it)
passed. The profile survived uninstall. The result SHA-256 is
`50881990fd7d3ef109b13f70842b9f014b0d8f47a6e3816a8b166015447df237`.

The [Fedora menu](../../tools/rust-qa/prototype/flatpak/menu-guest/README.md#private-x64-packages)
and both [login variants](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#private-x64-packages)
passed preparation. The login and held-upload checks covered 28 and
33 files. The host passed
39 login, 22 logout, two private menu, nine mount and 14 performance
observer tests.

| Private preparation | SHA-256 |
| --- | --- |
| Menu | `937b22e4a0a345d44deaffecfa7401e2a879135ce884ffd77ac412758cc7e541` |
| Login | `3291bfcf213189da65095f2eec1c6bda465a2a1e25be022d6c25214d013d18ac` |
| Logout while uploading | `409a9861ed2ff479a64556226563e485db0c719ac9982c034c3cc4d4ecdf973f` |

All three isolated Fedora 45 guests passed their host checks. The
live Shell observed installation, repair and removal. The private
profile remained after removal. Both the menu test and the separate
automatic login test recorded one upload and two original readbacks.
The third guest logged out during the held upload. It saved the first
mapping and retained the late arrival in the pending journal. The
third session sent the late file once. The repeated scan sent nothing.

| Private verification | SHA-256 |
| --- | --- |
| Live menu | `50f440069193b406144d69554b0a4b123385c3165e8f404354dfb03e0d55b298` |
| Login | `55abc96499f2cea9925be9e07f907f633474153deb78b3b488190878a5e1d674` |
| Logout while uploading | `f90b7c6766cc037cbed3a4a1380a2f44a8e48d33e03a812ef5539f1185cdd0cb` |

In a separate offline Ubuntu x64 guest the ext4 comparison recorded
two distinct mount IDs. Both initial downloads completed. The cold
scan and restart recorded no transfers or remote mutations. The
observer detached the loop device and removed the temporary image.
The host receipt SHA-256 is
`a4f564bc9e244b73002848200178f9176deb3e58ffe0012e027299c5a521ec83`.

## Experimental Linux ARM64 package

The ARM64 toolchain ran under QEMU user mode on x64. All 11 project
crates were rebuilt. No ARM64 application runtime was tested.
The Ubuntu Flatpak 1.14.6 import emitted three critical GLib and
OSTree diagnostics at lines 6320, 6322 and 6324. The two Fedora
1.18.6 imports and the Debian ARM64 1.16.6 import produced no standard
error. The checks matched 16 files, 342 Cargo packages, 456 SPDX
packages, 1,934 original notices and five font records.

| Private result | SHA-256 |
| --- | --- |
| Portable TAR | `90e762c411ca86e09c4b020c3d935614522784a997ce4bd4c8a37168b74a9a95` |
| Compiler record | `8470de7402aec053855e0c5c1fca342090269eeec13b519201071efb77c19628` |
| Flatpak | `a44891fc36b17c895dd2d881114913a40b33271600c3d6c03fe3753ec6ab7160` |
| Strict readback | `91f7d9c0a53c40b12e397ab739e327f55cc7c1489bcd2251765d78819c36b55d` |
| Build log | `d30936625cc8ecb76ffdc1656e70def6af56eb592820207050ad99eaf0041d02` |

## Four-target notice review

The eight compiler roles matched all four inventories. The repeat
checked 15,619 compiler files, 1,041 program entries, 272 variants,
39 duplicate warnings and 43 version pairs. The 216 immediate parents
accounted for 220 requirements. The SPDX reports contain 1,528 packages,
1,725 relationships and 1,006 NOASSERTION values. The separate review
of 269 Cargo records covers 2,016 files, 2,768 ranges and 1,272 excerpts.
The Windows comparison checked eight import libraries, three regenerated
GNU LLVM archives and 20,551 signatures. These comparisons leave
license conclusions and distribution permissions open.

| Target | Cargo packages | Notice files | SPDX packages | Fonts |
| --- | ---: | ---: | ---: | ---: |
| Linux x64 | 343 | 1,937 | 457 | 5 |
| Experimental Linux ARM64 | 342 | 1,934 | 456 | 5 |
| Windows x64 | 258 | 1,646 | 309 | 5 |
| Experimental Windows ARM64 | 257 | 1,642 | 306 | 5 |

| Private result | SHA-256 |
| --- | --- |
| Combined record | `7b95ec84938cb01cf90d4ae8d8a12625939798f0bc859edae8a3b2ae8e5fbc93` |
| Four inventories | `25631b8295d773b344d12ca839501154cdbd4b7fff281d6aaab103ca0b16dbbe` |
| Digest comparison | `d7e23fba368ecd9e7b2c08a48677c4496f108836d84d139c20aae570749cc409` |
| SPDX checks | `072ed1e862460f55a9a852f12dda219f214993346992c4c74be33e4d0b2a8f08` |

### Windows worker object comparison

The [header control](msi-decisions-e2845a6c.md#recheck-the-three-payload-files-before-a-new-msi-decision)
ran under Linux x64 with Python 3.15.3 in place of 3.13. It omitted
one MinGW header and supplied six empty headers. The default work
directory produced different hashes for all 12 compiled x64 ring
objects and all 20 ARM64 ring objects in the packages. Both SQLite
objects matched. The differing objects contained absolute build paths.

Repeating the control on isolated temporary filesystems at each
target's original build path matched all 17 x64 and 25 ARM64 outputs.
The compiler receipts confirmed all 13 x64 and 21 ARM64 compiled
objects in the two packages. The 12 prebuilt x64 NASM objects matched
the crate separately. Six SQLite code ranges per image matched. Four
RBU names appeared only in the positive control. All 17 observer
tests passed. These comparisons leave the license decisions open.

| Private result | SHA-256 |
| --- | --- |
| Default path | `5557a27c4042e03fed3a0d5ed4ae8b1c204f906c2f9ea869075594c0ca497169` |
| Original paths | `cc7aae79f9dfb3e6ebe7648c6a79e377df3104635626dac9079fb24aa5c8b148` |
| Compiler and image comparison | `d6519ba7734aebfba68070e1f97ce13cf8e0ae2459180b7e828244a033bf78bd` |

## Windows preparation

Two x64 packaging runs with one compiler pair produced the same
portable ZIP. The comparison with the shipping MSI worker inputs
passed on the host.

| Private input | SHA-256 |
| --- | --- |
| x64 portable ZIP | `c2061d4441b5baee22e7dd9db5de740e6cee529e69ed0a124e9f672bb660b6cd` |
| x64 source archive | `2a88a21a996b5c2322bc23dd7b7fbf23fc111113cb366e1b1ed06f158f22504a` |
| x64 worker | `42b9b92c069fd9573fdedacc04ca9d26df3b9a362c26cd1def947f5180068c27` |
| x64 desktop | `05822dcd76876e40da349905bf2f8740a2c0c127eff67c2f6b04db20782ddf7c` |
| x64 desktop compiler record | `cdcdf7a3d6b6c9aba9762917295764e05c044027e16e986211a7d0a542b9e3d4` |
| NTFS input receipt | `749059d734ae6818b49324b30e14c85b8c51e3f95acc6e61ccba8ad81eb3da11` |
| Experimental ARM64 portable ZIP | `32fdbbcc37555e86a72a3a4667edfc66e7004d1048249a154fd06c2b912aa5a7` |
| Experimental ARM64 worker | `a55338397c5429c39227baeca85329bab560c7278f1655ef20c29bb50aeafdc1` |
| Experimental ARM64 desktop | `e27c06f19fb58693f85778371ff9c3706a8804a0a37ba2743346c7e5bdbfb05f` |
| ARM64 desktop compiler record | `dccbf4a38b8ca5680ec1204cc35e4818d1cfedc87d52f5ecd76d3c56cf0edf60` |

The [NTFS comparison](../../tools/rust-qa/windows-local/desktop-connection/README.md#edit-during-an-upload-mapping-commit)
requires both source orders and the earlier edit and recovery checks.
The last scan must preserve the complete edited mapping including
its album and timestamp. The host independently verified the new
batch report format with 12 Linux debug cases. The report digest is
`74776d9b26b93f1dd9aa4a12e78c3c9e8a588fd897a82ebf5f9f5294e5e661e7`.
This is a reader check. Native Windows observations remain open.

A second reader check used the Linux release worker with both album
orders and the complete 12-case batch comparison on the chosen test
volume. All five mapping cases passed. The batch comparison confirmed
that a repeated scan kept every row ID and synchronization time with
no further assignment for a single named album.

| Private input for the NTFS reader | SHA-256 |
| --- | --- |
| Mapping cases | `615adf9e027a11abe7328d483560f619ef598c9dcc665c217e7afe30f25f079a` |
| Overlap cases | `25d938e7c69a6dfbd43b7177aa4c9137eab71b0cb5dd702a97aff1e60fb8d9c5` |

On the host, 40 snapshot tests and eight session tests including
PowerShell passed. The preflight verified all 22 mixed cases and
both guided migration groups. Staging also succeeded for resource
measurement, input methods, display changes, the paired desktops
and three folder modes. The paired test checked the two Linux image
hashes and all three test photos.

The [22-case command](../../tools/rust-qa/windows-local/desktop-connection/README.md#additional-offline-and-immich-tests-from-a-cold-snapshot)
now selects the same cases for execution and replay. The host checks
the eight additional offline observer inventories and their manifest
hashes. It rejected a changed script with a recomputed manifest in
each case. The historical comparison covered 43 inventories from five
revisions. The earlier editor script is allowed only with four known
revision and ZIP pairs. The screen reader case rejects retries.
After the extension, all 63 snapshot tests passed with the two
encrypted-disk trials enabled. All eight session tests passed with
the PowerShell parser. The 22-case preflight passed again.

Two x64 device diagnostic builds produced identical executables and
compiler records. The comparison with the packaged editor checked 162
units, 43,464 archive entries, 39 native objects and 398 imports.
The three additional imports belong to the separate diagnostic.

| Private comparison | SHA-256 |
| --- | --- |
| Diagnostic executable | `d8f51752012151dc88f74ff9496fc1e2d8a0ed85d2df665f6284f8cefe8337f1` |
| Diagnostic compiler record | `9fcd08c235fa6c2ac5ce37c0e6ae3ab61a5c1c553e07ff1594102a463ae00c19` |
| Diagnostic builder | `415798d5b7b6a95cee5510e3444b9f4adeb585ee031f88be65cad2f8326b6961` |
| Repeated comparison | `7d636e3b7402e8e36bac3a4b5d727e846cefd7a6890ba6785c33b70e44f66cfe` |

### Disconnected Windows x64 reconstruction

A fresh local copy of the one-commit project reconstructed the
regular source TAR from 486 inputs and 14 changes. The separate
[source check](windows-project-recovery.md#verify-the-microsoft-and-wix-inputs)
compared eight Windows import libraries and the six WiX control files
with the relevant inputs and 3,733 project paths.

The [application rebuild](windows-project-recovery.md#rebuild-two-windows-x64-applications)
used Python 3.15.3 in place of 3.13 and the original absolute build
directory inside an empty temporary filesystem. The compiler received
the early project, regular TAR, Linux host tools and two GNU LLVM
archives. The separate [assembly](recipient-outputs.md#reassemble-windows-x64-on-linux)
used the new pair and MSVC target metadata. Only loopback was available.

Both programs, their compiler records, the two relink checks,
11 ZIP members and 1,649 nested entries matched. Both assemblies
reproduced the complete ZIP digest `c2061d44…`. The starter receipt
was reconstructed. This comparison used local tools and source copies.
The independent download, native receipt and recipient checks remain open.

| Private result | SHA-256 |
| --- | --- |
| Microsoft and WiX source comparison | `5b7f904047e1934da72fae8bd185fbc384e9b349f8fa0c0fdfd0fce246b4194d` |
| Reconstructed inventory | `4ef36dcaea939d063c657c4e6c1de01f98f7672c1f95a3951cb3d02edb6b7471` |
| Full comparison | `c99dac616b234bf486bb1628d9c51d08870cc0b549abedb1f43221757fdbf4ff` |
| Verified file list | `0831710c2ce607c6b50ee0ede69f3710b7fcab3ad07601f24db396a1c2b77c32` |

## Installer and Notebook controls

In the [earlier Notebook comparison](local-0e273981.md#native-installer-exports-and-failed-notebook-comparison)
the guest exit status disagreed with the comparison. The new guest
requires a recorded process exit and four Boolean results for the
comparison, executable equality and both import checks. The host
checks the nine MSI exports before reading the Notebook files.
The PowerShell predicate accepted one valid control and rejected
16 substitutions including strings, numbers, false and null.

Changing the checkout path altered Cargo metadata for dependencies
outside the Notebook workspace. With the Linux compiler targeting MSVC,
10 of 115 Rust archives had different object bytes and 17 of 18
application objects differed. With the same Cargo root, 147 link
inputs matched on repetition. These checks stopped before linking.
Keep two fresh builds at a fixed Cargo root separate from the
[different-path test](../../tools/rust-qa/desktop-consumer/README.md#repeat-the-windows-compiler-check).
Two independent preparations of the new Notebook medium matched.
All 14 inputs also matched in the Windows Joliet view. The ISO digest
is `f2d91d4fea6f9b6424ee0a96f51e67f7e145074483ff2be4dc0e1b34d6ea9275`.

| Private comparison | SHA-256 |
| --- | --- |
| Two paths | `bcb85a833bd7659ffc3e0516ee6e5129382799d841b443a0b260e59993fffef5` |
| Fixed path | `6bee9ba0c14c150feb3961d005848a331baa0ad7312449e97690c377402fad40` |

### Native Windows builds

The offline Server 2025 x64 guest completed both MSI builds at
`0.2.2776`. The console confirmed layout verification and build exit
zero. The certificate check reported `RevocationStatusUnknown` and
`OfflineRevocation`. The host verified all nine exports against the
console digests and confirmed removal of the temporary disk and key.

The independent local reader checked 22 tables, 27 streams and 106
validation rows per MSI. Both payloads contained 11 files and five
embedded fonts. The x64 package contained 1,646 notices and the
experimental ARM64 package contained 1,642. Classic gzip and zlib-ng
produced the same decompressed WiX TAR. The SDK comparison used the
guest report. One installer package and three file conclusions per
target remain open.

Two fresh Job Notebook builds at the same Cargo root produced
identical executables and compiler records. The guest comparison,
both import checks and the host verification passed. This result
does not establish equality across different checkout paths.

| Private result | SHA-256 |
| --- | --- |
| Windows x64 MSI | `5f93663b5312092a2a9c3887f15e79622993c305abfa58c552a4ce97c2a03297` |
| Experimental Windows ARM64 MSI | `45c62db4d565c2de58f9d2f3ffc776b3b93d8ffb2e00065c95fc5a26a7441e2a` |
| Guest export record | `a27b8b4ca280a57dd1d953584f98a263dcdaf345d79fd1970351baef932d93ec` |
| Local installer verification | `3cf9a2aed04d5c34c10a6df4079285fca2cd5ece74dd08bcb8572f565ed28ccb` |
| Installer observer manifest | `d02383e9a7475b323a123f17618516d63ba17da294f3564647554d1b7b9ce5ab` |
| Notebook comparison | `be55a4ac7e4a1cf64b4b7af2690f9565786396bf91fe9aa88a627afc4d21eb1d` |
| Notebook executable | `4a4402da7055d06fcde53665471d2ffa65476218319969198e54678ba8caaf84` |
| Notebook compiler record | `0847038397a5f92aeddfdb4c76dc2240f5347c915eb8a93b2542850273a5227a` |

The [historical MSVC control](candidate-artifacts.md#source-built-installer-at-0caf8165)
matched the archived artifact, inner x64 ZIP and package receipt
digests. The private host staged 11 files for the standalone Notebook
trial and 23 for the portable login update with the original control.
Both preparations included the verified Notebook executable and
compiler record. The guest lifecycle checks remain separate.

### Windows x64 installer trials

On a fresh offline Server 2025 x64 desktop, the upgrade from
`0.2.2526` to `0.2.2776` passed. The two attempts with the editor
and worker active returned 1603 as expected. Installation, repair,
upgrade, repair of the new version and uninstall returned zero.
Both VC++ registry views were empty and all seven receipts matched
the system UCRT digest. The two evidence channels agreed on the
standard user's result with three uploads. The host verified shutdown,
removal of the temporary encrypted disk and destruction of its key.
The verifier wrote `verified.json` with SHA-256
`ff2de7c3d1bcd1c8da258aa8324354a94398e938aa773c00954b24400cec0aa5`.

The separate trial from the original standalone `0.1.4` package
also passed on a new offline VM. Both trials used 3,072 MiB and
two virtual CPUs. The seven installer return codes agreed. In each
trial the history grew from one to two to three rows. The configuration
digest, database identity, three originals, rows and clocks matched
between restart and uninstall. Both guests shut down normally without
an observer retry. The second verification record has SHA-256
`50c726df3c8f768a8c87889ed4a164cc151c8739c8f811ff27fce8d12e7d4f11`.
These trials use private installers. Migration from the shipping WPF
product remains separate.

### Local NTFS and SMB preparation

The [native NTFS test selection](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md)
omitted the peer comparison and the groups that depend on it for
`44fb4fa4`. The new regression failed before adding the revision.
The corrected host passed 51 NTFS tests and 16 SMB tests including
PowerShell. The original `ebfbe9f5` worker, the peer observer and four
fixture inventories matched. The test selection now includes all 19
named tests. The archived `e2845a6c` run retains its own package pin.
The replay now reads the original compiler stream and hashes all
three test executables directly from the workspace ZIP. The extended
52-test NTFS suite passed, including rejection of matching changes
to the staged executable list and harness record.

The offline workspace medium passed the Joliet readback and source
checks covering 181 registry packages, the separate hyper-util source
and 43 test targets. Its SHA-256 is
`1a1859c71eddda743bf9ed8b8a535c47e3ca0f92fce9a1d5fea5f0518c8f05e9`.

On the offline Server 2025 x64 guest the standard account compiled
43 MSVC test programs and the separate release snapshot reader. The
guest used two virtual CPUs and 4,096 MiB. The host matched both
exported files to the console digests, verified the compiler stream,
checked the selected NTFS and SMB executables and repeated both
staging checks. The guest shut down normally. The temporary disk and
key were removed. The local compiler did not run the test programs.

| Private result | SHA-256 |
| --- | --- |
| Workspace ZIP | `a68d8cd6f8003d26b012ad9781a837327e11244214929b6f15fbb7b9ce6df034` |
| Guest receipt | `284675fac17a11e80ca582fd298173087245be41ce3fb26d53a1ecedd5b08f3f` |
| Host compiler verification | `7ff7dc2896a5153a3f8e5668c1ec3b7a2dc14a3029c137006aa8d06c19433573` |
| Host staging verification | `79099bcb2013f5e4c3f38b04bc70e33d72242b89399dadf2ff6b7f900c8e83aa` |

### Windows x64 file identity and recovery

The fresh 4,096 MiB NTFS guest passed all 19 selected tests.
The [replay](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md)
checked the recorded files against the original x64 ZIP, workspace,
compiler stream and three test executables. The serial report matched
the saved result. The ordinary worker completed eight transfer cases
including the download clock and an open writer during cleanup.
The album trials included a surviving link, replacement, immediate
and delayed moves and cancellation of deletion on the first and last
file. Both large imports preserved their donors and histories.
The database and snapshot each occupied 134,397,952 bytes for both
the ordinary and WAL imports.

The [separate UNC trial](../../tools/rust-qa/windows-local/desktop-connection/README.md#exercise-a-private-unc-share-on-the-fresh-windows-guest)
used 2,048 MiB. The first open succeeded. The server observed one
connection for the temporary share and the client reported that
connection encrypted with SMB 3.1.1 on IPv6 loopback. The session-wide
`sessionEncrypted` flag was false. The handle, settings refusal and
legacy backup recovery trials passed. The controller removed the
share, backing directory and test adapter. Both guests shut down
normally and the host verified removal of both encrypted disks and keys.

| Private result | SHA-256 |
| --- | --- |
| NTFS serial report | `05382c7d08edbe66a59ad25500425a7016aa7b521da698e9653c9e07a8b2ef22` |
| NTFS result | `b901e0f53f00e57229f975a7e8d8d4de3ff4c01f053ba40fea631fe84fdaa882` |
| NTFS guest record | `1676f0528e4a1b840658f846b182ee156fb9f64800b204e0b2955fb656da780b` |
| SMB result | `3bd8d231cdf9611dfa3128f56f18db4237d4134970951b3a6727d96834510c8e` |
| SMB guest record | `df551221324ce1adbbb756c5ece284fe9630a9b60d24b36cf4e03b7744811bea` |

### Interrupted Windows desktop batch

The first 14 of 22 guests passed their individual checks. An independent
readback matched all 116 additional observer inputs. The host rejected
the incomplete batch. The fifteenth guest's [commit observer](../../tools/rust-qa/prototype/upload_new_commit_edits.py)
could not replace the open file with Python's ordinary rename on NTFS.
WinError 5 occurred before the edit. The guest shut down normally.
Keep the native report `5bc0b74c6469082951dd4d5ef2ef30a4e41e5f6c2c8c01eaf83e548df80c7296`
with the observer at `181525a1`.

The revised observer uses a single NTFS rename with POSIX replacement
semantics. It compares the replacement's identity while holding the
SQLite reader. All six Linux cases passed with periodic scans and with
native watches. The 63 host snapshot tests and eight session checks
passed. The fresh offline x64 guest completed the previously failing
case using this revision's portable ZIP and the corrected observer.
It agreed with the shipping worker on admission. The host accepted
the six commit cases, held edits, mapping changes, incomplete owner
and overlapping batches. Both scratch directories were removed after
the run. The independent single-case replay has SHA-256
`f1484f1979dce1ec3c31c4b19f0f1c94fbf31186b066514c5b6e66270fd0fc21`.
The original 22-case batch remains incomplete.

## Two local regressions

An independent review found a missing retention check for two bind
mounts of the same directory. The Linux x64 package removed the shared
photo in all six mixed-choice trials. In three it also reported that
the second configured path had disappeared. The two independent
directories with identically named photos behaved as expected.

In another comparison the packaged worker accepted a draft before a
change to the database schema. Saving the draft changed the retry
count from five to seven before reporting an error in nine trials.
It reported success with an unexpected table in three more trials.
The cases covered rollback journals, closed WAL and committed records
in a WAL. The private result SHA-256 is
`2aa7a5ac533c6fadce8cb98b6b0d58c6c246c99aaf5af16255cfc3c7ed43ea1b`.

### Local correction checks

The [mount comparison](../../tools/rust-qa/prototype/README.md#two-mount-paths-to-the-same-original)
failed on the packaged worker. A first attempted fix kept the original
but tried to commit both distinct paths as one SQLite key. The database
refused that write. The revised debug worker uses directory identity
only to prevent removal. All six alias cases preserved both labels and
row IDs after editing the second path. The peer created one asset per
version and recognized the second POST as a duplicate. Both restarts
were quiet. Both independent-directory cases passed.

The first incomplete-inventory change deferred a child upload even
when the parent already required retention. The revised code keeps
that upload available and retries destructive work once the other
inventory is complete. A separate test checks recovery without restarting
the worker. With multiple folders and cleanup enabled, scanning more
than 100,000 directory visits leaves the overlap check incomplete.
The watcher reports the deferral and retains the originals.

Before publishing a settings change the writer now checks the
catalog and reads the new account's clock in the same SQLite view.
The [repeatable Save comparison](../../tools/rust-qa/prototype/README.md#database-changes-before-save)
passed all twelve refusals and three successful saves. The test
compares any changes to the shared memory index with a read-only
SQLite view on a copy. Both final tests used debug worker SHA-256
`f4f503a2af790dd5d7719d532e09ab351494942b3b51785fe6c6ad5fcecb1e60`.

| Private result | SHA-256 |
| --- | --- |
| Packaged alias control | `2328d8436dfd2f8c3855e48d0871954987861b4eb27c0a36fb799695a20f9b99` |
| Debug alias comparison | `7ba81ac41816b60f42ac1894b220c348e2bf83415ea6acb17ab9ae093258a96f` |
| Debug Save comparison | `1a647ac9a48d777dd8917c25d73fc838d540e9a22cb9977610c731bfa8d2f6bc` |
