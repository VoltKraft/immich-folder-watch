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
