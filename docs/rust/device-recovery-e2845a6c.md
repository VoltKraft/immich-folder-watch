# Windows x64 device recovery at `e2845a6c`

**Compiled and staged on Linux. Native tests not run.** This diagnostic
belongs to the [x64 candidate](candidate-e2845a6c.md#windows-x64) on the
local offline Windows VM. Keep both files in their own private directory.
Never install or package the diagnostic. Use the original product ZIP for
the ordinary editor and the worker in all five cases. Review
[access and previous downloads](candidate-access-e2845a6c.md) before any
transfer. The earlier MSVC diagnostic for `07e3a7ef` remains a separate control.

## Reproduce the diagnostic offline

Start from a completed [filtered Windows replay](windows-filtered-e2845a6c.md#cross-build-offline).
Keep `kit/reference/desktop.json` and `rebuild` with its restored Git
checkout, source record, compiler outputs, target cache, LLVM-MinGW and
sysroot. On the Linux x64 host set `replay` to the absolute path of their
parent and `host` to the pinned Rust 1.100.0 toolchain directory containing
`bin/rustc` and `bin/cargo`. Use a merged-`/usr` system with Git, Python
3.13, Bubblewrap, private user namespaces and a private executable temporary
filesystem with at least 2 GiB free. Use an LF checkout of `rewrite/rust`
for the observer and record its full revision. Set `verified_directory` to
an absent path under a private directory outside the package and replay.

```bash
set -euo pipefail
umask 077
git rev-parse HEAD
qa=tools/rust-qa/windows-device-recovery
sha256sum --strict -c - <<'SUMS'
073801aece2d55383d2358dd32dffa6d136bb5feb8692115d217e2a0f660d5c3  tools/rust-qa/windows-device-recovery/build.py
ab93629ff76eb913cbd8e2945e2ecebbcebdc5077138ccdcef7819e5889f6a8e  tools/rust-qa/windows-device-recovery/device_qa.rs
4731a3f3c1136be1d9774571840db2728cfaecf1dbedcbf7bedd9a05298ece21  tools/rust-qa/windows-device-recovery/filtered.py
SUMS
python3.13 -IB "$qa/filtered.py" "$replay" "$host" "$verified_directory"
```

The [builder](../../tools/rust-qa/windows-device-recovery/filtered.py)
mounts the replay and host compiler read-only in a disconnected namespace.
It copies the target cache and instruments a fresh desktop copy.
`observerRevision` pins the original instrumentation in `build.py` and
`device_qa.rs` at `e2845a6cfe4b4f342c2170cfa41317ab2933a243`. The
`qaSha256` dictionary records those two files and the separate Linux
builder `filtered.py` by their LF hashes above. Record the observer checkout
separately so the host can replay the same Windows guest supervisor.

The modified files have these SHA-256 values in `changedSha256`.

| Desktop file | SHA-256 |
| --- | --- |
| `Cargo.toml` | `286c7a37b7660d6d4b5be4f61ed55ce79a39be6659d442a6a594513bb5f8086f` |
| `src/main.rs` | `5e61492e93a1f8f914b468c39b79a17d3c84a57d67cdc75e8f14b55fa1d9adf5` |
| `src/graphics.rs` | `4592baeda2e1eaff6dff238cab80b57dc705f36615a02c62c8e3b85ad0fb928c` |
| `src/device_qa.rs` | `ab93629ff76eb913cbd8e2945e2ecebbcebdc5077138ccdcef7819e5889f6a8e` |

Two builds from separate copies of the same filtered cache produced
identical executables and compiler receipts. Both links reproduced their
PE byte for byte. The check covered 43,464 archive entries. Across the
162 compiler units only `windows v0.62.2` added `Win32_System_WindowsProgramming`.
The 39 native object records matched after sorting. The diagnostic
imports 398 functions across the same 29 DLLs. Three added functions
check the VM and standard user, `GetComputerNameW`, `GetUserNameW` and
`IsUserAnAdmin`. The ordinary editor retained its original digest and
lacked the `IFW_QA_DEVICE` marker. Existing egui and linker warnings remain.

## Verify the pair and use the local VM

Use the [verified transfer and Windows setup](candidate-e2845a6c.md#windows-x64)
for `windows_iso`, `python_zip`, `product_zip`, `package_receipt`, `controls`
and `results`. Keep `verified_directory` from the build. Check the two
files before starting the VM. Leave both environment variables set until
after replay. The first block only checks inputs.

```bash
set -euo pipefail
umask 077
vm=tools/rust-qa/windows-local/desktop-connection
export IFW_QA_DEVICE_INPUT="$verified_directory"
export IFW_QA_DEVICE_COMPILER_SHA256=f7f05007f210980ef8350d2488d547503907003e7a37515ebf440c451dff2ae6
(cd "$verified_directory" && sha256sum --strict -c - <<'SUMS'
f7f05007f210980ef8350d2488d547503907003e7a37515ebf440c451dff2ae6  compiler.json
3985d81f997b50cbb26551c88383862e5bd1f0f6b6bc746f40c4a841b42bbdf8  immich-folder-watch.exe
SUMS
)
python3.13 -IB - "$vm" "$product_zip" "$package_receipt" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import device_recovery as device
import verify_snapshot_batch as replay
pin, entries = replay.package(Path(sys.argv[2]), Path(sys.argv[3]))
device.check_package(pin['revision'], pin['packageSha256'], entries)
if pin['revision'] != device.FILTERED_REVISION:
    raise ValueError('Expected the e2845a6c product')
print(pin['revision'], device.diagnostic(pin['revision'])[2]['executableSha256'])
PY
```

Expect the full product revision and the diagnostic digest beginning
`3985d81f`. On Python 3.12 and 3.13 the offline checks verified the
original portable ZIP and repeated the 16-entry observer inventory
with three product files. An initial manual comparison supplied all ten
ZIP entries and correctly failed. The observer stages the editor, worker
and revision from that ZIP. The diagnostic and compiler receipt are
separate DVD entries.

On the healthy encrypted host use a fresh Windows Server 2025 x64
Desktop Experience snapshot with 3072 MiB RAM. Keep the
[host reserves and guest restrictions](../../tools/rust-qa/windows-local/README.md).
Use the standard `ifw-ui` console and synthetic profiles. Run separately
from the other desktop cases. Keep the same observer checkout and order
for replay.

```bash
inputs=("$product_zip" "$package_receipt" "$results/device-recovery")
python3.13 -B "$vm/snapshot_batch.py" "$windows_iso" "$python_zip" \
  "${inputs[@]}" device-recovery --controls "$controls" --ram 3072
python3.13 -B "$vm/verify_snapshot_batch.py" "${inputs[@]}" device-recovery \
  --controls "$controls" --ram 3072
```

Require the [five expected observations](../../tools/rust-qa/windows-device-recovery/README.md#expected-observations),
unchanged settings and original worker, native COM1 results, successful
shutdown and verified cleanup. Only the diagnostic may force a failed
device request or remove its own idle WARP device. The native run, graphics observations
and snapshot replay remain **not run**.
