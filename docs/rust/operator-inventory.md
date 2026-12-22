# Private operator inventory for rewrite/rust

The December 20 repository count discrepancy of 19 remains unresolved.
Keep original observations, including entries now missing from GitHub.
Further uploads or expiries are possible.

## Later Windows assessment jobs

### December 22 queue review at 16:23 UTC

Of the latest 300 desktop assessment runs on `rewrite/rust`, 133 were
unfinished. The original workflow objects for 71 required a private
repository at both relevant upload steps. Two older workflow objects
covered the other 62. [Run 777](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50095644854)
was already running and had completed both upload steps. It was left
alone. No current jobs were selected.

The operator authorized cancellation of only the 61 pending older
runs. Each still had the same repository, branch, revision, attempt,
workflow, artifact inventory and single pending Windows ARM64 job
immediately before its ordinary cancellation request. The follow-up
at 16:29 UTC confirmed all 61 cancellations. All 835 previously
listed artifacts still matched by ID and digest. Keep their access
and distribution records open. The 835 entries overlap earlier
inventories and must not be added to the historical lower bound.

### Earlier observation at 04:30 UTC

**22,686 distinct listings across 3,673 runs** through the observation
at 04:30:37–04:31:12 UTC on December 22, 2026. The 102 runs returned
1,661 entries. All 1,646 earlier records remained listed with their
original expiry, none marked expired. The fifth private worksheet adds
seven Windows ARM64 records for run 757 and eight for 759. Keep all
five sheets. This lower bound cannot establish who obtained a copy.

The 15 new ZIPs and the earlier standalone program for 757 matched
the listed sizes and hashes. Readback covered 3,539 outer entries.
The storage ZIP repeated all 23 standalone members for 757. No
downloaded program was executed. The new program from 759 brings
the total to **24 transport programs in 47 ZIPs**.

- All 24 have the [same imports](#windows-runtime-and-notice-findings).
  Keep [Microsoft build and runtime evidence](microsoft-operator-e2845a6c.md#windows-test-files)
  for these historical test files separate from both product MSIs.
  An import does not establish distribution of a DLL.
- The notice ZIP for 757 appeared 3,270 seconds after its probe.
  Its 1,587 members cover a different executable. All 22 comparisons
  show the same three absent package records and five absent standalone
  files described below. No corresponding notice listing appeared for
  726 or 759. Check the actual delivery including the project license.
- Anonymous retrieval matched 2,472 source hashes across the 24
  revisions and all 121 dependency archives. Six source paths omitted
  from the records were identical across revisions. Preserve the
  complete editable sources, patches, notices and scripts. Check the
  [source route for each recipient](source-duties-e2845a6c.md#check-the-route-available-to-the-recipient)
  over the full period of access. This retrieval cannot establish past
  availability or an independent rebuild.

### Check queued uploads before relying on current protections

The last 300 desktop assessment runs on this branch at 04:32:52–04:33:04
UTC included 153 unfinished runs. In 81 of them both relevant upload
steps required a private repository. **72 earlier runs still used the
old upload conditions.** The Windows ARM64 jobs checked at
04:35:36–04:36:32 UTC matched those 72 run records by attempt and
revision. 71 were pending and one was running. The older workflow
can upload the standalone program after installation succeeds and
includes the same directory in an unconditional storage upload.
Newer guards do not change those queued definitions.

Recheck the current run, attempt, original workflow, matrix jobs and
artifact listings before any action. Preserve completed work. Obtain
explicit authorization before cancellation. A cancellation cannot
recall earlier uploads. No runs were changed in this observation.
The separate queued feasibility run is outside these counts.

### Repeat the five-sheet comparison

First complete the [four-sheet comparison](#repeat-the-december-22-comparison).
Keep its variables and a local checkout with the original Git objects.
In the same private Bash session run

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
queue=$(mktemp -d)
packet="$archives/IFW-d806e0b2-operator-queue.zip"
echo "c73636c46e872f49ff9c8cb2e152fa83a532b74aee0638b95e7aec1e479b8ff4  $packet" |
    sha256sum --strict -c -
unzip -q "$packet" -d "$queue"
(cd "$queue" && sha256sum --strict --quiet -c SHA256SUMS)
previous=(--previous "$latest/python3.tsv" 7fbf93642270a88123eee8e3c477cf57a619076fe3297385cea4948e79370594)
python3.13 -IB "$qa/operator_followup.py" "$review/index" "$queue/by-run" \
    "$proof"/{base,wix,check}.tsv "$queue/checked.tsv" "${previous[@]}" > "$queue/summary.json"
cmp "$queue/checked.tsv" "$queue/python3.tsv"
cmp "$queue/summary.json" "$queue/python3-summary.json"
python3.13 -IB "$queue/risks.py"
python3.13 -IB "$queue/jobs.py"
python3.13 -IB "$queue/verify.py"
python3.13 -IB "$queue/copies.py" "$archives/IFW-442f073f-private-probe-notices.zip" > "$queue/copy-check.json"
cmp "$queue/copy-check.json" "$queue/copies-python3.json"
python3.13 -IB "$queue/legacy.py" > "$queue/legacy-check.json"
cmp "$queue/legacy-check.json" "$queue/legacy.json"
previous+=(--previous "$queue/python3.tsv" 620cebad188562ec037cc68fc414f6317c0fffd88b73b4eb3483ad3935ac3a46)
```

Expect 72 matching job states, 15 additions, 24 programs, 47 copies,
22 notice comparisons and 216 input hashes. For the optional readback
and anonymous comparison below use the files under `queue` in place
of `latest`, the 16 ZIPs in `selection.json` and 24 source matches.
For another listing keep **both** entries in `previous`. Use the
[102 individual queries](delayed-assessments.md#repeat-privately) with
`"$queue/by-run/ids"` in a fresh directory named by `later`, then run

```bash
python3.13 -IB "$qa/operator_followup.py" "$review/index" "$later" \
    "$proof"/{base,wix,check}.tsv "$later/new-ids.txt" "${previous[@]}" > "$later/changes.json"
```

Investigate changes and complete the [private evidence fields](#complete-a-private-working-copy)
on working copies. The original worksheets have no delivery approvals.

## Additional transport copies through December 22

**22,671 distinct listings across 3,673 runs.** At 02:56:29–02:57:03
UTC on December 22, 2026 the 102 previously unfinished runs returned
1,646 entries. All 1,590 earlier entries agreed, including scheduled
expiry. No row was marked expired. The [new comparison](../../tools/rust-qa/prototype/offline/operator_followup.py)
adds 56 Windows ARM64 entries to the three earlier worksheets. They
came from desktop assessment runs 753–757. Keep the four worksheets
separate. This is a lower bound on listings. The repository count
discrepancy and actual downloads remain open.

All 56 ZIPs and the earlier standalone probe from run 753 matched
their listed sizes and SHA-256 values. Checks covered 14,024 outer
members and the nested source ZIPs in four storage copies. No Windows
program was executed. Four standalone probes were new. Four storage
ZIPs repeated all 23 members of their corresponding probe ZIP, including
the earlier run 753. Run 757 still had only seven entries on this target.

### Windows runtime and notice findings

The [earlier reviews](#nine-more-transport-programs) and this comparison
identify **23 distinct transport programs in 45 ZIPs**. All 23 import
150 symbols from 17 DLL names including nine from `VCRUNTIME140.dll`.
The nine earliest storage copies also matched their original executable
hashes and source records. Preserve both artifact IDs where the same
image appears twice. Review [compiler, startup and runtime rights](microsoft-operator-e2845a6c.md#windows-test-files)
for each use. These are historical test programs outside the product MSI.

- Runs 726 and 757 had no corresponding ARM64 notices listing at the
  observation time. For the other 21 programs the separate notice ZIP
  appeared 3,230–3,737 seconds after the standalone probe, and four
  to seven seconds before the storage upload.
- All 21 verified manifests and their 1,587 members each concern
  `ifw-combined-assessment.exe`. Its digest differs from the probe.
  Each matched 118 of 121 upstream package archives and the notice
  bytes for those packages. The missing package records were
  `alloc-no-stdlib` 3.0.0, `alloc-stdlib` 0.3.0 and
  `brotli-decompressor` 6.4.2.
- Five of 215 probe inputs lacked a byte-identical standalone member in
  every separate notice ZIP. These were two crate licenses, two upstream
  decoder credits and the hyper-util patch. The probe ZIPs already
  contained the upstream credits and patch. Review the actual combination
  delivered. A dependency graph includes build inputs and does not
  determine the license of every linked object.

The private comparison retains all 215 inputs plus the project license.
A clean anonymous acquisition matched 121 crate digests and all 2,369
recorded source hashes for the 23 programs. [Six omitted legacy paths](#missing-local-source-hashes)
were identical across all 23 revisions. Keep the entire project at each
revision, dependency archives, modifications and build scripts available.
A successful fetch today cannot establish earlier access or remedy.

### Repeat the December 22 comparison

Use an isolated Linux guest with Bash, Info-ZIP, Git, GNU coreutils,
Python 3.13 and the full LF checkout. Keep `archives`, `review` and
`proof` from the [previous worksheet comparison](#repeat-the-supplementary-comparison).
The separate operator archive contains reports and notices only.
Check the archive before reading or running any of its helper scripts.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
latest=$(mktemp -d)
record="$archives/IFW-4dfaed02-operator-followup.zip"
echo "d8e8bd6b0be9f84313e02a160d42bc4bde571c70853780a1f07d4a892b0e83f7  $record" |
    sha256sum --strict -c -
unzip -q "$record" -d "$latest"
(cd "$latest" && sha256sum --strict --quiet -c SHA256SUMS)
python3.13 -IB "$qa/operator_followup.py" "$review/index" "$latest/by-run" \
    "$proof"/{base,wix,check}.tsv "$latest/check.tsv" > "$latest/summary.json"
cmp "$latest/check.tsv" "$latest/python3.tsv"
cmp "$latest/summary.json" "$latest/python3-summary.json"
python3.13 -IB "$latest/verify.py"
python3.13 -IB "$latest/copies.py" "$archives/IFW-442f073f-private-probe-notices.zip" > "$latest/copies.json"
cmp "$latest/copies.json" "$latest/copies-python3.json"
python3.13 -IB "$latest/legacy.py" > "$latest/checked.json"
cmp "$latest/checked.json" "$latest/legacy.json"
```

Expect 56 additions, 23 programs, 45 copies, 21 notice comparisons
and 216 input hashes. For the optional file readback put the authorized
original ZIPs in `originals` as `<artifact_id>.zip`. The private
`README.md` lists the two selections of 57 and 30 with four shared IDs.
Use the verified registry cache and keep all binaries outside the checkout.

```bash
cache=artifacts/rust/cargo-home/registry/cache/ifw-originals
python3.13 -IB "$latest/readback.py" "$originals" "$cache" > "$latest/checked-files.json"
cmp "$latest/checked-files.json" "$latest/python3.json"
python3.13 -IB "$latest/near.py" "$originals" > "$latest/checked-notices.json"
cmp "$latest/checked-notices.json" "$latest/near-python3.json"
```

For the optional anonymous source comparison mount the verified
`public`, `public.py`, `revisions`, `crates`, `report.json`,
`graph.json`, `legacy.py` and `legacy.json` files under `/proof`
read-only in an empty Linux guest. Use Git, curl, Python 3.13 and
Bubblewrap with user namespaces and public network access. Keep the
product archives, private checkout and credentials out of the guest.
Run `bash /proof/public > /tmp/observed`. Require 23 source matches,
121 crate hashes and a successful offline comparison of the local
legacy sources. Compare the output with `publiclog` separately.

For another listing repeat the [102 individual queries](delayed-assessments.md#repeat-privately)
in a fresh private directory. In the metadata block use
`"$latest/by-run/ids"` for the loop input and keep `later` as the new
listing directory. From the current observer run

```bash
previous=(--previous "$latest/python3.tsv" 7fbf93642270a88123eee8e3c477cf57a619076fe3297385cea4948e79370594)
python3.13 -IB "$qa/operator_followup.py" "$review/index" "$later" \
    "$proof"/{base,wix,check}.tsv "$later/new-ids.txt" "${previous[@]}" > "$later/changes.json"
```

Use `--previous` once for each additional frozen worksheet. An unchanged
snapshot produced only a header when repeated. Investigate `missing`,
`markedExpired` and `changedExpiry` without dropping prior evidence.
Complete the [seven private evidence fields](#complete-a-private-working-copy)
on separate copies.

## Later Windows uploads and five MSI copies

**22,615 distinct artifact IDs across 3,673 runs** in three private
worksheets through December 21, 2026. Preserve the 22,484 original
rows, the [twelve WiX reports](#check-the-wix-reports) and the 119
additional rows separately. Their IDs are disjoint. All nine additional
desktop runs already had other entries. This remains a lower bound on
listings. The count cannot establish downloads or recipients.

### Notice evidence for later transport builds

From `71e3c9ce` retain [transport-notices.zip](../../tools/rust-qa/realtime/README.md#standalone-transport-notices)
with every copy, including the later desktop upload. Two reconstructions
per target on each of Python 3.12 and 3.13 matched for all four graphs.
The Windows graphs had 206 x64 and 212 ARM64 crate notices, the Linux
graphs 210 each. Two extra decoder texts accompanied each. The native
Linux x64 run verified 215 members including the project license, source
directions and graph. It passed 53 unit tests, 17 connection checks and
76 loopback sessions. No Windows or ARM probe was compiled for this test.

Preserve each recorded source revision, modifications, license and
compiler inputs. Check the HTTP workspace test, native credits and
[Microsoft test program rights](microsoft-operator-e2845a6c.md#windows-test-files)
separately. This does not supply missing files to earlier recipients
or change the historical worksheet counts.

### Missing local source hashes

At `9dfd5c07` the transport receipt also records `ifw-legacy/src`.
The HTTP adapter uses its timestamp code. The regression test compares
all local project crates in Cargo.lock with the receipt before any
acquisition. Hyper-util has its own reconstruction record.

For the first nine programs, run 737 and the nine additions below,
the original reports named the manifest but omitted **six source
paths** each. The 19 runs had 103 recorded files apiece. A fresh
anonymous Git acquisition matched all 1,957 entries offline, including
the two CRLF conversions per checkout. In every tree the six additional
files agreed. Five belong to the library source tree and one is the
separate legacy probe. Both Python 3.12 and 3.13 reproduced the same
report from local Git objects. These source comparisons do not identify
retained machine code or establish what accompanied each transfer.

Preserve each original receipt. Use the private
`IFW-9694c2ee-recovery-checks.zip` verified against the
[status entry](../status.md#recovery-and-source-checks-at-9694c2ee).
In an isolated guest with a trusted full LF checkout on `rewrite/rust`,
Git, Python 3.13 and Info-ZIP, set `evidence` to the absolute archive
path. From the repository root run

```bash
set -euo pipefail
umask 077
proof=$(mktemp -d)
unzip -q "$evidence" -d "$proof"
(cd "$proof" && sha256sum --strict --quiet -c SHA256SUMS)
python3.13 -IB "$proof/history/legacy.py" > "$proof/check.json"
cmp "$proof/history/all-legacy.json" "$proof/check.json"
```

Expect 19 records and a silent comparison. The script uses Git objects
already present. To repeat the availability check, use a fresh temporary
directory as HOME with no credentials, then fetch the listed revisions
before running the Python command inside that repository offline.

```bash
export HOME=$(mktemp -d)
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0
git init -q --template= -b rewrite/rust "$HOME/observer"
cd "$HOME/observer"
git -c credential.helper= -c http.extraHeader= -c http.followRedirects=false \
  fetch --no-tags --no-recurse-submodules --depth=1 --no-write-fetch-head \
  --stdin https://github.com/VoltKraft/immich-folder-watch.git < "$proof/history/revisions"
git fsck --full --no-dangling $(cat "$proof/history/revisions")
```

On Linux with the pinned compiler, verified offline Rust workspace,
reconstructed hyper-util and the standalone Cargo cache prepared by
the [native runner](../../tools/rust-qa/realtime/README.md#running-the-native-assessment),
set `CARGO_HOME` to that cache. From the matching checkout root run
`bash "$proof/check-http"`. On all four targets the HTTP unit-test
tree including development and build dependencies matched every package
name and version in the standalone graph except the probe itself.
All registry checksums agreed. Expect 121 packages on Windows x64,
124 on Windows ARM64 and 122 on each Linux target. Check the actual
compiler units, features, native inputs and credits independently.
A shared Cargo notice set does not establish a grant for MSVC.

### Nine more transport programs

At 22:00:23–22:00:59 UTC all 102 [previously unfinished runs](delayed-assessments.md)
returned complete individual listings. All 1,471 previously listed IDs
matched. The 119 additions came from desktop runs 739–742, 746, 749,
750, 752 and 753. All concern Windows ARM64. Investigate these
[Microsoft test program rights](microsoft-operator-e2845a6c.md#windows-test-files)
separately from both product MSIs.

- The nine transport ZIPs contained nine distinct programs. Eight
  storage ZIPs repeated all 23 members of the corresponding transport
  ZIP. Record the **17 copies** separately. None of these ZIPs contained
  the AGPL heading in the directly checked members. This check did not
  recursively inspect nested archives.
- Eight separate notices listings appeared 3,418–3,570 seconds after
  the standalone probes. All 1,587 notice entries in each matched, as
  did the project license. Each manifest identifies a different executable,
  `ifw-combined-assessment.exe`. Run 753 had only seven additions,
  including the probe, at this observation. Recheck subsequent uploads.
- The [earlier ten](#check-the-two-transport-copies) and these nine
  programs have distinct hashes and the same imports and notice inputs.
  Each has nine `VCRUNTIME140.dll` imports among 150 from 17 DLLs.
  Verify startup code, compiler rights, notices, actual deployment
  and any runtime transfers for each copy. Preserve the exact build
  scripts, dependency sources, hyper-util patch and decoder credits.
  Review [source availability](source-duties-e2845a6c.md#check-the-route-available-to-the-recipient)
  at the download location and time. No probe ran.

### ARM64 installers without a separate Windows kit

The following three Windows runs failed. All eight original ZIPs matched
the inventory. Keep all intermediate copies out of installation tests.
The [five scheduled expiry differences](candidate-access-e2845a6c.md#check-the-historical-clocks-and-companion-sources)
remain relevant even where matching files can be recovered today.

| Run | Version | Payload | Linked | Final | Editor / worker direct VC imports |
| --- | --- | --- | --- | --- | --- |
| 82 | 0.2.2493 | 17328278923 | 17329270052 | None | 9 / 12 |
| 83 | 0.2.2494 | 17328703434 | 17329370731 | 17329605322 | 9 / 12 |
| 85 | 0.2.2503 | 17333459136 | 17334415861 | 17334575301 | 0 / 0 |

All three linked packages match their portable ZIP, eleven file hashes,
project license, message and guard receipts and repeated MSI digest.
The [historical WiX source build](wix-sdk-build.md) used the same
179 recorded paths and hashes, package `e34cf0f5` and x64 compiler
`bd135c48` in all three. Check the original generator separately from
the modified one at `e2845a6c`. All three report the same hosted
Enterprise installation and native SDK versions. Establish the applicable
[tool grants](microsoft-operator-e2845a6c.md#hosted-use-and-local-reproduction)
independently. The receipts cannot establish who had a license or whether
anyone received the SDK.

The first two portable archives match 1,633 notice hashes each and
the MIT and Apache texts of `windows_aarch64_msvc` 0.52.6. Run 85
matches 1,641 and both texts of `windows_aarch64_gnullvm` 0.52.6.
Its editor and worker use LLVM-MinGW and still import UCRT functions.
The starter remains an MSVC target. Absence of direct VC imports alone
does not determine static rights. Both final ZIPs preserve the four
linked members, including the identical MSI for their run. Their eight
companion members match the source, compiler and SPDX checks. Both
historical installer package conclusions are `NOASSERTION`. Do not
transfer the [0.2.2526 decisions](msi-decisions-e2845a6c.md) to them.

In a clean guest, anonymous Git fetches obtained all twelve revisions
and public crate downloads matched all 121 transport pins and the
additional GNU LLVM target crate. Offline, all 103 source hashes per
probe matched after the two recorded line-ending conversions. For
each installer revision the three editable files alone failed to
import the guard builder. Adding `tools/rust-qa/prototype/windows_codegen.py`
exposed the missing `tools/rust-qa/windows-imports/formats.py`.
Adding both from that same commit restored the import. Keep the
[full project and dependency inputs](candidate-donors-e2845a6c.md).
These results cover source recovery and imports only. No independent
recipient, native compilation, package binding or source delivery was
observed.

### Repeat the supplementary comparison

Use an LF checkout at `f9414b2ff93015336b23d99377cf972e56e92c98`,
Bash, GNU coreutils, awk, xz, Info-ZIP and Python 3.12 or 3.13.
Set `archives` to the private directory of evidence ZIPs and retain
`review` from the [assessment replay](assessment-access-e2845a6c.md#replay-the-private-snapshot).
Include `IFW-442f073f-private-probe-notices.zip` for the first nine
programs. Use an isolated temporary directory with 20 MiB free.

```bash
set -euo pipefail
umask 077
proof=$(mktemp -d)
archive="$archives/IFW-f9414b2f-operator-supplement.zip"
echo "2447ff0cb10ac6eb85fa913d9e41ec5441366323e211ae300e722abdea6d38fb  $archive" | sha256sum --strict -c -
unzip -q "$archive" -d "$proof"
(cd "$proof" && sha256sum --strict --quiet -c SHA256SUMS)
python3 -IB "$proof/supplement.py" "$review/index" "$archives" "$proof/check.tsv"
cmp "$proof/worksheet-additions.tsv" "$proof/check.tsv"
unzip -p "$archives/IFW-f7f4dc3d-operator-review.zip" wix-reports.tsv > "$proof/wix.tsv"
echo "2a7a34d172694bfdc01db7dbcb294e0cdbeb2bac2449caeca5c340c694863f2c  $proof/wix.tsv" | sha256sum --strict -c -
unzip -p "$archives/IFW-ae723beb-access-review.zip" worksheet.tsv.xz | xz -dc > "$proof/base.tsv"
echo "2c99409c37e15a48aa3306c6255628502fa69c2b1226495da8bcec4925913299  $proof/base.tsv" | sha256sum --strict -c -
awk -F '\t' 'FNR>1 {if (NF!=22 || seen[$1]++) exit 1; runs[$2]=1}
 END {print length(seen), length(runs)}' "$proof"/{base,wix,check}.tsv
```

Expect 22,603 before adding the separate WiX rows, then `22615 3673`.
The supplement leaves the [seven evidence fields](#complete-a-private-working-copy)
blank. Preserve the original and record private references on a copy.

For the optional offline ZIP comparison use the full historical Git
objects, the original crates in the reviewed cache and the 33 authorized
ZIPs under `originals` as `<artifact_id>.zip`. The `originals` map in
`report.json` lists every digest. This checks 25 of the 119 additions
and eight previously listed candidate archives.

```bash
cache=artifacts/rust/cargo-home/registry/cache/ifw-originals
python3 -IB "$proof/readback.py" "$originals" "$cache" "$review/index/candidate-access.json" > "$proof/check.json"
cmp "$proof/report.json" "$proof/check.json"
```

Both interpreters produced identical reports. To repeat the separate
source check, mount the unpacked supplement read-only at `/proof` in
an empty disposable Linux guest with Git, curl, Python 3.13, Bubblewrap,
user namespaces, temporary storage and public network access. Review
`public` and `public.py` first. Run `bash /proof/public > /tmp/observed`
then `cmp /proof/publiclog /tmp/observed`. Expect nine source matches,
122 crate hashes and three restored imports after network isolation.
Do not place any product, operator credentials or private checkout
in this guest.

## Scope through December 21, 2026

The original 22,484 rows cover 3,667 runs.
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

### Compare private working copies

After the [five-sheet comparison](#repeat-the-five-sheet-comparison)
keep the original TSVs read-only. Use a private working directory
outside the checkout with 10 MiB free. The following Bash commands
make fresh blank copies for a control. For an ongoing review, set
`working` to the directory containing the five edited files and skip
the creation and copy commands. Export as UTF-8 tab-separated text
with the original header. Sort only whole rows. Keep unknowns empty
and use short private record identifiers without leading or trailing
spaces, control characters or initial `=`, `+`, `-` or `@`.

```bash
set -euo pipefail
umask 077
working=$(mktemp -d)
cp "$proof"/{base,wix,check}.tsv "$working/"
cp "$latest/python3.tsv" "$working/fourth.tsv"
cp "$queue/python3.tsv" "$working/fifth.tsv"
python3.13 -IB "$qa/operator_references.py" \
    "$proof/base.tsv" "$working/base.tsv" \
    "$proof/wix.tsv" "$working/wix.tsv" \
    "$proof/check.tsv" "$working/check.tsv" \
    "$latest/python3.tsv" "$working/fourth.tsv" \
    "$queue/python3.tsv" "$working/fifth.tsv"
```

For each later supplement append `--later ORIGINAL SHA256 COPY` with
the independent digest from the frozen observation. The reader checks
all fifteen listing fields for each artifact in its original sheet.
Stop on missing, repeated, moved or changed records. Correct the export
against the trusted originals and repeat. Never overwrite a frozen
sheet or repin an edited copy.

For the blank control expect 22,686 listings, 22,686 rows without
references and 22,686 blanks in each of seven columns. On working
copies the counts identify unfilled fields. Keep the results private.
The reader neither opens nor prints referenced material. It cannot
detect a valid identifier assigned to the wrong delivery. Check every
reference against the underlying dated evidence. Even with no blanks,
access, independent reconstruction and distribution remain unverified.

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
