# Prior WiX 6.0.2 use by the build operator

Review the [historical Util transfers](wix-operator-e2845a6c.md#historical-util-copies)
alongside [actual artifact access](candidate-access-e2845a6c.md).

**Operator status remains unverified.** Review the entity and actual
activity behind each use of the project's precompiled software under
[OSMF v1.0](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt#L3-L49).
The agreement refers to access **or** use. Include failed builds that
already reached the tool. A later source build leaves earlier use to
be settled separately. Installing the resulting application alone does
not incur a WiX fee.

[The two current MSI builds](#source-builds-through-run-93) used
independently compiled WiX. Keep their source route separate from the
unresolved historical vendor use.

## Which records to reconcile

The original Git survey used `2ca494d9` on `rewrite/rust`. The first
follow-up compared GitHub Actions through [run 84](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50535361290)
with the source at each revision. Commit dates alone cannot establish
access dates. No new vendor package was requested.

### Shipping .NET installer

On March 7, 2026
[0cfa0718](https://github.com/VoltKraft/immich-folder-watch/commit/0cfa0718261cf7a04477eb5a9c6bc9e0c1fe1b85)
introduced the SDK and
[f3522b4b](https://github.com/VoltKraft/immich-folder-watch/commit/f3522b4b893073a401417b40dd9b5a0ccea0f767)
added Util. Both specify 6.0.2. The [3.0.4
setup](https://github.com/VoltKraft/immich-folder-watch/blob/4149763b7f322603a012aebad5f8a252450eb08b/packaging/windows/ImmichFolderWatch.Setup.wixproj)
still requests them. [Release
evidence](../status.md#release-304-published-and-winget-submitted-2026-11-13)
includes two MSI hashes. Check local restores, CI and release jobs from the
introduction onward, including [failed
compilation](../status.md#windows-hosted-compilation-correction-2026-11-13).
The project file establishes requested versions. Package origin and digest
require restore records. Review the [Util
action](https://github.com/VoltKraft/immich-folder-watch/blob/4149763b7f322603a012aebad5f8a252450eb08b/packaging/windows/Installer.wxs#L22-L47)
separately for distribution.

The [November 27 CI change](https://github.com/VoltKraft/immich-folder-watch/blob/30e2a9ccb2bc7277cb3be47d7c3ac1df4fe1bfe8/.github/workflows/ci.yaml#L30-L35)
excluded the shipping Windows job for this branch and its same-repository
PR. The [local reference script](https://github.com/VoltKraft/immich-folder-watch/blob/2ca494d9690ead87f2a7639e922d987f0d394b7f/tools/rust-qa/windows-local/dotnet.ps1#L47-L51)
builds the installers only with `-BuildInstallers`. A successful solution
test alone cannot establish that an installer build ran.

### Earlier Windows jobs on PR 46

The [November 27 exclusion](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46066274467)
took effect after a substantial period of .NET installer work on
`rewrite/rust`. The branch's **CI** workflow is separate from the
[Rust candidate sequence](#hosted-rust-candidates). The review covers all
110 CI runs returned for November 14–27, 2026 UTC, each tied to PR 46.
The attempt records include two reruns.

| Windows records | Evidence |
| --- | --- |
| 106 successful MSI and upgrade step pairs | **105 distinct pairs of start times within runs** from [November 14](https://github.com/VoltKraft/immich-folder-watch/actions/runs/43634333824/job/132567703619) through [November 27](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46065074864/job/140728311166). [Attempt 1](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44811912153/job/136550376940) and [attempt 2](https://github.com/VoltKraft/immich-folder-watch/actions/runs/44811912153/job/136554794695) repeat the same Windows timestamps under different job IDs. Count this pair once. |
| 2 failed Windows jobs | Both installer steps skipped on [November 24](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45490606578/job/138787595722) and [November 26](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45902095024/job/140190067100). The [November 24 retry](https://github.com/VoltKraft/immich-folder-watch/actions/runs/45490606578/job/138794638967) reached both steps and is included above. |
| 4 skipped Windows jobs | All four use the revised workflow with the exclusion. No installer step is recorded in these jobs. |

The [loop](https://github.com/VoltKraft/immich-folder-watch/blob/3ca5b0a89d266e61e219239f84d896dc71528ba0/.github/workflows/ci.yaml#L72-L79)
calls the [build and validation script](https://github.com/VoltKraft/immich-folder-watch/blob/3ca5b0a89d266e61e219239f84d896dc71528ba0/packaging/windows/build-msi.ps1#L263-L291)
for x64 and ARM64. The [project](https://github.com/VoltKraft/immich-folder-watch/blob/3ca5b0a89d266e61e219239f84d896dc71528ba0/packaging/windows/ImmichFolderWatch.Setup.wixproj#L1-L16)
requests both SDK and Util 6.0.2. The script and project blobs agree
across all 110 heads. Include **210 configured target builds** in the
[private reconciliation](#private-decision-record). Windows step results
are more informative here than whole-workflow outcomes.

This count combines job metadata and head sources. It cannot authenticate
the workspace of each PR merge build. The historical log download tested
for the first job was unavailable. Check retained restore logs, package
digests, caches and any local runs separately. The number of network
downloads, actual operator, coverage and any amount owed remain unknown.
No vendor retrieval or replay of those workflows is needed.

<details>
<summary>Repeat the CI comparison using GitHub Actions metadata</summary>

Use a checkout with the branch history, Bash, Git, Python 3.13, jq and
GitHub CLI with read access to Actions. Keep the metadata private. The
query below requests only run and job metadata. Missing records after
retention expires require a previously saved copy. For offline replay
after [checking the private supplement](msi-coverage-6860e960.md#repeat-the-checks),
set `area="$work/check/history"` in that shell and run only the Python
command below. The saved files contain the selected run and job fields.
They include no job logs or personal account records.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
mkdir "$area/jobs"
api=repos/VoltKraft/immich-folder-watch/actions
gh api --paginate "$api/workflows/ci.yaml/runs?branch=rewrite%2Frust&created=2026-11-14..2026-11-27&per_page=100" \
  --jq '.workflow_runs[] | [.id,.head_branch,.head_sha,.created_at,.event,.run_attempt,.conclusion,[.pull_requests[].number]]' > "$area/ci.jl"
jq -es 'length == 110 and all(.[]; .[1]=="rewrite/rust" and .[4]=="pull_request" and .[7]==[46])' "$area/ci.jl"
while read -r run n; do
  gh api "$api/runs/$run/attempts/$n/jobs?per_page=100" \
    --jq '[.jobs[]|select(.name=="Build and Test (windows-latest)")|[.id,.conclusion,[.steps[]|select(.name|test("MSI|installed Windows upgrade"))|[.name,.conclusion,.started_at]]]]' \
    > "$area/jobs/$run-$n.json"
done < <(jq -r '. as $r|range(1;.[5]+1)|"\($r[0]) \(.)"' "$area/ci.jl")
python3.13 -IB - "$area" <<'PY'
import collections, hashlib, json, pathlib, subprocess, sys
root = pathlib.Path(sys.argv[1])
runs = [json.loads(line) for line in (root / 'ci.jl').read_text().splitlines()]
assert len(runs) == len({r[0] for r in runs}) == 110
counts, records, times = collections.Counter(), [], collections.Counter()
for run, branch, rev, created, event, attempts, result, prs in sorted(runs):
    assert (branch, event, prs) == ('rewrite/rust', 'pull_request', [46])
    blobs = subprocess.check_output(['git', 'rev-parse', rev+':.github/workflows/ci.yaml',
        rev+':packaging/windows/build-msi.ps1',
        rev+':packaging/windows/ImmichFolderWatch.Setup.wixproj'], text=True).splitlines()
    assert blobs[1:] == ['25acd2906d258aa7418dc7b40fb8895235cc3a30', '6ed0721c971361fd6874d0afb594089605a76ab6']
    for n in range(1, attempts+1):
        (job, status, steps), = json.loads((root / 'jobs' / f'{run}-{n}.json').read_bytes())
        records.append([run, rev, n, job, status, steps])
        counts[status] += 1
        if status == 'skipped':
            assert not steps and blobs[0] == '39324ab5fc635f2b347e282a44ae80d7c02de458'
            continue
        assert blobs[0] == '583a2206e2e687226a7efcd73e2d1b287101d88b'
        assert [s[0] for s in steps] == ['Build and validate Windows MSI candidates',
                                        'Verify running-app safety and installed Windows upgrade']
        assert all(s[1] == ('success' if status == 'success' else 'skipped') for s in steps)
        if status == 'success':
            times[run, steps[0][2], steps[1][2]] += 1
assert counts == {'success': 106, 'failure': 2, 'skipped': 4}
assert len(times) == 105 and times.most_common(1)[0][0][0] == 44811912153
print(hashlib.sha256(json.dumps(records).encode()).hexdigest())
PY
```

Expect SHA-256 `fcaecde0dd5344a07a859a762f4751e2410b1a7d0e447c7dd5744e9951a5ffba`
for the sorted run, head, attempt, job, conclusion and two step records.

</details>

### Local Rust trials

The [November 28
transaction](../../tools/rust-qa/instance/cross-session/installed-writer.md#server-2025-x64-result-at-2ba4006)
already used the pinned SDK via
[admin.ps1](https://github.com/VoltKraft/immich-folder-watch/blob/2ba40065a08f096345c402eee45f3d0f5c9d4f6a/tools/rust-qa/instance/cross-session/transaction/admin.ps1#L75-L83).
The [running WPF
trial](../../tools/rust-qa/instance/cross-session/transaction/running-wpf.md#windows-server-2025-x64-results)
also used
[Util](https://github.com/VoltKraft/immich-folder-watch/blob/1c5bc66e24fe0f5b067b40e77f073023134870bd/tools/rust-qa/instance/cross-session/transaction/admin.ps1#L84-L95).
Include the DVD source, local builds, [standalone
pairs](../status.md#private-windows-x64-installer) and [successor
tests](../../tools/rust-qa/prototype/msi/README.md). Starting at the December
7 prototype builder would miss the earlier trials.

### Hosted Rust candidates

The [older
workflow](https://github.com/VoltKraft/immich-folder-watch/blob/0bbaf0d7ec7cb127a6aab2251c7729a70b2f4d4b/.github/workflows/rust-candidate-windows.yaml#L182-L188)
retrieved the SDK and Util in each Windows link job. Its [Linux
inventory](https://github.com/VoltKraft/immich-folder-watch/blob/0bbaf0d7ec7cb127a6aab2251c7729a70b2f4d4b/.github/workflows/rust-candidate-windows.yaml#L247-L251)
retrieved Util again. The [guarded
build](https://github.com/VoltKraft/immich-folder-watch/blob/07e3a7efc245916cccf2236985b6cb91d56fd93c/.github/workflows/rust-candidate-windows.yaml#L187-L193)
still downloaded the SDK. Include both architectures, Linux tool analysis,
retries and reruns. The [earlier embedded
code](../../tools/rust-qa/prototype/msi/inventory.md#earlier-installers-with-the-wix-util-extension)
has its own source and notice obligations.

### Why the Util retrievals count

The [NuGet metadata for WixToolset.Util.wixext 6.0.2](https://api.nuget.org/v3-flatcontainer/wixtoolset.util.wixext/6.0.2/wixtoolset.util.wixext.nuspec)
also requires acceptance and names `OSMFEULA.txt`. Its source commit
matches the SDK. The raw metadata had SHA-256
`4de79b6c851a89cacd381741bc9f51f90ec689c00a13645d95f1af94a8c60746`.
The [published license](https://www.nuget.org/packages/WixToolset.Util.wixext/6.0.2/License)
matched the source agreement exactly after decoding the license block's
HTML entities and normalizing CRLF to LF, including the final newline.
The 3,362 UTF-8 bytes had SHA-256
`a992056365937ddea181a39c8204dfdc0ae664be356a00a0746df79d7b64283e`.
The [Util README](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/ext/Util/README.md#L8-L12)
confirms the maintenance terms. This check read text only.

Include access to the precompiled extension in the same operator review,
including jobs that only extract and inspect it. Check whether the same
operator and period cover both packages. There is no basis here to
multiply an organization's fee by extension, job or machine. Keep the
[MS-RL duties for the embedded custom action](../../tools/rust-qa/prototype/msi/inventory.md#earlier-installers-with-the-wix-util-extension)
separate from that assessment.

### Local copies and analysis

The [disc
builder](https://github.com/VoltKraft/immich-folder-watch/blob/2ca494d9690ead87f2a7639e922d987f0d394b7f/tools/rust-qa/prototype/msi/offline_msi.py#L516-L517)
copied the vendor SDK. The [full archive
check](wix-license-07e3a7ef.md#offline-sdk-and-source-check) previously
inspected that package. Trace the original acquisition, retained media,
caches and any transfers to other parties. Record preparation separately from
guest execution. Verify [source and notice
duties](wix-license-07e3a7ef.md#which-terms-apply) before any transfer.

### Historical MSI discs

**Check the operator's own copies separately from hosted outputs.**
At `b2165d0f` we matched 43 distinct x64 DVD and input-manifest hash
pairs from [the guest supervisor](../../tools/rust-qa/prototype/offline/windows/guest_vm.py)
to 43 archived preparation scripts and their original payload listings.
All 43 scripts copy the vendor SDK 6.0.2 as `wix.nupkg`, `python.zip`
and `tools.zip`. The previously retained vendor SDK matched its expected
SHA-256. The final 41 controls pin MC, RC and rust-lld separately.
The extra recipe at `07e3a7ef` has no MSI disc hash in this set.

Check the [separate portable compiler sessions](microsoft-operator-e2845a6c.md#local-compiler-media-and-build-tools-2026)
even for earlier revisions without an MSI disc.

The [compiler stage](https://github.com/VoltKraft/immich-folder-watch/blob/b95fb13b6157ba0d0b7d4c0d98b9eb1d81fe1ff9/tools/rust-qa/prototype/offline/windows/guest_media.py#L91-L134)
selects VC tools, SDK headers and libraries plus `mc.exe`, `rc.exe`,
`rcdll.dll` and the matching `ServicingCommon.dll`. The [combined tools ZIP](https://github.com/VoltKraft/immich-folder-watch/blob/b95fb13b6157ba0d0b7d4c0d98b9eb1d81fe1ff9/tools/rust-qa/prototype/offline/windows/guest_media.py#L199-L240)
also uses Rust and MinGit. Check permission to stage and use these tools
under the actual host and guest agreements. For any transfer, obtain the
basis for each copied file, including Python, MinGit and their dependencies.
The [linked library provision](wix-microsoft.md#windows-sdk-and-visual-studio-rights)
does not cover shipping this compiler cache. Review the separate
[WiX vendor terms](wix-operator-e2845a6c.md#evidence-only-the-operator-can-supply)
even for access without redistribution. Keep the discs, including Git
history, out of recipient source kits.

The [preparation record](https://github.com/VoltKraft/immich-folder-watch/blob/b2165d0f8e55d341a20063404e61bd91a916d909/tools/rust-qa/prototype/msi/offline-msi.md#L164-L1280)
tabulates 42 ISO and manifest pairs and 41 driver hashes. All matched.
It describes repeated preparation and extraction for 41 revisions.
For `dab7a4d5` it reports a comparison with staged files. For `77569b9f`
the disc hashes come from the supervisor alone. The 29 media report
hashes identify earlier records. We did not read back the ISOs again.

Include at least the following four local MSI build records in the
operator review. The first three specify original installer hashes
matching the controls. The last records byte identity and removal of
the two remaining generated DVDs. Retain the earlier failed, repeated
and preparation-only activities separately.

| Historical record | Version | Evidence to recover privately |
| --- | --- | --- |
| [77569b9f](https://github.com/VoltKraft/immich-folder-watch/blob/b2165d0f8e55d341a20063404e61bd91a916d909/docs/status.md#L4493-L4508) | 0.2.1948 | Original installer and receipt comparison, guest verification |
| [00ef48f4](https://github.com/VoltKraft/immich-folder-watch/blob/b2165d0f8e55d341a20063404e61bd91a916d909/docs/status.md#L15963-L15977) | 0.2.2237 | Installer hash, message comparison and shutdown records |
| [bc7b7918](https://github.com/VoltKraft/immich-folder-watch/blob/b2165d0f8e55d341a20063404e61bd91a916d909/docs/status.md#L22787-L22802) | 0.2.2335 | Guest inputs, verification, shutdown and disk records |
| [56a25007](https://github.com/VoltKraft/immich-folder-watch/blob/b2165d0f8e55d341a20063404e61bd91a916d909/docs/status.md#L27088-L27139) | 0.2.2420 | Separate ZIP and MSI guest reports and removal records. Excluded from acceptance |

#### Check the private media worksheet

Use Bash, Git 2.56.1 with the full local branch history, Python 3.12 or
3.13, Info-ZIP and GNU coreutils in an offline Linux account. Set
`sheets` to the absolute path of `IFW-09494138-operator-worksheets.zip`
and `prior` to `IFW-e2845a6c-operator-evidence.zip`. Run from the
observer checkout. No historical script, compiler or installer runs.

```bash
set -euo pipefail
umask 077
echo "d39e8e7b3770cb522badf1a6a157ea6563a74b5c4b806897b013994638d4c2df  $sheets" | sha256sum --strict -c -
work=$(mktemp -d)
unzip -q "$sheets" -d "$work"
(cd "$work" && sha256sum --strict -c SHA256SUMS)
python3 -IB "$work/media/check_media.py" "$PWD" "$prior"
python3 -IB "$work/media/media.py" "$PWD" "$prior" "$work/repeat.tsv"
cmp "$work/media/dvd-pins.tsv" "$work/repeat.tsv"
```

Both interpreters reproduced 43 rows and rejected five changed pins
and four invalid invocations. The optional `--sdk` argument takes a
previously authorized SDK package to check its digest only. Use the
eleven blank fields on a private copy. Reference actual custody, dates,
access, copies, transfers, terms, sources, notices, disposal and remedies.
Reconcile the original logs and agreements. A DVD digest cannot identify
users or count copies. The [14 Linux rows](assessment-access-e2845a6c.md#matching-sources-for-the-14-uploads)
in the same private supplement use a separate worksheet.

## Historical workflow inventory

The [historical catalog](https://github.com/VoltKraft/immich-folder-watch/blob/2ca494d9690ead87f2a7639e922d987f0d394b7f/docs/rust/candidate-artifacts.md) identifies 73 distinct
Windows workflow runs with linked and final archive hashes for x64 and
ARM64. This includes the [incomplete control](candidate-artifacts.md#four-upstream-credits-at-2f93e483)
whose missing archive concerned Linux. Four earlier records document
both Windows targets separately at [4137b47b](../status.md#native-build-results-and-repeat-checks-at-4137b47b),
[37792dcd](../status.md#rebuilds-and-independent-review-through-2c57fe62),
[480342ef](https://github.com/VoltKraft/immich-folder-watch/blob/2ca494d9690ead87f2a7639e922d987f0d394b7f/docs/rust/acceptance.md#L1319-L1324)
and [cf96c667](../status.md#private-x64-candidate-at-cf96c667).
The first of those four failed inventory after both links.

The **77 records from Git** miss four successful runs. Matching
push and manual runs of [workflow 451194455](https://github.com/VoltKraft/immich-folder-watch/actions/workflows/rust-candidate-windows.yaml)
by revision and sequence number filled all four gaps.

| Run | Revision | Trigger | Action |
| --- | --- | --- | --- |
| [3](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48990237985) | `2c57fe62` | Push | Util |
| [6](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49000529875) | `5d0ff8ae` | Push | Util |
| [42](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49162116675) | `9ada7480` | Manual | Rust guard |
| [68](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49689138936) | `003986ba` | Manual | Rust guard |

**Runs 1–81 used the vendor SDK.** Both Windows link jobs succeeded in
every run, including the first failed workflow. Runs 1–13 used Util and
14–81 used the Rust guard. For 43 of those revisions the [offline record](../../tools/rust-qa/prototype/msi/offline-msi.md#archived-inputs)
also lists media or preparation. This historical count includes
`56a25007`, which remains excluded from acceptance.

All 26 Linux inventory jobs for the Util builds also reached the
extension. In run 1 the [x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48986273868/job/150674776464)
and [ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48986273868/job/150674776499)
logs both report a recipe mismatch. The [comparison of the embedded
action with Util](https://github.com/VoltKraft/immich-folder-watch/blob/4137b47b97a04eaf24254fc44ae43c8b206c3e7e/tools/rust-qa/prototype/msi/inventory.py#L241-L263)
had already passed before that check. The other 24 jobs succeeded.

**Runs [82](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50533273268),
[83](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50533957964)
and [84](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50535361290)**
use the [independently compiled SDK](wix-sdk-build.md#product-binding).
All three ARM64 link steps and the final x64 step succeeded. The two
earlier x64 jobs stopped before source acquisition. Count these builds
separately under section 4.

This original check covers the first 84 workflow runs. Local copies and other
workflows require separate records. A successful job does not identify
a billable user, number of requests or fee.

### Source builds through run 93

[Run 92](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50666837174)
stopped at the MSI inventory recipe checks before either payload was
produced. Neither link job acquired the WiX TAR or built the SDK.
[Run 93](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456759)
at `e2845a6c` used the source TAR, `wix_sdk_build.py` with fixtures
and `candidate.py` in private mode. Both the
[x64 job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456759/job/156349000043)
and the [ARM64 job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456759/job/156349000037)
created `Ifw.Private.WixSdk.6.0.2-ifw-test` twice. None of the four
link logs shows retrieval of the vendor SDK or Util package. Counting
each successful job once gives 15 completed source builds and eight
skipped pairs of steps across runs 82–93. Keep the [179-file
production tool](candidate-artifacts.md#named-imports-at-e2845a6c)
separate from the 193-file diagnostic SDK. The reduced product links
leave historic use, operator agreements and host entitlements open.

### Source builds through run 91

[Run 90](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641016585)
stopped before the two payloads were available. Both link jobs skipped
source acquisition and compilation. [Run 91](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641816130)
built the patched SDK independently on each x64 host and bound the
[x64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641816130/job/156270248457)
and [ARM64](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641816130/job/156270248419)
installers. Both logs contain the source download, private SDK compilation
with fixtures and guarded product command. None of the four logs shows
the old versioned vendor SDK or Util retrieval. The [private evidence](candidate-artifacts.md#wix-database-at-6860e960)
extends the earlier attempt and step records in `operator/`.
Across runs 82–91 there were 13 completed source builds and seven
skipped pairs of steps. Historical obligations for runs 1–81, other
workflows and local access are unchanged. Keep the modified source,
license and notices with the [private compiler records](wix-sdk-build.md#private-database-generator).
See [the new database comparison](wix-readback.md#account-for-the-retained-strings)
for the scope of text in the two products.

### Source builds through run 89

**No OSMF fee arises from the independently compiled tool itself.**
[WiX 6.0.2 §4](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt#L38-L49)
expressly permits independent compilation without that agreement.
The [maintainers' FAQ](https://docs.firegiant.com/wix/osmf/faq/#we-dont-want-to-pay-the-fee-what-can-we-do)
confirms this route. It needs no assumption about the operator's income.
The [current host comparison](wix-host-rights.md#host-and-output-checks-at-35097ab0)
matched the source agreement and [MS-RL](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/LICENSE.TXT)
to the two upstream text entries in both SDK records. Keeping those
texts in a private build does not make it the vendor's Binary Release.

**MSI contents require their own decision.** The pinned
[table definitions](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/api/wix/WixToolset.Data/WindowsInstaller/WindowsInstallerTableDefinitions.cs#L1),
[database generator](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core.WindowsInstaller/Bind/GenerateDatabaseCommand.cs#L1)
and [package compiler](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core/Compiler_Package.cs#L1)
each identify the .NET Foundation and contributors and specify MS-RL.
Check [database output](msi-rights-35097ab0.md#text-generated-by-wix) separately from the executable
payload. Under [MS-RL §3(A), (D) and (E)](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/LICENSE.TXT#L22-L28)
a distributed file containing WiX code needs its corresponding source,
the license and preserved notices. Determine whether the particular
output carries covered material. Neither the compiler's name nor the
absence of WiX executables in the MSI settles that question.

The 2026-12-20 replay matched the original 84 attempt rows and found
five additional pushes, all on their first attempt. Across runs 82–89
the 16 Windows link jobs included **11 successful source acquisitions
and builds** (four x64 and seven ARM64 targets). Five jobs skipped
both steps. Each of the 11 logs recorded the pinned source TAR command,
`wix_sdk_build.py --bind-fixtures --save-private` with its input arguments
and the private candidate invocation with `--guard-inputs`. None of the
16 showed the former versioned SDK or Util NuGet retrieval. These are
observations of the logged steps. Other network activity remains
outside this check.

| Additional run | x64 target | ARM64 target |
| --- | --- | --- |
| [85](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50546429242) `e21ffcf5` | Skipped both steps | Built from source |
| [86](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50548548557) `df6299b1` | Skipped both steps | Skipped both steps |
| [87](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50549451519) `af03720d` | Built from source | Built from source |
| [88](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50553290334) `c77a5a00` | Built from source | Built from source |
| [89](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587771) `35097ab0` | Built from source | Built from source |

Retain the historical scope for the 81 vendor runs even if the
operator has switched this workflow permanently. [Coverage duration](https://docs.firegiant.com/wix/osmf/faq/#how-long-do-we-pay-the-fee)
depends on continued use of maintained binaries and fee applicability.
Check other CI, cached SDKs, the shipping project, offline media and
client work before recording a last-use date. A gap after a first
payment has a [documented remedy](https://docs.firegiant.com/wix/osmf/faq/#our-coverage-lapsed-can-we-pay-for-the-time-we-werent-covered).
Earlier uncovered use requires a separate determination. No entitlement
or payment history was assumed.

To replay the public records from the checkout root, use Bash, Git,
curl, jq and GNU coreutils. Collect all pages if the first page no
longer includes the entire range. The second digest covers the run
number, job ID, target job name, job result and both step results.
Compare the two commands and private builder invocation above in
the corresponding link logs while they are retained.

```bash
set -euo pipefail
umask 077
api=https://api.github.com/repos/VoltKraft/immich-folder-watch/actions
audit=$(mktemp -d)
curl -fsSL "$api/workflows/451194455/runs?branch=rewrite%2Frust&per_page=100" |
  jq -er '
    [.workflow_runs[] | select(.run_number <= 89)] | sort_by(.run_number)
    | if map(.run_number) == [range(1;90)] and all(.[];
        .run_attempt == 1 and .head_branch == "rewrite/rust"
        and .workflow_id == 451194455 and .path == ".github/workflows/rust-candidate-windows.yaml")
      then .[] | [.run_number,.id,.head_sha,.run_attempt,.event,.run_started_at,.conclusion]
           | map(tostring) | join(" ")
      else error("Review attempt coverage") end' > "$audit/attempts89"
echo "7c2147492822c4d7a2f65ab80cae4a0f8fed70a155e485db955097187d3d2df0  $audit/attempts89" | sha256sum --strict -c -
tail -8 "$audit/attempts89" | while read -r number run rev rest; do
  git merge-base --is-ancestor "$rev" 35097ab0763ca096a4f72f31693caed26507bf6c
  git show "$rev:.github/workflows/rust-candidate-windows.yaml" > "$audit/workflow"
  grep -Fq 'codeload.github.com/wixtoolset/wix/tar.gz/b3f340393117094a75ea8ced77f2357e4aa095e7' "$audit/workflow"
  if grep -Eiq 'wixtoolset\.(sdk|util\.wixext)' "$audit/workflow"; then exit 1; fi
  curl -fsSL "$api/runs/$run/attempts/1/jobs?per_page=100" |
    jq -er --arg n "$number" --argjson run "$run" --arg rev "$rev" '
      [.jobs[] | select(.name | startswith("link ("))] | sort_by(.name)
      | if map(.name) == ["link (arm64)", "link (x64)"] and
          all(.[]; .run_id == $run and .run_attempt == 1 and .head_sha == $rev)
        then .[] | [$n, .id, .name, .conclusion,
          (.steps[] | select(.name == "Acquire the pinned source TAR in disposable storage"
            or .name == "Compile the private SDK and bind the actual product twice on x64")
          | .conclusion)] | @tsv
        else error("Review link jobs") end'
done > "$audit/source-links"
echo "f2c61872ec697f66a7b0e812198ed5813ceec15c72f06f4241777b6443178fc4  $audit/source-links" | sha256sum --strict -c -
```

### Repeat from Git

Use Bash, Python 3.11+, GNU coreutils and a full local checkout with the
reviewed revision. Run at the repository root. No restore is required.
The columns give the recorded run ID, revision, action and an optional
offline entry. Expect 81 rows and the [ledger digest](#check-runs-and-attempts).

```bash
set -euo pipefail
umask 077
report=$(mktemp)
python3 -IB - > "$report" <<'PY'
from collections import Counter
import re
from subprocess import check_output

tip = '2ca494d9690ead87f2a7639e922d987f0d394b7f'
def git(*args):
    return check_output(['git', *args], text=True)
def read(path, rev=tip):
    return git('show', rev + ':' + path)

msi = 'tools/rust-qa/prototype/msi/'
names = git('grep', '-l', 'windows-linked-', tip, '--', 'docs/rust/*.sha256')
catalog = read('docs/rust/candidate-artifacts.md').split('\n## ')
runs = {}
for path in names.splitlines():
    data = git('show', path)
    pairs = re.findall(r'^[a-f0-9]{64}  (windows-linked-(?:x64|arm64)|'
                       r'private-rust-msi-(?:x64|arm64-experimental))-'
                       r'([a-f0-9]{40})\.zip$', data, re.M)
    rev, = {r for _, r in pairs}
    assert len(pairs) == len(set(pairs)) == 4 and rev not in runs
    title = 'Original comparison packages' if rev.startswith('182d21a4') else rev[:8]
    section, = [s for s in catalog if title in s.splitlines()[0]]
    run, = re.findall(r'\[Windows(?: builds| package workflow| run| build and inventory)?\]'
                      r'\(https://github\.com/VoltKraft/immich-folder-watch/'
                      r'actions/runs/(\d+)\)', section)
    runs[rev] = run
assert len(runs) == 73
reports = read('docs/status.md') + read('docs/rust/acceptance.md')
for short, run in [('4137b47b','48986273868'), ('37792dcd','48988315615'),
                   ('480342ef','48992419914'), ('cf96c667','48994759253')]:
    assert '/actions/runs/' + run + ')' in reports
    runs[git('rev-parse', short).strip()] = run
assert len(set(runs.values())) == len(runs) == 77
extra = {3: ('2c57fe62', '48990237985'), 6: ('5d0ff8ae', '49000529875'),
         42: ('9ada7480', '49162116675'), 68: ('003986ba', '49689138936')}
for short, run in extra.values():
    runs[git('rev-parse', short).strip()] = run
assert len(set(runs.values())) == len(runs) == 81
offline = read(msi+'offline-msi.md')
prep = set(re.findall(r'^\| `([0-9a-f]{40})` \| 0\.2\.', offline, re.M))
prep.update(git('rev-parse', r).strip() for r in re.findall(r'^### Preparation at ([0-9a-f]{8})', offline, re.M))
assert len(prep) == 43 and prep <= runs.keys()
counts = Counter()
for number, (rev, run) in enumerate(sorted(runs.items(), key=lambda row: int(row[1])), 1):
    if number in extra:
        assert (rev[:8], run) == extra[number]
    git('merge-base', '--is-ancestor', rev, tip)
    wf = read('.github/workflows/rust-candidate-windows.yaml', rev)
    code = read(msi+'candidate.py', rev)
    base = read(msi+'build.py', rev)
    assert 'wixtoolset.sdk' in wf and '/6.0.2/' in wf and 'Invoke-WebRequest' in wf
    assert "WIX = 'bbb8627d4914333b6b4b91e6d1fc94eea96e28349968550248d8da95cfe80ca0'" in base
    assert 'build.digest(sdk) != build.WIX' in code and "for iteration in ('1', '2')" in code
    assert "tools / 'wix.exe'" in code and 'if results[0] != results[1]' in code
    util = 'build.digest(util) != build.UTIL' in code
    assert util == ('wixtoolset.util.wixext' in wf) == ('artifacts/util.nupkg' in wf)
    assert util == (number <= 13)
    if util:
        assert "UTIL = '19166934d5bcb47857869e943bc55822955d95a0cac17c9dd9956a4705335b3b'" in base
        assert rev not in prep and "'-ext'" in code
    else:
        assert 'process_guard.compile_guard' in code
    action = 'Util' if util else 'guard'
    counts[action] += 1
    print(run, rev, action, 'disc' if rev in prep else '-')
assert counts == {'Util': 13, 'guard': 68}
PY
wc -l "$report"
sha256sum "$report"
```

### Check runs and attempts

The [workflow API](https://api.github.com/repos/VoltKraft/immich-folder-watch/actions/workflows/451194455/runs?branch=rewrite%2Frust&per_page=100)
reported `run_attempt = 1` for all 84 runs at review. Of the 81 vendor
runs, 24 came from pushes and 57 from manual dispatches. Later reruns
can change that result. Check the original actor's authority and the
entity represented for both triggers. Do not equate the GitHub account
with the responsible client or organization.

All 162 Windows link logs showed the versioned download command, the
candidate builder, the matching payload and linked archive names, and
a SHA-256 for the upload. The first and last command lines appear at
[December 12 14:48:54](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48986273868/job/150674508701)
and [December 19 13:21:03](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50489928554/job/155796103479)
UTC in 2026. Use these times to locate the relevant agreements. A
logged command time is only an approximation of the request time.
All 146 upload digests in the 73 historical checksum lists matched.
For the other 16, the GitHub artifact metadata matched the upload
digests, branch and revision. This check did not retrieve the binaries.

To repeat the attempt check, use `curl` and `jq` after the Git check
above in the same shell. The public endpoint returns up to 100 runs per
page. If earlier runs have moved to later pages, collect all pages before
filtering. Investigate changed attempts or missing records privately.

```bash
url='https://api.github.com/repos/VoltKraft/immich-folder-watch/actions/workflows/451194455/runs?branch=rewrite%2Frust&per_page=100'
attempts=$(mktemp)
curl -fsSL "$url" | jq -er '
  [.workflow_runs[] | select(.run_number <= 84)] | sort_by(.run_number)
  | if map(.run_number) == [range(1;85)] and
       all(.[]; .run_attempt == 1 and .head_branch == "rewrite/rust"
         and .workflow_id == 451194455 and .path == ".github/workflows/rust-candidate-windows.yaml")
    then .[] | [.run_number,.id,.head_sha,.run_attempt,.event,.run_started_at,.conclusion]
         | map(tostring) | join(" ")
    else error("Review run coverage and attempts") end' > "$attempts"
cmp <(head -81 "$attempts" | cut -d' ' -f2-3) <(cut -d' ' -f1-2 "$report")
sha256sum "$attempts"
```

The private review includes four space-separated text files. Check
their SHA-256 values with `sha256sum`. The Git check reproduces `ledger`.
The command above reproduces `attempts`. For `jobs`, use the latest
[workflow jobs](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run)
in run number order. Keep the run number, ID, revision and conclusion,
then each job ID and conclusion joined with `/` for link x64, link ARM64,
inventory x64 and inventory ARM64. For `links` use the Windows job logs
in run order, ARM64 before x64. Keep the run number, ID, revision,
architecture, job ID, UTC time through seconds from the first NuGet
`Invoke-WebRequest` line and the lowercase upload digest. The historical
logs and artifacts expire separately.

| File | Rows | SHA-256 |
| --- | ---: | --- |
| `ledger` | 81 | `14fb1282d0d38735f7819ce8e0597e1a35f17dbbacf34ebc9c0fce98dd0a025d` |
| `attempts` | 84 | `4b6c00ee7c6cd92eecf4d29d785ccfe2dcd3fd32a57794caefdfab274030cbba` |
| `jobs` | 84 | `68daaf280bee30263d83e9480b70a0d38ac4e1bc18dd219a89e2e951a1dd8971` |
| `links` | 162 | `022c9fbf3c2d52ac72bb9d5fa47eb57f956ee73bb6b4b99b2bcd5931dc4690a0` |

### Compare retained receipts

For `07e3a7ef` the original linker and installer archives also matched
on both `build.json` files. Both receipts identify the SDK digest above.
Both builder digests match the original Git blobs. To repeat, use the
[four relevant ZIPs and extracted installer directories](candidate-07e3a7ef-parity.md#prepare-the-private-inputs),
`jq`, `unzip` and the [pinned source TAR](wix-license-07e3a7ef.md#offline-sdk-and-source-check)
in `sources`. Omit the vendor SDK. Expect the same source-only comparison
digest as the earlier review and the following receipt hashes.

| Target | build.json SHA-256 |
| --- | --- |
| x64 | `f9987590242847dafd3419227e8911b7b86f7685d88f2ad899ec874589ee0f09` |
| ARM64 | `6f657877a9a3320a2e685d339f81abf510dd8cbf0ab69d0c943e0219a2c9d930` |

```bash
set -euo pipefail
rev=07e3a7efc245916cccf2236985b6cb91d56fd93c
area="artifacts/rust/prototype/$rev/cloud-1219"
qa=tools/rust-qa/prototype/msi
python3 -IB "$qa/wix_license.py" "$area/archives" "$sources" | sha256sum
list="$PWD/docs/rust/candidate-07e3a7ef.sha256"
(cd "$area/archives" && grep -E '  (windows-linked|private-rust-msi)-' "$list" | sha256sum --strict -c -)
for arch in x64 arm64; do
  final=private-rust-msi-$arch
  if [[ "$arch" = arm64 ]]; then final+=-experimental; fi
  for stage in "windows-linked-$arch" "$final"; do
    unzip -p "$area/archives/$stage-$rev.zip" build.json | cmp - "$area/$final/build.json"
  done
  sha256sum "$area/$final/build.json"
  for pair in build:baseBuilderSha256 candidate:builderSha256; do
    expected=$(jq -er ".${pair#*:}" "$area/$final/build.json")
    git show "$rev:$qa/${pair%:*}.py" | sha256sum | grep -Fx "$expected  -"
  done
done
```

## Private decision record

1. Group the records by responsible organization or individual, client
   where relevant, actual dates and purpose. Distinguish vendor package
   access, cached reuse, local copies, client delivery and use of the
   installed application. Keep a private evidence reference for each.
2. Apply the [WiX 6 decision table and guidance](wix-license-07e3a7ef.md#resolving-the-operator-question)
   for each period. Identify direct or indirect revenue and any existing
   support or maintenance coverage. WiX 6 sets no monetary threshold.
   Where coverage is uncertain, obtain written clarification about the
   particular past use. Record the basis or unresolved gap privately.
   Keep names, contracts and financial evidence out of the repository.
3. For future builds retain the [independent compilation evidence](wix-sdk-build.md)
   and verify all stages including the inventory and offline paths.
   [Section 4](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt#L38-L49)
   permits independent compilation under the source license. The
   presence of a copied agreement in a source tree does not identify
   the compiler's origin. Recheck [Microsoft inputs](wix-microsoft.md)
   separately. Avoid replaying an old vendor download just to document it.

No payment, acceptance, contact with maintainers or account check took
place in this review. A decision about the actual operator still requires
private facts outside the repository.
