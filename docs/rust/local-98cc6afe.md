# Private package checks at 98cc6afe

The [worker change](https://github.com/VoltKraft/immich-folder-watch/commit/98cc6afe2fbe5bb306585a733a246aff424912af)
protects an admitted uploadNew edit while its recursive folder is
unreadable. An overlapping album must leave the previous mapping
untouched until recovery. The [failed control](local-0e273981.md#incomplete-owner-inventory)
reproduced the loss in both source orders. A later edit with unchanged
size and restored modification time after a completed transfer can
still remain local.

## Reconstructed sources

[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51188250757)
passed. The anonymous one-commit checkout and the full local checkout
with 2,772 first-parent commits agreed on tree
`a70d1b630e7d5e0751d55001506bb0641ec47d43`. The worker inputs and four-target inventory
matched the retained earlier copies byte for byte. Offline reconstruction
used 486 local downloads. The Windows staging check confirmed 1,053
unchanged build inputs.

| Private input | SHA-256 |
| --- | --- |
| [Single-commit Git pack](../../tools/rust-qa/prototype/offline/candidate-project.md) | `87b1c90bd09a5ffd3f41941edacd16da5c5c9514a8553a97f08e9975b393968f` |
| Full-history Git bundle | `07872641919ee3ea61719e0e8880d37f8ad347770dd531addc8df9435876f855` |
| Plan for 486 inputs | `168db92d7537aa04508c75c64dfe2247619aa9a99fcf1eb822d32b41c4eef80d` |
| Reconstructed source TAR | `bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a` |
| Worker inputs | `8a24e17ecbcfbb3fd004cac9ab5d8a8ab96bd4ef2b1efa5da4a8bac5031f621c` |
| Four-target inventory | `ec4198467af9b5a3f0c5c6887ab419869cdb3c977059017bd588fd47266596d9` |

Keep the [historical permissions, delivery and recipient checks](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence)
open. All package work here uses private local storage.

## Windows portable checks

Both x64 packaging runs produced the same ZIP from one compiler pair.
The [NTFS inputs](../../tools/rust-qa/windows-local/desktop-connection/README.md#edit-during-an-upload-mapping-commit)
matched the shipping worker kit. Keep host checks separate from the
standard user's observations in the offline Windows guest.

| x64 input | SHA-256 |
| --- | --- |
| ZIP | `39edbfe58b40bff2b64b00c55302cb65ac7ee8798848a81dec6010f038dde3ac` |
| Worker | `4a802c1cb640bbcf7d1f8c26959e55aaaeceed6711442d56d66b8e246ea1e40a` |
| Desktop | `54d447e132721de37c434fb918c65041ded4b6fcde55c160ba1e127ad9f86c98` |
| Desktop compiler record | `e84696e3bbf1bcb6b96b52baab0d3b64159fae34fa0ce397443f5d0608875ac1` |
| NTFS input check | `a2fa208508407b9bf5f04df78c1b6970b873ef14b0086e13358f0386f761d18f` |

Two builds of the separate graphics diagnostic matched, including
the compiler receipt. The diagnostic executable digest is
`0054233b99523e9e5b0843662b45d7bb96cd752c0fbeb75af69012a5c563217e`.
The [22-case mixed batch](../../tools/rust-qa/windows-local/desktop-connection/README.md#additional-offline-and-immich-tests-from-a-cold-snapshot)
selected the matching editor and worker. The 38 host tests and eight
session-end checks passed. Both WPF groups passed input validation.
Test media were prepared for resource measurements, IME, display,
paired desktops and three folders. None establishes a Windows runtime
pass.

The [Windows ARM64 workflow](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51188241214)
passed. The experimental portable ZIP also matched after a second
local packaging run.

| Experimental Windows ARM64 input | SHA-256 |
| --- | --- |
| ZIP | `c3f5c557e59cf10c7a69a594ee8dbcad36d33c36fbcff2e381d76ed683809c8c` |
| Worker | `e2089ead9e20d45c9ccafaace8ee346d8ecbe85533a16b3adf082eb39608be2a` |
| Desktop | `9ff83b552fb2f8b54a9dae1b45a3ffd22b99470d3984ce3799a8c1b234ced297` |
| Desktop compiler record | `b3870bd34b21aa4e4e39479e76b9c566c0432c852e0b1668e0fd844ee8e9e898` |

The Windows support libraries reproduced the prior bytes. Both
private MSI recipes require version `0.2.2772`. The reader checked 48
tests, four deliberately changed receipts and the earlier database and
cabinet fixtures. The preflight record is
`fd88dc49f0e8fcca736d4d850f3499f546f2aae8b2861d2d3560a7c58ffe7d90`.

## Static analysis

[CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51188250791)
covered 252 files with 40 queries per target. Windows reported no
results. The two Linux findings at lines 28 and 29 of
[`digest_proxy.rs`](../../rust/crates/ifw-http/src/digest_proxy.rs)
remain open. The project still requires MD5 and SHA-256 support for
Digest proxies.

## Local regression

The [regression suite](codex-cloud.md#portable-regression-tests)
passed all 27 steps. The combined record
`e3e6417508373ff1d6661a2d85ca8037a9c1ac02db5e273127e7435d1655f83e`
counts 811 tests across the libraries (331), application (255),
desktop (134), filesystem (78), Job Notebook (nine) and TLS (four).
The filesystem runs used a disposable unprivileged user without
network access. The 36 Python tests, six loopback checks and
320,000-row reconstruction also passed.

## Linux x64 package

| First build | SHA-256 |
| --- | --- |
| Portable TAR | `ea8e1aa0fa71f930325b32d45eaa6cf050cb5a7ab1b21381b3ad85c76a75c777` |
| Worker | `e067d84ad42722f106a70463c87aee8588af07abc7cabca02608d0c4cfa1b83b` |
| Desktop | `1c19375f25a5475b59a85b15549d6a9a6739bbdf4833e04e359fdc6d0b90169c` |
| Job Notebook | `4f95b67556282276d1cc2e6934db54b7a61a00bfb89b783817828425a7886b6a` |
| Flatpak | `a07747d242392fc36776b195d713966a190411d6e258f59b0c1c96b2fa9e7096` |
| Flatpak build record | `a3f2fdc8bb60d5c2ae78c6c99bccd41a4cb7bf67e47f71fe4da5c7a239986169` |

The second offline build matched all 12 outputs and 15 review files.
The portable directory and both Flatpak files also passed direct
comparison. D-Bus reported an inotify registration failure during
both Flatpak builds. Check the installed menu separately with a
fresh desktop and with a live guest.

### Incomplete owner inventory

The [packaged worker](../../tools/rust-qa/prototype/upload_new_incomplete_owner.py)
passed both source orders after a 129-level tree prevented a complete
inventory. The old row survived the failed scan. The independent
upload completed during that scan and the edited original reached
the server after recovery. The third scan sent no upload. Every
album request named the edited asset. With the recursive folder
first the worker repeated the album assignment on the third scan.
With the album first it made only one assignment across both scans.

| Watch mode | Upload counts in either order | Report SHA-256 |
| --- | --- | --- |
| Native | 1, 1, 0 | `4b7e876f85727b5f02d61d253e9b9c735231d07f90faec066ee3a0679e660f47` |
| Periodic only | 1, 1, 0 | `aff7b600ac0d2a0f3a13a25ec0f10c7e660d4d282b4105b03c1b077952c00b86` |

### Worker and desktop checks

The three private manifests cover 80 worker results, 24 recovery
results and 12 mapping trials. All passed. The active 320,000-row
history used a 259,747,840-byte database. The recovery tests included
three process interruptions. The later edit after a successful
report still stayed local when both size and timestamp matched.

| Private result | SHA-256 |
| --- | --- |
| Worker summary | `3bf3d2af0c75fd02e62ea1c2c032de77afe62c5da1f0d2daabba30b1f1194d19` |
| Recovery manifest | `2dbe6aa2aba1f79a44707f6420c26d552ad1c099934317c7eca9f3a66270ef0e` |
| Mapping manifest | `325717e150fb4608e1fe7020080fcbe27ae37980810ced5b245ad673e4261f18` |
| Combined manifest | `c12b54e2343d6a00a91f59dd7495b318e29e0a8927764139f9f522a5920ce11b` |

The first six GNOME desktop trials passed with the extracted pair.
They covered the chooser, tray, login setting, first upload, interrupted
first start, HTTPS, video and the three folder modes. Four further
trials passed after offline album removal, an interrupted removal,
an interrupted SQLite transaction and a hot rollback journal.
Orca traversal in both languages, mixed display scales, IBus
composition and rapid activation passed on the same pair.

### Signed reference and return

The [historical comparisons](local-20c5c34d.md#historical-migration-controls)
passed 99 worker and database cases, 16 GNOME trials and 24 historical
controls. An independent reader checked 126 individual records and
reconstructed the IDs, content digest and account clock for 320,000
rows belonging to a former account. The active row was already present
at import. It retained ID 320001 through upload and return to .NET.
This check used saved reader inputs and reports. The temporary databases
were no longer available for a second SQL read.

The signed library readers operated on stopped copies. Four writable
divergent histories retained rows 5 and 6 after one upload and none
on the next scan. The reviewer also checked 20 interruptions, 20
tombstone cases and refusal after replacement of the three large WAL
families. The unknown backup file check alone says nothing about future
database formats.

Separate [installed profile trials](../../tools/rust-qa/prototype/shipping-handover/README.md)
passed the direct handover from the signed reference with three uploads
and the installed update with four. The local host helper was built
in an isolated checkout for these trials. It is not part of the tested
Flatpak. The retired portal comparison passed.

| Private result | SHA-256 |
| --- | --- |
| Historical summary | `7332210d09a5f968ea99f77fdcee568761d31dcd5f7c92ac47dd25746c377d40` |
| Individual evidence manifest | `52919d93e837ce88d2208f150dfe5e0978d88640637b7bab62eb6752a0428d45` |
| Direct handover receipt | `bc31b39a3b76530a95f9db8b13ef53448e54b46b9c28c498bec84efb81224de6` |
| Installed update receipt | `9e1519c5e50f0fc39dbb8b4b73c05117d2fa69c0dd46756490ca8d2c7b5885b4` |
| Retired portal result | `ed2fe62c311a5a3dd6b862d3f79a02d930c525b41b686d20cda85c591c608ff1` |

### Offline comparison and installed menu

The second build also passed the Ubuntu relink comparison for the
editor and Job Notebook. The marker was present in both outputs.
The comparison ran locally and did not execute those modified images.

A live GNOME Shell could not register an export watch (inotify error
28). The fresh-Shell control passed and the profile survived removal.
The [menu guest](../../tools/rust-qa/prototype/flatpak/menu-guest/README.md#private-x64-packages)
and both [login guest](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#private-x64-packages)
preparations passed. The login and held-upload variants checked 28
and 33 files respectively. Boot and session observations remain open.
The host passed 39 login, 22 logout, two private menu, nine mount
and 14 performance observer tests.

| Private result | SHA-256 |
| --- | --- |
| Offline comparison | `7577dfcdca9ab1eb355fe9d9ddd0ab5859c73264d94aff5e37d76f810d9f7852` |
| Relink | `ff38d3e86d257a3bfa17cee3c805dafab0ee1fd051a63fe77ad0452603a3af06` |
| Live menu failure | `ab23167228c5729a25e3ce94b3ef2c2731193ee6f3928c61b78d6ea130c7ab13` |
| Fresh Shell | `d50b2eb626b8caddcc90945bd8f5eb44e299dedf89606aa4e6b92a8063374536` |
| Menu preflight | `c55c61e1a19f963237ed542ee257c48b946bc4093aa02b256809a4c6ff2356a1` |
| Login preflight | `a9524b0342993b5e76e3d986400217b4e5eb358ca85c406000c27466aa7ab19b` |
| Logout during upload preflight | `4f2d1b63121c1d94817be643b2ce1d7019b54fc09f2d4bfb701401d591906594` |

## Experimental Linux ARM64 package

QEMU user mode on x64 ran the ARM64 toolchain. All 11 first-party
crates were rebuilt with a verified dependency cache. The product
itself was not run. The Ubuntu Flatpak 1.14.6 import emitted three
critical GLib and OSTree diagnostics in lines 6320, 6322 and 6324
of the build log. Both Fedora imports and the Debian ARM64 import
using Flatpak 1.16.6 completed without standard error. All 16 files
matched. The inventories agree on 342 Cargo packages, 456 SPDX
packages, 1,934 original notices and five font records.

| Private result | SHA-256 |
| --- | --- |
| Portable TAR | `f2dc1d6a34540312da0dbfdd29be0ce5025777cdaa9fb04a1bef9625f8ba6c09` |
| Compiler record | `c2ed026b4236873db4fa7a881eb125175a096539deb87f69273e844610d219ee` |
| Flatpak | `7945eaa2f79679a32a6b119caaa3318b1b77ebfc70c6b020d9159cf417771238` |
| Strict readback | `74d56f8fb82e455ca3dc2a4b5dec2450552eb6d03d9612b993cc29c58fc2d4ae` |
| Build log | `310778e6dfd8929a3bceb07ae7c1579536b973ea4d7c065eba3d813b5c72f766` |
