# Installed files in the Rust MSIs at ac066754

The [two 0.2.2858 packages](candidate-artifacts.md#new-windows-builds)
have nine installed file conclusions and one embedded action conclusion
each. Both match the corresponding entries in the
[earlier decision reader](../../tools/rust-qa/prototype/msi/check_snippets.py).
Four further records in each companion describe supporting material.
This comparison leaves the three other installed files and both package
conclusions at `NOASSERTION`. Preserve the original companions.

## What matched

For each target the comparison read all twelve files from the actual
cabinet, matched their sizes, SHA-1 and SHA-256 values to the MSI and
companion records, and compared the eleven portable files byte for byte.
It read `Binary.IfwProcessGuard` separately. The [historical x64
ZIP](candidate-e2845a6c.sha256) with SHA-256 beginning `f910e27d`
provided a second cabinet. The x64 starter, message DLL, project license
and guard were identical across the two installer generations.

| Observation per current package | x64 | Experimental ARM64 |
| --- | ---: | ---: |
| Editor link inputs / mapped native objects | 178 / 39 | 178 / 31 |
| Editor target libraries with direct Rust code | 74 of 127 | 72 of 127 |
| Worker link inputs / mapped native objects | 184 / 61 | 186 / 49 |
| Worker target libraries with direct Rust code | 66 of 128 | 64 of 130 |
| Worker code bytes compared outside relocations | 6,795,856 | 5,732,364 |
| Editor / worker data ranges located | 19 / 23 | 19 / 23 |
| Original notice members / source excerpts within them | 1,646 / 1,130 | 1,642 / 1,129 |

The [editor link check](../../tools/rust-qa/prototype/msi/editor_terms.py)
matched nine function groups. The data check reconstructed 54 tables
covering 104,144 bytes, located all five fonts and resolved the two
Unicode tables separately in each of the two text routines. The cursor
lookup matched all 36 names. The [worker comparison](../../tools/rust-qa/prototype/msi/worker_portions.py)
used the original link TAR and map. The 23 data ranges cover the Brotli
dictionary and decoder tables, Unicode width tables and ICU literals.
All 42 x64 ranges moved since `e2845a6c`. Each retained its exact bytes
and occurrence count. Positions in the private report start at one
and include the last byte.

## What can be reused

The x64 [notice inventory comparison](../../tools/rust-qa/prototype/msi/recipient_decisions.py)
passed directly against the historical x64 cabinet. It checked the
`libloading v0.8.9` projection and regenerated manifest and portable
SPDX data. The notice guide changed only by revision. Both current ZIPs
reproduced from sorted members. ARM64 shares 1,640 original paths and
bytes with x64. Its two other members are the MIT and Apache texts of
`windows_aarch64_gnullvm-0.52.6`. Both equal the corresponding x64
texts. Each current target also matched its own earlier portable texts
at `1e7ddbf0`.

The [source passage checks](msi-excerpt-decisions.md#source-passages)
matched twelve ranges per target against eight files from seven crates
in the current x64 kit. These cover the four named excerpts, both
supporting ring C passages, four W3C passages and both futures-channel
corrections. Keep the two distinct `LicenseRef-Sun-2004` source texts
beginning `4607899c` and `ae36b873`. Their permission clauses match.
Keep both MinGW public-domain identifiers even though the underlying
disclaimer bytes match.

The committed `check_snippets.file_terms` reconstructs the historical
sets for both architectures. The installed material supplies text for
all 17 notice references and all 19 x64 or 20 ARM64 aggregate references.
The [44-term notice selection](msi-excerpt-decisions.md) therefore has
matching source material for intact accompanying copies on both targets.
The term sets and matching source bytes do not authenticate the earlier
individual SPDX ranges or their comments.

## Remaining decisions

| Record | Work needed before entering a new conclusion |
| --- | --- |
| `third-party-notices.zip` | The [new range review](msi-rust-notices-ac066754.md) resolves the intact accompanying archives for both products. Keep the 46 factual labels separate. Preserve the original companions. |
| `immich-folder-watch.exe` | Reconcile the [28 / 26 editor terms](msi-editor-decision.md) with the current source, registry and direct and indirect library selections. Relative to the historical x64 compiler receipt, `src/app.rs`, `src/controller/log_portal.rs`, `src/graphics.rs` and `src/language.rs` changed. |
| `immich-folder-watch-worker.exe` | Recheck the [20 / 19 worker terms](msi-worker-decision.md) against the current worker and shared sources. Match the separate header-omission control for 13 / 21 compiled members. Twelve x64 ring object hashes differ from the historical cabinet receipt. |
| Installer package | The [database and cabinet review](msi-rust-schema-ac066754.md) identified an invalid advertising action. Recheck the corrected products and recompute the aggregate from all twelve files and the guard. The earlier 46 / 47 terms describe the WiX products. |

For an exact [historical replay](msi-decisions-e2845a6c.md), the local
comparison lacked the [paired transfer and decision ZIP](candidate-artifacts.md#named-imports-at-e2845a6c),
including the earlier ARM64 cabinet, `link/worker-headers.json` and
`spdx/e2845a6c/{x64,arm64}.spdx.json`. Use the pins in
`check_snippets.DECISIONS` for those two documents. A fresh assessment
can use the current products directly. Keep it separate from historical
evidence. Neither route resolves operator history or authorizes distribution.

## Private comparison records

The four records below extend the [original Windows comparisons](candidate-artifacts.md#windows-comparisons-at-ac066754).
Their hashes identify the observations. No private payload or extracted
license text belongs in this record.

| Record | SHA-256 |
| --- | --- |
| Cabinet, library and byte comparisons | `8ddc6eef27c994101b1f1bb9a02f43a38316ad0cd40cf6dd49583301a6757d19` |
| Source passages and reference index | `152701db44c22bc4566b07e49326a0a3e0d5739452f39b6625bfbbf4b5557abd` |
| Earlier term sets and current reference keys | `6791efb3576f737148552f533b28fa3ab8c6d3a182dd7cb2e7d2e666e857d1e3` |
| Unicode callers and cursor lookup | `d9a363dd43e02922f2a08ce404f94d632b65afcbc8629ca13e9fda847ed268a0` |
