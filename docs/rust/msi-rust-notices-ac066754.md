# Installed notice archives at ac066754

The [two private 0.2.2858 installers](msi-rust-ac066754.md) carry the
following copies of `third-party-notices.zip`. For each intact archive
accompanying its own works, the fresh range review reproduces the
[44-term selection](msi-excerpt-decisions.md#scope-of-the-file-conclusion)
with all 17 extracted reference texts. The [independent term
reader](../../tools/rust-qa/prototype/msi/check_snippets.py) agrees on the
exact conjunction for each architecture. This resolves the archive entry
in the supplemental review only. Preserve both original companions and
their `NOASSERTION` fields. The application files, aggregate MSI,
permissions for other uses and distribution approval remain separate.

| Installed archive | SHA-256 |
| --- | --- |
| Windows x64 | `ce5ace13dd14b332c4aec9d417567d78eabe285ba50a5534ccde76b49ef8cc64` |
| Windows ARM64 experimental | `66b52630a362b29221928326e32c802e9777174b2a39d2cec938940e45714873` |

## What the ranges cover

| Check | x64 | ARM64 |
| --- | ---: | ---: |
| Stored members including three generated documents | 1,649 | 1,645 |
| Crate archives checked in the source kit | 247 | 246 |
| Packages with attributed passages | 193 | 192 |
| Source files / occurrences | 1,796 / 2,492 | 1,795 / 2,491 |
| Distinct source excerpts | 1,130 | 1,129 |
| Source excerpts with a selection / factual labels | 1,084 / 46 | 1,083 / 46 |
| ZIP ranges with a selection / bytes | 1,134 / 1,754,489 | 1,133 / 1,754,239 |
| ZIP ranges recording a detection only | 445 | 443 |
| All non-overlapping ZIP ranges checked | 1,579 | 1,576 |

The review extracted `FileNotices` from each authenticated MSI cabinet.
It matched the portable and companion records and rebuilt the archive
from the product checkout, original application and launcher receipts,
compiler inventory and notices. Every byte matched, including local ZIP
headers and the central directory. The [stored-member reader](../../tools/rust-qa/prototype/msi/msi_snippets.py)
skips the local header, filename and extra data. A second pass read each
one-based inclusive range back from the cabinet's ZIP bytes and compared
its SHA-256. The ranges can split a member or cover only a passage in it.
The [arrangement check](../../tools/rust-qa/prototype/msi/notice_arrangement.py)
accounts for all members, including those outside the ranges.

### Source excerpts

The [source reader](../../tools/rust-qa/prototype/msi/notice_terms.py)
matched the projected archive where applicable, the file digest, source
start and length and the resulting member bytes. For base64 and libloading
the upstream and filtered archive hashes differ. The check used the
[kit projection](../../tools/rust-qa/prototype/offline/projection.py) and
compared the retained notices directly. Neither supplies a source
excerpt. All 1,129 shared excerpts agreed on their origins, credits,
relative byte ranges and selections. Only x64 carries the 203-byte
`core_detect v1.0.0` README passage at source offset 860. Its MIT notice
is present. Its installed range is 6,062,686–6,062,888.

The [excerpt classification](../../tools/rust-qa/prototype/msi/notice_delta.py)
reproduced the exact 186-member MIT-primary set on each target.
The [three donor exceptions](../../tools/rust-qa/prototype/msi/notice_documents.py)
retain FTL, BSD-3-Clause and MIT together with BSD-3-Clause respectively.
The other 183 matched their owners' MIT permissions. The [individual
decisions](../../tools/rust-qa/prototype/msi/msi_obligations.py) split
two excerpts into seven parts, separating the RFC quotations, HTTP
grammar and surrounding commentary. The [additional source checks](msi-excerpt-decisions.md#source-passages)
account for the four held passages, both W3C pairs and both queue
corrections. Keep the two distinct 2004 Sun texts and preserve the
[separate reference identities](msi-rust-ac066754.md#what-can-be-reused).

The [label check](../../tools/rust-qa/prototype/msi/msi_coverage.py)
matched 44 single-line FreeBSD or musl paths to the actual libm files.
Three additional origin lines credit a Rust port and carry MIT.
The other two labels are the bare identifiers `Copyright,` and
`"COPYRIGHT",`. Keep all 46 factual labels verbatim. They establish
no rights to the implementations they name.

### Accompanying documents

The [standalone](../../tools/rust-qa/prototype/msi/standalone_rights.py)
and [Apache](../../tools/rust-qa/prototype/msi/apache_rights.py) indexes
matched the exact document, digest and package assignments on both
targets. The MinGW public-domain statement applies expressly to its own
file. The other 445 or 443 detections identify the terms found in the
documents. Keep the texts intact with the relevant works. Retain the
[213 mixed passages](msi-notice-obligations.md) and 42 runtime texts for
96 source paths, including all separate credits and alternatives.

The [portable generator](../../tools/rust-qa/prototype/portable_sbom.py)
reproduced the current revision, all three program and receipt digests,
credit links, creation time and SPDX namespace. The guide and project
writing retain AGPL-3.0-only. CC0-1.0 covers SPDX data. Both JSON
documents preserve the complete Granit Parser notice, its identifier and
the four inherited references. Preserve those texts with the collection.

| Generated document, one-based inclusive | x64 | ARM64 |
| --- | ---: | ---: |
| `NOTICE.txt` | 41–2,700 | 41–2,653 |
| `manifest.json` | 2,991,655–4,554,933 | 2,979,553–4,539,742 |
| `portable.spdx.json` | 4,554,982–4,855,903 | 4,539,791–4,839,262 |

## Repeat privately

Use the private `msi-notices-01` directory with the matching product
checkouts, source kit, [comparison records](msi-rust-ac066754.md#private-comparison-records)
and earlier regular source worksheets. Supply `msiinfo` and `7z` on
the Linux host. The scripts use the retained private directory layout.
Both target reports reproduced twice. The historical supplemental SPDX
documents were unavailable. This check creates fresh positions and
assignments and makes no claim about those documents' exact comments.

```bash
set -euo pipefail
echo '4367b7c6b8b2516260677b8a77475e43a7e666d6cc133ef167ecf0e309ceafe3  SHA256SUMS' | sha256sum --strict -c -
sha256sum --strict -c SHA256SUMS
for arch in x64 arm64; do
    python3 -IB analyze.py "$arch" | cmp "$arch.json" -
done
python3 -IB compare.py | cmp compared.json -
```

| Private record | SHA-256 |
| --- | --- |
| x64 ranges, labels and selection | `12d22731dcfbf5e1f769900a1e880780af8890999e579d7786489f6d3d9d1f1f` |
| Experimental ARM64 ranges, labels and selection | `f6476ffccf5d99923398d62235ddd69ef5361b0e260fe44bd98efb83b0b846e3` |
| Cross-target readback | `581611e8a0b63041fe49d8410b1af597be948ac779e96d9a13adb0632bed30ee` |
