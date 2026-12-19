# Review open Cargo records by target and program

**Private QA evidence only.** All 271 Cargo conclusions at `01d41985`
remain `NOASSERTION`. The export leaves the packages, notice generator
and SBOMs untouched. Its separate README excerpt is absent from the
four packaged notice archives. Keep the question of what to ship and
the [historical grant](../../../../docs/rust/cargo-source-history-1782c07f.md#history-of-zbus-lockstep)
open for review.

## Reproduce the export

Use Python 3.11 or later on Linux, Git, the candidate's Cargo lockfiles
and the authenticated [Actions archive set](../../../../docs/rust/candidate-01d41985.sha256).
Start with the exact [four-target file review](notice-inventory.md#trace-the-open-records-to-individual-files)
and extracted source TAR. The expected JSON SHA-256 including its newline
is `89853a14a8440c7efb83141dba9134f853a15bea287c6da315a81416e87af39d`.

Run from the repository root in a fresh private directory.

```bash
set -euo pipefail
umask 077
revision=01d419856ec34dfb4d6ad291c8882dbc5d7aa67f
area=artifacts/rust/prototype/$revision/local-1214
qa=tools/rust-qa/prototype/offline
out=$(mktemp -d "$area/checks/cargo-review-ledger-XXXXXXXX")
python3 -IB -m unittest discover -s "$qa" -p test_cargo_review_ledger.py
for run in first second; do
  python3 -IB "$qa/cargo_review_ledger.py" "$area/verified.json" \
    "$area/checks/notice-files-01.json" "$out/$run"
done
diff -rq "$out/first" "$out/second"
(cd "$out/first" && sha256sum *)
```

Both runs produced the same bytes.

| Private file | SHA-256 |
|---|---|
| `ledger.json` | `da0c81d714742bc3a887ab4a7fee51750accbf6d1ffd9a553c653218e90fbfa3` |
| `review.tsv` | `43e4d35cc0c9ebd649b64694344bdbc949bf9b7c9e2df2715b9356c3ec50db96` |
| `qa-only-zbus-lockstep-0.5.2-acknowledgement.txt` | `4d14bbd93697a0ce05dc70fe45e4e9e7a6b53ef1d7550c8c902a056648655873` |

## Follow a row to its evidence

1. Filter `review.tsv` by Cargo key and manifest row digest. A blank
   target column means this variant is absent there. Each matching
   cell identifies the programs with compiler units for the key.
   The four target-specific selections in `ring` give 274 rows for
   271 keys. Count the file and range totals once per key.
2. Find the same pair in `ledger.json` under `variants`. Check
   `units[target][program]` for the actual feature lists, unit kinds
   and compilation destinations. Follow `targets[target]` to the notice
   ZIP, manifest and SPDX digests. The [compiler readers](cargo_inventory.py)
   check the two Linux portable archives and the two Windows payloads
   and their two separate compiler archives. The [notice reader](notice_inventory.py)
   rechecks the original crate inputs from the seventh archive, including
   direct texts and referenced byte ranges. Installed-copy checks remain
   in the original file review.
3. Use the same key in the pinned worksheet's `fileReview` for the
   compiler tree, modifications, attribution paths, observed strings
   and protocol grants. The [excerpt index](notice-excerpt-index.md)
   links a shared text to every referring source. Review the declared
   expression, recorded top-level selection and file-level evidence
   separately. Compiled units alone cannot establish what survived linking.

The [target-aware digest](../../../../docs/rust/cargo-notice-review-shared-07.md#repeat-comparison-at-1782c07f)
is `eaa22eb645d628c9cd582b40c464c08cf4aad1200b9801b105aa881ac62b3eae`.
Of 916 key-target pairs, 457 occur only in desktop receipts, 330 only
in worker receipts and 129 in both. For 96 pairs all units name only
`host`. Both ARM64 builds remain experimental.

The two Linux desktop receipts for `zbus-lockstep v0.5.2` include host
and target units. In the original crate the Tait Hoyem acknowledgement
occupies 128 bytes starting at zero-based offset 3471 in `README.md`.
The export verifies the archive, complete README and slice digests,
checks the slice against all members of each notice ZIP and saves it
unchanged alongside the ledger. The existing packaged 16-byte range
starts at 3600. The ledger records this additional evidence separately
from the 2,744 packaged ranges in 2,020 source files.

## Compare a later package with the acknowledgement

The default control above stays pinned to its original worksheet.
For another historical control with the same build inputs, supply
its own revision and verified worksheet digest. The export checks
the expected absence before writing a separate QA excerpt.
For a candidate with the [reviewed README change](notice-inventory.md#check-the-zbus-lockstep-readme-acknowledgement),
use its own verified archives and recorded file-review SHA-256.
Supply the full candidate commit as `revision`, its local area as
`area`, the completed report as `worksheet` and its expected digest
as `digest`. Use a new private output directory.

```bash
out=$(mktemp -d "$area/checks/cargo-review-ledger-XXXXXXXX")
python3 -IB tools/rust-qa/prototype/offline/cargo_review_ledger.py \
  --revision "$revision" --worksheet-sha256 "$digest" \
  "$area/verified.json" "$worksheet" "$out/candidate"
sha256sum "$out/candidate/"*
```

For the two inventories with the packaged acknowledgement, check
`targets[target].zbusAcknowledgement` against the matching
inventory. The original slice must appear once in each Linux notice
ZIP with the exact source location. Windows must omit it. In this
case the ledger leaves `qaOnlySupplement` null and writes only JSON
and TSV. The source credit does not resolve a Cargo conclusion.

Use the same file review to [compare the remaining 17 single-range entries](cargo-single-ranges.md).
Check the compiler roles, original source declarations, packaged texts and
target rows against the pinned control.


## Replay across the AT-SPI backport

For the [validator-free inventory](notice-inventory.md#verify-removal-of-the-production-validators)
use the same export command with the new worksheet and its independently
recorded digest. Expect no retired Cargo key, no `zbusAcknowledgement` and
a null `qaOnlySupplement`. The two Linux source archives are checked again.
Verify that all eight compiler receipts match the candidate revision and
manifest keys. Compare each Linux receipt against its Git lock blobs.

For a historical replay of `07e3a7ef`, retain its authenticated
`windows-x64-sources.tar`, `verified.json`, original Actions downloads
and the ordinary original source caches for the remaining crates.
`--verified` reads the two retired archives directly from the historical
kit. No retired dependency needs to be restored to the active build
caches. Set `area` to the authenticated candidate directory and `wayland`
to its verified Wayland report. Use the original worksheet and rebuilt
tree report from the same review.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
revision=07e3a7efc245916cccf2236985b6cb91d56fd93c
digest=e41a2570764769a5ccb1aae9ad689ebd9e427fd954d8987b1401f6479e024eef
worksheet="$area/checks/notice-files.json"
out=$(mktemp -d "$area/checks/replay-XXXXXXXX")
python3 -IB "$qa/cargo_license_decisions.py" --revision "$revision" \
  --worksheet "$worksheet" --sha256 "$digest" --verified "$area/verified.json" > "$out/previous.json"
python3 -IB "$qa/cargo_followup.py" --worksheet "$worksheet" --previous "$out/previous.json" \
  --rebuilt "$area/checks/rebuilt.json" --wayland "$wayland" --verified "$area/verified.json" > "$out/followup.json"
python3 -IB "$qa/cargo_review_ledger.py" --revision "$revision" --worksheet-sha256 "$digest" \
  "$area/verified.json" "$worksheet" "$out/ledger"
(cd "$out" && sha256sum --strict -c - <<'SUMS'
a8a0e2dde753d68a5dff00f9105dc61b2320a931c69ef77c3693ff2fe92f7e9b  previous.json
f510eb83cc692f7f3a221704166a718c7928372662278c3fb37888fa88dd8e0d  followup.json
98d1b836796568ba5a26b1a7bf0910b0c610edb1e60801bc261927049885d946  ledger/ledger.json
6033d6c3f278898a165f28a66de5ce291cb6226d7b8e3a9ffcba8f4ee5f5ac3a  ledger/review.tsv
SUMS
)
```

These pins describe only that historical candidate. Reassess the inputs
of a new build independently.
