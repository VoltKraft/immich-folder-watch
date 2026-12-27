# Rust development in Codex Cloud

Use one Linux x64 environment for `VoltKraft/immich-folder-watch` on
`rewrite/rust`. The [project brief](../project.md#m-rust-implementation-20261114)
defines the work and the [status](../status.md) records the last verified
results. The shipping .NET application stays on `main`.

From `8a82ffcb` check the [regular 14-change TAR](regular-fixtures.md)
and both compiler trees. Use `3fd136ff` or a reviewed successor for the
corrected notices. Keep the [12-change TAR](regular-base64.md) and its
separate 14-change trial with their original product revisions.

For a Windows recipient rehearsal, [compare the retained documents](wix-candidate-rebuild.md#verify-the-retained-windows-notices)
against authenticated local packages and SDK ranges before compilation.
Keep the reference ZIP and SDK texts outside the project and installer.

Use a disconnected Linux guest with both Compound and Cab support in
7-Zip and msitools for the [installer comparison](candidate-project-receipts.md#check-the-installed-files-against-the-msi).
Use inert installer fixtures only in unit tests with simulated readback.
Run the archived pairs without stubs. The [source and compiler checks](candidate-project-receipts.md#match-the-installer-sources-to-git)
apply to the later pair with generated imports.

Use the [installer source comparison](candidate-project-receipts.md#check-the-retrieved-installer-sources)
with the original project pack, acquisition cache, Microsoft selection
and locally reconstructed WiX texts. Regenerate imports in a separate
guest without the original libraries.

Rehearse the [limited x64 comparison](candidate-project-receipts.md#two-download-windows-x64-reconstruction)
offline with authorized originals. Keep its report separate from the
operator import. The [MSVC map check](notebook-downloads.md#check-native-notebook-startup-objects)
requires the native licensed guest.

Use the [source preparation and two-stage check](candidate-project-receipts.md#check-the-wix-source-directions)
for the edited WiX generator. Repeat the [native object and range checks](msi-decisions-e2845a6c.md#recheck-the-three-payload-files-before-a-new-msi-decision)
in a disconnected Linux guest. Prepare both target archives and
the GUI registry before the header probe. Keep the two portable
assemblies separate from the pending native installer comparison.

For the [delayed upload review](operator-inventory.md#repeat-the-five-sheet-comparison)
preserve every frozen worksheet and compare new listings separately.
[Compare working copies](operator-inventory.md#compare-private-working-copies)
before reviewing private evidence references.
Keep all operator records outside Git. The [Linux rebuild](regular-fixtures.md#linux-x64-build-and-relinking)
uses the candidate source inventory on the matching Ubuntu toolchain.
Distinguish a Debian relink control from the native candidate.

Use the [standalone recovery block](regular-fixtures.md#standalone-linux-source-download)
in a fresh guest. Use separate directories for the candidate and
WiX `verified.json` reports. Run [the Windows file comparison](recipient-outputs.md#compare-windows-imports-and-wix-binary-inputs)
only in an authorized operator environment. In Cloud test the binding
reader with inert fixtures and keep the native VM result pending.

Check [the complete Windows kit and Linux source directions](candidate-project-receipts.md#verify-source-directions-and-the-windows-kit)
before accepting new candidate receipts. Keep product bytes and
observer controls separate. Use the workflow from the product commit
to select the original download format.

Use [the installer DLL procedure](recipient-outputs.md#rebuild-the-two-installer-dlls)
after the portable build. Keep enough free space for both assemblies
on the output filesystem. In Cloud compare the local recipe only.
The SDK and two MSI links still require licensed native Windows.

[Reassemble the portable Windows ZIP and verify the Linux import](recipient-outputs.md)
in separate offline guests. Keep all generated inputs for packaging.
Use `--notebook-report` when rechecking older Linux archives with
the new output reader. An archived original is a readback control.

For [current recipient inputs](recipient-inputs.md) check the Git-only
Microsoft sources and the WiX subset separately. The managed comparison
must reject `--save-private`. Exercise that export only during the
disconnected local Windows x64 procedure.

From `13cff805` check [each WiX mode](recipient-inputs.md#complete-comparison-at-13cff805)
against the trusted tree and project pack. Keep raw reports. Check
the two historical SDK records under their original TAR hash only.
Leave native export and binding unperformed in Cloud.

For a new authorized private Windows run follow the [isolated project recovery](../../tools/rust-qa/prototype/offline/candidate-project.md).
Keep the dependency cache private. A public push must skip the candidate jobs.
Repeat the [two-program trial](windows-project-recovery.md#rebuild-two-windows-x64-applications)
from a new disposable tree. Use the [source receipt procedure](candidate-project-receipts.md)
to check new downloads and reproduce the seven historical comparisons.
Run the [private WiX source trial](wix-candidate-rebuild.md) from a
separate restored tree. Keep the 18 native paths for the Windows VM.

## Start a task in the saved environment

Select **Cloud** and **immich-folder-watch-rust** for a new task. Compare
the clean checkout with the requested revision or the current head of
[draft PR #46](https://github.com/VoltKraft/immich-folder-watch/pull/46)
before editing. From the repository root, verify the restored compiler,
worker and desktop inputs offline.

```bash
git status --short --branch
git rev-parse HEAD
python3 tools/codex-cloud/ifw.py check
python3 tools/codex-cloud/ifw.py --defer-legacy-sockets test
```

The [sandbox exception](#work-in-a-restricted-linux-environment) only
applies when the owner of `/` prevents testing the Unix socket. Report any
deferred cases with the exact revision. For native desktop acceptance,
use the [handoff procedure](#continue-work-and-return-native-checks).

Check [recipient access](candidate-access-e2845a6c.md#limits-on-new-uploads)
before any workflow or transfer. Include indirect workflow triggers
such as `.gitattributes`. Check the [additional program archives](candidate-access-e2845a6c.md#additional-program-and-test-archives).
New candidate and VM input jobs require
private repository visibility. The [two candidate workflows](candidate-access-e2845a6c.md#retention-for-new-candidate-runs)
also require a fresh run ID and the full source retention period.
On a public repository use the retained
inputs for private local checks. Record skipped jobs separately and keep
contract, recipient and access reports outside the repository.

## Portable regression tests

Use the [current handoff](candidate-e2845a6c.md)
and verify the full branch commit against draft PR #46. A saved environment
can still point to an older checkout. Run these checks from the repository
root with Python 3.11 or newer. They use synthetic inputs and need no desktop,
VM, downloaded candidate or previous `artifacts/` directory.

```sh
set -eu
qa=tools/rust-qa/prototype
python3 -IB tools/rust-qa/test_receipt_checkout.py
python3 -IB -m unittest discover -s "$qa/msi" -p test_private_receipts.py
python3 -B "$qa/test_editor_disconnect.py"
python3 -B "$qa/test_editor_stop_boundary.py"
python3 -IB "$qa/shipping-handover/large_history_reference.py"
python3 -IB "$qa/flatpak/installed-logs/test_installed_logs.py"
```

After the full test command builds the debug worker, follow the
[blocked report procedure](../../tools/rust-qa/prototype/editor-disconnect.md#linux-x64-stop-after-a-committed-upload).
Use a private Linux x64 environment with loopback. Keep the revision,
worker digest, exit code and JSON for each attempt. Check all four cases,
including the fully blocked transfer-end event. A sandbox that prevents
observing the blocked write leaves this case pending on native Linux.

To test the Flatpak log viewer protocol without a display, install
`dbus-daemon` and run
`python3 tools/codex-cloud/ifw.py desktop controller::log_portal -- --include-ignored`.
The private bus exercises the directory descriptor, request handle,
success, cancellation and failure. It does not launch a viewer.
The [mock portal](local-04b07ae3.md#local-portable-tests) subscribes to
method calls before it requests the bus name. Keep the assertions on
the received method, interface and descriptor. Bus ownership signals
and method replies also reach unfiltered listeners.

The [history reconstruction](../../tools/rust-qa/prototype/shipping-handover/large-populated.md#independent-history-check)
checks the expected values without opening a database. The native tester
can also compare saved import reports. The log tests check the observer.
Send the [two timed button trials](../../tools/rust-qa/prototype/flatpak/installed-logs/README.md#compare-immediate-and-delayed-open-logs)
back to GNOME with the exact Flatpak revision. Keep both delays explicit.

## Prepare the environment

To rebuild the snapshot, edit the existing private environment. For a first
installation, [create the environment](https://learn.chatgpt.com/docs/environments/cloud-environments#create-and-publish-an-environment)
with the same name and private visibility. Select only the
repository above. If the picker starts from the default branch, select
`rewrite/rust` in setup before running the install command. If the editor
only offers a fixed revision for a non-default branch, pin the full head SHA
of [draft PR #46](https://github.com/VoltKraft/immich-folder-watch/pull/46).
Compare the checkout to the current branch at the start of each task.
Preserve local work and update a clean branch by fast-forward only. Refresh
the pin and rerun setup when changing the tooling or dependency inputs.
Use a clean checkout. Preserve any previous environment and its tasks.

Paste this into the environment setup chat.

> Prepare only VoltKraft/immich-folder-watch on rewrite/rust for Linux x64.
> Read AGENTS.md and docs/rust/codex-cloud.md. Verify the branch and commit.
> Install any missing prerequisites listed in the guide. From the repository
> root run python3 tools/codex-cloud/ifw.py setup and save it as the install
> command. Follow the cloud guide to run the startup checks and build the
> desktop debug executable offline. Report the revision, results,
> binary checksums and git status. No project edits, pushes, PRs or service startup.
> Use public dependencies only. Do not start the implementation goal.

Use Python 3.11 or newer. On Ubuntu the required tools come from
`bash`, `build-essential`, `binutils`, `ca-certificates`, `coreutils`, `curl`,
`git`, `openssl`, `pkg-config`, `python3`, `tar` and `xz-utils`. Use the
environment's package installer for missing packages. Run the project
commands as the task user.

The install command needs HTTPS access to `static.rust-lang.org`,
`static.crates.io`, `raw.githubusercontent.com`, `codeload.github.com`
and `www.unicode.org` for missing originals. Keep certificate verification
enabled. Prefer package manager domains and the additional host
`www.unicode.org` for Unicode 16. Verify the effective network policy
in the editor before setup. No application credentials, repository tokens
in scripts, VPN, VM images, private profiles or notebook caches are needed.

The test suite builds the debug worker. To include a runnable desktop binary
in the snapshot, use the same verified registry and offline compiler settings.
Record both hashes for comparison before rebuilding in a fresh task.

```bash
python3 -B - <<'PY'
import runpy
runner = runpy.run_path("tools/codex-cloud/ifw.py")
runner["gui"](runner["prepare"]("check"), "build")
PY
sha256sum artifacts/rust/codex-cloud/desktop/debug/immich-folder-watch \
  artifacts/rust/codex-cloud/worker/debug/immich-folder-watch-worker
```

Review the setup result and save the environment for future tasks using
**Publish** or **Republish** for an existing environment. Keep the
development environment private. Start a fresh task and repeat `check` to
confirm the restored setup. If a new task lacks the caches, rerun `setup`
in the environment editor. After intentional pin changes, use a fresh
checkout if same-name inputs fail validation. Verify the updated snapshot
in a new task.

## Run checks

Run these commands from the repository root.

```bash
git status --short --branch
git rev-parse HEAD
python3 tools/codex-cloud/ifw.py setup
python3 tools/codex-cloud/ifw.py check
python3 tools/codex-cloud/ifw.py test
```

- `setup` installs the [pinned Rust toolchain](../../rust/toolchain-inputs.json)
  when needed and reconstructs the reviewed worker sources, GUI registry,
  text libraries and fonts. It verifies frozen Cargo resolution. Rerunning
  it reuses verified inputs. Investigate checksum failures before retrying.
- `check` verifies the workspace boundaries and compiles the worker workspace
  and desktop targets with Cargo check.
- `test` checks the same boundaries, runs workspace formatting, Clippy and
  tests, then desktop and Job Notebook tests. It exercises the separate
  native HTTP cases using a process-local test CA and an untrusted connection.
  The debug worker talks to synthetic loopback peers for upload recovery in
  all three folder modes, duplicate prevention after restart and download
  order. It also checks a changed API URL, settings races, blocked media
  paths and edits across [remote trash](../../tools/rust-qa/prototype/README.md#edits-during-remote-trash).
  Allow local sockets and loopback. Successful runs write
  `accepted_clock.json`, `download_order.json`, `settings_races.json`,
  `profile_media.json`, `profile_albums.json` and `trash_edit.json` in the build directory.
  The last test needs file generation support and the download reserve on
  the same filesystem. If the private fixture directory lacks 1 GiB plus
  16 MiB of headroom, the runner reports the deferral. Repeat with
  `TMPDIR` on a supported volume with sufficient free space.
  The Job Notebook bind-mount test requires a private mount namespace and
  stays separate.
- For a shorter test cycle, pass Cargo test options after `worker` or
  `desktop`, for example `python3 tools/codex-cloud/ifw.py worker --lib refused_membership_receipt`
  or `python3 tools/codex-cloud/ifw.py desktop`.

After setup, commands recheck the inputs offline. They use the checkout's
Cargo home and separate build directories under `artifacts/rust/codex-cloud`.
The generated GUI files live under `tools/rust-qa/gui/artifacts`. Leave
all generated files ignored. Test commands use a temporary home and XDG
directories. The default is two build jobs with debug information disabled.
Set `CARGO_BUILD_JOBS` or `CARGO_PROFILE_DEV_DEBUG` to override these defaults.
The worker test binaries default to one test thread after a parallel profile
restart encountered a busy configuration lock. Set `RUST_TEST_THREADS` to
exercise parallel execution explicitly.

The worker's file identity tests need a filesystem with stable generation
information. On OverlayFS the runner uses a private directory on
`/dev/shm` for these fixtures. It keeps large SQLite tests and the download
reserve in the normal temporary directory. If needed, set `TMPDIR` to a short writable path without
spaces on ext4, Btrfs, XFS or a sufficiently large tmpfs. The worker
test launcher accounts for the full legacy socket name, including a
temporary home and nested runtime directory. Linux allows 107 pathname
bytes plus a terminator. If the preferred directory is too long, the
launcher tries `/dev/shm` for the isolated fixture. This leaves compiler
scratch space and the product's path checks unchanged. Run
`python3 -IB tools/tests/test_cloud_fixture.py` to check the fallback.
For TLS failures,
inspect the reported `tls-*` directory locally. Do not share generated keys.

## Work in a restricted Linux environment

If the proxy refuses the Unicode originals, use the worker workspace
independently. Keep the approved source URLs and checksums. These commands
include the TLS and transfer fixtures and omit the desktop and Job Notebook.
Use the first line as the install command for a worker-only environment.

```bash
python3 tools/codex-cloud/ifw.py --worker-only setup
python3 tools/codex-cloud/ifw.py --worker-only check
python3 tools/codex-cloud/ifw.py --worker-only --defer-legacy-sockets test
```

In the setup sandbox, `stat -c %u /` returned 65534 for a task running as
UID 1000. The legacy Unix socket requires every ancestor, including `/`,
to belong to root or the current user. Changing `TMPDIR` cannot fix that.
Only `--defer-legacy-sockets` before `test` allows a partial run in this
case. It names four tests and keeps all four enabled on a trusted root.
The default test run and product checks remain strict. Run the four tests
from the same revision on a native Linux host and record the result separately.

```bash
python3 tools/codex-cloud/ifw.py worker --lib linux_legacy::tests::
```

On merged-`/usr` Linux x64 with unprivileged user namespaces and Bubblewrap,
the [namespace checks](../../tools/codex-cloud/namespace-tests.sh) can also
run in Cloud. Use the exact test binaries from the preceding full build's
`Running unittests` lines for the application library (`immich_folder_watch`,
`src/lib.rs`) and Job Notebook (`job_notebook`, `src/main.rs`). Pass their
absolute paths. Do not select binaries from a previous build.

```bash
bash tools/codex-cloud/namespace-tests.sh "$worker_lib_test" "$job_notebook_test"
```

Optionally pass the extracted Linux x64 worker as a third argument to
exercise native inotify subscriptions on the packaged program. This
runs the Rust side of the [recursive upload comparisons](../../tools/rust-qa/prototype/README.md#in-place-changes-in-a-large-recursive-upload-folder)
in disposable flat and 256- and 1,024-subdirectory trees. It also checks
stop, initial inventory and replacement of a parent directory. Use the
separate signed .NET procedure for comparison with the shipping worker.

Record the binary hashes, four socket results and one mount result.
The helper uses a private root, temporary home and no network. It requests
the kernel's mount syscall for the bind tests because some container
policies deny the newer mount API. A host that blocks user namespace
creation or UID mapping still needs a separate Linux run.

Once the desktop inputs are available, repeat `setup` and `check` without
`--worker-only`, then run `python3 tools/codex-cloud/ifw.py --defer-legacy-sockets test`
in the sandbox. Report which checks ran in each environment.

## Continue work and return native checks

1. Follow [AGENTS.md](../../AGENTS.md) and read the current status before
   editing. A new task has its own files and goal state. Start or resume
   Goal mode only on explicit request. Preserve the selected milestone,
   [prototype priorities](../project.md#first-functional-rust-prototype) and
   [release targets](../project.md#rust-release-targets).
2. Record the base commit, scoped changes, tests and pending checks. Keep
   the existing `rewrite/rust` branch and draft PR #46. A PR from another
   branch can trigger Windows x64 jobs and miss the rewrite's CodeQL checks.
   If direct delivery to this branch is unavailable, return the scoped Git
   diff or commits against the recorded base for review. Avoid a second PR,
   a force push, changes to `main`, tags and releases.
3. Give the native tester the exact committed revision, applicable commands
   from the [prototype guide](../../tools/rust-qa/prototype/README.md),
   required inputs and expected observations. Build both x64 packages from
   that revision. Use a GNOME desktop and the
   [local Windows x64 VM](../../tools/rust-qa/windows-local/README.md).
   Record the package digests and observed results in the
   [acceptance record](acceptance.md). Leave unavailable tests pending and
   continue independent work.

The cloud checks cover source builds and synthetic fixtures. A successful
run leaves native desktop, real isolated Immich, installer, upgrade and
rollback evidence separate. For reference comparisons use the
[full feasibility workflow](../development.md#rust-feasibility-workspace)
with .NET SDK 10.0.401 and runtime 10.0.12. Windows and Linux ARM64 are
experimental and require successful release package builds only.
