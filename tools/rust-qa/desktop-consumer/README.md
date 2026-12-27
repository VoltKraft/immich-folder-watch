# Independent desktop consumer

Job Notebook exercises the shared Rust desktop code with its own window, tray
menu, settings, log and background job. It accepts an explicit, existing test
directory. Its files live in the `job-notebook` child directory. Its activation
endpoint derives from the physical identity of that child. A second foreground
launch for the same directory opens the existing notebook.

On reopen, the notebook checks the directory, settings, log and lock file
before taking the writer lock. Linux checks ownership, private permissions
and mount identity. Windows checks the owner and protected access rules on
the directory and the inherited rules on its files. Use an empty test parent
when trying the notebook for the first time.

After checking the original download and executable hashes, run
`chmod u+x ./job-notebook` on Linux if the ZIP lost the executable bit.
Launch `./job-notebook --profile ABSOLUTE_TEST_PARENT` on Linux or
`./job-notebook.exe --profile ABSOLUTE_TEST_PARENT` in Windows PowerShell. Select **Use long
batches**, save and start a job. **Hide window** leaves the job running.
Open the notebook from its tray menu to see the result. A long job computes
the sum of squares from 1 to 40 and records 22140 in `activity.log`.
Quit, restart with the same profile and check the saved selection.
`--background` requests a hidden start when the tray is available.

The [notebook worker](src/worker.rs) processes saves, activity records
and the batch timer outside the GUI. **Save settings** captures the
current checkbox value. The saved label changes after the worker flushes
that value. You can edit the next draft in the meantime. If saving fails,
check the error and retry. A full 16-command queue shows a warning and
refuses new work. **Quit** closes the queue, waits for accepted work and
the last log entry, then releases the profile lock.

The [lifecycle](../../../rust/crates/desktop-lifecycle), [tray](../../../rust/desktop-tray),
[platform log](../../../rust/crates/desktop-platform-log) and
[filesystem](../../../rust/crates/safe-fs) crates are the first-party
dependencies. [graph.py](graph.py) follows Cargo's resolved dependency graph
for the selected target, checks the paths of all local packages and compares
third-party features with the product desktop. The notebook has its own lock
file. Its eframe build uses the same reviewed text sources as the product.

## Native checks

Use the repository's [verified compiler and GUI directory source](../gui/startup/vendor.py).
To build the Linux product and notebook from the same commit, run
`python3 -B tools/rust-qa/prototype/build_linux.py COMMIT --ubuntu --consumer --output DIRECTORY`.
The output includes the portable product archive, the separate `job-notebook`
executable and its `consumer-compiler.json` receipt.
The [Linux](../../../.github/workflows/rust-candidate-linux.yaml) and
[Windows](../../../.github/workflows/rust-candidate-windows.yaml) candidate
jobs also compile the separate x64 programs at the exact package revision.
Use `desktop-consumer-linux-x64-<commit>` or
`desktop-consumer-windows-x64-<commit>` from the same run as the product.
Keep SOURCE.txt and the notices with each copy. The Windows LLVM-MinGW
build includes its own one-commit project pack. For earlier Windows copies
check [the MSVC notice archive](../../../docs/rust/notebook-downloads.md#use-a-clean-project)
against a fresh recipient build. Follow the historical source link while
it works. Keep the matching ZIP and the separately verified digest.

Check the executable hash in the compiler record before restoring executable
permission on a downloaded Linux copy. A native Linux checkout can add
`--consumer` to the [package build](../prototype/flatpak/README.md#native-package-builds).
With that offline Cargo configuration active, run the checks from the repository root.

```sh
cargo build --frozen --manifest-path tools/rust-qa/desktop-consumer/Cargo.toml
cargo test --frozen --manifest-path tools/rust-qa/desktop-consumer/Cargo.toml
python3 -B tools/rust-qa/desktop-consumer/graph.py x86_64-unknown-linux-gnu
python3 -B tools/rust-qa/desktop-consumer/gnome_trial.py \
  --exe "$notebook" --product "$product_editor" --output "$new_directory"
```

The worker tests delay a save across Quit, change the next draft,
retry a failed write and fill the queue while logging is blocked.
They also check that a hidden job finishes without repainting.

The GNOME trial uses a private session bus, GNOME Shell, a test
StatusNotifierWatcher, accessibility controls and the compositor's window events.
The first job runs before the product starts. Check its unmapped window
through completion. Supply the product editor with its sibling worker
to check coexistence after restarting the notebook. A second foreground
launch activates the intended notebook. A new job then runs beside the
product. Check `coexistence.hiddenJob` for start, hide and completion
with sum 22140 and no intervening open. This second check uses the
notebook log and process-specific controls. Wayland object IDs alone
cannot identify a window across two clients. Both tray owners must
survive the job. Reopen through the tray, check the result and saved
setting, then quit the notebook and check the product separately.

### Repeat the Windows compiler check

Use the Linux x64 host, pinned Rust compiler and reviewed GUI and workspace
sources from the [Windows build](../../../.github/workflows/rust-candidate-windows.yaml).
Keep the verified `llvm.tar.xz` and `x86_64.tar.xz` inputs from
`gnullvm.py fetch x64`. Complete the portable x64 build and comparison
first. Run the following in a fresh checkout of its commit with Python
3.13 or later. Use fresh private work and output directories. Leave
`/tmp/ifw-<commit>-x64` free for the build.

```bash
python3 -IB tools/rust-qa/prototype/offline/windows/notebook_build.py \
  "$(git rev-parse HEAD)" "$inputs" "$work" "$portable_zip" "$output"
```

The [driver](../prototype/offline/windows/notebook_build.py) verifies both
product images and their compiler receipts, then compiles Job Notebook
for `x86_64-pc-windows-gnullvm`. It checks actual Cargo units, sources,
features, notices and native objects against the pair and repeats the
final link. Check `compiler.json` against the portable ZIP digest and the
Notebook executable. Retain the complete output including `project/`,
`third-party-notices.zip`, runtime credits and the guide. External inputs
remain separate. This private build establishes neither redistribution
rights nor a successful native trial. Run the program only in the local
Windows x64 VM.

### Historical Windows MSVC builds

For earlier Windows x64 builds, [the native driver](../gui/prototype_build.py)
uses the pinned Rust linker and remaps checkout, vendor and target
directories for both applications. It checks paths, timestamps and debug
records before staging. Keep the [historical receipts and alternative
builds](../../../docs/rust/candidate-source-clocks.md#read-the-original-downloads)
separate. The MSVC target can still require the VC runtime.

For a [local repeat](../../../docs/rust/notebook-downloads.md),
verify the compiler record, then use `private_lld_review` on each
image. Check both file manifests and executable bytes independently
of the process exit code. Keep the original download reader unchanged.
Cargo can include the path of a local dependency outside this workspace
in its metadata. Record any comparison using a fixed Cargo root separately
from the two-path check below.

For historical evidence only, use two clean checkouts of the same program
commit in different short paths on the isolated Windows x64 VM. Use
PowerShell 7, Git Bash, Python 3.13 available as `python` and `python3`,
an authorized Visual Studio C++ toolset and SDK. Allow the pinned toolchain
and GUI source downloads. The compiler runs offline after preparation.

For each checkout from a verified project download, set `PROJECT` to the
absolute Git Bash path of the directory containing `project.pack`,
`REVISION` to the trusted full commit and `dest` to a new private path.
In Git Bash run the following commands. Expect five matching checksums,
one commit and the pinned x64 MSVC Rust toolchain.

```bash
set -euo pipefail
[[ $REVISION =~ ^[a-f0-9]{40}$ ]]
(cd "$PROJECT" && sha256sum --strict -c SHA256SUMS)
cmp "$PROJECT/REVISION.txt" <(printf '%s\n' "$REVISION")
mkdir "$dest"
cd "$dest"
git init -q --template=
printf '%s\n' "$REVISION" > .git/shallow
git index-pack --stdin < "$PROJECT/project.pack"
git -c core.autocrlf=false checkout -q --detach "$REVISION"
git fsck --full --no-dangling
test "$(git rev-list --count HEAD)" = 1
bash tools/rust-qa/install-toolchain.sh x86_64-pc-windows-msvc
```

In each checkout root open a fresh PowerShell session with separate
temporary storage. The current GUI lock covers both programs. Older
Git objects are only needed for separate historical comparisons.

```powershell
$ErrorActionPreference = 'Stop'
$env:GITHUB_WORKSPACE = (Get-Location).Path
$target = 'x86_64-pc-windows-msvc'
. ./tools/rust-qa/enter-windows-build.ps1 -Architecture x64
$dir = 'artifacts/rust/local-vm-inputs/desktop-consumer'
if (Test-Path $dir) { throw 'Use an empty output directory in a fresh checkout' }
python -B tools/rust-qa/gui/prototype_build.py --target $target --consumer-only
if ($LASTEXITCODE) { throw 'Build failed' }
$r = Get-Content "$dir/compiler.json" -Raw | ConvertFrom-Json
$hash = (Get-FileHash "$dir/job-notebook.exe" -Algorithm SHA256).Hash
if ($r.revision -ne (git rev-parse HEAD) -or $r.target -ne $target -or
    $r.dependencies.root -ne 'job-notebook' -or $r.executableSha256 -ne $hash -or
    $r.compilerUnits.binary -ne 'job-notebook.exe' -or
    $r.compilerUnits.target -ne $target -or
    @($r.compilerUnits.units.package | Sort-Object -Unique).Count -ne 138 -or
    !$r.codegen.windowsSdk -or !$r.codegen.vcToolsVersion -or
    $r.codegen.linker -ne 'rust-lld.exe' -or $r.codegen.coffTimestamp -ne 0 -or
    $r.codegen.debugDirectoryBytes -ne 0) { throw 'Unexpected compiler record' }
$hash
```

Compare the printed digests. Expect equality and no loader, source or
compiler errors. Save the original records and investigate any difference.
Do not substitute this diagnostic for the acceptance build.

### Check the original VM pair

The [Windows compiler](../../../.github/workflows/rust-windows-x64-gui-build.yaml)
builds the notebook and product GUI. Retrieve the corresponding
`desktop-consumer-windows-x64-<commit>` artifact and verify its Actions digest.
Use its extracted directory with the [local Windows supervisor](../windows-local/desktop-connection/README.md).
The product ZIP and receipt must describe the same revision as the notebook.

```sh
python3 -B tools/rust-qa/windows-local/desktop-connection/install.py \
  "$windows_iso" "$python_zip" "$product_zip" "$package_receipt" "$new_directory" \
  --trial desktop-consumer --consumer-build "$notebook_compiler_output" --storage encrypted-local
```

The guest runs both programs in one standard-user console session. Its observer
operates the window controls and native tray menu, checks the written log and
reopens the saved setting. It compares the product's YAML and SQLite files
before and after the notebook actions. It also checks the notebook's reaction
to broader NTFS access on the log file and on the profile directory.
The host verifies the three executable hashes and the guest shutdown.
The guest has 2 GiB RAM. Its disposable system disk uses local storage
under `/var/tmp` with a fresh encryption key. The supervisor closes the
anonymous disk file and key when the guest exits. See the
[Windows test storage modes](../windows-local/desktop-connection/README.md).
