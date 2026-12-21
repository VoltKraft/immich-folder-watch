# Windows VM archive access through the public upload guards

**Review the VM downloads separately.** The earliest listed expiry was
**2026-12-21 00:18:41 UTC** for the [worker at `8c1996c2`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47720870333).
GitHub listed 424 expiries that day. This predates the earliest expiry in
the [two candidate workflows](candidate-access-e2845a6c.md).
The [operator priorities](candidate-access-e2845a6c.md#priority-for-the-operator)
apply here too. Preserve private records, check prior access, establish
what each transfer contained and verify the corresponding terms and
source arrangements. Check recipient records independently.

## First observed expiry

Read-only GitHub queries on 2026-12-21 UTC for run `47720870333`
returned four entries at 00:17:41, two at 00:18:52, one at 00:22:56
and zero at 00:23:34. The order matched the recorded expiry times.

| Archive | ID | Scheduled UTC | SHA-256 prefix |
| --- | ---: | --- | --- |
| Prototype worker | 16017317502 | 00:18:41 | `213455b9` |
| MSI session endpoint | 16017192714 | 00:18:48 | `ba7be6ab` |
| Workspace | 16018156279 | 00:21:00 | `ae84d557` |
| Realtime | 16018102168 | 00:23:33 | `3cd33e2e` |

After [checking the saved inventory](#reproduce-the-private-comparison),
read the original full digests and compare a new listing with an
authenticated GitHub CLI. Preserve both observations privately.

```bash
cat "$review/input/47720870333.tsv"
gh api repos/VoltKraft/immich-folder-watch/actions/runs/47720870333/artifacts \
  --jq '.total_count, (.artifacts[] | [.id,.digest,.expires_at,.expired] | @tsv)'
```

An empty current listing leaves previous downloads, rights and source
delivery unresolved. Never overwrite the original inventory with it.

## Scope of the snapshot

The GitHub API reported a public repository on 2026-12-20 UTC. This
read-only check collected metadata for every listed run on `rewrite/rust`
through the first guarded push `141a3aad` for each of the seven VM
workflows. All seven guards skipped and listed zero artifacts.
The snapshot comprises 1,759 runs across 466 commits. Of these runs, 714
across 193 commits listed 2,258 distinct IDs and SHA-256 digests, all
with `expired=false`. They are additional to the 1,843 candidate entries.
Twenty-five failed runs account for 36 of the VM entries.

| Workflow after `rust-windows-` | Runs | Runs with listings | Listed archives | From failed runs |
| --- | ---: | ---: | ---: | ---: |
| `x64-build` | 399 | 182 | 1,054 | 15 |
| `x64-gui-build` | 390 | 176 | 702 | 2 |
| `x64-combined-build` | 423 | 165 | 311 | 19 |
| `x64-storage-build` | 304 | 133 | 133 | 0 |
| `x64-tray-build` | 190 | 42 | 42 | 0 |
| `x64-yaml-build` | 46 | 10 | 10 | 0 |
| `device-recovery` | 7 | 6 | 6 | 0 |

An empty listing can reflect expiry, deletion or a job with no upload.
Visibility at upload time, historical availability, actual downloads,
contracts and content of prior builds cannot be determined from these
fields. This check retrieved no binary archives. Other workflows and
later reruns are outside this snapshot.

## Cross-check with the Windows candidates

Of the VM archives, 1,144 had no Windows candidate run at the same
revision in the earlier snapshot. Another 37 had a corresponding run
without a separate x64 source archive. The other 1,077 all had at least
one difference in the nominal access window. Of these, 965 appeared
before the kit and 117 had later expiry times. Five had both differences.
Even a simultaneous product kit cannot demonstrate complete VM sources.
Check the [source duties](source-duties-e2845a6c.md) of each download
with any separate offers and the actual code it contains.

The GUI workflow and Windows candidate workflow listed 82 pairs of
Job Notebook archives with the same filename and revision. Every pair
had different archive digests. Retain the run ID and digest for both.
ZIP metadata can change without changes to the underlying program.

At `e2845a6c` the [six VM archives](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456696)
all appeared before the separate Windows product source listing. The
lead ranged from 321 to 628 seconds. All six had earlier expiry
times than the kit. The [Microsoft file review](microsoft-operator-e2845a6c.md#windows-test-files)
identified 50 executable files with VC imports in those archives and
one more in the separately available Windows candidate Job Notebook.
That count cannot be extrapolated to another build. Review the matching
compiler, static inputs, VC runtime handling, notices and source for each
test tool separately from the product MSIs.

## Reproduce the private comparison

Use Python 3.11+ from the observer checkout with Bash, Info-ZIP, GNU
Coreutils and a private directory. Set `evidence` to the absolute path
of `IFW-e2845a6c-vm-access.zip`. It contains only the metadata, the
prior candidate report, the VM comparison and checksums. The
[offline reader](../../tools/rust-qa/prototype/offline/vm_access.py)
checks the candidate report hash, run sequences and identities,
repository, branch, revision, timestamps, page counts, unique artifact
IDs and all seven guard outcomes. Keep the ZIP and both reports outside Git.

```bash
set -euo pipefail
umask 077
echo "3394b3d923860ca4d189ce5cb9c6e042c1569dde748dc362fdda29b59605a9f8  $evidence" | sha256sum --strict -c -
review=$(mktemp -d)
unzip -q "$evidence" -d "$review"
(cd "$review" && sha256sum --strict -c SHA256SUMS)
qa=tools/rust-qa/prototype/offline
python3 -IB "$qa/test_vm_access.py"
python3 -IB "$qa/vm_access.py" "$review/input" "$review/replay.json"
cmp "$review/vm-access.json" "$review/replay.json"
```

Both Python 3.12 and 3.13 passed all eight regression cases and produced
`06ea674f1873ca5f4bd002e180d22163124cecfbb6417bfa97acfbf2c3527ea8`
for the VM report. All 1,769 records in the checksum list matched.
The VM report reproduced from the ZIP contents. One GitHub request
returned HTTP 502 and succeeded on retry. The reader counted all
1,759 pages. Each run uses a new output file. A missing page,
a changed run identity or a different candidate snapshot fails the check.

### Refresh the GitHub metadata

Use the GitHub CLI with read access. Retain the original candidate
snapshot to compare changes in VM listings against the same baseline.
This requests one page of up to 100 artifacts for each run. Each fitted
in one page in the original snapshot. A truncated page will fail the
reader's count check. Save each run in a separate TSV with the API
total as the first line. Retry any failed reads before evaluating the
snapshot. A later comparison can differ as earlier artifacts expire.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
cp "$review/input/candidate-access.json" "$area/"
repo=VoltKraft/immich-folder-watch
gh api "repos/$repo" --jq '[.id,.full_name,.visibility,.private]|@tsv' > "$area/repository.tsv"
for pair in x64-build:399 x64-gui-build:390 x64-tray-build:190 x64-combined-build:423 \
            x64-storage-build:304 x64-yaml-build:46 device-recovery:7; do
  key=${pair%:*}
  limit=${pair##*:}
  gh api --paginate "repos/$repo/actions/workflows/rust-windows-$key.yaml/runs?branch=rewrite%2Frust&per_page=100" \
    --jq '.workflow_runs[]|[.run_number,.id,.run_attempt,.head_sha,.conclusion,.head_branch,.path,.created_at]|@tsv' |
    awk -v limit="$limit" '$1 <= limit' > "$area/$key.tsv"
  test "$(wc -l < "$area/$key.tsv")" -eq "$limit"
  while read -r number run rest; do
    [[ "$run" =~ ^[0-9]+$ ]]
    gh api "repos/$repo/actions/runs/$run/artifacts?per_page=100" \
      --jq '.total_count, (.artifacts[]|[.id,.name,.size_in_bytes,.digest,.created_at,.expires_at,.expired,.workflow_run.head_sha,.workflow_run.id,.workflow_run.head_branch,.workflow_run.repository_id]|@tsv)' \
      > "$area/$run.tsv"
  done < "$area/$key.tsv"
done
python3 -IB tools/rust-qa/prototype/offline/vm_access.py "$area" "$area/comparison.json"
```
