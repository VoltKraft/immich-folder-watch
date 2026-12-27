# Internal Windows x64 workspace ZIP at e2845a6c

Two fresh disconnected Linux x64 builds generated the same
**178,945,469-byte ZIP** for private VM testing. It contains 43 Rust
test harnesses, the release snapshot reader and two JSON receipts.
Keep the [original MSVC comparison](windows-workspace-e2845a6c.md)
and [candidate media](candidate-e2845a6c.md) separate. Neither an
installer nor the original VM inputs changed. No public delivery,
Windows execution or redistribution approval follows from this test.

## Produce on Linux x64

Use Bash, Python 3.13, GNU coreutils, Cargo and Rust 1.100.0 and the
verified LLVM-MinGW and target archives. Prepare a disconnected
disposable host with an empty home, no preexisting Cargo cache and a
private filesystem with hard links. Allow at least 7 GiB of scratch
space and keep the original evidence outside the builds.

1. Complete [both workspace builds](windows-workspace-e2845a6c.md#reproduce-the-two-builds)
   with the [filtered kit](windows-filtered-e2845a6c.md). Retain
   `/scratch/kit`, `/scratch/rebuild` and the first build directory
   `/scratch/work`, including its `llvm` and `sysroot` trees. Supply
   the second build directory at `/observed` with all 44 capture files.
   Both compiler streams must still refer to the same original build
   paths. The producer rejects a shared build directory or executable.
2. In a separate disconnected environment expose these directories
   read-only at the paths above. Mount the host toolchain at `/host`,
   the verified `llvm.tar.xz` and `x86_64.tar.xz` at `/inputs` and the
   [original Windows workspace ZIP](candidate-e2845a6c.md#verify-the-transfer)
   at `/original.zip`. Its SHA-256 must be
   `e7441f8353ba73304181d120527e9f609fc2b20c7f548d3fa11e91cb20aec01e`.
   The original is used only for static comparisons after compilation.
3. Supply the current observer's `rust` and `tools` trees read-only
   below `/observer`. Use an empty, private, writable `/out` directory
   with at least 400 MiB free. The producer requires `--private` and
   refuses to overwrite an existing destination.

```bash
set -euo pipefail
umask 077
export PATH=/host/bin:/usr/bin:/bin HOME=/tmp LC_ALL=C.UTF-8
export CARGO_HOME=/tmp/cargo CARGO_NET_OFFLINE=true CARGO_TARGET_DIR=/tmp/target
cd /scratch/rebuild/project/rust
windows=/observer/tools/rust-qa/prototype/offline/windows
python3.13 -IB -m unittest discover -s "$windows" -p test_workspace_kit.py
python3.13 -IB "$windows/workspace_kit.py" --private \
  /scratch/work /observed /scratch/kit /original.zip /host /inputs /out/workspace.zip
echo 'a57ec9164e73cc9aca7add0d176782a7bd005ce70be8e229f44b18bf65407698  /out/workspace.zip' | sha256sum --strict -c -
```

The [producer](../../tools/rust-qa/prototype/offline/windows/workspace_kit.py)
writes two temporary ZIPs and checks both digests before creating the
final hard link. All 46 names are flat, ASCII and sorted. ZIP members
use stored bytes, the timestamp 1980-01-01 00:00:00 and Unix file mode
`100600`. The archive has no comments or extra fields. JSON uses sorted
keys, two-space indentation and a final LF. The archive comparison
passed on all three CLI runs. The seven [producer tests](../../tools/rust-qa/prototype/offline/windows/test_workspace_kit.py)
passed under Python 3.12 and 3.13. Full COFF inspection needs 3.13.

### Recorded times

Both builds used two Cargo jobs and overlapped on the Linux host.
Cargo reported 69 seconds for the plain test harnesses and 82 seconds
for their release snapshot reader. The observed build took 94 and 67
seconds respectively. The existing `hyper-util` unused `timer` warning
appeared in both test builds. A separate timed producer run took 6.1
seconds including isolation setup and both ZIP writes on the RAM
filesystem. These timings exclude initial source staging and native
guest tests. The temporary archives were removed after comparison.

## What the two receipts cover

- `workspace.json` has SHA-256
  `89fdb2fea25c33ed413574491e66ebd45413ccf614a943181cf8c90e58f73433`.
  Both builds reproduce the [44 previously inspected images](windows-workspace-e2845a6c.md#link-evidence-and-limits)
  by filename and digest. The producer regenerates this report
  directly from the two builds, captures and original comparison files.
- `source.json` has SHA-256
  `e82e18a796b71f9f5e43f78e52f2414c6b1c00e5e4a78743b064550f80b5bf70`.
  It binds the product revision, `x86_64-pc-windows-gnullvm`, the first
  report and `distributionApproved=false`. It identifies the Cargo
  and rustc executables, both cross archives, 60 target library files
  and five LLVM-MinGW tool and library files. The compiler comparison
  sorts the 214 test and 62 release artifact identities separately,
  retaining their multiplicities. Parallel message order can vary.
- The producer verifies 413 files below `rust`, 27 below
  `tools/rust-qa/yaml`, all 181 vendor packages, reconstructed
  `hyper-util` and the lock and review inputs. It checks every one
  of the original 190 TLS peer inputs and the compiler manifest,
  entry point and test kind in both builds. `applyPeer.program` selects
  `native_http-6c0301c9101fb0e9.exe`.
- Cargo resolves the five graphs afresh for the Windows GNU LLVM
  target with frozen dependencies. The ordinary and realtime profiles
  each yielded 140 external metadata rows and 140 normal/build rows.
  The persistence selection yielded 47 normal/build rows. All five
  matched the reviewed Windows x64 MSVC features. No resolution-only
  package entered the normal/build graphs. The original host receipt
  remains a Linux projection. The comparison allows only the reviewed
  YAML reader change outside the target and graph fields.

Use the [separate VM notice supplement](windows-vm-notices-e2845a6c.md)
for this ZIP and the six other VM programs. Keep the original archive
bytes and the corresponding source materials.

## Scope of the result

Run the [separate VM procedure](windows-workspace-guest-e2845a6c.md)
against this exact ZIP and the original product inputs. The producer
does not exercise processes on Windows, loaded DLLs, NTFS short names,
storage snapshots or TLS trust. **Those native tests remain unexecuted
in the Cloud.** Keep [source duties](source-duties-e2845a6c.md),
[original VM file rights](microsoft-operator-e2845a6c.md#windows-test-files)
and the [Windows x64 acceptance](candidate-e2845a6c.md#windows-x64)
open independently. Use only a licensed, isolated guest with synthetic
profiles and media.
