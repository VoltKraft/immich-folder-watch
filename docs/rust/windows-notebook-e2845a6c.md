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
with a distinct private compiler record for the new target and verify
the actual loaded images. A standalone delivery also needs the application
license, appropriate runtime and third-party notices, matching source and
build instructions. The original MSVC ZIP and [prior access obligations](microsoft-operator-e2845a6c.md#windows-test-files)
remain unchanged. No workflow or product file was replaced.

A second cross-build with an empty Cargo target and read-only sources
and tools reproduced both the graph and the executable byte for byte.
Keep `check.json` and the compiler transcript separate from the MSVC
receipt. Do not feed this alternative to the original VM supervisor.

### Optional replacement trial on local Windows x64

**Not run.** Before substituting the program, use a fresh offline Server
2025 x64 VM snapshot, a standard test user with an interactive Explorer
session, a supported graphics adapter and PowerShell. Use a private local
NTFS directory for the alternative alone. Exclude the Python runtime
directory and any test VC redistributables. Set `$exe` to the absolute
path of the independently verified LLVM-MinGW image. Do not start
another Notebook in this session.

```powershell
$ErrorActionPreference = 'Stop'
if ((Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash -ne
    '3b37b3429cf359380425830d85e24017df4e69cc7ee16c7e425bfa0e6700dd5c') {
    throw 'Unexpected Notebook'
}
$base = Join-Path $env:LOCALAPPDATA ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $base | Out-Null
$arguments = '--profile "' + $base + '"'
$job = Start-Process -FilePath $exe -ArgumentList $arguments -PassThru
if (-not $job.WaitForInputIdle(30000)) { throw 'No interactive Notebook' }
$job.Refresh()
$job.Modules | Select-Object ModuleName,FileName
```

Record the modules privately. Check the system UCRT location and
investigate any VC libraries and their actual loaders. Select **Use long
batches**, save and run the job. Hide, reopen from the tray after
completion, check 22140 and quit. Then verify persistence.

```powershell
if (-not $job.WaitForExit(30000) -or $job.ExitCode -ne 0) { throw 'Quit failed' }
$log = Join-Path $base 'job-notebook\activity.log'
if (-not (Select-String -LiteralPath $log -SimpleMatch '22140' -Quiet)) {
    throw 'Long job result missing'
}
Start-Process -FilePath $exe -ArgumentList $arguments -Wait
```

Expect the saved selection on the second launch. Quit through the tray.
Repeat the separate original control in its own snapshot with its
[authorized test runtime](microsoft-operator-e2845a6c.md#windows-test-files).
