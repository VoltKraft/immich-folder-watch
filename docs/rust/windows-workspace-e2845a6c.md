# Windows x64 workspace cross-build at e2845a6c

An isolated Linux x64 build reproduced the **selection of all 44 Windows
test programs** in the [original private QA ZIP](candidate-e2845a6c.md#verify-the-transfer)
with LLVM-MinGW. The original MSVC images remain separate evidence.
No Windows program ran. The trial did not produce VM handoff media.

## Reproduce the two builds

Use Bash, Python 3.13, Bubblewrap, the host tools and the verified
Linux Rust 1.100.0 compiler and two cross archives from the
[filtered Notebook trial](windows-notebook-e2845a6c.md#reproduce-the-isolated-compile).
Follow that trial through `kit/replay.py --work /scratch/rebuild`
and the `rebuild/sources.json` hash comparison. Stop before compiling.
Reserve at least 6 GiB and keep private copies of the original evidence.
Do not mount the original Windows ZIP during compilation.

Run the commands below twice in separate disconnected Linux environments
with fresh `/scratch/work` directories. Each uses the identical filtered
checkout at `/scratch/rebuild/project`. The second mounts the
[observer](../../tools/rust-qa/prototype/offline/windows/workspace_gnullvm.py)
under its matching repository path in that disposable checkout.
Set `observe` to `no` and then `yes`. Supply Rust at `/host` and the
verified LLVM-MinGW and target archives at `/inputs`. Use an empty
temporary home. The trial shared read-only mounts of the extracted
`llvm` and `sysroot` in the second environment. The commands below
extract them independently into the same paths.

```bash
set -euo pipefail
umask 077
export PATH=/host/bin:/usr/bin:/bin HOME=/tmp LC_ALL=C.UTF-8
cd /scratch/rebuild/project
root=$PWD
work=/scratch/work
target=x86_64-pc-windows-gnullvm
mkdir -p "$work"
mkdir "$work"/{home,llvm,sysroot}
export HOME="$work/home" CARGO_HOME="$work/home/cargo" CARGO_TARGET_DIR="$work/target"
export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=2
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
export CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_RUSTFLAGS="$CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_RUSTFLAGS -Clink-arg=-Wl,-s,--no-insert-timestamp,--build-id=none"
export CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0
if [[ $observe == yes ]]; then
mkdir "$work/captures"
cat > /tmp/ifw-rustc <<'WRAP'
#!/bin/bash
case " $* " in
  *" --test "*|*" --crate-name snapshot_rows "*) exec python3.13 -IB /scratch/rebuild/project/tools/rust-qa/prototype/offline/windows/workspace_gnullvm.py capture "$@" ;;
  *) exec "$@" ;;
esac
WRAP
chmod 700 /tmp/ifw-rustc
export RUSTC_WRAPPER=/tmp/ifw-rustc
fi
cd rust
cargo test --workspace --all-targets --frozen --target "$target" --no-run \
  --message-format=json-render-diagnostics >"$work/compiler.jsonl" 2>"$work/compile.log"
cargo build --frozen --release --target "$target" -p ifw-persistence --example snapshot_rows \
  --message-format=json-render-diagnostics >"$work/snapshot-compiler.jsonl" 2>"$work/snapshot.log"
```

Preserve each `work` directory before closing its environment. Keep
the first build's extracted LLVM-MinGW tree. From the current observer
checkout set `plain` and `observed` to the two build directories,
`kit` to the verified filtered kit directory and `workspace_zip` to
the [original ZIP](candidate-e2845a6c.md#verify-the-transfer). Use only
the trusted local compiler streams and their own link records. Keep
`kit` and `rebuild` as siblings for the source hash check.

```bash
set -euo pipefail
umask 077
windows=tools/rust-qa/prototype/offline/windows
python3.13 -IB -m unittest discover -s "$windows" -p test_workspace_gnullvm.py
python3.13 -IB "$windows/workspace_gnullvm.py" "$plain" "$observed" "$kit" "$workspace_zip" > workspace.json
sha256sum workspace.json
```

## What the comparison measures

The observer matches the package, target name and kind, feature list,
test flag, optimization, debug assertions and overflow checks for every
Cargo compiler artifact. This covers 214 records for the test profile
and 62 for the release reader. Test compiler paths differ and the
cross-build disables debug information. It keeps debug assertions and
overflow checks for tests. The original Windows test build emitted
level-two debug information.

- The 43 harnesses cover 18 integration tests, 13 examples, eight library
  targets and four binary targets. `account_history` is both an example
  and a test. Keep both. Three non-test binary outputs in the test stream
  were also excluded by the Windows selector.
- `snapshot_rows.exe` is the separate release reader. Its test-profile
  counterpart is one of the 13 example harnesses.
- Across the 44 MSVC images, 26 import nine and 18 import twelve VC
  symbols. **None of the 44 LLVM-MinGW images imports the VC runtime**.
  Each imports 45 to 59 system UCRT symbols. Both sets of 43 test
  harnesses import USERENV. The cross-build allows only
  `GetUserProfileDirectoryW` there, beyond the existing product import
  allowlist. The release reader omits USERENV. All 44 new images have
  empty delay-import directories.

## Link evidence and limits

Both successful builds emitted identical names and bytes for all 44
selected images. SHA-256 of `workspace.json` was
`89fdb2fea25c33ed413574491e66ebd45413ccf614a943181cf8c90e58f73433`.
The six observer tests passed with Python 3.12 and 3.13. Use 3.13 for
the archive inspection. A preliminary `RUSTC_WORKSPACE_WRAPPER` trial
changed Cargo hashes and filenames and lost the jobserver pipe.
The successful observer uses `RUSTC_WRAPPER` and forwards the pipe.
The existing unused `timer` warning in `hyper-util` remains.

The observed links generated maps and LLD reproduction archives while
building each image. The observer checked 3,701 link inputs and 504,317
archive entries counting repeats. No digest matched the 34 known
Microsoft reference objects. All 20 distinct native archive and startup
inputs matched the pinned toolchain and the editor or worker receipts.
The archive called `libmsvcrt.a` matches the reviewed UCRT import archive.
These checks do not exclude every possible static contribution.

Of 62 distinct non-Rust object basenames in the maps, only
`lib64_libmingwex_a-isnan.o` was absent from the product maps. Seventeen
links retained 39 bytes each. The sole member with that name in the
verified `libmingwex.a` had 2,393 bytes and SHA-256
`616fad7e9194350aeea89bd9e62d2c024d1f6116993991b03957d11e32a4ecb9`.
The corresponding [MinGW source](https://github.com/mingw-w64/mingw-w64/blob/6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875/mingw-w64-crt/math/isnan.c)
matches Git blob `57423c2930fd57c7db13ff158d37a0ba490bf059`.
It carries a public domain dedication with `DISCLAIMER.PD`.
Keep the [MinGW notices and source review](mingw-rights.md). The map
comparison uses basenames. It neither regenerates this object from C
nor verifies each bundled object in Rust archives by source.

## Before replacing the VM input

The source projection in `rebuild/worker-sources.json` differs from
the archived `workspace-sources.json` at `target`, `graph`,
`normalBuildGraph`, `realtimeGraph` and `yamlInputs`. The last difference
is the hash of `tools/rust-qa/yaml/prepare.py`. The Linux host
projection does not certify the new Windows target graph.
[Source verification](../../tools/rust-qa/workspace_sources.py) needs
a reviewed graph for this target. The [VM consumer](../../tools/rust-qa/windows-local/workspace.py)
requires MSVC and checks the manifest, compiler streams and source
receipt. Bind the new target, paths, compiler, sources and `applyPeer`
to their own verified receipt before using it. Preserve all original
[Microsoft checks](microsoft-operator-e2845a6c.md#windows-test-files)
and [source duties](source-duties-e2845a6c.md).

**Not run** on Windows were DLL resolution, the 43 harnesses, the TLS
peer, short-name cases and the release snapshot reader. Use the
[Windows x64 procedure](candidate-e2845a6c.md#windows-x64) on a
licensed isolated VM with synthetic inputs after the new receipt and
runner are ready. The current procedure still expects the original
ZIP. No transfer or redistribution is approved by this comparison.
