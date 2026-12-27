# Windows x64 VM tools at e2845a6c

An isolated Linux x64 build produced all six remaining VM test programs
with LLVM-MinGW. None imports a VC runtime directly. Together with the
[44 workspace programs](windows-workspace-e2845a6c.md) and
[Job Notebook](windows-notebook-e2845a6c.md) this gives a source build
option for each of the 51 VC-dependent Windows test programs. The
original [MSVC files and their obligations](microsoft-operator-e2845a6c.md#windows-test-files)
remain separate. No Windows program ran and no package changed.

| VM tool | Original VC symbols | New VC symbols | New system UCRT symbols | All new direct imports |
| --- | ---: | ---: | ---: | ---: |
| Prototype worker | 12 | 0 | 57 | 274 |
| Upgrade client | 9 | 0 | 43 | 127 |
| Session endpoint | 9 | 0 | 43 | 135 |
| HTTP unit tests | 9 | 0 | 45 | 196 |
| Realtime unit tests | 9 | 0 | 45 | 146 |
| Realtime probe | 9 | 0 | 43 | 164 |

## Reproduce the comparison

Follow the [workspace preparation](windows-workspace-e2845a6c.md#reproduce-the-two-builds)
twice, using separate empty `/scratch/work` directories. Use the same
verified filtered sources, Rust 1.100.0 Linux x64, Python 3.13,
LLVM-MinGW and Windows x64 target. Stop after exporting
`CARGO_INCREMENTAL=0`. Both builds run offline with empty Cargo homes,
no access to the original MSVC binaries and no Windows execution.
Mount the workspace and [VM observers](../../tools/rust-qa/prototype/offline/windows/vm_gnullvm.py)
at their repository paths inside the disposable checkout for the second
build. Set `observe=no` for the first and `observe=yes` for the
second build. Keep the two `work` directories for comparison.

```bash
set -euo pipefail
umask 077
compiler=(rustc)
if [[ $observe == yes ]]; then
mkdir "$work/captures"
cat > /tmp/ifw-rustc <<'WRAP'
#!/bin/bash
case " $* " in
  *" --test "*|*" --crate-name immich_folder_watch_worker "*|*" --crate-name immich_folder_watch_upgrade "*|*" --crate-name ifw_realtime_probe "*|*" --crate-name msi_session_endpoint "*) exec python3.13 -IB /scratch/rebuild/project/tools/rust-qa/prototype/offline/windows/vm_gnullvm.py capture "$@" ;;
  *) exec "$@" ;;
esac
WRAP
chmod 700 /tmp/ifw-rustc
export RUSTC_WRAPPER=/tmp/ifw-rustc
compiler=("$RUSTC_WRAPPER" rustc)
fi
cd "$root/rust"
cargo_vm() {
  stem=$1
  shift
  cargo "$@" --target "$target" --message-format=json-render-diagnostics >"$work/$stem.jsonl" 2>"$work/$stem.log"
}
"${compiler[@]}" --edition=2024 -C opt-level=2 --target "$target" --sysroot="$work/sysroot" \
  -Clinker="$CC_x86_64_pc_windows_gnullvm" -Clink-arg=-Wl,-s,--no-insert-timestamp,--build-id=none \
  --remap-path-prefix="$root=/ifw/source" "$root/tools/rust-qa/instance/cross-session/msi_endpoint.rs" \
  --out-dir "$work" --crate-name msi_session_endpoint -Cextra-filename= 2>"$work/endpoint.log"
cargo_vm worker build --frozen --release -p immich-folder-watch --bin immich-folder-watch-worker
cargo_vm upgrade build --frozen --release -p immich-folder-watch --bin immich-folder-watch-upgrade
cargo_vm http test --frozen -p ifw-http --features realtime --lib --no-run
cargo_vm unit test --frozen --manifest-path ../tools/rust-qa/realtime/Cargo.toml --no-run
cargo_vm probe build --frozen --release --manifest-path ../tools/rust-qa/realtime/Cargo.toml
```

From the current observer checkout set `plain` and `observed` to the
two work directories and `kit` to the verified kit beside `rebuild`.
Set `extra` to the private directory of [verified VM archives](microsoft-operator-e2845a6c.md#repeat-the-binary-comparison).
The verifier uses the four originals named `17383396239.zip`,
`17383112566.zip`, `17382982861.zip` and `17382219864.zip`.
Use only these trusted archives and your own compiler outputs.

```bash
set -euo pipefail
umask 077
windows=tools/rust-qa/prototype/offline/windows
python3.13 -IB -m unittest discover -s "$windows" -p test_vm_gnullvm.py
python3.13 -IB "$windows/vm_gnullvm.py" "$plain" "$observed" "$kit" "$extra" > vm.json
sha256sum vm.json
```

## What matched

All five inputs in the original endpoint receipt matched. For the
transport, 105 of 108 source hashes matched. The filtered kit changes
`audit-graph.py`, `check-toolchain.py` and `yaml/prepare.py`, each
verified against its own filtered hash. Both transport commands used
the project workspace's reviewed offline Cargo sources.

The 168 worker compiler units matched the MSVC receipt including
features, host classification and native build directives after
accounting for the target triple. Both test streams matched the archived
Cargo selection, 136 artifacts for HTTP and 138 for realtime. The
upgrade client and release probe yielded 168 and 138 artifacts
respectively. The originals lack equivalent Cargo streams for those
two release builds.

All six images matched byte for byte between the plain and observed
cross-builds. The SHA-256 of `vm.json` was
`733bad1984210bae1cd42deefce7bce1c0684588c40900c3bea01b1e50c1053f`.
The six VM verifier tests passed with Python 3.12 and 3.13.
The [link checks](windows-workspace-e2845a6c.md#link-evidence-and-limits)
covered 750 link inputs and 78,374 archive entries counting repeats.
No digest matched any of the 34 known VC reference objects. All
20 distinct native archive and startup inputs matched the original
product link receipts. All 61 distinct non-Rust object basenames
occurred in those maps. The additional workspace `isnan` object did
not occur. This comparison checks the known references and mapped
names. It cannot certify the origin of every linked byte or establish
a right of redistribution.

The new worker has SHA-256
`50b790e18bf073991ec3be8dd17e2b0de48bb82136e1e4f2c9edcf3f0f321994`.
It differs from both the original VM worker and the installed product
despite the common filename and the product's matching import counts.
Use the verified product receipt for installation.

## Before changing the VM

Keep the original [candidate procedure](candidate-e2845a6c.md#windows-x64)
unchanged. The [endpoint build](../../tools/rust-qa/instance/cross-session/build_msi_endpoint.py)
requires a native host. The [replay](../../tools/rust-qa/instance/cross-session/replay_atomic_config.py)
checks its MSVC receipt. The [transport builder](../../tools/rust-qa/realtime/run.py)
and [guest consumer](../../tools/rust-qa/realtime/guest.py) require
reviewed graphs, matching source hashes and Windows compiler paths.
The [private producer](windows-vm-kit-e2845a6c.md) now checks the
alternative graphs, target, compiler and all six program names. Keep the
[separate notices](windows-vm-notices-e2845a6c.md) with the test
material. Preserve the historical inputs and their checks.

**Not run** on Windows were DLL resolution, endpoint session and
atomic configuration checks, upgrade handover, worker shutdown, HTTP
and realtime tests, proxy access and realtime sessions. Use a licensed
isolated Windows x64 VM and synthetic inputs for the [additional
trials](windows-vm-guest-e2845a6c.md). Perform the privileged handover
and two-session checks separately with the original inputs. Keep the existing
[source obligations](source-duties-e2845a6c.md) and operator review.
