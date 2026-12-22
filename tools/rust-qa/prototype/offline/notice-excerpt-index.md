# Find every source location for a packaged notice excerpt

[notice_excerpt_index.py](notice_excerpt_index.py) reads a completed
[four-target file review](notice-inventory.md#trace-the-open-records-to-individual-files)
with Python 3.11 or later. Supply the expected revision and the recorded
SHA-256 of that exact JSON file. The index relies on the earlier archive
and byte comparisons. It neither reads packages nor changes SPDX values.

From the repository root, reproduce the `6d89e7d4` index in a new directory.

```bash
set -euo pipefail
umask 077
revision=6d89e7d45497f7c485250cc57811d31cc8cd56e1
checks=artifacts/rust/prototype/$revision/local-1213/checks
qa=tools/rust-qa/prototype/offline
review=$checks/notice-worksheet-02/notice-files.json
digest=7c1d65899c2497e1517725a35cf29be1b2c18707a97e6bf5bc66273e1b47b454
out=$(mktemp -d "$checks/notice-excerpt-index-XXXXXXXX")
python3 -IB -m unittest discover -s "$qa" -p 'test_notice*.py'
python3 -IB "$qa/notice_excerpt_index.py" --revision "$revision" --sha256 "$digest" "$review" > "$out/index.json"
sha256sum "$out/index.json"
```

Two runs produced SHA-256
`7971e524db75d2e71b165dee6e2c80d53a33801ad88a3128bf7a023a5bd854f0`.
A separate comparison matched all 2,648 locations in 1,982 files and all
916 target rows. Of 1,188 excerpt hashes, 118 occur in multiple packages
across 121 name/version keys.

* Start with `singleRange`. Its 103 packages each cite one byte range,
  covering 77 distinct excerpts. Look up `excerptSha256` in `excerpts` to
  find the shipped notice path, length and every referring Cargo key,
  original file hash, path and zero-based byte offset. Repeated occurrences
  in one crate count separately.
* Use `cargo[key].manifestRowSha256[target]` for the package row and
  `targets[target].manifestSha256` for the complete manifest. Return to
  `fileReview[key]` in the input for the compiler tree, target selections,
  protocol texts and file-level observations. The same text can occur
  in different source and build contexts.
* The five `protocolOnly` keys have no cited file ranges. Inspect their
  grants separately. The Plasma crate has both kinds of evidence.

All 271 Cargo conclusions remain open. The queue describes citation
counts only. It does not assess license terms or establish linkage.

## Replacement shader

The [reviewed egui-wgpu replacement](../../../../docs/rust/cargo-regular-8.md)
at `20c5c34d` has no upstream excerpt. Check the original and supplied
archives, the single replacement in `src/egui.wgsl` and the five notice
texts during [source review](notice-inventory.md). Run the same index
command with the new worksheet, its own digest and full revision.

The index checks the four manifest row pins and reconstruction records.
It fingerprints the compiler tree and notice map using sorted compact
JSON and compares them with the reviewed inputs. Only the matching
`egui-wgpu v0.37.0` entry may appear in `projectionOnly`. Its
`sourceProjection` retains both the archive and review hashes. Count
this key once in the open ledger and exclude it from `protocolOnly`
and the excerpt totals. The historical index above has no such field.
Require the original package checks before using the ledger for acceptance.
