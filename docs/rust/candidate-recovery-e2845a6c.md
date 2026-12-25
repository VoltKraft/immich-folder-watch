# Offline source recovery for six Windows runs

Use the [donor comparison](candidate-donors-e2845a6c.md) to identify
the 28 historical entries and the exact six project revisions. The
[recovery helper](../../tools/rust-qa/prototype/offline/candidate_recovery.py)
reconstructs the sources from the original commits and one preserved
Linux x64 input archive. Each revision uses its own scripts and pins.
No Windows installer, executable, source receipt or project pack from
a later revision supplies project files.

## Reproduce privately

Start at the repository root with full local history and clean Git
settings. Keep `review`, `transfers` and the verified `donors.json` from
the [private comparison](candidate-donors-e2845a6c.md#reproduce-the-comparison).
Use new output paths. The tested host was Debian 13 x64 with merged
`/usr`, Bash, Git, patch, Python 3.13, Bubblewrap with user and network
namespaces, and the [pinned Rust 1.100.0 Linux x64 toolchain](../../rust/toolchain-inputs.json)
including Cargo and rustfmt. Allow 3.5 GiB free in the temporary area.
Keep the raw [base64 input](base64-projection-e2845a6c.md) and project
fixtures private.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline
host="$PWD/artifacts/rust/toolchain"
python3.13 -IB tools/rust-qa/check-toolchain.py x86_64-unknown-linux-gnu --rustc "$host/bin/rustc"
python3.13 -IB "$qa/test_candidate_recovery.py"
inputs=("$review/donors.json" "$transfers/IFW-e2845a6c-private-qa.zip" "$host" /dev/shm)
python3.13 -IB "$qa/candidate_recovery.py" "${inputs[@]}" "$review/recovery.json"
python3.13 -IB "$qa/candidate_recovery.py" --applications "${inputs[@]}" "$review/applications.json"
echo "8252f55d65a17728dcd2cd3f3375dafe9fc4001b96fd361683dbfebcf99ae888  $review/recovery.json" | sha256sum --strict -c -
echo "3bdc50c45c9be16cb9ba5e16da6aabe6a4f79a0054ccf1b03a18b9e3b05b9cf5  $review/applications.json" | sha256sum --strict -c -
```

The helper verifies the retained Linux source ZIP and
`candidate/originals.tar` by SHA-256. It checks all 486 paths and file
digests against the Windows cache inventory, mapping only the registry
directory from `cargo-home` to `assessment-cache`. The inputs comprise
472 registry archives, 13 GUI and font inputs and the upstream
`hyper-util` archive. The recipe rejects changed inputs and unexpected
donor reports.

Each run uses a fresh one-commit pack in a separate network namespace
with offline Cargo. The helper checks the detached revision, Git object
integrity, tracked pins, rustc and Cargo before running that revision's
source checks. It fails if tracked files change. Only JSON summaries
leave the temporary directories.

- The default pass prepares the worker, including patched transport,
  for Linux x64 and both Windows MSVC targets. It checks ordinary and
  realtime graphs, the GUI registry and the frozen Job Notebook graph
  against the desktop's reviewed features. It then verifies the notice
  inputs and compares the four combined graphs with the original
  review. The Notebook check also covers both GNU-LLVM targets from run
  85 onwards. Only x64 MSVC was the historical Windows Notebook target.
- The second pass repeats worker and GUI preparation for the four
  revisions with LLVM-MinGW applications. It obtains normal and build
  edges via `cargo tree --frozen` for the worker and desktop on both
  Windows GNU-LLVM targets. On ARM64 the worker uses the full
  `windows_aarch64_gnullvm-0.52.6` source from the GUI registry, following
  the historical `gnullvm_build.sh` override.

## Results on December 21, 2026

All seven synthetic tests passed with Python 3.12 and 3.13. Offline
recovery passed for 82, 83, 85, 86, 90 and 92 with Python 3.13.
The six commit and tree pairs reproduce the
[separate object check](candidate-donors-e2845a6c.md#recover-the-exact-tracked-sources-separately).
The report retains each exact revision and its original archive IDs.

Across all six runs the worker checks authenticated 7,836 files in
181 crates and reconstructed the same patched `hyper-util` tree.
The GUI registry receipt and all 15 combined output hashes matched.
The 20 Notebook checks each reached 162 packages, with matching
source and feature reports for each target across revisions.

The second pass reproduced the same worker and GUI receipts for runs
85, 86, 90 and 92. All 16 application trees matched across those four
runs when compared by program and target. The desktop selected 142
distinct package identities on each architecture. The worker selected
148 on x64 and 150 on ARM64. Both ARM64 trees included
`windows_aarch64_gnullvm` 0.52.6.

## Remaining operator checks

**These checks recover source inputs and dependency graphs only.**
No IFW program was built, relinked, installed or executed. No new download
or access test took place. Retain the association of each archive ID with
its actual delivered bytes, recipients and dates. Verify the exact
[build paths](candidate-donors-e2845a6c.md#adjacent-archives-and-tracked-changes),
[installer history](windows-recipient-e2845a6c.md#installer-history-control),
[Microsoft rights](microsoft-operator-e2845a6c.md), [WiX evidence](wix-operator-e2845a6c.md)
and notice contents separately. The source checks do not prove any
historical source offer, binary match or independent recipient rebuild.
All six failed runs remain excluded from acceptance. ARM64 remains
experimental.
