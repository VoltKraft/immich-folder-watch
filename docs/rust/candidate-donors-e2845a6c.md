# Recovering source inputs for six incomplete Windows runs

**The 486 external source inputs can be reused privately for all six
revisions.** The [28 historical listings](candidate-access-e2845a6c.md#intermediate-program-archives)
came from failed runs without a separate x64 source listing. Compare
them with the preceding and following listed kits, retaining the exact
Git checkout for each failed build. Never substitute a later build,
project pack, notices, vendor tree or compiler receipt. The source
comparison establishes neither recipient access nor binary equivalence.
The [offline recovery](candidate-recovery-e2845a6c.md) repeated the
source, dependency and notice checks in each original checkout.

On December 21, 2026 at 01:04 UTC the GitHub API still returned all
74 listings for these six runs and the four preferred kits' runs.
IDs, names, sizes, digests, creation and expiry times and expiry flags
matched the private inventory. The 28 entries for the six failed runs
had scheduled expiries from January 2 at 20:12:31 UTC through January 3
at 19:10:38 UTC, 2027. These times say nothing about actual downloads.
Use the [original inventory procedure](candidate-access-e2845a6c.md#repeat-the-inventory)
for any new observations and keep the original snapshot.

## Adjacent archives and tracked changes

The next listed kit gives the smaller tracked difference in each pair.
The table counts all changed, added and deleted paths, including tests
and documentation. All six preferred pairs match
throughout `rust/`, the seven lockfiles and the checked pins.
The report records changes from each of the two donors to its target.

| Failed run and revision | Listings | Preceding kit / changed paths | Preferred kit / changed paths |
| --- | ---: | --- | --- |
| 82 `63e61fd1` | 5 | 81 / 293 | 84 `0caf8165` / 13 |
| 83 `2f369c87` | 6 | 81 / 296 | 84 `0caf8165` / 8 |
| 85 `e21ffcf5` | 8 | 84 / 113 | 87 `af03720d` / 9 |
| 86 `df6299b1` | 3 | 84 / 113 | 87 `af03720d` / 6 |
| 90 `c8d37c87` | 3 | 89 / 108 | 91 `6860e960` / 6 |
| 92 `162a2286` | 3 | 91 / 161 | 93 `e2845a6c` / 6 |

- **82 and 83.** Run 84 adds LF rules for `kit-keysym.rs` and
  `kit_samples.py` in `.gitattributes`, the native receipt checkout test
  and guard-aware archive checks in `offline/windows/candidate_inputs.py`.
  Run 82 also predates `msi/private_receipts.py`, a recipe digest in
  `offline/notice_inventory.py` and extra pre-package and credit checks.
  Verify original checkout bytes and [host rights](microsoft-operator-e2845a6c.md).
- **85 and 86.** Run 85 lacks the fixed source root in `gnullvm.py`
  and its corresponding argument in `offline/windows/gnullvm_build.sh`.
  Run 86 lacks the `packaging/flatpak/icons` copy in `gnullvm.py`.
  Both require their own staging and path evidence. Run 84 already
  contains matching external source bytes but lacks the LLVM-MinGW
  input manifest and has a different starter.
- **90 and 92.** The next revisions change `offline/notice_inventory.py`
  and its tests to recognize, respectively, the pre-bind WiX and revised
  SPDX recipes. Their Windows candidate workflow changes only the run name.
  The preceding runs differ in the Linux Flatpak upgrade code, among
  other changes. Run 92 also needs its own support build and named imports.

## Which files can be shared

The [reader](../../tools/rust-qa/prototype/offline/candidate_donors.py)
verifies the six nested ZIPs by size and SHA-256 against the December 20
inventory, then hashes the TAR's `inputs/` files without extraction.
Runs 84, 87, 89, 91 and 93 had identical paths and bytes. Each matched
the six target revisions' expected files. The cache contains 472 registry
crates, 13 GUI and font inputs and one `hyper-util` archive. Registry
pins come from the worker workspace, desktop, GUI and YAML locks. The
Notebook, combined-profile and starter locks required no additional
registry files. Eleven [reviewed projections](cargo-regular-2.md) replace
their upstream crate bytes after checking the original lock digests.

Run 81 had 489 files. It still used the eleven upstream archives and
included `zbus-lockstep`, `zbus-lockstep-macros` and `zbus_xml`. Keep
that historical cache separate. No reacquisition of the 486 source
files was needed. This comparison covers the original acquisition
inputs, including [base64](base64-projection-e2845a6c.md). Do not
redistribute the unfiltered cache.

Obtain or verify the pinned Rust host and target components, any required
[LLVM-MinGW inputs](windows-gnullvm.md), authorized Microsoft tools and
[WiX inputs](wix-operator-e2845a6c.md) separately for each applicable
program. The Windows recipes pin the same WiX source TAR, independently
of these cache files. Verify architecture-specific inputs, build
commands, actual programs and notices against each historical delivery.
No binary rebuild, ARM64 replay, license clearance or actual download
test was performed here. These revisions remain excluded from acceptance.

## Reproduce the comparison

After the [inventory replay](candidate-access-e2845a6c.md#private-evidence-archive),
keep `review` and set `transfers` to the directory containing the private
[QA transfers](candidate-artifacts.md) named `IFW-<prefix>-private-qa.zip`
for `07e3a7ef`, `0caf8165`, `af03720d`, `35097ab0`, `6860e960` and
`e2845a6c`. Use Bash, Python 3.11+, Git with `--no-lazy-fetch` and full
local history. Allow 1 GiB of RAM and a new private report path. The
reader does not fetch files, extract programs or modify the transfers.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
python3 -IB "$qa/test_candidate_donors.py"
python3 -IB "$qa/candidate_donors.py" "$review/candidate-access.json" "$transfers" "$review/donors.json"
echo "8bcb78330082df48a599d659bc95b5c984cb87ca77d6fdcbb98c159fe0037a08  $review/donors.json" | sha256sum --strict -c -
git diff --name-status --no-renames 0caf8165 63e61fd1
```

Both Python 3.12 and 3.13 passed all five synthetic tests and reproduced
the report for six donors and 28 original listings. Repeat the last
command with each preferred donor and failed revision, in that order.
Use `comparisons[].profiles[].changedPaths` for the full tracked file
lists and `cacheDelta` and `pinDelta` for the two separate comparisons.

## Recover the exact tracked sources separately

Use the verified `donors.json` and the observer checkout above. Set
`TMPDIR` to an empty private directory with 512 MiB free. Use a clean
Git environment without alternates. This repeat uses the standard
[one-commit packer](../../tools/rust-qa/prototype/offline/kit.py).
It creates six separate temporary bare repositories, one at a time,
without changing the observer checkout. No code from the packs runs.

```bash
set -euo pipefail
umask 077
export GIT_NO_REPLACE_OBJECTS=1 GIT_NO_LAZY_FETCH=1
echo "8bcb78330082df48a599d659bc95b5c984cb87ca77d6fdcbb98c159fe0037a08  $review/donors.json" | sha256sum --strict -c -
python3 -IB - "$review/donors.json" <<'PY'
import hashlib, json, runpy, subprocess, sys, tempfile
from pathlib import Path
pack = runpy.run_path('tools/rust-qa/prototype/offline/kit.py')['git_objects']
for entry in json.loads(Path(sys.argv[1]).read_bytes())['comparisons']:
    rev = entry['revision']
    with tempfile.TemporaryDirectory() as work:
        area = Path(work)
        pack(area, rev)
        db = area / 'objects.git'
        subprocess.run(['git', 'init', '--bare', '--quiet', '--template=', db], check=True)
        (db / 'shallow').write_text(rev + '\n', encoding='ascii')
        def git(*args, **kwargs):
            return subprocess.check_output(['git', '-C', db, *args], **kwargs)
        with (area / 'project.pack').open('rb') as stream:
            git('index-pack', '--stdin', stdin=stream)
        git('update-ref', '--no-deref', 'HEAD', rev)
        git('fsck', '--strict', '--no-reflogs')
        assert git('rev-list', '--all').decode().splitlines() == [rev]
        for name, expected in entry['pins'].items():
            data = git('cat-file', 'blob', rev + ':' + name)
            assert hashlib.sha256(data).hexdigest() == expected
        print(entry['number'], rev, git('rev-parse', 'HEAD^{tree}').decode().strip(),
              len(git('ls-tree', '-rz', '--name-only', 'HEAD').split(b'\0')) - 1,
              len(entry['pins']), flush=True)
PY
```

All six strict object checks passed on Linux with Python 3.12. The
five columns give the run, commit, tree, tracked file count and checked
pin file count. Counts in run order were 3,121, 3,123, 3,162, 3,162,
3,237 and 3,315. Runs 82 and 83 each had 13 pin files. The other
four had 14 each. SHA-256 over just the six space-separated rows,
each with a final LF, was
`7a3bb583447f39a80a9c2b90f0ca2daf5b6b588125f35eb4528688a90393d23e`.

These packs restore the original tracked files, including project
fixtures that still need review before any offer. Keep the ID of each
separately listed program with the matching commit and build record.
The packs omit earlier history. For MSI versioning preserve the
actual build number and product identifiers as in the
[installer history control](windows-recipient-e2845a6c.md#installer-history-control).
No installer was regenerated from these six commits.
