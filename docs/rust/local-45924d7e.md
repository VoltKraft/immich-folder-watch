# Private package checks at 45924d7e

[45924d7e](https://github.com/VoltKraft/immich-folder-watch/commit/45924d7e08441ee5e244d18eb462d8bd6001cc9c)
checks SQLite file identity during an ordinary stop and a settings
restart. Its Rust tree is `8a2534a6250c82ed04887201fcc876eca8e51b0d`.
The [previous product](local-bd979833.md#ordinary-linux-shutdown)
is excluded. Keep all packages private. Both ARM64 targets are
experimental.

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
the original digests for `56a25007`. Repeat the installed handover
on both Ubuntu targets with the updated reader.
