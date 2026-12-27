# Sixteen Cargo packages with a shared MIT text at bb98cf11

**All 132 packaged notice occurrences matched the original sources.**
Five crates also refer to other sources outside the indexed license
sections. Their 12 references need separate review. This comparison adds
technical evidence alongside the [18 prior source identifications](cargo-notice-review-982ec3a9.md).
All 271 Cargo package conclusions remain `NOASSERTION`. Linkage and
[RI-AC09](../project.md#rust-acceptance-criteria) remain open.

## Inputs and selection

The [reader](../../tools/rust-qa/prototype/offline/cargo_readme.py) repeats
the [Cargo ledger](../../tools/rust-qa/prototype/offline/cargo-review-ledger.md)
for the [original archives](candidate-bb98cf11.sha256). Excluding the 18
earlier records leaves 20 keys with one cited range, MIT selected and a
direct `LICENSE-MIT` identical to [the reference](../../rust/audit/notices/accesskit-MIT).
Keep four separate for further review. `atomic-waker` and `parking` ship
`LICENSE-THIRD-PARTY`, `itoa` cites an algorithm paper and `zmij` credits
a [line-by-line port](rw02-combined-notices.md#upstream-notices-for-four-rust-ports-and-adaptations).

For each remaining key both Cargo manifests agree with the recorded
declaration. Six say `Apache-2.0 OR MIT` and ten say `MIT OR Apache-2.0`.
Both license files and the README section matched in every applicable ZIP.
Eight Apache files match [the version with the appendix](../../rust/audit/notices/unicode-bidi-LICENSE-APACHE)
and eight match [the shorter version](../../rust/audit/notices/accesskit-Apache-2.0).
The five README texts offer a choice and describe contributions. Their
wording and URLs differ. All 551 original files reproduced the unmodified
compiler trees. The reader repeats the source marker check on every file
except the two license files, which it compares directly.

| Target coverage | Cargo names and versions |
| --- | --- |
| Both Linux targets only | async-channel 2.5.0, async-executor 1.14.1, async-lock 3.5.0, async-trait 0.1.92, blocking 1.7.0, concurrent-queue 2.5.0, event-listener 5.4.2, piper 0.2.5, serde_repr 0.1.21, thiserror 1.0.69 |
| Both Linux and both Windows targets | displaydoc 0.2.7, proc-macro2 1.0.107, rustversion 1.0.23, serde 1.0.229, serde_derive 1.0.229, thiserror 2.0.21 |

The eight compiler receipts give 20 desktop-only rows, 12 worker-only
and 12 shared. Each Linux target accounts for 48 notice occurrences and
each Windows target for 18. Both ARM64 targets are experimental.

## References outside the license sections

The reader searches every member of each notice ZIP for ten distinct
blocks at 12 original locations. None appeared verbatim. See
`sources[key].otherSources` for zero-based offsets, byte lengths and
digests including the final LF. These checks cover named references,
with no inference about the origin of unmarked code.

- **proc-macro2** identifies [rustc-literal-escaper 0.0.5](https://github.com/rust-lang/literal-escaper/tree/v0.0.5)
  in the first 106 bytes of `src/rustc_literal_escaper.rs`.
  `src/lib.rs` gates that module on `procmacro2_semver_exempt`.
  The Linux editor receipts include host and target units. The other
  receipts show host units only. Feature lists alone cannot resolve
  this custom configuration or identify linked instructions.
- **Both thiserror versions** cite [rcc examples](https://github.com/jyn514/rcc/blob/0.8.0/src/data/error.rs)
  and Rustup in `tests/test_expr.rs`. The latter has no revision.
  These are test sources. The receipts identify library and build-script units.
- **displaydoc** credits an [autoref specialization technique](https://github.com/dtolnay/case-studies/blob/master/autoref-specialization/README.md)
  in the README and library documentation and names Keep a Changelog in its
  changelog. **event-listener** compares its primitive with Dmitry Vyukov's
  [eventcounts](https://www.1024cores.net/home/lock-free-algorithms/eventcounts)
  in the README and library documentation. These references identify
  techniques or formats. The comparison does not establish code reuse.

## Reproduce offline

Use the verified archive set, extracted Windows x64 source TAR and completed
[four-target file review](../../tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
with the candidate lockfiles. The earlier file review checks installed copies.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
revision=bb98cf11ca2b64e9f710f77fe8d7f1dbee013170
area=artifacts/rust/prototype/$revision/local-1214
sheet=$area/checks/offline-inventory-01/notice-files-01.json
digest=ab4fdf9037246ca9fd323c5f8efd03424e4058534f0b939c9435b1c194cb57fc
out=$(mktemp -d "$area/checks/cargo-readme-XXXXXXXX")
python3 -IB -m unittest discover -s "$qa" -p test_cargo_readme.py
python3 -IB "$qa/cargo_readme.py" --revision "$revision" --worksheet-sha256 "$digest" \
  "$area/verified.json" "$sheet" > "$out/review.json"
sha256sum "$out/review.json"
```

Two runs gave `51fc0044d6690feadd2a6263d3d4d0844f312e157245a2cc51a7719c644f92d8`.
The [00ef48f4 control](candidate-00ef48f4.sha256) agreed on the complete
`sources`, `comparisons`, counts and lockfile hashes. For a successor
use its own full revision, area, worksheet and independently recorded
digest. Changed source rows or compiler roles require a new comparison.
Check each target's `otherSourceMatches` for newly packaged references.
