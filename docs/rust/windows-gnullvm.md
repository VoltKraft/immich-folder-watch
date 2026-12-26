# Replace Visual C++ startup code in the Windows programs

## Regular private packages

The [candidate workflow](../../.github/workflows/rust-candidate-windows.yaml)
builds the editor and worker on Linux x64 for both Windows targets.
The [driver](../../tools/rust-qa/prototype/gnullvm.py) verifies the
[toolchain and link inputs](../../tools/rust-qa/prototype/gnullvm-inputs.json)
and replays each final link. On x64 also rebuild both images from
the [offline kit](../../tools/rust-qa/prototype/offline/windows/README.md).
Use Python 3.13 for the pinned COFF path checks. The host vendor
receipt covers source preparation. The actual Cargo units, features
and native directives describe the target build. The only approved
target change from the original application graphs is the corresponding
windows-rs import crate where used. Both locks stay fixed.

The [starter](../../tools/rust-qa/prototype/msi/rebuild-imports.md#starter-for-llvm-mingw-packages),
event resource and process guard retain their Windows ABI. The
[Linux support build](../../tools/rust-qa/prototype/msi/linux/README.md)
uses Rust target metadata, generated imports and the Rust linker.
The installer receipt records the actual Linux build separately from
the compatibility records and `applicationTarget`. Check the
[installed notices](../../tools/rust-qa/prototype/msi/inventory.md)
including the [MinGW terms](mingw-rights.md) on both architectures.
For local x64 acceptance use the [system UCRT control](../../tools/rust-qa/windows-local/desktop-connection/README.md#portable-start-on-a-fresh-windows-desktop).
Do not execute the product on hosted Windows.

Build [Job Notebook](../../tools/rust-qa/desktop-consumer/README.md)
and the [Windows workspace tests](../../tools/rust-qa/windows-local/README.md#workspace-and-network)
on Linux for x64. Keep the workspace archive private and verify its
SHA-256 before using it in a fresh local VM. A compile-only job
cannot establish a native pass.

For the [paired packages at 35097ab0](candidate-35097ab0.md)
compare [the license observations](msi-llvm-review.md) with the
actual compiler, installed and portable receipts.

### Stable source paths

The x64 [failed comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50546429242/job/155968644056)
at `e21ffcf5` isolated Cargo path dependencies outside the workspace.
For example, the worker used `libhyper_util-26a2c157e017f47e.rlib`
under the original path. Moving the root changed the crate suffix,
codegen units and PE bytes despite remapped source strings. Restoring
the checkout path reproduced the worker. The driver now creates
`/tmp/ifw-<full revision>-<arch>` with private access, copies the
reviewed input trees at that path for each build and removes its own
copy on exit. The first staging attempt at `df6299b1` missed the
Windows tray PNG outside the Rust workspace. Include the shared
`packaging/flatpak/icons` directory and verify the embedded original.
Allow 1 GiB for these sources in addition to the build
directory. An existing entry stops the build. Use separate disposable
hosts or run matching builds sequentially. The independent re-link
and the full offline x64 rebuild both require exact PE bytes.

### Independent compiler comparison at 6860e960

Both editors, both workers and all four compiler records matched the
[original compiler archives](candidate-6860e960.md#verify-the-transfer)
byte for byte at the runner paths. Use the same
[independent build procedure](#independent-compiler-comparison-at-af03720d)
with `6860e9607a6d1a4e52ca5ead4f8699ad35b927c0` and its two ZIPs.
Retain the link inputs for the [paired comparison](msi-rights-6860e960.md).
Do not execute the images on Linux.

### Independent compiler comparison at 35097ab0

The two editor images, the two worker images and all four compiler
records matched the [new archives](candidate-35097ab0.md#verify-the-transfer)
byte for byte. Repeat the [fixed path procedure](#independent-compiler-comparison-at-af03720d)
for `35097ab0763ca096a4f72f31693caed26507bf6c`. Keep both work
trees for the [worker checks](msi-worker-terms.md#reproduce-the-worker-checks)
and [editor controls](msi-editor-terms.md#repeat-the-comparison).
Do not execute the Windows images on the build host.

### Independent compiler comparison at c77a5a00

The Linux x64 rebuilds of both architectures reproduced the two PEs
and the two original compiler records per target. The x64 build was
also repeated to collect the dependency files. Both runs matched.
Follow the [fixed path procedure](#independent-compiler-comparison-at-af03720d)
below in two isolated environments with the [new archives](candidate-c77a5a00.md#verify-the-transfer)
and replace the revision in the command with
`c77a5a00379ad3899d7860458a85ad81f07f77d2`. Preserve the two build
directories for the [source checks](msi-llvm-review.md#reproduce-the-comparison).
The application executable and receipt equality is specific to the
corresponding compiler archive. Absolute paths contain the revision.

### Independent compiler comparison at af03720d

Both x64 PE files matched from a different checkout with a different
build directory. The editor object list order changed. The worker's
`libring-dd52fd1e0f98fbed.rlib` and twelve embedded C object hashes
also differed. All values compared by `comparable_receipt` agreed.
On a second pass the original absolute paths reproduced all four
programs and all four unmodified JSON receipts, including every
recorded object hash. This shows a path-sensitive difference confined
to the build evidence in the first comparison. Do not waive PE or
receipt checks.

To repeat the strict comparison, prepare the [reviewed compiler inputs](../../tools/rust-qa/prototype/offline/windows/README.md#rebuild-the-llvm-mingw-applications-and-native-starter)
for both architectures and the [verified archives](candidate-af03720d.md#verify-the-transfer).
Use separate disposable Linux x64 build environments with Python 3.13,
the pinned Rust host toolchain and a clean source checkout with its
reviewed input caches. Bind the checkout and caches read-only at
`/home/runner/work/immich-folder-watch/immich-folder-watch`. Provide
a fresh writable `/home/runner/work/_temp` and private `/tmp`. Set
`inputs` and `archives` to the absolute paths for the toolchain files
and original Actions ZIPs. Run once with `arch=x64` and once with
`arch=arm64` in the other environment.

```bash
set -euo pipefail
umask 077
cd /home/runner/work/immich-folder-watch/immich-folder-watch
revision=af03720db80a6bea63d3183c8def3a8851b4f468
test "$(git rev-parse HEAD)" = "$revision"
dest=/home/runner/work/_temp
python3.13 -IB tools/rust-qa/prototype/gnullvm.py build "$arch" "$revision" \
  "$inputs" "$dest/gnu-build" "$dest/result"
for f in prototype-desktop/compiler.json prototype-worker/build.json \
  prototype-desktop/immich-folder-watch.exe prototype-worker/immich-folder-watch-worker.exe
do
  unzip -p "$archives/windows-compiler-$arch-$revision.zip" "$f" | cmp - "$dest/result/$f"
done
```

Expect four successful comparisons per target. The original Cloud
comparison used the same build and checkout paths in a networkless
namespace. The copied results directory is outside the build inputs.

## Historical feasibility trial

The following data cover the original comparison against
[0caf8165](candidate-0caf8165.md). Neither the original binaries nor
the old companions are rewritten. No installer was made from the trial.

## Scope of the result

The [x64 reference links](wix-host-rights.md#hosted-x64-sections-at-0caf8165)
contain 30 and 32 VC startup objects plus a configuration object in
each program. The union contains 34 different object hashes. We checked
each replacement input and each archive entry against that union,
including nested native objects inside Rust libraries. There was no
match. This check can find a renamed object. It cannot recognize a
recompiled implementation or establish the provenance of the original
ARM64 images.

Each link used a fresh target-specific Rust standard library, Clang,
MinGW-w64 startup and C helpers, LLVM libunwind and Windows imports.
No Microsoft SDK or VC toolset was supplied. No `.lib` was accepted.
The [new runtime review](mingw-rights.md) explains the name
`libmsvcrt.a`, the retained material and the notice requirements.
The comparison covers named nonempty `.o` and `.obj` contributions
other than Rust code generation units. It excludes import descriptors
and linker synthesis. It does not characterize all inlined code.

| Program | Link inputs | Archive entries | MinGW-w64 | libunwind | SQLite | ring | Direct DLLs and API sets |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| x64 editor | 178 | 43,224 | 34 | 5 | 0 | 0 | 29 |
| x64 worker | 184 | 15,105 | 31 | 5 | 1 | 24 | 25 |
| ARM64 editor | 178 | 55,044 | 26 | 5 | 0 | 0 | 27 |
| ARM64 worker | 186 | 47,917 | 23 | 5 | 1 | 20 | 23 |

Archive entry totals include archive indexes and name tables.
Both replays produced report SHA-256
`b0835ae5a52ace1ffcb729d11a1541cd1712dae1071d7622db64698643a1c775`
using the fixed paths below.

| Trial image | SHA-256 |
| --- | --- |
| x64 editor | `0680f700159738d4fd8bc4216d668901dd5f56fbf4927911bbdb817d241e7a63` |
| x64 worker | `10f4295de4740a4a7b5117b1f5660b06349ac9e941beb8231015550de21cfb80` |
| ARM64 editor | `d00e96870229bd2a616a421af427c3fcd48d3b54398a3554d18a529e58cc5712` |
| ARM64 worker | `258768efcf61441db0ff5ff302575f3f5dea3e351f9ea72b967fe2e9265fdb54` |

A second work path reproduced the two worker images and x64 editor.
The full input records can vary. In particular 12 x64 and 20 ARM64
retained ring objects had different hashes. Their differing section
contents were confined to `.debug_line` on x64 and `.debug_info`,
`.debug_line` and `.debug_str` on ARM64. The objects contain absolute
compiler and vendor paths. Some ARM64 Rust libraries also differed
between work paths. Keep input evidence for the actual build.

All four PE32+ images had the expected machine and subsystem, ASLR,
high entropy and NX flags, zero timestamp and no debug or delayed
import directory. Their direct imports contain no `VCRUNTIME140.dll`,
`msvcrt.dll`, libgcc, libunwind or winpthreads DLL. These checks cover
the import tables. Dependencies of Windows DLLs and calls to
`LoadLibrary` still require a runtime check. Both editors import
`memcmp`, `memcpy` and `memmove` from the private UCRT API set.
Both workers also import `memchr`, `strchr` and `strrchr`. Check these
resolutions on the supported Windows baseline before changing targets.

Compare Cargo compiler units to the original authenticated receipts
after normalizing the target triple and keeping host units separate.
The x64 worker has 168 entries and no package or feature change.
Both 162-unit editors and the 171-unit ARM64 worker replace the
`windows_*_msvc` build script and target library with the matching
`windows_*_gnullvm` 0.52.6 pair. Preserve the MIT attribution for
these Microsoft-authored import descriptions. The [import archive
inspection](mingw-rights.md#llvm-threads-and-rust-imports) identifies
their sections. Regenerate the target notices and source inventories.

The worker projection contains only metadata and licenses for
`windows_aarch64_gnullvm`. Its first ARM64 trial stopped at the missing
`build.rs`. The [build script](../../tools/rust-qa/prototype/offline/windows/gnullvm_build.sh)
uses a temporary directory of links with the single full crate from
the reviewed editor registry. Both receipts and the worker lock give
`32a4622180e7a0ec044bb555404c800bc9fd9ec262ec147edd5989ccd0c02cd3`.
The first successful trial exposed the temporary vendor path. Remapping
that path to `/ifw/vendor` removed it. No lock, source kit, project
code or system installation changed.

## Reproduce the private comparison

Use an isolated Linux x64 build host with Bash, Python 3.13, Bubblewrap,
Git, GNU tar with xz, curl, a native C compiler, the [restored Cloud
inputs](codex-cloud.md#prepare-the-environment) and 6 GiB free on a
private executable volume. Run from a clean `rewrite/rust` checkout
with the 0caf8165 Git object available. Keep `area` from the
[transfer check](candidate-0caf8165.md#verify-the-transfer) and
`evidence` from the [hosted comparison](wix-host-rights.md#hosted-x64-sections-at-0caf8165).
The two JSON-only reference ZIPs are `desktop.zip` and `worker.zip`.
Use only trusted build inputs. Never supply an external linker capture.
Raw captures include entire libraries. Keep them private.

```bash
set -euo pipefail
umask 077
python3 tools/codex-cloud/ifw.py check
win=tools/rust-qa/prototype/offline/windows
python3.13 -IB -m unittest discover -s "$win" -p test_gnullvm_probe.py
inputs=$(mktemp -d)
work=$(mktemp -d)
base=https://github.com/mstorsjo/llvm-mingw/releases/download/20261215
curl -fsSL "$base/llvm-mingw-20261215-ucrt-ubuntu-22.04-x86_64.tar.xz" -o "$inputs/llvm.tar.xz"
for arch in x86_64 aarch64; do
  curl -fsSL "https://static.rust-lang.org/dist/2026-11-12/rust-std-1.100.0-$arch-pc-windows-gnullvm.tar.xz" \
    -o "$inputs/$arch.tar.xz"
done
sandbox=(bwrap --unshare-all --die-with-parent --new-session --clearenv
  --setenv HOME /probe/home --setenv LC_ALL C.UTF-8 --setenv PATH /usr/bin:/bin
  --ro-bind /usr /usr --ro-bind /etc/alternatives /etc/alternatives
  --ro-bind /etc/ld.so.cache /etc/ld.so.cache --symlink usr/bin /bin
  --symlink usr/lib /lib --symlink usr/lib64 /lib64 --proc /proc --dev /dev
  --tmpfs /tmp --ro-bind "$PWD" /repo --ro-bind "$inputs" /inputs
  --ro-bind "$area/archives" /original --ro-bind "$evidence" /reference
  --bind "$work" /probe --chdir /repo --)
"${sandbox[@]}" bash "$win/gnullvm_build.sh" /inputs /probe
for run in 1 2; do
  "${sandbox[@]}" python3.13 -IB "$win/gnullvm_probe.py" /probe /original /reference \
    > "$work/report-$run.json"
done
cmp "$work/report-1.json" "$work/report-2.json"
sha256sum "$work/report-1.json" "$work"/target/*-pc-windows-gnullvm/release/*.exe
```

The build pins the release archive and the two Rust distributions
before unpacking, uses frozen Cargo resolution and requests a capture
only for the final PE link. The [reader](../../tools/rust-qa/prototype/offline/windows/gnullvm_probe.py)
checks the Linux linker digest and the complete argument list.
It drops library search paths, redirects the map and supplies the
captured inputs explicitly. It requires a byte-identical image, matching
native section sizes and a unique archive and member for each retained
native object. This tests the final link. The Cloud run used staged
invocations while fixing the ARM64 input and path. A second independent
clean build of the whole toolchain remains outstanding.

## Before distribution

1. Pin and reconstruct the [runtime sources and notices](mingw-rights.md),
   including header provenance. Confirm the two target support levels,
   OS baselines, unwinding and hardening. The PE flags alone cannot
   establish equivalence to the original protections.
2. Check the [new starter](../../rust/apps/windows-portable-start/main.rs)
   for the GNU LLVM candidate. It checks both sibling files and keeps
   argument handling. Run the [old missing-runtime control](../../tools/rust-qa/prototype/shipping-handover/windows/portable_runtime.py)
   only with an old MSVC starter and matching binaries. On the new
   package verify a clean start without installing a redistributable.
3. Rebuild compiler receipts, portable and MSI inventories, notices,
   source and relink kits and both MSI architectures from one approved
   revision. Include installer actions, resources and all remaining
   [operator checks](wix-host-rights.md). Repeat the package, offline
   reconstruction and native x64 acceptance checks with matching new
   evidence. ARM64 remains experimental with build-only acceptance.

### Local x64 proof still required

**Not run.** For the alternative links only, use a separate disposable,
offline Windows x64 Desktop Experience guest, a fresh standard account,
no real profiles and no VC redistributable. Do not remove any installed
runtime. Start from a clean VM snapshot. Copy just the two privately
built x64 EXEs into a new `C:\IFW-trial` and keep the trusted Linux
`report-1.json` there. Run in Windows PowerShell with a clean PATH.

```powershell
$ErrorActionPreference = 'Stop'
Set-Location C:\IFW-trial
if (Test-Path "$env:SystemRoot\System32\vcruntime140.dll") { throw 'Use the clean snapshot' }
if (Get-ChildItem -Filter *.dll) { throw 'Unexpected app-local DLL' }
$images = (Get-Content -Raw .\report-1.json | ConvertFrom-Json).images
foreach ($role in 'worker','desktop') {
    $file = if ($role -eq 'worker') { 'immich-folder-watch-worker.exe' } else { 'immich-folder-watch.exe' }
    if ((Get-FileHash $file -Algorithm SHA256).Hash -ne $images."x86_64-$role".image.sha256) { throw $role }
}
$profileDir = Join-Path $env:LOCALAPPDATA ("ifw-trial-" + [guid]::NewGuid())
.\immich-folder-watch-worker.exe --help
if ($LASTEXITCODE -ne 0) { throw 'Worker loader failed' }
.\immich-folder-watch-worker.exe --profile "$profileDir" describe
if ($LASTEXITCODE -ne 0) { throw 'Profile check failed' }
Start-Process .\immich-folder-watch.exe -ArgumentList ('--profile "' + $profileDir + '"') -Wait
```

Expect usage text, a successful description of an empty private
profile, an interactive editor, working fonts, and a clean Quit with
no missing DLL, entry point or download prompt. Check the loaded
modules while open. Repeat after login with the adapted starter,
then use synthetic media to verify SQLite, TLS, Stop and recovery.
A loader error blocks adoption. Follow the [current Windows and GNOME
procedures](candidate-0caf8165.md) unchanged for the original packages.
