# Recipient access through the e2845a6c builds

**Treat prior downloads as possible.** GitHub reported a public repository
on 2026-12-20. A signed-in user with read access can [download workflow
artifacts](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts).
The earlier word “private” describes intended QA use. It does not establish
who had access. This review found no evidence identifying actual downloads
by third parties or the full visibility history. Keep any recipient, contract
and remediation records outside Git.

## Priority for the operator

Use the [combined inventory](operator-inventory.md) for the broader
history. Retain this page's candidate comparisons and the original
access records. Reconcile evidence for each distinct copy.

The [broader inventory](assessment-access-e2845a6c.md) already lost
three listings after 23:41:36 UTC on December 20. The [seven VM
workflows](vm-access-e2845a6c.md) include an expiry on December 21 at
00:18:41 UTC. Include both sets of records immediately.

1. Preserve the private inventory now. Determine past and present access to
   the affected downloads and who controlled each service. Record any other
   source delivery, conditions, recipients, contractor terms and dates.
   Check the [early Util copies](wix-operator-e2845a6c.md#historical-util-copies)
   first. They include separate linked installers and companion archives
   produced with an unfiltered source TAR. The earliest expiry across
   candidate artifacts was 2026-12-26 14:41:52 UTC. Review access restrictions
   and corrective steps promptly with the responsible rights holder or
   counsel. Preserve originals. No artifact removal, repository access change,
   notification or settlement was performed.
2. Apply the [Microsoft review](microsoft-operator-e2845a6c.md) to the
   product, hosted development tools and separately downloadable test files.
   Resolve [vendor WiX access](wix-operator-history.md) for the actual
   users and dates. The [source build](wix-operator-e2845a6c.md) changes
   the basis of the two current bindings only.
3. For each authorized delivery, supply the matching [source, installation
   information and notices](source-duties-e2845a6c.md), including modified
   inputs and relink materials. Check each separate download, including
   the two Notebook builds. Avoid exposing the acquisition archive or
   project test fixtures as a source offer. Verify access under a recipient
   account at the start and throughout the required availability period.
   Record the independently obtained file digests and repeat the
   [Windows](windows-recipient-e2845a6c.md) and
   [Linux](linux-recipient-e2845a6c.md) trials.

## What the two candidate workflows retained

The 2026-12-20 GitHub API snapshot covers 97 distinct commits on
`rewrite/rust`. Windows runs 1–93 listed 905 artifacts and Linux runs
1–98 listed 938. All 1,843 had distinct IDs and reported `expired=false`.
Seven failed Windows runs retained 35 artifacts. Eight failed Linux runs
retained 60. Two failed Linux runs listed none. Count retries by run ID
because this endpoint does not assign artifacts to individual attempts.
These numbers exclude other workflows such as the six x64 VM downloads at
`e2845a6c` and therefore do not cover all prior transfers.

| Separate binary download | Listed | No dedicated same-run source ZIP | Binary listed earlier | Binary expiry later |
| --- | ---: | ---: | ---: | ---: |
| Windows x64 MSI | 86 | 0 | 0 | 86 (94–922 s) |
| Windows ARM64 MSI | 88 | 88 | — | — |
| Windows x64 Notebook | 92 | 6 | 86 | 0 |
| Linux x64 Flatpak | 95 | 0 | 0 | 95 (4–10 s) |
| Linux ARM64 Flatpak | 96 | 1 | 0 | 95 (4–8 s) |
| Linux x64 portable | 95 | 0 | 0 | 95 (3–7 s) |
| Linux ARM64 portable | 95 | 0 | 0 | 95 (3–6 s) |
| Linux x64 Notebook | 95 | 0 | 0 | 95 (5–16 s) |

Windows Notebook runs 82, 83, 85, 86, 90 and 92 and Linux ARM64
Flatpak [run 1](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48986273811)
have no corresponding source artifact under these names. An x64 source
kit can include common code. Check target-specific inputs and build
instructions separately, including for experimental builds. The table
compares creation and expiry fields for each run. These are nominal times.
Other delivery routes, same-time availability, actual content, grant
coverage and historical access require independent evidence.

### Intermediate program archives

**Include the first compiler and support copies in the access review.**
All 87 Windows runs with an x64 source listing had at least one x64
program listed 117–859 seconds earlier and one with an expiry 62–922
seconds later. At `e2845a6c` the offsets were 504 and 435 seconds.
The six failed runs without an x64 source listing retained 28 archives,
including ARM64 MSIs in runs 83 and 85. [All six source trees](candidate-donors-e2845a6c.md)
and 486 external inputs per revision are recoverable from local evidence.
Actual availability to a recipient remains open. The first Windows expiry was
scheduled for December 26 at 14:44:51 UTC for run 1’s x64 compiler
output. That failed run also retained both
[intermediate WiX links](wix-operator-e2845a6c.md#timing-of-the-first-13-windows-runs).
The [50 original WiX downloads](wix-util-downloads.md) confirm the
Util action in both archive types and 24 full WiX source TAR copies.

The table uses **the same run's x64 source listing as a clock reference**
for both targets. ARM64 still has no separate Windows source listing.
Counts in the last two columns include only rows with a reference.
Five ARM64 payloads crossed both boundaries. Count those copies once.

| Windows archive | Listed | From failed runs | No reference | Listed earlier | Expiry later |
| --- | ---: | ---: | ---: | ---: | ---: |
| x64 support | 9 | 4 | 4 | 5 (504–760 s) | 0 |
| ARM64 support | 9 | 4 | 4 | 5 (680–918 s) | 0 |
| x64 compiler output | 90 | 4 | 3 | 87 (117–859 s) | 0 |
| ARM64 compiler output | 90 | 4 | 3 | 87 (123–1,020 s) | 0 |
| x64 payload | 87 | 1 | 0 | 0 | 87 (10–32 s) |
| ARM64 payload | 90 | 4 | 3 | 80 (2–420 s) | 12 (1–210 s) |
| x64 link | 87 | 1 | 0 | 0 | 87 (56–636 s) |
| ARM64 link | 90 | 4 | 3 | 0 | 87 (57–690 s) |
| ARM64 final MSI | 88 | 2 | 2 | 0 | 86 (91–912 s) |

The Windows inventory contains 818 separate program listings and 87
source listings. The [first recipe](https://github.com/VoltKraft/immich-folder-watch/blob/4137b47b97a04eaf24254fc44ae43c8b206c3e7e/.github/workflows/rust-candidate-windows.yaml#L123-L128)
selected the TAR alone. The other 86 source listings also selected
[`desktop.zip` and `worker.zip`](https://github.com/VoltKraft/immich-folder-watch/blob/37792dcd63acd0cdd717cceeb0415035063c357a/.github/workflows/rust-candidate-windows.yaml#L138-L146).
Check those nested programs and their [accompanying terms](source-duties-e2845a6c.md)
even where the outer archive was labelled as sources.

Linux had 476 program listings, 190 separate input listings and 272
GNOME or Immich JSON reports. The [first Linux recipe](https://github.com/VoltKraft/immich-folder-watch/blob/4137b47b97a04eaf24254fc44ae43c8b206c3e7e/.github/workflows/rust-candidate-linux.yaml#L84-L96)
selected `project.pack`, `originals.tar`, a portable TAR and the Flatpak
together. The [original ZIP](#bundled-sources-in-linux-run-1) confirms
this layout. The other 95 runs with programs each had a last scheduled
expiry 5–16 seconds beyond the x64 inputs and 4–8 seconds beyond the
ARM64 inputs for that target. The comparison excludes JSON reports.
Workflow selections describe intended uploads. Verify
actual ZIP members, availability and rights independently.

### Bundled sources in Linux run 1

**The first ARM64 ZIP did include the project and original inputs.**
[Artifact 16621976946](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48986273811/artifacts/16621976946)
was retrieved on December 21, 2026 before its scheduled expiry. Its
166,436,018 bytes matched the historical digest. This is evidence
about one listed ZIP. Record recipients, actual access dates, grants
and any separate transfers on the private worksheet. Keep this mixed
archive private. It is outside candidate acceptance.

For offline readback use a full local observer checkout containing
`4137b47b97a04eaf24254fc44ae43c8b206c3e7e` and `e2845a6c`,
Git 2.56.1, Bash, Python 3.12 or 3.13 and GNU coreutils. Set `first`
to the original ZIP and `review` to a new private directory.
The [checker](../../tools/rust-qa/prototype/offline/candidate_first.py)
compares compressed Git bytes. Record the Git and compression versions
if a reconstruction differs.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
echo "01d4432a0a850a7a013b6e8121293f6371ff56b8b9e37e978419bdd7b09b50cd  $first" | sha256sum --strict -c -
python3 -IB "$qa/test_candidate_first.py"
python3 -IB "$qa/candidate_first.py" "$first" > "$review/first.json"
echo "6e5a333a8a7c2b30dfeac0dc8514d09f14f16640640bd1666ccbfd691b8fda71  $review/first.json" | sha256sum --strict -c -
```

Both interpreters matched all 23 ZIP entries by archive digest and CRC,
the six candidate checksums, the 2,703-object pack, the compiler's
Git TAR, the notice inventory and both portable programs against the
recorded Flatpak hashes. The 580 input paths cover 489 distinct
requirements from the original locks and input records. The Cargo
cache added 90 otherwise missing archives and repeated 91 identical
files. The original host list is present. No program execution, new
Flatpak import, historical host reconstruction or independent rebuild
was performed for this superseded version.

The 12 crates under `sharedCrateCopies` match the corresponding hashes
at `e2845a6c`. Review both copies of each [Microsoft import crate](windows-imports-e2845a6c.md)
and both [base64 archives](base64-projection-e2845a6c.md). A separate
read found the two [libloading DLLs](libloading-e2845a6c.md), the four
[Wasm files](wit-bindgen-e2845a6c.md) and 341 empty library or program
placeholders in vcpkg. Historical rights and notice delivery remain
open. A later removal cannot change that original ZIP.

### Repeat the extended comparison

After the [private inventory replay](#private-evidence-archive), keep
`review` and use the full local `rewrite/rust` history. The [reader](../../tools/rust-qa/prototype/offline/candidate_coverage.py)
requires Python 3.11+ and Git with `--no-lazy-fetch`. It checks the
original report digest, reads the historical workflow files and writes
a new private report. It refuses to overwrite an existing report.
No network or artifact download is required.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
python3 -IB "$qa/test_candidate_coverage.py"
python3 -IB "$qa/candidate_coverage.py" "$review/candidate-access.json" "$review/coverage.json"
echo "08b28872240f3338a3aed2498741983aeeb6ee44461342be85637eeca410462c  $review/coverage.json" | sha256sum --strict -c -
```

Both Python 3.12 and 3.13 passed all eight new tests and produced the
same report for 191 runs, 190 workflow revision and path pairs and
1,843 listings. Linux runs 34 and 35 shared a commit. Their failed and
successful attempts have distinct run IDs. Use `listings` for counts,
`details` for individual IDs and offsets and `spans` for each target's
first and last program comparisons. Keep the original inventories intact.

### Private operator worksheet

The same command with `--worksheet` writes one TSV row per original
listing, ordered by scheduled expiry. Continue with the same `review`
and `qa` as above. Preserve the original and work on a private copy.

```bash
set -euo pipefail
umask 077
python3 -IB "$qa/candidate_coverage.py" "$review/candidate-access.json" "$review/worksheet.tsv" --worksheet
echo "1166e4f814958b5cd227d555f799d5d23e29cd28136945b88dcca835149afeb7  $review/worksheet.tsv" | sha256sum --strict -c -
```

Python 3.12 and 3.13 produced identical worksheets and passed all ten
controls. Import the columns as text. For the 913 same-target and
352 cross-target time comparisons, preserve the reference ID even
when the offsets are zero. The 29 rows marked `no-separate-kit` cover
the 28 Windows entries and Linux run 1. Keep the original classification
and reference the bundled inputs in the working copy for that Linux row.
The 86 mixed Windows ZIPs, 191 other input listings and 272 JSON
reports have separate classifications.

The last seven columns are intentionally empty. Enter private evidence
references for visibility, actual delivery, applicable terms, notice
delivery, exact source availability, independent reconstruction and
any corrective action. Record uncertainty and the dates covered in
the referenced records. For nested files distinguish each program
inside the archive. Keep historical [VM inputs](vm-access-e2845a6c.md)
and [other workflows](assessment-access-e2845a6c.md) separate.
Review access even if a listing expires. For the [five x64
comparisons](recipient-record-e2845a6c.md) include a reference to the
confirmed result and trial notes in `recipient_trial_record`. Keep working copies outside
the repository and CI.

## Repeat the inventory

Use Bash, Python 3.11+, GitHub CLI with read access and a new private
directory. Run from the observer repository. Keep the two indexes and
all per-run TSV files together. This only reads metadata. Check pagination
and counts before comparing. Later deletion or expiry can change a result.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
repository=VoltKraft/immich-folder-watch
for os in windows linux; do
  limit=93
  if [[ $os == linux ]]; then limit=98; fi
  gh api --paginate "repos/$repository/actions/workflows/rust-candidate-$os.yaml/runs?branch=rewrite%2Frust&per_page=100" \
    --jq '.workflow_runs[]|[.run_number,.id,.run_attempt,.head_sha,.conclusion]|@tsv' |
    awk -v limit="$limit" '$1 <= limit' > "$area/$os.tsv"
  test "$(wc -l < "$area/$os.tsv")" -eq "$limit"
  while read -r number run rest; do
    gh api --paginate "repos/$repository/actions/runs/$run/artifacts?per_page=100" \
      --jq '.artifacts[]|[.id,.name,.size_in_bytes,.digest,.created_at,.expires_at,.expired,.workflow_run.head_sha]|@tsv' \
      > "$area/$run.tsv"
  done < "$area/$os.tsv"
done
python3 -IB tools/rust-qa/prototype/offline/recipient_access.py "$area" "$area/report.json"
```

The original snapshot fit in one page per request. Both Python 3.12 and
3.13 produced `421a22c0b2f191851dc931967d01101b86851ba5c223b00ff1e1a5f5368eceb2`
for the private report, with 191 runs and 1,843 artifacts. If a new
snapshot differs, compare IDs and timestamps against the retained one.
The reader checks run coverage and identities. Use positive ASCII
decimal run and artifact IDs without leading zeros. Known program
and source pairs must belong to their own platform workflow. The
eight controls in `test_recipient_access.py` cover these checks and
partial runs. The API cannot prove
that a missing or deleted download never existed.

### Private evidence archive

The local `IFW-e2845a6c-operator-review.zip` contains the two indexes,
191 per-run TSV files, the inventory and selected build and comparison
records. It contains no executable, Git pack, SDK, license agreement or
recipient details. Keep it with the restricted QA records. Use a new
private directory and set `evidence` to the absolute archive path.

```bash
set -euo pipefail
umask 077
echo "258f0c52a86fb83d46990f5bbaff9c1e77dcea668aeda67ffab949c97e5055d2  $evidence" | sha256sum --strict -c -
review=$(mktemp -d)
unzip -q "$evidence" -d "$review"
(cd "$review" && sha256sum --strict -c SHA256SUMS)
python3 -IB tools/rust-qa/prototype/offline/recipient_access.py "$review/history" "$review/replay.json"
cmp "$review/candidate-access.json" "$review/replay.json"
```

All 205 listed files passed readback. The inventory reproduced exactly.
Use the archive as a historical snapshot. Verify current availability
separately and record any subsequent changes.

### Private follow-up records

The separate `IFW-e2845a6c-operator-evidence.zip` preserves the blank
worksheet, coverage and donor reports, [single-commit tree checks](candidate-donors-e2845a6c.md#recover-the-exact-tracked-sources-separately),
74 rechecked metadata entries, the [WiX text selection receipt](wix-util-sources-e2845a6c.md)
and [Windows rebuild outputs](windows-modifications-e2845a6c.md).
It contains no tools, product binaries, sources or agreements. Keep it
private and retain the original inventory separately. Set `records` to
the absolute path of this supplement.

```bash
set -euo pipefail
umask 077
echo "1d8294fdae16a383afb1f7abce35ee54e1731064ea337920543b0cd7894415cc  $records" | sha256sum --strict -c -
fresh=$(mktemp -d)
unzip -q "$records" -d "$fresh"
(cd "$fresh" && sha256sum --strict -c SHA256SUMS)
```

Both local archive writes matched. All nine entries in the checksum
list passed readback. This is a private review record. It supplies
neither source access nor proof of independent reproduction.

## Limits on new uploads

For Windows and Linux candidate builds, the earlier Linux candidate
replay and seven Windows VM input workflows, each job now requires
`rewrite/rust` and explicit private repository visibility. Their cross-job
or VM transfers would expose program files to repository readers.
On a public repository those jobs skip. A skip supplies no new package
evidence. The normal feasibility and desktop assessments can still run,
with their 20 upload steps requiring private visibility. The public
notice check hashes its local compiler receipt. The independent Linux
archive replay has no upload step.

Check [older unfinished runs](delayed-assessments.md) even without a
rerun. A queued job can still upload under its original conditions.
The new restriction cannot revoke
earlier downloads or change the workflow definition on an old rerun.
Check access before any separate workflow, rerun or local transfer.
Avoid provisioning a new repository, changing visibility or distributing
test files as part of this check. Private visibility alone cannot establish
the necessary agreements, user eligibility or copying rights.

At `141a3aad` all ten guarded transfer workflows skipped, including
[Windows run 94](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50673408945)
and [Linux run 99](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50673409035).
These runs fall outside the inventory above. Neither used the WiX tools
or transferred build inputs. The earlier product remains `e2845a6c`.

### Retention for new candidate runs

The [Windows](../../.github/workflows/rust-candidate-windows.yaml)
and [Linux](../../.github/workflows/rust-candidate-linux.yaml) workflows
request 13 days for programs including the mixed x64 source kit and
14 days for the early Windows project, Linux inputs and Linux JSON
reports. Existing downloads keep their original settings.

The [preflight](../../tools/rust-qa/candidate_window.py) checks the
runner's `GITHUB_RUN_ATTEMPT` and `GITHUB_RETENTION_DAYS` before
building or consuming candidates. Require attempt 1 and at least 14
days. A retry needs a new run ID. Both Windows architectures share
`WINDOW_START`, a UTC epoch timestamp from a single prerequisite job.
Every dependent job checks for an age of less than 20 hours and
refuses a negative age. The Windows job timeouts are at most one hour.
Each Linux architecture uploads inputs before programs in one job
limited to 90 minutes. Dependent jobs require successful prerequisites.
This prevents linking an ARM64 MSI after a failed x64 source job.

The Windows prerequisite checks the [project download](../../tools/rust-qa/prototype/offline/candidate-project.md)
and reconstructs all 486 dependency inputs before uploading six
files. Neither native job may start until that upload succeeds.
The mixed x64 kit still follows support and Notebook and may be
absent after a failure. The [receipt check](../../tools/rust-qa/prototype/offline/candidate_receipt.py)
requires the exact 13 Windows and ten Linux names on a complete new
run. All twelve later Windows listings must start at or after project
creation and expire strictly before it. Preserve raw timestamps even
after failure. Historical 20 and 22 ZIP receipts retain their original
checks. The [expanded receipt](candidate-project-receipts.md#verify-a-new-private-candidate)
binds the expected layout to Git, verifies Linux program windows by
target and restores the embedded packs. The historical comparison
covers seven transfers. Never use these temporary
listings as a standing source offer. Before enabling access, verify
[operator and source obligations](source-duties-e2845a6c.md#who-could-obtain-a-copy)
including an independently available source location where needed.
Check ARM64-specific inputs separately from this shared project tree.

Run the following offline from a clean checkout with Python 3.12 or
3.13 and PowerShell 7 on PATH. The workflow tests exercise late and
missing clocks, retries, reduced retention, the job graph, upload
order within jobs, requested days and private visibility.

```bash
python3 -IB -m unittest discover -s tools/tests -p test_workflow_security.py
```

For an authorized private run, use GitHub CLI with read access, jq and
Bash. Set `run` to the numeric ID of each new candidate workflow.
Keep results outside the checkout. Verify the branch, SHA, first
attempt and repository visibility against the original access logs.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
repository=VoltKraft/immich-folder-watch
gh api "repos/$repository/actions/runs/$run" \
  --jq '[.path,.head_branch,.head_sha,.run_attempt,.conclusion]|@tsv' > "$area/run.tsv"
gh api "repos/$repository/actions/runs/$run/artifacts?per_page=100" > "$area/$run.json"
jq -e '.total_count == (.artifacts | length)' "$area/$run.json"
jq -r '.artifacts[]|[.id,.name,.size_in_bytes,.digest,.created_at,.expires_at,.expired,.workflow_run.head_sha]|@tsv' \
  "$area/$run.json" > "$area/$run.tsv"
```

On a complete new run expect thirteen Windows and ten Linux listings across
both architectures. Check each `expires_at` against the correct input
listing. Expect the program expiry to be earlier. Investigate missing,
early or late downloads independently and include nested programs.
Verify the actual source location, access period, equivalent permissions,
notices and relink inputs with an ordinary recipient. Check unsuccessful
runs too. A requested period, remaining listing or clean preflight
cannot establish actual availability or authority. Keep both original
JSON responses for the receipt check. For larger inventories retrieve
every page separately before proceeding.

### Check the historical clocks and companion sources

The [December 21 readback](candidate-project-receipts.md#check-the-contents-independently)
compared all 150 original ZIPs with 14 refreshed listings. Check the
34 Linux cases with the [combined timing report](candidate-project-receipts.md#which-copies-need-attention).

On December 21, 2026 at 19:12 UTC GitHub still listed all twelve Windows
and ten Linux artifacts of `e2845a6c` with `expired=false`. Run IDs,
branch, repository, revision, artifact IDs, names, lengths, digests and
both time fields agreed with the original inventory and project.
These are listing observations. No ordinary recipient download was tested.

Subtracting one day from each separate program expiry in the original
[worksheet](#private-operator-worksheet) gives the following simulation.
It keeps all start times, outcomes and input expiries fixed.

| Timing reference | Comparisons | Earlier start | Later expiry originally | Smallest simulated margin in seconds |
| --- | ---: | ---: | ---: | ---: |
| Linux inputs for the target | 475 | 0 | 475 | 86,384 |
| Windows x64 inputs for x64 | 438 | 178 | 260 | 85,478 |
| Windows x64 inputs for ARM64 | 352 | 172 | 185 | 85,488 |

All 920 positive expiry differences would disappear under this timing
assumption. The 350 earlier starts and 29 missing references remain
separate. For the [five ARM64 installer listings without a Windows
kit](operator-inventory.md#match-windows-installer-listings-to-sources-and-media)
even the later expiry of the two Linux input listings at each revision
preceded the Windows expiries. Run 82's linked installer exceeded it by
840 seconds, run 83's linked and final by 957 and 988, and run 85's
by 769 and 802. Linux metadata cannot establish Windows source delivery.

The seven private transfers for Windows runs 81, 84, 87, 88, 89, 91
and 93 include fourteen distinct final archives and six repeated x64
copies. The three editable files in each eight-file companion matched
Git, SPDX and the compiler records. The other two `project/` members
are JSON receipts. Each `process_guard.py` imports `windows_codegen`
and `formats`. Run 93 also needs `named_imports`. All fourteen isolated
imports failed without these helpers. All succeeded after adding the
modules from the same run's Windows `project.pack` in their original
directories. The restored pack also reproduced `Messages.mc`,
`process_guard.py` and `process_guard.rs` for both targets.

The guard receipts list `kernel32.dll` and `msi.dll`. Twelve identify
ordinal 145 and two name `MsiSetPropertyW`. This check reads receipts.
It does not inspect the PE imports again, compile the DLL or test
installation. Preserve the [Microsoft tool rights](microsoft-operator-e2845a6c.md)
and [WiX records](wix-operator-e2845a6c.md) separately. Neither a
successful import nor the ability to reconstruct files today proves
a historical grant or an independent recipient build.

#### Repeat with private records

Use a complete local Git checkout, Debian 13 x64 with merged `/usr`,
Bash, Git, Info-ZIP, GNU coreutils, Python 3.13 and Bubblewrap with
user and network namespaces. Run in the checkout root. Set `records`
to the absolute directory holding the seven verified private transfers,
the [two operator archives](#private-evidence-archive) and
`IFW-010a0564-source-controls.zip`. Use private temporary storage
outside the checkout. The last trial mounts the seven ZIPs, readers
and system tools read-only. It has no project checkout or network.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
echo "c173c83343c2265c6964774526d74ad4e3e2a5b1d080ce4f9977863984111d57  $records/IFW-010a0564-source-controls.zip" | sha256sum --strict -c -
unzip -q "$records/IFW-010a0564-source-controls.zip" -d "$area"
(cd "$area" && sha256sum --strict -c SHA256SUMS)
unzip -p "$records/IFW-e2845a6c-operator-evidence.zip" worksheet.tsv > "$area/candidate.tsv"
python3.13 -IB "$area/compare.py" "$records/IFW-e2845a6c-operator-review.zip" "$area/candidate.tsv" "$area" > "$area/actual.txt"
cmp "$area/actual.txt" "$area/offsets.txt"
GIT_NO_LAZY_FETCH=1 python3.13 -IB "$area/companion.py" "$records" "$area/candidate.tsv" > "$area/checked.json"
cmp "$area/companion.json" "$area/checked.json"
media=()
for rev in 07e3a7ef 0caf8165 af03720d c77a5a00 35097ab0 6860e960 e2845a6c; do
  name=IFW-$rev-private-qa.zip
  media+=(--ro-bind "$records/$name" "/inputs/$name")
done
bwrap --unshare-all --die-with-parent --new-session --ro-bind /usr /usr \
  --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --proc /proc --dev /dev --tmpfs /tmp --ro-bind "$area" /proof "${media[@]}" \
  --chdir /tmp -- /usr/bin/python3.13 -IB /proof/restore.py /inputs /proof/candidate.tsv > "$area/trial.json"
cmp "$area/restore.json" "$area/trial.json"
```

Expect nine manifest entries and silent comparisons. The historical
reader checks the seven transfer digests, six outer manifests and the
first ZIP's CRCs, plus the fourteen final manifests. The import trial
reads the pinned inner ZIPs and restores each Git pack separately.
Python 3.12 and 3.13 produced identical comparison, companion and
import results. This private supplement contains readers and metadata
only. Keep the original media and access evidence separately.

### Additional program and test archives

At `55732aac` the line-ending rule for the Linux script also selected
two unguarded push workflows. We stopped the [Windows ARM64 build](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50695414278)
and the [compatibility tests](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50695414274).
Both returned `cancelled` with zero artifacts listed. Compatibility
would retain three compiled .NET assemblies even after failed tests.
Cancellation supplies no test result.

Twenty more upload steps across fifteen workflows now require explicit
private visibility. These include the two above, installed references,
native Linux and Windows profiles, desktop and notification observations,
realtime, performance, Windows installer tests and the ARM64 writer.
The tests and compiler checks can still run. The two notice readers
hash their local compiler ZIP on public runs. On private runs they require
a valid SHA-256 from the upload step.

The [workflow tests](../../tools/tests/test_workflow_security.py) check
all Rust workflow artifact uploads against job gates, step gates or the
six existing report-only paths. Those report workflows cover the scan
results, both WiX probes, Windows input indexes and Linux link and
import checks. Review their contents before changing their scope.
The test covers explicit `actions/upload-artifact` steps in Rust
workflow files. Other workflows, logs, service-generated metadata,
older revisions and manual transfers require separate assessment.
