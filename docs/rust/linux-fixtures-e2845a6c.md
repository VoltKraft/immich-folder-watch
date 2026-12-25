# Linux x64 build without six prebuilt files at e2845a6c

This private trial removes the same two [libloading test DLLs](libloading-e2845a6c.md)
and four [wit-bindgen files](wit-bindgen-e2845a6c.md) as the
[Windows trial](windows-fixtures-e2845a6c.md). The Linux archive has
one copy per file. Both Linux input ZIPs contain the same original
TAR and Git pack. The compilation and relink procedure targets x64.
ARM64 remains experimental. Do not execute or distribute the original
fixtures. Earlier uploads and [other source obligations](source-duties-e2845a6c.md)
remain separate.

## Operator preparation

Use a private Linux filesystem with hard links, Python 3.12 or 3.13,
Bash and GNU tools. First [stage the private inputs](source-duties-e2845a6c.md#stage-the-filtered-inputs-together).
Keep `stage` from that procedure. Work offline at the observer root
with 256 MiB additional space. The recipient directory is separate
from both the original and the base64-only inputs.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
kit=$(mktemp -d)
python3 -IB -m unittest discover -s "$qa" -p 'test_fixture*.py'
python3 -IB "$qa/fixture_projection.py" "$stage/sources/projected.tar" "$kit/projected.tar" > "$stage/reduction.json"
cp "$stage/sources"/{project.pack,base64-recipient.patch,native-x86_64.txt,LICENSE} "$kit/"
cp "$qa"/{linux-fixtures.patch,rebuild_filtered.sh} "$kit/"
cp "$qa"/windows/{fixture-recipient.patch,recipient_inventory.patch} "$kit/"
(cd "$kit" && sha256sum --strict -c -) <<'SUMS'
bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a  projected.tar
68efa7796ee9fc54bc8448587a1dd99af9cda5d0fc33de1842c185ffd15c4f63  rebuild_filtered.sh
SUMS
```

Keep the reduction record and the [removal list](../../tools/rust-qa/prototype/offline/windows/fixture_archives.py)
with the source review. The [filter](../../tools/rust-qa/prototype/offline/fixture_projection.py)
replaces exactly two of 486 members. The 484 other files retain
their hashes. The retained files in each crate match the originals.
Both Python versions produced the same 111,902,720-byte TAR and JSON.
The dependency's Windows ordinal tests, Wasm targets and WASI docs
examples require excluded inputs. No such test was run.

## Recipient procedure

Use the [standalone Ubuntu 24.04 procedure](linux-recipient-e2845a6c.md#standalone-filtered-reconstruction)
starting at the second VM with **this nine-file kit**, the separately
verified Rust archive and independent script digest. No producer tree,
unfiltered cache, prior review or original executable belongs in the
build environment. The script accepts the old six-file kit separately.
Keep results apart. Use an empty working directory per run.

The [Linux changes](../../tools/rust-qa/prototype/offline/linux-fixtures.patch)
preserve the original directory path because Rust includes it in build
fingerprints. The actual source catalog has a different hash.
The shared changes save the new source trees and compare the
[historical notice data](windows-fixtures-e2845a6c.md#reconstruct-the-historical-notices)
without restoring any DLL. Only the original registry digest is
substituted in each historical packaging record. Retain the actual
compiler records alongside the reconstructed ones. A new product
requires its own accurate source and package records.

Require the original portable, Flatpak, Notebook, compiler and modified
Wayland results plus the following three new hashes, starting from
the completed Ubuntu build directory.

```bash
set -euo pipefail
cd artifacts/rust
sha256sum --strict -c - <<'SUMS'
d64631b3ce4e9cd1b1ddc1f2b88472e2115e6d91826c2095ca5659f3f8f56db4  combined-profile/runs/candidate/recipient-trees.json
65ee75b2d07eabd19480b47eae7dde41e31d1ec70391b505b750bbce9ddb53ca  candidate/portable/recipient-compiler.json
ad9e0bed1ab5bb8563c26251890a69e198750f5358ba5afe80131c01adea368a  candidate/portable/recipient-consumer-compiler.json
SUMS
```

Use the [private record comparison](recipient-record-e2845a6c.md)
for each original member. Verify ordinary access and independent work
separately. Follow the [modified-editor session](linux-recipient-e2845a6c.md#standalone-filtered-reconstruction)
on GNOME. The hosted [archive replay](../../.github/workflows/rust-linux-archive-replay.yaml)
uploads no files and cannot establish those external facts.

## Accessibility notice lookup

The first local package build at `62bcc557` compiled both applications
and Job Notebook. Notice assembly then tried to read the AccessKit
checksum file under the new digest instead of the original path.
The corrected reader calls the same registry validator as the compiler
before checking each accessibility crate. It verifies the reduced
catalog and preserves the stable path. Separate regressions exercise
AccessKit, AT-SPI and a rejected registry. The repeated Debian build
reused the local Cargo target. Its portable archive matched the
[earlier Debian comparison](base64-projection-e2845a6c.md#compile-package-and-relink-the-filtered-inputs).
Keep this comparison separate from Ubuntu.

## Comparison with retained programs

The [first Ubuntu run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50712695658)
confirmed the AccessKit failure. On Debian the corrected notice
lookup was applied to the existing trial tree. The earlier patch
also had a comment referring to a ZIP instead of a package. The
local build retained the same isolated Cargo target for the retry.
Only the catalog digest differed between each new compiler record
and its historical packaging copy.

| Debian check | SHA-256 |
| --- | --- |
| Portable archive | `3b7cbe641b3fc880e99987a5f481565a91b4b495639b41b78e3733662e9fb38e` |
| Flatpak after import check | `abff36f984d2bb7334070787830c32154dd57b9a2e8801d8b332712e77d53a5a` |
| Job Notebook | `0b9bdb03c651dd9b366c31c9e2dd758e0afb43e96c7a4d2743588b0b069fd710` |
| Wayland relink record | `438b170ee921481bac71a689be34a1525bedf03576084a185dac110c63c31ac3` |

The portable package, Flatpak and relink record matched the earlier
Debian controls. The marker changed only the editor. All 290 compiler
units matched and the worker retained its original Debian hash.
The private observer checked the three original ZIPs against the
candidate inventory and rejected all three Debian program comparisons
against Ubuntu. Preserve those mismatches as negative controls.

The [fresh Ubuntu 24.04 run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50713290847)
at `be012887` passed with the nine-file procedure. The original
portable archive, Flatpak and build record, Job Notebook, compiler
records, reduced trees, modified editor and XML all passed their
checks. GitHub returned zero artifacts for each of the two runs.
The first namespace probe required the [job-specific launcher](rw02-native-gui.md).
Flatpak logged three GLib and OSTree critical diagnostics during
import. The command returned success. The [builder](../../tools/rust-qa/prototype/flatpak/build.py)
compared the imported commit to the exported one and checked its
metadata and files. The [separate import comparison](linux-public-e2845a6c.md#importer-comparison)
reproduced the messages with Flatpak 1.14.6. The hosted result does not establish a successful
desktop session or access by an independent recipient.
