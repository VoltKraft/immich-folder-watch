# Cargo packages with one README range at f6ca516c

**All 378 notice occurrences for the 36 selected Cargo keys matched
the original bytes.** The [offline reader](../../tools/rust-qa/prototype/offline/cargo_readme_ranges.py)
also matched 40 occurrences for two separate controls. These comparisons
leave all 271 Cargo conclusions at `NOASSERTION`. They cannot establish
which code survived linking or resolve [RI-AC09](../project.md#rust-acceptance-criteria).

## Selection and evidence

Exclude the [18 prior source identifications](cargo-notice-review-982ec3a9.md),
[16 shared MIT cases](cargo-notice-review-bb98cf11.md) and
[seven separate comparisons](cargo-notice-review-2d37d918.md). Keep
unmodified compiler trees with one indexed range in `README.md`, the
crate's own `LICENSE-MIT` and `LICENSE-APACHE` as its only other notices,
and a declaration of MIT or Apache-2.0 in either order. The 36 sorted
`name vversion` keys, each followed by LF, have SHA-256
`6d16402de83c46255ce5164f7ee88108bcce8aacd21da56ab64db8e15841ae44`.

The reader verified all 620 files against the compiler trees and checked
the original crates against each applicable Cargo.lock. It found 33 distinct
README excerpts and 41 distinct direct notice texts. Five binary test
fixtures in digest, md-5 and sha1 were hashed only. The original manifests
of anstyle, toml_datetime and toml_parser inherit the license field from
the workspace. Their normalized manifests supply the expression.
core_detect, downcast-rs, fallible-streaming-iterator, guillotiere and
version_check use the older `MIT/Apache-2.0` spelling in both manifests.

The 126 key and target pairs comprise 36 Linux x64, 35 Linux ARM64,
28 Windows x64 and 27 Windows ARM64 entries. The compiler receipts
show 40 desktop-only, 68 worker-only and 18 shared pairs. ARM64 remains
experimental. The reader runs no packaged programs.

### Shared futures notices

Six futures crates at 0.3.34 share both direct texts and the same
359-byte README excerpt. The first four account for 44 of the 620 files,
14 pairs and 42 occurrences. The controls add 212 files and eight pairs.
Each control includes two additional indexed source ranges.

| Crate | README byte offset | Targets | Additional indexed files |
| --- | ---: | --- | --- |
| futures-core | 221 | All four | None |
| futures-io | 257 | Both Linux | None |
| futures-sink | 223 | All four | None |
| futures-task | 195 | All four | None |
| futures-channel (control) | 232 | All four | src/mpsc/queue.rs |
| futures-util (control) | 231 | All four | src/io/line_writer.rs and src/io/mod.rs |

The downcast-rs 1.2.1 template `README.tpl` also contains two marked
ranges outside the indexed file types. Bytes 214 + 60 and 274 + 64
match the README at 4954 and 5014. Both occur within the same packaged
README excerpt on both Linux targets. Neither occurs in the Windows ZIPs.

## Separate check of 13 source lines

Seven lines from six selected crates and another six from the futures-util
control mention generation, adaptation or inspiration outside the indexed
ranges. These 13 locations yield 12 distinct lines. None occurred verbatim
including the final LF in any member of the four notice ZIPs. This is a
fixed sample. It cannot rule out other wording or establish provenance.
The JSON records zero-based byte offsets, lengths and SHA-256 values in
`otherLines` under each entry in `sources` or `controls`. The two template
matches above are separate from this sample.

## Reproduce offline

Keep the package commit locally, the [original archives](candidate-f6ca516c.sha256)
with their Actions receipt, the extracted Windows x64 source TAR and the
[original file review](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
with SHA-256 `b4acc9a0094ece4b023212501d4efcceb4d1927f4327254c27a0da08380546d9`.
The reader repeats the [ledger comparison](../../tools/rust-qa/prototype/offline/cargo-review-ledger.md)
with seven original archives and eight compiler receipts. The file review
supplies the earlier installed-copy checks.

```bash
set -euo pipefail
umask 077
revision=f6ca516cc64acf0c6591f03946548c9c3cc12851
area=artifacts/rust/prototype/$revision/local-1215
qa=tools/rust-qa/prototype/offline
report="$area/checks/offline-inventory-01/notice-files-01.json"
out=$(mktemp -d "$area/checks/cargo-readme-36-tool-XXXXXXXX")
python3 -IB -m unittest discover -s "$qa" -p 'test_cargo*.py'
for run in a b; do
  python3 -IB "$qa/cargo_readme_ranges.py" "$area/verified.json" "$report" > "$out/$run.json"
done
cmp "$out/a.json" "$out/b.json"
sha256sum "$out/"*.json
```

All 42 Cargo tests passed, including seven [focused tests](../../tools/rust-qa/prototype/offline/test_cargo_readme_ranges.py).
Both JSON reports had SHA-256
`0a9ad8bee48ba9f0de2f3880c70d4c402691ef373fb0bf4b8f68a729ec9e18ed`
including the final LF. The keys, individual file hashes, target rows and
line matches agreed with the initial comparison.
