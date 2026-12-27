# Compare complete crate notices with recorded reference files

[notice_reference_matches.py](notice_reference_matches.py) starts from
the [four-target file review](notice-inventory.md#trace-the-open-records-to-individual-files)
and reproduces the [excerpt index](notice-excerpt-index.md) in memory.
It compares complete upstream notice files from the original crates with
seven repository files. Their hashes come from the pinned
[GUI](../../../../rust/audit/gui-inputs.json) and
[text](../../../../rust/audit/gui-text-inputs.json) inventories at the
package revision. The comparison reads local Git objects and the original
source kit. No registry access or compiler is required.

Use Python 3.11+, Git with `--no-lazy-fetch` and the authenticated inputs
from the file review. Supply that review's recorded SHA-256, including its
final newline. From the repository root, reproduce the first comparison.

```bash
set -euo pipefail
umask 077
revision=6d89e7d45497f7c485250cc57811d31cc8cd56e1
area=artifacts/rust/prototype/$revision/local-1213
qa=tools/rust-qa/prototype/offline
review=$area/checks/notice-worksheet-02/notice-files.json
digest=7c1d65899c2497e1517725a35cf29be1b2c18707a97e6bf5bc66273e1b47b454
out=$(mktemp -d "$area/checks/notice-reference-XXXXXXXX")
python3 -IB -m unittest discover -s "$qa" -p 'test_notice*.py'
python3 -IB "$qa/notice_reference_matches.py" --revision "$revision" --sha256 "$digest" \
  "$area/verified.json" "$review" > "$out/matches.json"
sha256sum "$out/matches.json"
```

The report selects direct members of the supplying crate by recorded
digest, verifies the original crate SHA-256 and compares every byte with
the Git reference. A different newline, partial text or extra attribution
cannot match. Excerpts, repository supplements and another crate's shared
protocol text are excluded from this count.

Look up each name and version separately in `matches`. Follow
`archiveMember` to the input crate and `notices` to the original member
and reference path. Retain the distinct per-target manifest and row hashes.
For a package with one cited source range, use `singleRangeSha256` to find
that range in the excerpt index. Its text still needs separate review.

Two runs at `6d89e7d4` produced SHA-256
`1d2cf510cd9ae754187a7e4d1dc978dcd9dd3d474ff3fd31b39219dfb3b40171`.
The 159 matching files belong to 116 name/version keys covering 378 target
rows. Of these keys, 43 appear in the single-range queue. Byte equality
does not determine which terms apply to a package, its other files or
linked code. All 271 aggregate decisions remain open.

For the repeat at `fea47882`, set
`revision=fea47882d9e42d8743e26b331e1b099eb1ec18bf` before assigning
`area`. Use `review=$area/checks/notice-files-01.json` with SHA-256
`17f41b4917dc9aef4271965edb8c85fcc50a9513a36b838b556800acf092197a`.
Both outputs matched SHA-256
`0729dcd351772b27975e07a7a52bcbdd2c987dfe40275b5be011dccf16bd2ddd`.
The source kit and all four full manifests changed. The 116 matched
records, including their 378 manifest row hashes, stayed identical.
A separate readback of the four portable archives at each revision
matched the reference bytes in 159 files per Linux target and 93 files
per Windows target. These 504 occurrences include repeated files.
