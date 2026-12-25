# Reviewed sources for the regular Rust kits

This page records the first three reductions. For the current eleven
archives, checks and decisions use the [regular kit review](cargo-regular-2.md).
Run the original comparisons below on the specified historical revision.

The [ordinary Linux and Windows inputs](license-build-01bab378.md)
use the tested reductions as of `b9a91db0`. They apply to the offline
worker and GUI directory sources, the combined review and both kit
assemblers. The [technical source decisions](cargo-notice-review-07e3a7ef.md#review-of-the-last-17-keys)
for earlier archives remain separate. This does not authorize distribution.

## What changes in the kits

- [libc 0.2.191](cargo-libc-resolution.md). Remove all eight QNX source
  files and replace the entire Linux ioctl number implementation,
  including the platform table and the kernel-derived comments and checks.
  The [replacement](../../tools/rust-qa/prototype/offline/libc_ioctl_trial.rs)
  assembles four bytes using the [user-space request layout](https://docs.kernel.org/driver-api/ioctl.html).
  The sequence, group, low size byte and high size byte including access
  flags make up the 32-bit value. The Linux code rejects architectures
  outside the two little-endian 64-bit GNU targets. This implementation
  was written with knowledge of the disputed source. It is not a
  clean-room claim or a general libc replacement. Only valid request
  fields are supported. Truncation for invalid calls in optimized builds
  may differ. No device requests were issued.
- [quick-xml 0.41.0](quick-xml-resolution.md). Remove the entire optional
  HTML resolver and its table. Keep the XML resolver. The feature still
  exists so a later request for HTML causes an explicit compilation error.
- [libm 0.2.16](cargo-math-resolution.md#libm-remains-open-for-the-original-archive).
  Keep the reference and remove the five quoted comment lines. No
  arithmetic changes or dependency downgrades are required.

The [shared implementation](../../tools/rust-qa/kit_sources.py)
accepts either a pinned upstream download or the exact reduced archive.
It checks each reconstructed file map, writes a deterministic USTAR
stream with stored DEFLATE blocks and verifies the result. The
[review](../../tools/rust-qa/kit-sources.json) lists the original,
modified and omitted file digests. The upstream identity in Cargo.lock
does not authenticate a replacement archive. Never use these private
files as crates.io downloads. Each regular kit includes the
[modification notice](../../rust/audit/notices/reduced-sources.md)
and review in the project tree. Portable ZIPs include both files under
`repository/` and bind the actual archive digest in SPDX sourceInfo.

| Modified archive | Delivered SHA-256 |
| --- | --- |
| libc-0.2.191.crate | `539367c15ccb891b8bf2303cae2c8c2fe6407989721a8c8dfeecb1c72e003e92` |
| libm-0.2.16.crate | `b474e03b0d92681de49e6e8432a8b2ec4b316eef21f22744059b7a60090f94a8` |
| quick-xml-0.41.0.crate | `b0adf2d59ad6ecaf2c0d950f1d7dfc14367edf68b242f67a9bcd4af45a79c219` |

## Original trial comparison

The [staging command](../../tools/rust-qa/prototype/offline/source_kit_trial.py)
checks the three locked crate digests. It writes Cargo directory sources
under a fresh private directory. The `package` field records the original
lockfile identity. Each `files` map covers the transformed contents.
Independently verify the SHA-256 of its compact sorted JSON serialization.

| Directory | Files | Trial tree SHA-256 |
| --- | ---: | --- |
| libc-0.2.191 | 444 | `798dafbc37a57f6c3353a1b8d7d63a5db74c69d3e7d045fa1469f272574ee737` |
| quick-xml-0.41.0 | 43 | `56765202377c1bcc0da87bab25926e419ae6fac1fc3845f51685d2c686c4e716` |
| libm-0.2.16 | 155 | `493100eb285755c98deebe83cc4791bfa6480bb5044e7c7609e721c55ee90db2` |

## Repeat the checks

Use a private Debian 13 Linux x64 account with Bash, Python 3.11+,
a C compiler, system ioctl headers, Rust 1.100.0 and the
[verified Cloud inputs](codex-cloud.md#run-checks). Use synthetic test
data, a fresh target cache, several GiB of temporary storage and
writable tmpfs at `/dev/shm`. The historical comparison script also
requires the retained pre-reduction GUI registry `6180fb19` and worker
directory `e254e358`. Keep these private. A clean recipient kit cannot
supply them. Use [the current check](license-build-01bab378.md) for a
recipient. Run from the repository root.

```bash
set -euo pipefail
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
python3 tools/codex-cloud/ifw.py check
python3 -IB -m unittest discover -s tools/rust-qa/prototype/offline -p test_source_kit_trial.py -v
bash tools/rust-qa/prototype/offline/source-kit-trial.sh
```

Require six tests without skips. The ABI test compares 1,310,720
requests against `sys/ioctl.h` for all 256 group bytes and all 256
operation bytes, four directions and argument sizes 1, 8, 255, 256
and 16,383. The XML test checks all five predefined entities,
decimal and hexadecimal references, rejection of `&nbsp;` and the
explicit failure when requesting HTML. The remaining checks reject
changed inputs or existing destinations, compare both archive forms
and verify the exact trees.

The [private build](../../tools/rust-qa/prototype/offline/source-kit-trial.sh)
uses symbolic links for unchanged dependencies. It checks Cargo's
compiler reports for the actual source paths, feature sets and fresh
compilation of the replacement libraries. Check all three test summaries. The worker command excludes the four legacy socket tests
because of Cloud root ownership. Use the [separate namespace test](codex-cloud.md#work-in-a-restricted-linux-environment)
on those exact worker and Job Notebook test binaries. From the
`Running unittests` lines set `editor`, `worker` and `notebook` to
the absolute test executable paths. Use a disposable Linux x64
session with D-Bus and user namespaces.

```bash
"$editor" controller::log_portal --include-ignored --test-threads=1
bash tools/codex-cloud/namespace-tests.sh "$worker" "$notebook"
```

The libc-only variant first passed both workspace checks and 133
desktop tests. With all three substitutions the checks passed again,
along with 133 desktop, 88 worker and eight Job Notebook tests.
All four portal tests passed separately, including the ignored
private-bus case. The four worker socket tests and one ignored
mount test passed separately on the same trial binaries. The first
three portal cases overlap the ordinary desktop suite. A repeat
staging run reproduced all three tree digests.

## Qualification boundary

The normal build now uses the same reviewed trees. Keep the original
trial results separate from the [current package checks](license-build-01bab378.md).
The new code still uses the historical test filename and feature error
message so the compiled source bytes match the tested tree. Earlier
source kits remain unchanged. No general approval of the replacement
implementation, new license rights, native Windows execution or GNOME
acceptance follows from this change. ARM64 remains experimental.
