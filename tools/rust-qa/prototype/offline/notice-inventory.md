# Compare the four portable notice sets and their installed copies

Use [notice_inventory.py](notice_inventory.py) for candidates with the
[separate Fiat AUTHORS file](fiat-sources.md). Run from the repository root
on Linux with Python 3.11+, Git, Flatpak, OSTree, 7z and msiinfo. The script
imports both bundles into temporary OSTree repositories, reads each MSI
cabinet and removes temporary files. It does not install or run the product.

For a new product use the [complete 23-download procedure](../../../../docs/rust/candidate-project-receipts.md#verify-a-new-private-candidate)
first. The example below uses an older product.
Use one complete, authenticated Actions download with the 20-entry
`verified.json`, original ZIPs under `archives/` and extracted directories
for both Flatpaks, both MSIs and `windows-x64-sources/`. The comparison
rechecks nine archive hashes for historical inventories and eleven for
the AT-SPI backport, including both Linux source kits. It uses the checked-in
[candidate digest list](../../../../docs/rust/candidate-artifacts.md) when
present. Before that list is committed, it compares the local
`checks/archives.sha256` with the receipt. The two local records depend on
the original Actions authentication.

```bash
set -euo pipefail
umask 077
revision=de3531ce0c35a39d1c70bb90fb2cb7f1bd9339a1
area=artifacts/rust/prototype/$revision/local-1213
qa=tools/rust-qa/prototype/offline
python3 -B -m unittest discover -s "$qa" -p test_notice_inventory.py
python3 -IB "$qa/notice_inventory.py" --revision "$revision" "$area/verified.json" \
  > "$area/checks/notice-inventory.json"
sha256sum "$area/checks/notice-inventory.json"
```

If using the retained Fedora 45 MSI tools, first verify them and set
their search paths in the same shell.

```bash
tools="$PWD/artifacts/rust/qa-msiinfo/fedora45"
(cd "$tools" && sha256sum --strict -c tools.sha256 --quiet)
export PATH="$tools/extracted/usr/bin:/usr/bin:/bin"
export LD_LIBRARY_PATH="$tools/extracted/usr/lib64"
```

For [reduced source kits](../../../../docs/rust/cargo-regular-2.md)
the inventory selects both compiler receipts from the reviewed revision.
The Linux archive uses `cargo-home/registry/cache/reviewed` and the
Windows archive uses `assessment-cache/registry/cache/reviewed`.
Check 45 credited packages, 85 files, 103 ranges and 68 texts on Linux.
On Windows expect 34 packages, 72 files, 85 ranges and 57 texts.
Both kits carry all eleven modified archives. From `2d29029e` check
[base64 as well](../../../../docs/rust/regular-base64.md) in both Linux
TARs and the mixed Windows x64 kit. Match both preserved license texts,
original checksum, compiler tree and transformations in all four portable
notice archives. From `8a82ffcb` check [two more crates](../../../../docs/rust/regular-fixtures.md)
and the reduced Windows desktop vendor tree. Require the libloading ISC
notice and both dated DLL removals in every applicable program record.
Only the Linux program
records include quick-xml, x11rb and xkeysym. Compare both shader hashes
and the MIT and sample credits for egui-wgpu. Its replacement shader
has no upstream excerpt. The nine-archive review at `1ec515d9`
omits the new Kurbo excerpt in vello_common. Subtract one package, file,
range and text on each platform. For the three-archive review at
`01bab378` also restore the x11rb tutorial excerpt and owner on Linux. Recover excerpts from the actual delivered
files. The top-level archive hash still identifies the upstream download.
Use `sourceProjection.archiveSha256` for the supplied archive. Never
compare a new binary with the earlier source kits.

A successful run writes JSON to standard output. Discard incomplete
output on any error. The report separates these observations.

- `targets` records the portable and installed package hashes, notice and
  SPDX digests, open package counts by type and installer file counts.
  The two ARM64 records are experimental. The ring section compares
  the reviewed build script with each target selection, the original
  archive license with the shipped bytes, and the supplemental authors
  list with the Git blob at the selected revision.
- Each target's `upstreamNotices` lists the supplemental texts by Cargo
  name and version. The check verifies the Git blobs at the package
  commit against independent SHA-256 pins and compares the originals
  byte-for-byte with their archived copies. Each path must belong to the expected
  crate on every target that includes it. This catches omissions shared by every archive.
  At `2f93e483` expect six files for `simd-adler32`, `tower`, `winit`
  and `zmij`. The Tectonic header adds a seventh for `cfg_aliases` when
  present in Git. With the [XKB and parser comparison](../../../../docs/rust/cargo-notice-review-e1b3b728.md)
  expect 13 files under nine keys on each Linux target. Both Windows
  targets have ten files under seven keys. They must omit the two
  Linux-only keys, `xkbcommon-dl` and `wayland-scanner`, and their three
  supplemental files. Compare the three identical MIT texts by path
  and owner as well as digest. For earlier packages such as `982ec3a9`, these files
  must be absent and the report omits this field.
- If the revision includes [the source credit index](../../combined-profile/source-credits.json),
  check `sourceCredits` against the [per-target totals](../../../../docs/rust/rw02-combined-notices.md#reviewed-author-comments-and-upstream-files).
  Verify the 88 original comments through `1782c07f`. With the
  [REUSE update](../../../../docs/rust/rw02-combined-notices.md#reuse-metadata-and-additional-author-comments)
  check 96 locations on Linux and 81 on Windows. Compare
  `halfDep5Sha256` with the original 243 bytes in the source kit.
  For each target check the exact owner, location and packaged text.
  The two additional Linux-only upstream files belong to fastrand and
  wl-clipboard-rs. The four FreeType files and RenderDoc header occur on
  both platforms. Recheck an older revision without these inputs.
- Each target's `modifiedSources` indexes changes to compiler inputs by
  Cargo name and version. Check both `compilerTree.transformations` and
  `verifiedReconstruction`. Either can occur alone. The comparison
  matches the reconstruction receipt to the text embedded in SPDX
  `sourceInfo` by [the portable notice generator](../portable_notices.py).
  Each entry keeps the original archive hash, compiler tree, existing
  conclusion and full manifest row hash. The index includes records
  with a conclusion, so count open records only in `openCargo`.
- `comparisons` covers the six pairs of unresolved Cargo inventories.
  Shared records must agree, except for the verified target selection
  in ring. All their shared texts must have identical hashes.
- `openCargo` indexes each unresolved name and version. Keep the
  top-level selection distinct from the open aggregate conclusion.
  Use the key in each original `manifest.json` for the file-level review.
  The per-target row digest uses UTF-8 JSON with sorted keys, no optional
  whitespace, no ASCII escaping of Unicode and no trailing newline.

For example, at `6d89e7d4` the `egui`, `epaint` and `unicode-bidi`
receipts identify reviewed changes even though their compiler trees
have no transformation list. `accesskit_unix` and `hyper-util` have
both forms of evidence. The `base64` transformations cover two
resources and its existing conclusion remains separate. For an open
entry, compare `modifiedSources[key].manifestRowSha256` within the target
to `openCargo[key].manifestRowSha256[target]`. This traces recorded
changes to a packaged manifest. Rebuilding the compiler inputs is a
separate check.

## Check the zbus-lockstep README acknowledgement

The verifier selects the expected outcome from the candidate commit's
[combined review](../../combined-profile/review.json). For historical
candidates it reads the original `zbus-lockstep 0.5.2` crate from the
authenticated source TAR.
The [source history](../../../../docs/rust/cargo-source-history-1782c07f.md#history-of-zbus-lockstep)
identifies Tait Hoyem and the upstream project. Keep the historical
grant open for review.

* The six earlier inventory fingerprints from `de3531ce` through
  `01d41985` require the 128-byte acknowledgement to be absent on all
  four targets. The verifier reports this on standard error and keeps
  the historical JSON unchanged. The two Linux targets must still
  contain the 16 bytes at offset 3600.
* For inventories `41bda19222f6e779b8d2652201bd6423debfef50db18ec93a1e20f296b16c187`
  and `1fa82a8a66869ec52d0fe7e22b4ee4dec18452fcfd5673754fa7911562626489`,
  each Linux package must retain both README ranges. Check the original
  128 bytes at offset 3471 against the single member under
  `source-notices/` and its Cargo owner. The Windows builds omit the
  crate and the paragraph. Each target records the result under
  `zbusAcknowledgement`. The two Linux targets must report
  `packaged: true`, the two Windows targets `packaged: false`.

The second inventory adds [eight source comments](../../../../docs/rust/rw02-combined-notices.md#references-outside-readme-license-sections).
Recheck the original crate and file digests, offsets, owners and installed
bytes. Both inventories require the original half REUSE file. Use the
[Cargo review ledger](cargo-review-ledger.md) for per-program evidence.

### Verify removal of the production validators

For inventory `36f93a56003df7e337c46da1eb42380d399de156ad90d58baf70527cd558cfcb`,
the same command checks both Linux `originals.tar` files and the Windows
source kit. Each must include the publisher's `atspi-common 0.13.0`
archive once. The validator crates `zbus-lockstep`, `zbus-lockstep-macros`
and `zbus_xml` must be absent. The Windows compiler TAR digests must
match the reviewed trees. Historical upstream references in original
manifests and test-only attributes are expected.

Expect no `zbusAcknowledgement` field or retired Cargo owner on any
target. Both Linux records under `modifiedSources["atspi-common v0.13.0"]`
must retain the [review](../../gui/flatpak-accessibility/atspi-review.json),
the original MIT grant and the five changes yielding 57 compiler files.
Windows packages must omit that Linux dependency. Run the following after
the new archives have been authenticated, with `area` set to their fresh
directory and `revision` to the full binary commit. Keep earlier historical
reports separate.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
out=$(mktemp -d "$area/checks/atspi-XXXXXXXX")
python3 -IB "$qa/notice_inventory.py" --file-review --revision "$revision" \
  "$area/verified.json" > "$out/worksheet.json"
sha256sum "$out/worksheet.json"
```

Record the digest independently before [exporting the ledger](cargo-review-ledger.md).
A successful check covers the supplied archives. It gives no approval for
redistributing the historical source or a new candidate.

The [earlier review](../../../../docs/rust/notices-review-8eb2be54.md)
explains the open conclusions. This comparison checks the evidence
present in the packages. Additional checks include the
[embedded fonts](package-fonts.md), [native object provenance](native-provenance.md),
[MSI companion reconstruction](../msi/inventory.md) and review of
individual source grants. It makes no licensing or distribution decision.

## Trace the open records to individual files

Use `--file-review` with the same inputs and a fresh report. The Git
checkout must have the candidate commit. The authenticated
`windows-x64-sources.tar` must include the original crate for every
open name and version across all four targets, including Linux-only
dependencies. The script reads selected members in memory.

```bash
set -euo pipefail
umask 077
revision=473eca1e0359b33561aef7531243c9dc78895991
area=artifacts/rust/prototype/$revision/local-1213
report=$(mktemp "$area/checks/notice-files-XXXXXXXX.json")
python3 -IB tools/rust-qa/prototype/offline/notice_inventory.py \
  --file-review --revision "$revision" "$area/verified.json" > "$report"
sha256sum "$report"
```

In `fileReview`, look up the same key as in `openCargo`. Check the
compiler tree, the selected top-level terms and any target-specific
ring inputs separately. The comparison checks the original archive
hash, each attributed file and each cited byte range against the
packaged excerpt. It also checks direct notices in their supplying
crate and repository supplements at the candidate commit. For example,
the misc Wayland binding references a text from the Plasma crate.

`observedSpdxLines` lists strings found in the cited ranges. These can
include examples in scripts. An empty list says nothing about other
parts of a file. The report preserves the existing SPDX conclusions.
See the [four-target counts at 473eca1e](../../../../docs/rust/native-473eca1e.md#source-attributions).
Use the [excerpt index](notice-excerpt-index.md) to trace an identical
notice to all its source locations and target manifests.
