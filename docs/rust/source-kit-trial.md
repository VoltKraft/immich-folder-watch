# Private source alternative for the Linux x64 build

The [licensed sources](cargo-notice-review-07e3a7ef.md#review-of-the-last-25-keys)
and this experiment have different scopes. Use the existing audited
compiler inputs for ordinary builds. This trial tests a possible route
if redistribution of specific original material cannot be established.
It does not change any original archive, lockfile, release build or
historical SPDX entry.

## What changes in the trial

- [libc 0.2.191](cargo-libc-resolution.md). Remove all eight QNX source
  files and replace the entire Linux ioctl number implementation,
  including the platform table and the kernel-derived comments and checks.
  The [trial](../../tools/rust-qa/prototype/offline/libc_ioctl_trial.rs)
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
writable tmpfs at `/dev/shm`. Run from the repository root.

```bash
set -euo pipefail
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
python3 tools/codex-cloud/ifw.py check
python3 -IB -m unittest discover -s tools/rust-qa/prototype/offline -p test_source_kit_trial.py -v
bash tools/rust-qa/prototype/offline/source-kit-trial.sh
```

Require five tests without skips. The ABI test compares 1,310,720
requests against `sys/ioctl.h` for all 256 group bytes and all 256
operation bytes, four directions and argument sizes 1, 8, 255, 256
and 16,383. The XML test checks all five predefined entities,
decimal and hexadecimal references, rejection of `&nbsp;` and the
explicit failure when requesting HTML. The remaining checks reject
changed inputs or existing destinations and verify the exact trees.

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

## Limits before adopting these changes

Only the producer may need the original inputs. Do not distribute
the temporary directory or the existing source kits on the strength
of this experiment. A replacement must provide self-contained trees
with fresh provenance, documented modifications, full notices and
checks of every archive and extracted file, including Windows sources.
Remove superseded originals and excerpts from **all** delivered copies.
Requalify the normal compiler and receipt checks, the four package
builds, Windows x64 and GNOME acceptance and recipient offline builds.
None of those qualification steps ran with the trial inputs. ARM64
remains experimental. No new distribution rights are assumed.
