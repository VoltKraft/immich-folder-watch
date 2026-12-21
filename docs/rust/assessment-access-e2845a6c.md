# Assessment archive access on rewrite/rust

**The earliest listed expiries have already affected the inventory.**
GitHub reported the repository as public on December 20, 2026.
The [desktop assessment at `d97ff1e1`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47703107258)
listed 17 artifacts. A second query at 23:41:20 UTC still listed three
Linux ARM64 entries due to expire at 23:41:36, 23:41:39 and 23:41:42 UTC.
At 23:41:50 UTC the same endpoint listed 14 entries and none of those
three. At 23:42:26 UTC the 14 IDs matched the other original entries.
We collected only metadata. This cannot establish who downloaded a file,
whether it remained reachable elsewhere or when earlier access began.

Follow the [operator priorities](candidate-access-e2845a6c.md#priority-for-the-operator)
for each transfer. Include separate compiler and reference builds, tests,
source listings and uploads from failed jobs. Check actual file contents,
[Microsoft terms](microsoft-operator-e2845a6c.md), other third-party rights,
notices and [source availability](source-duties-e2845a6c.md) per delivery.
The upload restrictions in `141a3aad` and `0164d1b9` apply prospectively
to their covered workflows. They do not address past access.

The [December 21 comparison](delayed-assessments.md) adds 156 listings
from 14 previously unfinished runs. Preserve both observations. The
earlier snapshot below is still the baseline for verifying the changes.
The [combined worksheet](operator-inventory.md) also includes later
individual listings and the 14 Linux uploads identified from logs.

## What the repository listing returned

The December 20 snapshot used 224 pages, taken before the first expiry
above. The API reported 22,357 artifacts across the repository. The
pages returned 22,338 rows before filtering. The difference of **19**
remains unexplained. A later request still returned a short final page
and an empty next page. Pagination is not an atomic snapshot. We retained
only the 21,984 rows for `rewrite/rust`. All had distinct artifact IDs
and reported `expired=false`. They covered 3,579 runs and 1,032 commits.
Scheduled expiries included 16 on December 20 and 2,109 on December 21 UTC.
Treat this as a lower bound on past listings, never a count of recipients.

| Group | Listed IDs | Earliest listed expiry in UTC |
| --- | ---: | --- |
| [Candidate pair](candidate-access-e2845a6c.md) | 1,843 | Dec 26 14:41:52 |
| [Windows VM inputs](vm-access-e2845a6c.md) | 2,258 | Dec 21 00:18:41 |
| Fifteen further assessments | 592 | Dec 21 00:26:30 |
| Desktop assessment | 9,734 | Dec 20 23:41:36 |
| Native feasibility | 3,732 | Dec 20 23:59:28 |
| Outside these indexes | 3,825 | Dec 20 23:45:40 |

The first two groups matched all earlier IDs, run IDs, revisions, names,
sizes, creation timestamps and API digests. The three following groups use workflow run IDs
and complete revisions. The last group includes other workflows and
requires separate review. No rights decision follows from an archive
name, a job outcome or a matching revision alone.

## Fifteen additional workflows

The [new restrictions](https://github.com/VoltKraft/immich-folder-watch/commit/0164d1b92af1c94bf1c8760048496472abb16e17)
cover the following historical paths. The review includes 1,143 runs
through `55732aac`. Of these, 343 runs at 177 revisions had listings.
The first nominal expiry was for the [Windows ARM64 build at `8c1996c2`](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47720869950).
GitHub listed 135 expiries for this group on December 21.

| Workflow after `rust-` | Runs | Listed | From failed runs |
| --- | ---: | ---: | ---: |
| `compatibility` | 96 | 57 | 0 |
| `legacy-install` | 46 | 60 | 0 |
| `linux-arm64-combined` | 1 | 0 | 0 |
| `linux-notification` | 11 | 3 | 0 |
| `linux-ordinary-combined` | 159 | 98 | 10 |
| `linux-plasma` | 150 | 87 | 33 |
| `linux-worker-budget` | 1 | 0 | 0 |
| `realtime` | 60 | 48 | 6 |
| `ubuntu-arm64-editor` via `ci.yaml` | 1 | 0 | 0 |
| `windows-arm64-display` | 74 | 10 | 10 |
| `windows-arm64-notification` | 16 | 0 | 0 |
| `windows-arm64-ordinary-combined` | 369 | 169 | 25 |
| `windows-arm64-writer` | 6 | 0 | 0 |
| `windows-installed-upload` | 71 | 6 | 6 |
| `windows-msi-interop` | 82 | 54 | 54 |
| **Total** | **1,143** | **592** | **144** |

The Ubuntu editor is a reusable workflow. Its standalone endpoint
returned HTTP 404. The [calling workflow](../../.github/workflows/ci.yaml)
had one manual dispatch in the branch listing. [Run 427](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46127122015)
confirmed the editor job. One duplicate Plasma index row during
pagination matched exactly and was counted once. Empty listings may
reflect expiry, deletion or a job without uploads. The counts include
neither new guarded builds nor conclusions about their outcomes.

## Replay the private snapshot

Set `evidence` to the absolute path of `IFW-e2845a6c-assessment-access.zip`.
Use Bash, Python 3.11+, Info-ZIP, GNU Coreutils and a private directory
with 30 MiB free. The ZIP contains metadata, the two previous inventories,
the new report, selected API observations and checksums. Keep it outside Git.

```bash
set -euo pipefail
umask 077
echo "496578ac315d82b1e3af079e4a81b641829cb95f60488a94267dd84929ffc914  $evidence" | sha256sum --strict -c -
review=$(mktemp -d)
unzip -q "$evidence" -d "$review"
(cd "$review" && sha256sum --strict -c SHA256SUMS)
qa=tools/rust-qa/prototype/offline
python3 -IB "$qa/test_assessment_access.py"
python3 -IB "$qa/assessment_access.py" "$review/index" "$review/replay.json"
cmp "$review/assessment-access.json" "$review/replay.json"
```

All 251 recorded checksums matched. Python 3.12 and 3.13 passed six
tests and produced `b2dae1ef6f100980407b6238ff9bfd7a302dd3ab5bd674f8264d96dea9236810`.
The [offline reader](../../tools/rust-qa/prototype/offline/assessment_access.py)
prints the report digest, branch count, additional assessment count,
repository count difference and earliest unexpired timestamp in the
listing. It refuses overlapping IDs, inconsistent run identities,
changed prior reports or missing pages. It reports a short final page.
Run conclusions reflect the index retrieval time. A blank conclusion
means the outcome was still pending then.

### Compare a later listing

With GitHub CLI read access and the extracted snapshot, preserve the
historical run indexes and refresh only the repository pages. Each
numbered TSV starts with the reported total and returned page size
before the branch filter. A changing total or duplicate ID requires a
fresh read. Check the API budget first. The original listing used 224
requests plus separate workflow queries. Reuse the prior indexes to
limit requests. New run IDs will appear outside their scope. Compare
`earlierMissing`, the ID lists and expiry times in private records.

```bash
set -euo pipefail
umask 077
repo=VoltKraft/immich-folder-watch
area=$(mktemp -d)
cp "$review/index/"*.yaml.tsv "$review/index/"*.json "$area/"
gh api "repos/$repo" --jq '[.id,.full_name,.visibility,.private]|@tsv' > "$area/repository.tsv"
limit=$(gh api "repos/$repo/actions/artifacts?per_page=1" --jq '.total_count')
pages=$(((limit + 99) / 100))
test "$(gh api rate_limit --jq '.resources.core.remaining')" -gt "$pages"
for ((page=1; page<=pages; page++)); do
  gh api "repos/$repo/actions/artifacts?per_page=100&page=$page" \
    --jq '([.total_count,(.artifacts|length)]|@tsv), (.artifacts[]|select(.workflow_run.head_branch=="rewrite/rust")|[.id,.name,.size_in_bytes,.digest,.created_at,.expires_at,.expired,.workflow_run.head_sha,.workflow_run.id,.workflow_run.head_branch,.workflow_run.repository_id,.workflow_run.head_repository_id]|@tsv)' \
    > "$area/$page.tsv"
done
python3 -IB tools/rust-qa/prototype/offline/assessment_access.py "$area" "$area/later.json" --baseline "$review/index"
```

The historical indexes used the [same workflow fields as the VM inventory](vm-access-e2845a6c.md#refresh-the-github-metadata)
with each exact workflow filename, branch filter and the totals in the
table. Native feasibility ended at run 871 and desktop assessment at
870. For `ci.yaml` filter by `event=workflow_dispatch` and select 427.
Keep the historical public visibility check separate if access changes.

The baseline check compares each retained ID's name, size, digest,
creation time, run and revision across the two listings. It accepts
new or missing IDs and changes in expiry. A single run must still have
one revision, even outside the workflow indexes. Without a baseline,
the original 4,101 candidate and VM IDs remain checked against their
earlier inventories. Keep the TSVs because the summary omits some
immutable fields. Python 3.12 and 3.13 passed eleven synthetic tests
and reproduced the original JSON for all 21,984 entries with and
without the baseline. This control used two retained copies of the
same snapshot. It did not refresh all pages or resolve the shortfall.

### Triage the other 3,825 listings

Group the remaining rows of the **original** snapshot by name for
follow-up. This comparison uses each ID once. It establishes neither
file contents nor how a workflow handled a particular upload.

```bash
python3 -IB - "$review" <<'PYTHON'
from collections import Counter
import csv, json, pathlib, sys
root = pathlib.Path(sys.argv[1])
entries = json.loads((root / 'assessment-access.json').read_bytes())['entries']
remaining = {key for key, row in entries.items() if row['group'] == 'other'}
prefixes = ('flatpak-validation-', 'flatpak-candidate-', 'rust-codeql-', 'windows-x64-link-',
            'linux-x64-archive-comparison-', 'linux-x64-linked-objects-', 'pages-validation-',
            'rust-linux-replay-', 'rust-wix-', 'rust-linux-import-receipt-')
counts = Counter()
for page in (root / 'index').glob('[0-9]*.tsv'):
    with page.open(encoding='utf-8') as stream:
        for uid, name, *_ in list(csv.reader(stream, delimiter='\t', quoting=csv.QUOTE_NONE))[1:]:
            if uid in remaining:
                prefix, = [value for value in prefixes if name.startswith(value)]
                counts[prefix] += 1
                remaining.remove(uid)
assert not remaining and sum(counts.values()) == 3825
print(counts.most_common())
PYTHON
```

The two [shipping Flatpak validation](../../.github/workflows/flatpak-validation.yaml)
prefixes account for 1,903 validation listings and 1,032 candidates.
Review separately from the Rust Flatpak. The remaining counts in the
order above are 570, 107, 62, 55, 44, 31, 19 and 2. The [31 Linux replay reports](#linux-replay-packages-missing-from-the-later-inventory)
led to a separate comparison with earlier package transfers.
The current Rust upload gates leave the shipping .NET CI workflow
unchanged.

### The 19 WiX reports

All 19 ZIPs matched the original API digests. The Cloud comparison
used 15 retained archives and four further GitHub downloads. The ZIPs
held **29 JSON files only**. There were four native helper reports,
15 SDK reports and ten host records. All refer to builds from the
same WiX 6.0.2 TAR. The ten host records identify Visual Studio
Enterprise 18.13.12503.80 on `win25-vs2026`. Do not infer the edition
of the other nine builds from these ten records.

Eight reports record an MSI build. Six SDK manifests (one 191-file and
five 193-file layouts) list fourteen paths for five distinct merge DLL
and validation database hashes each. The other nine layouts omit these
paths. These ZIPs provide evidence about [tool use](microsoft-operator-e2845a6c.md#hosted-use-and-local-reproduction).
They conveyed no installer, SDK or source TAR as archive members.
Keep the [24 earlier full TAR copies](wix-util-downloads.md) separate.

In the offline review set `archives` to the directory of the original
19 ZIPs named by decimal artifact ID, for example `17323167941.zip`.
Use the verified `review` directory above. Obtain the IDs from the
numbered TSVs with names starting with `rust-wix-`. Do not substitute
another job's ZIP. Use regular Python with assertions enabled.

```bash
python3 -IB - "$review/index" "$archives" <<'PYTHON'
from collections import Counter
import csv, hashlib, json, sys, zipfile
from pathlib import Path
index, archives = map(Path, sys.argv[1:])
seen, roles, layouts, bound = set(), Counter(), Counter(), 0
for page in index.glob('[0-9]*.tsv'):
    with page.open(encoding='utf-8') as f:
        rows = csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE)
        next(rows)
        for uid, name, size, digest, *_ in rows:
            if not name.startswith('rust-wix-'):
                continue
            assert uid not in seen
            seen.add(uid)
            file = archives / (uid + '.zip')
            raw = file.read_bytes()
            assert len(raw) == int(size) and digest == 'sha256:' + hashlib.sha256(raw).hexdigest()
            with zipfile.ZipFile(file) as z:
                members = sorted(z.namelist())
                assert members in (['native.json'], ['sdk.json'], ['host.json', 'sdk.json'])
                roles.update(members)
                if 'host.json' in members:
                    host = json.loads(z.read('host.json'))
                    assert host['product'] == 'Microsoft.VisualStudio.Product.Enterprise'
                    assert host['image'] == 'win25-vs2026' and host['installationVersion'] == '18.13.12503.80'
                report = json.loads(z.read(members[-1]))
                assert report['sourceRevision'] == 'b3f340393117094a75ea8ced77f2357e4aa095e7'
                assert report['sourceSha256'] == '9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30'
                if 'sdk.json' in members:
                    files = report['package']['files']
                    selected = [v for k, v in files.items() if k.endswith(('mergemod.dll', '.cub'))]
                    layouts[len(files), len(selected), len(set(selected))] += 1
                bound += report['msiBuilt']
assert len(seen) == 19 and roles == {'native.json': 4, 'sdk.json': 15, 'host.json': 10}
assert layouts == {(177, 0, 0): 1, (179, 0, 0): 8, (191, 14, 5): 1, (193, 14, 5): 5}
assert bound == 8
print(len(seen), sum(roles.values()), bound)
PYTHON
```

Both interpreters returned `19 29 8` for the ZIP count, JSON file count
and number of reports recording a build of an MSI. No program ran.

### Linux replay packages missing from the later inventory

**Add 14 historical uploads to the operator review.** The original
21,984-row branch snapshot remains intact. These additional IDs bring
the documented minimum to **21,998**. Do not subtract them from the
19 unexplained repository entries. The [replay workflow](https://github.com/VoltKraft/immich-folder-watch/blob/9fc690a091947a0984de7756c597c3c0ff07b7ec/.github/workflows/rust-linux-candidate-replay.yaml#L132-L142)
requested three days of storage for program packages and fourteen days
for reports. The package uploads occurred on December 12, 2026. All
14 were already absent from the December 20 snapshot.

On December 21 the seven run endpoints still listed the same 31 report
IDs, names, sizes and digests. In the 31 ZIPs, 14 sets of checksums,
14 Flatpak build records and 17 GNOME JSON reports matched the recorded
revisions and images. None of the 45 members supplies the actual program
or its sources. We separately read the retained upload and download
records in 35 job logs, including four unsuccessful GNOME jobs.
All 14 package IDs were distinct. The uploaded sizes totaled
719,551,878 bytes. Each of 28 CI downloads matched the upload by
run, name, ID, size, announced digest and computed SHA-256. This
establishes CI transfers only. No expired package ZIP was recovered.

| Actual product revision | Package ZIPs | CI downloads | Matching x64 input listing in the separate candidate workflow |
| --- | ---: | ---: | --- |
| `cf96c667` control | 7 | 7 | [16625766743](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759256/artifacts/16625766743) |
| `5d0ff8ae` candidate | 1 | 3 | [16628152739](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49000529839/artifacts/16628152739) |
| `182d21a4` candidate | 6 | 18 | [16629250490](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49001733318/artifacts/16629250490) |

Five later workflow commits still built the same `182d21a4` candidate.
Use the build record for the product revision. The job name suffix
identifies the workflow commit. The separate source listings were
created about 1–19,335 seconds before the corresponding logged package
upload confirmations. A log timestamp is not a measured availability
boundary. Verify the package contents, current and prior access, terms,
actual expiry, source directions, effective availability and recipient
costs for each copy. No third-party receipt, equivalent access or
historical correction is established. Keep these old packages outside
the current acceptance checks.

#### Repeat from private records

Use an offline checkout containing the seven historical workflow
commits, Git 2.56.1, Bash, GNU coreutils, Info-ZIP and Python 3.12 or
3.13. Use the verified `review` from [snapshot replay](#replay-the-private-snapshot).
Set `proof` to the private `IFW-6cea6a85-operator-checks.zip`.
Verify its SHA-256 against the private handoff. The jobs file contains
selected artifact records only. For a fresh independent comparison
obtain the upload and download lines from the job IDs in that file
with authorized GitHub Actions read access while logs remain available.
Keep the original reports and observed differences separate.

```bash
set -euo pipefail
umask 077
private=$(mktemp -d)
unzip -q "$proof" -d "$private"
(cd "$private" && sha256sum --strict --quiet -c SHA256SUMS)
replay="$private/replay"
echo "91765b68c513e4ab0c2938c165750fee2044ce5fe1c14b61351cc8f3ae637c63  $replay/verify31.py" | sha256sum --strict -c -
python3 -IB "$replay/verify31.py" "$replay/zips" "$replay/reports.tsv" "$replay/jobs.json" \
  "$review/index/candidate-access.json" "$review/assessment-access.json" "$private/rechecked.tsv"
cmp "$replay/replay14.tsv" "$private/rechecked.tsv"
echo "ff51474aaf55147d7af1cac8d783abba5aad3c8c2ce692acd949cf537803d9b3  $private/rechecked.tsv" | sha256sum --strict -c -
```

Both Python versions produced the same 14-row table. A changed report,
digest or job extract requires a new assessment. This check does not
rerun an old GNOME session or validate the x64 product at `e2845a6c`.

### Matching sources for the 14 uploads

On December 21 we obtained nine original ZIPs from the separate candidate
workflow under the Cloud account. All nine sizes and digests matched the
December 20 inventory. Each archived source checksum file matched the
three source members, portable archive, Flatpak receipt and Flatpak.
All 14 retained replay reports contained the same receipt bytes and
three output hashes as their respective candidate build. The comparison
includes the failed x64 job at `5d0ff8ae`. Twelve of the fourteen
packages used a different product commit from the workflow commit.

| Product | Source ID | Portable ID | Flatpak ID | Tracked files |
| --- | ---: | ---: | ---: | ---: |
| `cf96c667` | 16625766743 | 16625693050 | 16625678188 | 2,454 |
| `5d0ff8ae` | 16628152739 | 16627723374 | 16628112922 | 2,459 |
| `182d21a4` | 16629250490 | 16629020869 | 16628627478 | 2,461 |

Each isolated Git pack contained exactly the product commit and its
trees and blobs. Each TAR held 580 files for 489 distinct inputs,
including 91 byte-identical copies across the two registry caches.
All 335 external package names, versions and archive hashes in each
notice manifest matched the sources. The eleven remaining packages
matched the historical project manifests. Each imported Flatpak matched
the portable programs, compiler record, license and notice ZIP. The
[reader](../../tools/rust-qa/prototype/flatpak/verify_inventory.py)
checked all 1,809 original notices, five fonts, ELF dependencies and
the SPDX graph. The three portable guides link to project documents.
We found no direct instructions in them for obtaining the corresponding
input ZIP. Check directions at the actual download point separately.

The 14 expired outer ZIPs remain unavailable. Preserve the contemporaneous
upload, access and delivery records. The check did not establish their
complete contents, historical source access, legal sufficiency of the
notices, an independent rebuild or a remedy. Review the [source obligations](source-duties-e2845a6c.md)
before sharing anything, including a raw source kit.

#### Repeat the package comparison

Continue with `review`, `replay` and `private` from the private replay
above. Supply the nine retained ZIPs named `<artifact-id>.zip` under
`sources` and `products` according to the table. Use the complete local
branch history, Git 2.47.3, Python 3.12 or 3.13, GNU readelf, Flatpak
1.16.6 and OSTree 2025.2 on an isolated offline Linux x64 host with
writable private temporary storage. The reader uses `/usr/bin:/bin` for
the Flatpak checks and requires a clean import without critical messages.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
python3 -IB "$qa/test_replay_sources.py"
python3 -IB "$qa/replay_sources.py" "$review/index/candidate-access.json" \
  "$private/rechecked.tsv" "$replay/zips" "$sources" "$products" "$private/matched.tsv"
echo "55c68a6619de19862f262e93a000e7ebb33b1fd9c9e5a50a3b21fd8efd3f4687  $private/matched.tsv" | sha256sum --strict -c -
```

Both interpreters passed seven controls and produced the same 14 rows.
Import as text. Keep the [original worksheet](candidate-access-e2845a6c.md#private-operator-worksheet)
unchanged. Complete the last seven columns on a private copy. The CI
download field records jobs only. The upload confirmation time and
requested retention period cannot establish actual availability dates.
