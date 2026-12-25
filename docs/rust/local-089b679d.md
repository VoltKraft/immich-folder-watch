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
