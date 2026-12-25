# Private notices for 50 Windows x64 test programs

**The two alternative VM ZIPs need accompanying information.** The
[private supplement](../../tools/rust-qa/prototype/offline/windows/vm_notices.py)
preserves the original product notice archive and identifies 150 Cargo
packages across the [44 workspace images](windows-workspace-kit-e2845a6c.md)
and [six additional tools](windows-vm-kit-e2845a6c.md). Keep [Job
Notebook](windows-notebook-e2845a6c.md#stage-the-private-windows-test-zip)
separate. No test or product ZIP changed.

## Reproduce the supplement

On the isolated Linux x64 build host use the [six-tool producer](windows-vm-kit-e2845a6c.md#produce-on-disconnected-linux-x64)
through the final digest check. Keep its mounts, output, two build trees,
the LF observer checkout and Python 3.13. Supply the original MSVC
workspace ZIP at `/original.zip` as for the [workspace producer](windows-workspace-kit-e2845a6c.md#produce-on-linux-x64).
It has SHA-256 `e7441f8353ba73304181d120527e9f609fc2b20c7f548d3fa11e91cb20aec01e`.
Use fresh outputs and allow another 16 MiB.

```bash
set -euo pipefail
umask 077
w=/observer/tools/rust-qa/prototype/offline/windows
python3.13 -IB -m unittest discover -s "$w" -p test_vm_notices.py
for build in plain observed; do
  python3.13 -IB "$w/vm_notices.py" --private /original.zip /out/vm.zip \
    "/$build" /scratch/kit/reference /scratch/rebuild/project "/out/$build-notices.zip"
done
cmp /out/plain-notices.zip /out/observed-notices.zip
echo '3c451a7a20c6bf2ca1d227ddd3ab6ffdf2dbe49aaee4f03055ab5c3a3715da87  /out/plain-notices.zip' |
  sha256sum --strict -c -
```

The plain run on Python 3.12 and 3.13 and the observed replay on 3.13
all produced the same 7,139,976 bytes. Both documented builds also
matched in a new disconnected namespace with the explicit probe
license check. The supplement has eight files.
It includes `compiler.json` at SHA-256
`60b74b6275385201bcde1eff44d7bdd3578723200a92d8d4f9b699f12bd1b22d`,
`VM-NOTICE.txt`, AGPLv3, GPLv3, Rust and MinGW credits, the division
notice and the unmodified `third-party-notices.zip`. Retain the
complete archive including all 1,646 checked notice files and the
native libunwind, MinGW and windows-rs records. Do not assign the
product SPDX document to the tests.

## How to interpret the match

| Cargo stream | Distinct packages |
| --- | ---: |
| Workspace tests | 149 |
| Workspace release snapshot reader | 51 |
| Worker and upgrade client | 148 each |
| HTTP unit | 121 |
| Realtime unit and release probe | 122 each |

- The workspace counts use both original streams whose normalized
  selections matched the [two LLVM-MinGW builds](windows-workspace-e2845a6c.md#what-the-comparison-measures).
  The other five streams match the pinned compiler records from the new
  VM ZIP. The endpoint builds with rustc directly. Its five input
  hashes are recorded separately.
- Across all seven streams, the 140 external packages have 7,497
  checked files. For every external Cargo artifact a product compiler
  unit has the same package version, target name and kind and includes
  its features. This comparison includes host tools. It does not show
  that the same sections survive the different links. The 139 registry
  trees match the recorded file inventories and Cargo checksums.
  The reconstructed `hyper-util` tree uses its own canonical digest.
- Ten project packages are covered by AGPL-3.0-only. The separate
  [realtime probe manifest](../../tools/rust-qa/realtime/Cargo.toml)
  supplies the one package identity absent from the product records.
  The remaining 149 package keys match the product manifest. The union
  of package references contains 887 distinct notice paths.
  The 114 existing `NOASSERTION` conclusions are unchanged. See the
  [separate source decisions](cargo-regular-2.md) and [MinGW evidence](windows-workspace-e2845a6c.md#link-evidence-and-limits),
  including the retained `isnan` object in 17 links.

**Still open.** Review test-only code and fixture content, displayed
credits and actual loaded modules in the guest. Keep the matching
source, tool and installation material with any proposed delivery.
This comparison establishes neither [rights in earlier MSVC copies](microsoft-operator-e2845a6c.md#windows-test-files)
nor a complete [source offer](source-duties-e2845a6c.md). No independent
recipient obtained or ran the private ZIPs during this check.
