# Compare the last 17 single-range Cargo keys

[cargo_single_ranges.py](cargo_single_ranges.py) checks source and package
bytes. It leaves all 271 aggregate Cargo conclusions at `NOASSERTION`.
It does not establish which code survives linking, resolve attribution
questions outside the checked ranges or authorize distribution.

The [ledger](cargo-review-ledger.md) has 87 keys with exactly one indexed
range. Of the 77 keys in the earlier [history](cargo_history.py),
[16 README](cargo_readme.py), [seven separate](cargo_special.py) and
[36 README](cargo_readme_ranges.py) groups, 70 have one range. The two
futures controls stay outside those 36. Subtracting the earlier groups
leaves 17 keys. The comparison pins those keys, their full manifest rows
by target and the compiler units for the applicable desktop and worker
programs. A changed group, target, feature set or source row needs review.

## Reproduce the 9bd98eb0 control

Run on Linux from the repository root with Python 3.11+, Git, the original
authenticated Actions download, extracted source TAR and the existing
[file review](notice-inventory.md#trace-the-open-records-to-individual-files).
The script rechecks the ledger against the seven original ZIPs. Keep each
report private and discard incomplete output on failure.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
python3 -IB -m unittest discover -s "$qa" -p 'test_cargo*.py'
revision=9bd98eb0b94a4d401a4d246d66b240247d0b6395
area=artifacts/rust/prototype/$revision/local-1216
sheet=$area/checks/offline-inventory-01/notice-files-01.json
out=$(mktemp -d "$area/checks/single-ranges-XXXXXXXX")
python3 -IB "$qa/cargo_single_ranges.py" --revision "$revision" \
  --worksheet-sha256 ace6528bb3b311c76e7921a149069413834d64901d5884938c1d13ac0f4a0f7c \
  "$area/verified.json" "$sheet" > "$out/control.json"
printf '%s  %s\n' e387265f68aa134cb014df76feb9180bdfd308b996e97d78be5f6156dfd79e61 \
  "$out/control.json" | sha256sum --check
```

The control produced 143,114 bytes of JSON. Both lockfiles agreed with
the registry checksums for their respective programs. The 615 original
files reproduced the unmodified compiler trees. The marker scan matched
11 README ranges, five Rust ranges and one WGSL range. There were 31
direct notices, including `half/.reuse/dep5` and the nested
`tracing-core/src/spin/LICENSE`, and seven Git supplements for four owners.
Both original and normalized manifests are recorded, including workspace
inheritance in egui-wgpu, wgpu and winnow and the slash spelling in arraydeque.

| Target | Keys | Notice occurrences |
|---|---:|---:|
| Linux x64 | 16 | 52 |
| Linux ARM64 experimental | 16 | 52 |
| Windows x64 | 14 | 45 |
| Windows ARM64 experimental | 14 | 45 |
| Total across targets | 60 | 194 |

Occurrences count owner, path and target separately, including repeated
bytes. Each target must contain exactly the applicable owners within this
group, with their complete manifest rows and all listed notice bytes.
The installed copies are covered by the separate file review.

## Run again for a reviewed candidate

Use the candidate's own 20-entry receipt, archive list, original ZIPs
and extracted packages. Follow the [inventory prerequisites](notice-inventory.md)
for Flatpak and MSI tools. Generate a fresh worksheet or use a previously
verified one from this revision with its recorded digest. The commands
below generate a fresh worksheet and check repeatability in a new directory.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
revision=eb9e9adba31ff29759aae2d7de31d744235dcedb
# For the software redraw comparison use the following revision instead.
# revision=89770be31685d810e66b12843d9d9a5d41d1a5ae
# For retained activation use the following revision.
# revision=586c6c36fd6116e6927dae12b23f188ab5b7ae96
# For the hidden editor comparison use the following revision.
# revision=bc7b7918849bf5d16f182fd3b583315599b774b5
# For the editor disconnect comparison use the following revision and local-1217.
# revision=d0e8d92e854256ad7416fcade700aa41049c9293
area=artifacts/rust/prototype/$revision/local-1216
out=$(mktemp -d "$area/checks/single-ranges-XXXXXXXX")
sheet=$out/notice-files.json
python3 -IB "$qa/notice_inventory.py" --file-review --revision "$revision" \
  "$area/verified.json" > "$sheet"
digest=$(sha256sum "$sheet" | cut -d' ' -f1)
for run in first second; do
  python3 -IB "$qa/cargo_single_ranges.py" --revision "$revision" \
    --worksheet-sha256 "$digest" "$area/verified.json" "$sheet" > "$out/$run.json"
done
cmp "$out/first.json" "$out/second.json"
sha256sum "$sheet" "$out/first.json"
```

Record the candidate worksheet and report digests separately. Expect the
same grouped counts and target rows if inputs are unchanged. Compare
`sources`, `comparisons` and both `lockfiles` with the control. Revision,
archive receipts and package digests belong to the new run.

## Compare the other 177 keys at bc7b7918

Use the [remaining tree comparison](cargo_remaining_trees.py) with the
original candidate archives and worksheet. It checks the complement of
the five earlier groups, including the five keys with only protocol grants.
It binds target rows and compiler roles to the two Cargo lockfiles.

```sh
qa=tools/rust-qa/prototype/offline
revision=bc7b7918849bf5d16f182fd3b583315599b774b5
area=artifacts/rust/prototype/$revision/local-1216
python3 -IB -m unittest discover -s "$qa" -p 'test_cargo*.py'
(
  set -e
  report=$(mktemp)
  trap 'rm -f -- "$report"' EXIT
  python3 -IB "$qa/cargo_remaining_trees.py" "$area/verified.json" \
    "$area/checks/offline-inventory-01/notice-files-01.json" > "$report"
  python3 -IB "$qa/cargo_reconstructed_trees.py" "$area/verified.json" "$report"
)
```

Expect 172 unchanged compiler trees with 13,227 files. For
`accesskit_unix` and `hyper-util` the comparison checks the original
patch inputs. It records `egui`, `epaint` and `unicode-bidi` as reconstructed
trees. The [second check](cargo_reconstructed_trees.py) verifies the first
report and stages 12 original inputs from the Windows source kit in a
temporary directory. It applies the AccessKit and hyper-util patches,
rebuilds the GUI sources and regenerates the Unicode table. Compare all
five resulting trees and both lists of changed files with the compiler
records. Expect 303 files. The license conclusions remain open.

## Repeat the 177 keys and five reconstructions at d0e8d92e

Both tools default to the historical `bc7b7918` comparison above.
Select the same full revision for both steps. The first step checks the
[20 archive hashes](../../../../docs/rust/candidate-d0e8d92e.sha256),
the corresponding Actions receipt and the candidate's file review.
The reconstruction additionally requires the exact first report.
Use the original `verified.json` and the extracted Windows x64 source
TAR beside the archive set. No network or target execution is needed.

```sh
set -eu
umask 077
qa=tools/rust-qa/prototype/offline
revision=d0e8d92e854256ad7416fcade700aa41049c9293
area=artifacts/rust/prototype/$revision/local-1217
sheet=$area/checks/offline-inventory-01/notice-files-01.json
out=$(mktemp -d "$area/checks/tree-review-XXXXXXXX")
python3 -IB -m unittest discover -s "$qa" -p 'test_cargo*.py'
python3 -IB "$qa/cargo_remaining_trees.py" --revision "$revision" \
  "$area/verified.json" "$sheet" > "$out/remaining.json"
python3 -IB "$qa/cargo_reconstructed_trees.py" --revision "$revision" \
  "$area/verified.json" "$out/remaining.json" > "$out/rebuilt.json"
sha256sum "$sheet" "$out/remaining.json" "$out/rebuilt.json"
```

| Report | SHA-256 |
| --- | --- |
| File review | `b4a266f03d0313740cf1d53b33a27557f17a5e9911b0765931fdb174c4c841a9` |
| Remaining sources | `bb37e7dcaba172c8e7c4aae5e7e47a323e0923926a647d565beb7373f3bf07f3` |
| Rebuilt trees | `9f2bf297de246d3f7b4042c7d961a722b4163d9b955e39520b5dba5b2776cedc` |

Two runs produced identical reports. The 177 keys cover 180 manifest
variants and 604 target rows. The lockfiles supplied 196 registry
checksums and four local entries without checksums. The 172 unchanged
trees and five rebuilt trees matched the preceding comparison, including
the 12 source inputs and all 303 rebuilt files. These checks cover source
bytes and compiler records. SPDX conclusions remain open.
