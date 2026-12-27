# Internal Windows x64 VM tool ZIP at e2845a6c

The [Linux producer](../../tools/rust-qa/prototype/offline/windows/vm_kit.py)
checks two fresh offline LLVM-MinGW builds against the [six Windows
tool comparisons](windows-vm-tools-e2845a6c.md). It places only the
following programs and two JSON receipts in a private ZIP. The
[workspace kit](windows-workspace-kit-e2845a6c.md), original MSVC
archives and installed product remain separate.

| Role in `vm.json` | Filename inside the VM ZIP |
| --- | --- |
| `endpoint` | `msi-session-endpoint.exe` |
| `worker` | `immich-folder-watch-worker.exe` |
| `upgrade` | `immich-folder-watch-upgrade.exe` |
| `probe` | `ifw-realtime-probe.exe` |
| `http` | `ifw-http-unit.exe` |
| `unit` | `ifw-realtime-unit.exe` |

The endpoint and the two tests have different compiler output names.
`vm.json` preserves those names and every digest. `source.json` binds
each role to the filename above. Never substitute the VM worker for
the identically named product file.

## Produce on disconnected Linux x64

Use Bash, Python 3.13, Git, GNU coreutils and a private filesystem
with hard links. Reserve 6 GiB of scratch space. Follow the [two
disconnected builds](windows-vm-tools-e2845a6c.md#reproduce-the-comparison)
using Rust 1.100.0, the verified x64 cross archives and the filtered
source projection. Preserve the restored project's Git object database.
The producer uses the original revision for source comparisons.

After the builds, mount the following inputs read-only in a fresh
disconnected environment with empty `/tmp` and no Cargo cache.

- Use `/plain` and `/observed` for the separate build directories.
  Keep both compiler streams and all observed link records. Include
  the original extracted `llvm` and `sysroot` in `/plain`.
- Keep the verified `/scratch/kit` and `/scratch/rebuild` as siblings.
  Supply the pinned Linux toolchain at `/host` and `llvm.tar.xz`
  and `x86_64.tar.xz` at `/inputs`.
- At `/extra` supply the four [verified VM archives](microsoft-operator-e2845a6c.md#repeat-the-binary-comparison)
  named `17383396239.zip`, `17383112566.zip`, `17382982861.zip` and
  `17382219864.zip`. The producer needs them only for static comparison
  after compilation. A missing original prevents verification.
- Mount the current observer's `rust` and `tools` trees below
  `/observer`. Use an empty, writable private directory at `/out`.

```bash
set -euo pipefail
umask 077
export PATH=/host/bin:/usr/bin:/bin HOME=/tmp LC_ALL=C.UTF-8
export CARGO_HOME=/tmp/cargo CARGO_NET_OFFLINE=true CARGO_TARGET_DIR=/tmp/target
cd /scratch/rebuild/project/rust
windows=/observer/tools/rust-qa/prototype/offline/windows
python3.13 -IB -m unittest discover -s "$windows" -p test_vm_kit.py
python3.13 -IB "$windows/vm_kit.py" --private \
  /plain /observed /scratch/kit /extra /host /inputs /out/vm.zip
echo 'da7217e59def69275235f4d139ea72ce03aae3b2ae777fca8b4be1eebd8e510e  /out/vm.zip' | sha256sum --strict -c -
```

## Input evidence

The four original ZIPs are hash-bound. The worker's `sources.json`
and the transport's `http-unit-sources.json` are byte-identical.
The [workspace checks](windows-workspace-kit-e2845a6c.md#what-the-two-receipts-cover)
apply to the same five ordinary, realtime and persistence graphs.
The producer also resolves the separate realtime manifest with the
reviewed workspace directory source. For `x86_64-pc-windows-gnullvm`
all 122 selected package identities and normal/build feature sets
match the original x64 MSVC graph. The producer checks lock checksums
for registry packages and the resolved manifest paths. The normalized
transport rows have SHA-256
`3621ae7a27d25ff2d8c35ac50e7c80a21f769893c6081363976011e9ab9536f0`.

**Source differences.** All five original endpoint inputs match.
Among the 108 transport inputs, three raw hashes differ. Two files
in the Windows report used CRLF, `audit-graph.py` and
`check-toolchain.py`. Reading their Git blobs and replacing LF with
CRLF reproduced those two exact hashes. The filtered source patch
changes `audit-graph.py` and `yaml/prepare.py`. Thus only two files
differ from the original Git checkout after accounting for line
endings. The producer keeps the original Git hashes in `sources`,
the two Windows hashes in `windowsCrlf` and the two filtered hashes
in `filtered`. It refuses unrelated changes.

The producer checks actual binary hashes, compiler units and the
[observed links](windows-vm-tools-e2845a6c.md#what-matched).
The historical upgrade and release probe have no equivalent full
Cargo streams. The two Linux builds must match each other for those
roles. The endpoint builds with rustc directly.

## Result and limits

Both freshly built archives matched byte for byte. The resulting ZIP
has 41,039,031 bytes and eight entries. Each uses
stored bytes, a flat ASCII name, Unix file mode `100600` and timestamp
1980-01-01 00:00:00. Entries are sorted by name. Both JSON documents
use sorted keys, two-space indentation and a final LF. The producer
checks both ZIP digests before hard-linking the result. It refuses to
overwrite an existing archive.

| Receipt | SHA-256 |
| --- | --- |
| `vm.json` | `733bad1984210bae1cd42deefce7bce1c0684588c40900c3bea01b1e50c1053f` |
| `source.json` | `83d92c2e0156f52e8dc8b703d5aa2e3d87a5d92731e2852618dfae08d1f96468` |

The [eight synthetic tests](../../tools/rust-qa/prototype/offline/windows/test_vm_kit.py)
passed under Python 3.12 and 3.13. Full COFF checks require 3.13.
The worker builds ran concurrently with two Cargo jobs each and took
302 seconds for the plain build and 297 seconds for the observed one.
Another independent tool build ran on the same host. A timed producer
run, including isolation and both ZIP writes, took 2.5 seconds on a
RAM filesystem. The existing
`hyper-util` unused `timer` warning remained.

Use the [separate guest verifier](../../tools/rust-qa/prototype/offline/windows/vm_guest.py)
with the exact product checkout. A portable preflight can verify the
archive without executing a Windows program. The command below passed
with both the original and the filtered checkout and all six images.
Keep the [separate notice archive](windows-vm-notices-e2845a6c.md) and
use the [local console procedure](windows-vm-guest-e2845a6c.md).

```bash
set -euo pipefail
umask 077
python3.13 -IB /observer/tools/rust-qa/prototype/offline/windows/vm_guest.py \
  check /out/vm.zip /scratch/rebuild/project
```

**Not run in the Cloud** were Windows DLL resolution, installed
upgrade, worker shutdown, session admission, HTTP, realtime and
system proxy behavior. Keep the [Windows acceptance](candidate-e2845a6c.md#windows-x64)
on an isolated licensed guest with synthetic inputs. Preserve the
[historical VM rights review](microsoft-operator-e2845a6c.md#windows-test-files)
and [source duties](source-duties-e2845a6c.md). This private ZIP has
no separate notice archive, source bundle, redistribution approval
or publication step.
