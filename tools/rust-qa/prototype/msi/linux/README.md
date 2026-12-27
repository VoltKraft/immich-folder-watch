# Build private Windows installers on Linux

Use a full checkout of the selected `rewrite/rust` commit on x86-64 Linux.
Keep all inputs and outputs private. The [candidate workflow](../../../../../.github/workflows/rust-candidate-windows.yaml)
covers both `x64` and experimental `arm64`. It never installs or publishes the package.
The [writer](../../../../rust-msi/Cargo.toml) uses locked Rust MSI and CAB crates.
The host needs Python 3.13 or later, Git, curl, the project's Linux Rust
toolchain, `msiinfo` and `7z` (Ubuntu packages `msitools` and `p7zip-full`).

## Build from cached inputs

For a complete local offline build use [build.sh](build.sh) at the root
of a fresh, full checkout per architecture. Supply a new directory outside
the checkout without spaces or commas. Install `zip`, GNU tar and a native
Linux C linker on the host. For example, with the input paths set locally,

```bash
bash tools/rust-qa/prototype/msi/linux/build.sh x64 "$destination" --offline \
  "$originals" "$rust_cache" "$llvm_inputs" "$writer_cargo_home"
```

- `originals` is the regular `originals.tar` pinned by the
  [Linux workflow](../../../../../.github/workflows/rust-candidate-linux.yaml).
- `rust_cache` is an existing `artifacts/rust` cache with the Linux host
  distribution in `toolchain-inputs` and target Rust standard library
  archive in `windows-services/target-inputs`.
- `llvm_inputs` holds `llvm.tar.xz` and `x86_64.tar.xz` or `aarch64.tar.xz`
  from the [cross compiler fetch step](../../gnullvm.py).
- `writer_cargo_home` holds the crates.io sparse registry index and
  all crate archives fetched for the locked MSI writer. Only the index
  and checksum-verified archives are copied to the private writer cache.

The script writes `compiled`, `payload`, `repeat` and `linked` under the
destination. For x64 it also produces the compiler source kit and
`payload/windows-package.json` for the local VM. Retain the matching
checkout, archives and build reports. Use `arm64` and a separate directory
for the experimental build. The following sections describe individual
steps for a prepared payload or a private workflow.

## Prepare each payload

Run commands from the repository root. Use a private working directory
outside Git and fresh output directories for each architecture.

```bash
set -euo pipefail
umask 077
revision=$(git rev-parse HEAD)
work=$(mktemp -d)
msi=tools/rust-qa/prototype/msi
bash tools/rust-qa/install-toolchain.sh x86_64-unknown-linux-gnu
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
export CARGO_HOME="$PWD/artifacts/rust/cargo-home"
export CARGO_TARGET_DIR="$work/writer"
manifest=tools/rust-msi/Cargo.toml
cargo fetch --locked --manifest-path "$manifest"
cargo build --release --frozen --manifest-path "$manifest"
writer="$CARGO_TARGET_DIR/release/ifw-msi"
arch=x64
python3 -IB "$msi/linux_support.py" "$arch" "$revision" "$work/support-$arch" --fetch \
  > "$work/support-$arch.json"
```

[linux_support.py](../linux_support.py) links each helper twice and compares
the results. The starter and process guard use Rust and generated Windows
imports. The event DLL contains resources only. The helpers use the Rust
`pc-windows-msvc` target ABI. Their Linux compilation reads the target's
Rust metadata and links with Linux `rust-lld`. No Windows build tools or
Windows SDK are invoked. The two applications use [LLVM-MinGW](../../../../../docs/rust/windows-gnullvm.md).

The three helper compiler records retain the reference Windows metadata
for byte compatibility. They describe the original recipe, including a
Windows linker path. Use the actual Linux tool hashes in the JSON report and
`build.json` under `linuxSupport`. The latter also records both links per
image and all six input digests. A helper record cannot establish that a
Windows host was used.

Use the workflow's application and portable package steps with
`$work/support-$arch` as the initial compiler directory. Keep both matching
application receipts, the starter and its receipt, and the original embedded
notices. For an existing authenticated payload, the driver repeats the
support builds itself. Point `inputs` at the matching directory containing

- `immich-folder-watch-windows-$arch.zip` from the two equal portable builds
- `message-resource/ImmichFolderWatchMessages.dll` and its `compiler.json`
- `process-guard/process-guard.dll` and its `compiler.json`
- `windows-package.json` if using the x64 source kit.

## Write and verify

```bash
inputs="$work/payload-$arch"
dest="$work/linked-$arch"
python3 -IB "$msi/linux.py" "$arch" "$revision" "$inputs" "$writer" "$dest" --fetch
(cd "$dest" && sha256sum --strict --check SHA256SUMS)
python3 -IB "$msi/linux.py" "$arch" "$revision" "$inputs" "$writer" "$dest" --verify
```

Omit `--fetch` with the pinned Rust standard library archive already under
`artifacts/rust/windows-services/target-inputs`. The option downloads a
missing archive to temporary storage and checks it against
[toolchain-inputs.json](../../../../../rust/toolchain-inputs.json).
For private Actions downloads append `--actions` to both driver commands.
Use `GITHUB_SHA`, `GITHUB_RUN_ID`, `SOURCE_ID` and `SOURCE_DIGEST` from
the same workflow and its initial project upload. Keep the payload's
`LICENSE` and `SOURCE.txt` and the x64 kit's package receipt. Verify original
upload digests, retention and access separately.

The driver stages the eleven ZIP members, the event DLL and the separate
embedded action in two fresh directories. It repeats the package and
companion builds and compares their hashes and independent readbacks.
`build.json` identifies the writer, source hashes, command, full revision,
first-parent version, stable upgrade family, product and package codes, and
all verified files. `companion.zip` includes the installed file inventory,
portable and installer SPDX documents, event and guard sources and receipts.
Keep both, `prototype.msi`, `LICENSE`, `SOURCE.txt` and `SHA256SUMS` together.

Verification invokes neither the writer nor the Windows images. With `-`
in place of `"$writer"`, the writer hash remains a recorded input. The
readback checks the actual MSI, CAB and companion against the checkout and
payload. It cannot prove the original build execution. For a fresh build
comparison, repeat the build in another directory and compare the products.

```bash
python3 -IB -m unittest discover -s "$msi" -p test_linux.py
python3 -IB -m unittest discover -s tools/rust-qa/prototype/offline -p test_candidate_binaries.py
```

Complete x64 runtime checks on the [local Windows VM](../../../windows-local/README.md).
ARM64 requires only a successful build. Keep historical installer checks
paired with their own revisions and tools.

## Verify the offline x64 rebuild

Use [rebuild.py](rebuild.py) from a later observer checkout with the
[private x64 pins](../../../../../docs/rust/candidate-artifacts.md#windows-x64-at-55eead68).
Pass `--product 2930` to both commands for `55eead68` or `--product 2862`
for [239ac522](../../../../../docs/rust/candidate-artifacts.md#windows-x64-at-239ac522). Keep the old
default `2858` only for [historical inputs](../../../../../docs/rust/candidate-artifacts.md#windows-x64-at-ac066754).
Use the same selection throughout.

| Selection | Product | First parent | Private MSI version |
| --- | --- | --- | --- |
| `2858` | `ac066754` | `9d5307ff` | `0.2.2858` |
| `2862` | `239ac522` | `9472ee36` | `0.2.2862` |
| `2930` | `55eead68` | `2af07920` | `0.2.2930` |

Pass the full, clean product checkout as `full`, the original
offline work directory as `original`, and the separately extracted
`windows-x64-sources.tar` directory as `kit`. Retain the original TAR,
compiler ZIPs, compiled helpers, writer, payload and linked outputs.
Use Linux x86-64, a compatible Python and compression library, the pinned
Linux Rust toolchain, both cross archives and a separate private scratch
directory. Keep all original inputs read-only.

```bash
set -euo pipefail
umask 077
observer="$PWD/tools/rust-qa/prototype/msi/linux"
product=2930
python3 -IB -m unittest discover -s "$observer" -p test_rebuild.py
python3 -IB "$observer/rebuild.py" "$full" "$original" "$kit" --product "$product" --preflight
```

Preflight checks the source TAR, all extracted files against the pinned
manifest, the original archives, helper hashes, writer sources, receipts,
MSI and companion. It requires the complete first-parent history with
the selected count, tree and predecessor. The kit restores a
separate one-commit checkout for its application builds. Leave its shallow
boundary intact. Preflight alone supplies no new compilation evidence.

After successful preflight, use a fresh, space-free `scratch` path and
the verified `llvm_inputs` directory from the build. Use a separate,
trusted, offline Cargo cache for the writer. Never execute a writer selected
from an unauthenticated download.

```bash
export PATH="$full/artifacts/rust/toolchain/bin:$PATH"
export CARGO_NET_OFFLINE=true
python3 -B "$kit/replay.py" --work "$scratch/replay" --cross-inputs "$llvm_inputs"
CARGO_HOME="$writer_cargo_home" CARGO_TARGET_DIR="$scratch/writer" \
  cargo build --frozen --release --manifest-path "$full/tools/rust-msi/Cargo.toml"
writer="$scratch/writer/release/ifw-msi"
read -r digest _ < <(sha256sum "$writer")
python3 -IB "$observer/rebuild.py" "$full" "$original" "$kit" \
  --product "$product" --replay "$scratch/replay" --writer "$writer" --writer-sha256 "$digest" \
  --output "$scratch/rebuilt" > "$scratch/verification.json"
```

The verifier checks both compiler output locations and repeats the kit's
PE and link comparison. It retains both sets of receipt hashes. Rust
archive metadata can depend on the build directory, so the reconstructed
ZIP uses the two fresh application images with the original compiler
receipts and original notice archive. It rebuilds the three helpers from
the product tree, runs the original Linux driver twice through its normal
build path, and separately verifies the result. The portable ZIP, MSI and
companion must match the original SHA-256 values exactly. Only the writer
ELF digest may differ in the build receipt. The explicit digest binds the
writer selected for this run. Keep its separate compilation evidence.

This check cannot establish authorship of a supplied replay directory,
independent recipient access, regeneration of notice texts, Windows runtime
behavior or distribution approval. Retain the full original and replay
directories with their private records.
