# Cross-building Windows x64 Job Notebook at e2845a6c

The [original Notebook ZIP](candidate-e2845a6c.sha256) for
`e2845a6cfe4b4f342c2170cfa41317ab2933a243` contains `compiler.json` and
`job-notebook.exe`. It uses MSVC and imports nine `VCRUNTIME140.dll`
symbols and 79 system UCRT symbols. This private LLVM-MinGW experiment
uses the same six Notebook source files, first-party graph, lockfile and
filtered dependencies. Keep the experimental build separate from the
[original candidate](candidate-e2845a6c.md) and its native acceptance.

## Reproduce the isolated compile

Use the [filtered Windows source trial](windows-filtered-e2845a6c.md)
through verification of `kit/replay.py`, with the same compiler, shell,
empty `/scratch` on Linux x64 and SHA-256 checks. Mount the two verified
cross inputs at `/inputs` and the Rust 1.100.0 Linux x64 host compiler
at `/host`. Keep the producer checkout, original archives and existing
Cargo cache outside the disconnected build. Prepare only the sources.
Do not pass `--cross-inputs` to the kit's replay command.

```bash
set -euo pipefail
umask 077
cd /scratch
export PATH=/host/bin:/usr/bin:/bin HOME=/tmp LC_ALL=C.UTF-8
python3.13 -IB kit/replay.py --work /scratch/rebuild
echo "d0efedc6a35d7a83a1bed3f2c8af908e699875de4c197dd8573056a6c6fa7c81  rebuild/sources.json" | sha256sum --strict -c -
cd /scratch/rebuild/project
root=$PWD
work=/scratch/book
target=x86_64-pc-windows-gnullvm
registry="$root/artifacts/rust/gui-registry/5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02/registry/src/reviewed"
mkdir "$work"
mkdir "$work"/{home,llvm,sysroot}
export HOME="$work/home" CARGO_HOME="$work/home/cargo" CARGO_TARGET_DIR="$work/target"
export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=2
python3.13 -IB tools/rust-qa/desktop-consumer/graph.py "$target" --registry "$registry" > "$work/graph.json"
cd /inputs
sha256sum --strict -c - <<'SUMS'
7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be  llvm.tar.xz
5e63b95c73bd783864b4350792c27292d67aab8e3033bf49381d0e55ef4384cf  x86_64.tar.xz
SUMS
tar -xJf llvm.tar.xz --strip-components=1 -C "$work/llvm"
tar -xJf x86_64.tar.xz --strip-components=2 -C "$work/sysroot" --wildcards '*/rust-std-*/lib/rustlib/*'
cd "$root"
export PATH="$PATH:$work/llvm/bin"
export CC_x86_64_pc_windows_gnullvm="$work/llvm/bin/x86_64-w64-mingw32-clang"
export AR_x86_64_pc_windows_gnullvm="$work/llvm/bin/x86_64-w64-mingw32-ar"
export CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_LINKER="$CC_x86_64_pc_windows_gnullvm"
export CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_RUSTFLAGS="--sysroot=$work/sysroot -Cdebuginfo=0 --remap-path-prefix=$root=/ifw/source --remap-path-prefix=$work/target=/ifw/cargo-target"
cargo rustc --frozen --target "$target" --release --message-format=json-render-diagnostics \
  --manifest-path tools/rust-qa/desktop-consumer/Cargo.toml --bin job-notebook \
  --config 'source.crates-io.replace-with="reviewed-gui"' \
  --config "source.reviewed-gui.directory=\"$registry\"" -- \
  "-Clink-arg=-Wl,--reproduce=$work/link.tar,-Map,$work/link.map" \
  -Clink-arg=-Wl,-s,--no-insert-timestamp,--build-id=none -Clink-arg=-Wl,--verbose \
  > "$work/cargo.jsonl" 2> "$work/compile.log"
sha256sum "$CARGO_TARGET_DIR/$target/release/job-notebook.exe"
```

## Change a label from the filtered source kit

Use a fresh offline Linux x64 build with 4 GiB free in `/scratch`.
Provide only `/inputs/filtered.tar`, both cross archives in `/inputs` and
the host Rust installation at `/host` alongside system tools. Set
`filtered=/inputs/filtered.tar` and `host=/host`. Verify and unpack
[the filtered TAR](windows-filtered-e2845a6c.md#cross-build-offline)
through the `kit/replay.py` checksum. Follow [the compile setup](#reproduce-the-isolated-compile)
through the final `RUSTFLAGS` export, skipping `graph.py`. In the same
Bash shell use the commands below for this disposable checkout.
They change and restore one checkbox label.

```bash
source=tools/rust-qa/desktop-consumer/src/main.rs
image="$CARGO_TARGET_DIR/$target/release/job-notebook.exe"
compile_notebook() {
  cargo rustc --frozen --target "$target" --release \
    --manifest-path tools/rust-qa/desktop-consumer/Cargo.toml --bin job-notebook \
    --config 'source.crates-io.replace-with="reviewed-gui"' \
    --config "source.reviewed-gui.directory=\"$registry\"" -- \
    -Clink-arg=-Wl,-s,--no-insert-timestamp,--build-id=none
}
compile_notebook
cp "$image" "$work/baseline.exe"
echo "3b37b3429cf359380425830d85e24017df4e69cc7ee16c7e425bfa0e6700dd5c  $work/baseline.exe" | sha256sum --strict -c -
echo "f8ac911ce7881b86d00b0a0f5629fa740231755dd2391c0d4aa15c24fa355758  $source" | sha256sum --strict -c -
sed -i 's/"Use long batches"/"Use 40 batches (local test)"/' "$source"
echo "53201e48a6a9ae1dc08a2c87859c4935130cc214a659044ec50af976a4aeccef  $source" | sha256sum --strict -c -
compile_notebook
cp "$image" "$work/edited.exe"
echo "88385f71c1af553d3cfb384a63e146602350da7b0668ef376385e47802c0910f  $work/edited.exe" | sha256sum --strict -c -
python3.13 -IB - "$work/baseline.exe" "$work/edited.exe" <<'PYTHON'
from pathlib import Path
import sys
for i, path in enumerate(sys.argv[1:]):
    raw = Path(path).read_bytes()
    labels = [b'Use long batches', b'Use 40 batches (local test)']
    assert [raw.count(t) for t in labels] == [1 - i, i]
    assert raw.index(labels[i]) == 8654400
PYTHON
sed -i 's/"Use 40 batches (local test)"/"Use long batches"/' "$source"
compile_notebook
cmp "$work/baseline.exe" "$image"
git diff --exit-code -- tools/rust-qa/desktop-consumer
```

**Executed in a fresh Linux x64 Bubblewrap namespace with only loopback.**
No original MSVC Notebook, observer checkout, compiler transcript or
existing Cargo cache was available. The filtered TAR includes the product
reference records. Both builds produced AMD64 images of 15,872,000 bytes.
Each had only the intended label, once in `.rdata` at file offset
8,654,400. Restoring the source reproduced the original LLVM-MinGW image
byte for byte. The final Notebook source diff was empty.

**Not run.** An independent recipient has yet to confirm access and
repeat the trial. The static check leaves the rendered label unverified.
Keep `edited.exe` outside the test ZIP. Use a separate
[offline Windows snapshot](#optional-replacement-trial-on-local-windows-x64).
Set `$edited` to the verified modified image and `$emptyDirectory` to
a fresh empty test directory. Run `& $edited --profile $emptyDirectory`.
Select **Use 40 batches (local test)**, save and start the job.
Expect a completed long job with result 22140 and a clean tray quit.

## Inspect the images and replay the link

On the isolated Linux host, supply the [observer](../../tools/rust-qa/prototype/offline/windows/notebook_gnullvm.py)
and `desktop-consumer-windows-x64-<revision>.zip` separately **after**
compilation. Use an absolute `observer` path in a checkout with the
matching verifier modules and the original ZIP at `/original.zip`.
The verifier opens the original image as data. It runs only the pinned
Linux LLD on this trusted local capture. Never replay a third-party link
archive or execute either Notebook on the build host.

```bash
set -euo pipefail
umask 077
windows=tools/rust-qa/prototype/offline/windows
cd /scratch
python3.13 -IB "$observer/$windows/notebook_gnullvm.py" /scratch/book /scratch/kit /original.zip > check.json
sha256sum check.json
cat check.json
```

The original MSVC image has SHA-256
`3290d66911c854baaeb355db29b06791b4e7ac07056546c50f149cf923f5b813`.
The LLVM-MinGW image and the isolated LLD replay both produced
`3b37b3429cf359380425830d85e24017df4e69cc7ee16c7e425bfa0e6700dd5c`.
The SHA-256 of `check.json` was
`b3abf4d0c026fd0226a1a38d519b8bc07440089da9b3da03b7d8faba50d0df08`.

| Observation | Result |
| --- | --- |
| Frozen graph | 162 packages in each. Only `windows_x86_64_msvc@0.52.6` changed to `windows_x86_64_gnullvm@0.52.6` alongside the target |
| Direct import entries | 344 on MSVC. 359 on LLVM-MinGW, including 95 system UCRT and zero VC runtime symbols |
| LLVM-MinGW image | AMD64 GUI, no delay import directory, zero timestamp, ASLR, high entropy and NX enabled |
| Link inputs | 174 files and 42,785 archive members compared with the [34 known VC object hashes](../../tools/rust-qa/prototype/gnullvm-inputs.json). No matches |
| Retained native objects | All 39 object names, origins and hashes matched the original editor |
| Cargo coverage | 155 units. Every non-root unit fell within the reviewed product compiler units and features |
| Package notices | 137 non-root packages. All 878 referenced notice files matched the verified Windows ZIP |

The 39 objects came from `crt2.o` (1), `libmingw32.a` (12),
`libmingwex.a` (12), `libmsvcrt.a` (9) and `libunwind.a` (5).
`libmsvcrt.a` matched the pinned LLVM-MinGW `libucrt.a` byte for
byte. The linker map and all mapped native byte counts reproduced.
See the [runtime rights](mingw-rights.md) and [x64 division notice](windows-rust-std.md#accompanying-division-notice).
The 34 hashes are a bounded comparison with earlier VC samples.
The PE check cannot determine runtime-resolved calls or identify
every possible Microsoft source.

Run the synthetic checks from the current observer root.

```bash
python3.13 -IB -m unittest discover -s tools/rust-qa/prototype/offline/windows -p test_notebook_gnullvm.py
```

All five passed on Python 3.12 and 3.13. The full link replay needs
Python 3.13 for the [COFF path checks](../../tools/rust-qa/prototype/offline/windows/README.md).
The offline compilation retained an existing egui warning.

**Not run.** Native Windows behavior, inspection of loaded DLLs and
recipient-side verification remain open. On the [local Windows x64 VM](candidate-e2845a6c.md#windows-x64)
keep the original Notebook trial separate. Before adopting this
alternative, run the [Notebook checks](../../tools/rust-qa/desktop-consumer/README.md)
with the separate [private test ZIP](#stage-the-private-windows-test-zip)
and verify the actual loaded images. A standalone delivery also needs the application
license, appropriate runtime and third-party notices, matching source and
build instructions. The original MSVC ZIP and [prior access obligations](microsoft-operator-e2845a6c.md#windows-test-files)
remain unchanged. No workflow or product file was replaced.

A second cross-build with an empty Cargo target and read-only sources
and tools reproduced both the graph and the executable byte for byte.
Keep `check.json` and the compiler transcript separate from the MSVC
receipt. Do not feed this alternative to the original VM supervisor.

## Stage the private Windows test ZIP

Keep the filtered sources and build results above. Run inside the same
disconnected Linux x64 build host. The [staging tool](../../tools/rust-qa/prototype/offline/windows/notebook_kit.py)
uses `book/check.json`. Copy the completed comparison into place once.
Use the observer checkout containing both helpers. Allow 100 MiB extra.

```bash
set -euo pipefail
umask 077
cd /scratch
cp check.json book/check.json
win="$observer/tools/rust-qa/prototype/offline/windows"
python3.13 -IB -m unittest discover -s "$win" -p 'test_notebook_*.py'
python3.13 -IB "$win/notebook_kit.py" kit book notebook.zip
python3.13 -IB "$win/notebook_kit.py" kit book repeat.zip
cmp notebook.zip repeat.zip
python3.13 -IB "$win/notebook_guest.py" notebook.zip
```

**Executed on Linux.** A new cross-build with the filtered sources
and read-only toolchain reproduced the LLVM-MinGW image, graph and
isolated LLD comparison. Two staging runs produced identical 10-file
ZIPs of 23,089,857 bytes. Python 3.12 and 3.13 read the same package
and passed 15 synthetic checks each. Use Python 3.13 for the full build.

| Record | SHA-256 |
| --- | --- |
| `graph.json` | `e7be5c6cd4300358711a30972279851b7a40acac566e5f88fb8bce54ddf89446` |
| Canonical compiler units | `51236f79bde0f6e10ed9db4fd14a0340a43ac15c0fb348ed2ea16e551958c9c0` |
| Private `compiler.json` | `a0763859cb0210d5a803f3ed7fbaf03b3e87d5193e8901d58d485bcc97ddba0f` |
| `notebook.zip` | `f451a00caa627636daae1376867de14bc49beca330b6cac8528bfec47ae82d8c` |

**Selected code.** The compiler emitted 155 units for 138 packages.
Twenty-four additional packages occur only in the resolved graph. Of
154 non-root units, 153 have an exact match in the product records.
The remaining `windows 0.62.2` unit uses 34 of the editor's 36 features,
omitting `Win32_Storage` and `Win32_Storage_FileSystem`.
`desktop-platform-log` matches the worker only. All other non-root units
fit the editor. The compiler record maps the 35 first-party files in
five packages, the three patched text trees and 130 registry trees to
the selected manifests. The 133 external trees contained 6,622 checked
files. The full Git pack and filtered sources remain necessary for a rebuild.

**Rights and credits.** The observer matched the 878 referenced notice
files and all 1,646 file digests in the product notice inventory. Keep
the entire original notice ZIP as a superset. Its product SPDX and
manifest identify the original editor and worker. Keep the Notebook
notice, AGPL, GPL, Noto OFL, Rust runtime, division and MinGW credits
alongside it. The Noto Sans Regular bytes occur in the executable. Check
the listed LLVM, MinGW and Windows import package terms in the nested ZIP.

Both `windows_x86_64_msvc` and `windows_x86_64_gnullvm` at 0.52.6 offer
MIT or Apache-2.0. Their two license files matched byte for byte. Preserve
the [MIT selection](mingw-rights.md) for the GNU LLVM import library.
The separate `windowsImports` record distinguishes the two library hashes.
This comparison does not extend to MSVC runtime libraries or the stock
toolchain. The archived manifest retains `NOASSERTION` on 101 of the
137 non-root package rows. These historical fields do not count unresolved
rights. Keep the [later assessment](msi-decisions-e2845a6c.md) separate.
It covers the installers. The Notebook comparison verifies the attribution
and input coverage, without assigning a new combined license or approving
distribution. Review [previous access and source delivery](source-duties-e2845a6c.md)
for each offered copy.

## Optional replacement trial on local Windows x64

**Not run.** Before substituting the program, use a fresh offline Server
2025 x64 VM snapshot, a standard test user with an interactive Explorer
session, a supported graphics adapter and 64-bit Windows PowerShell.
Use private local NTFS storage. Keep Python and any test VC runtime
directories off the VM search path. Do not start another Notebook.
Set `$zip` to the absolute path of the verified private test ZIP.
The two interactive runs use the same new synthetic profile.

```powershell
$ErrorActionPreference = 'Stop'
function Get-NotebookDigest([string]$Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}
$principal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
if ($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) -or
    $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'Use the standard x64 test account' }
$archive = Get-NotebookDigest $zip
if ($archive -ne 'f451a00caa627636daae1376867de14bc49beca330b6cac8528bfec47ae82d8c') {
    throw 'Unexpected Notebook ZIP'
}
$base = Join-Path $env:LOCALAPPDATA ([guid]::NewGuid().ToString())
$bin = Join-Path $base 'bin'
$data = Join-Path $base 'profile'
$returned = Join-Path $base 'return'
New-Item -ItemType Directory -Path $base | Out-Null
New-Item -ItemType Directory -Path $data,$returned | Out-Null
Expand-Archive -LiteralPath $zip -DestinationPath $bin
$exe = Join-Path $bin 'job-notebook.exe'
$log = Join-Path $data 'job-notebook\activity.log'
$settings = Join-Path $data 'job-notebook\settings.txt'
Get-Content -LiteralPath (Join-Path $bin 'NOTEBOOK-NOTICE.txt') -Encoding UTF8
$runs = foreach ($index in 1,2) {
    if ((Get-NotebookDigest $exe) -ne
        '3b37b3429cf359380425830d85e24017df4e69cc7ee16c7e425bfa0e6700dd5c') {
        throw 'Unexpected Notebook'
    }
    $arguments = '--profile "' + $data + '"'
    $job = Start-Process -FilePath $exe -WorkingDirectory $bin -ArgumentList $arguments -PassThru
    if (-not $job.WaitForInputIdle(30000)) { throw 'No interactive Notebook' }
    $null = Read-Host "Complete run $index as described, leave the window open and press Enter"
    $job.Refresh()
    $loaded = @($job.Modules | ForEach-Object { $_.FileName })
    $path = $job.Path
    $null = Read-Host 'Quit from the Notebook tray, then press Enter'
    if (-not $job.WaitForExit(30000) -or $job.ExitCode -ne 0) { throw 'Quit failed' }
    if ($index -eq 1) { Copy-Item -LiteralPath $log -Destination (Join-Path $returned 'first.log') }
    @{pid=$job.Id; exe=$path; exit=$job.ExitCode; modules=$loaded
      activity=(Get-NotebookDigest $log); settings=(Get-NotebookDigest $settings)}
}
Copy-Item -LiteralPath $settings,$log -Destination $returned
$files = @{}
Get-ChildItem -LiteralPath $bin -Force | ForEach-Object {
    $files[$_.Name] = Get-NotebookDigest $_.FullName
}
@{archive=$archive; files=$files; runs=$runs; windows=$env:SystemRoot
  architecture=$env:PROCESSOR_ARCHITECTURE; standardUser=$true} |
    ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $returned 'runs.json') -Encoding UTF8
$returned
```

1. Inspect the visible credits, license, warranty text, font and runtime
   notices. On the first launch select **Use long batches**, save and wait
   for confirmation. Start the job and immediately hide the window.
   Wait at least ten seconds. Require the job to complete while hidden.
   Reopen from the tray and check 22140 before the first prompt.
2. On restart require the saved selection. Run without changing or saving
   anything and leave the window visible. Check 22140 again. At each
   second prompt quit through the tray. Preserve the returned directory
   privately. It contains local paths and module names.
3. Back on the Linux observer with the original test ZIP and a private
   copy of `$returned` in `returned`, run the following command.

```bash
python3.13 -IB "$win/notebook_guest.py" notebook.zip --evidence returned
```

The [reader](../../tools/rust-qa/prototype/offline/windows/notebook_guest.py)
checks both session logs, the retained settings, both zero exits, package
files, executable and system UCRT paths. Expect two results of 22140.
Review `observedVCModules` and the full module lists manually. Investigate
any VC components and their actual loaders, including graphics drivers.
Two snapshots cannot establish the absence of transient loads or identify
the loader. They also cannot establish notice visibility. Record these
observations privately. Repeat the original MSVC control separately in
its own snapshot with its [authorized test runtime](microsoft-operator-e2845a6c.md#windows-test-files).
