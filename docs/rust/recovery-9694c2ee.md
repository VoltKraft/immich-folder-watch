# Recovery and recipient checks at 9694c2ee

**New packages required.** Neither x64 system has accepted the corrected
product. Use `9694c2eead9b60617d5c173dcde8e5d5a954a7ba` or a reviewed
descendant containing both fixes. The old [e2845a6c files](candidate-artifacts.md#named-imports-at-e2845a6c)
use the same affected code as `a78367a2`. Retain the originals
and `6860e960` for isolated historical and upgrade tests. Exclude
`56a25007` from every trial.

## Two data integrity regressions

* With one byte missing from the last committed SQLite WAL frame, the
  original SHM index still identified the newer account clock. SQLite
  could discard that commit and let recovery seal the older value.
  On the private writer, account reads and Linux source rebind, check
  the two SHM headers and stream the frames through the indexed commit
  before opening SQLite. Check page sizes, salts, cumulative checksums,
  database size and file identity. Stop on inconsistent evidence. This
  check needs the paired index. It cannot infer an absent commit from
  an older consistent pair. Keep other SQLite connections in this
  process closed during this check because closing a raw descriptor
  can release POSIX locks.
* A pending `uploadNew` file admitted at restart could be replaced
  during the live watch with the same length and modification time.
  The old logic treated the replacement like an offline edit and lost
  the pending upload. Require the exact saved identity at the initial
  inventory. Once admitted, the new version must settle again before
  transfer, including when another upload occupies the worker or the
  watch stops again. A replacement made while stopped stays local.

On Linux x64 use a clean checkout with [Cloud prerequisites](codex-cloud.md),
pinned Rust 1.100.0 and prepared offline sources. Use a private guest
with loopback, disposable HOME and a short TMPDIR on tmpfs with several
GiB free. Use only synthetic media. From the repository root run

```bash
set -euo pipefail
umask 077
unset PYTHONOPTIMIZE
revision=$(git rev-parse HEAD)
git merge-base --is-ancestor 9694c2eead9b60617d5c173dcde8e5d5a954a7ba "$revision"
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
out=$(mktemp -d)
export CARGO_TARGET_DIR="$out/target" CARGO_BUILD_JOBS=2 CARGO_INCREMENTAL=0
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
(
  cd rust
  cargo test --frozen -p ifw-persistence --test stopped_wal
  cargo test --frozen -p immich-folder-watch --lib resumed_upload -- --test-threads=1
  cargo build --frozen -p immich-folder-watch --bin immich-folder-watch-worker
)
qa=tools/rust-qa/prototype
worker="$CARGO_TARGET_DIR/debug/immich-folder-watch-worker"
sha256sum "$worker"
for name in upload_new_stop upload_new_final_inventory settings_races; do
  python3 -IB "$qa/$name.py" "$worker" >"$out/$name.json"
done
python3 -IB "$qa/editor_stop_boundary.py" "$worker" --revision "$revision" >"$out/stop.json"
mkdir "$out/development"
cp "$worker" "$out/development/"
printf '%s\n' "$revision" >"$out/development/REVISION.txt"
python3 -B "$qa/editor_disconnect.py" "$out/development/immich-folder-watch-worker" >"$out/disconnect.json"
```

Expect seven stopped database tests. After the December 22 upload fix
expect seven resume tests on Linux and five on Windows. On Linux,
rename one root during the server reply and edit the file through the
detached directory. Check that the watcher reports the error and still
saves the other source's transfer. In the other Linux test, edit the
open upload while the server replies. Compare the next
scan, Stop, and reopening without a final inventory after an in-place
edit, atomic rename, size change or album refusal. Only the current
bytes may receive the new mapping. On both targets exhaust the retry
budget and check an unchanged failure, then a same-size, same-time
replacement with and without a Stop. The offline control stays local.

Earlier revisions have four replacement regressions
from `dd4b966d` and three at the original recovery commit. In
[run 50916551114](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50916551114)
at `40b6e47b` the Linux x64 and Windows ARM64 jobs both reported one
completed transfer and two pending checks. The old test assumed the
baseline file had already been checked. Both files had equal timestamps,
so their order depended on directory enumeration. A changed candidate
pauses the remaining batch, including any later baseline check.

The two ordered cases now require one or two pending checks respectively,
exactly one journal entry in both cases and zero pending checks after
the upload resumes. The baseline file must never be uploaded. Only
the new live bytes may follow the gate upload. On Linux the old assertion
failed in the later-baseline control. All four corrected cases passed
on 21 consecutive runs. Only the test changed. The separate ARM64
[assessment job](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50916551192/job/157174473057)
had no runner, steps, logs or annotations available. Its cause is unknown.
Native execution of the corrected tests on Windows remains unverified.

Truncation, page, header and index damage must each refuse twice without
changing the database family or creating a backup. A valid TRUNCATE
checkpoint and an incomplete tail beyond the commit must reopen. Check
one upload of the admitted replacement and none of an offline replacement.
The Linux development worker passed normal stop, final inventory, settings
races, [four pipe cases and the blocked report](../../tools/rust-qa/prototype/editor-disconnect.md).
The revision file above labels a development copy only.

For the additional Linux upgrade check set `controls` to a private
directory with the verified extracted x64 portable packages under their
short revisions. Check each original ZIP against its own [first](candidate-e2845a6c.sha256)
or [second](candidate-6860e960.sha256) manifest, the internal SHA256SUMS
and REVISION.txt before execution. Continue in the same shell.

```bash
for old in e2845a6c 6860e960; do
  test "$(cat "$controls/$old/REVISION.txt")" = "$(git rev-parse "$old")"
  python3 -IB "$qa/upload_new_stop.py" "$worker" \
    --reorder-from "$controls/$old/immich-folder-watch-worker" >"$out/$old.json"
done
```

Both resumed with the extension order reversed. Check the saved queue,
accepted mappings and subsequent idle scan. Repeat against new packages
with the actual packaged revision files.

## Source and redistribution checks

Use the [single-commit instructions](windows-project-recovery.md) in
a new private Debian 13 x64 guest. In the first block set `REVISION` to
`9694c2eead9b60617d5c173dcde8e5d5a954a7ba`. Use the same revision for
the six-file delivery, import comparison and compiler trial. The tree
was `d225bc222a698f66e2db82bee492e17b4a38314d`. Compare the pack and
manifest against this rehearsal only. Keep the actual service records
and original downloads separately.

```bash
(cd "$PROJECT" && sha256sum --strict -c SHA256SUMS)
sha256sum "$PROJECT/project.pack" "$PROJECT/SHA256SUMS"
```

The local pack hashed to `5046bc0ffd1cd00fa96953e5f7f34e734029a2ff75b7af737bb0a92015b95bfd`
and SHA256SUMS to `875619a57036fd28e45e04b6754151bf0f141eb139fc14709e532481a70c9ca6`.
The guest obtained 485 public inputs and the patch from the supplied
commit. The disconnected reconstruction verified 486 inputs and 14
changes. The reduced archive hashed to
`bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a`.

[Compare Microsoft and WiX inputs](windows-project-recovery.md#verify-the-microsoft-and-wix-inputs)
in the separate observer environment. Python 3.13 with the reviewed
registry and 3.12 with eight previously downloaded crates produced
identical `terms.json` with SHA-256
`e887e573bf516b0f23f30728f98e4fa3d4e408f7186386380598bd81e0cd5b3f`.
The eight windows-rs import libraries and both grants matched upstream.
The MS-RL matched WiX 6.0.2. None of the 3,660 project paths contained
a complete standalone match for the four Merge DLLs or two validation
databases. Keep the original TAR separate. This does not classify
partial copies, nested archives, previous SDK usage or compiler rights.

## Windows x64 compiler results

Follow the [disconnected compiler procedure](windows-project-recovery.md#rebuild-two-windows-x64-applications)
using this revision and the pinned Rust host, LLVM-MinGW and target
standard library. Keep memory available for one build at a time. The
first desktop compilation was killed under memory pressure. A fresh
acquisition and separate retry succeeded. The guest verified 472
registry archives with zero additional downloads, built both programs
and verified their relinks. Compare the four digests below in place
of those for `95cd12f8`.

```bash
(cd "$work/out/pair" && sha256sum --strict -c - <<'SUMS'
70aa989d168ebe1bec455ea1e5cd36a9a404649f3627c93a096cc5ec942f2a41  prototype-desktop/compiler.json
4e2d2ff7d3421dc2a05273a7ad0822fa5b8b82d6d9929984fce9ce73addc513f  prototype-desktop/immich-folder-watch.exe
138f6d84363f062f0f9cc66056ec7187978828d833ca24f27ff6b7efc50db68f  prototype-worker/build.json
f3bf61be1f90f2c152c97b5ad8726c5e1aa9ad60f8579bcb2904cfc937d715d0  prototype-worker/immich-folder-watch-worker.exe
SUMS
)
```

These are local rehearsal hashes. The compiler trial used a temporary
guest output directory. No Windows program ran and no new installer
was bound. The guest had no previous checkout or service credentials
for acquisition. The operator supplied the project and pinned tools.

## Additional disconnected comparisons

Use the [ordinary Linux archive and relink procedure](linux-recovery-9694c2ee.md)
with observer `af6eac54`. It covers the Debian x64 release-profile
worker, portable notices, reimported Flatpak and modified GUI programs.
Repeat the [two MSVC notice builds](notebook-downloads.md#restore-both-standalone-msvc-notice-archives)
and [WiX source comparison](wix-candidate-rebuild.md#recheck-at-the-recovery-commit)
in separate guests. All three used the same six-file project. Keep the
earlier development worker and private compiler trials separate.

## Restore the updated readers without an overlay

Repeat the [early project simulation](windows-project-recovery.md#check-the-initial-download)
at `dd4b966dc779fc7a01cbcdc6369f12c4fe8c9481` in a clean guest. The
local project pack had SHA-256
`a41df81a5fc11adef88543d9fb388fec0cdf18b9457763acef70c2f6b2712302`
and its `SHA256SUMS` had SHA-256
`1a1976a3376c69669edc192bfa804156f615b7cfe79029015857ad2a02141c48`.
The [operator comparison](windows-project-recovery.md#verify-the-microsoft-and-wix-inputs)
matched the eight windows-rs libraries and two license texts and
verified the WiX MS-RL. The six complete Microsoft Merge or validation
files still had no exact match among 3,668 project paths. Keep the
upstream TAR and the operator evidence outside the recipient guest.

Use the [packaged restoration](../../tools/rust-qa/prototype/offline/candidate-project.md#restore-one-project-tree)
including fetch. Disconnect, then run in that checkout.

```bash
qa=tools/rust-qa/prototype/offline
python3.13 -IB "$qa/candidate_linux.py" "$REVISION" "$PROJECT" \
    "$work/downloads" "$work/originals.tar"
python3.13 -IB "$qa/candidate_project.py" verify "$PROJECT" "$work/downloads"
```

Both 486-input variants matched their original digests. Expect
`c5e800dadb27feb61e48badde65ef1d8441dc6504a060b18b9bcea1324728a8b`
for the regular Linux TAR and
`bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a`
for the separate 14-change trial. Two additional single-commit trees
reproduced the [desktop and Notebook notice archives](notebook-downloads.md#restore-both-standalone-msvc-notice-archives)
from the same downloads with their own scripts. Skip the observer
copy step on this revision. Both ZIPs and all 1,828 indexed hashes
counted across the two archives matched. The program and WiX compiler
results above remain specific to `9694c2ee`.

## Outstanding operator and recipient evidence

The [December 25 decision](../project.md#external-recipient-test) removed
the external recipient trial. Step 5 retains the local reconstruction.
Check recipient access for actual transfers under step 3. The repository
was public on December 21, 2026. Preserve the private visibility guards in
the [Windows](../../.github/workflows/rust-candidate-windows.yaml)
and [Linux jobs](../../.github/workflows/rust-candidate-linux.yaml).

1. Reconcile [each actual copy](operator-inventory.md) against the
   service history. Include failed jobs, media and the earlier
   [separate Windows transport programs](operator-inventory.md#nine-more-transport-programs).
   For Microsoft retain host, account, tool version, original terms,
   build rights and applicable runtime or redistribution grant per
   machine and file. Check [test programs](microsoft-operator-e2845a6c.md#windows-test-files)
   separately from LLVM-MinGW product imports. Do not infer permission
   to supply a runtime, compiler, Windows image or SDK from an import.
2. Keep [proof for WiX 6](wix-operator-e2845a6c.md#evidence-only-the-operator-can-supply)
   by user, date, revenue basis and project for earlier vendor binaries,
   SDK and Util. Independent compilation of the modified SDK for the
   historical pair does not resolve past use. Supply the actual source
   of distributed WiX code under MS-RL with complete terms and credits.
   Assess the modified generator and installation scripts separately
   as [Corresponding Source](wix-operator-e2845a6c.md#two-different-source-obligations).
3. For each authorized transfer verify the [source route](source-duties-e2845a6c.md#check-the-route-available-to-the-recipient)
   throughout access. Check equivalent download permissions at no
   additional charge, clear source directions, matching AGPL text,
   editable dependencies, changes, generators, scripts, notices,
   installation and relinking inputs. Record missing access, affected
   dates, corrections and evidence privately. A current Git URL or
   successful operator build cannot establish past access.
4. For the next authorized private builds obtain [both raw listings](candidate-access-e2845a6c.md#retention-for-new-candidate-runs),
   the exact revision and 23 original downloads. Compare the early
   project and all source windows before testing any package. Use the
   [new receipt procedure](candidate-project-receipts.md#verify-a-new-private-candidate)
   with `--notebook-report "$area/notebooks.json"`. Require four
   verified packs, both Notebook records, new MSI assessments and
   the same full commit for both MSI and both Flatpak builds. ARM64
   remains experimental and requires successful packages only.
5. Use authorized local tools in a clean environment without the
   original build cache. Preserve originals,
   acquisition records and failed attempts. Repeat the disconnected
   [Windows rebuild](windows-project-recovery.md#rebuild-two-windows-x64-applications),
   [native WiX binding](candidate-project-receipts.md#disconnected-windows-x64-binding)
   and [Linux build and relink](linux-recipient-e2845a6c.md).
   [Compare the five x64 files](recipient-outputs.md) against the
   verified originals. Rebuild the portable ZIP with the
   current starter source before comparing MSI outputs.
   Preserve the source build evidence. Keep any existing `recipient.json`
   with its original trial. Local checks cannot establish third-party access.
   The [historical observer](recipient-record-e2845a6c.md) pins
   `e2845a6c` and cannot certify a new revision.
   Verify actual edits and installation, then independently compare
   the logs and hashes. Recreate revision-bound inputs
   and pins before using any historical recipe.
6. On a licensed disposable [Windows x64 VM](candidate-checks.md#current-windows-procedure)
   and [GNOME x64 Wayland account](candidate-checks.md#native-and-installed-gnome-checks)
   repeat the linked commands with new verified product records.
   Keep the signed .NET oracle separate. Require successful fresh
   install, upgrade, repair, rollback, removal, installed notices,
   Job Notebook coexistence, native file identity, editor disconnect,
   login, tray, accessibility and portal checks as applicable. Include
   [both desktop comparisons](candidate-checks.md#both-x64-desktops).
   Use isolated profiles, synthetic media and the private Immich 3.4.2
   fixture. Record failures and repeat the [acceptance matrix](acceptance.md)
   against the actual replacement products.
