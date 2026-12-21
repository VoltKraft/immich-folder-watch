# File and package decisions for the paired installers

The [supplemental assessment](candidate-artifacts.md#named-imports-at-e2845a6c)
covers the intact private MSI packages at `6860e960` and `e2845a6c`.
Each architecture has a separate SPDX 2.3 document for each build.
The applications use AGPL-3.0-only for the combined programs. The
conjunctions retain conditions on the respective software, data and
documentation portions. Keep both original companions byte for byte.
Their reported three open file fields and package field describe the
evidence at creation. Use the separate decisions alongside those records.

| Per installer | x64 | Experimental ARM64 |
| --- | ---: | ---: |
| Installed file conclusions | 12 / 12 | 12 / 12 |
| Embedded installer actions | 1 / 1 | 1 / 1 |
| Editor terms | 28 | 26 |
| Worker terms | 20 | 19 |
| Accompanying ZIP terms | 44 | 44 |
| Package terms | 46 | 47 |
| Extracted license references | 19 | 20 |
| Checked byte ranges | 1,621 | 1,618 |
| Ranges with a conclusion | 1,176 | 1,175 |
| Ranges recording detections only | 445 | 443 |

[Four source excerpts](msi-excerpt-decisions.md#source-passages) cover
the JPEG acknowledgement, ISC comment, Fontations test and pxfm appendix.
Four W3C detections now also have conclusions. Two earlier futures-channel
selections change to MIT for the introduction and BSD-2-Clause-Views for
the grant with its final disclaimer. Preserve the detected text and
existing decisions in the prior supplement. The remaining detections
identify terms in accompanying documents. They confer no blanket right
to adapt the templates. Keep the 46 factual labels per target.

The [editor](msi-editor-decision.md) has independent evidence for
the seven pxfm terms. Individual optimized constants can have several
origins. The [worker](msi-worker-decision.md) uses the linked library
selection with its native and generated portions. An optimized function
may have been eliminated. Preserve every credit and both Sun texts.
The [package decision](msi-package-decision.md) combines the twelve
installed files and the guard, excluding four companion records from
the verification code. Keep the two MinGW public-domain identifiers
with their original text. The package declaration, detection fields,
copyright evidence and conclusions have distinct meanings.

## Successor checks

Verify the [22 GitHub originals](candidate-e2845a6c.md#verify-the-transfer)
and repeat the [compiler, archive and database checks](candidate-e2845a6c.md#check-the-product-without-installing-it)
before using the decisions. Match both target programs and compiler
receipts to independent Linux links, review their standard libraries,
native inputs, sources and credits, and compare the linked editor code.
Use the exact new notices and MSI. Preserve the earlier files as controls.

The [generator](../../tools/rust-qa/prototype/msi/msi_decision.py)
checks the prior reports and application decisions, new link evidence,
source choices, verification code, two portable application identities
and notice manifest. Only the notice guide, manifest and portable SPDX
members may change. The guide substitutes the product commit. Rebuild
the manifest comparison from the three installed program and receipt
hashes. Use the new portable SPDX namespace and checksum. Preserve
unchanged notices and locate every stored byte range again. For each
program range, require the same bytes and count all occurrences,
including duplicates, before using their new positions. The x64 build
moved 1,161 ranges and the ARM64 build moved 1,160.

The [independent reader](../../tools/rust-qa/prototype/msi/check_snippets.py)
checks all thirteen member hashes against the cabinets and Binary stream,
the selections against independent term sets, and each range against
the bytes of the associated installed file. Historical checks retain
their own document digests. The new assessment applies only to these
four hashes. A changed link, database, selection or notice requires review.

## Reproduce both assessments

Use Bash, Python 3.13, Linux x64, GNU coreutils, unzip, 7z and msiinfo.
Set `transfer` to the directory holding both private QA ZIPs, the new
decision ZIP and the [original private evidence](candidate-artifacts.md#wix-database-at-6860e960)
including the review, rights, SPDX, snippet and obligation ZIPs. Verify
their outer digests first. Use the [prior prerequisites](msi-obligations-6860e960.md#reproduce-the-review)
including the pinned Rust tools, validator and schema. Set `validator`
to the Python 3.12 import directory with spdx-tools 0.8.3 and jsonschema
and `schema` to the pinned SPDX 2.3.1 schema. Run at the observer root.

```bash
set -euo pipefail
umask 077
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
m=tools/rust-qa/prototype/msi
work=$(mktemp -d)
unzip -q "$transfer/IFW-e2845a6c-msi-decisions.zip" -d "$work/check"
(cd "$work/check" && sha256sum --strict --check SHA256SUMS)
python3.13 -IB "$m/editor_decision.py" "$transfer" > "$work/editor.json"
python3.13 -IB "$m/worker_decision.py" "$transfer" > "$work/worker.json"
python3.13 -IB "$m/excerpt_decisions.py" "$transfer" --supporting "$work/supporting.json" > "$work/excerpts.json"
for report in editor worker excerpts supporting; do
  cmp "$work/$report.json" "$work/check/reports/$report.json"
done
for id in 6860e960 e2845a6c; do
  extra=()
  if test "$id" = e2845a6c; then extra=(--successor "$work/check/link/review.json"); fi
  python3.13 -IB "$m/msi_decision.py" "$transfer" "$work" "$work/$id" "${extra[@]}" > "$work/$id.json"
  cmp "$work/$id.json" "$work/check/reports/$id.json"
  for arch in x64 arm64; do
    cmp "$work/$id/$arch.spdx.json" "$work/check/spdx/$id/$arch.spdx.json"
  done
  PYTHONPATH="$validator" python3.12 -B "$m/check_snippets.py" --decisions "$id" \
    "$transfer/IFW-$id-private-qa.zip" "$work/$id" "$schema"
done
```

Expect byte-identical reports, documents and the counts above. The
[linked programs](msi-llvm-review.md) and [native sources](windows-rust-std.md)
require their separately provisioned compiler inputs to repeat the builds.
The included link report preserves the three original open fields as
input to the separate file assessment.

## Still open

Use the [access inventory](candidate-access-e2845a6c.md),
[Microsoft comparison](microsoft-operator-e2845a6c.md) and
[WiX assessment](wix-operator-e2845a6c.md). The [Windows recipient trial](windows-recipient-e2845a6c.md)
reproduced five x64 images. The [one-commit comparison](windows-installer-public-e2845a6c.md#verify-the-handoff-separately)
matched the x64 recipe using the reconstructed build record for the
version. Only the separate full-history control needs earlier commits.
The [MSI-only trial](recipient-record-e2845a6c.md#public-reconstruction-records)
still requires actual binding on the disconnected licensed Windows VM.

RI-AC09 remains open. No distribution is approved. Verify the actual
[operator agreements and use history](msi-operator-obligations.md#decisions-for-the-operator),
recipient reconstruction, corresponding source, applicable installation
information and any network source offer. Record authority for modified
sources and downstream obligations privately. No agreement, payment,
exemption or permission has been inferred from a successful build.

**Not run locally.** Follow the [x64 handover](candidate-e2845a6c.md)
for Windows installation, running-process refusal, upgrade, repair,
visible notices, named export, UCRT, restart and removal, and the GNOME
desktop, grants, real mounts, profile integrity and signed update tests.
Keep the [earlier controls](candidate-6860e960.md) separate. Neither
experimental ARM64 target requires runtime acceptance.

## Repeat the successor link and database comparisons

Use the [independent Windows build procedure](windows-gnullvm.md#independent-compiler-comparison-at-6860e960)
with `revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243` and an exact
product checkout. Preserve both build directories with their link maps.
Return to the observer checkout. Follow the [compiler and source checks](msi-llvm-review.md#reproduce-the-comparison)
using the new revision throughout. Omit the two historical SDK import
reports. Instead repeat the [named image checks](msi-operator-obligations.md#regular-packaging)
and [support receipt comparison](candidate-e2845a6c.md#check-the-windows-support-programs-and-spdx-generators).
Use the same baseline for the Trust transcript. Repeat the
[worker inputs and header omission](msi-worker-terms.md#reproduce-the-worker-checks)
with the new revision. Set `builds` to the parent of the two independent
build directories, `archives` to the new checked ZIP directory and
`reports` to the new report directory. Keep the work and transfer paths
from the reproduction above.

```bash
revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243
x64="$builds/build-x64"
arm64="$builds/build-arm64"
cp docs/rust/windows-division-notice.txt "$reports/"
python3.13 -IB "$m/windows_attributions.py" "$revision" "$archives" \
  "$x64/gnu-build" "$x64/result" "$arm64/gnu-build" "$arm64/result" > "$reports/attributions.json"
python3.13 -IB "$m/llvm_review.py" "$archives" "$revision" "$reports" > "$reports/review.json"
python3.13 -IB "$m/editor_terms.py" "$archives" "$reports/review.json" \
  --link-work "$x64/gnu-build" "$arm64/gnu-build" > "$reports/editor-links.json"
python3.13 -IB "$m/worker_portions.py" "$archives" "$reports" "$builds" \
  --revision "$revision" > "$reports/worker-portions.json"
python3.13 -IB "$m/worker_rights.py" "$archives" "$reports" "$revision" > "$reports/worker-rights.json"
python3.13 -IB "$m/msi_strings.py" "$archives" "$transfer/IFW-6860e960-private-qa.zip" \
  --named > "$reports/strings.json"
for report in review editor-links worker-portions worker-rights strings; do
  cmp "$reports/$report.json" "$work/check/link/$report.json"
done
```

Both independent worker probes reproduced 13 x64 and 21 ARM64 compiled
members without the reviewed header. Twelve and twenty compiled object
hashes respectively changed from the earlier workers. Their exact source
and generator records matched. Preassembled objects still require byte
identity. Both database passes accounted for all 234 strings and 887
references per target. After normalizing the product code and version,
the retained strings and table references matched `6860e960`. Repeat
the [earlier validation text check](wix-readback.md) with the original
reference database. Retain the prior changed-description controls.
