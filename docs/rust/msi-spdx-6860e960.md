# Private SPDX review of MSI 0.2.2518

Use the [original products](candidate-artifacts.md#wix-database-at-6860e960)
at `6860e9607a6d1a4e52ca5ead4f8699ad35b927c0` and record the
observer separately. The [supplements](candidate-artifacts.md#spdx-review-at-6860e960)
add verified copyright text and explain the decisions for each file.
They leave both MSIs and both companions intact. Each MSI still has
**nine of twelve installed files concluded**. Preserve `AGPL-3.0-only`
as the project declaration. Retain `NOASSERTION` for each of the
following four conclusions on each target. RI-AC09 remains open.

| Scope | Decision supported by the evidence | What remains to decide |
| --- | --- | --- |
| [Editor](msi-editor-terms.md#blend-and-outline-checks-at-6860e960) | Preserve MIT and BSD terms for the blend implementations, MIT and FTL including the relevant Adobe patent conditions for the outline ports and OFL-1.1 for the five embedded fonts. The CharString checks identify 172 direct calls on x64 and 176 on experimental ARM64. The [CFF stack](msi-editor-terms.md#cff-operand-stack) adds five references to three FreeType donors. | Identify the remaining optimized and generic contributions with their specific grants. The two replaced source quotations do not extinguish the conditions on adapted code. |
| [Worker](msi-worker-terms.md#indirect-worker-inputs-at-6860e960) | Retain source grants for all 60 and 63 linked inputs without direct Cargo text. Each worker has 23 additional names at 21 addresses. | 35 and 38 lack a symbol or ICU match. Establish what remains of `encoding_rs`, `simdutf8` and `sync_wrapper` before using their terms in a binary expression. Dictionary strings identify no holder. |
| [Notice ZIP](msi-notice-terms.md#separate-credits-for-34-mit-grants) | Keep all 34 original MIT documents. Five have separate source credits, eight have credits for other material or options and 21 have no other named claim in scope. All 76 named occurrences in the 1,836 files examined were accounted for. Preserve [the seven donor matches](msi-donors.md), including the complete Sean Barrett grant for the PNG quotation. | Distinguish permissions to reproduce intact notices from the underlying code grants, particularly [templates, inherited indexes and commentary](msi-composites.md). A license for code cannot automatically be applied to all surrounding prose. |
| [Installer](msi-coverage-6860e960.md#installer-database-and-package) | Apply the project grant to original project packaging and the process guard. The mechanical arrangements below show no additional independent grant to apply. Keep the guard separate from the twelve installed files and four companion-only records. | Assess any independently original selection of schema and material, then combine the applicable conditions on the installed works and database. Do not copy the binder's license onto its output. |

The [subsequent range review](msi-snippets-6860e960.md) refines the
worker caller decisions, records individual SPDX conclusions and
reconciles database selection. Preserve these earlier documents as
the inputs to that review.

## Physical arrangement

The [archive reconstruction](../../tools/rust-qa/prototype/msi/notice_arrangement.py)
recreated both stored ZIPs byte for byte from the member contents,
sorted paths, fixed date and file attributes. This includes all 353,394
and 352,682 bytes outside the contents. Package, native and font
references cover 1,628 and 1,625 distinct members. Guide and credit
references add 18 and 17. Three generated members complete each set
of 1,649 and 1,645. Each target has 95 paths with multiple references.

Keep original project writing under the project grant. Follow the
[separate runtime selections](windows-rust-std.md#select-the-rust-terms-per-executable)
for 42 credit blocks mapped to 96 source paths. Keep the four Granit
documents. Both generated JSON files carry the same full extracted text
as the pinned original. The [SPDX data license](https://spdx.github.io/spdx-spec/v2.3.1/document-creation-information/#62-data-license-field)
covers the contributor's metadata. [CC0 sections 2 and 4](https://creativecommons.org/publicdomain/zero/1.0/legalcode.en)
do not waive third-party rights in copied texts or trademarks.

The [database reconstruction](../../tools/rust-qa/prototype/msi/msi_layout.py)
matched all 22 table streams per installer, including `_Tables` and
`_Columns`. It encoded 361 rows into 4,660 bytes using the exported
values, existing two-byte string identifiers with slot three vacant,
biased numeric fields and a binary stream marker. Sorting by encoded
primary keys and writing column by column reproduced every byte.
The 106 validation keys cover the 104 columns and two summary fields
exactly. All column nullability flags follow from bit `0x1000`.
This does not independently derive the string identifiers, schema,
field values or [sequence choices](msi-coverage-6860e960.md#installer-database-and-package).

The fourteen summary properties including padding reproduced 492 and
504 bytes respectively. Microsoft documents the [title](https://learn.microsoft.com/en-us/windows/win32/msi/title-summary)
`Installation Database` and [keyword](https://learn.microsoft.com/en-us/windows/win32/msi/keywords-summary)
`Installer`. The [creating application](https://learn.microsoft.com/en-us/windows/win32/msi/creating-application-summary)
identifies the recorded WiX build. The other fields encode project
values, platform and database constants, the package code and fixed times.

For review under German and EU law distinguish a creative selection
or arrangement under [UrhG §4](https://www.gesetze-im-internet.de/urhg/__4.html)
from technical ordering. The [Court's press summary of C-604/10](https://curia.europa.eu/jcms/upload/docs/application/pdf/2012-03/cp120016en.pdf)
explains the relevance of creative freedom and the limits of effort
alone. Only the press summary was available for this comparison.
A substantial investment in obtaining, verifying or presenting
contents is a separate [§87a question](https://www.gesetze-im-internet.de/urhg/__87a.html).
The reconstruction cannot decide that question or the applicable law.

## What the two supplements assert

[The generator](../../tools/rust-qa/prototype/msi/msi_supplement.py)
checks six report hashes, their target and product identities, original
installer records and the external portable SPDX checksum and namespace.
Each new namespace depends on the review contents including its UTC time.
The versioned [creator](https://spdx.github.io/spdx-spec/v2.3.1/document-creation-information/#68-creator-field)
identifies the review tool. Original portable and installer creator
strings omit a tool version. Preserve these historical bytes for replay.
New [portable](../../tools/rust-qa/prototype/portable_sbom.py) and
[installer](../../tools/rust-qa/prototype/msi/inventory.py) documents
use the paired generator revision as their version. The installer
checks the version against the build receipt. The [four-platform replay](cargo-notice-review-07e3a7ef.md#replay-the-notice-generator)
reproduced the historical originals and checked the simulated creator change.
For both [installer readbacks](candidate-6860e960.md#check-the-product-without-installing-it)
the unchanged product checkout with only the new `inventory.py` overlaid
recreated the complete original companion. The SHA-256 values were
`7b3344fb46f9fb23a7ab3d5431359659b364db939a3101f5a4259b894efbb6fe`
and `79e26784d8ff5e43e0425f041a9e8696f0aaec7b2367f88a02276084ec5597f1`
respectively. A new product build with these generator versions is untested.

[File §8.8](https://spdx.github.io/spdx-spec/v2.3.1/file-information/#88-copyright-text-field)
and [package §7.17](https://spdx.github.io/spdx-spec/v2.3.1/package-information/#717-copyright-text-field)
allow partial copyright text. Three distinct lines come from the five
embedded font name tables, cross-checked against the notices including
marks and versions. Four more are copied from the Barrett and runtime
notices. Use the three for the editor and all seven for the ZIP and
package. Leave the worker copyright unknown. Keep partial license
findings in comments. No exhaustive list of detected licenses is inferred.

These credits cannot satisfy a requirement for the distributor's own
valid program copyright notice. Follow the [host agreement decision](wix-host-rights.md#choose-the-agreement-for-the-hosted-jobs)
and [private operator record](wix-operator-history.md#private-decision-record).
The [unsupported .NET 6 input](wix-host-rights.md#end-of-support-applies-to-a-build-input)
requires a separate maintenance decision. None of eleven compared DLLs
matched a complete file of the 34-file binder. This does not exclude
fragments or confer redistribution rights. Actual contracts, entitlements,
historical WiX use and recipient rebuilds remain unverified. No external
transfer is approved. The [Windows x64 VM](candidate-6860e960.md#windows-x64)
and [GNOME x64](candidate-6860e960.md#gnome-x64) trials have **not run**.
Use isolated profiles, synthetic data and the linked commands and expectations.
Both ARM64 targets remain experimental with build-only acceptance.

## Reproduce the review

On Linux use Bash, GNU coreutils, Git with the original commit, Python
3.13 with jsonschema, unzip, msitools and 7-Zip with Compound support.
Set `archives` and `bundle` to the verified [private transfer](candidate-6860e960.md#verify-the-transfer)
and [supplement ZIP](candidate-artifacts.md#spdx-review-at-6860e960).
Run from the repository root. To regenerate the four source reports
use the editor, worker, MIT and donor instructions linked in the table.
The following replay consumes those four pinned reports offline.

```bash
set -euo pipefail
umask 077
work=$(mktemp -d)
m=tools/rust-qa/prototype/msi
unzip -q "$bundle" -d "$work/check"
(cd "$work/check" && sha256sum --strict --check SHA256SUMS)
for pair in msi_layout:layout notice_arrangement:arrangement; do
  python3.13 -IB "$m/${pair%:*}.py" "$archives" > "$work/${pair#*:}.json"
  cmp "$work/${pair#*:}.json" "$work/check/reports/${pair#*:}.json"
done
python3.13 -IB "$m/msi_supplement.py" "$archives" "$work/check/reports" \
  "$work/reviewed" --created '2026-12-20T16:21:33Z'
for arch in x64 arm64; do
  cmp "$work/check/spdx/$arch.spdx.json" "$work/reviewed/$arch.spdx.json"
done
sha256sum "$work/reviewed/"*.spdx.json
python3.13 -IB -m unittest discover -s "$m" -p '*test*.py'
```

Use curl for the schema or supply the same verified file offline.
Schema validation checks structure. It cannot determine rights.

```bash
curl -fsSL https://raw.githubusercontent.com/spdx/spdx-spec/v2.3.1/schemas/spdx-schema.json -o "$work/schema"
echo "4126dc29f15e92feec92e9622f4939131ad58b125d6f578aa93e980a6e6f3212  $work/schema" | sha256sum --strict -c -
python3.13 -IB - "$work" <<'PY'
import json, jsonschema, pathlib, sys
root = pathlib.Path(sys.argv[1])
schema = json.loads((root / 'schema').read_bytes())
for arch in ('x64', 'arm64'):
    doc = json.loads((root / 'reviewed' / (arch + '.spdx.json')).read_bytes())
    jsonschema.validate(doc, schema, format_checker=jsonschema.FormatChecker())
    print(arch, doc['creationInfo']['creators'])
PY
```

Both documents matched the schema and replayed byte for byte. All 415
MSI tests passed on Python 3.12 and 3.13. Expected SHA-256 values are
`8f6f79e76b3cc3b485c34c15d1ed476344c9440e454a9ccfb6de79d32c36101c`
for x64 and `e8c6df8ce017e7b58e791d8e55a958b9f2378d61b7028e8409068dcbc8918128`
for ARM64.
