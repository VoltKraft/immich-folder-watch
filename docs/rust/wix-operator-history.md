# Prior WiX 6.0.2 use by the build operator

**Operator status remains unverified.** Review the entity and actual
activity behind each use of the project's precompiled software under
[OSMF v1.0](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt#L3-L49).
The agreement refers to access **or** use. Include failed builds that
already reached the tool. A later source build leaves earlier use to
be settled separately. Installing the resulting application alone does
not incur a WiX fee.

## Which records to reconcile

This review used local history through `2ca494d9` on `rewrite/rust`.
Dates describe the recorded changes or trials. Verify the actual access
dates from retained records. No new vendor package was requested.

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

### Local copies and analysis

The [disc
builder](https://github.com/VoltKraft/immich-folder-watch/blob/2ca494d9690ead87f2a7639e922d987f0d394b7f/tools/rust-qa/prototype/msi/offline_msi.py#L516-L517)
copied the vendor SDK. The [full archive
check](wix-license-07e3a7ef.md#offline-sdk-and-source-check) previously
inspected that package. Trace the original acquisition, retained media,
caches and any transfers to other parties. Record preparation separately from
guest execution. Verify [source and notice
duties](wix-license-07e3a7ef.md#which-terms-apply) before any transfer.

## Historical workflow inventory

The [candidate catalog](candidate-artifacts.md) identifies 73 distinct
Windows workflow runs with linked and final archive hashes for x64 and
ARM64. This includes the [incomplete control](candidate-artifacts.md#four-upstream-credits-at-2f93e483)
whose missing archive concerned Linux. Four earlier records document
both Windows targets separately at [4137b47b](../status.md#native-build-results-and-repeat-checks-at-4137b47b),
[37792dcd](../status.md#rebuilds-and-independent-review-through-2c57fe62),
[480342ef](https://github.com/VoltKraft/immich-folder-watch/blob/2ca494d9690ead87f2a7639e922d987f0d394b7f/docs/rust/acceptance.md#L1319-L1324)
and [cf96c667](../status.md#private-x64-candidate-at-cf96c667).
The first of those four failed inventory after both links.

All **77 recorded runs** refer to revisions that required the vendor
SDK digest for the link step. Eleven also required Util. The other
66 used the Rust guard. For 43 of those revisions the [offline record](../../tools/rust-qa/prototype/msi/offline-msi.md#archived-inputs)
also lists media or preparation. This historical count includes
`56a25007`, which remains excluded from acceptance.

These counts identify records for follow-up. They cannot establish
download totals, unique users, billable periods or fees. This check
did not retrieve all historical logs or installers. It cannot cover
unrecorded attempts. The number of trigger commits alone would also
miss builds of other changes.

### Repeat from Git

Use Bash, Python 3.11+, GNU coreutils and a full local checkout with the
reviewed revision. Run at the repository root. No restore is required.
The columns give the recorded run ID, revision, action and an optional
offline entry. Expect 77 rows and SHA-256
`e7b1e7cead7926b95271fe5e59164f1a027d496eabdfbdfcdd1c9ffe07830cd1`.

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
offline = read(msi+'offline-msi.md')
prep = set(re.findall(r'^\| `([0-9a-f]{40})` \| 0\.2\.', offline, re.M))
prep.update(git('rev-parse', r).strip() for r in re.findall(r'^### Preparation at ([0-9a-f]{8})', offline, re.M))
assert len(prep) == 43 and prep <= runs.keys()
counts = Counter()
for rev, run in sorted(runs.items(), key=lambda row: row[1]):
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
    if util:
        assert "UTIL = '19166934d5bcb47857869e943bc55822955d95a0cac17c9dd9956a4705335b3b'" in base
        assert rev not in prep and "'-ext'" in code
    else:
        assert 'process_guard.compile_guard' in code
    action = 'Util' if util else 'guard'
    counts[action] += 1
    print(run, rev, action, 'disc' if rev in prep else '-')
assert counts == {'Util': 11, 'guard': 66}
PY
wc -l "$report"
sha256sum "$report"
```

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
