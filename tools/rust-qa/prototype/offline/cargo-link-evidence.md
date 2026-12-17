# Trace open Cargo records to each program

Use this offline reader after the [notice worksheet](notice-inventory.md),
[Linux x64 object comparison](native-provenance.md) and Windows x64
reference link comparison. It reads the four portable packages, both
Windows compiler archives, the two Linux source kits, the Windows x64
source kit and three independently pinned x64 link captures. Keep the
verified Windows source TAR next to the original archives as described in
the worksheet instructions. Run with Python 3.11 or later and Git in this
checkout. No target programs run.

## Reproduce the d0e8d92e comparison

The Linux capture is the linked-object ZIP from run 50078258355.
The two Windows archives come from run 50081343862. Use the original
candidate's source and package pins with the corresponding worksheet
and Actions digests when repeating the check on a new revision. Select
a new private output directory.

```sh
set -eu
umask 077
revision=d0e8d92e854256ad7416fcade700aa41049c9293
area=artifacts/rust/prototype/$revision/local-1217
qa=tools/rust-qa/prototype/offline
win=$area/checks/hosted-comparisons-01
python3 -IB -m unittest discover -s "$qa" -p test_cargo_link_evidence.py
python3 -IB "$qa/cargo_link_evidence.py" --revision "$revision" \
  --worksheet "$area/checks/offline-inventory-01/notice-files-01.json" \
  --worksheet-sha256 b4a266f03d0313740cf1d53b33a27557f17a5e9911b0765931fdb174c4c841a9 \
  --linux "$area/checks/linux-replay-01/objects.zip" \
  --linux-sha256 a9f56a3b3474691f020dc36f1d3fd8060216b8e73cb6dd5d54d151b4edb2c502 \
  --desktop "$win/desktop.zip" \
  --desktop-sha256 08cce8b9f8e0eef7ac7818a396f2f44cc70fd786c41dbc81728ef1b218188342 \
  --worker "$win/worker.zip" \
  --worker-sha256 163dbe33f388df92643669807286cd82d31195332e53d48f143d3b3c605a768c \
  "$area/verified.json" "$area/checks/cargo-link-evidence-01"
```

For the [version comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50087805564),
use the same arguments with the following replacements. Keep the two
Windows archives from each run together.

| Argument | Second comparison |
| --- | --- |
| `win` | `$area/checks/hosted-comparisons-02` |
| `--desktop-sha256` | `0d84a55d84b8cb10d43f39fe7d777043abfe55ef42212373778ba806ccce7a71` |
| `--worker-sha256` | `9d085169ae376e025bd9a76a6b4c55d40369d0a2dc9cb7dd654af5460e75c7b9` |
| Output | `$area/checks/cargo-link-evidence-02` |

## Read the evidence

- `programs.tsv` has one row per open Cargo dependency, platform and
  program. Join `manifestSha256` to the [ledger](cargo-review-ledger.md)
  field `manifestRowSha256`. Join the platform and program to
  `summary.json` under `binaries` for executable and receipt digests.
  `archiveSha256` identifies the upstream crate. `sha256` identifies
  a particular captured target archive when the mapping is unambiguous.
- `sources.json` gives the original crate paths for every key. Equal
  copies at different paths remain visible. All copies must match the
  original hash. The reader repeats the source range comparison against
  the Windows x64 kit. Neither ARM64 target requires runtime checks.
- `summary.json` records the Linux x64 package IDs for local paths and
  lists possible Windows x64 versions together when the link capture
  lacks archive identity records. Only the Linux report records retained sections. Per-key counts
  use the furthest recorded stage across the Linux x64 editor and worker.
  Consult individual rows before attributing a stage to either program.

The Linux stages distinguish compilation, presence in the linker input,
member extraction, retained sections and nonempty text. Host tools,
macros, inline functions and generic instantiations can affect an image
even when no member was extracted from a target archive.

## Match Windows libraries with the same target name

The original Windows pair from run 50081343862 has no Cargo archive
observations. Its eight open rows with repeated names must remain
ambiguous. Preserve that pair and its reports. Use a new directory and
the two independent Actions digests for a new [reference build](../../../../.github/workflows/rust-windows-x64-reference-link.yaml).
Repeat the reader command with both new captures and a fresh output path.

The observer queries Cargo in the original build directory before cleanup
or the Job Notebook build. Check `repeatedTargetArchives` in each
`comparison.json` against the registry IDs, target features and filenames
reported for the cached libraries. Require a matching SHA-256 for each
archive in the original link. For this candidate, reconcile ten versions
across both programs with nine link inputs. Check the absent archive
separately. A missing observation, stale build or changed archive cannot
resolve a version. Run the observer tests with
`python3 -IB -m unittest discover -s "$qa/windows" -p test_reference_link.py`.

A repeated member basename cannot identify a unique object. The names
observed by LLD do not establish which sections survived the link.
The report leaves all SPDX conclusions unchanged.
