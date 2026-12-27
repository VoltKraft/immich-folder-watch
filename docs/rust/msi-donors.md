# Source passages in the two 6860e960 notice archives

**Keep the 186 existing selections per architecture.** One PNG comment
includes a three-line quotation. Its MIT grant is already present in both
archives. The PNG crate's own permission alone would miss Sean Barrett's
credit. No additional files are needed for these comparisons.

The [earlier decisions](msi-notice-terms.md#decisions-for-all-186-primary-excerpts)
cover 183 MIT excerpts, one FTL, one BSD-3-Clause and one MIT AND BSD-3-Clause.
The [three specific donor decisions](msi-notice-terms.md#donor-passages-in-the-primary-mit-set)
remain in force. The new comparison reopens both original MSI receipts,
portable payloads and notice archives. It checks all content-addressed paths,
the MIT permission bodies for the 183 MIT choices and the two manifests'
identical 193 associations and 324 source ranges in 44 crates against the
x64 source kit. This includes the projected libm and read-fonts packages.
The range check includes comments in tests. It establishes no corresponding
code presence in an executable.

## Specific matches

Offsets start at zero. Lines start at one. Prefixes identify SHA-256 values
in `source-notices/`. The report records the permissions for the referenced
works separately in `donorSelection`. The selection for each installed
excerpt is in `primaryExcerpts`.

| Prefix | Match and distribution action |
| --- | --- |
| `df5c13df` | Bytes 85–340 of the PNG comment reproduce [stb_image.h lines 4659–4661](https://github.com/nothings/stb/blob/5c205738c191bcb0abc65c4febfa9bd25ff35234/stb_image.h#L4659-L4661) with one extra leading space on each line. Select MIT for these 253 original bytes, irrespective of the Rust comment's public domain description. Preserve both the PNG grant and [the entire Barrett grant](../../rust/audit/notices/data-supplement.md#png-0181). Its 1,053 bytes match lines 7953–7968 of the same upstream file. |
| `f19171d4` | Offset 49 includes the complete 2021–2022 Sibidanov attribution from [CORE-MATH cbrt.c](https://gitlab.inria.fr/core-math/core-math/-/blob/df4d068f2408344133a0963b08b80ef6b0752fd2/src/binary64/cbrt/cbrt.c#L3). Its 1,023-byte MIT permission and disclaimer at lines 8–24 exactly match libm LICENSE.txt lines 4–20. Keep both with Trevor Gross's 2025 port credit. |
| `730330ca` | The entire 162-byte http 1.5.0 comment occurs at offset 745 in http 0.2.8 `src/extensions.rs`. Both versions have byte-identical MIT notices. Retain the 2017 http-rs authors grant. This historical comparison supplies no additional author for [type-map](msi-composites.md). |
| `757afe4e` | The 29 bytes starting at offset 891 match line 1 of [Finagle NOTICE](https://github.com/twitter/finagle/blob/9cc08d15216497bb03a1cafda96b7266cfbbcff1/NOTICE). The source link matches the Scala namespace and filename. Keep Tower's MIT prose with the Twitter attribution, Apache-2.0 terms and complete Finagle NOTICE including the Thrift reference. Both accompanying files match upstream. |
| `789daf1d` | The published hexf-parse 0.2.1 manifest says CC0-1.0. The [later upstream tree](cargo-data-resolution.md#naga) still says 0.2.1 and explicitly offers 0BSD. The first 12,894 source bytes match. Only a power calculation changed in the entire source file. Keep the 607-byte [0BSD text](../../rust/audit/notices/data-resolution.md#hexf-parse) for the adapted parser and MIT for Naga's description. |
| `bcc30bb6`, `eabf499d` | Offset 348 in each Rand excerpt reproduces the 35-byte author pair at offset 23 of the corresponding source. Both original 844-byte headers match [the supplied dedication, permission and disclaimer](../../rust/audit/notices/ports-supplement.md#rand-translations). Preserve those terms for the ports and MIT for the Rand commentary. |

Three further members (`09d9232a`, `b75d8705`, `e8dbd82c`) contain only
four Stack Overflow links, comment markers, whitespace and one “See” label.
One URL includes an answer fragment. None includes an answer body. Retain
the reference lines under the containing packages' MIT choices. This comparison
makes no finding about implementations outside those lines.

These checks support shipping the identified passages with their complete
credits. They cannot establish sole authorship or a license for the collective
ZIP. Keep `NOASSERTION` for the whole archive. No Windows test or distribution
was performed.

## Reproduce the comparison

Use Linux, Bash, curl, GNU coreutils and Python 3.13 at the repository root.
Set `archives` to the [verified private transfer](candidate-6860e960.md#verify-the-transfer)
or its extracted archives directory and `evidence` to the original
[MSI review ZIP](candidate-artifacts.md#wix-database-at-6860e960).
The tool pins all twelve comparison inputs before use. Cache those exact
downloads for offline repetition, particularly the two versionless Rand
references. Any mismatch requires a new comparison.

```bash
set -euo pipefail
tmp=$(mktemp -d)
m=tools/rust-qa/prototype/msi
base=https://raw.githubusercontent.com
f=$base/twitter/finagle/9cc08d15216497bb03a1cafda96b7266cfbbcff1
curl -fsSL "$f/finagle-core/src/main/scala/com/twitter/finagle/loadbalancer/PeakEwma.scala" -o "$tmp/PeakEwma.scala"
for file in LICENSE NOTICE; do
  curl -fsSL "$f/$file" -o "$tmp/$file"
done
curl -fsSL "$base/nothings/stb/5c205738c191bcb0abc65c4febfa9bd25ff35234/stb_image.h" -o "$tmp/stb_image.h"
curl -fsSL https://static.crates.io/crates/hexf-parse/hexf-parse-0.2.1.crate -o "$tmp/hexf-parse.crate"
curl -fsSL https://static.crates.io/crates/http/http-0.2.8.crate -o "$tmp/http.crate"
for bits in 128 256; do
  curl -fsSL "https://prng.di.unimi.it/xoshiro${bits}plusplus.c" -o "$tmp/xoshiro$bits.c"
done
curl -fsSL "https://gitlab.inria.fr/core-math/core-math/-/raw/df4d068f2408344133a0963b08b80ef6b0752fd2/src/binary64/cbrt/cbrt.c" -o "$tmp/cbrt.c"
hexf="$base/lifthrasiir/hexf/41f0018229c1ee3d6fd813b6808d1ad1f506554c"
curl -fsSL "$hexf/LICENSE" -o "$tmp/LICENSE-hexf"
curl -fsSL "$hexf/parse/src/lib.rs" -o "$tmp/hexf.rs"
curl -fsSL "$hexf/parse/Cargo.toml" -o "$tmp/hexf.toml"
python3.13 -IB -m unittest discover -s "$m" -p test_donor_rights.py
for run in 1 2; do
  python3.13 -IB "$m/donor_rights.py" "$archives" "$evidence" "$tmp" > "$tmp/$run.json"
done
cmp "$tmp/1.json" "$tmp/2.json"
echo "14f4816ad09aaec92399316b593ebd934a93562f368607e83bd3c1887ed08c20  $tmp/1.json" | sha256sum --strict -c -
```
