# Private package checks at 45924d7e

[45924d7e](https://github.com/VoltKraft/immich-folder-watch/commit/45924d7e08441ee5e244d18eb462d8bd6001cc9c)
checks SQLite file identity during an ordinary stop and a settings
restart. Its Rust tree is `8a2534a6250c82ed04887201fcc876eca8e51b0d`.
The [previous product](local-bd979833.md#ordinary-linux-shutdown)
is excluded. Keep all packages private. Both ARM64 targets are
experimental. Exclude this revision from release consideration.

## Restart with both SQLite files missing

An independent review identified a gap in the shutdown tests. They
always restored the original files before the next process opened
the profile. Moving both WAL and SHM during an active upload is
outside the [normal profile contract](prototype.md). After detecting
that loss, the worker still accepted the main file alone on restart.

Eight private Linux x64 trials used the packaged worker and separate
loopback profiles. The peer received one photo before each stop.
Ordinary and checkpoint stops all failed as expected. In both modes
a subsequent description showed the prior clock. A scan, with or
without that description, sent the photo again, created both sidecars
and added one backup. Four of four such scans repeated the upload.
The peer counted request bodies. These tests do not establish whether
a real server would store another asset. Both controls restored the
originals first and reported one unchanged file with no retransmission.

| Private record | SHA-256 |
| --- | --- |
| Observer | `8e62de6de26e83f0f25c6aa2569c66db8eba63ac45a2d82d15828d009c337555` |
| Eight cases | `a6187cef90df9f25f1611c28280ee2b925c5f0793f0d453ac9b0e0754f7caf6a` |

## Linux shutdown

The [worker checks](../../tools/rust-qa/prototype/README.md#sqlite-files-at-watcher-shutdown)
passed all twelve cases on the corrected debug worker. A separate
GNOME control paired that worker with the earlier editor from
`bd979833`. Moving both files during the upload stopped the restart.
The observer recorded a close error, one upload, one watcher start
and one stop. Restoring the files recovered the unchanged mapping.
Keep this mixed control separate from a complete package trial.

| Development control | SHA-256 |
| --- | --- |
| Earlier editor | `e7ae718f8e2b8ec564e9a9ae76c524e650b59457bfed99983923b666772c561d` |
| Debug worker | `daa52e1ebfb27d2587ef8aaf0387aa1bd1507bd7adc6b31a68bc6b9c45c34fdd` |
| GNOME result | `b468b8031ac7a7c698d025fa2075e9b047ca2e87d63dc84be16485122b3b4209` |

The packaged worker passed the twelve cases again. With the paired
editor the tray restart failed safely. The error was visible and
accessible. One upload, one start and one stop were recorded. Restoring
the files left one unchanged item. Both readbacks of the separate
shutdown checks agreed. Keep them outside the ordinary GNOME totals.

| Linux x64 package or check | SHA-256 |
| --- | --- |
| Portable TAR | `0567b0850b5fbbf049cebd3787ae446e41492210c3449159ec7bb1e4997273db` |
| Flatpak | `97794b6540b274d9e5970a8794574cd082c6fd953b7278399abad98ee0334a07` |
| Editor | `b907733c865749f94e2817ab8d45b7f48a97ed6e24adf78c63b66ef9315d7ed5` |
| Worker | `a566e7a353f85261af394bcdad3f15decff830e1a0f0438e840032e913b1187b` |
| Manifest of 20 local inputs | `2e1d125a6827c9d2b1e0fbcd84deae87a6b7f1edb01cac572cfb0996680734dc` |
| Worker close log | `4ff7335d2e07633114ca79f03269617cb98c2d080da26d841f004be02929b96f` |
| GNOME result | `6d93ae069cec106e582a1710a17768c96f2d21b2f32b66eaa938527e0ee3509d` |
| Combined shutdown check | `9a33aa1280c6043f8faabc503d48b3a4ee04ab341a244e66771c69b9bcbb09b0` |

## Local checks

Formatting, Clippy and the [offline compile check](codex-cloud.md)
passed. The workspace passed 614 tests and the separate filesystem
run passed 78 under an isolated offline UID. The editor passed 134
tests and Job Notebook passed eight. The additional private D-Bus
and bind mount tests passed in separate runs. Count the bind mount
case once across the child namespace and its caller.
The D-Bus daemon reported an inotify registration failure. The TLS
builder refused an output directory outside repository artifacts.
The repeat in a fresh directory under the required build root passed
all four HTTP tests with trusted and untrusted loopback peers.
The six debug worker checks with isolated loopback peers passed.
Their checksum list has SHA-256
`8536440cb40f4cceb04aba29350fe16c7990228b0a0a29f9f7d72490f2bf969b`.

The [portable regression checks](codex-cloud.md#portable-regression-tests)
passed 29 tests. The independent calculation for 320,000 rows returned
`1ad2c3b6b64321da9172faa2ec22b06ac5203bb5eff0f97384a4050240e77110`.
It did not read an installed database.

### Linux state and recovery

The packaged worker's schema matrix covered 63 synthetic profiles
with 42 expected refusals and ten shared-index-only cases. The
reader rechecked 139 database snapshots. The checkpoint comparison
included independent .NET readback, the mount control, eight
recovery cases and 228 inputs. The 29 portable checks above are
also part of worker preparation. Count them once.

| Private result | SHA-256 |
| --- | --- |
| Schema result | `ce1cf83ccf441e9f74bb89b451b7e3d4edc00641612301cb6f6e853a4839ecd2` |
| Schema evidence | `aed46880d554d7c8e6fde44698bc5009e9d3e8b5eb4bddb58a60356d37943881` |
| Checkpoint comparison | `ca4acfd509ad3461556cfcbd9d653fa6ec2fa7440fe87d36eed91b803915d4c9` |
| Independent readback | `72011541c795306e5881fbc55069b108030155beefba62cb6920fb1f4e91dd02` |

## Automated checks

[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51700858122)
and [native feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51700849476)
passed. The ordinary editor and combined profile passed on
[Ubuntu](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51700849425)
and [Windows ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51700849414).
The [CodeQL reports](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51700858026)
matched the Rust and YAML trees, all 253 source digests and extracted
paths, 40 queries and 20 security rules per target. Windows reported
no findings. The [Linux job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51700858026/job/159821646353)
failed on the two [Digest proxy findings](acceptance.md#linux-digest-proxy-findings)
at lines 28 and 29 of [digest_proxy.rs](../../rust/crates/ifw-http/src/digest_proxy.rs#L28-L29).

| SARIF | SHA-256 |
| --- | --- |
| Linux | `2e8ac7682702233282ae1e905b014fd9bb913719b3e8c540e887388999a06988` |
| Windows | `c836516b94033b01b01c460bd2c6df4b1ad58e5d26a943b5b41cba25aa1583b5` |

At the QA revision `7606cb66`, [CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51704802450),
the [compatibility reference](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51704798724)
and the [reference installers](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51704798723)
passed. The [CodeQL comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51704802461)
again covered 253 paths, 40 queries and 20 rules per target.
Windows reported zero findings and Linux failed on the same two lines.

| QA SARIF | SHA-256 |
| --- | --- |
| Linux | `e0f7999848e6cf8916b888dd876f01c19029cd07c406e0e60698609a99f96034` |
| Windows | `409d7394ae9d56d305a442b57c23f1dffafbfa07b6d08563e2d2bbec0416983d` |

At `b6bb22a2`, [CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51708605620)
and [feasibility](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51708597034)
passed. The [security reports](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51708605667)
covered the same 253 sources, 40 queries and 20 rules. The two Linux
Digest findings remain. Windows reported none.

| QA SARIF at b6bb22a2 | SHA-256 |
| --- | --- |
| Linux | `fb9405fd5e8b6e11c767d7f917d6e741d4dc1ad722224058d8f899918fec0b73` |
| Windows | `fdfea9cd2077ccaf2a700c3debea446595bfff3394e839a1e0ff8e357b4503f3` |

## Build inputs

The anonymous one-commit import and checkout matched Git tree
`54afe88ae73f7696e8a05ccc95fe0dbd85c84515`. The [Windows source check](windows-installer-public-e2845a6c.md)
verified 3,751 paths, 486 inputs and 14 projected archives.
Only the revision and path count changed in the source terms report
from `bd979833`. The early pack SHA-256 is
`1d96a1b5362ed60335f9d1ea13280c4eec2bba69c1ae878daa70a4125cef8e9d`.
The regular TAR retained SHA-256
`bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a`.
The public workflows skipped the private x64 uploads. Preserve
the [operator and transfer checks](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence).

## Native NTFS checks

The [offline Server Core guest](../../tools/rust-qa/windows-local/core-worker/README.md)
ran 35 handle tests, 16 stopped WAL tests and seven
`storage_session::published_restart_tests` on NTFS as LocalService.
All 58 passed, including refusal to restart after losing or replacing
the WAL after close. The application harness filtered out 99 other
tests. The Linux cross-build used the existing LLVM-MinGW inputs.
These results cover the three selected test binaries. The separate
MSVC workspace and Windows installer checks remain open.

The host verified both readings of the serial reports and observed
one job exiting successfully. Windows acknowledged shutdown. QMP
confirmed guest shutdown without block errors. The standalone
disk passed its image check. Cleanup released 7,088,082,944 bytes
and confirmed the temporary tree was gone and the guest slot free.

| Private result | SHA-256 |
| --- | --- |
| Build | `e01bc37dcf584ba5982b823938309305acb61ab3c5f49ed49bd427502bcd94f5` |
| Handle harness | `b3c056f4a36f0ad2983113504db0e7dce7a8bba753a22299ff98e517c8390cba` |
| Stopped WAL harness | `438c41047d433f5ee36bbee425a313544eaf2ad34fe3c0f1d65d2e235378fe4b` |
| Application harness | `2a5930b98bb36e34745527bd9e66cbd856ba9d644da427094409dc4d191daf57` |
| Native result | `070ec5db10d8aa5d2551ec1d49ea7a902e85a61b38cb6cbb57588b02c031c332` |
| Shutdown and cleanup | `6a35c2d1b709d5eb67a10472d3ac979c38a90157d7e40f9f856234396c5a4f5f` |

## Windows portable packages

The Linux builds produced matching pairs of portable ZIPs for both
targets. The repeat check verified the two payloads and version
`0.2.2807` from first-parent history. The start program records were
reconstructed. Neither MSI was built.

| ZIP | SHA-256 |
| --- | --- |
| Windows x64 | `36989bc5821f16969833eec5142557ede8c142214491a9e6dca62186a4faa52a` |
| Windows ARM64 | `9d88093841f7ac6378bc6916226f85f254ce0d7879c13c3766795ffe75a335f7` |

The [offline installer check](../../tools/rust-qa/prototype/msi/offline-msi.md#offline-check-with-the-source-built-sdk)
stopped at the Linux preflight. It checked the inputs for both
targets, 48 tests, four receipt mutations and the earlier database
and cabinet controls. The separate reader reproduced the report.
The [Microsoft prerequisites](microsoft-operator-e2845a6c.md#local-compiler-media-and-build-tools-2026)
for native binding remain open.

| Private input or report | SHA-256 |
| --- | --- |
| Git bundle | `706014e48bc1fd0672d5457afae9cc25e295e259cafcede98740902bee0319c6` |
| Pins | `355fda1f26cf4f0277be36fdd16e046fffed75fe5b942b90f709b8b8543ded4e` |
| Reader manifest | `fdaefc33e20256e670940db0c3e9f2f78d51f9aca6ea4d2b1164f8c29741e853` |
| Preflight report | `90ba8ba3dccaf62c58cde6a336c3d139508b5131c2c53fb14e10b3aa8caf2bdb` |
| Preflight marker | `23c9c3685787326232ab6637e02a49bdfd45e45ee844f0ef10b961eebca9dcfd` |

### Offline Windows x64 reconstruction

A second isolated build on Linux reproduced the portable ZIP byte
for byte. The compiler received the early project, regular TAR, Linux
toolchain and the two GNU LLVM archives. Assembly used the rebuilt
pair and the pinned Rust target metadata. Python 3.15.3 replaced
3.13 in the local script. The producer's work path was recreated
inside a fresh temporary filesystem. Both checks saw loopback only.

The comparison matched all 11 ZIP members, 1,649 notice entries,
four compiler outputs, two links and five digests. Both inventories
have SHA-256 `7ef0ac3a6ca5b4372bb9ebe63f2abb5b536093b2dfd26fdda58bc4569280af0b`.
The comparison report has SHA-256
`ce8a7bc767d94cbba852df235777d3c37a671a6a634c7bfb14fead6792344f50`.
The final checksum list has SHA-256
`d735d3fcf030c2c53a99755d7659cef23716084aa83bea46b8fb5e8a73b829f1`.

### Windows desktop inputs

Two builds of the separate graphics diagnostic produced identical
executables and compiler receipts. The [desktop batch](../../tools/rust-qa/windows-local/desktop-connection/README.md#additional-offline-and-immich-tests-from-a-cold-snapshot)
checks the diagnostic against the ordinary editor compiler and
the local builder. All 82 host tests passed. The reader also accepted
the real diagnostic. The preflight checked all 22 cases, including
the original NTFS kit, video, local Docker endpoint and images.
The runtime batch remains open.

| Private input | SHA-256 |
| --- | --- |
| In-place inputs | `af600bf93b1dd3c82bdb466909daa4cb75926ab5d5933eaf2d01e43671947a92` |
| Diagnostic editor | `472974358769a8339fbfe050bd39b78ceda006385f9538166b2763881b328dbc` |
| Diagnostic compiler | `b59ac3b7c32e36d791de6faeeb7633ca2dce774754d17781202cc9298b90ba84` |
| Diagnostic comparison | `6d71d077145c5d15f0c2d88b7044db73821c0a126e9a25c9ff94b25650e1920e` |

## Linux x64 reconstruction

The offline rebuild matched all twelve files and fifteen profile
outputs. Both relinks and the four separate imports passed.

| Private comparison | SHA-256 |
| --- | --- |
| Rebuild | `66a25c8a260fc3322364e9f825ff66ae002b6b9c91a6aa6f96445e1162e9ac38` |
| Relink | `72962a3f8a9fe2b044ecd9d64155b5fd9e35be587241fbf8d7ea25bea7157dc5` |
| Imports | `18c6730aeb54071768d41b4d4301f482325056566a70e939e4dc7e5261e26e37` |

## Offline filesystem checks

Two ext4 trials covered six boots. Cutting power after the import
and after the acknowledged transfer preserved both mappings. With
the transfer reply withheld, one old row survived before retry.
Two request bodies created one asset. The final scan found two
unchanged files in each trial and sent no further uploads.

| Private result | SHA-256 |
| --- | --- |
| Acknowledged | `680ad3dc86d69693db0619c11f06bf69e3a65b2ccb1d1f65b6b75d56ec300af3` |
| Lost reply | `0e051de1cd1612cf0cd0d997cd2dd290b742350c37631ca829adba5ccf40bc88` |
| Replay | `37c210c84d2926bb081314a752c2bdb3e3007794940a4121d6b060e3c9b71a88` |
| Remount receipt | `04fd9c0535a9b62e0fcff1bb24054bfa5b733cead7ab537fe2fe302a6a19ac9f` |
| Remount result | `025685d157dc7da6f921f02672a0705970d661cdbc52abfb1f5fffdcbc045232` |

A separate [remount trial](../../tools/rust-qa/prototype/offline_membership_guest.py)
used a 1,536 MiB guest. The initial download saved two copies.
Mount IDs changed from 94 to 361. The cold scan and restart recorded
no errors or remote mutations. The guest detached the loop device
and removed the test image.

## Fedora login inputs

The three private candidate tests and 22 end-of-session tests passed.
A first preflight rejected a symlink in the original menu receipt path.
The second attempt used regular copies of the original receipt and
Fedora keyring. Both [offline preflights](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#private-x64-packages)
matched the signed Fedora ISO, two signed runtimes, the x64 Flatpak
and both program digests. Both records identify observer `00ef48f4`.
The ordinary manifest has 28 inputs. The upload case adds the guest
script and four files checked against `d0e8d92e` and the selected
product. All common inputs except the trial ID match. Both reports
retain `verified=false`. The two live login tests remain open.

| Preparation | SHA-256 |
| --- | --- |
| Flatpak receipt | `c403835e2f5bee44488d0386c7dc5babe84bd76fd5c1c826e07c2373f2a99b86` |
| Ordinary login | `ab46631ec9ff6fb0a61e7a8db5a75597cfa206a8fc452c9b974d80d2d043410b` |
| Logout during upload | `579e67a6f02af4c8671eab08ad54741f1b543a5c171953f27c421388d3c16bd3` |

## Experimental Linux ARM64 package

QEMU user mode 11.1.4 produced the private aarch64 build.
As in the [preceding build](local-bd979833.md#experimental-linux-arm64-package),
the Ubuntu importer emitted three GLib and OSTree diagnostics.
Separate imports on Fedora and emulated Debian matched the files,
notices and OSTree commit. Both strict checks and the readback
had empty error logs. This covers the experimental build requirement
only. No ARM64 desktop was exercised locally.

| Private result | SHA-256 |
| --- | --- |
| Portable TAR | `f8509337894d2d10ce5b4e3d5197475e3bdcd8e56b9295ad0eba40e14a26a570` |
| Flatpak | `9b6f23a9102104c99509f7ca886263ad6f04c9133370f184d788b201b842fcef` |
| Flatpak commit | `d63944c7584c0940a670f36115bc7c0c7fd3f30b922df5053198a34acf100345` |
| Verification manifest | `f4834b6796bf8e584203b2708209d5da355a8ac607efc6954432664d2a8f30a6` |
| Strict comparison | `30b248662e3acdad0b626e36a5198ec3163420e12ca4390845b8a457f90321d9` |

## Four-target notice review

The four portable archives passed the inventory comparison. All 193
reader tests passed and the report lists 126 evidence files.
Its 269 open Cargo records cover 272 variants and 1,041 program
rows. The review matched 15,619 compiler files. Preserve all 39
duplicate warnings across the eight graphs. The SPDX documents
have 1,528 package entries, including 1,006 with `NOASSERTION`.
These counts do not resolve distribution rights or installed notices.

| Private record | SHA-256 |
| --- | --- |
| Driver inputs | `2937db0aca64dbba849a66e9ac940211771ecc774c077a4f50b13da5fd13f6b4` |
| Audit report | `77b98ff329e103ff451c8b7ebe03dcb990dfbd95b26ad73069fd3e1ad4f8e9a5` |
| Report manifest | `e1fc4e4ea5d61110af30cf6c851bb4e6a6a04f51209d6c0d433a36c6ddd3734a` |

### Object and import checks

A separate run reproduced both x64 Linux executables and all four
GNU LLVM Windows links from the original linker inputs. It checked
22 SQLite files, 391 ring files and twelve assembly outputs.
The import library rebuild covered three archives, 371 libraries and
20,551 signatures. The independent readback and a second pass over
all 218 manifest entries agreed. Keep these private comparisons
separate from installer binding, source delivery and license approval.

| Private comparison | SHA-256 |
| --- | --- |
| Linux object index | `298da898e7ee667dd50391d27d3d0309ed8fe3a556113d6f417c222f86712d93` |
| Windows links | `ebd92c4f27ea7a697bfd607c73133cefc31d07c8046b8e84ca7522a199dca0eb` |
| Import archive check | `58a1d49056b0a99b8af7a3152195116a6c9dad047587e92baaa3521f15940f38` |
| Readback | `85042edff40fcaf3e7c9748157d0656326ec2651b6d7d9d804527248a8fcd454` |
| Manifest | `a6852fd299a5524fe12b26c6e1e03e7b007fee103767a80b3640fa317e6ae931` |

## Installed Linux worker measurements

The [preceding assessment](local-bd979833.md#desktop-assessment)
used an earlier inventory manifest. At `ac00fb9b` both Ubuntu jobs
passed Mozc composition. Their only failed step was the installed
handover. The prerequisite test still expected the application-path
manifest. The same assertion failed in the local 31-test run.

The 24 files and the [worker manifest](../../tools/rust-qa/performance/worker-inputs.json)
match across `bd979833`, `ac00fb9b` and `45924d7e`. The manifest has
SHA-256 `064812983d3d67031f72b9aefd77c98f4cc193aa5e142d16cadb20460f4c31fe`.
The [reader](../../tools/RustCompatibilityOracle/installed/interop/assess.py)
selects the following test executables for these sources. The product
worker has a separate digest.

| Build | Inventory worker SHA-256 |
| --- | --- |
| [Ubuntu x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51698755172/job/159814828492) | `f058876cfdd582e699627148c5d84c0edae7de7520648b61ad4b60a8f0b57726` |
| [Ubuntu ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51698755172/job/159814828463) | `a906fd259e4479aace015264e6950c66942e8cd23eb6755ab8666408430c5c19` |
| Fedora 45 x64 | `9e8d3ebdccfaa4ed47881a094ff45c4816955351f0ae3c874ae93eb98a39da74` |

All 32 reader tests passed with the additional mapping. A separate
Fedora readback verified the real worker, its GUI receipt, all 24
files and both shipping sources. The older mapping still selects
the original digests for `56a25007`. At `7606cb66` both
[Ubuntu x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51704798740/job/159834588960)
and [Ubuntu ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51704798740/job/159834589227)
passed both installed launch orders and the signed worker restoration
after an upload.

## Hosted desktop checks

At `45924d7e` the [Ubuntu x64 job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51700849440/job/159821677721)
and [Ubuntu ARM64 job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51700849440/job/159821677578)
reproduced both inventory worker hashes from `ac00fb9b`. Both failed
the installed handover prerequisite on the old manifest. The new
mapping first appears at `7606cb66`.

ARM64 passed the mixed-direction test. On x64 the last download
attempt in the [private fixture](rw02-font-coverage.md#candidate-inputs-and-integration)
returned HTTP 503 with `Backend.max_conn reached`. The log identifies
the acquisition step but omits the filename. The visual test never
started. An offline reconstruction using all eight original inputs
matched the previous Unicode table, applied diff, 200 source files
and eight notices. Only the recipe hash changed among the compared
fields. Both Ubuntu jobs at `7606cb66` passed rendered font coverage
and mixed-direction editing. Those runs preceded the acquisition
retry change. Verify the updated recipe separately.

## Fedora menu guest inputs

The live host run exhausted its inotify watches (error 28). The
application did not appear in the live grid. Keep this failure
separate from a fresh Shell. The [guest preflight](../../tools/rust-qa/prototype/flatpak/menu-guest/README.md#private-x64-packages)
compared all 15 driver digests with Git and both helpers and the
observer with the original host record. The desktop and named mirror
drivers differ from the earlier selection at `0a77dce0`. The retained
`media-08` still matched its receipt but failed the current RPM check.
A new strict extraction of `media-09` passed. The preflight records
`verified=false`. No guest menu result follows from this comparison.

| Input | SHA-256 |
| --- | --- |
| Host trial | `e95f9c80e9695424f58b3070001f165ce1ed4361bcdadb883b05d23ca1b6a5e0` |
| Private medium receipt | `d7ce72b841b99d1ded35d637d93f712e226b29144499de0b8cea6a964796e0cc` |
| Seed inventory | `43d532ece5fa152fe96ffbdf7170fae91cff8a120ae0985ce746959d62f282f9` |
| Preflight | `7e67550beeae9d5352dad202e5e93a99c076d8bd33dbcfc1c0aafe3cef59a7e8` |

## Windows power loss before the upload response

The [accepted upload trial](../../tools/rust-qa/windows-local/desktop-connection/powercut/README.md)
used the private x64 ZIP and three boots on a fresh encrypted disk
without a network adapter. The host retained the photo and cut power
23.14 ms after observation, before sending a response. After restart
the second full body received a duplicate reply for the same asset.
The host counted one asset, two bodies and no additional requests in
two subsequent scans. The visible editor exited normally. The offline
verifier reproduced the result after guest cleanup. Repeat on the
replacement package and keep the checkpoint trial separate.

| Record | SHA-256 |
| --- | --- |
| Installation | `0fca415d6cbe2d62a074d40f2159055399266b787ba45ea12b1a63fbc08e1543` |
| Acknowledgement | `0b42ad61cacd9aac49322383917971020a6745566944411ffacd375b3b9e731e` |
| Power cut | `dc6b55e3d5281aa07399817d1392909f801fb9189c2ba4d67321c0ba60d7b03d` |
| Recovery | `d51b78dac36e3429332003849ad761dfe170d74ba9436fefc49813b596b661ce` |
| Verification | `34e21f84f119a0c0c7340c277f36928c5ca9af5fe890507484bca38376186477` |

## Remaining worker controls

After exclusion all 80 worker cases completed on this package.
The independent readback matched the package, 1,025 observer files,
the input and result lists and 34 primary commands in a read-only
container without a network. Keep the original binary and these
results separate from the new worker.

| Record | SHA-256 |
| --- | --- |
| Aggregate | `793934781e6d4a4a9d799a6d7429b2f0669cac87445df3fa2f72c5926aa0e898` |
| Verified results | `24bf2efe08bbf50e294a96dddc9cfdaabb47370c18d7d17444f7dd567885f751` |
| Run log | `739d6f3c7af4c9c6417c51f08831a915f11b04cc160834d06bcea40ded26c20c` |

## Guard against a stale restart

The [private record](../../rust/crates/ifw-persistence/src/initialization/displaced_wal.rs)
uses metadata handles for the database, WAL and index. After
detecting separation the writer reserves and syncs a file under
the original lock, then writes three 24-byte identities and three
32-byte generation values. An incomplete record blocks admission.
The next writer checks the original set and committed frames.
A retry on the same connection uses its live handles so closing
a raw descriptor cannot release SQLite's process locks.

An independent review identified four cases to check. A reader
can acquire the lock just after a failed stop. The writer may
detect the missing pair at startup. The entire family may move
before just the main file returns. Finally a checkpoint can
fail while waiting for a reader. The revised checks cover the
lock transition, startup and all three displaced names. They
recheck file identity even after a checkpoint error. The ordinary
busy test left no record. Concurrent movement during the busy wait
has not been reproduced.

The original settings restart test assumed that only data handles
were open once SQLite resumed. The revised test checks that no
data handles bridge the close, that the data handles return, and
that exactly one metadata handle per file remains on a running WAL
profile. The rollback control requires none while running.

For Rust tree `08515ba2efaef6281dbbc01ccbda052dd7c13f12` the
workspace passed 616 tests outside safe-fs, including 22 stopped
WAL tests. Another 78 passed under an isolated user without network
access. All nine language tests, formatting, Clippy and 41 workflow
guard tests passed. The [debug worker](../../tools/rust-qa/prototype/README.md#sqlite-files-at-watcher-shutdown)
passed all 16 cases. The four additional cases also verified the
separate recovery copies against both original digests. Repeat on
a new package before applying these results to a distribution.

| Debug control | SHA-256 |
| --- | --- |
| Worker | `af926be8f0b7dbd243086c3a6c8b88feb4fb18d68bbef5daa746ab0397c0783f` |
| Results | `5d024c0e17a526341e5c56838ea10829c6f80f0a9fc536ecebb6f30a302f0cd9` |

## Completed GNOME comparison

The private review verified 119 GNOME cases, including the signed
transition. The result digest is
`b4efc98a3683a8020b7811d6cd7f245f7ca003975170e71c3cacfece7accbd49`.
The review checksum file has SHA-256
`31a1a231c02d18159ef3da01214ba27b1b9f865ab3d1bfe462b505001314fcff`.
This revision remains excluded. Keep the host menu watch limit
separate from the guest test.
