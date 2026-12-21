# Private operator inventory for rewrite/rust

**22,484 distinct artifact IDs across 3,667 runs** were observed in
the records below. This is a lower bound. It counts neither downloads
nor recipients. The December 20 repository count discrepancy of 19
remains unresolved. Further uploads or expiries are possible. Keep
the original observations, including entries now missing from GitHub.

## Scope through December 21, 2026

The [reader](../../tools/rust-qa/prototype/offline/operator_inventory.py)
joins the following records by artifact ID. It preserves the first
observation and checks overlapping entries for agreement.

| Observation | IDs added | Evidence in UTC |
| --- | ---: | --- |
| `baseline` | 21,984 | [December 20 snapshot](assessment-access-e2845a6c.md) |
| `by-run` | 176 | December 21, 11:44:47–11:45:22. The 102 previously unfinished runs returned 1,471 entries including 1,295 already recorded. The additions include the [first 156](delayed-assessments.md), [six from run 735](delayed-assessments.md#run-735-after-completion) and 14 from run 737. |
| `other` | 310 | December 21, 11:45:56–11:46:26. Another 88 runs returned 313 entries, three already recorded. Only complete individual listings were used. The two inconsistent repository queries supplied leads only. |
| `upload-log` | 14 | [Linux package uploads](assessment-access-e2845a6c.md#linux-replay-packages-missing-from-the-later-inventory) outside the retained listings |

The 310 additions have labels for Flatpak validation (98), Pages
validation (96), Flatpak candidates (48), Rust CodeQL (52) and WiX SDK
reports (16). Labels alone cannot establish contents. These 88 runs
are a separate selection from the earlier count of pending work.

For the [historical timing and import checks](candidate-access-e2845a6c.md#check-the-historical-clocks-and-companion-sources)
distinguish the fourteen verified companions from the five ARM64
installer listings without a Windows kit. Compare the source locations
available when each intermediate and final upload was made.

For [all 818 Windows program listings](candidate-source-clocks.md)
check the 50 early uploads and six missing references first. Use
[the verified ZIP index](early-windows.md#repeat-with-private-records)
to locate the program and compiler records by artifact ID. Combining
multiple partial time intervals does not demonstrate actual access.

For the [476 Linux programs](candidate-project-receipts.md#which-copies-need-attention)
review the 34 later expiries across twelve revisions first. Record
independent access and delivery evidence even for the 441 combined
windows. Preserve the mixed first download separately.

## Match Windows installer listings to sources and media

The [offline index](../../tools/rust-qa/prototype/offline/operator_msi.py)
matches all 905 Windows candidate rows to the 22,484-row inventory
by artifact ID, revision, run, name, digest, listing times and source
reference. For the 351 linked and final listings it adds the payload
ID and the [historical SDK and action selection](wix-operator-history.md#historical-workflow-inventory).
All [43 local media rows](wix-operator-history.md#check-the-private-media-worksheet)
match the corresponding x64 payload ID and digest and the same vendor
package pin. Each DVD is referenced from both stages. This does not
double the media count or establish that a local build ran.

| Windows workflow runs | SDK and action | Linked | Final | x64 scheduled expiry after x64 kit |
| --- | --- | ---: | ---: | ---: |
| 1–13 | Vendor SDK and Util | 26 | 24 | 56–157 seconds |
| 14–81 | Vendor SDK and Rust guard | 136 | 136 | 178–922 seconds |
| 82–93 | Source build and Rust guard | 15 | 14 | 257–460 seconds |

Check these records first against actual permissions and download pages.

1. For `e2845a6c` the x64 source listing `17382843106` was scheduled
   to expire on January 3, 2027 at 19:23:08 UTC. Linked archive
   `17383581867` followed 257 seconds later and final archive
   `17383916296` 435 seconds later. Verify equivalent access to the
   matching sources and build materials for each copy. The widest
   x64 difference was 922 seconds for `16671297012` in run 26.
2. All 173 x64 listings had later scheduled expiry than their
   reference. Another 173 ARM64 listings compare against the x64
   clock only. The ARM64 links in runs 82, 83 and 85 and final packages
   in 83 and 85 had no separate kit listing in those runs. Review
   actual bundled materials and any other access routes for each.
3. For the 50 early copies also check [Util sources](wix-util-downloads.md).
   Check the [nested FireGiant evidence](wix-ui-history.md) for the
   24 final companions in that group.
   Reconcile [vendor terms](wix-operator-e2845a6c.md#evidence-only-the-operator-can-supply)
   and [Microsoft host and runtime rights](microsoft-operator-e2845a6c.md)
   for each use. Keep the 43 offline media custody records separate.

These are scheduled times, not observations of actual expiry. The index
does not establish any period without source access, delivery, exemption
or permission. Record answers by artifact ID in the private worksheets.
A listing for a linked copy and one for a final package are separate
even if they contain identical programs.

To reproduce use a private Linux directory, Bash, GNU coreutils, xz,
Info-ZIP and Python 3.12 or 3.13. Set `review` to the directory containing
the original three private evidence ZIPs below. From the LF checkout
root run offline. The reader accepts only the frozen, blank originals.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
qa=tools/rust-qa/prototype/offline
unzip -p "$review/IFW-ae723beb-access-review.zip" worksheet.tsv.xz | xz -dc > "$area/base.tsv"
unzip -p "$review/IFW-e2845a6c-operator-evidence.zip" worksheet.tsv > "$area/candidate.tsv"
unzip -p "$review/IFW-09494138-operator-worksheets.zip" media/dvd-pins.tsv > "$area/dvd.tsv"
python3 -IB -m unittest discover -s "$qa" -p test_operator_msi.py
python3 -IB "$qa/operator_msi.py" "$area"/{base,candidate,dvd}.tsv "$area/msi.tsv"
echo "5597f41eb24a3695bb0e40715da2dbc61e349f566226705df6e05db23eb4ab3b  $area/msi.tsv" | sha256sum --strict -c -
```

Both interpreters passed three tests and matched the 351-row digest.
Keep the index private. No program archive was opened in this comparison.

## Check the two transport copies

The 14 Windows ARM64 ZIPs from [run 737](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49783486638)
matched their recorded sizes and digests. Account separately for both
copies of `ifw-realtime-probe.exe`, SHA-256
`34a101b83f4dcbac46e04dc0ffe63edd9b639de70b202cd545fd0748aff0912d`.
This brings the [nine earlier program hashes](delayed-assessments.md#windows-transport-programs)
to ten distinct hashes.

- At 10:45:01 UTC, artifact `17429662290` contained the program.
  At 11:44:17, `17434296771` repeated all 23 transport files, 430
  YAML files and 27 compiler inputs byte for byte.
- At 11:44:11, 59 minutes and 10 seconds after the first upload,
  `17434322874` listed notices. It alone contained the AGPL heading
  among the outer members checked. Its 1,587 manifest hashes matched.
  It names `ifw-combined-assessment.exe` with a different digest.
  Determine what accompanied each copy and how recipients could obtain
  the correct source at that time. A later listing cannot establish this.
- All 103 project inputs matched Git at `586c6c36`. The dependency
  comparison covered 121 upstream archives, 212 notice files, two
  decoder credits and the hyper-util patch. Confirm the actual linked
  code separately. The 150 direct imports from 17 DLLs include nine
  functions from `VCRUNTIME140.dll`. Check [historical Microsoft
  rights](microsoft-operator-e2845a6c.md#windows-test-files), including
  startup code and any separately supplied runtime. No executable ran.

## Check the WiX reports

Use `wix-reports.tsv` from the [latest comparison](wix-sdk-notices.md#results-at-f7f4dc3d)
in place of the ten-row supplement. The first ten rows are unchanged.
Both Python versions checked the two new IDs against those ten and
the frozen inventory, verified both report downloads and reproduced
the twelve-row worksheet with SHA-256
`2a7a34d172694bfdc01db7dbcb294e0cdbeb2bac2449caeca5c340c694863f2c`.
Preserve private answers by artifact ID. All seven evidence fields are
blank in the supplied copy. These twelve rows cover six additional
diagnostic runs only. Keep them separate from the 22,484 original rows.

For both new jobs include the original WiX TAR, windows-sys 0.61.2,
Visual Studio, Windows SDK, .NET and NuGet inputs in the operator
review. Retain the [fourth source notice](wix-reference-terms.md)
with any authorized copy of the edited selection. The two report
downloads do not establish host entitlement, rights to redistribute
inputs or fulfillment of earlier source obligations.

### Previous supplements

The [pair at 195eb3f4](wix-sdk-notices.md#results-at-195eb3f4)
extended the eight rows below to ten. That worksheet has SHA-256
`474ab668676ab82b951099704d06010083b6caabf7188b902478eb80ce1512dc`.

The [pair at 0c4496bc](wix-sdk-notices.md#results-at-0c4496bc)
extended the six rows below to eight. That worksheet has SHA-256
`dcf29126fa94cc6234d18557343b9fbd03d03aa25d679dbb815e9b2faa87338c`.

The [later pair at 95b9a891](wix-sdk-notices.md#hosted-repeat-at-95b9a891),
[two at 8d719ad9](wix-sdk-notices.md#results-at-8d719ad9) and
[two at 9d516c65](wix-sdk-notices.md#results-at-9d516c65) add six
report-only downloads outside the frozen inventory. The private
`wix-reports.tsv` in the 9d516c65 comparison uses the same 22 columns.
Both Python versions checked the IDs against the 22,484 original rows,
matched archive sizes and digests to the three run listings, verified
the two JSON members, host and corrected SDK in each and reproduced
worksheet SHA-256
`3216f2a555b4d645aad0a2cddb3371ee6ba616bdc86982d87695d727e462f8a2`.

Keep this supplement separate. Fill the seven [evidence columns](#complete-a-private-working-copy)
on a private working copy. Review all six full TAR acquisitions and
the applicable [host agreements](wix-host-rights.md#public-agreement-texts).
Separate the five additional inputs staged only in full builds from
the reduced jobs. No software was found inside these six downloads.
The listed expiry times cannot prove deletion of copies or who had
access. This supplement covers only these three WiX runs.

All 16 ZIPs across eight runs in the snapshot contained only `host.json` and `sdk.json`.
This extends the [Visual Studio comparison](wix-vs-inputs.md) to both
reports from [run 50756117063](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50756117063).
The compiler and SDK selection produced the same receipt digest
`1128ba1cba8ad6b8818abca35a35da4f7601dd4ca95cea3f0225d8ba9b892c56`
for every report. There was no SDK binary in these 16 downloads.
Review [Microsoft tool use](microsoft-operator-e2845a6c.md#hosted-use-and-local-reproduction)
and [WiX coverage or exemption](wix-operator-e2845a6c.md#evidence-only-the-operator-can-supply)
for each period. Check earlier full TARs, historical Util installers
and any actual tool transfers separately.

## Complete a private working copy

Import every column as text. Keep the blank original. The 1,265
[candidate comparisons](candidate-access-e2845a6c.md) and 14 Linux
references identify records to investigate. The reader checks the
Linux report and source IDs, hashes, runs and revisions. In 12 cases
`package_revision` differs from `run_revision`. Use the package revision
for the source comparison. `logged_utc` preserves the log time where
API creation and expiry fields are unavailable.

Fill the seven trailing columns with references to private records for
access, delivery, terms, notices, source availability, independent trial
and any remedy. Preserve unknowns. Record the service, dates, parties,
access conditions, matching bytes and what instructions were visible
beside each download. Apply the [source delivery checks](source-duties-e2845a6c.md#check-the-route-available-to-the-recipient)
to each transfer. Distinguish [MS-RL for WiX code and AGPL build materials](wix-operator-e2845a6c.md#two-different-source-obligations).
A build report supplies neither the preferred sources nor a license grant.
Rehearse [independent reconstruction](recipient-record-e2845a6c.md)
with the [actual SDK inputs](recipient-sdk-e2845a6c.md) and independently
licensed tools. Access, grant, delivery and trial records remain open.

## Reproduce the private comparisons

Use an LF checkout at `ae723beb9a3dc7ee13a0a218ac0f541e3e44b9f5`
on Linux with Git, Bash, Python 3.12 or 3.13, Info-ZIP, xz, GNU coreutils
and 50 MiB of private workspace. Run the [December 20 replay](assessment-access-e2845a6c.md#replay-the-private-snapshot)
first and retain `review`. From the repository root set `proof` and
`operator` to the absolute paths of `IFW-ae723beb-access-review.zip`
and `IFW-6cea6a85-operator-checks.zip` respectively.

```bash
set -euo pipefail
umask 077
echo "8b44d672a67f810c42ac45d975d21efd89e62b3a0adffc6b6871e840afdffb46  $proof" | sha256sum --strict -c -
echo "9bf4f523ab601b4d87528737b8ab0151e4b8ce7b4df5a6dff5f8a8748271a7bd  $operator" | sha256sum --strict -c -
work=$(mktemp -d)
updates="$work/evidence"
qa=tools/rust-qa/prototype/offline
unzip -q "$proof" -d "$updates"
(cd "$updates" && sha256sum --strict --quiet -c SHA256SUMS)
unzip -p "$operator" replay/replay14.tsv > "$work/replay14.tsv"
python3 -IB "$qa/test_operator_inventory.py"
python3 -IB "$qa/operator_inventory.py" "$review/index" "$updates" "$work/replay14.tsv" "$work/worksheet.tsv"
xz -dc "$updates/worksheet.tsv.xz" | cmp - "$work/worksheet.tsv"
```

Expect six tests, 22,484 IDs and worksheet SHA-256
`2c99409c37e15a48aa3306c6255628502fa69c2b1226495da8bcec4925913299`.
Both Python versions matched.

For the optional archive checks use authorized originals named
`<artifact_id>.zip` in `archives`. Use the 16 IDs in `wix-reports.json`
and 14 in `report737.json` under `archives`. The second comparison also
needs Git objects for `586c6c36` and the 120 original registry archives
in `artifacts/rust/cargo-home/registry/cache/ifw-originals`.
Keep those inputs separate from the evidence ZIP.

```bash
python3 -IB "$updates/readwix.py" "$updates/other" "$archives" > "$work/wix.json"
cmp "$updates/wix-reports.json" "$work/wix.json"
python3 -IB "$updates/read737.py" "$updates/by-run/49783486638.tsv" "$archives" > "$work/run737.json"
cmp "$updates/report737.json" "$work/run737.json"
```

Expect silent comparisons. Both interpreters produced identical reports
for each set. The WiX check ran from local archives. Run 737 used
authenticated ZIPs read in memory. Its local file adapter was not run.
No independent recipient, installation or distribution was tested.
