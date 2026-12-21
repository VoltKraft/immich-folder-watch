# Older workflow runs still uploading after upload restrictions

**Include 156 more listings in the operator review.** An older run
can start a job days after its creation. The repository was public
when checked. A new commit cannot change the upload conditions already
selected in a pending run. The dates and IDs below record availability
through GitHub's API. They do not establish any third-party download.

The [later comparison](operator-inventory.md#check-the-two-transport-copies)
includes the six subsequent run 735 entries and 14 Windows ARM64
entries from run 737. Use the combined worksheet for both copies of
the tenth distinct transport program.

## What changed

Two attempts to refresh the [whole repository listing](assessment-access-e2845a6c.md#compare-a-later-listing)
failed validation. The first repeated an ID during pagination. The
second changed its total. Neither was used. The [reader](../../tools/rust-qa/prototype/offline/assessment_access.py)
now also checks the individual listings for the 99 desktop assessment
and three feasibility runs with blank conclusions in the December 20
indexes. It checks all IDs against that earlier repository snapshot,
including runs with no new files. It requires one complete response
per run and rejects moved IDs, changed immutable fields and omitted runs.

From 10:10:15 to 10:10:50 UTC on December 21, 2026 the 102 run endpoints
returned 1,451 IDs. All 1,295 previously observed IDs matched. Fourteen
desktop runs accounted for all 156 additions, 124 for Windows ARM64
and 32 for Linux. Seven additions belong to the [Linux assessment of
the product revision](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456764).
Of the 156, 154 have creation times later than the December 20
23:41:50 UTC expiry check. Two fall within the earlier observation
period. The two inventories together cover at least 22,140 distinct
branch IDs. This limited review cannot resolve the earlier repository
count shortfall or establish a current total.

In the workflow listing just before these queries, 91 of those 102
runs still lacked conclusions. Three used the new private visibility
checks. The other 88 predated `141a3aad`. Of these, 86 desktop runs
were pending, one was running and [feasibility run 507](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47900434755)
was queued. Check the original workflow and actual remaining jobs
before acting. For example, [desktop run 735](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49772068416)
was created on December 16. The [Windows job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49772068416/job/153333091677)
started on December 21 at 09:20:13 UTC. Its [last upload step](https://github.com/VoltKraft/immich-folder-watch/blob/89770be31685d810e66b12843d9d9a5d41d1a5ae/.github/workflows/rust-desktop-assessment.yaml#L910-L921)
uses `always()`. A cancellation request alone cannot establish the
absence of further uploads. Preserve completed records and review
actual access separately. No rerun is needed for this check.

## Windows transport programs

The [historical build](https://github.com/VoltKraft/immich-folder-watch/blob/89770be31685d810e66b12843d9d9a5d41d1a5ae/tools/rust-qa/realtime/run.py#L167-L172)
copied the Windows executable to the directory used by the [transport
upload](https://github.com/VoltKraft/immich-folder-watch/blob/89770be31685d810e66b12843d9d9a5d41d1a5ae/.github/workflows/rust-desktop-assessment.yaml#L147-L174).
The [offline comparison](../../tools/rust-qa/prototype/offline/late_probe.py)
verified all nine additional ARM64 transport ZIPs from runs 717, 718,
723, 726, 729, 730, 731, 733 and 735. Each ZIP had 23 files with
a distinct 3,960,320-byte `ifw-realtime-probe.exe`. None included
a standalone project license or a runtime DLL. The seven other new
archives from run 735 also matched their API digests. Only the
transport ZIP had a top-level PE image. No program was run.

- All nine have 150 direct imports from 17 DLL names including nine
  functions from `VCRUNTIME140.dll`. The delay-import directories
  were empty. Apply the [Microsoft runtime and startup checks](microsoft-operator-e2845a6c.md#windows-test-files)
  to these historical programs separately from the 51 x64 files.
  Obtain the actual compiler entitlement, link evidence, static input
  rights and any separate runtime grant. The programs are outside the
  two product MSIs. No ARM64 runtime qualification is implied.
- Each receipt's 103 project input hashes matched its Git revision,
  using Windows line endings for `audit-graph.py` and `check-toolchain.py`
  only. The shared 125-package graph includes four project packages,
  120 registry packages and modified hyper-util. The reader checks
  all 121 upstream archives and 212 recorded notice files. It retains
  the project license, two additional decoder credits, the hyper-util
  patch and separate evidence for each executable. The inventory can
  include build dependencies. It is not a linked-component assessment.
- In seven runs, a separate ARM64 notices ZIP was listed 3,230 to
  3,736 seconds after the transport ZIP. Runs 726 and 735 had no such
  listing in this observation. The checked run 733 notices
  (artifact `17423751194`, 1,587 manifest files) identify
  `ifw-combined-assessment.exe`. Of 121 upstream archives, 118 matched
  its package records. The other three were alloc-no-stdlib, alloc-stdlib
  and brotli-decompressor. No separate notice ZIP can be assumed to have
  accompanied a transport download.
- Resolve [source provision](source-duties-e2845a6c.md#what-still-needs-to-accompany-the-work)
  for each actual copy. Keep the editable project sources at each
  revision, locked upstream packages, modifications, scripts, compiler
  information and original notices. Check Rust, native code, additional
  credits and actual source access separately. The private notice
  comparison is incomplete for distribution and cannot repair past access.

## YAML sources

The run 735 YAML ZIP (`17423918932`, SHA-256
`800d900c3f196fa50e90d31de6062cea0d4c2bb25094e9a58de0ebfb643ab48c`)
retained 137 project files. All matched their recorded digests. At
[89770be3](https://github.com/VoltKraft/immich-folder-watch/blob/89770be31685d810e66b12843d9d9a5d41d1a5ae/tools/rust-qa/yaml/run.py#L36-L50)
57 were identical and 80 matched after CRLF conversion. Its nested
`filtered-sources.tar` matched the reviewed digest
`f4caf0051b7bfd73f366bf3918721ddc6f0ebd35dd526fed1ddbd1335a8cab05`.
All 68 notice hashes from the 30 upstream packages matched. There
were 1,602 regular files, with no PE, ELF, gzip or ZIP header at the
start of any member. The full project AGPL text was absent from the
ZIP and TAR. Check the [license at that revision](https://github.com/VoltKraft/immich-folder-watch/blob/89770be31685d810e66b12843d9d9a5d41d1a5ae/LICENSE)
and what accompanied the actual source copy under sections 4 and 5.
For the probe binaries check section 6 separately. Document what
each recipient could obtain, any missing notices, dates, corrective
delivery and the operator's assessment of section 8 where applicable.

From `cfbfe370` [YAML snapshots](../../tools/rust-qa/yaml/README.md) retain
`first-party-sources/LICENSE` and the compiler kit checks its own
`compiler/LICENSE`. The [transport runner](../../tools/rust-qa/realtime/README.md)
records `LICENSE` with its inputs and outputs before fetching packages.
These changes do not affect queued jobs on old revisions. From the
updated checkout use private temporary storage and Python 3.12 or 3.13.

```bash
python3 -B tools/rust-qa/yaml/test_prepare.py
python3 -B tools/rust-qa/realtime/test_project_license.py
```

Expect five tests and four tests respectively. Two transport tests
stop before acquisition and verify the project license and [local
sources](operator-inventory.md#missing-local-source-hashes). The other two
check the [standalone notice archive](../../tools/rust-qa/realtime/README.md#standalone-transport-notices)
and reject changed inputs. On the next authorized private native build
compare the two license files in their respective outputs with the
checkout and the source and output manifests. The simulated YAML kit
accepted the original and refused a changed copy. The later
[Linux transport run](operator-inventory.md#notice-evidence-for-later-transport-builds)
was separate. No external delivery occurred.

## Run 735 after completion

The [Windows ARM64 job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49772068416/job/153333091677)
ended in failure. The completed run retained the same 22 entries plus
six more, bringing this run to 28. Keep these six outside the pinned
156-entry comparison above. The two snapshots together with this update
establish a lower bound of 22,146 distinct branch artifact IDs. No
third-party access, cancellation or new product build follows from this
observation. ARM64 runtime failures remain diagnostic.

- The three notification and toast archives added 27 files. No entry
  began with a PE, ELF or ZIP signature.
- The compiler receipt ZIP had 27 files. At 10:30:05 UTC on December
  21, 2026 a separate notices ZIP appeared, 56 minutes and 11 seconds
  after the transport archive. All 1,587 indexed files matched, including
  the repository license after line-ending normalization. The manifest
  matches the compiler receipt ZIP and identifies `ifw-combined-assessment.exe`.
  The transport executable has a different name and hash. Check any
  actual delivery of notices and corresponding sources to recipients.
- The final 1,297-file archive at 10:30:10 contained byte-identical
  copies of all 23 transport, 430 YAML and 27 compiler receipt files.
  Account for another copy of the same executable. The nine unique
  probe hashes remain unchanged. No complete project AGPL text was
  found in the outer members or the members of the two GUI ZIPs.
  Preserve the original 18-file ARM64 and 27-file eframe archives.
  Check project source and patch rights separately before any transfer.
  Keep the project license with each copy, including any separate extract.
- All 192 storage source hashes matched the source index. At
  `89770be3` 111 were identical and 81 matched after CRLF conversion.
  The 31 original storage crate hashes and 62 notice hashes matched.
  The [storage runner](../../tools/rust-qa/storage/README.md) now
  retains the project license with new snapshots. The [backup trials](../development.md#installed-windows-worker-backup)
  also keep it in their respective source ZIPs. Replaying previous
  source selections requires their own observer revisions.

### Project license in private desktop archives

The 18-file ARM64 ZIP in run 735 contained a byte-identical copy of
the separately listed 27-file eframe ZIP. Both eframe copies had SHA-256
`ddbaab283411432742f812412af34cbe80dca1350957a8f96c083e05cf5c32e3`.
The five notices for Cargo home, eframe and winit accompany the upstream
materials. The project scripts, patches and YAML sources also need the
project license. This comparison applies to this particular run only.

The [desktop workflow](../../.github/workflows/rust-desktop-assessment.yaml)
now reads the license from the job's Git object, verifies the LF digest
and requires successful staging before the final private upload, even
when a trial fails. The Linux test with Git, Bash and GNU coreutils
exercises the exact staging script. From the repository root run

```bash
python3 -IB -m unittest discover -s tools/tests -p test_workflow_security.py -k private_assessment_requires_original_project_license
```

Expect one pass covering changed, missing and occupied paths as well as
the original license. A separate in-memory trial added the `89770be3`
license at the root and preserved all 1,297 existing names and member
digests. No hosted private upload was tested. No old listing or pinned
nested archive changed. Keep the license alongside any separately
extracted project material. Verify actual source delivery, changes and
third-party rights for each recipient independently.

### Private verification

From the LF observer checkout with commit `89770be3` available,
use Git, Bash, GNU coreutils, Info-ZIP and Python 3.12 or 3.13.
Set `proof` to the absolute private `IFW-746f8e66-reference-review.zip`
path. Set `archives` to the directory containing the eight original
ZIPs named by ID with extension `.zip`. The IDs are in `verifiedZipCounts`
of the included `735-python3.json`. The report omits the archives.
Keep both listings and the separate [reference records](wix-reference-terms.md)
private.

```bash
set -euo pipefail
umask 077
echo "41aec1573e6e11a28032f45fcb816d107049b7e6e5bff6cae70482bc1e3f141b  $proof" | sha256sum --strict -c -
review735=$(mktemp -d)
unzip -q "$proof" -d "$review735"
(cd "$review735" && sha256sum --strict --quiet -c SHA256SUMS)
python3 -IB "$review735/verify735.py" "$archives" > "$review735/repeated.json"
cmp "$review735/735-python3.json" "$review735/repeated.json"
sha256sum "$review735/repeated.json"
```

Require SHA-256 `5c50d2cf7d74879efd19b27c2e29851eedc9812975fbc22e8bbccaaa5999814c`
and `distributionApproved=false`. The observer reads the archives
without executing programs. Missing originals leave the comparison open.

## Repeat privately

Use the [verified December 20 snapshot](assessment-access-e2845a6c.md#replay-the-private-snapshot)
as `review`, Python 3.12 or 3.13, Bash, Git with the historical commits,
GNU coreutils and Info-ZIP. Work from the LF observer checkout at
`442f073f` with a private temporary directory. Set `records` to the
absolute path of `IFW-442f073f-delayed-reports.zip`. Keep all detailed
records outside Git.

```bash
set -euo pipefail
umask 077
echo "21d068a5082802656a0331d5af9cf1d99a9b909dc36dd2c657361e6a7d3f612d  $records" | sha256sum --strict -c -
work=$(mktemp -d)
unzip -q "$records" -d "$work"
(cd "$work" && sha256sum --strict --quiet -c SHA256SUMS)
qa=tools/rust-qa/prototype/offline
python3 -IB "$qa/test_assessment_access.py"
python3 -IB "$qa/assessment_access.py" "$work/by-run" "$work/replay.json" --baseline "$review/index" --pending-runs
cmp "$work/additional.json" "$work/replay.json"
```

Expect 14 tests, report SHA-256 `ce1c8abf23a35252081ca7d747b28e32a6edfeca4d0e23dcd2b6143c50a60a03`
and counts `102 1295 1451 156 0`. To refresh **metadata only**, use
GitHub CLI read access. Retain the new results separately. The run index
and original ID comparisons remain relative to December 20. The API
may now show fewer entries after expiry. Stop on a short page.

```bash
set -euo pipefail
umask 077
repo=VoltKraft/immich-folder-watch
later=$(mktemp -d)
gh api "repos/$repo" --jq '[.id,.full_name,.visibility,.private]|@tsv' > "$later/repository.tsv"
cmp "$review/index/repository.tsv" "$later/repository.tsv"
test "$(gh api rate_limit --jq '.resources.core.remaining')" -gt 110
date -u +%FT%TZ > "$later/times"
while read -r run; do
  gh api "repos/$repo/actions/runs/$run/artifacts?per_page=100" --jq '([.total_count,(.artifacts|length)]|@tsv), (.artifacts[]|[.id,.name,.size_in_bytes,.digest,.created_at,.expires_at,.expired,.workflow_run.head_sha,.workflow_run.id,.workflow_run.head_branch,.workflow_run.repository_id,.workflow_run.head_repository_id]|@tsv)' > "$later/$run.tsv"
done < "$work/by-run/ids"
date -u +%FT%TZ >> "$later/times"
python3 -IB "$qa/assessment_access.py" "$later" "$later/observed.json" --baseline "$review/index" --pending-runs
```

For the offline content check set `archives` to the operator's directory
of original ZIPs named by decimal ID, for example `17424651818.zip`.
Use the nine IDs with names beginning `rust-realtime-aarch64-pc-windows-msvc-`
in `additional.json`. Set `cache` to the verified Cargo cache with all
120 registry archives named `package-version.crate`. Hyper-util comes
from the original ZIPs. No installation or network is needed.

```bash
python3 -IB "$qa/test_late_probe.py"
python3 -IB "$qa/late_probe.py" "$work/replay.json" "$archives" "$cache" "$work/notices.zip"
unzip -tq "$work/notices.zip"
unzip -p "$work/notices.zip" evidence.json | sha256sum
```

Expect four tests, 218 files and evidence SHA-256
`e6294c876398c913cd5df38eae5230d996f63348118eb36e438f27fa20e9b30b`.
The two Python runs produced identical member bytes. ZIP timestamps
may vary. The retained `IFW-442f073f-private-probe-notices.zip` has
SHA-256 `a830d21318151fb3df398df91d5dbee7c7ffc8e99dc8d460fd602f7be1168c8c`.
Neither private archive includes the executables.
