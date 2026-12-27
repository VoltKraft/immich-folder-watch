# Private package checks at 089b679d

[089b679d](https://github.com/VoltKraft/immich-folder-watch/commit/089b679d0bf7d2ad8dd049741880dc111fb9be71)
retains the writer guard through [abandoned startup and settings restart](local-9019aa6c.md#interrupted-startup).
The source tree is `a663c65ba425a1ee51784f41af8f2bfd12a4d7d3`,
the Rust tree is `b16351a9f20a4c210162991520aff0fa0a5f4f66`
and the QA tree is `e1b06c14f629f7d7ada9cc8283b84bd4042f042d`.
The private build uses first-parent count 2820. Both ARM64 targets
are experimental.

## Sources and automated checks

The full project and anonymous single-commit import matched all
3,757 tracked paths. The combined profile verified 486 original
inputs and 14 modified archives. The [CI checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51724571093)
and all three [feasibility jobs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51724564517)
passed. Four private VM jobs skipped in the public repository.
These skips provide no package or runtime evidence.

All 29 portable checks passed. The generated history comparison covered
320,000 rows and 143,680,000 text bytes. Check the actual database
separately. The GNOME preparation verified 2,459 QA files, 15 menu
drivers and 28 negative checks before starting any desktop trial.

| Private record | SHA-256 |
| --- | --- |
| Early project pack | `3daab241ae6c39d108e65a2f599047637e05611541392b74017d1a7e0511dcd6` |
| Build inputs | `34a23fe1bc9f2b9e71e5f375a75e6b3f16db177008322c1781ac85608b2d1e47` |
| Worker sources | `8a24e17ecbcfbb3fd004cac9ab5d8a8ab96bd4ef2b1efa5da4a8bac5031f621c` |
| Combined result | `d53bb993bf581996f6fed6f29b96eab02899e3917f53dbb61faac46d193f1d42` |
| Combined inventory | `ec4198467af9b5a3f0c5c6887ab419869cdb3c977059017bd588fd47266596d9` |
| Portable checks | `7463a24636830041f401228d511203a8ba4de11aabd43eacac7b235cceabf70e` |
| GNOME inputs | `0e6405cc4aa15e2eba7ed093a917102577c72590c188779fa4f991dc9fc69e21` |

### CodeQL coverage

Both [checks](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51724571113)
verified the Rust tree, 254 source files and 40 queries per target.
[Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51724571113/artifacts/17824753978)
passed with no findings. [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51724571113/artifacts/17824873555)
failed on both `rust/weak-sensitive-data-hashing` findings at lines
28 and 29 of `digest_proxy.rs`. The [proxy requirement](acceptance.md#linux-digest-proxy-findings)
and the gate remain unchanged.

| Target | SARIF SHA-256 |
| --- | --- |
| Windows | `8455377be6e2d8c02d1d7db29fe023164789ef4afc673be0e4931d9f5f3fb987` |
| Linux | `0346ef73a8982a67afbd92108644df6ac871fd91658a6e864fac83f172fd5d83` |

## Windows portable packages

Both x64 assemblies from the same compiler outputs matched. The
readback checked all 11 members and 1,649 entries in the notice ZIP.
The starter record uses reconstructed metadata. The [operator prerequisites](microsoft-operator-e2845a6c.md#local-compiler-media-and-build-tools-2026)
remain open for the full installer build.

| Private x64 record | SHA-256 |
| --- | --- |
| Portable ZIP | `de20fa04193cb511d7c4e30c294a08efd31c1f88b09fa030a7d5637337f76940` |
| Editor | `035176996568fae3a7d022d54ce63a8eb06aeb0c53ce1edd529798cbaea1fcd3` |
| Worker | `4cff40e448e6fbfe285c3d2fb073ba4d66aafceb56f900e4b2e9962a0e96dc9a` |
| Editor compiler record | `d07021f12716513e4019a8dde8d2fa6ae183ad677d4992f927f471921b382eed` |
| Receipt | `05862490e5cfffe896a2442e7e45593cf5c929487d2f2f215550b5b53525c71d` |
| Portable check | `210e04986e58e68f6e352caffcc79b9779105921626883e90f6d11f88f8ff5da` |
| Notice ZIP | `ba2988d030b79416126ef4618d4d03fa07fd972955884dfb0beef4df2bae0964` |
| SPDX document | `a2319db0dc0a624e3855250ae571bf0a8479e5f706bb400c27477ce3fbc96381` |

The experimental Windows ARM64 archive also matched its second
assembly. Separate readback verified both packages at version
`0.2.2820`. The Linux MSI checks compared both recipes and the
historical x64 database and cabinet controls.
All 48 tests passed and the reader rejected
four changed receipts. A second read reproduced the report.
No native installer was built or installed.

| Private comparison | SHA-256 |
| --- | --- |
| ARM64 portable ZIP | `302c34036e0506011a5e19cdd167724c5f18e491f8469e693dee729f5acae3a0` |
| ARM64 readback | `96fe86b083882dfc3ffbbb7a33e29577a7d4cb337ce768b16cf762135d4b161b` |
| MSI input list | `a15a97860f2fbf11d672113b508c7542b63e775603f71eb36fa61bf843b04ac8` |
| Reader checksums | `961a93df1b30e5b6d3072ca909bc8b100296712f1a8f78a7ba4ea91cf68df006` |
| MSI preflight report | `bdbe762fab4fa93b1b99cd52aff4ad27c3b698507669dd758dc90a3f2a3b45ff` |

## Worker startup and file ownership

The independent RI-AC04 review traced the [Linux guard](../../rust/crates/ifw-persistence/src/initialization/displaced_wal.rs)
through initialization, draining and settings restart. The marker uses the
selected directory for exclusive creation, reading and verified removal.
The three identities and their generations occupy 168 bytes. An
incomplete marker blocks reuse. A destructor cannot report a failed
write to its caller. The review found no new path fallback here.
This covers the changes since `04b07ae3`. The full call-site review
remains open.

The [thread reservation](../../rust/crates/ifw-persistence/src/worker.rs)
precedes construction of the pair that normally closes the connection
before dropping the lease. A failed reservation can release the inner
guard first. The outer profile still holds its writer lock. To check
the real error path, a disposable Linux integration test extended the
[stopped WAL fixture](../../rust/crates/ifw-persistence/tests/stopped_wal.rs)
with a committed clock absent from the main file. After initialization
it limited just its own test process to zero new tasks. Two successive
starts returned `EAGAIN` with backup sequences 16 and 17. After each
failure the reader returned the committed clock and the directory had
no interruption marker. The test left both companions under SQLite
control. The separate [startup cases](local-9019aa6c.md#regression-tests)
move them before the identity check.

The [export path](../../rust/apps/immich-folder-watch/src/worker/main.rs)
creates a separate copy before the final close. It reports success
only after that close. A late error can leave a copy. Inspect the
receipt and copy separately before using a recovery directory.

| Private thread test | SHA-256 |
| --- | --- |
| Test body | `811a7ece566386840b7583abecad39196b94df619a8f5a285b6cd62aace76079` |
| Complete fixture | `a9b272c13b6cbf6e8f88cbf32e632e9c350152df83f7297397592b6afeece8d9` |
| Run log | `3e7775ba56a8e70d17ce1a948f587f3316be21e3baab629695b9307dcb09a2b2` |
| Checksums | `224cab748d19ecc4ee39e61710f4ae5b2c5c1cc9ce9c225dca2d3bbc0805b4a3` |

## Hosted editor checks

The [ordinary Ubuntu run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51724564513)
passed on both architectures. The first [x64 attempt](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51724564513/job/159899014058)
stopped on HTTP 503 during source acquisition. The [x64 repeat](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51724564513/job/159906887175)
passed acquisition, offline compilation, font checks, both desktop
observations and executable readback. The [Windows ARM64 workflow](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51724564427)
also passed. The Ubuntu, Windows ARM64 and feasibility runs listed
no downloadable artifacts. These are separate from the local packages.

## Offline Windows x64 reconstruction

A separate one-commit checkout rebuilt both programs without network
access or a user profile. The complete portable ZIP matched the
[original ZIP](#windows-portable-packages) byte for byte. All four
compiler outputs, two link records, 11 members, 1,649 notice entries
and five aggregate digests matched. This cross-build used reconstructed
starter metadata. Native MSI reconstruction remains open.

| Private comparison | SHA-256 |
| --- | --- |
| Prepared inputs | `433744f0000256ff65a138b31c5aa1c8db3efaad691d629f4cb06660ccb7f5b5` |
| Reference and rebuilt inventories | `88844f032b7f6dde047a9dee7e92637d87788023f6544b2f3508514b23246156` |
| Comparison | `7c4d86b249d3d1063ad631ff6e6e8cd175e152eeb0e6f115afdc5e287fda017f` |
| Verified outputs | `1db6c037f980731f8e4c8314a654d1b18574a7f545d34ce089a09521e23ad9f0` |

## Linux x64 portable worker

The worker in the extracted TAR matched the compiler output.
The [shutdown](../../tools/rust-qa/prototype/worker_wal_close.py)
and [export](../../tools/rust-qa/prototype/worker_wal_export.py)
case arrays matched the [debug results](local-9019aa6c.md#regression-tests)
exactly. Use `--separated-pair --busy-checkpoint` for the shutdown
cases. All 19 reported the expected failure, preserved the clock
after restoration and uploaded the image once each. The three
busy checkpoints held a reader and observed the lock. Six cases
checked a separate recovery copy.

All ten export and scan cases passed. The five with both files
moved blocked four attempts each, including two cases with no
committed frame. Only the successful intact export produced a
copy. All ten clean retries passed.

| Private record | SHA-256 |
| --- | --- |
| Portable TAR | `7172f9e6ed756dd51d46ee89a9fd2f403d5048cfebd43ccd232cd1555e32bd59` |
| Worker | `3f7fa1ff1100a99696fe31c6165a939d3967e4faa2af47dcab22b54966aacb50` |
| Shutdown | `b7ff646b3c2b478400e41bd721f45c531ec5926a72d09d9a0396833ea2ee8b80` |
| Export | `532f1536486aafa8987c60e354585a62605d936e8a05d26bbdd923669d72e91d` |
| Checksums | `81f28e7104104dce0490de487cddfd2f91e7254d9362e91505de1177cec47f14` |

## Linux x64 package

The [portable worker](#linux-x64-portable-worker) and editor matched
both entries in the Flatpak build receipt. The native input manifest
passed before the desktop and inventory trials.

| Package record | SHA-256 |
| --- | --- |
| Editor | `22aed47311d2af152588a55ee749e2e687c709115d26406f0534802cf1e8ce24` |
| Flatpak | `a4e0ecec15e06058d2d4f3a2102c507ea91152434351eb0b14489a867f3974b8` |
| Build receipt | `c796e22f12b890ab6da0a8f6f2bd825989dbd8184a06eeaa5afa61b2eaed4eff` |
| Native inputs | `9fdb008fa61ea7f8e9de6cbc5a9479076513b9dfcf4ed96250b67f2f8c54042c` |

### GNOME tray and menu

The tray refused restart after separation of the SQLite files.
One watcher started and stopped. The photo uploaded once and its
restored mapping remained unchanged. In a separate live trial,
GNOME Shell 51.2 registered the export watch and refreshed the
application grid without restarting. Both activations used the
same installation across repair. One transfer succeeded. The
profile remained after removal. The observer checked menu activation
without a physical click or a display manager login.

The [menu guest preflight](../../tools/rust-qa/prototype/flatpak/menu-guest/README.md#private-x64-packages)
compared all 46,067 filesystem entries in `media-09`. The 32 tests
passed. The 27 preparation inputs matched the live host and the
package. This preflight did not start a guest. Keep the failed watch
registrations on earlier revisions separate.

| Private record | SHA-256 |
| --- | --- |
| Tray result | `13f3eb3e90d7c794a02cfa01bca6830068ac99258ffdb60d44d7e88072f154aa` |
| Tray verification | `d3b583995282696a95b7ddf0dcd213919771149e3c27584965b67478bc30920f` |
| Menu inputs | `0aed1385cc5fae3f2f7c1f4e49d5dbbf2fee143a9ba10df72daa5e70720b2189` |
| Menu result | `af6a2f234ee199f59d830a0b13a8038ee7d6e636138807d17c3ba613e956eff9` |
| Menu verification | `3fbb68be98e2d8a7c755b1e49c656504fdb4aa63dbffbd9da336f71ce214f12a` |
| Guest inputs | `0d6d892b76c5458b7eaa19a041ad37b4fadb1faf4cad1fe172c7d88413d0d904` |
| Guest preflight | `0d31806070e4379f4b7e52da69b7edd31cd9229273513e81b1de7361f898b24e` |

### Fedora login inputs

Both [offline preflights](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#private-x64-packages)
checked the Fedora image, both signed runtime exports and the same
application commit `235e8788482cdc349601918c4aa688afb1dceefc19adfa158247ab292d532acd`.
Three private package tests and 22 upload tests passed. The two
preflights had 27 identical inputs after checking each trial ID.
Only logout during upload added four fixture files and one guest
driver. Both records have `verified=false` before boot.

| Private record | SHA-256 |
| --- | --- |
| Ordinary login inputs | `8177ed829a00e8aa987e30015a83bbbf43263652a9a60e43425eb40b7216b43f` |
| Ordinary preflight | `23e385c308cd09f2d9fe9610c57800ec7612d66edae756e41e5e50f2d6c01ead` |
| Upload inputs | `69fea6c1a7176561d9b7cf84e2ed71bcfe114ef612edd122682b4bc6c0dd8738` |
| Upload preflight | `d782c332b620901b30f5837454fff386a0a10bef0148da7fb89a7a13f3a5bb8d` |

## Experimental Linux ARM64 package

The build used QEMU user mode 11.1.4. Ubuntu's Flatpak import
reported [three GLib and OSTree assertions](local-45924d7e.md#experimental-linux-arm64-package)
again. The separate Fedora and emulated Debian comparisons checked
the package, all 16 files, the notice inventory and the OSTree
commit. The readback, audit and strict comparison error logs were
empty. This establishes the experimental package build only.
No ARM64 application runtime trial ran locally.

| Package or comparison | SHA-256 |
| --- | --- |
| Portable TAR | `c66a97e159d660aee1fe2473962702be1006472b4ee6fb14da12609a1e7e55e6` |
| Flatpak | `c59f899221a242cbedd7bb7c9b44ae51b95e538b8a3c4f06f3aa04d5083bff99` |
| Flatpak commit | `15d4e1352962f475c6acbe3980a2fd6d5c1098162fe82b6417d71bc14bf0d5a6` |
| Verification manifest | `e6c78ce3c8a93433a3a7b36cd9ed08e706d0124cc8b7ee4f77ba856c3b7c7210` |
| Strict comparison | `a3bb8ff9219e3c32dad44f9c0879771eee4454a36c1e6508c2515d10f0d78754` |

## Windows power loss before the upload response

The [local x64 test](../../tools/rust-qa/windows-local/desktop-connection/powercut/README.md)
used three boots, 3,072 MiB RAM, an encrypted disposable disk and
no network adapter. Seven resource guard tests and 20 power loss
tests passed before boot. The initial reference installation supplied
a synthetic profile. The test stopped the guest 44.19 ms after
the acceptance signal, before the first reply. The recovered worker
repeated the complete request once. The peer returned the existing
identifier. Two bodies produced one asset and one duplicate reply.
There were no later upload requests. The editor exited successfully.
The supervisor removed the scratch directory and a separate read
reproduced the verification record. This trial used the portable
Rust pair and the shipping .NET reference MSI.

| Private record | SHA-256 |
| --- | --- |
| Preparation | `e930b0d973981bcb0548846e88baa12238406e2cac9f4009e2a1ca39e49284ce` |
| Installation | `24e5f6b9310e47860bc9596c16df75b56bacbbbefb4aaf6ab2e6ad5d112a4f16` |
| Acceptance | `2d433808e514c6e8ffb753c91476e0aa4b35a472cd31ae7b2e89e1df34bdc878` |
| Power cut | `c141f776952a1239ac762a7be0456c4bdd7995b0fc59c124419c5b331515ca59` |
| Recovery | `29adb05c6a3e8da594c0649751c61ea37932cae3b4f03ba2f6ab2ff04536d33e` |
| Verification | `25bf8643eecb648823bb9127c2da2815ce566ac56fdeac1ad47cec52f3c1d15f` |

## Offline Linux x64 reconstruction

A separate private namespace reproduced the project pack and used
486 original inputs. All 12 outputs and the 15 profile files matched.
The separate Microsoft import comparison matched four imports against
the same profile. A controlled XML edit changed both linked programs.
The reader found the expected marker and matched 290 compiler units
for the editor and 286 for Job Notebook. Neither modified program ran.

| Comparison | SHA-256 |
| --- | --- |
| Repeat comparison | `de983ac3c9edfde249ae9a37103e44919289f225ed71ddc1890c84329874cb85` |
| Relink report | `8d9456654646544a6c42b42789450f1954caafdd4735f39899d32db8ae09b77e` |
| Import comparison | `c9efa3279242d85343efc63b531ae934bf587093b92b937aff43af385281e113` |
| Relinked editor | `c4aac55727bb2de16846d6d95c81f01f75a67f48e389bca4a9e49790cf11266f` |
| Relinked Notebook | `e8d258aea9030732a13d940e2caee3dee590360c9c3bb32489d06f462c3613a3` |

## Linux ext4 recovery

Both [offline ext4 trials](../../tools/rust-qa/prototype/shipping-handover/powercut-linux/README.md)
passed with six distinct boots. The first interruption followed
the worker's import acknowledgement by 1.115 ms and the second
followed the transfer acknowledgement by 2.586 ms. The second trial
interrupted import after 1.115 ms and cut power 0.183 ms after the
peer accepted the transfer without replying. Two full request bodies
created one new asset. Both recovered workers found two unchanged
assets and made no further upload. The independent replay matched
both original results.

| Private record | SHA-256 |
| --- | --- |
| Preparation | `5906bc9acb4c2f4febdb5293e9653a75e307696301e924fb90b58c13644cbae9` |
| Acknowledged | `c8d2989e0ae2ad225c7c31b9f7aad39a61d9b5dae556362aca52b7cd66b4c52a` |
| Withheld reply | `6829806bccb676836cf9b15e81751f137ca6ce802767558506d4331db44aaf86` |
| Replay | `6208d975f77c5e7c2aec0863e564b47ec2fc9ce4c0df99de394300d998d97539` |

## Four-target notice review

All 193 [inventory checks](../../tools/rust-qa/prototype/offline/notice-inventory.md)
passed. The report lists 126 evidence files. A separate read verified
all 129 checksums, including the two adapters and the report itself.
The eight program graphs contain 1,041 program rows for 272 variants
of the 269 Cargo records flagged for review. The comparison covered
15,619 compiler files, 2,768 source ranges and 220 requirements
associated with 39 duplicate warnings.

| Target | Original notice entries | SPDX packages | `NOASSERTION` |
| --- | ---: | ---: | ---: |
| Linux x64 | 1,937 | 457 | 271 |
| Linux ARM64 | 1,934 | 456 | 270 |
| Windows x64 | 1,646 | 309 | 234 |
| Windows ARM64 | 1,642 | 306 | 231 |

All 7,159 original entries matched the [previous package set](local-04b07ae3.md#four-target-notice-review).
Check the three generated files per ZIP separately. The 1,006
`NOASSERTION` values describe the generated SPDX records. Keep
the [regular source decisions](cargo-regular-2.md) and installed
Windows notice checks separate from those counts.

| Private record | SHA-256 |
| --- | --- |
| Driver inputs | `3639fba848e9b9182d1a906ed0be6977196b9b07d3792c5f73154eab7b4923a8` |
| Report | `18f1e068a326ac4a6507686caad62722efe74d4ef8a48f86c2e6bbfa8e38fce7` |
| Checksums | `774324b46eccb0f4f32ecb9ec3a155f363d5d123445dc720a5df2e7ed0b6a335` |

Both Linux links matched, including 391 ring files, 22 SQLite
files and twelve assembly outputs. The four Windows links matched
the original images in both ZIP files. The audit rebuilt all three
GNU LLVM import archives and verified 40 inputs and 218 results.

| Comparison | SHA-256 |
| --- | --- |
| Linux object index | `245ba29a9e84648c5dc06f7e738d18cef12ec5f51d3900fb31d1ec82f99a3887` |
| Windows links | `14cf4dcf0499609e601fce2d48816b9b8def7409f24285442eb2ae4704bd956d` |
| Import archives | `2abb5d958d3ecbe28bd86a6c36a33e45106fe9e31e3299cd51e660f6ed08694c` |
| Readback | `319a09bf900ff285a734952842b7fb05fb3a8e67a0ebd24ee286c5d660fd6a25` |
| Manifest | `f7c8c19da36f23dd76c9f80a164f46a56d0112c9099ac7a9243ae4839feb7c8f` |

### Ten historical source decisions

The [historical summary](cargo-notice-review-07e3a7ef.md#offline-replay)
with SHA-256 `63888df8d5eff284b487ba89d4f5d1960a79a2cea6afcef76fa324e1d2b3d56d`
was unavailable. The full historical comparison remains open.
Two separate reads compared the ten published names with the
current kit. Eight sources had 25 references to ten distinct
supplemental files. The check verified the libm projection and
the absence of zbus-lockstep separately. The original archive
reader verified 486 entries and 14 changes.

| Record | SHA-256 |
| --- | --- |
| Reader | `ea17fcae6690ffff9f8b307ff1f8f5025a9ca7d02f31701a34ce75a73a612e38` |
| Comparison | `9fc15b54cf739ba9883a75a254fdaa2cb82b32f20870654f96d18693552a879f` |

## Linux worker inventory and recovery

The first run used native watches where the observer expected
periodic checks. Exclude that attempt. On the repeat the harness
limited the simulated watch failure (`ENOSPC`) to the periodic
test process. The native control used a separate user ID. All ten
cases passed in each mode. The full repeat returned 80 reports
and 1,025 observer files without diagnostics. A separate read
confirmed the inputs, the 63 schema tests and the result manifests.
The largest active database contained 320,000 mappings and occupied
259,747,840 bytes.

| Record | SHA-256 |
| --- | --- |
| Worker checksums | `4ec408cc2d06f7330f7047b1c486447d82123a1b5edf19595a34b5ea1f89241e` |
| Verification | `6779a5c5e14dcd150700c50392959927bc071b158a67bafd2001159f0b874bd5` |
| Largest history | `ef4f5c9d2a5680f10c122b17130e25ea4baa68d77783fc834064ffcb0ddc0a65` |
| Final checksums | `2e014465d634b7519416ed67c984574b0a46e001e9d57f9a3c005b5ddab99372` |

## Windows desktop inputs

Two clean copies of the ordinary x64 build cache produced identical
graphics diagnostics and compiler records. Both builds matched the
162 compiler units, 43,464 archive entries and 39 native objects.
The diagnostic imports three additional Windows APIs. It remains
separate from the ordinary editor.

The host passed 144 desktop preparation and replay tests. Five
encrypted snapshot tests passed separately, including two using
local storage. The [22-case preflight](../../tools/rust-qa/windows-local/desktop-connection/README.md#additional-offline-and-immich-tests-from-a-cold-snapshot)
accepted the x64 pair, separate diagnostic receipt, NTFS inputs,
video and local container images. Check actual execution separately.

| Private record | SHA-256 |
| --- | --- |
| NTFS inputs | `f8e740b70f4df237f0f8f4e898f919ee39cfa99b99dac300da82ebc08bf9114d` |
| Diagnostic editor | `d8aed4839cae86d582749a09d498fcf7d9872f9a2a45697c3e5f40e45ba6ba94` |
| Diagnostic compiler | `a52f828cacedb76ee8ae363e054f38634dcea0ea9cdf294a7ffa03525c9716a9` |
| Diagnostic comparison | `5aaa1a305199270cb5e2f71516e440e20d58eb9e6f4a813d3e634c81e38c529b` |
| Host tests | `bea59186f8e058a8cb31c0d9635f10b396df0d70bc47dd2487db70663a1f2136` |
| Snapshot tests | `191f3aba50ddcfbcd5edb9326be03973ff331dad2e968775307d79756ea97e15` |

## Windows NTFS inputs

A single offline Cargo job built three test programs using the
regular Windows x64 cross compiler on Linux. The build used a
separate private adapter with a 12 GiB startup threshold and a
10 GiB stop threshold. The lowest observed host availability
was 12,644,495,360 bytes. The guard preserved the storage limits.
The source checks matched 35 handle tests, 16 journal tests and
seven restart tests with the earlier Windows selection.
Check execution and cleanup on the [local guest](../../tools/rust-qa/windows-local/core-worker/README.md)
separately.

| Record | SHA-256 |
| --- | --- |
| Adapter files | `793a546dd8cf2bb8fdff8f64ab2f466ab2dc17cb2001416aedf60a958f6d15bb` |
| Source manifest | `d5f0469434f77ae14bdf0deb516fc0e22661ebcd21a74292842de88df66dbca8` |
| Build | `6d47074b48cde371e87189b3d47a6251424ec8099343317a712d97d5f8550989` |
| Host reserves | `593b2256dd64569ee63954c655cef0b1f7d0e2272d4063b3ff112ed37dbaffa4` |

## Large Linux profiles returned to .NET

The [freelist cases](../../tools/rust-qa/prototype/shipping-handover/large-import-return.md)
used separate 134,397,952-byte databases and 8,272-byte journals.
The exact time and the 100 ns change each resulted in one replacement
upload. Restart and export added none. The .NET 10.0.12 reader
confirmed the clocks, rows, settings and file mapping.

For the [populated case](../../tools/rust-qa/prototype/shipping-handover/large_populated_return.md)
the first host scope request stopped before the product ran because
the session bus was unavailable. The repeat used the verified local
user bus. The database contained 320,000 historical mappings plus
one active photo. The database occupied 282,521,600 bytes and the
committed WAL 20,632 bytes. Rust uploaded one body and retained
row 320001. The .NET readers checked both clocks and all historical
points in 40 batches of 8,000. The original donor and initial backup
remained intact. A separate reconstruction matched 143,680,000
text bytes. The entire group reached its 1,490 MiB limit with no
swap or out-of-memory event. All 521 checksums passed.
These are readbacks. Verify writable desktop migration separately.

| Record | SHA-256 |
| --- | --- |
| Exact time | `bcb687db20a03d511aaa5302c11f88fa0523905db6dbf0761a35d2827ea8506e` |
| One tick later | `68fb0e1c17a5abb8aad5d1f4b00ae9dfcd3d927ed880588a9240bda94244fa35` |
| Populated return | `812570c06440f2c31a287375ee71a46664e48790976b51bf3acc4af25e1c8dc6` |
| Historical rows | `1ad2c3b6b64321da9172faa2ec22b06ac5203bb5eff0f97384a4050240e77110` |
| Full manifest | `336c0fef230a9d813d5c93d1ef7aea0d04dc4fd13afb802801becfa55dc146d1` |

## HTTPS upload comparison

The [production worker comparison](../../tools/rust-qa/prototype/https_upload_reference.py)
ran the Rust and shipping .NET clients against two synthetic
addresses. For a certificate naming the wrong address, each
client sent one ClientHello and no HTTP request. Neither saved
a mapping. With the matching address each client sent the same
three requests over TLS 1.3, uploaded `root.jpg` once and stored
the same SQLite row. The 266 package files and 167 SDK references
matched before and after the trials.

| Record | SHA-256 |
| --- | --- |
| Inputs | `735eaaa366a0a4a34376c82be2b62ca352655f6fa0ed67da0fd4724b6658d695` |
| Comparison | `76d4650facd716458600ae1a77053a45d432e0c11543b6f2ba46e00657b0869a` |
| Manifest | `d366cc6e645d739de2c7febc96d6158e2c2893726ec42011db827dec1ff3bc7d` |

## Installed Fedora login

The [ordinary login test](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#one-disposable-boot)
passed on a disposable Fedora Workstation guest with 4,096 MiB
and no network adapter. The live user enabled login startup on
Wayland. Two greeter events preceded the second session. Before
any foreground activation the original profile received one
upload through the private Immich relay. Both original readbacks
matched. With no tray the editor was visible at login. Close
removed its window. Another ordinary Flatpak launch restored it
with the same editor, watcher, bus owner and checked login setting.
The separate replay validated 16 events and matched the preflight
inputs after allowing for the new trial identifier and seed.

| Record | SHA-256 |
| --- | --- |
| Input list | `08df30fcd363b672e14f7bdf34ccfa5b01924663c762ae7449edf374101bdcd0` |
| Session events | `e32ad93b3f013e1bb2982e629b7a973c19cb150db1bade873c552e94dac89545` |
| Relay | `a855e6fb475e3579df46e13fe7ce2bcfc14e60a093c35e2d7e9ba0abfd5bd5cd` |
| Verification | `b6283c6a102fbea7467e46335203f44a503bdb6921ec6207625679a92fce75b2` |

### Sign out during upload

The [separate guest trial](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#end-the-session-during-an-upload)
used the same package and signed runtimes with a synthetic
loopback peer. Three GDM sessions completed for the same live user.
The peer held the first upload response until sign-out stopped
the ping. At release, 224 ms after logout began, the worker was
still present and the upload socket remained open. The first
mapping was saved before the third login. That session uploaded
only the later photo. A further scan uploaded nothing. The replay
checked 25 events, both saved rows, the account clock and the
identities of the three original files.

| Record | SHA-256 |
| --- | --- |
| Input list | `91d13d264c55b781f50995daec8409ecaea447eeef06a380627098da791f066f` |
| Session events | `0e943acf49004a2ede10feb09c9cfd7499cd7e68cf8e21071212dc59f807159d` |
| Verification | `e71ac9a448b5170b1dd37561d534ca5d888859d9bc3f3afa0781187629b79e90` |

## Writer protection during upload cleanup

An independent source and test review revisited the [open writer
reported at 8eb2be54](safe-fs-review-8eb2be54.md). The [worker](../../rust/apps/immich-folder-watch/src/upload_worker.rs)
rechecks the local bytes inside the deletion callback. It retains
the mapping on refusal. On [Linux](../../rust/crates/safe-fs/src/linux.rs)
the worker holds a read lease through quarantine and removal.
On [Windows](../../rust/crates/safe-fs/src/windows.rs) the deletion
handle allows read sharing only. This addresses the reviewed case
in the two implementations.

The Linux x64 build ran 46 unit tests and 32 [handle tests](../../rust/crates/safe-fs/tests/handles.rs)
under an isolated user ID. All passed, including the two cases
with an existing writer and a new writer during comparison.
The packaged worker retained the original in both scan and live
mode. The live test held the writer for 11.999 s after upload.
The peer saw both versions even with the modification time
restored. No additional upload followed restart. This fixture edits
after cleanup refusal. It does not pause the final unlink.
Keep Windows execution, portal checks and the remaining filesystem
review separate.

| Record | SHA-256 |
| --- | --- |
| Linux test log | `8c44cb73f4efba9ada7ed8aad37aea9bcc2f0605a94a922516462e90c6a84e6f` |
| Build and test hashes | `47376e276ee7567bd1fd8434bac3c6d431a1fc4267eba8c48badd60b552fd4d2` |
| Worker cleanup comparisons | `8a54bb5fc47910bf21710cda186b1d758320d0b0d6aee10533c313765b5bdd3e` |

## Linux resource comparison inputs

The [x64 observer](../../tools/rust-qa/performance/product/README.md#private-x64-packages)
initially refused the new receipt. After adding its exact revision and
digest, 14 tests passed. The input check verified the original 3.0.4
Flatpak, its detached signature digest, both runtime deployments, the
candidate and the two render probes. The signed reference commit is
`abeebe13b83cc4b8246fb4a8715daddce7f3dd4bf52861ae4ca33b06755104da`.
Run the measurements on the idle host.

## Windows power loss after acknowledgement

The first local checkpoint attempt used the same 3,072 MiB
provisioning recipe as the [lost response trial](#windows-power-loss-before-the-upload-response).
The first cut occurred 30.573 ms after the import signal with
328 disk flushes recorded. During the next boot the host command
exited with status 143. The cause was undetermined. The VM was gone
and the guest slot was free. The nine remaining temporary entries
were identified and removed separately. Keep the incomplete report
and exclude this attempt from the recovery results.

| First attempt | SHA-256 |
| --- | --- |
| Import acknowledgement | `830a60a4d2647cf5a63a5a45c3436e7eb9cb55075ca9bbd6067bd46d406c6756` |
| Import cut | `b44afc91178fd62fe017221d918510120b67ede3333deb6544809414feb31995` |
| Interruption | `adfe89df01b2d3e52db9bce4f0c2e3c59eee6c69a31186a43080de6c4d732870` |

The fresh repeat ran under a separate local user service and
passed four boots on the same encrypted disk. The supervisor cut
power 20.052 ms after import acknowledgement and 21.005 ms after
transfer acknowledgement. The recovered checkpoint matched both
hashes. The two scans after recovery made no further upload. The
complete trial recorded one new upload and zero repeats. The editor
exited normally and the supervisor removed the scratch directory.
Separate verification reproduced the result.

| Repeat | SHA-256 |
| --- | --- |
| Installation | `578392ca36ffffc6b2d0769bff16d9c9b80b0277fa59cf5933b4eb1863a24a5e` |
| Import cut | `90eae67ca2b715b5a47cc98e3983eed166caad4f3a1aec1e43f7a100c6f11bb1` |
| Transfer cut | `93a981eac8cc904a8d1785534e372088347e969e32e4a52f3f0e98b28f3af1e2` |
| Recovery | `b718aa2bf01720a8e5a5ff5d098e2231214def545908b9bd94a402d2532c6ed5` |
| Verification | `9997365a4f2e91947c40b29b249887088b01521afc9eec362a845d17c772134a` |

## GNOME x64 desktop results

All 119 product cases completed. The original comparison matched
118. For the album error, the host registered a native inotify
watch where the historical control had used periodic scans. The
first local comparison exited 1. Its exit and evidence remain
unchanged. An independent reader reproduced that discrepancy,
accepted only the changed image digests and observed watch mode,
and checked the 18-second recovery path, the same watcher, both
languages in AT-SPI, the corrected upload, notifications and three
screenshots. It also checked the other 66 local reports.

| Group | Cases | Scope |
| --- | ---: | --- |
| Local | 67 | Includes Job Notebook alongside the product, IME and Orca in German and English |
| Portal controls | 2 | Stock folder grant and locking |
| Container comparisons | 31 | Private Immich and local fixture cases |
| Installed | 8 | Includes both open-writer checks |
| Service | 8 | Includes profile history and interrupted updates |
| Signed | 3 | Includes the direct and installed 3.0.4 comparisons |

Both [installed writer cases](../../tools/rust-qa/prototype/flatpak/README.md)
preserved the edit and showed a quiet restart. The stock portal
refused the unprotected read. The separate qualified portal
refused cleanup over FUSE. Keep the [live menu and tray checks](#gnome-tray-and-menu)
outside the 119 cases. The waiting terminal exited 143 during the
signed helper build. The separate user services finished all
groups. The combined readback matched the recorded digest again.

| Private record | SHA-256 |
| --- | --- |
| Local comparisons | `6ffc0234e5fa515f5b21b7b22df0130823d676f765fb713ebebccc8413b1b0e9` |
| Stock writer | `01d6be8209d752947928b6e77f805b92d6cc9b790c1ca31dc4c1e35e05c641b8` |
| Qualified writer | `dd909f0a4fc2a66e9aadbe3f04bddc482673a80e4286e3c09d115ad9f82312be` |
| Signed comparisons | `08e9a8b46ce8c768d8a263ad6814aafe716d32e58f0a6d135e3f311a6b401f67` |
| Combined result | `3fac3aa994b82133051842608df1808cf06e8f2fc1b7af48dcf5546e55db74bd` |
| Review manifest | `8f1c8e072e58e401d6da61979ba57cbb6e43a62c1c1a2f0e6853aaf09e153af8` |

## Writable Linux desktop handovers

Three isolated [desktop exchanges](candidate-checks.md#return-to-the-signed-linux-desktop)
used the pinned 26.08 runtime and original signed .NET 3.0.4 package.
The first preparation expected four extra tests from a different
observer. It stopped before product execution. The fresh preparation
verified 58 tests, 2,485 unmodified project files, two original
shipping inputs and 20 package checksums. All six .NET sessions
exited successfully.

- The import trial recovered an interrupted rename, refused a second
  profile copy and returned both mappings after two Rust sessions.
- The installed trial checked the refusal of an unsafe direct copy
  and guidance in both languages. The portable return after removal
  and the final signed session recorded three distinct uploads.
- On the same profile the database alone contained one mapping.
  The signed desktop recovered the second from the 16,512-byte WAL.
  The account clocks advanced across the handovers.

A separate replay reproduced the verified result. These were
functional trials on a shared host.

| Record | SHA-256 |
| --- | --- |
| Inputs | `13b1e75401bd0005bc584449fd9044c58cfcf29c265a2ea59160cb16044e1989` |
| Verification | `cdec0cbe74bb9a7ad029938328f7d2fa4b993e83fbbeb6b880261338d5be82fc` |
| Review manifest | `a220ca0f074b2849d0054ab81cd1f189cfd5eb3be11b0e545fb62eae1f8f4c78` |

## Windows Server Core on NTFS

A fresh disconnected guest ran seven read-only jobs as LocalService
with 2,048 MiB of RAM. The first job passed the [58 selected tests](#windows-ntfs-inputs)
including both open-writer cases. Five jobs used the packaged worker
for eleven cases covering connection history, stop, status and deadline,
realtime history, encoded inventory, large album directories, restart,
final inventory, reorder and legacy scope. The older journal came from
the verified `9bada23` package.

The last job passed eight transfer groups in ten calls. Those groups
include fifteen album cases, four keep variants and a stop case also
present in the eleven reports. Do not count the stop case twice.
The live writer stayed open for over eleven seconds. Both originals
survived and restart made no further transfer.

An independent reader reproduced the report from 58 evidence files,
both ZIPs and the source tree. It matched all seven serial segments,
the same NTFS volume, 22 result records and seven successful exits.
The temporary discs were already gone. The reader compared their
input records and saved digests. Windows acknowledged shutdown,
QMP reported a guest shutdown and the image check found no errors.
All 54 resource samples passed the guard. The supervisor released
the guest slot and scratch space. This covers the worker on NTFS.
The standard desktop and installer require separate results.

| Private record | SHA-256 |
| --- | --- |
| First job | `9bbe6e3bebf2a6109399df153ad078bbfdb9e775a46976e45eb0aee989b219e4` |
| Transfer checks | `7825d47722c26ba3012bdf5d6498590aec688a2642988b546311995afa37b2d4` |
| Cleanup | `dd6ecc75f1f8b7e2edc55db47d54f5d0898677c10d22d49a753d6cdc024aeed0` |
| Independent report | `9dfed8dd8578bde038098d6ae75f6c69172797e27e60f3ee3649e912fc5caa7e` |
| Independent manifest | `6d5cff916ff03ad19ac3bf860b4e3bc4fdadb8c43db1d67789f89100d8129774` |

## Two Linux data consistency failures

Independent migration and filesystem reviews identified two new
intervals. Both reproduced with the original packaged x64 worker.
Exclude this revision. Preserve completed checks and ongoing Windows
observations as controls for later builds.

### Existing WAL during startup backup

After one upload committed, the observer stopped the watcher before
a clean exit. During the next scan it paused the process when the
new backup contained `snapshot.partial` and moved the original
WAL and SHM aside. Twice startup failed and a separate description
read an older clock from the main file. Neither run had a separation
marker. Returning both original files restored the committed clock.

The [Linux writer](../../rust/crates/ifw-persistence/src/initialization/displaced_wal.rs)
now holds the first observations under the profile lock, including
an abandoned journal selection and a failed backup. Only a successful
truncate checkpoint releases them before SQLite removes the files.
The new [four paths](../../rust/crates/ifw-persistence/tests/stopped_wal.rs)
cover abandonment, initialization, a second detection and replacement
with identical copies. The original implementation failed on abandonment.
Both mid-backup repeats with the debug worker blocked the stale read.
After restoration each reported the original clock and an unchanged
file on retry. The peer received one upload per profile. An independent
review of the change confirmed the earlier selection. Loss before that
selection and failure to persist the marker are outside this guarantee.

### Download edited before the first mapping

The packaged worker wrote the local edit's 49-byte size and modified
time against a 19-byte remote original. Two separate scans left the
server unchanged. The edit survived locally. Editing only after the
scan produced one upload. Repeating the [publication test](../../tools/rust-qa/prototype/README.md#edits-during-download-publication)
with the packaged worker failed on the initial mapping in the in-place
case. The new [sync path](../../rust/apps/immich-folder-watch/src/upload_worker/reconcile.rs)
captures size and time after setting the private payload's timestamps.
It still checks the published name and file identity.

The debug worker passed all four cases. Both edits uploaded once,
followed by a quiet scan. The unchanged file stayed quiet. Replacing
the file produced a scan failure with no mapping. The first observer
draft required a successful process exit even for replacement. The
corrected observer requires exit 1 and both failure messages there.

### Local regression checks

The offline debug workspace passed 621 tests outside safe-fs,
including 25 journal, 42 recovery and eight published restart tests.
All 78 safe-fs tests passed in a separate container. The four TLS
cases omitted by default passed using the isolated peer. All 41
workflow guard tests, formatting and Clippy on the two changed crates
passed. The upstream hyper-util timer warning remained. The debug
worker also passed 19 shutdown and ten export and error cases.
These checks do not qualify a new package.

| Private comparison | SHA-256 |
| --- | --- |
| Startup before | `c84043df5a7e26cdafba3ec55a0b0fad6cd7cdb7cb410d7236f7e811b0882be1` |
| Startup after | `c9f93f9d1b47f427b2f5c40c8a6b3c1cbb042841b8cec1b4b77d72703a9c26b8` |
| Download before | `d0d778ba1a74e5a35d6542b2a4c2cf6b55bdbb76d44827d5b4c2e33f9a26683f` |
| Download after | `aae370939b72283d7ecad7eec930f171e2decc8dd178c62100e15e34d89a5ea6` |
| Debug worker | `d1f2b99000dcf184e78f5043dfd1bee42887a9bf04c36a8fa2293dfa5dde9829` |
| Shutdown | `3451a593e3922dfc2278d9bfae1df87c4dbcdb49769d9570229edb253c2fbc0b` |
| Export | `8a1996e46ab34d8a4e56d8c8a5393f3b997ac2a99a7c791642d0d958d47c2d9f` |

## Windows desktop restores

The following three completed children used the excluded Windows x64
portable package under a standard account. Each original COM1 report
matched the saved result and each private profile was removed. These
are individual observations from the 22-case series.

During [sign-out](../../tools/rust-qa/windows-local/desktop-connection/session_end.md)
the peer accepted the original and withheld the reply. The same account
returned. The original file and metadata survived. The replay received
the original ID as a duplicate and the next file uploaded once.
A final scan found two unchanged files. The trial does not establish
a graceful process exit during logout.

All four [pipe cases](../../tools/rust-qa/prototype/editor-disconnect.md)
reported EOF before the reply and watcher exit 0. Each first restart
uploaded one file and each second restart uploaded none.

The [NTFS comparison](../../tools/rust-qa/windows-local/desktop-connection/ntfs_unchanged.py)
locked all 8 MiB of the downloaded photo. The two control reads
returned error 33. The locked and released scans each reported one
unchanged file. The digest, file metadata and account time stayed
unchanged. No mutation reached the peer.

| Trial | Original COM1 SHA-256 |
| --- | --- |
| Sign-out | `bad7b3650334e164fcf8b7dd398bb2f78be369effbb63c95dfdad4b2b23ba125` |
| Pipe loss | `1e545706befde631fbec66a2a379184e44c8fa05f144f9101a14befb08e0cdd6` |
| Locked photo | `651402690b0c9cec6e3aeed000d8374b29d75aef0e91ca3a884a3ee0cdb31f6e` |

Four additional children completed on the same excluded build.
All four original COM1 records matched their saved results. The
desktop without a tray minimized and restored the same window and
process. Both editor exits were zero. The offline album trial left
one membership and recorded no remote mutation in the desktop case.
The interruption trial retained the intent at both the before-move
and after-move stops. The connection history trial recorded five
entries on each launch, eight probes, no upload, no mapping and no
account clock. These checks supply no result for the new binaries.

| Trial | Original COM1 SHA-256 |
| --- | --- |
| No tray | `b95086a466e2cc9d645d012335df983fcabcffafc9dbc3f94f0890b48180fa98` |
| Offline membership | `b51f29c2a6cac80496474e22b4191ecd1eb951a52a7741052bc1848bfb51439b` |
| Interrupted membership | `dc171e7e66b8a42913c6360c093e4bf68ff8defa5ef03227e25fe581f8d39ce4` |
| Connection history | `ee411480b922044d9e9495be04723fb83f4310eb37a12be83dc3c387f07ed66a` |

The eighth desktop restored the connection details after a 503.
The same standard user saw the failure detail and, 30 seconds later,
a reachable server with no remaining errors. Logging was off.
There was no upload, mapping, account clock or successful sync time.
The editor closed with code zero. The verified COM1 record has
SHA-256 `657f655c62a0a5d4a0135061249509b4dc75268f03111137c4a37261efeb72be`.

The ninth child passed the permission checks for album update, asset
download and asset read. Each optional setting applied. None of the
blocked drafts was saved. Changing the server URL caused no connection
or request to the replacement before a key was supplied. The replacement
received one upload and the original received none. The original COM1
record matched the saved result and has SHA-256
`a4bc02d670e75533cd6770da2f12f100608e85c0399a94e70b3c17d4231d2170`.

The tenth child restored the same minimized editor, draft, keyboard
focus and watcher. Two Restart requests resulted in two watcher
starts and stops in total, including the original. The separate Quit
with a saved check pending had one start, one stop, no mapping and
no upload. The original verified COM1 record has SHA-256
`350747ce6044a889567ef45667cb142cab7f0c3f2c7b55dcf7ae088a88bc820f`.

### Interrupted batch

The eleventh child reopened the saved event log target. Both the
initial settings and the original backup matched. The reopened YAML
matched the changed file. The verified COM1 SHA-256 was
`042564582ab0e22673ac9dd975f22b99797a45e35157a57701ce02b1bd1a3137`.

The batch stopped while preparing child 12. The observer checkout
lacked the portable NVDA input. No reader ran. The first eleven
children each had a matching native result, accepted UI report,
acknowledged shutdown and completed cleanup. The parent recorded
failure and scratch removal. Keep those eleven results as individual
controls. They do not establish a batch pass. Use the corrected
[preflight](local-1e7ddbf0.md#screen-reader-input) before starting
the complete selection on the new product.
