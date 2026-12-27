# Installed notice archives at 239ac522

The private 0.2.2862 [Windows x64](candidate-artifacts.md#windows-x64-at-239ac522)
and [experimental ARM64](candidate-artifacts.md#experimental-windows-arm64-at-239ac522)
installers reproduce the [44-term selection](msi-excerpt-decisions.md#scope-of-the-file-conclusion)
and all 17 reference texts for the intact `third-party-notices.zip`
accompanying each program. The supplemental review leaves both original
companions and their `NOASSERTION` fields unchanged.

| Installed archive | SHA-256 |
| --- | --- |
| x64 | `3a3e962986266fe0c8bdcc5914d67e54da8841b46885d10523919dbb773e0937` |
| ARM64 | `83c96a570ff0b47dc8ed6e876c4fb8d23e9d03d708e60154ab2f3574e0cdbf4d` |

## What changed since 0.2.2858

The review extracted `FileNotices` from each MSI cabinet, matched it to
the portable ZIP and regenerated the complete archive with the
[product generator](../../tools/rust-qa/prototype/portable_sbom.py),
the original programs, their compiler receipts and the matching
inventory. Both regenerated archives matched the cabinet bytes.

Compared with [ac066754](msi-rust-notices-ac066754.md), only three
members changed on each target. The guide in `NOTICE.txt` carries the
new revision. The changes to `manifest.json` and `portable.spdx.json`
follow exactly from that revision, the two new application hashes,
three new compiler receipt hashes, the Git commit time and the
recomputed SPDX namespace. The launcher image stayed identical.
All three generated documents retained their
[byte positions](msi-rust-notices-ac066754.md#accompanying-documents).
The other 1,646 x64 and 1,642 ARM64 members matched byte for byte.

## Source and range checks

The [source comparison](../../tools/rust-qa/prototype/msi/notice_terms.py)
used the current x64 kit's crate archives and checked each target's
own notice inventory. The [range reader](../../tools/rust-qa/prototype/msi/msi_snippets.py)
produced one-based inclusive positions. A separate pass read the
corresponding bytes directly from the installed ZIP and checked their
digests and order. No range moved. Only the guide range changed bytes.

| Check | x64 | ARM64 |
| --- | ---: | ---: |
| Crate archives checked | 247 | 246 |
| Distinct source excerpts | 1,130 | 1,129 |
| Source excerpts with a selection | 1,084 | 1,083 |
| Factual labels retained | 46 | 46 |
| ZIP ranges with a selection | 1,134 | 1,133 |
| ZIP ranges recording a detection only | 445 | 443 |
| Non-overlapping ranges checked | 1,579 | 1,576 |

All 1,129 shared source excerpts matched across architectures in
origin, credits, relative ranges and treatment. Only x64 carries the
203-byte `core_detect v1.0.0` README passage at source offset 860.
The [46 labels](msi-rust-notices-ac066754.md#source-excerpts) still
identify 44 source paths and two bare identifiers. Keep them intact.
The [independent expression check](../../tools/rust-qa/prototype/msi/check_snippets.py)
agreed on both targets. No source excerpt remains unclassified.

Detections describe the texts found in the accompanying documents.
Keep the documents with the covered works. Review of the executable
files, the aggregate installer and permission to distribute the complete
package remains separate. These checks cover no standalone reuse of
individual excerpts.

## Repeat privately

Use the private `239ac522/msi-notices-01` directory with Linux
`msiinfo` and `7z`, the matching `msi-review-01` records, product
checkouts, source kit and earlier regular source worksheets. Retain the
`ac066754` packages and range reports for the transition comparison.
The two target reports and both comparisons reproduced twice.

```bash
set -euo pipefail
echo 'f413c7fe41740868397a47fc907a803bb2b844db5c25fcca9686b8cdc5799e04  SHA256SUMS' | sha256sum --strict -c -
sha256sum --strict -c SHA256SUMS
for arch in x64 arm64; do
    python3 -IB analyze.py "$arch" | cmp "$arch.json" -
done
python3 -IB compare.py | cmp compared.json -
python3 -IB transition.py | cmp transition.json -
```
