# Optional worker and upgrade controls for Windows x64 at e2845a6c

**Windows execution is pending.** Use the [six-tool comparison](windows-vm-tools-e2845a6c.md)
in a fresh licensed offline Windows Server 2025 x64 VM. The
[worker observer](../../tools/rust-qa/prototype/offline/windows/vm_worker.py)
requires the unmodified private LLVM-MinGW builds. The prototype
worker differs from the installed worker. The upgrade client has no
bound MSI. Neither may replace an original candidate input.

## Run on a disposable standard account

Use the console of `IFW-QA25` as `ifw-test` without elevation, local
NTFS, a short private temporary root, native x64 Python 3.13 with
SQLite, PowerShell and loopback. Keep the network disconnected and
use only generated profiles and media. Work from the current observer
root with LF line endings. Use the same observer commit for replay.
Keep assertions enabled. Set `$archive` to the verified private six-tool
ZIP, `$product` to the original e2845a6c source root or its filtered
reconstruction and `$output` to a new private directory below the
test user's profile.

```powershell
$ErrorActionPreference = 'Stop'
$w = 'tools/rust-qa/prototype/offline/windows'
py -3.13 -IB -m unittest discover -s $w -p test_vm_worker.py
if ($LASTEXITCODE) { throw 'Worker observer tests failed' }
py -3.13 -IB "$w/vm_guest.py" check $archive $product
if ($LASTEXITCODE) { throw 'Wrong VM inputs' }
py -3.13 -IB "$w/vm_guest.py" run $archive $product $output --suite worker --disposable-windows-user
if ($LASTEXITCODE) { throw 'Worker trial failed' }
py -3.13 -IB "$w/vm_guest.py" verify $archive $product $output --suite worker
if ($LASTEXITCODE) { throw 'Worker replay failed' }
```

Preserve `result.json` and `worker/worker.json` together with the private
input hashes, VM and observer records. Replay on a separate Linux x64
host with the same inputs and output bytes as follows.

```bash
set -euo pipefail
w=tools/rust-qa/prototype/offline/windows
python3.13 -IB "$w/vm_guest.py" verify "$archive" "$product" "$output" --suite worker
```

The expected result has four stop cases, four disconnect cases,
six upgrade refusals and `installed=false`. Missing or changed evidence
prevents an acceptance claim. Revert the guest after preserving the
results.

## What to verify

1. The [upgrade parser](../../rust/apps/immich-folder-watch/src/upgrade/main.rs)
   must reject missing arguments, a relative name, a missing rollback
   target and a property override. Both forms of the absolute inert
   marker path must produce the [LocalSystem refusal](../../rust/apps/immich-folder-watch/src/upgrade/windows.rs).
   All six exits must be 1 with the expected diagnostic. Never retry
   with higher privileges. No valid package is supplied.
2. The [explicit stop cases](../../tools/rust-qa/prototype/upload_new_stop.py)
   publish four files after the first inventory. Check the batch, an
   HTTP 503, same-size replacements while stopped and edits while
   running. Both processes must exit zero in each case. Each eligible
   payload must succeed once. No original baseline, replaced, deleted
   or newly discovered offline file may be uploaded. After restart the
   queue must settle and a later arrival must upload successfully.
3. For each [editor disconnect](../../tools/rust-qa/prototype/editor-disconnect.md#read-the-four-observations)
   require one native watcher and a ping socket close before the held
   upload receives its reply. Check stdin alone, both directions, a
   blocked activity log, then the blocked log with all pipes closed.
   Require exit zero, one durable mapping at exit and exactly one
   further upload across two fresh scans. Preserve the first row and
   the stable second clock.

## Portable evidence and limits

The [ten synthetic tests](../../tools/rust-qa/prototype/offline/windows/test_vm_worker.py)
passed under Python 3.12 and 3.13. In a separate disconnected Linux
Bubblewrap namespace the debug worker with SHA-256
`53d8645a471896d8782418073273a37d5f397e6f16d057b5b6a28de5a0a7c441`
passed the four stop and four disconnect scenarios with generated
media. Both Python versions replayed those eight case records.
The Linux rehearsal used no Windows binary or installer.

The [installed Windows procedure](candidate-e2845a6c.md#windows-x64)
still requires the actual pinned packages, privileged handover,
upgrade, repair and rollback evidence. The separate
[Microsoft review](microsoft-operator-e2845a6c.md#windows-test-files)
and source and notice checks remain open for all affected test copies.
