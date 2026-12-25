# Rebuilding the Windows payloads at e2845a6c

An operator needs to distinguish **what the recipient can rebuild**
from **what the operator can supply**. The private procedure below
uses the [filtered Windows x64 TAR](windows-filtered-e2845a6c.md),
seven additional JSON records and independently provisioned build
tools for both architectures. The TAR includes the original x64
reference records and a copy of the x64 notices. Neither the original
programs nor the original payloads are required. The packaging step
regenerates the notices from the inventory. Keep the archived notices
as reference evidence.

This is a project simulation. It establishes no outside access, legal
clearance or Windows runtime result. The separate [Microsoft](microsoft-operator-e2845a6c.md)
and [WiX](wix-operator-e2845a6c.md) reviews still apply. Keep all outputs
private. Use the original [candidate files](candidate-e2845a6c.md) for
acceptance. ARM64 remains experimental with package checks only.

For the [variant without the six prebuilt files](windows-fixtures-e2845a6c.md)
start there before selecting the records. The launcher authenticates
both variants separately. Never mix their fresh compiler reports.

For x64 alone the [public input procedure](windows-installer-public-e2845a6c.md)
now regenerates the portable archive and outer ZIP with the original
link path. It needs no original JSON file. Keep the seven records
for this separate two-architecture comparison and preserve the actual
build evidence.

## Select the seven additional records

On the source host, [verify the original transfer](candidate-e2845a6c.md#verify-the-transfer)
and keep `area` and `revision`. Use Bash, unzip and GNU coreutils.
Set `filtered` to the absolute path of the [filtered TAR](windows-filtered-e2845a6c.md#stage-the-private-input).
Start at the observer root. Record the observer commit and authenticate
the scripts separately. The copies below are for a private trial only. For the filtered
source kit, first review the [dependency test files](source-duties-e2845a6c.md#prebuilt-files-in-the-source-archives).
Keep this trial inside the operator's environment until the remaining
rights are resolved.

```bash
set -euo pipefail
umask 077
kit=$(mktemp -d)
win=tools/rust-qa/prototype/offline/windows
cp "$filtered" "$kit/filtered.tar"
cp LICENSE "$win"/{recipient_build.sh,recipient_package.py,recipient_trial.sh,recipient_inventory.patch} "$kit/"
cp tools/rust-qa/prototype/msi/recipient_msi.py "$kit/"
for arch in x64 arm64; do
    dest="$kit/facts/$arch"
    mkdir -p "$dest"
    compiler="$area/archives/windows-compiler-$arch-$revision.zip"
    msi=private-rust-msi-$arch
    if [[ $arch == arm64 ]]; then
        msi+=-experimental
        unzip -p "$compiler" prototype-desktop/compiler.json > "$dest/desktop.json"
        unzip -p "$compiler" prototype-worker/build.json > "$dest/worker.json"
        unzip -p "$compiler" prototype-worker/launcher-compiler.json > "$dest/starter.json"
    fi
    unzip -p "$compiler" message-resource/compiler.json > "$dest/message.json"
    unzip -p "$area/archives/$msi-$revision.zip" build.json > "$dest/msi.json"
done
(cd "$kit" && sha256sum LICENSE filtered.tar recipient_* facts/*/*.json > SHA256SUMS)
```

The [verifier](../../tools/rust-qa/prototype/offline/windows/recipient_package.py)
pins all seven digests. Both installer records contain the guard receipt.
The x64 starter and application records are already in `filtered.tar`.
The additional ARM64 records supply the original packaging metadata.
Check the rights to convey the records and the [complete source obligations](source-duties-e2845a6c.md)
before any delivery. Neither the seven records nor this trial address
the absence of a separate historical ARM64 source listing.

## Prepare a disconnected Linux x64 build

Use a disposable Linux x64 host with a merged `/usr` layout, Bash, Git,
Python 3.13, GNU coreutils, tar, xz, a host C compiler and Bubblewrap
with working unprivileged user namespaces. Allow 8 GiB for each
temporary build and 1 GiB on a private filesystem for the inputs and
outputs, in addition to the host tools. Set `host` to the verified
[Rust 1.100.0 Linux x64 installation](../../rust/toolchain-inputs.json).
Use the kit directory as `kit`. The compression test used Node.js
24.22.3 x64 with zlib `1.3.2.1-motley-285e94b`. Put the standalone
`node` executable on PATH. It only compresses bytes through its built-in
zlib. No npm installation is needed.

Acquire the following five files separately before disconnecting.
Verify the [LLVM-MinGW and GNU Rust pins](../../tools/rust-qa/prototype/gnullvm-inputs.json)
and the [Rust target pins](../../rust/toolchain-inputs.json) before use.
The regular builders also verify each input before extraction.
The MSVC targets supply Rust metadata for the starter and guard.
The procedure requires no Visual Studio, Windows SDK or WiX binary.

```bash
set -euo pipefail
umask 077
cd "$kit"
sha256sum --strict -c SHA256SUMS
node -p '[process.versions.node, process.versions.zlib]'
curl -fsSL --proto '=https' --proto-redir '=https' \
  https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/llvm-mingw-20261215-ucrt-ubuntu-22.04-x86_64.tar.xz \
  -o llvm.tar.xz
dist=https://static.rust-lang.org/dist/2026-11-12
for cpu in x86_64 aarch64; do
    target=$cpu-pc-windows
    curl -fsSL --proto '=https' "$dist/rust-std-1.100.0-$target-gnullvm.tar.xz" -o "$cpu.tar.xz"
    curl -fsSL --proto '=https' "$dist/rust-std-1.100.0-$target-msvc.tar.xz" -o "$target-msvc.tar.xz"
done
```

## Rebuild and compare

Keep `kit` and `host` absolute. Disconnect the test host. The
[launcher](../../tools/rust-qa/prototype/offline/windows/recipient_trial.sh)
creates a fresh network namespace, scratch tree and temporary home per
command. The [build procedure](../../tools/rust-qa/prototype/offline/windows/recipient_build.sh)
checks the compiler and TAR hashes, restores a single Git commit, applies
the reviewed source changes and checks both source records. The package
phase can read the application outputs. Neither application build can
read the other's outputs, the producer checkout or its Cargo cache.

```bash
set -euo pipefail
umask 077
trial=$(mktemp -d)
for phase in x64 arm64 package; do
    bash "$kit/recipient_trial.sh" "$phase" "$kit" "$host" "$trial" 2>&1 | tee "$trial/$phase.log"
done
(cd "$trial/package" && sha256sum --strict -c -) <<'SUMS'
4da7ae28120feeb39c1c636340aa8abbc323305dcc1aeb9a92f89a2454c24b80  payload-x64.zip
7f112f918f25f0c2a1ad2877329d426a13b6844d723c327ca901c59b86b53c4d  payload-arm64.zip
SUMS
```

Use a new private trial root for a new build. Require a zero exit
for each phase, both final digests and both `msiRecipeMatched` values.
Preserve partial or failed attempts separately. The outer archives use
the original entry order and DOS timestamps. Those timestamps are
reproduction inputs and do not establish upload or access dates.

## What is reproducible

The observations below concern the original base64 projection. For
the other variant check [the additional catalog comparison](windows-fixtures-e2845a6c.md#reconstruct-the-historical-notices).

**Both complete Actions payloads matched after recompilation.**
The fresh build used the filtered inputs and seven JSON records
without a reference executable, MSI or portable package. The resulting
ten Windows images, two notice archives, both portable ZIPs and both
outer ZIPs matched. The one-commit comparison reproduced every MSI
recipe field on both targets. No MSI was bound. The separate x64
provider accepted the rebuilt payload with its original digest pin.
Two temporary polling wrappers returned failure after reporting the
correct hashes. A direct repeat without those wrappers exited zero.
Both rebuilt ZIPs passed `cmp` against the historical files. The
packaging log and x64 recipe comparison repeated byte for byte.

The private `IFW-e2845a6c-rebuild-evidence.zip` has SHA-256
`056db4ddd9e7d3bab270885c246d4a598d7b1f92a7ae52e64feb02c39be33673`.
All 27 entries passed readback. The `facts` directory contains the
seven original records. The four compiler reports in `fresh` belong
to the new builds. Keep this archive outside Git and separate from any
approved source delivery.

The application trials used the same Bubblewrap mounts as the launcher
with separate calls for the two architectures. The package phase used
the launcher directly. Both attempts to reuse application directories
stopped before the compiler started.

The first ARM64 trial put a two-job Cargo wrapper in a directory
without `rustc`. The archived builder derives PATH from the Cargo
directory, so the trial stopped before compilation. A symlink to the
verified host compiler beside the wrapper fixed it. A subsequent
strict comparison matched both ARM64 programs and rejected both raw
compiler receipts. The x64 originals also have path-sensitive receipts.

All four programs matched their original digests and their independent
LLD replays. The original kit's `comparable_receipt` check passed for
all four. It allows ordering and selected path-dependent differences
in Rust library and object hashes. Each object list changed order.
These were the counts from the clean application builds.

| Program | Link inputs | Different Rust library hashes | Listed native objects | Different object hashes after sorting |
| --- | ---: | ---: | ---: | ---: |
| x64 editor | 178 | 0 | 39 | 0 |
| x64 worker | 184 | 1 | 61 | 12 |
| ARM64 editor | 178 | 0 | 31 | 0 |
| ARM64 worker | 186 | 34 | 49 | 20 |

The original verification rules do not prove the reason for every
intermediate hash difference. Preserve both sets. The packaging
procedure checks the fresh images and normalized records before using
the **original JSON bytes** required by the historical packages.
Never attribute a hosted compiler receipt to a fresh build. The
starter, guard and message resource are independently cross-linked.
The installer receipts supply version `0.2.2526`, with the original
project builder left intact in the one-commit tree.

The separate control used archived application outputs. It regenerated
the inventory, both license archives, both portable ZIPs, the other
six Windows images, both outer ZIPs and both MSI recipes. Python zlib
did not match the hosted compression. The Node.js procedure matched
the original compressed streams for all eleven payload entries.

| Archive | SHA-256 |
| --- | --- |
| x64 notices | `d695f01315a6e3aab41c3256d860d901a7aa68fda9bf0e6fef818b38c6dede05` |
| ARM64 notices | `43a2e738c1f4f3693a4f0616dd92d164eef2365c94304794befe9dd3ec0fe4e1` |
| x64 portable | `5e8649671de9553024eddd94b863b32f36c6787746be18af805ac26f9544cd72` |
| ARM64 portable | `513b5124e784c35b521d9e06138a335f563a9df493ea592029b7ca1a5a9f2956` |

## Check the x64 installer handoff

On the isolated Linux x64 host, keep `trial` and `kit` from the
previous step. The original [one-commit provider](windows-recipient-e2845a6c.md#single-commit-x64-installer-recipe)
checks the regenerated ZIP with its **unchanged** digest pin.

```bash
set -euo pipefail
umask 077
private=$(mktemp -d)
cd "$private"
cp "$kit/recipient_msi.py" .
cp "$kit/facts/x64/msi.json" build.json
cp "$trial/package/payload-x64.zip" payload.zip
tar -xOf "$kit/filtered.tar" project.pack > project.pack
echo '387916b2ef0f3353af63afe6c4e01b3bea7955cb122d045477e05376da5c3d40  recipient_msi.py' | sha256sum --strict -c -
python3.13 -IB recipient_msi.py project.pack payload.zip build.json checkout > comparison.json
echo 'bea9b5ec51339df3ce46f21b58d47f3eb08fb421df48f820eb56c71db9d73cc7  comparison.json' | sha256sum --strict -c -
```

**Not run on Windows.** To bind locally, use just these four inputs
in a new directory on the [licensed, disconnected Windows x64 VM](windows-recipient-e2845a6c.md#repeat-native-binding-without-earlier-commits).
Follow that PowerShell command with the original independently built
179-file SDK and the verified local Rust installation. Require two
matching links, the original receipt and MSI SHA-256
`ea46cf2f49b6ba6db53ab561aaaa81f4d3d0571d4f0177fcb2d274a463755eff`.
The direct CLI trial and the 193-file diagnostic package cannot replace
this SDK. Do not install a replay output. Keep [original acceptance](candidate-e2845a6c.md)
and [operator clearance](source-duties-e2845a6c.md) separate.
