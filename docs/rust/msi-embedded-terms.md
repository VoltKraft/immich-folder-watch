# License text in the 0caf8165 editor and worker

**Each editor contains five explicit OFL-1.1 font notices.** The worker's
`license` and `copyright` matches are words in a compression dictionary.
These observations supplement the [MSI license review](msi-license-0caf8165.md).
They leave the file and package conclusions open.

## What the bytes show

The results agreed on x64 and experimental ARM64. Each report entry
includes the image hash, its original installer SPDX identifier and
zero-based byte offsets. Counts below are per architecture.

| Image | Location | Raw matches | Interpretation |
| --- | --- | ---: | --- |
| Editor | OpenType `name` tables | 88 | 44 UTF-16BE matches and 44 overlapping UTF-16LE matches one byte later |
| Editor | CJK font `CFF ` table | 3 | Adobe copyright plus incidental `agPl` and `Mpl-` byte sequences |
| Editor | Outside the five fonts | 3 | Two `BadZlibHeader` strings and a `zlib.rs` source path |
| Worker | RFC 7932 dictionary | 10 | Five `copyright`, three `license`, one `free software` and one `the author` |
| Worker | Outside the dictionary | 1 | Part of `the authorized directory` |

For each complete Noto font, the [reader](../../tools/rust-qa/prototype/msi/embedded_terms.py)
checks its SHA-256, version and copyright against the portable SPDX
package. It decodes the [OpenType name records](https://learn.microsoft.com/en-us/typography/opentype/spec/name#name-ids)
and reports the license description and URL from IDs 13 and 14.
Each font contains one distinct description naming the SIL Open Font
License, version 1.1. Preserve the full accompanying license and attribution.

Each worker contains exactly one matching 122,784-byte dictionary.
The complete slice matches the SHA-256 in the portable SPDX source
record for `brotli-decompressor` 6.4.2 and the
[reviewed dictionary](../../tools/rust-qa/workspace-http/content-decoders.json).
Its words supply no license expression for the worker.

The scan looks for 55 fixed strings with ASCII case folding, including
UTF-8 and both UTF-16 byte orders at any alignment. It reports raw
patterns, including overlaps. It cannot detect every permission or
establish redistribution rights for linked code. A missing match gives
no basis for `NONE`. Keep [SPDX observations and conclusions](https://spdx.github.io/spdx-spec/v2.3.1/file-information/)
separate. The [additional SPDX review](msi-license-0caf8165.md#recreate-the-additional-observations)
uses these observations in new documents and preserves both earlier versions.

## Repeat the comparison

Use Bash and Python 3.13 at the observer checkout root. Keep `area`
and `results` from the [offline cabinet check](candidate-0caf8165.md#check-the-product-without-installing-it).
This step authenticates the two `private-rust-msi` and two `windows-payload`
archives against the [pinned list](candidate-0caf8165.sha256). It reads
the portable copies after verifying the payload digest, then matches
each executable to the installed inventory and installer SPDX checksums.

```bash
set -euo pipefail
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p test_embedded_terms.py
python3.13 -IB "$m/embedded_terms.py" "$area/archives" > "$results/embedded.json"
(cd "$results" && printf '%s  embedded.json\n' \
  e6bfb16dfea38a19a0bfc8e144903315a4bbaa9486fe0ee1cee4247551c025cc | sha256sum --strict --check)
```

Expect seven passing controls and `embedded.json: OK`. Two Cloud runs
produced identical bytes. No Windows program was executed. The
[local x64 link check](wix-host-rights.md#local-link-check-for-0caf8165)
and [Windows and GNOME acceptance](candidate-0caf8165.md) remain pending.
