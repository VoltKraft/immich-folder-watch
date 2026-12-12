# Portable Windows x64 sources

For [current private candidates](../../msi/README.md#compile-a-current-x64-and-experimental-arm64-pair)
the workflow assembles `windows-x64-sources.tar` with
`--candidate-revision "$GITHUB_SHA"` from the exact checkout, the two
compiler directories archived separately with flat member names and the
portable ZIP. It checks the three binaries and receipts against the ZIP
and requires the same reviewed vendor tree digests as `e9113400`.
The candidate source artifact retains `desktop.zip` and `worker.zip`
beside the kit. Their hashes must match `compilerArchives` in `kit.json`.
The assembly step accepts `--repeat-package SECOND_ZIP` and checks the
two packages, source revision, SPDX program hashes and the exact local VM
unpacker. Use `reference/portable-package.json` or the identical
`windows-package.json` from the x64 payload for the VM. These are two
ZIP assemblies from one compiler pair. A native offline recompile remains
a separate test.

Use the [offline check](#restore-and-check-the-sources-without-a-network-connection)
and the native comparison below. The kit contains the package-specific
notices and SPDX with the compiler records. For this recipe, the workflow's
portable ZIP comparison and MSI inventory replace the historical
`portable-package.json` and prior notice baselines. Keep the matching
Actions digests and run ID with the kit.

For historical packages the assembler selects the source revision by the SHA-256 of the entire portable
ZIP and checks both original compiler archives for the same revision.

| Portable revision | Windows ZIP SHA-256 | Release linker |
|---|---|---|
| `cb1668f976fc7ac9593d7769a20c7487e1959be0` | `6cfcd9ba8dd71e60d6c673a736c1206ec13f7f04c54de3fd433e3945f5cacf60` | Microsoft `link.exe` |
| `6dc70469977e364a35faf196b97430897ff9f048` | `3ae545dd2ea8533ea7365c0a47857fb12cb3d5c9ed310f299c261720123056f0` | Rust 1.100.0 `rust-lld.exe` |
| `589014bd62d2fed1c67958b826e7429aeced0bf1` | `2aae8a7b1de30c0b4a03389c8b4e2bb9022b8045b4a3af4c66dec699aae08bab` | Rust 1.100.0 `rust-lld.exe` |
| `170eb55a178f121aa570d42730b572cfc4bf9093` | `b8fa6dcfc16b6400d06d31f4da1ab8de7a82872d492c2953077ff629b9643db8` | Rust 1.100.0 `rust-lld.exe` |
| `e9113400d4e150fac369a431801442f0998f385a` | `1726ade08d78cf0509643404b57b890d93d93e892278e0a2e2afbb2ff54ba47e` | Rust 1.100.0 `rust-lld.exe` |

Each kit carries the original Git commit, four Cargo locks, original registry
archives, the reviewed GUI inputs including fonts, the private hyper-util
source and patch inputs, both filtered Cargo vendor trees, the exact portable
notices/SPDX, and the original native compiler receipts. For the first three
revisions the kits contain 472 registry archives. The compiler receipts
identify the Cargo units for each program, including host-side build tools.
`170eb55a` and `e9113400` each supply 475 registry archives. Their workers
use 168 compiler units and the reviewed gzip, deflate and Brotli sources.
The worker vendor archive SHA-256 is
`4ae43d7f64c8e3ccb0f098dd647f26348d7805e92d2cecd36048792eba82b594`.
The original Brotli BSD and MIT notices are included in the portable
notices ZIP. The Git pack retains the separate upstream license files for
the Brotli dictionary and the standard allocator.
`kit.json` lists hashes of the kit files. The archive's SHA-256 identifies
that manifest and the complete distribution. The original executable images
are available separately in the tested ZIP. From `6dc70469` onward,
`reference/portable-package.json` records both package assemblies, the native
compiler archives, the package files and the executable hashes in the SPDX.

## Create the kit in the project checkout

Use the verified compiler archives and locally prepared vendor caches. The
creator reads the original Git objects and the project input caches. The
output file must be new.

```sh
base=artifacts/rust/prototype/e911340
python3 -B tools/rust-qa/prototype/offline/windows/kit.py \
  --package "$base/windows-x64/immich-folder-watch-windows-x64.zip" \
  --package-receipt "$base/checks/windows-package.json" \
  --desktop "$base/windows-compiler/desktop.zip" \
  --worker "$base/windows-compiler/worker.zip" \
  --output "$base/offline/windows-current/windows-x64-sources.tar"
```

For earlier packages, select the directory of the corresponding build.
The assembler restores the original README and replay script for
`170eb55a` from `1d5c6a06`, for `589014bd` from `aecc876c` and for
`6dc70469` from `fa11ce32`.
For the historical assembly set `base=artifacts/rust/prototype/cb1668f`
and omit `--package-receipt`.

## Restore and check the sources without a network connection

Use Git, Python 3.12 or newer, and Rust 1.100.0 with Cargo on PATH. Use a short
local path on Windows with long path support. Verify the archive digest supplied
alongside the kit, extract it into a fresh directory, and use an empty work
location outside that directory. The following PowerShell commands assume
`C:\ifw-src` and `C:\ifw-work` are new.

```powershell
Get-FileHash .\windows-x64-sources.tar -Algorithm SHA256
New-Item -ItemType Directory C:\ifw-src
tar.exe -xf .\windows-x64-sources.tar -C C:\ifw-src
python -B C:\ifw-src\replay.py --work C:\ifw-work
```

The check restores the private Git checkout, checks the two vendor trees against
the compiler receipts, prepares the embedded fonts and reviewed text renderer,
regenerates the worker's Windows source receipt, and resolves the desktop lock
with frozen Cargo. It writes `sources.json` to the new directory. This step
also runs on Linux x64 with the same Rust/Cargo release and the Windows target
requested for dependency selection.

For `e9113400`, the retained Windows compiler artifacts are `16486452362`
(editor) and `16485576605` (worker and starter). The portable SPDX SHA-256 is
`df555df42557af46b6f17e7bda35989262074aa25fef30711080f12223652ce4`.
The source check compares the Windows compiler's worker source receipt
byte for byte with the receipt it recreates from the kit. A native build
is a separate check.

For `170eb55a`, the retained Windows compiler artifacts are `16475405426`
(editor) and `16474590890` (worker and starter). The portable SPDX SHA-256 is
`2a024ae5caa5b1de2ea72d4f3756d29549e2db9e1da22e46b74e8ad9731c3fe3`.

For `589014bd`, the retained Windows package receipt records compiler artifacts
`16469425686` (editor) and `16468895373` (worker and starter). The embedded
SPDX SHA-256 is `0511dd4d78be01bd595e65d0dfa815cbe23843a421fc789646ba265f0e34886c`.
The first native cold build
reproduced the starter exactly. The editor and worker differed in the first
Rust object passed to the linker. The separate checkout comparison uses the
original compiler directory on a disposable NTFS partition.

## Native compilation and comparison

Start a Windows x64 Visual Studio developer shell with the native compiler,
headers, libraries and linker on PATH. Use Rust's native x64 MSVC distribution
as pinned in the restored `rust/toolchain-inputs.json`. Its complete archive
SHA-256 is `8c9dabd0a03ebb9d9b8f64fc5298b22ce3c5de7c80e38a075fcc6d81a0e1e7ec`.
The SDK is `10.0.26100.0`. The starter's `reference/starter.json` supplies the
release linker and three OS import-library hashes, Rust version and host.
The `6dc70469` replay also compares the COFF linker, Visual C++ toolset
version, source path remapping and linker flags with that build's record.
The SDK resource build from the same worker workflow recorded Visual C++ tools
`14.52.37025`. Full independent hashes of all MSVC/SDK tools, C/C++ headers,
CRT and import libraries used for the editor and worker were not retained.
Supply the Rust distribution and a locally licensed x64 MSVC/Windows SDK
installation separately. Build in a fresh directory with networking disabled.

```powershell
python -B C:\ifw-src\replay.py --work C:\ifw-build --compile
```

The native entry uses the original revision's starter linker, worker build
and editor build. It checks the observed compiler-unit sets, features and
linked-library directives against the Windows receipts. `pe-comparison.json`
contains the three expected and observed full-image hashes. A difference
returns failure and leaves the images for examination. The `cb1668f9` images contain link-time timestamps. Its editor and worker
also contain CodeView identifiers and absolute compiler source paths. Each
`6dc70469` program uses a zero COFF timestamp, an empty PE debug directory
and remapped source paths. The December 7 guest comparison matched the
starter and found different worker and editor images. The `e9113400`
checkout includes both historical comparisons in
`project/tools/rust-qa/prototype/offline/windows/native-guest.md` under the
replay work directory.
The portable ZIP and the MSI remain separate deliverables.

### Archived Windows x64 build inputs

The private project cache for `cb1668f9` holds the pinned Rust distribution
and 38 Microsoft packages for MSVC `14.52.37025` and SDK `10.0.26100.0`.
Visual Studio 18.12.0 supplies the matching compiler under package version
`14.52.37029`. The five VSIX, 12 MSI and 21 CAB files total 250,194,023 bytes.
Each matches its Microsoft catalog payload SHA-256. The whole catalog received
from the Microsoft CDN differs from the digest in its channel manifest.

| Native file | SHA-256 matched against the original build receipt |
|---|---|
| `link.exe` | `6089fbb8ca5d7beb5a69e625bf614ef23ebe07100a987c8a32b121f906e3fb51` |
| `kernel32.lib` | `842f5ce7ad8cf5aab7491b791e7968d2be510ae93f4019d3311797289399d221` |
| `shell32.lib` | `c6a7ee4c2f67832d9d73700ff778cddd818c57f5b5355195e0dea00b79d2fe8e` |
| `user32.lib` | `e86009160c44b11e57565e2eefa78d1e878dc12e50f760ef25bbea143b74a773` |
| `mc.exe` | `2775d7d6839cff1723f3b921dfa3e4d908c1a5ab012258ce083917b35c87510e` |
| `rc.exe` | `9e2ee68da28b3318f50a9f1008d64567a9b402bda384a007a9b71a3f16bd011b` |
| `rust-lld.exe` | `9f3aa9de13df67e33628e552f0560d72923b45d7c9f81f9f3cd2b8191f3c8e62` |

Under `artifacts/rust/prototype/cb1668f/offline/`,
`windows-native-inputs/verified.json` records the SDK and MSVC comparisons.
`rust-windows-distribution.json` records the Rust compiler, Cargo, standard
library and linker comparisons. The historical records identify `cl.exe`, C/C++
headers and the remaining libraries only at toolset or package level. The
Microsoft packages stay separate from the source archive.

For the historical TAR the assembler retrieves the original README and replay
script from `fee1a9b7`. Both original assemblies and the current generator
yielded SHA-256
`20495cc12af100c8d35aba919085d3cd531b5497f209b149803fda0764d2fd11`.

### Relink a modified desktop

To relink a modified desktop, first complete the source check. Edit files
under `project\rust\desktop` or the retained path dependency
`project\tools\rust-qa\gui\artifacts\text\egui` in the restored work
directory. From the same native developer shell, select the prepared Cargo
directory and a new target directory. The working directory below selects
the editor’s Cargo configuration.

```powershell
Set-Location C:\ifw-work\project
$env:CARGO_NET_OFFLINE = 'true'
$env:CARGO_HOME = 'C:\ifw-work\desktop-cargo'
$env:CARGO_TARGET_DIR = 'C:\ifw-work\modified-target'
$env:IFW_BUILD_REVISION = git rev-parse HEAD
cargo build --frozen --release --target x86_64-pc-windows-msvc --manifest-path rust\desktop\Cargo.toml
```

For changes to the worker select `C:\ifw-work\worker-cargo`, switch to
`C:\ifw-work\project\rust` and use
`cargo build --frozen --release --target x86_64-pc-windows-msvc -p immich-folder-watch --bin immich-folder-watch-worker`.
