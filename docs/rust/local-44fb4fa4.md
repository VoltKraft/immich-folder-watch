# Private package checks at 44fb4fa4

The [product revision](https://github.com/VoltKraft/immich-folder-watch/commit/44fb4fa42b348de1486359c37bc80fbe2d0d8920)
counts each eligible upload path once. The [failed control](local-98cc6afe.md#overlapping-batch-failures)
sent 30 requests for 18 originals. A source that retains its files
prevents an overlapping inbox from removing them. The journal tracks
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

All 27 local regression steps passed. The 817 Rust checks comprise 331
library tests, 261 application tests, 134 desktop tests, 78 filesystem
tests, nine Notebook tests and four TLS cases. The filesystem trials
ran under an isolated unprivileged user. The 36 Python tests and six
loopback checks also passed. The local verification record has SHA-256
`509b9ced4df415b7fd8aff423850e887456b23577b6bcd8cbf394b004b2aa77a`.

## Linux upload batches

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

On the host, 40 snapshot tests and eight session tests including
PowerShell passed. The preflight verified all 22 mixed cases and
both guided migration groups. Staging also succeeded for resource
measurement, input methods, display changes, the paired desktops
and three folder modes. The paired test checked the two Linux image
hashes and all three test photos.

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
