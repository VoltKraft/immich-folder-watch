# Local checks at 1e7ddbf0

The private build selects `1e7ddbf0afe509286597cd4ccfcfa2b820c5948f`
after [two Linux data consistency failures](local-089b679d.md#two-linux-data-consistency-failures).
Its tree is `04f45d2846f0bdfa744a31f7c4cca6649ec2d1b6`,
its Rust tree is `9bea485243c0ce98928bdc0c36c1061a8e3ac641`
and its QA tree is `2279bea550408778e1bad40dcddf0f933152d448`.
The first-parent count is 2827. Both ARM64 targets are experimental.

## Sources and automated checks

The private full checkout and a local depth-one clone agreed on
3,760 project files. All 486 external inputs matched, including
the selection for the 14 modified archives. The combined profile
passed 15 checks. The worker inputs and combined inventory matched
[089b679d](local-089b679d.md#sources-and-automated-checks).
This clone tests local recovery only. Public recovery, hosted checks
and access to the actual build inputs remain open for this revision.

The [portable checks](codex-cloud.md#portable-regression-tests)
passed in five groups. The disconnect, installed log, private receipt,
receipt and stop checks covered 5, 9, 8, 1 and 6 cases respectively.
The generated history covered 320,000 rows and 143,680,000 text bytes.
No database reports were compared in that generator check.

| Private record | SHA-256 |
| --- | --- |
| Early project pack | `c0c679346e89a6bf6de0fcc70c5ef4861c9f30e6fb84a47d3246994776e186e3` |
| Build inputs | `98c7e4fbab92b0be58864706f4ca4a5b02cdbac1da0a01843b58d9c328aad1d9` |
| Original input TAR | `bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a` |
| Worker sources | `8a24e17ecbcfbb3fd004cac9ab5d8a8ab96bd4ef2b1efa5da4a8bac5031f621c` |
| Combined result | `819391b17f6af8a86dad9894a25d3ff38bf3e0c6bd768aacaf79bd72014d60c2` |
| Combined inventory | `ec4198467af9b5a3f0c5c6887ab419869cdb3c977059017bd588fd47266596d9` |
| Portable checks | `b6ff18c0bd5da9cd50d459366f5145e9cd41ffd5347dc43980180568abcb723f` |

## Debug worker

The [startup and publication fixes](local-089b679d.md#local-regression-checks)
passed the local debug regression suite. The .NET export queue observer
first failed to load a sibling module in isolated mode. The next attempt
lacked the revision marker beside the worker. The completed check used
`python3 -B` and the selected revision. The separate atomic download
clock check also passed.

| Private record | SHA-256 |
| --- | --- |
| Debug checksums | `f1198ba1702dfae9988dbac7c954700484437b09fa44589e3832a4aa6c1f6eda` |
| Queue | `755b29f78123f467d9c416574d51e3da3e9e979d5ca90d088d91b872f9300151` |
| Atomic clock | `9c76e12edd65c516e34ff91105957663cab3945630be8b64c83e83c9aa81c39f` |

## Linux x64 worker

The editor and worker in the extracted TAR matched the compiler
receipt and both build outputs byte for byte. All seven entries
in the inner checksum list verified.

In both private startup trials the observer saw `snapshot.partial`
and moved both SQLite companions. The new scan failed and a separate
description refused the incomplete database. Restoring both originals
recovered the saved clock. The next checkpoint found one unchanged file
and the peer still counted just the initial upload.

The [download publication cases](../../tools/rust-qa/prototype/README.md#edits-during-download-publication)
matched the debug worker. The edit before the initial mapping and the
later edit each uploaded once. An unchanged file uploaded nothing.
A replacement failed without a mapping.

All 19 [shutdown cases](../../tools/rust-qa/prototype/README.md#sqlite-files-at-watcher-shutdown)
and ten [export cases](../../tools/rust-qa/prototype/worker_wal_export.py)
matched the debug case arrays. The [queue test](../../tools/rust-qa/prototype/dotnet_export_queue.py)
refused export with unfinished work. The server returned 503 and then
201. A restart found one unchanged file. In the [atomic download test](../../tools/rust-qa/prototype/download_clock.py)
a synthetic schema marker prevented the initial mapping. After recovery,
the quiet restart reported two unchanged files and no transfers or errors.

| Private record | SHA-256 |
| --- | --- |
| Portable TAR | `d0cf98ab71f97e07f459ae468bb40c3b5d450e7dd5558a7c4bca0782cef2a75c` |
| Compiler | `906bdf3c595777eb261dae813974e3267267c4d9dba23ea5cc11fefdac1fa9c3` |
| Editor | `957f39d6d47dd308944c7e75001b80199818aa41cdbf4c1dc250718ceef636b8` |
| Worker | `ac551744770fa029bd0a4efea8f736b8d3e1040a8f41292f7a116c2e5ff34257` |
| Two startups | `7cd77fc7c3ae983793a7b3505e1594dff279a71bc647bd499b54f225125c440a` |
| Download publication | `7a61709b9ecca197a9403b50abee8e42a60af349fc052ed1cd5608d9e2ad38f0` |
| Shutdown | `3e9a556fa92de3774ca87c1056ac38f5e7cb50abc30c193ee5bbf2786431fc71` |
| Export | `bb87b71aa3722db4ac0e53f8812a12ab48134b3d75ed4b5caabb84c9edfb6285` |
| Queue | `9ae1f30fb1f1b9e1a66f98ed8ec089c0223b3af9bf5430eb3c4a4a5ec386c7c7` |
| Atomic clock | `309f2d34c74a6bf3eb9fc3fe2bf46a441ec848168da5f829920552c68bec41a6` |
| Checksums | `57826100a7807d9989d02ee51e604bd828be1ae9e32c7b4305388d7a94f58a14` |

### Edits with unchanged metadata

An independent review traced [publication](../../rust/apps/immich-folder-watch/src/upload_worker/reconcile.rs)
from the private file through the rename and identity check. The first
four download cases above varied both size and modification time. Six
further Linux cases edited the same inode. Each edit ran once after
the initial scan and once at the observer's directory sync before
the first mapping. Both follow-up scans used fresh workers.

| Local edit | First restart | Second restart |
| --- | --- | --- |
| Longer content, original modification time | One upload of the edited bytes | Unchanged |
| Different content of the same length, new modification time | One upload of the edited bytes | Unchanged |
| Different content of the same length, original modification time | Unchanged | Unchanged |

The last pair left the edit on disk and kept the original on the
server and in the database. The [3.0.4 comparison](../../tools/rust-qa/prototype/dotnet/OverlapReference.cs)
used the same two equal-length edits after its own completed download.
It also kept the original mapping when both fields matched and uploaded
once when only the time changed. The Rust worker wrote only the test
configuration for those two .NET cases. The [.NET fingerprint](../../src/ImmichFolderWatch.Core/Services/FolderWatchWorker.cs)
and [Rust comparison](../../rust/apps/immich-folder-watch/src/upload_worker/overlapping_uploads.rs)
use length and modification time for this fast path. Preserving both
can leave a different local file unsynchronized. This observation
concerns ordinary sync scans with local deletion disabled. Pending
uploadNew work, interrupted date repairs and [NTFS write exclusion](#server-core-on-ntfs)
have separate checks.

| Private results | SHA-256 |
| --- | --- |
| Four single-field edits | `3654d2fd64dff76d119a2822e41959086e167c5a90ce285097f76210b76e9827` |
| Two restored timestamps | `a9c549010b76891b7850ab36b88bbff269e4ad94681b95647ad544c81543a006` |
| Two .NET controls | `fa025b9579c86f50129339db8270004228d30a2bdf40ca2e9c1f64971a4ab192` |

Two runs of the [maintained comparison](../../tools/rust-qa/prototype/README.md#edits-during-download-publication)
reproduced the four original cases byte for byte. With `--metadata`,
all six observations matched the individual controls above. The
input list has SHA-256
`f01210c801b74a67a9ae299e8c718e10d0f9c53fc3c5cac43459c36dae056301`.
Both additional reports have SHA-256
`b7c62275ece5bbc64174e2e6a46860d6342a7ae76d9eb3b25a5b421846fd5127`.

### Startup before snapshot publication

Run the [new observer](../../tools/rust-qa/prototype/README.md#sqlite-files-during-startup-backup)
against each original worker. The private comparison above recorded
the filenames. An intermediate observer required the partial file.
Independent review found a brief interval when both names exist.
The final observer checks for the partial file and absence of the
published snapshot after suspending the worker.

At `089b679d` the scan failed but left no recovery marker. At
`1e7ddbf0` three runs of two profiles each passed and produced
identical reports. Each refused the read until both original files
were restored. All 19 shutdown results remained byte-identical.
Combining the startup and shutdown flags failed with exit 2 as expected.

| Private record | SHA-256 |
| --- | --- |
| Observer | `91407e183d38c4b728477a9895dd908caab87d61c04c4d2a6ce12883ca520ae5` |
| Earlier failure | `df091f33201b7797db89acd5ac4d91290594be6ae91436e72677d490c3614d5c` |
| Two fresh startups | `f3089291b384cbe82e045dc7f3b94368211f85014a6850d68771fb2abb25a9e2` |
| Checksums | `594caadff8704fecf1459d8b8d643df803421055ed0a6eb37e9db22574ff4a75` |

## Linux x64 package

The Flatpak build receipt identifies the [original TAR](#linux-x64-worker)
and the two compiled executables. All 20 native input hashes matched.
The first readback checked the 486 source files, five font matches,
the notice ZIP and its SPDX document. The installation tests below
are separate from this check.

| Private record | SHA-256 |
| --- | --- |
| Flatpak | `fffe638f8319119c3559cbbd78a5cc1cdf2ac0b04f9c33cf2157eb34964e5faf` |
| Build receipt | `e8e9f0e226cddcb8226bc686e7c361250bcaf9d345b3574fa752841d4c00deae` |
| OSTree commit | `165252664ca1c80fcb99f8f404d53d8ac1133c9bc759f55f996bcd44a12bd8ab` |
| Notice ZIP | `01e8bf8ac88711c4fd0f51fa064e2b50822ea95aa8e6ddab49ccdfc960fc3b12` |
| SPDX document | `6fc3d461f33cc9892635bfe665059d7debfd8d0e8c05f2e86414e9428465dbbe` |
| Audit | `118e3b2160794e58f0479c8f71e27a386b506cf57e7bcad1154645020f8418fe` |
| Native inputs | `19f1019c4cc132110a2a0284f91c6c74b1b77aa6ac6b6b83950dcf4c09f71cf1` |

### GNOME tray and menu

The tray refused a restart with the original SQLite companions
missing. One watcher started and stopped. The photo uploaded once.
After restoring the originals the next scan found one unchanged file.

GNOME Shell 51.2 registered the export watch and updated its application
grid in the same process. The [live menu trial](../../tools/rust-qa/prototype/flatpak/README.md#open-the-installed-app-from-the-gnome-grid-and-repair-it)
activated the installed app before and after repair. In each session
a second activation retained the same editor and worker. The peer
accepted one transfer. The app disappeared on removal and its profile
survived. The test invoked the mapped icon's action. It covered neither
a physical click nor a display manager login.

| Private record | SHA-256 |
| --- | --- |
| Tray result | `a39374f3fb19bdb8802609dd5bf9898b80e2b577b5cfe849130f5d0a52888dce` |
| Tray readback | `1c97b7e8d1640a649538e3fcf58e663737eb9b61702e2425e21f7c1d33673bc7` |
| Menu inputs | `c0cf755f47faf840b36c6adf2a3d893adad2e81b43a8f0e5cb723c36a07fb6f3` |
| Menu result | `85a022ef7012d3c4ed02ef94f4af70e36b1d71b4527e5fb47a48657d8c6261ad` |
| Menu readback | `1377e2533c7aaa6e1b7e394d9f98d7e52851633e12e834c4053a2d21f1a214e5` |

### Fedora guest preparation

The [menu preflight](../../tools/rust-qa/prototype/flatpak/menu-guest/README.md#private-x64-packages)
bound the 15 drivers and live inputs to the new build. The signed
Fedora Cloud base verified. All 46,067 filesystem entries in
`media-09` matched. The two [login preflights](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#private-x64-packages)
checked the Workstation image, boot files and runtime exports.
Both selected a 2,048 MiB store. The ordinary and interrupted
upload projections were 6,001,968,116 and 6,002,098,829 bytes.
All three preflights report `verified: false`. They establish
preparation only.

The first package test required its missing private login directory.
The separate checkout also lacked the reference archives. Supplying
the original archives read-only still left no working directory for
the signature check and six additional historical packages were missing.
With temporary storage and all six extra archives mounted read-only
at their original paths, 32 menu, 39 login and 22 logout tests passed.

| Private record | SHA-256 |
| --- | --- |
| Menu inputs list | `4522e07d64be2e0e56a9ee1526aa38e87085fec2b88b728efbf039b67da93506` |
| Menu preparation | `52b6f3c9a3005162361944d7e43f4f61172ab0281ee003f9f8690c7e59f566a9` |
| Login inputs list | `9dac4a7131aa1a1ec73bf2d660c016c930523fa1232dbbd0b4365a93396868c4` |
| Login preparation | `2498a0ee06498609c6259471f428e5a9743007bbfa013fb1b95ae46f93a245d7` |
| Logout inputs list | `0202b8b9ccd42fcb2cdcd156b42dca6f81e2fe21faac8859596c4458b08830b3` |
| Logout preparation | `d24d37dfad19392652c3bc34d3688396a14ef7ae36fd117f20d004f2b633ba52` |

## Experimental Linux ARM64 package

Ubuntu's importer again printed the [three GLib and OSTree assertions](local-45924d7e.md#experimental-linux-arm64-package).
Fedora and the emulated Debian environment imported the same bundle
without diagnostics. Both comparisons matched all 16 files, the
notice inventory, SPDX document and OSTree commit. The audit,
readback and strict comparison error logs were empty. This covers
the experimental build. No ARM64 application ran.

| Package or comparison | SHA-256 |
| --- | --- |
| Portable TAR | `39b35bc915a7f9a89ec27f86f5e0af71fd5b143f2d45d27b8adae8b7972efdd9` |
| Flatpak | `55d589000ccadf888db22f11fa711747f63320585c194f52d51e584808c29305` |
| Flatpak commit | `318691344ab4b86558b3a7021049739290982571ee54ce07c24ebc23bb1c242f` |
| SPDX document | `8a22574d264bc13602229e23e980bfbeb31efe36638621df05093d0fb163a14d` |
| Verification manifest | `62e37ebb2457c52b9f685551623021305cea6085961400e1b95412a08e373564` |
| Audit | `79a0f08edd1895e85f72cd5b6632d481ed3c9cd8a070cb7f2bd454016f41fefc` |
| Readback | `320789d236e52e2bf23e69154899156c1c116508e30c9236ca7fd771871bacfd` |
| Strict comparison | `b25bb7070bd1427e0762a7db0ac86c97bde4073697783d52e6f21833be5fe3a7` |

## Windows portable packages

Both Windows targets produced identical ZIPs on two assemblies
from the same compiler outputs. Each archive passed a separate
readback at version `0.2.2827`. The eleven members include the
notice ZIP with 1,649 entries on x64 and 1,645 on experimental
ARM64. Both embedded SPDX documents matched their receipts.
These Linux cross-builds use reconstructed starter metadata.

| Private record | SHA-256 |
| --- | --- |
| x64 portable ZIP | `57bf71a3733bf67fef5973afab5f59e0e266af61a06b50687ae631a684d06f0d` |
| x64 editor | `995ad0a1d0c52ee1dfd0616e1dc18fd497ca543ec138628b9e91c325abf99a1c` |
| x64 worker | `f560da9032e74febe2c3593f6a8f9f296f37f25a76e9c81a2f3dc41872438b43` |
| x64 editor compiler record | `6da38bfcf5d4d999c41bf842f41f11be5ab89549f2eaa7bde686b8fd8bab5cd3` |
| x64 receipt | `13428de477f154aa546da9e7cf51c59bb50ec73a646c20e96f3e7ee19be20912` |
| x64 portable check | `f2219c41b69cdc6e39d6275dcdaa58f5b7513029715d3b074d13211c04e89c9b` |
| x64 notice ZIP | `6d11b8a87a1d39fa5818c3f091a516d9be6a2e0da3dca8e066e19b9f1198ad9e` |
| x64 SPDX document | `d2d5da787a3efa6c693293d7b71a127db41c248d1367b80437e2aaa695fa0cc3` |
| ARM64 portable ZIP | `0f53c5a314548843d3d85cd6858de21a542d850f493528f9c0bea3cfba6bb02b` |
| ARM64 portable check | `fa35abdbbd5ebd12d1a2ac8c0530dbbe8f14e804978a01c1dbd99fb7f99ceb46` |
| ARM64 notice ZIP | `2605167d64c4d02401766c51a0c3bb91f07073ae20106f626cbcbe225ab92ce5` |
| ARM64 SPDX document | `8cf6297804a09dcd3f99ae401827e096c5ed5001c5909bcf7d0fc481b3fbdfe5` |

### Installer preparation

The Linux preflight checked both Windows recipes against the
portable archives. All 48 tests passed and the reader rejected
four altered receipts. The x64 database and cabinet controls
come from an earlier authenticated package. A second read
verified the same report. The [operator prerequisites](microsoft-operator-e2845a6c.md#local-compiler-media-and-build-tools-2026)
remain open. Neither MSI was built or installed.

The paired desktop preflight checked both x64 archives, the
Windows receipt, Python ZIP and evaluation ISO. The five observer
tests passed. The separate NTFS handover input check matched
the original shipping files. These checks started no guest.

| Private record | SHA-256 |
| --- | --- |
| MSI inputs | `1a1c8d736592ceda3b87c2c14ba8fe6323ef06d04e560d6113d7906bc31272f1` |
| Observer list | `76a3a3adbf8d27d0e33f9eac78db03f0f9f4c3dd0761ba28a592f9e5c3077ccf` |
| MSI preflight | `db7e991f7185fc22fcd123075d7313136f567a0ec1ca9fe22e3645b8a56023f3` |
| Paired desktop inputs | `b8b07c32ae8e87909758663792f39358d73d1206c112aeb8756e15b1459f62d2` |
| NTFS inputs | `4a5e11faabb51f962c2290917a49c95887dbe73405f01ae994f157f360ed124b` |

## Linux x64 return to .NET

The [freelist cases](../../tools/rust-qa/prototype/shipping-handover/large-import-return.md)
checked replacement at the exact boundary and 100 ns later.
Each sent one body. Restart found one unchanged file. In the
[populated return](../../tools/rust-qa/prototype/shipping-handover/large_populated_return.md)
the database held 282,521,600 bytes and the committed WAL held
20,632 bytes. Rust retained row 320001 through its single upload.
The donor and the initial backup survived. The .NET 10.0.12
reader verified the two clocks and 320,000 historical points in
40 batches. Independent reconstruction matched the row identities
and 143,680,000 text bytes. The process group reached 1,490 MiB
with no swap or out-of-memory event. All 518 checksums passed again.

The [HTTPS comparison](../../tools/rust-qa/prototype/https_upload_reference.py)
used the shipping 3.0.4 assemblies. The check covered 266 files
and 167 SDK references. Both clients rejected the wrong address
after one ClientHello without an HTTP request, upload or stored
mapping. With the matching address each uploaded the photo once,
listed albums and added the asset to the parent album using TLS 1.3.
All twelve evidence files passed a second read.

The three writable GNOME handovers have separate prepared inputs.
The preflight matched 2,487 source files, two original 3.0.4 files,
the runtime metadata and 20 package hashes. See the [three desktop results](#writable-handovers-on-gnome)
for the subsequent writes.

| Private record | SHA-256 |
| --- | --- |
| Exact time | `34e9431f1c909c8308e21533c66836b90e0abce3b8d3b6731198db82457b3e0e` |
| One tick later | `d95df4ec665a9d5ccc41d6c099f7652301ab1ca38b77542699210a54f6ad3455` |
| Populated return | `cbeb080d0a2ec759d1003582da982d17b1d98990b732ebdc2117a29bd86a98e5` |
| Reconstructed history | `1ad2c3b6b64321da9172faa2ec22b06ac5203bb5eff0f97384a4050240e77110` |
| Three returns | `0ab5bce89fe3ab336d309966539ae4a7d9eaa0466bdd66c133b50665ebbc5202` |
| HTTPS result | `c65dbfde25114e7d18fb6796d308bfeee7e71a2701f57105c68372acaf74f802` |
| HTTPS manifest | `076e4cd2468c0d504036e746b23c89450bd9a6c1ac8b833788b1e9d0e146a484` |
| Desktop handover inputs | `4af90cad2cb94aecca10f3aef9c4465ba57110a413f05b9d34e86fc20508985b` |

## Offline Linux x64 reconstruction

The separate offline build reproduced the Git project pack and used
486 inputs. All twelve comparisons and the fifteen profile comparisons
matched. Both groups include `inventory.json`, giving 26 distinct files.
The import control independently checked four Microsoft imports.
A controlled XML edit changed both relinked images. The reader located
the marker in each image and matched 290 editor compiler units and
286 Job Notebook units. Neither modified image ran.

| Comparison | SHA-256 |
| --- | --- |
| Repeat comparison | `00cec8cc0b48f7cd20979b8b772ccc80fd6300faaedf9a2f782e7ec6e71f7dde` |
| Relink report | `d4bc1c6909455b0a84a93c0857f06d7b7f7adab6d8e10aa728f770e032782cfa` |
| Import comparison | `7ebfa2d80f8b58ab6488aaad6d4d43632342e9d588998d6e3a38d72f620e1c14` |
| Relinked editor | `048b851830e79aef8aace5262d0250894beae7baa4f1d49eb66bf01e6efa97fb` |
| Relinked Notebook | `004b0a19c60b9d90ecc25096582d59d40cc6f674560abf31ecd6c733befb1923` |

## Linux x64 resource comparison inputs

The [comparison reader](../../tools/rust-qa/performance/product/README.md#private-x64-packages)
refused the new receipt until its digest and corresponding Git
revision were added. Fourteen tests passed. The preflight checked
the original 3.0.4 Flatpak and commit signature digest, runtime
deployments, candidate and two render probes. The reference commit
was `abeebe13b83cc4b8246fb4a8715daddce7f3dd4bf52861ae4ca33b06755104da`.

### GNOME resource measurements

The portable pair completed 24 Close and Open cycles, including
12 rapid cycles, then quit normally. Both installed render probes
passed. GNOME Shell 51.2 ran the installed pair under Xwayland at
1280 × 900. No other guest or build ran during the comparison.
The 3.0.4 reference ran first. Each product ran three trials with
two recursive uploadNew scans per trial over 100,000 synthetic JPEGs
on tmpfs. The frame observer ran separately.

| Metric | .NET 3.0.4 | Rust | Limit |
| --- | ---: | ---: | ---: |
| Median startup (ms) | 1076.448 | 287.882 | 1291.739 |
| Visible median RSS (MiB) | 229.875 | 140.680 | 252.863 |
| Hidden median RSS (MiB) | 231.238 | 140.680 | 254.362 |
| Visible CPU (% of one core) | 0.667 | 0.133 | 1.667 |
| Hidden CPU (% of one core) | 0.800 | 0.067 | 1.800 |
| Close during scan, p95 (ms) | 10.911 | 13.376 | 20.911 |
| Open during scan, p95 (ms) | 19.214 | 9.580 | 29.214 |

Both programs recorded zero idle render passes and damage rectangles
per second, visible and hidden. Each of those four limits was 0.067.
Close during a scan was slower in Rust. All eleven measurements were
present and within limits. These timings apply only to Xwayland.

| Private record | SHA-256 |
| --- | --- |
| Portable cycles | `b7cc5ed671df7cd29c6bd404aa530b294183aa3a8fa5cfa28b9eff1526e1f736` |
| Render checks | `3b2d8c7203c9aae2f0cde320aefccc8e46c6f59fd1fadeb25fd435331bf19cd3` |
| Reference budget | `f56b32276dfa350ebde6ffb071ff17ad1fed03404a5e58536d3d543a6ed9c42c` |
| Comparison | `736055bf71042cbdfa74cf9992affa8e8260cb02bc3e191fd942f59f97162d4e` |
| Verified evidence list | `30369aecdc9051b45f1b39177cf025cae73d806353ba71a181083f291029a528` |

## Successive Linux profile imports

The [large return](#linux-x64-return-to-net) checked an empty repair
list. The [four-table import](../../tools/rust-qa/prototype/shipping-handover/successor_wal.py)
used a separate [synthetic donor](../../rust/tests/fixtures/legacy/linux/sqlite/sensitive.sql).
It covered four entries, two account clocks, one upload repair and
two owned albums. Each table changed twice in the WAL. After the
second change the worker refused the previous confirmation and
created no destination. The new confirmation imported all nine
rows with their original row IDs. The first Rust copy, original
database and donor companions survived unchanged. This check ends
before a .NET return or resolution of a download repair.

The [interrupted import check](../../tools/rust-qa/prototype/shipping-handover/successor_worker.py)
exercised both an in-place edit and a replacement directory.
The worker rejected failed flushes during retirement, registry
update and destination creation. All six parent directory controls
refused both attempts before a successful retry.

| Private record | SHA-256 |
| --- | --- |
| WAL import | `74ab11a93445c209d25b18ecf999984a055ee566fa2caad54ea60b5bd3054346` |
| Interrupted imports | `f70499e06b0063e42249d5d50341c8eb6772cb3549a1ad90bc6e6b67123374f8` |
| Checksums | `ca2fa5a447eeb1aa0913652728c34d826abf321ca482b3ce15d009513b1e5a26` |

## Desktop dependencies and interfaces

All eight [workspace boundary tests](../../tools/rust-qa/workspace-boundaries/test_boundaries.py)
passed. The Linux x64 [native graph](../../tools/rust-qa/workspace-boundaries/check.py)
covered eight workspace roots. The worker selected 149 packages
and 328 edges without a renderer dependency. The graph report
SHA-256 was `1754833dfdfdb555468ba99755cc606b14c53a597e0a57a2b9eff72cea9bfc25`.

The independent review also covered the [editor](../../rust/desktop/Cargo.toml)
and [Job Notebook](../../tools/rust-qa/desktop-consumer/Cargo.toml).
It found no product dependency in the shared lifecycle, platform log,
tray or filesystem crates. All 369 external Notebook lock identities
also occur in the editor lock. Linux compiler receipts selected
235 Notebook packages and 237 editor packages. Notebook added no
external features when compared by package name and version.
The independent check matched all 35 Notebook and shared source
inputs. The Windows x64 GNU LLVM receipts covered 142 editor
packages and 148 worker packages.

The [transport contract](../../rust/crates/ifw-immich/src/access/connection.rs),
[controller](../../rust/desktop/src/controller.rs) and [platform interface](../../rust/desktop/src/platform.rs)
use no egui types. The Linux appearance style belongs to the
presentation layer. The [worker](../../rust/apps/immich-folder-watch/src/upload_worker.rs)
still assembles concrete HTTP, watcher and persistence adapters.
Job Notebook uses its [own profile](../../tools/rust-qa/desktop-consumer/src/profile.rs)
and a bounded [background queue](../../tools/rust-qa/desktop-consumer/src/worker.rs).
Check the two applications together on each x64 desktop.

## SQLite and YAML compatibility on Linux

The CLI comparison used import, describe and scan on seven profile
variants in each of three journal states. The 63 cases included
42 expected refusals. The independent database reader checked
139 snapshots. Ten changes confined to the shared memory file
matched a separate SQLite read. Both comparisons of the verified
results agreed. Unknown YAML fields in the extension case survived
in the two original backups after a settings change.

### Four tables read by .NET

Two separate trials repeated the [WAL import](#successive-linux-profile-imports)
with the pinned Linux worker. One used the staged database and
original fixture. The second moved the synthetic tombstone expiry
to 2099 and used an empty uploadAll source on a third account.
Its ordinary `export-for-dotnet` output matched the export seal.
The donor and previous Rust copy survived in both trials.

The .NET 10.0.12 [reader](../../tools/rust-qa/storage/dotnet/ProductSourceReads.cs)
checked the settings, ten source queries and both account clocks
on copies. The repair lists contained one full upload repair and
zero records respectively. The separate [album check](../../tools/rust-qa/storage/dotnet/ProductStartup.cs)
added exactly two control mappings on another copy. It read
`album-exact-id` and `album-2`. Two storage starts revoked only
the active account's rights, retained the other album and clock,
and expired only the original due tombstone. All rows and row IDs
matched their expected values. An independent review checked both
reports. These are storage tests with synthetic WAL commits.
They do not start a .NET desktop.

| Private record | SHA-256 |
| --- | --- |
| Schema checksums | `c9ede07c8c94eb8d18183200c2456a937f472af227fe226e058c170b2c04c014` |
| Schema comparison | `370cc98219a4b5ffc783be1b666b0c224a380322f9970fd27cfb078e45d4eb24` |
| Shared memory control | `79849094927bba1c6c7e2acf0874a0663cd24b606b7591c01fd228e14ce14537` |
| Four-table reader inputs | `123fb529a28a6c685174f6af0e40762158288ea7c1e98a2b8196d4842cd4abe2` |
| Staged readback | `335a1d11a61d89d7eceb7b1dc8bc75ce3ce7b1b0c559318b686285801bddab5a` |
| Export readback | `76bac885a28fd820a200c3b1cfa71addb64c157c875f1bd5fb2bbd62a0b2e348` |

### Interrupted download date repair

The [ordinary worker](../../tools/rust-qa/prototype/README.md#interrupted-download-date-repair)
committed a download repair before the observer stopped the scan
after the file time changed. The stopped copy still held the old
mapping. Independent review of the first observation identified
missing readbacks of the saved selections. The updated observer
checked every saved selection in a new process and compared the
full journal entry, inode and bytes before resuming.

Two fresh runs produced identical reports. One profile resumed
immediately. The other retained its pending repair through four
successive changes to the directory filter, album, filename filter
and extensions. Restoring the selection completed the repair.
Each profile had one original download, no upload, the same account
clock and no pending repair on either final scan. This covers
Linux process termination during a date correction. NTFS, sudden
power loss and the .NET desktop are separate trials.

| Private record | SHA-256 |
| --- | --- |
| Observer | `828de6444138ba8f7f91b588c1ccc74bdbd5fe4cbd53f634026fdbb3872bb8d8` |
| Input list | `2a159b1e0ce81d106de59c7cfa0b4d734a4f56796e40a69f1dfec80d6d5e9a2b` |
| Repeated report | `94c48a29e817f591c7f43da8efa12ed8652f88196715ce06461e261879cdf66f` |

### Changes while a date repair is pending

The Linux observer stopped the scan after changing the local file
time. Before restarting, it changed one byte of the 16 MiB file
without changing its length. It tested both the original inode and
a replacement. Each variant ran once with the old file time and once
with the time requested by the pending repair.

When size and time still matched the old row, two consecutive scans
refused the changed content. The [repair digest](../../rust/apps/immich-folder-watch/src/upload_worker/repairs.rs)
detected the difference. The repair, old row and edited bytes survived.
A second set of four fresh profiles repeated the checks. After each
pair of refusals the observer moved the modification time forward to
one minute after the repair target. The two cases already at the target
needed no intervention. All four then uploaded the edited file once
and cleared the repair. The following scan found one unchanged file.
The new mapping pointed to the edited bytes, the original remote
asset remained intact and there was no removal or second download.

| Private record | SHA-256 |
| --- | --- |
| First observation | `7cddc4564bc3892cdac361369b36b35eae70907bc15e373f3782f7fd43ea75ba` |
| Recovery inputs | `60e50529fd00b88f093f00d905b097330ca0a04e95dd7c1a37be81d7908026ad` |
| Recovery | `1dfaa6643a915ee69b2a0d50e998f29bbcf40cd83ef69b0c6cba4f766e4e10e3` |

The [maintained observer](../../tools/rust-qa/prototype/README.md#interrupted-download-date-repair)
now repeats these four cases with `--edits`. Its input list has SHA-256
`81c60f24baef114758fce309af6d08ca51a36dea43cd7a53d78b804591f8fcf0`.
Both runs matched the original two-case report above and produced the
same four-case report with SHA-256
`29d0fc8a58b271cb0a47a1ddbefea34d7a1ccc7c8491f41996bcb46cd90390ce`.

### Native YAML comparison

The [offline driver](../../tools/rust-qa/yaml/run.py) completed all
13 steps on Linux x64. The reference exported 122 cases, ten
corpus assertions and the Unicode casing data. Rust passed 522
differential assertions, including 366 byte comparisons. The
.NET 10.0.12 reader passed 296 assertions on the original and
changed YAML. A second check verified 138 source files and
430 evidence files. The 30 pinned input archives matched.
This covers serialization and reading separately from installed
desktop use.

| Private record | SHA-256 |
| --- | --- |
| YAML receipt | `32687f7a918bdb92b6b0338b2bed2ed570c04095887070569bc1e79eab0a94eb` |
| YAML result | `bac829b6f36055ba3b976e754871983ebda3c728d7a04b656844c7bf1084cc78` |

## Job Notebook on GNOME

The first group of 67 GNOME trials included [Job Notebook](../../tools/rust-qa/desktop-consumer/README.md)
alongside the ordinary product on GNOME Shell 51.2 and Wayland.
The three executable digests matched their portable images. The
observer used a private StatusNotifierWatcher peer. The test switched
watcher owners and saved the long batch setting through AT-SPI.
Both hidden jobs completed 40 batches with sum of squares 22,140.
The two starts and stops appeared in the log. Secondary activation
selected the Notebook profile and quitting it left the product running.
The Windows compiler receipt and native x64 trial remain open.
A separate search of 74 ZIPs and 36 extracted copies found no matching
Windows x64 Notebook. The latest local x64 receipts at `d20952e9`
predate the 46 lines added to [the Windows filesystem library](../../rust/crates/safe-fs/src/windows.rs)
in `5076c06d`. The [guest installer](../../tools/rust-qa/windows-local/desktop-connection/install.py)
requires a Notebook built for the same revision as the product. The
device recovery fixtures exercise the editor alone.

| Private record | SHA-256 |
| --- | --- |
| Notebook inputs | `41b5e0db89b69dce4e9a860f7ca16d081872a3eb10366c32999580483a5ddaba` |
| Notebook result | `1b18f637d5609405da2e54096b5b93bbb50993f7c70c0d0636947a653d50e648` |
| First group | `f829fb1a31e3e5a69e473acb907770d729e23a60e5f3654434135f68830c802a` |

## Power loss test preparation

The [Linux preparation](../../tools/rust-qa/prototype/shipping-handover/README.md)
verified the signed Noble image, 23 packages and the synthetic donor.
The [Windows check](../../tools/rust-qa/windows-local/desktop-connection/powercut/README.md)
matched direct and buffered reads of the original evaluation ISO.
The historical Btrfs count stayed at 725 with the other four counters
at zero. Seven stopped-profile tests, seven reserve tests and twenty
Windows observer tests passed. No guest ran in these preparations.
Both scenarios on each filesystem require fresh boots.

| Input manifest | SHA-256 |
| --- | --- |
| Linux ext4 | `b1cc53d5e102c2543ffde3814c358b2c6bcbe1a342d6d414ff0cb476d29870b3` |
| Windows NTFS | `e070e7f4ebcd2aee47251d4b1cb9be7ccb4fefd7a99704680418e907616787b7` |

### Power loss on ext4

Two successive 1536 MiB guests used four ext4 volumes and six distinct
boots. Each lost power immediately after acknowledgement of the import.
The .NET donor and its existing mapping survived. The second cut came
after upload acknowledgement in one guest and after the origin accepted
the upload but withheld the reply in the other. In the latter case the
old row was present before retry. The origin received two identical
bodies, stored one new asset and returned its ID in the duplicate reply.
Both trials recovered the transfer clock and two unchanged files with
no further upload. Two offline verifications produced identical logs.

| Private record | SHA-256 |
| --- | --- |
| Acknowledged | `3d337553c82d53bbbf240153b575f6fa9184569a8aa3775b593bf56620e8f9c2` |
| Reply withheld | `d57a9b19295ecdcfd25f94debff6f2f8bd2af689c8fdc50d611b28322f6b04e3` |
| Combined verification | `539b513665243c7d658bb4c5daff4cc6f2420147b3f6865ddfdfc9eea7fcb52b` |
| Each replay log | `6b34c7366c39b40edfe959590855098a7359efbccd5f5990a8a333c27a12a8b5` |

### Windows checkpoint recovery on NTFS

A fresh offline Windows x64 guest used a 3072 MiB fixed allocation
and a new encrypted disk for four boots. Power was cut 27.808 ms
after observing the import acknowledgement and 16.908 ms after
observing the upload and checkpoint acknowledgement. The disk
reported 319 and 413 flush operations respectively. On the final
boot the operator selected Continue in Windows Recovery.

The verifier matched the original donor, NTFS file identities, import
receipt, configuration and database checkpoint hashes. One new asset
was uploaded. Both recovery scans reported two unchanged files, no
pending work, errors or further transfers and the original transfer
time. The visible editor quit with exit code zero. The guest shut
down normally and the supervisor removed the scratch area, encrypted
disk and key. Offline verification reproduced the original result.
The [earlier failed checkpoint](local-d20952e9.md#windows-power-loss)
remains a separate observation.

| Private record | SHA-256 |
| --- | --- |
| Installation and cleanup | `c49bb0c84233fd36d6525aa7906684062ca951a9e580c42364f047d106e79c06` |
| Recovery | `174be97c61baadf8e905475993ed8edeacda94c79eee0bd7d6d8993f7df083bc` |
| Verification | `8e195219aa0d69dd2a9426b824d62ede57f39968e824a6c9a93ddbd2e77f1fe6` |

### Windows recovery before the upload reply

A second isolated 3072 MiB Windows guest completed three boots on a
new encrypted disk. The host retained the complete first upload and
withheld the response. The cut followed the observation by 20.532 ms.
The disk reported 377 flush operations.

The host received two complete bodies, created one asset and returned
one duplicate response with the same ID. It received no later upload
request. The subsequent two scans each reported two unchanged files,
the same transfer time, zero errors and no pending work. The editor
quit normally. Shutdown, disk and key disposal and scratch removal
passed. A second verification reproduced the original result.

| Private record | SHA-256 |
| --- | --- |
| Installation and cleanup | `f886f1c7560bba33568d6c38d611013041d5de0160036608d97944892b000cd0` |
| Recovery | `f6765effda33c996193d0db5e303c9c133d3798337ce697f6389fd3a4ff07a60` |
| Verification | `c3a808683e7c3162ce2abf12d571775877a7c06c5b7768e3764012abc998c760` |

## Native storage comparison on Linux

The [offline comparison](../../tools/rust-qa/storage/evidence.py)
checked the selected .NET source files against `19dcbaf6` and
used freshly built readers on .NET 10.0.12. The C# reader passed
40 assertions. The native insert and C# update checks covered both
case-sensitive and case-insensitive stored keys. Each exchange for
download, upload, deletion and repair matched its returned database
and product backup. Recovery included four generations, 14 refusals,
four stale approvals and four invalid configurations.

Rechecking the receipt verified 31 steps, 542 source files and
2,756 evidence files. These comparisons use the test assemblies.
The [3.0.4 package checks](#linux-x64-return-to-net) use the
released libraries separately.

| Record | SHA-256 |
| --- | --- |
| Storage receipt | `2d0bb6f4384275c997421a4f404764458d6cd9c80a52f899b166c4f7e749ab10` |
| Result | `155705ba702b3020ad20c499865917aa55e2dc481d4005d6df82b9f81fae151d` |

## Download repair returned to .NET

Two Linux x64 runs repeated the [interruption](#interrupted-download-date-repair)
after Rust applied the remote time to one synthetic download.
Both retained one direction-1 entry. Each run checked 459 inputs
and the original Core, Immich and SQLite assemblies against the signed
3.0.4 package. A separate QA host started the released worker twice
on a writable copy of each export.

* With the file excluded after interruption, the Rust export still
  contained the repair. The first .NET start completed it despite
  the exclusion. The second reported no repair.
* With the selection unchanged, the Rust export completed the repair.
  Neither .NET start reported a repair.

Before each first HTTP response the database already matched the
corrected write time with no pending repair. The four clean stops
preserved the expected rows and identifiers, account clock, inode,
bytes and file time. Each case fetched the original once and made
no remote change. The active files, export and seal stayed unchanged
during the .NET runs. This tests a file whose time was already correct
on tmpfs. NTFS, power loss and installed desktop behavior need separate
checks.

| Result | SHA-256 |
| --- | --- |
| Excluded | `4e439d55c8cb0f5b8d23fef0baeecadea958fc05002ee035096344765ad542b0` |
| Selected | `4d51f885d00713a17aa26f5600cf15cff5cf24e253ea4a4a219967ced4e3b2d2` |

## Linux worker inventory and recovery

The packaged worker returned 80 verified reports in 17 groups with
no diagnostic entries. The separate audit matched 1,570 inputs,
1,025 observer files, all ordered start and exit records, the reports
and the 34 primary commands in their isolated Docker configuration.
The largest active database contained 320,000 mappings and occupied
259,747,840 bytes. The interrupted SQLite cases used live Linux runs
and archived NTFS controls. The latter supply no new Windows result.

Ten edit cases ran with native watches and ten with periodic checks.
The [known upload limitation](local-44fb4fa4.md#edits-after-a-successful-upload)
still applies when a later local edit preserves both size and write time.
The [download publication checks](#linux-x64-worker) test a different
window, before the first mapping is committed.

| Record | SHA-256 |
| --- | --- |
| Reports | `c312d451c769460cd5efc9f4b91f21d6dd578b240cca2723718e53d99e4aa0a1` |
| Aggregate checksums | `71314e13b8f7535da893b48d32b70a57ea38806fd0701661eb8695f63fb06d38` |
| Service log | `6d5965ba1bab7c05adce54e5ed93982ba8c31a46671c3da35b0a11307e9ffdb3` |

## Diverging upload histories on Linux

The [interrupted settings check](../../tools/rust-qa/prototype/shipping-handover/changed_donor.py)
ran before and after the settings replacement with both a YAML edit
and a WAL change. Rust and the 3.0.4 upload client each wrote a
different mapping at row ID 5 in separate copies. All four trials
refused stale consent, replaced save evidence and a watcher on the
retired copy. The chosen history reopened with five mappings,
three account rows, one repair and two owned albums. The previous
history and backups remained available.

Four fresh runs added a writable return. The observer first set the
photo known only to the retired copy aside. The next scan uploaded
the new arrival and the repeat made no transfer. ID 5 stayed in place,
the new mapping took ID 6 and all four tables and row IDs matched.
The separate .NET reader loaded the original 3.0.4 Core on .NET
10.0.12. This covers the upload client and readback. The trial does
not merge the two histories or run the .NET watcher.

| Verified report | SHA-256 |
| --- | --- |
| Interrupted save | `0bdf42f2a58ee5bce2f9cb3a34351eb9c0f949328ecf87d1048c63726beaf5f7` |
| Writable return | `b0dbde852429adda5501697f417cc8900c3cd849791286f1c9449c400d70cf8b` |

## Windows NTFS inputs

The offline check matched 35 handle tests, 16 stopped WAL tests
and seven publication restart tests to their sources. The reader
replayed the earlier controls and refused 40 invalid frames.
The three historical lists and source checks agreed.

Two separate media checks verified the Windows package, worker,
installation medium, embedded Python and eight files per test disc.
The time cases cover both dates, modification time only and no dates.
The edit cases change size, time or both while a second download
is pending. Record an exclusive open refusal separately from a
successful edit after the first commit. This distinction matters
when comparing the [Linux publication cases](#linux-x64-worker).
No Windows process ran in these preparations.

| Input check | SHA-256 |
| --- | --- |
| Source comparison | `b62f8839a1edf6d7e3c873d36bd75175b0bbbde84eafaf173684aabca85c000f` |
| Reader controls | `914e2dc2c20b95f903cdb762505ffcadf5ab6f30ae490e69cd540c7c6a5559b5` |
| Time inputs | `2ee35a00d5989edec168f7b623d92a58441d8a7907cf538d18f8adf3549ed308` |
| Edit inputs | `ed8c10d92b4369a02b9650f8836f4e2e3cda6a3099bcb33e1a32431203ac58ff` |

## Fresh Windows desktop inputs

The [three-folder preparation](../../tools/rust-qa/windows-local/desktop-connection/README.md#portable-start-on-a-fresh-windows-desktop)
matched the original ISO digest, Python archive, portable ZIP,
repeated assembly report and portable check. The expected observer
manifest has SHA-256
`afd18b595626b5dac3555651d636ea24f4b2a23e0caeec707692556ab7a6055c`.
The reader checked 24 historical files from `d20952e9` and refused
eleven invalid controls. Repeat both launches and the system runtime
observations in a fresh guest. A desktop snapshot cannot supply this
check.

## Windows desktop inputs

The [22-case preflight](../../tools/rust-qa/windows-local/desktop-connection/README.md#additional-offline-and-immich-tests-from-a-cold-snapshot)
checked the x64 ZIP and receipt, earlier controls, in-place handover
inputs, synthetic video and local Immich images. The two diagnostic
builds produced identical executables and identical compiler receipts.
The comparison checked 162 units, 39 unchanged native objects and
43,464 archive entries. The diagnostic has three additional imports.
Use it only for the separate device recovery test.

The Linux host ran 85 tests including a PowerShell parse and mixed
revision refusals. The two additional native snapshot tests passed
on temporary Btrfs files. They checked independent copies, changed
parent refusal and cleanup. No guest ran in the preflight or these
tests.

The first version of the updated reader rejected the original
[`089b679d` sign-out](local-089b679d.md#windows-desktop-restores).
Its three package lists changed when the new pair was added. The
reader now accepts the earlier set together only for its original
revision and archive. The saved DVD inventory and original COM1 report
both passed replay. Mixed sets and reuse with `1e7ddbf0` failed as
required. This check covers one child of the earlier batch.

| Input | SHA-256 |
| --- | --- |
| Ordinary compiler receipt | `6da38bfcf5d4d999c41bf842f41f11be5ab89549f2eaa7bde686b8fd8bab5cd3` |
| Diagnostic program | `dfa8c57a096e051c39304fb72df955fc9430e43cdbaf7627ecced1dac12851ee` |
| Diagnostic compiler receipt | `4a0bca87f07fc4c9ac656cbf62ec515846e088a9a38f0d80dad9540b2b6c5dbe` |
| Diagnostic builder | `690df1c6f5031a4954f681001a8dcab7846271d109e30fa61904bc97bdb1b87a` |
| Two-build comparison | `7d6b2eaf02c0cc4b34c2cbf4601d6c2ea3716617e117003ed6f13d9a08be70d2` |

### Screen reader input

The original batch preflight could pass without the NVDA file in the
observer checkout. The new [check](../../tools/rust-qa/windows-local/desktop-connection/snapshot_batch.py)
runs only when the screen reader is selected. Its regression test
failed before the change and passed afterwards. The existing staging
and guest checks remain in place. The host rerun passed 86 tests.
The two native disk tests ran separately as described above.

The staged ten-file inventory matched, including the 69,896,584-byte
NVDA 2026.3.1 file with SHA-256
`6f80a5b0ca720a7d0d314b5be212f37388bbe81a1107ac3298c1821a1cd3f052`.
Keep the input out of Git and check it in the observer checkout used
for replay. No native speech result follows from this comparison.

## Offline Windows x64 reconstruction

The separate [Windows rebuild](../../tools/rust-qa/prototype/offline/windows/README.md#rebuild-the-llvm-mingw-applications-and-native-starter)
checked 504 local inputs and six shell recipes. The private Linux
build used an isolated workspace with no producer build tree.
The portable ZIP, portable report, notice ZIP, SPDX document and
notice inventory matched the originals. The comparison found no
differences in eleven ZIP entries, 1,649 notice entries, two
application links or four compiler files. The original and rebuilt
inventory reports have identical bytes.

These results cover a local cross-build of the portable package.
The [MSI checks](#installer-preparation), public recovery and
actual source access remain separate. The [22 Windows cases](#windows-desktop-inputs)
passed preflight again after the NVDA check was added.

| Record | SHA-256 |
| --- | --- |
| Prepared inputs | `0d4db5b3ee9be0d3dc5c12a5bb033ca0d3bbef042300bbb4f1200fe6aa0807e5` |
| Original and rebuilt inventory | `d979624859383c5df92a7d8f7f82039c123961ed26128025e7e9373c84d32f7c` |
| Comparison | `ade9d6f002fbb6504783cb764300516d4bd36fbea06833496b63048af1d946ee` |
| Verified results | `01ca5cce6fedfd1d81d37ab588bd70aa61d3e0481dab21a82bf8ed0af4e6d1dd` |

## GNOME x64 desktop results

Two reads verified the same 119 cases against the packaged editor,
worker and Flatpak. The controller completed seven groups. The
container cases used eleven Compose projects. Keep the two separate
[tray and menu checks](#gnome-tray-and-menu) outside the count.

| Group | Cases |
| --- | ---: |
| Local desktop | 67 |
| Stock portal grant | 1 |
| Locking portal grant | 1 |
| Container integration | 31 |
| Installed application | 8 |
| Desktop services | 8 |
| Signed updates and retired portal | 3 |

The installed checks included the second notification after the
five-minute interval and both writer cases. The service tests included
history and interrupted transfers. The last three cases checked
the direct and installed updates and retired portal. The verification
report has SHA-256
`1437095bba506282cd81393f92b54aed7e02490e01f9e0f2cf417ad11c20e235`.
The [Fedora login](#fedora-guest-preparation), writable desktop
handovers and [resource measurements](#linux-x64-resource-comparison-inputs)
need separate reports.

## Four portable notice inventories

The readers matched 40 inputs and verified 218 result files. Across
the four archives the comparison matched 7,159 original texts with
the preceding selection. The generated notice, manifest and SPDX
metadata were checked separately. The source review covered 2,016
files and 2,768 ranges. The compiler comparison covered 15,619 files
and eight roles. Keep the 39 duplicate warnings across 14 names with
their parent requirements.

| Archive | Cargo entries | Original texts | SPDX packages | NOASSERTION |
| --- | ---: | ---: | ---: | ---: |
| Linux x64 | 343 | 1,937 | 457 | 271 |
| Linux ARM64 | 342 | 1,934 | 456 | 270 |
| Windows x64 | 258 | 1,646 | 309 | 234 |
| Windows ARM64 | 257 | 1,642 | 306 | 231 |

Counts are per archive. The 269 Cargo records in the source worksheet
and the 1,006 NOASSERTION entries require comparison with the
[separate decisions](cargo-license-decisions.md). Byte matches,
the x64 links and the three import comparisons alone cannot close
license or distribution questions. No MSI was reviewed here.

| Record | SHA-256 |
| --- | --- |
| Input selection | `a9c63c8a53c5ebba441ab959f0ae48d5a617c55b3a51dcb22ab1f5a9160119b9` |
| Inventory report | `19e771b592fc94983d4d44a98a69d9e29a11cc90779fa4b42e1051eb5ba0be9d` |
| Verified results | `c031138c9875b4b10523904b930ab7f6b7e26cbbc520ac41ba513b249546b6ed` |

### Cargo source decisions and historical inputs

The [historical decision reader](../../tools/rust-qa/prototype/offline/cargo_license_decisions.py)
reproduced the 177-record report from the original archives. The
6,652 files and 833 ranges belong to that historical selection.

For the [ten documented exceptions](cargo-notice-review-07e3a7ef.md),
the current input comparison retained eight entries, checked the
modified libm input separately and verified the absence of
zbus-lockstep. The 34 pinned inputs include the current inventory.
A search of 347 local reports found no matching historical summary.
The [offline replay](cargo-notice-review-07e3a7ef.md#offline-replay)
then reproduced it using the original 20 package downloads and
four link and archive comparisons from GitHub. Both run listings
matched the manifest for `07e3a7ef`. Their reconstructed receipt
matched the original SHA-256
`5063c9e3576038b20f6f4248a66b76a5a8a7266ea9cebb61235c68e531c241e1`.

The file review matched on the first attempt. The isolated reader
initially lacked the Cargo cache. A second setup referred to a path
inside a source TAR as a host directory. With the four local caches
mounted read-only, all eight report hashes matched, including the
combined 261-record summary with `--review-17`. The two Linux source
ZIPs supplied identical historical inventories. All 15 selection tests
and both replay tests passed. The generator reproduced the four
original notice ZIPs byte for byte before simulating later credits.
A separate offline Flatpak replay matched all 16 expected files after
reimport of the simulated Linux x64 package. No fixture was installed.

The [regular comparison](cargo-regular-2.md) mapped the ten earlier
exceptions to eight retained entries and the two earlier exclusions.
Each retained entry matched its source, projection, notices, compiler
tree and reviewed terms in the current inventory. The empty remaining
list covers those ten entries only. The reader returned
`distributionApproved=false`.

| Report | SHA-256 |
| --- | --- |
| 177 historical records | `3adbc68ac62e24bcc5f83c46ae7650e34fe780b2502f9423e7954f442d8f5a15` |
| Current inputs | `221c6b11d7dd832ccdc30973a6fcb4269c01dfa7808b7eeb342a2d3c443df094` |
| Reproduced historical summary | `63888df8d5eff284b487ba89d4f5d1960a79a2cea6afcef76fa324e1d2b3d56d` |
| Current reconciliation | `c75cf8dd595d3c5ae7c341fb6e581f74c314b145bf055a46b88bc488873ced07` |

## Server Core on NTFS

One fresh, disconnected Windows Server 2025 x64 Core guest ran all
nine jobs as LocalService on the same NTFS volume. The serial reader
accepted 28 result rows without a retry. The supervisor recorded a
clean shutdown and removal of the temporary disk. Before cleanup the
operator checked the nine job disc digests. The later offline review
uses the retained manifests and serial stream.

* The [native tests](../../tools/rust-qa/windows-local/core-worker/README.md)
  passed all 35 handle, 16 stopped WAL and seven restart tests selected
  for this build. The selection excluded 99 other application tests.
* Five jobs exercised eleven portable cases, including connection
  history at five log levels, restart, inventory and the 512 and 513
  folder boundaries. Eight transfer groups used ten commands. The
  connection stop case appears in both protocols.
* Three date policies each completed one download without uploading it
  again. Three further cases held the second download while editing
  the first file. One changed both size and time, one kept the size,
  and one restored the original time. The first write attempt met a
  sharing violation in each case. Only the first case also observed
  the empty mapping immediately after refusal. Successful edits came
  after the first commit while the scan was still running. All three
  edits survived and uploaded once across six downloads and nine scans.
  The [Linux test](#linux-x64-worker) covers an earlier edit window.

The initial joint reader reused its historical replay flag for the
connection history list and looked for an earlier report. Renaming
the list in a separate reader preserved every assertion. Two runs
over the original evidence produced identical reports. An independent
read checked all 71 input files and compared the 14 compressed reports
with the saved transfer, date and edit records. The inner
manifest records the original reader. The separate replay manifest
covers the corrected reader and the other eight unchanged files.
Desktop, SMB and sudden power loss checks remain separate.

| Private record | SHA-256 |
| --- | --- |
| Native tests | `69a15fba1e400f2509e7699899bd3ee11609e9b8f17d41a50752f2b60fa3d994` |
| Transfer groups | `7729ca36f25d8ea77c0859c5e07605c1ec42614da8051c3773fe0bad47e03d9b` |
| Date policies | `d76a0e46b02505e3ffed8699fd4a621883419c41dc35b0d85aa5496b5d33775a` |
| Local edits | `96bea11ce8739ca16a9b9a9a37dbc48ec547bbebf12a6dbaccc584aa9ad45c74` |
| Serial capture | `30e7cce2fc009a3281d89ac2f531180991799e189ef934e9bb6a11ccbc1b9995` |
| Replay manifest | `b1e6c0a36f39f4a5ed311808cba4fbf55f04c7beef4801a9eda716c24705ff34` |
| Joint reader | `06c4ce608ee072efc64e69e57ecaac00c6b9cf46bc595d8790a1cdbcc5590d73` |
| Joint report | `bfe92d732e8293a0a5bfe1cd7f5e9ffb9c6f2fe5ee831b5ba82051264b4b6cbe` |

## Writable handovers on GNOME

Three private GNOME Shell 51.2 trials used the original shipping
application and the current Linux build. The import accepted an
identical repeat, refused a second copy, recovered an interrupted
rename and preserved an occupied destination. The shipping application
reopened both mappings. In the installed Wayland trial the mapping
count rose from one to two to three. The copy refusal preserved the
donor and both English and German guidance passed.

The same-profile return contained both original IDs. Omitting its
16,512-byte WAL in a separate control left only the shipping ID.
Two readings agreed on the three results. The combined report has
SHA-256 `25a8d1b2e0267b858f5b45e3b1938d078550437b9bf2c1211f08de638b8ce0b6`.

## Independent migration review

The reviewer matched 28 C# and Rust files to the product revision
and 15 evidence hashes to the local record at `a646aa58`.
The four SQLite table definitions and partial asset index agreed
after normalization. The reviewed Linux exchanges showed no further
blocking discrepancy. The source review explains three limits on
what survives a round trip.

* Both writers revoke active album ownership at ordinary startup.
  A stored exact album ID and permission to remove it are separate.
* The Rust worker defers excluded download repairs. The released
  worker resumed a pending repair for its configured source in the
  [return trial](#download-repair-returned-to-net). The synthetic upload
  repair tests storage only.
* The shipping worker expires due tombstones globally. Rust can
  retain a marker when a previous removal is ambiguous. The tested
  histories do not cover every expiry boundary.

Writable Windows desktop exchanges, Unicode identities across
environments, full volumes and sudden power loss still need separate
checks. The private review has SHA-256
`32b6c1932a7b3cbd6d66812a2563acf874f48589551cfa4588b9386127a12e5a`.
The archived copy of the reviewed record has SHA-256
`0474c319df08f8e76752a28db712d2a1b020d716309a8c2b2ec30667b0d370cc`.

## Changed profiles and writable returns

The [donor checks](../../tools/rust-qa/prototype/shipping-handover/changed-donor.md)
exercised 26 cases with this worker. These included six first
imports and four saves followed by a change to the original.
Four earlier workers supplied 24 separate controls. Eight private
Wayland trials repeated the confirmation at four interruption points
in English and German. Each checked eleven rows across four tables
and reopened the editor once.

Four further trials used two signed .NET sessions each. The blocked
historical repeat observed three upload bodies. The updated, guided
and export paths each observed four. The export path returned the
extra final asset as well as the shipping, Rust and return IDs.
A second audit matched each group's report.

| Group | SHA-256 |
| --- | --- |
| Worker and controls | `bd5b67f0aa91808f0337288c7539ffbc2d99f33b660b01b55c97812390810a40` |
| Confirmation dialogs | `1c01c4b12f3ca32551f366eadde30299ecaeb16ace990364abb9eeadec285ea4` |
| Returns | `b85c2ddd54501fefd9489ae4a5a052926c6d5e6c7d7c7ccedc46f554d69c13a3` |

## Portable software bills of materials

Two exports produced identical checksums for 124 files. The check
matched 98 private inputs and 110 compiler inputs. It compared the four
SPDX 2.3 documents with their notice archives, including 1,528 package
entries and 1,725 relationships across the four documents. All 20
invalid controls failed. The Flatpak comparison used the existing
import reports. The source index identifies the original archives
by digest. It does not record delivery to another user.

The [unresolved license entries](#four-portable-notice-inventories)
still require separate decisions. The local index cannot provide a
hosted runner inventory or the contents of either MSI.

| Record | SHA-256 |
| --- | --- |
| Export checksums | `d025bc3efe515c96bf0dbc53eadba982e3f095871da6e85fe67c8f4902e4f574` |
| Package index | `741108d5f0d9463590bf934e3d70999e63b29dbdd5572698edd670e77baafd88` |
| Source index | `8d530b4d998d5dfe7f11c324688b94fbb8e3af7826e5b25173ad7d7c9f71daae` |

## Standalone Linux x64 source kit

The [regular kit builder](../../tools/rust-qa/prototype/offline/kit.py)
ran offline with the early Git pack and the 486 original or projected
inputs selected for this revision. The private TAR contained 604
distinct regular files. These comprised the inputs, two review files,
110 tool files, the project pack, four helpers and the manifest.
Four negative checks rejected altered source selections.

The kit's own rebuild started with an empty Cargo target directory.
All eight members matched. It reproduced both the portable TAR and
the Flatpak byte for byte, including OSTree commit
`165252664ca1c80fcb99f8f404d53d8ac1133c9bc759f55f996bcd44a12bd8ab`.
An edit to the blur protocol XML added the marker `ifw_local_relink`
to the rebuilt editor. Its digest matched the
[earlier relink](#offline-linux-x64-reconstruction). The worker stayed
unchanged. This kit trial covered the editor only. A second check
matched the inputs, archive, extraction, rebuild and relink.
These local records leave hosted provenance and source access open.

| Private file | SHA-256 |
| --- | --- |
| Source TAR | `54b83234460b35263fa83e4eee450731f8bb345572bed0e2105b9ec45894c8b3` |
| Manifest | `0415cb605e0ffc380ad64d884be99cdd3327e27a9fcb244350e51b709548c968` |
| Rebuild | `c2d72be36aa708aa45d286cb1ad3ce4ec16a405f67a375de4f5ffabc229e23a9` |
| Flatpak | `8c69e95f7e48d14cd08d2a42d6990e8eefef027b61f76a942926bbe8a0b20992` |
| Editor relink | `2237bdfeb6533dcce613babd8ded768862ef5de8ce410d7c84e879858a9e5347` |

## Windows x64 desktop observations

The [22-case selection](#windows-desktop-inputs) uses the current
portable pair on an isolated local x64 guest. The table records
individual child checks. The complete replay matched the shared
base, 22 cold restores, separate peer records and final cleanup.
The base and all disposable child disks, keys and scratch directories
were removed. The original host output and independent replay both
have SHA-256 `f182efbe98a9241546454b279b1107cf9454ebd6397edb28d2b470c1e8269cf4`.

| Case | Observation | SHA-256 of native result |
| --- | --- | --- |
| [Sign out](../../tools/rust-qa/windows-local/desktop-connection/session_end.md) | The first HTTP reply was lost. On return a duplicate received its original ID, the new file uploaded once and the final scan sent no upload. | `c0b950ef6a9988b0d4b4f2e69c1acd475b0bceca9e035dbf38755d51e651f9ba` |
| Pipe loss | The watcher exited with code zero in all four cases. | `0396163254adaf1193b6c9a3fe5ddfb2db065b299c1a6e2080e9b4724274821e` |
| Unchanged file | The locked NTFS comparison recorded no mutation. | `0d748049e64fbd62c2d5295b6cde6ee066d53c30453331354d869be1433f5b6e` |
| No notification area | Background startup showed the editor. A second launch restored the original window and Quit closed the application. | `9eedac4fbf5d06996523d7b6c521a80531da9f9020c0b124e8641f05f9af5933` |
| `offline-membership` | The second launch recovered the removed membership’s original and kept the other 256 photos. | `438e0a00c05405fbeb14894407b1d7759864fdf7cd14e600202b8c3c69f7d5de` |
| `membership-interruption` | The old worker produced a tombstone. Its recorded values were copied to another synchronized profile for the earlier control. | `a8455824a6a7784fdc3acd564a2fc6d44316ff518a41a335c1cc0a92d16f30f4` |
| `connection-history` | The connection history survived reopening. No upload or successful sync was recorded. | `d77fe859bf51ba36e8c468b1c7c09ca1536421dd5666e7609f84b0b5996f97ba` |
| `connection-details` | An outage and recovery left zero mappings and no successful sync time. | `80deba75d57415e97e7e13a809ec6b37682b5dd57ec9029eceebb966918ec195` |
| `cleanup-permissions` | The editor checked three permission changes and required a key for a new server URL. | `2d77cc9880f3ca940e5e92f45bb713a930f2bb562d0b73a80a5b9bfa340dbbb1` |
| `tray-restart` | The tray restart recorded two watcher starts and two stops. | `77f17fcecc18fd623ec094c6a320f8a3bdeb62db52fafcc7a00e4ee96f681747` |
| `log-target` | The selected event log target persisted with the source absent. The upload count stayed at one. | `0821f83256b7d263508355c75e676c5699019b4685b0dd67cd58a4464fb74a3e` |
| `screen-reader` | NVDA 2026.3.1 observed masked text and value fields in both cases. Both editors and the reader quit. | `914ada9a32a6dad9837f32319fb636ca4cb72e598e12519b89fcb4c326b4b00d` |
| `build-language` | English and German version text included the same product revision. | `d7036764e44687a6dd8759db3d2e94d5016e051983ca4b7ab5348e86df2114c9` |
| `offline-connection` | The offline editor and worker comparisons passed with temporary profiles removed. | `f6e8beaf4538f16e792f32c8b79be4abff391852372641543360a0cbfadcfbd8` |
| `upload-new-in-place` | The NTFS reader accepted six commit cases, including the previous control, and five mapping cases. | `32e343731107db076aa4ac0a104ecd69416a4a624545ce4b7ca84f621f0fb75a` |
| `real-immich` | The server retained one original and the matching album member across restart. | `0f8bd1ffa9d0d83d7359b6b2ed31f648209b0b6c6cbede839487f785a1d072b3` |
| `album-selection` | Initial selection, Apply and restart produced no upload or successful mutation. | `30f79ec32628ba3cd6d3047135c2508274837d5628ec82eba4286b029c332191` |
| `real-immich-https` | The same upload and restart checks passed with a separate test trust root. | `f29c2a0bfe0b2b42648f6a048f00750c6044968289f7aafbdc22563f41c81845` |
| `real-immich-video` | The guest and server matched the 6,079,342-byte video and its album membership. | `a5f75188a4dc00e3d2da2f8142b4402b9e0c15f9ce3843a62f2bccaa52b79270` |
| `album-names` | All fourteen reports passed, including reserved titles, long names and separators. | `599cebd7bf93137ff7b1a4fa0fdf2f8123a559135991fcd6fa9fceca9ab62d0f` |
| `clock-notifications` | Five clock cases and the action, order and delivery checks passed without missed intervals. | `14d344cf04b128dd6f8ad320719f5e54bbccc03052837f36b492ce8528bb36e9` |
| `device-recovery` | The ordinary editor and the separate retry, limit, visible and hidden diagnostics passed. | `186cae6f26f076f9e19fff41cb17771c69ee872667cf63fef35bbd76f01d37fa` |

A separate review matched all 22 native hashes, the input and
installation pairs and the four server records. Only the ordinary
graphics case used the packaged editor. The four graphics failure
cases used the diagnostic editor with the packaged worker.

All 22 children passed without an observer retry. Four trials used
separate private Immich projects and synthetic media. The other
eighteen used offline observations. The [session change](../../tools/rust-qa/windows-local/desktop-connection/session_end.md)
verified two logons and checked recovery after loss of the first
reply. The reconstructed membership control retains the second
profile's own NTFS files. Neither observation establishes graceful
shutdown of a terminated worker.

### Further Windows inputs

The local preflight matched 2,464 observer files for six guided WPF
handover cases and two low-space cases. Two independent preparations
also matched the Japanese typing and mixed-DPI media. Each ran 14 IME
and six display checks on the observer. The host preflight confirmed
KVM access. These preparations did not run the ten guest cases.

The separate [two-session check](../../tools/rust-qa/windows-local/desktop-connection/README.md#wpf-and-rust-in-two-sessions-of-the-same-windows-account)
passed ten host tests, twelve input rejection cases and a historical
replay. The [Windows budget check](../../tools/rust-qa/windows-local/desktop-connection/product_budget/README.md)
matched the original ETW archives and 3.0.4 MSI. Its 29 tests and
replay of eleven historical values passed. Both need new guest runs.

## Japanese input on Windows

The [IME trial](../../tools/rust-qa/prototype/shipping-handover/windows/product-ime.md)
used the ordinary portable editor on a fresh offline Windows x64
desktop. The guest waited at the Windows Setup boot option until
the operator confirmed it. The first attempt completed within the
original deadline. Composing `あ` displayed `Albumあ`. Cancellation
restored `Album`. Repeating the input and confirming saved `Albumあ`,
which was visible again on the second visit. The separate reference
field recorded the composition events. The guest restored the input
settings and removed the temporary Japanese language capability
without a restart. The host verified shutdown and cleanup of the
encrypted disk, key and scratch area. Replay matched byte for byte.

| Private record | SHA-256 |
| --- | --- |
| Native observation | `689c77fe9f3542f15edb80a847492cf694332553eaf21a6cfbfbbcaa196477a9` |
| Installation | `5b6887c26ea78aca3d495bda32a7e0be6fd33eb8b0e7a107ca51ed1effa9e073` |
| Verification | `556bdf66c16f637b1b5afd22ae20edb3a0cf10d768f23969475802ecc7263bbc` |

## Mixed DPI on Windows

The first [display trial](../../tools/rust-qa/windows-local/desktop-connection/product-display.md)
timed out during Windows Setup. The last inspected screen showed
77 percent. No desktop receipt or application result arrived.
The host removed the encrypted disk, key and scratch area and its
storage counters stayed unchanged. The installation report has SHA-256
`7db1f49b638bfc338877b45af7e83a4de67b670a62e84071ced1748d974224a6`.

A second fresh guest completed the test. The same ordinary editor
window moved between two virtual RDP monitors at 96 and 192 DPI.
Focus and the unsaved draft survived the move. The input field
changed by 506 and 1,730 pixels respectively. Discard left the
configuration unchanged. Shutdown, cleanup and a separate read
of the native report passed. Physical monitors were outside this
comparison.

| Private record | SHA-256 |
| --- | --- |
| Native observation | `eeaf3c1ca649e2802f620b2a6886ee259431ec90c38cc18b7eb48fe10c0a70b1` |
| Installation | `6c29036768454956e90d541e50530e4492bd8979762cd813e9cf43b4dd8d8a0c` |
| Verification | `eb62b4044839373eee1e28226e7c29b84d65e736e76557a258af62cf958cfb08` |

## Simultaneous Windows sessions

The [two-session comparison](../../tools/rust-qa/windows-local/desktop-connection/README.md#wpf-and-rust-in-two-sessions-of-the-same-windows-account)
used a fresh local Windows x64 guest with a console and a restricted
loopback RDP session under the same standard account. After removal
of the original 3.0.4 MSI, a retained copy of the running WPF program
owned the console profile. Rust refused the competing import. The
configuration, database and WAL matched before and after the refusal.

After the guided import the Rust watcher in the other session held
both locks. The console WPF launch reported the configuration failure
and made no upload. The original watcher uploaded one new file,
stopped with exit code zero and released both locks. The checkpoint
and reinstalled WPF application retained the preceding history.

| Phase | New uploads |
| --- | ---: |
| Initial WPF transfer | 1 |
| Import refused | 0 |
| Guided import and first Rust transfer | 1 |
| Rust restart | 0 |
| RDP watcher | 1 |
| Checkpoint | 0 |
| WPF return | 1 |
| WPF restart | 0 |

All four asset IDs appeared in the verified report. The host accepted
the first observation, verified normal shutdown and cleanup and
repeated the comparison from the saved evidence. This trial covers
the installed 3.0.4 program and the portable Rust pair.

| Private record | SHA-256 |
| --- | --- |
| Native observation | `938fefc43c93516033a0a8a8b66c72e4d8923ff8a1c33a05991ec1730c01f43e` |
| Installation | `21456fca70e8056ce89587fe6687fdaab2ab3281e95199b294f7deb5019fe013` |
| Verification | `ca63892fd18006360ba1c87f66b6e7181797801ac7ae0e874bade863250e302f` |

## Windows resource comparison

The first [paired comparison](../../tools/rust-qa/windows-local/desktop-connection/product_budget/README.md)
failed the reopen limit during active scanning. The offline guest
ran the installed 3.0.4 WPF reference first, then the ordinary
portable Rust pair. No other VM or build ran in parallel. Each
program completed three idle trials and three two-pass inventories
of 100,000 synthetic files. The separate ETW controller supplied
the traces after direct admission under the standard account was
refused. All eleven measurements were present.

| Metric | .NET 3.0.4 | Rust | Limit |
| --- | ---: | ---: | ---: |
| Startup (ms) | 1118.881 | 408.855 | 1342.658 |
| Visible CPU (% of one core) | 3.423 | 0.000 | 4.424 |
| Hidden CPU (% of one core) | 3.422 | 0.207 | 4.422 |
| Visible working set (MiB) | 129.160 | 74.129 | 142.077 |
| Hidden working set (MiB) | 126.758 | 71.875 | 139.434 |
| Visible presentations per second | 0.066 | 0.000 | 0.134 |
| Hidden presentations per second | 0.000 | 0.000 | 0.067 |
| Idle Close, p95 (ms) | 16.453 | 11.843 | 26.454 |
| Idle Open, p95 (ms) | 14.240 | 20.371 | 24.240 |
| Scan Close, p95 (ms) | 36.856 | 41.777 | 46.856 |
| Scan Open, p95 (ms) | 22.077 | **33.837** | 32.077 |

Two independent reviews reproduced the scan Open measurements.
The Rust p95 values were 33.9636, 33.8372 and 33.5029 ms. Of 305,
292 and 308 eligible responses, 20, 24 and 19 exceeded the limit.
The WPF values were 19.1130, 22.0767 and 30.8110 ms. The median
Rust p95 exceeded the limit by 1.7602 ms. The observer measured
window visibility. The scan records cannot assign this delay to a
particular frame or timer. The guest acknowledged shutdown and the
host removed the disk, key and scratch area. The failure stands.

| First run | SHA-256 |
| --- | --- |
| Native observation | `268401937c3f3710c164dcb5670ca39be85148bab50082c5859509cb589cf4fd` |
| Installation | `268df3e8859644f4fe955868006806b72116996d45144badf761805c49368be4` |
| Result | `69e68ae77632c958b843e6da02f132b3d2a57e33d326e91877de17a3b40b0aa3` |

### Windows resource repeat

A single full repeat used another fresh offline guest, the same
inputs and the original observer. All eleven measurements were
available. Nine met the new WPF limits. The host retained both failures.
The second guest acknowledged shutdown and the host removed the disk,
key and scratch area. Separate replay of the native receipts reproduced
the rejection in each guest.

| Repeat metric | .NET 3.0.4 | Rust | Limit |
| --- | ---: | ---: | ---: |
| Startup (ms) | 1191.808 | 411.517 | 1430.169 |
| Visible CPU (% of one core) | 3.629 | 0.104 | 4.629 |
| Hidden CPU (% of one core) | 3.837 | 0.104 | 4.838 |
| Visible working set (MiB) | 128.727 | 73.996 | 141.600 |
| Hidden working set (MiB) | 126.418 | 71.684 | 139.060 |
| Visible presentations per second | 0.066 | 0.000 | 0.134 |
| Hidden presentations per second | 0.000 | 0.000 | 0.067 |
| Idle Close, p95 (ms) | 12.222 | 15.310 | 22.222 |
| Idle Open, p95 (ms) | 18.195 | 23.165 | 28.196 |
| Scan Close, p95 (ms) | 34.261 | **44.826** | 44.261 |
| Scan Open, p95 (ms) | 24.158 | **34.828** | 34.158 |

| Repeat record | SHA-256 |
| --- | --- |
| Native observation | `64282db94a68617b6f2a47a4c1ec9dc2e96ee9f815b86b0c18160321e8867963` |
| Installation | `0ab87669b66de17fffeb6b0513050f4a0c4e2f739fa5f32fe875105a2fe1a6f2` |
| Result | `63ba179dbce2b6443297f0d9770d41875dcf1d7263a57bc233533c57ec23b797` |

The [retained Windows editor](../../rust/desktop/src/graphics.rs)
on the measured revision waited for a user event to check for
activation. The pinned eframe 0.37.0 can run synchronous logic
before that event and sleep 10 ms after a hidden pass. On software
graphics the 30 Hz deadline starts before drawing. A slow draw
can exhaust that interval and allow another immediate frame.
Neither observation identifies the cause of an individual delay.
Both measurements exclude this revision from acceptance.
