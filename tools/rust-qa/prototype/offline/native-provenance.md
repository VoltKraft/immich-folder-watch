# Linux x64 native objects and their packaged notices

[native_provenance.py](native_provenance.py) connects the
[hosted SQLite and ring object evidence](linked-objects.md) to the
original crates and the attribution files in the portable package.
It takes the compact hosted ZIP, including both checksum lists. It needs
Python 3.11 or later, Git, the original revision's Git objects and three
original x64 Actions ZIPs in the archives directory. Their prefixes are
`rust-linux-inputs-x86_64`, `rust-portable-x86_64` and
`rust-flatpak-x86_64`. It reads local files only. It never runs the
packaged programs, build scripts or source generators.

## Reproduce the comparison

Use the **package** revision for `--revision`. A later workflow revision
may have replayed that archive. Use the independent Actions digest of
the replay ZIP for `--link-sha256`. The control below uses
[run 49082288425](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49082288425),
artifact 16663750139. The workflow at `db0ade09` replayed `df8cb56f`.
The original package digests come from the [Linux replay pins](../../../tests/linux_replay_pins.py)
and their associated checksum manifest. A new revision needs reviewed
pins and its own link capture.

```sh
set -eu
qa=tools/rust-qa/prototype/offline
revision=df8cb56f1ab5c7d5709d3ae00c2622cc06fcc269
area=artifacts/rust/prototype/$revision/local-1213
run=artifacts/rust/prototype/db0ade092c6d1b91a3b24a41c5075acbea7eb93c/local-1213/checks/hosted-49082288425
digest=5fee7156300786378df88b9b25a7b566d7b581fefa9da837b26b98b14e31073b
python3 -IB -m unittest discover -s "$qa" -p native_provenance_test.py
python3 -IB "$qa/native_provenance.py" --revision "$revision" \
  --link-archive "$run/archive.zip" --link-sha256 "$digest" "$area/archives"
```

The [15 controls](native_provenance_test.py) cover mismatched archive
digests, cross-revision evidence, partial or misassigned source excerpts,
a changed translator path, wrong target selection, extraction counts and
inconsistent code byte accounting. For captures with `targetRlibs`, both
programs must supply the table. The verifier matches registry identities,
target names and counts against the two target compiler records. Local
package IDs include build paths, so the independent comparison for local
units uses target names and multiplicities. It checks bounds on archive
members and retained sections against the complete link and rejects
statistics for absent inputs. Earlier captures keep their original report.

For the [extended comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49967196641)
use the package revision `bc7b7918849bf5d16f182fd3b583315599b774b5`,
its `local-1216/archives` directory and artifact `17076913122` with SHA-256
`7b8e59de8f550ac4238edc4f8bec2bc7ae4316ca9b64e0131cf0eaaaa0d0a73b`.
Compare the two `targetArchives` summaries with the
[recorded counts](../../../../docs/status.md#linux-target-archive-readback-at-bc7b7918).

## What the evidence means

The comparison verifies the worker, compiler, archive and index identities.
It reads the original crate bytes from the same `originals.tar` identified
in both the hosted replay and the source kit. The crate checksums must
match the Git lockfile, SPDX document, notice manifest and linked objects.
The expected x64 translation units come from the SQLite amalgamation and
the reviewed [ring build table](../../combined-profile/source_notices.py).
Every object must map to exactly one expected unit in the correct archive.
The report distinguishes all members, extracted members and members with
retained code. It checks each original source hash and the corresponding
source comment ranges against the exact notice archive shipped beside the
worker. Two Fiat assembly inputs refer to the full `third_party/fiat/LICENSE`
file. Twelve pregenerated assembly sources refer to eleven Perl scripts
and their shared x86-64 translator. The SHA-256 and SHA-512 assembly
sources share one generator. The packaged recipe and original notice
texts are compared byte for byte.

Two local runs on `df8cb56f` produced identical JSON including the last
newline, SHA-256 `6a9b99e939d5f2c9b2223090b3bc0609b16be33d3650b6c3b1eb6d8a964bd57f`.

| Archive | Members | Extracted | With retained code | Text sections |
| --- | ---: | ---: | ---: | ---: |
| libsqlite3-sys 0.40.0 | 1 | 1 | 1 | 1,875 |
| ring 0.17.14 core | 29 | 27 | 26 | 90 |
| ring 0.17.14 test | 1 | 0 | 0 | 0 |

SQLite's 169 source ranges corresponded to 161 distinct excerpt files.
The 32 ring ranges corresponded to 24. Repeated text can share a file.
The linker extracted `crypto/crypto.c` with two retained sections and no
retained text. It left `gfp_p256.c`, `p256.c` and `constant_time_test.c`
in their archives.

The original runner establishes object identities and code comparisons.
The compact ZIP cannot reproduce the raw linker maps or account for
relocation targets and data bytes. The table establishes the recorded
generator inputs, without reconstructing the generated assembly or the
complete header graph. The Flatpak build receipt binds the worker and
notices to the bundle. Run the separate [OSTree comparison](../flatpak/inventory.md)
to check its actual files. This check covers the selected native providers
only. It leaves SPDX conclusions and redistribution review unchanged.
