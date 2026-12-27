# Compare the 18 Cargo source identifications at bb98cf11

This private, offline check compares the [documented source decisions](../../../../docs/rust/cargo-notice-review-982ec3a9.md#source-decisions)
at `982ec3a9` with the four-target file review at `bb98cf11`. All 271
aggregate Cargo SPDX conclusions remain `NOASSERTION`. This check
makes no decision on linking or distribution. It writes one new JSON
file and leaves the packages and their inventories unchanged.

## Reproduce the comparison

Use Python 3.11 or later from the repository root. Start with the two
original [file reviews](notice-inventory.md#trace-the-open-records-to-individual-files)
and the existing source decision table. [The reader](cargo_history.py)
pins the SHA-256 of both worksheets and the table rows. It rechecks their
internal references. The original source archives, installed payloads and
compiler receipts are checked separately by the file review and the
[Cargo ledger](cargo-review-ledger.md#compare-a-later-package-with-the-acknowledgement).

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
base=artifacts/rust/prototype
control=982ec3a9725a353a7140da1e1c8948528c978d6e
candidate=bb98cf11ca2b64e9f710f77fe8d7f1dbee013170
old="$base/$control/local-1213/checks/notice-files-01.json"
area="$base/$candidate/local-1214/checks"
new="$area/offline-inventory-01/notice-files-01.json"
out=$(mktemp -d "$area/cargo-history-XXXXXXXX")
python3 -IB -m unittest discover -s "$qa" -p test_cargo_history.py
for run in first second; do
  python3 -IB "$qa/cargo_history.py" "$old" "$new" "$out/$run.json"
done
cmp "$out/first.json" "$out/second.json"
sha256sum "$out/"*.json
```

The expected report SHA-256 is
`27a879896e93f9913cd05fc08020ab0ea8e65f645716c176921359579a425720`.
A changed input requires a new comparison with its own evidence. The
command rejects existing output files.

## Read the results

For each of the 18 keys, `sourceIdentifications` retains the historical
source expression and the distinct package conclusion. Both worksheets
match on the complete `openCargo` and `fileReview` records for these keys.
The archive digest, target coverage and expression agree with the table.
The [18-key digest](../../../../docs/rust/cargo-notice-review-982ec3a9.md#verify-the-two-inventories)
still matches across 211 source files, 58 target rows and 136 notice
occurrences. There are 220 unchanged keys including these 18.

The remaining 51 keys account for 176 changed target rows, 51 on each
Linux target and 37 on each Windows target. Both ARM64 targets are
experimental. The original crate digests, compiler trees, declared and
selected expressions, target selections, grants and existing evidence
are preserved. The changes are additive in the two worksheet indexes.

| Category in `additions` | Keys | Added evidence |
| --- | ---: | --- |
| `ranges` | 37 | Cited source ranges only |
| `direct` | 10 | Separate notice files only |
| `both` | 4 | Both kinds for renderdoc-sys, skrifa, winit and wl-clipboard-rs |

The report lists each new range by source path, offset, length and
hash, including ranges in 38 newly cited files. The 97 new references
added 69 excerpt notices counted per key. A shared text can serve
several ranges. The 21 added direct notices comprise 20 repository
supplements and the original `half` archive's `.reuse/dep5`. The paths
and hashes identify these additions without counting them again per
target. Follow each key to its [program and target roles](cargo-review-ledger.md#follow-a-row-to-its-evidence)
before reviewing its remaining questions.
