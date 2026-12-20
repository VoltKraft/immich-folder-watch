# Individual rights in MSI 0.2.2518

The [x64 and experimental ARM64 installers](candidate-artifacts.md#wix-database-at-6860e960)
use `6860e9607a6d1a4e52ca5ead4f8699ad35b927c0`. Original companions
remain unchanged. Each records nine conclusions for twelve installed
files. The embedded process guard and the four records supplied only in
the companion are accounted for separately. The [paired review](../../tools/rust-qa/prototype/msi/paired_rights.py)
connects each of the remaining files to its own MSI digest and the
corresponding program, credit and database observations.

The [additional review](msi-coverage-6860e960.md) covers more optimized
code, all notice paths, the remaining database strings and scheduled
actions. Keep its reports alongside the original evidence and the
[separate SPDX review](msi-spdx-6860e960.md).

## Decisions for both targets

| Work | What can be carried forward | What still requires a decision |
| --- | --- | --- |
| [Editor](msi-editor-terms.md#editor-checks-at-6860e960) | Keep the project AGPL grant, the Fontations MIT grant and the FreeType notices. The FreeType-derived tables include script, style, blue zone, range and opcode data. | Complete the mapping of other inlined graphics and font material to applicable grants before assigning an expression to the entire executable. |
| [Worker](msi-worker-terms.md#worker-requalification-at-6860e960) | Keep the direct Rust and native credits with the executable, including those for generated data. Check both direct code and transformed HTTP, TLS and Unicode data against each target. | Resolve the remaining transformed literals and inlined portions. Do not infer the grant of an unidentified contribution from the license of the surrounding function. |
| [Notice ZIP](msi-notice-terms.md#individual-terms-in-the-twenty-mixed-credits) | Retain 186 primary excerpt decisions, 40 document decisions and the conditions on 213 passages in 20 mixed documents. The [standalone Apache comparison](msi-notice-terms.md#complete-standalone-apache-notices) also supports supplying the original texts with their works. | Keep the [other standalone texts](msi-notice-terms.md#other-standalone-notices-at-6860e960) and [composite credits](msi-composites.md) with their works. Resolve the collective expression and remaining donor attribution. Permission to copy a notice with a work does not by itself assign the software's license to the notice. |
| [MSI database](wix-readback.md) and aggregate | The description and default comment passages from the [previous products](msi-rights-35097ab0.md#text-generated-by-wix) are absent from this pair. Preserve the source modification and MS-RL notices for the private SDK. | The [functional entries](msi-coverage-6860e960.md#installer-database-and-package) are accounted for. Assess any original arrangement separately. Combine the constituent decisions only after resolving the three files above. |

For the two programs as combined works and the project's original
packaging retain `AGPL-3.0-only`. Each companion declares that project
license. Keep `NOASSERTION` for each complete application file, notice
ZIP and MSI. Neither `NONE` nor applying the project or SPDX data
license to every independently licensed part would reflect the evidence.
The separate [operator history](wix-operator-history.md) and
[Microsoft checks](wix-host-rights.md) concern use and possible delivery
of these tools and outputs. A successful build establishes no contractual
entitlement. RI-AC09 remains open.

## Repeat the paired comparison

Use Linux x64, Bash, GNU coreutils, unzip, jq, Python 3.13, msitools and
7-Zip with Compound and Cab support. Start at the observer root.
[Verify the current transfer and installer companions](candidate-6860e960.md#verify-the-transfer)
and the [prior transfer](candidate-35097ab0.md#verify-the-transfer)
independently. Keep both original private ZIPs. Set `area` to the
current verified directory and `prior_zip` to the **unextracted**
`IFW-35097ab0-private-qa.zip`. Use the
[separate evidence ZIP](candidate-artifacts.md#wix-database-at-6860e960)
for `evidence`. Verify its digest before extraction. No Windows program
needs to run on the review machine.

```bash
set -euo pipefail
umask 077
out=$(mktemp -d)
unzip -q "$evidence" -d "$out"
(cd "$out" && sha256sum --strict --check SHA256SUMS)
m=tools/rust-qa/prototype/msi
reports="$out/reports"
archives="$area/archives"
prior="$out/baseline-35097ab0/disposition.json"
python3.13 -IB -m unittest discover -s "$m" -p test_paired_rights.py
python3.13 -IB -m unittest discover -s "$m" -p test_msi_strings.py
python3.13 -IB "$m/msi_strings.py" "$archives" "$prior_zip" > "$out/strings.json"
cmp "$out/strings.json" "$reports/strings.json"
for pass in 1 2; do
  python3.13 -IB "$m/paired_rights.py" "$archives" "$prior_zip" "$reports" "$prior" > "$out/$pass.json"
  cmp "$out/$pass.json" "$reports/paired.json"
done
jq -e '.distributionApproved == false and .operatorEntitlementsVerified == false and
  (.targets | length) == 2 and
  all(.targets[]; .primaryExcerpts == 186 and .mixedPassages == 213 and
    .selectedDocuments == 40 and (.fileConclusions | length) == 3 and
    all(.fileConclusions[]; . == "NOASSERTION") and .licenseConcluded == "NOASSERTION" and
    .validation.descriptions == 0 and .validation.residualMatches == 0) and
  .targets.x64.unchangedNoticeMembers == 1646 and .targets.arm64.unchangedNoticeMembers == 1642 and
  .targets.x64.standaloneApacheDocuments == 180 and .targets.arm64.standaloneApacheDocuments == 179' "$out/1.json"
```

Expect seven tests, identical comparisons and `true`. The observer
independently hashes both payloads and both MSIs for each generation.
The three regenerated entries are `NOTICE.txt`, `manifest.json` and
`portable.spdx.json`. The notice index must differ only in its revision.
Both JSON files must match the [new inventory comparison](msi-llvm-review.md).
Every other member must be present at the same path and hash as before.
That includes each quoted source, the associated grants and the entire
pxfm credit. Do not add the passage and document counts together.
These checks overlap.

To regenerate the components, repeat the [compiler comparison](windows-gnullvm.md#independent-compiler-comparison-at-6860e960),
[application and inventory review](msi-llvm-review.md#reproduce-the-comparison),
[editor controls](msi-editor-terms.md), [worker checks](msi-worker-terms.md),
[mixed credits](msi-notice-terms.md#repeat-the-individual-credit-review),
[Apache documents](msi-notice-terms.md#complete-standalone-apache-notices)
and [database sweep](wix-readback.md#repeat-the-comparison) on this revision.
Compare the results with the report digests in `paired.json`. Preserve
the [earlier disposition](msi-rights-35097ab0.md#reproduce-the-supplemental-reports)
unchanged. Keep [native Windows and GNOME acceptance](candidate-6860e960.md),
recipient rebuilds and credit delivery pending until run on those hosts.
