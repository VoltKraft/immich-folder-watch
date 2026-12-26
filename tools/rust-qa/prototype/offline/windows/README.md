# Portable Windows x64 sources

For local runs start with a clean full Git checkout and the
[offline Linux driver](../../msi/linux/README.md). For private Actions
runs first check the [shared project download](../candidate-project.md).
The [historical recipient instructions](../../../../../docs/rust/windows-project-recovery.md)
cover the Microsoft and WiX input comparison. The mixed x64 kit below
still contains programs.

For [current private candidates](../../msi/README.md#compile-a-current-x64-and-experimental-arm64-pair)
the workflow assembles `windows-x64-sources.tar` with
`--candidate-revision "$GITHUB_SHA"` from the exact checkout, the two
compiler directories archived separately with flat member names and the
portable ZIP. It checks the three binaries and compiler receipts against
the ZIP. The four locks retain the registry checksums. Of 472 registry
archives the kit carries 458 originals and [14 modified archives](../../../../../docs/rust/regular-fixtures.md)
under their existing filenames from `8a82ffcb`. The previous generation
from `2d29029e` used 460 originals and twelve changes. `kit.json` records their actual SHA-256 digests
in `inputs.projectedArchives`. The [source review](../../../kit-sources.json)
pins the [first eleven](../../../../../docs/rust/cargo-regular-2.md).
The [twelfth archive](../../../../../docs/rust/regular-base64.md) preserves
the existing base64 compiler tree. Retain the original eleven-archive
expectation for earlier products. Both assembly and replay reject an extra
copy of any of the replaced original archives, including under another filename.

| Current compiler input | Receipt SHA-256 | Vendor TAR SHA-256 |
| --- | --- | --- |
| Desktop, 382 entries | `adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7` | `5386750a87a5c09946bc50a85b48f513e7f90c524347c0c73bdf397f37177318` |
| Worker | `8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937` | `e7f21ed6164a0a1d59cfa78f251ce838ed14a858a36bfbb92726ba850c270c43` |

The earlier AT-SPI backport has the same locks and 472 originals.
Its desktop TAR SHA-256 is
`2c43dac15f18eb4c4746f9f7187720336efa0317f05d23911e2e38f8952be419`
and its worker TAR matches `e9113400` below. Both generations retain
the original AT-SPI archive and reconstruction recipe and omit the
`zbus-lockstep`, `zbus-lockstep-macros` and `zbus_xml` archives and
vendor trees.

The candidate source artifact retains `desktop.zip` and `worker.zip`
beside the kit. Their hashes must match `compilerArchives` in `kit.json`.
The assembly step accepts `--repeat-package SECOND_ZIP` and checks the
two packages, source revision, SPDX program hashes and the exact local VM
unpacker. Use `reference/portable-package.json` or the identical
`windows-package.json` from the x64 payload for the VM. These are two
ZIP assemblies from one compiler pair. Keep the matching Actions digests
and run ID with the kit.

For a new x64 kit, [check the sources](#restore-and-check-the-sources-without-a-network-connection)
and [rebuild the applications and starter](#rebuild-the-llvm-mingw-applications-and-native-starter).
The same commit supplies all three programs. In `kit.json`, `target` is
`x86_64-pc-windows-gnullvm` for the editor and worker. The separate
`starterTarget` is `x86_64-pc-windows-msvc`. The Git pack includes the
compiler drivers, [toolchain pins](../../gnullvm-inputs.json) and notice
sources. Supply the Linux host compiler, LLVM-MinGW and Rust target
archives separately. For new installers use the [Linux helper build](../../msi/linux/README.md)
with the matching Rust target metadata. Keep its actual Linux link
record alongside the reconstructed Windows-format starter receipt.
Historical [native starter replay](#rebuild-the-llvm-mingw-applications-and-native-starter)
requires the matching Windows Rust distribution. The [historical WiX
procedure](../../msi/offline-msi.md#offline-check-with-the-source-built-sdk)
has separate Microsoft tool and full Git history requirements.
The [pinned guest builds](#rebuild-a-pinned-candidate-in-the-local-x64-guest)
apply to historical MSVC applications only.

For historical packages the assembler selects the source revision by the SHA-256 of the entire portable
ZIP and checks both original compiler archives for the same revision.

| Portable revision | Windows ZIP SHA-256 | Release linker |
|---|---|---|
| `cb1668f976fc7ac9593d7769a20c7487e1959be0` | `6cfcd9ba8dd71e60d6c673a736c1206ec13f7f04c54de3fd433e3945f5cacf60` | Microsoft `link.exe` |
| `6dc70469977e364a35faf196b97430897ff9f048` | `3ae545dd2ea8533ea7365c0a47857fb12cb3d5c9ed310f299c261720123056f0` | Rust 1.100.0 `rust-lld.exe` |
| `589014bd62d2fed1c67958b826e7429aeced0bf1` | `2aae8a7b1de30c0b4a03389c8b4e2bb9022b8045b4a3af4c66dec699aae08bab` | Rust 1.100.0 `rust-lld.exe` |
| `170eb55a178f121aa570d42730b572cfc4bf9093` | `b8fa6dcfc16b6400d06d31f4da1ab8de7a82872d492c2953077ff629b9643db8` | Rust 1.100.0 `rust-lld.exe` |
| `e9113400d4e150fac369a431801442f0998f385a` | `1726ade08d78cf0509643404b57b890d93d93e892278e0a2e2afbb2ff54ba47e` | Rust 1.100.0 `rust-lld.exe` |

Each historical kit above carries the original Git commit, four Cargo locks, original registry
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
`e9113400` from `77ecfed4`, for `170eb55a` from `1d5c6a06`, for `589014bd` from `aecc876c` and for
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
regenerates the workspace source receipt and resolves the desktop lock
with frozen Cargo. Current kits compare the Linux x64 host's workspace
projection byte for byte and also resolve both Windows application locks
for the GNU LLVM target. Each application's compiler receipt identifies
its actual compilation units. The check writes `sources.json` to the new
directory. Expect
`originals` to be 458 and the fourteen `projectedArchives` digests to match
`kit.json`. Earlier kits carry twelve, eleven, nine, three or no modified archives. This step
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

## Rebuild the LLVM-MinGW applications and native starter

Use a private Linux x64 host with Git, Bash, GNU tar, xz, a host C
compiler and Python 3.13. Put the pinned Linux x64 Rust 1.100.0
distribution's `bin` on PATH directly. The build uses a fresh home
directory. Reserve another GiB under `/tmp` for the private source tree,
including the shared tray icon. Run only one build per revision and
architecture on this host. Use short paths without spaces or commas.
From the matching
project checkout, prepare the external inputs with curl while online.

```sh
umask 077
inputs="$PWD/artifacts/rust/cross-x64"
python3.13 -IB tools/rust-qa/prototype/gnullvm.py fetch x64 "$inputs"
```

Transfer `llvm.tar.xz` and `x86_64.tar.xz` together and set `inputs` to
their absolute directory on the offline host. The build checks their
SHA-256 digests before extraction. Verify the complete
`windows-x64-sources` Actions artifact against its original digest first.
In the extracted artifact directory, keep the TAR and both compiler ZIPs
beside `SHA256SUMS`. Use a fresh private directory for replay.

```sh
set -eu
umask 077
sha256sum --strict -c SHA256SUMS
root=$(mktemp -d /tmp/ifw.XXXXXXXX)
mkdir "$root/kit"
tar -xf windows-x64-sources.tar -C "$root/kit"
python3.13 -IB "$root/kit/replay.py" --work "$root/rebuild" --cross-inputs "$inputs"
cat "$root/rebuild/pe-comparison.json"
```

Expect `identical` true for `desktop` and `worker`. Both images in
`rebuild/programs/prototype-{desktop,worker}` must match their original
and independently relinked SHA-256 values. `identicalReceipt` compares
the parsed compiler records before normalization. Rust archives, Rust
code generation objects and native objects within Rust archives can
carry local paths. The comparison allows changes to those intermediate
digests while checking filenames, mapped sizes, DLL imports, Cargo units,
runtime archives, toolchain hashes and full PE hashes. Preserve both
reports and compiler directories for any difference.

For the native starter, use a separate offline Windows x64 VM with
Git, Python 3.13 and the native Rust 1.100.0 MSVC distribution on PATH.
Inspect `reference/starter.json` in the verified TAR. With
`generatedImportSha256`, as at [e2845a6c](../../../../../docs/rust/windows-recipient-e2845a6c.md),
use PowerShell. The Rust linker generates both libraries locally from
the source declarations. Only older receipts with `sdkImportLibrarySha256`
require the licensed SDK, matching toolset and Visual Studio developer
shell for the starter. Use a new work directory.

```powershell
python -B C:\ifw-src\replay.py --work C:\ifw-starter --compile
if ($LASTEXITCODE) { throw "Starter replay failed" }
Get-Content C:\ifw-starter\pe-comparison.json
```

Expect only `starter` with `identical` true for LLVM-MinGW packages.
The replay verifies the compiler, linker and either the import generator
and both definitions or the recorded SDK libraries. Neither replay
launches Windows applications. Record the native starter build and
Windows runtime acceptance separately for the matching candidate.

### Compare the archived Windows x64 link inputs

The [private reference link workflow](../../../../../.github/workflows/rust-windows-x64-reference-link.yaml)
compiles the editor and worker separately on Windows Server 2025.
Changing that workflow on `rewrite/rust` selects `0caf8165`. Manual
dispatch also offers the historical controls `07e3a7ef`, `56a25007`, `6db1b8ec`,
`bcb582c1`, `d0e8d92e` and `589014bd`. Keep `56a25007` out of acceptance
because of the upload worker shutdown defect. The observer verifies its
own inputs before switching to the selected compiler checkout. It never
launches the product.

For `0caf8165`, compare both [native section reports](coff-inputs.md#compare-the-hosted-compiler-with-the-local-windows-guest)
with the [original archives](../../../../../docs/rust/candidate-0caf8165.sha256).
Preserve the [local comparison](../../../../../docs/rust/wix-host-rights.md#local-link-check-for-0caf8165)
separately. For `07e3a7ef`, compare each `comparison.json` with its `index.json`
and the original [compiler and payload archives](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50489928554).
The executable bytes must match. Compare complete compiler JSON content
including array order. The observer separately reports differences in
receipt bytes such as changes in object key order. Preserve a mismatch
report for investigation. A hosted link comparison does not replace
the offline build in the local Windows guest.

For `589014bd`, the retained Windows package receipt records compiler artifacts
`16469425686` (editor) and `16468895373` (worker and starter). The embedded
SPDX SHA-256 is `0511dd4d78be01bd595e65d0dfa815cbe23843a421fc789646ba265f0e34886c`.
The first native cold build
reproduced the starter exactly. The editor and worker differed in the first
Rust object passed to the linker. The separate checkout comparison uses the
original compiler directory on a disposable NTFS partition.

## Rebuild a pinned candidate in the local x64 guest

Use the Linux project checkout with the full Git history, Python 3.12 or
newer, Rust 1.100.0 and xorriso. Select one full revision from
[`CANDIDATES`](guest_media.py). Use the same revision throughout.
For the original `182d21a4` and `a531bdfd` DVDs, the assembler reads
`cold_build.ps1`, `cold_build.py`,
`coff_inputs.py` and `guest_checkout.py` from Git commit
`ae5efbbf233f70ed539ae781629fb275ebc37941`. It checks each SHA-256 against
the original media records before validating the portable package receipt.
The host uses the same archived driver to repack the returned executables.

The `473eca1e` compiler discs use the four drivers at
`145f643642dc60c14a53cdc1bfdbf05d1762ec57`.
The `659dcc94` discs use the four drivers at
`79b81cc357eaf7b8f952a1cf05a1045775029d1c`. Rebuilding with those drivers
reproduced the previous disc and its input receipt byte for byte.
The four drivers at `84e8b3fbd1441eab2d74a25a8f4a9751e1eb0ecc` reproduced
the `6d89e7d4` compiler disc and its input receipt byte for byte.
The four `fea47882` drivers match Git commit
`25e879ef7adc868ce6feb22aa4c4b978427662b3`.
The four `982ec3a9` drivers match
`4fb3313fd16dbf19677c2ea6485d215c819ab2ef`.
The four `e1b3b728` drivers in both staging directories match
`75be7af447bedb4d7c1eb6a11a3112cc5dca6b7f`.
The four `e9d077f7` drivers in both staging directories match
`2ed77f70a904851df3a682519f8eb94c0c71a04a`.
The four `78c47669` drivers match
`a31f91a4c7c9d37c870257c46f709f38a981afa6`.
The four `600e58ab` drivers match
`c9b51532ff70c25e945582806385e81443b721d4` in both staging directories.
The four `b38fec32` drivers in both staging directories match
`b8d4956e55583203c72c51ec90b082c74dd7028d`.
For `473eca1e`, `659dcc94`, `6d89e7d4`, `fea47882` and `982ec3a9` set
`review=artifacts/rust/combined-profile/runs/fiat-1213-02`
in the staging example below. The earlier inventory omitted the two
references to the Fiat authors list. For `e1b3b728` use
`review=artifacts/rust/combined-profile/runs/upstream-1213-03`.
This inventory includes the [seven upstream notices](../notice-inventory.md).
For `e9d077f7` use `review=artifacts/rust/combined-profile/runs/upstream-1213-04`.
The source inventory covers all nine upstream Cargo packages. Windows
includes ten notices from seven of them. The other three notices belong
to the Linux-only `wayland-scanner` and `xkbcommon-dl` packages.
For `78c47669`, `600e58ab` and `1782c07f` use
`review=artifacts/rust/combined-profile/runs/upstream-1213-06`.
This inventory includes the [reviewed source credits](../../../../../docs/rust/rw02-combined-notices.md#reviewed-author-comments-and-upstream-files).
The native feature file is unchanged.
The host verifies both exact file digests and both canonical Git review
digests before writing either copy. Both `473eca1e` compiler discs
matched SHA-256 `f29f5897fbc45facb67ac0c06eb26455b195db5e6da1c71556835b07ba6e0545`.
Their input receipts matched
`5984319059abebbfcfe2441e706e73c56fa00f8375fea92a526b446c1fbe75a5`.

The `659dcc94` source replay restored 475 registry archives. Its
`rust/.cargo/config.toml` matched the candidate Git blob, including
`SQLITE_ENABLE_DBPAGE_VTAB` and `SQLITE_DEFAULT_DEFENSIVE`. The two
independently staged compiler discs matched SHA-256
`2cb05f857daacb6509e22ed8c9709c973733bf21c97cd6371bcfcef6eb161e75`.
Both input receipts matched
`4a139c18f88205ae91c97f4a85d7b30fbab92417d500489934729b2bfc21d93a`.
The guest build and comparison below remain separate checks.

For `6d89e7d4` the [Windows inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49124042397)
restored 475 registry archives. Both compiler discs matched SHA-256
`b4e176a98e5818c335da5861706ce9ad37ea6405d617abfaa82dec7ea0e533e2`.
Both `inputs.json` files matched
`f951e1146ccfaa256d21b09011cdd72d054ad7905b375067dea65c04476d88c2`.
Host preparation created a 160 MiB seed with `guestStarted` false.
Use the fresh guest below for the native comparison.

For `fea47882` the [Windows inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49133086402)
restored 475 registry archives. All nine members of `windows-compiler-x64`
matched the desktop and worker ZIPs in the source kit and the message
files in the payload. The two independently staged 1,225,144,320-byte
compiler discs matched SHA-256
`84b809b9d4ce53df5db93d8a54fe498705d4b4ed72441ac460b1801fce44cada`.
Both input receipts matched
`d9759bb085be34ea4bb410f09e16a761b0f6edd30f4a7b8399a0740911ab3609`.
The supervisor prepared a 160 MiB seed without starting a guest.
The host report records `nativeBuilt: false`.

For `982ec3a9` the [Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49140652198)
provided the source kit, compiler archive and payload. The isolated replay
restored 475 registry archives. All nine compiler files matched the two
ZIPs in the kit and the message files in the payload. Each independent
preparation produced a 1,225,195,520-byte disc with SHA-256
`be883045b5beb28308d8f9fc02505d2e2226957aedf482d681958cb12281553d`.
Both input receipts matched
`ab09c120d93a77020d34fc7d1f655e175075a0ce55f60fff6c08205721041ff4`.
The supervisor verified the installation ISO and prepared a seed and
a 160 MiB result volume. No guest ran during this host check. See
`artifacts/rust/prototype/982ec3a/offline/windows-current/media-comparison.json`
and `candidate-media/prepare-01/preparation.json` in the same directory.

For `e1b3b728` all nine [Windows compiler files](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49143866743)
matched the two source kit ZIPs and the message files in the payload.
The isolated replay restored 475 registry archives. The five original
crate citations and seven packaged notices matched the selected review,
Git blobs and Cargo owners. Swapping the `982ec3a9` and `e1b3b728`
inventories failed in both directions. The two independent 1,225,238,528-byte
discs matched SHA-256
`a519cef871f2b74709d4821d69016e4468a3bacb4040552d2a3128faafc0584e`.
Both input receipts matched
`7f8b637f865db988133ea0130500ea5dab8474ecdb03d7147d233394f510d88d`.
The supervisor prepared the seed and result volume without starting a
guest. See `upstream-checks.json`, `media-comparison.json` and
`candidate-media/prepare-01/preparation.json` under
`artifacts/rust/prototype/e1b3b72/offline/windows-current`.

For `e9d077f7` the [Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49148595470)
provided the source kit, compiler archive and payload. The host matched
all nine compiler files and restored 475 registry archives. All nine
source citations matched. The Windows package contained the ten expected
upstream notices with their seven Cargo owners. Swapping the `e1b3b728`
and `e9d077f7` inventories failed in both directions. Both independent
1,225,281,536-byte discs matched SHA-256
`2ff830895eb3c5050f2d2a10aa89f2ced17a50c8ac12c3605be1f5f690d67b12`.
Both input receipts matched
`e6e7b4dc34f19570d069571c54474837d1a11193969e86b54d4148ce2541f783`.
The supervisor verified the installation ISO and prepared the seed and
160 MiB result volume without starting a guest. See `upstream-checks.json`,
`media-comparison.json` and `candidate-media/prepare-01/preparation.json`
under `artifacts/rust/prototype/e9d077f/offline/windows-current`.

For `78c47669` the [Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49155964828)
provided the three original x64 archives. All nine compiler files matched
and the source replay restored 475 registry archives. The host checked
13 upstream citations. The Windows ZIP carried 15 upstream files for
nine Cargo packages and 48 distinct credit excerpts at 76 locations in
64 files from 27 packages. Swapping the `e9d077f7` and `78c47669`
inventories failed in both directions. Both 1,225,457,664-byte compiler
discs matched SHA-256
`c6febbbd0e943c047a9786f3df4b118ce8058b10e7f54ef9e1ac15f7c00460ca`.
Both input receipts matched
`22db83e81d1fcd0d36f5b2d1bbed91428a620dc5b97eb5b88ea092fb9a9d0118`.
The supervisor checked the installation ISO and prepared the seed and
160 MiB result volume without starting a guest. See `upstream-checks.json`,
`media-comparison.json` and `candidate-media/prepare-01/preparation.json`
under `artifacts/rust/prototype/78c4766/offline/windows-current`.

For `600e58ab` the [Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49163137600)
supplied the x64 source kit, compiler files and payload. The host matched
all nine compiler files and restored 475 registry archives. The selected
inventory and native feature graph matched both Git reviews at `78c47669`
and `600e58ab`. The two inventory swaps with `e9d077f7` failed as expected.
The host verified 13 upstream citations, the 15 Windows notices and
the 48 distinct excerpts at 76 locations across 64 files in 27 crates.
Both 1,225,529,344-byte discs matched SHA-256
`65d648a6cb4ad61581cba4ab7b4a8796294296c16172955334999f36147bd870`.
Both input receipts matched
`3d429b62a7fa033f5bdbefa06c615601f2a950bb69bf9b176c2160c4d2a34c33`.
All 76 host tests passed. The supervisor verified the installation ISO
and prepared the seed and 160 MiB result volume without starting a guest.
See `compiler-comparison.json`, `upstream-checks.json`,
`media-comparison.json` and `candidate-media/prepare-01/preparation.json`
under `artifacts/rust/prototype/600e58a/offline/windows-current`.

For `1782c07f` the [Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49165586120)
provided the three x64 inputs. All nine compiler files matched and
the offline source replay restored 475 archives. The host verified
the same inventory and feature graph as `600e58ab`, all 13 citations
and 15 packaged upstream files. The 48 Windows credit excerpts matched
76 source ranges in 64 files from 27 crates.
Both 1,225,539,584-byte compiler discs matched SHA-256
`fcc7a70699d60bf39ce3824653cdb531d543f6c81a6b35b27aa59ce2e0100df0`.
Both input receipts matched
`e034e8eef9ee49495613ae4f1aea9579b734621b657291c3c26d1ca26f5167a3`.
All 76 host tests passed. The supervisor verified the installation ISO
and prepared the seed and 160 MiB result volume without starting a guest.
See `compiler-kit-01.json`, `media-comparison.json` and
`candidate-media/prepare-01/preparation.json`
under `artifacts/rust/prototype/1782c07/offline/windows-current`.

For `b38fec32` use `review=artifacts/rust/combined-profile/runs/reuse-1214-05`.
The [Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49176426708)
provided the three x64 inputs. All nine compiler files matched. The
offline replay restored 475 archives. The host verified 13 references,
15 upstream files and 53 excerpts from 81 locations across 69 files
in 30 crates. The two 1,225,603,072-byte compiler discs matched SHA-256
`f410d95ac1748d15d0be7fc84d42d6366862325c40e6833249690e3a19806ef6`.
Both input receipts matched
`aa118995f3a77472c39c50f141a0a9f3ed1dc4bfe26e13b4122442c03486f868`.
All 77 host tests passed, including seven MSI readback tests.
The supervisor checked the installation medium and prepared a seed
and 160 MiB result volume. This step does not run the compiler in Windows.
See `compiler-kit-01.json`, `media-comparison.json` and
`candidate-media/prepare-01/preparation.json`
under `artifacts/rust/prototype/b38fec3/offline/windows-current`.

For `9153d990` the [Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49180824338)
provided the source, compiler and portable archives. All nine compiler
files matched. The replay restored 475 archives. Both this revision and
`b38fec32` use the inventory and x64 features in `reuse-1214-05`.
The host verified the half REUSE declaration, 13 upstream citations,
15 Windows notices and 53 excerpts from 81 locations in 69 files
across 30 crates. Both 1,225,633,792-byte compiler discs matched SHA-256
`dba8d8b4225fc1e75a1aae1071f1ca3a924536ed59f5fb22d03dc9440f9fae4e`.
Both copies of `files/inputs.json` matched
`c60ca2009e789b3fc0f66c497444c11528d6f0826711d0b0f0b32f6aa4ebde42`.
All 77 host tests passed, including the seven MSI readback tests.
The supervisor verified the installation ISO and prepared a seed and
160 MiB result volume without starting Windows.
See `compiler-kit-01.json`, `upstream-checks.json`,
`media-comparison.json` and `candidate-media/prepare-01/preparation.json`
under `artifacts/rust/prototype/9153d99/offline/windows-current`.

For `49418a6f` all nine compiler files from the
[Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49184114237)
matched the compiler ZIPs and message resource in the two input archives.
Offline replay restored 475 originals. The target features and inventory
matched `reuse-1214-05`. The host checked the half REUSE declaration,
13 upstream citations, 15 Windows notices and 53 excerpts from 81 ranges
in 69 files across 30 crates. The previous disc retains the checkout driver
from `cc122510`.

Both 1,225,644,032-byte discs matched SHA-256
`7f9297df421a483d513057d2e25a0bc6191f0e1561e363716152e8067046a46f`.
Both copies of `files/inputs.json` matched
`b0b605bd8242e4cf173397454acce2eead8e62580764fe23a173a98ae1ca3749`.
All 77 host tests passed, including the seven MSI readback tests.
The supervisor verified the installation ISO and prepared a seed and
160 MiB result volume without starting Windows. See `compiler-kit-01.json`,
`upstream-checks.json`, `media-comparison.json` and
`candidate-media/prepare-01/preparation.json` under
`artifacts/rust/prototype/49418a6/offline/windows-current`.

At `a83ecf87` the [Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49188169317)
again matched all nine compiler files. The host restored 475 originals
and verified the `reuse-1214-05` inventory and x64 features, the half
declaration, 13 upstream citations, 15 Windows notices and 53 excerpts
from 81 ranges in 69 files across 30 crates. The previous disc retains
the checkout driver from `96b38f81`.

The two 1,225,654,272-byte discs matched SHA-256
`f47711bb65dd90645dc8927ddfc0f62bb23290ee7c0459045da420e670dc856c`.
Both copies of `files/inputs.json` matched
`d065cd959164d907022caf9ec4157e2536e93af4bec0e102c9af513d204861ab`.
All 77 host tests passed, including the seven MSI readback tests.
The supervisor verified the installation ISO and prepared a seed and
160 MiB result volume without starting Windows. See `compiler-kit-01.json`,
`upstream-checks.json`, `media-comparison.json` and
`candidate-media/prepare-01/preparation.json` under
`artifacts/rust/prototype/a83ecf8/offline/windows-current`.

At `49860d2b` all nine compiler files from the
[Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49199006134)
matched the worker, desktop and message resource inputs. Offline replay
restored 475 originals. The host verified the `reuse-1214-05` inventory
and x64 features, the half declaration, 13 upstream citations, 15 Windows
notices and 53 excerpts from 81 ranges in 69 files across 30 crates.
The previous disc retains the checkout driver from `d1fdd7b9`.

The two 1,225,695,232-byte discs matched SHA-256
`3d4224d09786e55654a9ece8b59723bc75906c09419964fabeb952c3a637080c`.
Both copies of `files/inputs.json` matched
`054d5fba755c61025d82c3c554cb8ad39388faed8220d093a93a1679ed8b640a`.
All 77 host tests passed, including the seven MSI readback tests.
The supervisor verified the installation ISO and prepared a seed and
160 MiB result volume without starting Windows. See `compiler-kit-01.json`,
`upstream-checks.json`, `media-comparison.json` and
`candidate-media/prepare-01/preparation.json` under
`artifacts/rust/prototype/49860d2/offline/windows-current`.

At `635d0c64`, all nine files in the
[Windows compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49204292318/artifacts/16714067257)
matched the original programs, receipts and message resource inputs.
The offline source replay restored 475 crate archives. The
`reuse-1214-05` inventory and x64 features matched the Git review.
The source checks covered the half declaration, 13 upstream citations,
15 Windows notices and 53 excerpts from 81 ranges in 69 files across
30 compiled crates. The `49860d2b` disc uses its original drivers from
`63751858`.

Both 1,225,725,952-byte discs matched SHA-256
`65d72dc8863e3b2d5b340a721b3d8ccfb3632058766872f1f6ff7b3c53c81136`.
Their `files/inputs.json` files matched
`d4ee5525dc7a842adf324b5ce7a6b1f193794fe04ab4d17c35a2f4c2c02a52b2`.
All 77 host tests passed, including seven MSI readback tests.
The supervisor checked the installation ISO and prepared a seed and
a 160 MiB result volume without starting Windows. See `compiler-kit-01.json`,
`upstream-checks.json`, `media-comparison.json` and
`candidate-media/prepare-01/preparation.json` under
`artifacts/rust/prototype/635d0c6/offline/windows-current`.

At `d1ef8a39`, all nine files in the
[Windows compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49207878212/artifacts/16716350303)
matched the original programs, receipts and message resource inputs.
The offline replay restored 475 crate archives. The `reuse-1214-05`
inventory and x64 features matched the Git review. The source checks
covered the half declaration, 13 upstream citations, 15 Windows notices
and 53 excerpts from 81 ranges in 69 files across 30 compiled crates.
The `635d0c64` disc uses its original drivers from `7f442ca0`.

Both 1,225,756,672-byte discs matched SHA-256
`66e81a64cda37dfe498525ac465cb02f9e2667abd1a978959529260646eee316`.
Their `files/inputs.json` files matched
`515a7f805ccaffbae00c3a8e6ee7248fc6d42a3032a9c42503f29fe19650ab54`.
All 77 host tests passed, including seven MSI readback tests.
The supervisor checked the installation ISO and prepared a seed and
a 160 MiB result volume without starting Windows. See `compiler-kit-01.json`,
`upstream-checks.json`, `media-comparison.json` and
`candidate-media/prepare-01/preparation.json` under
`artifacts/rust/prototype/d1ef8a3/offline/windows-current`.

At `0b717dbc`, the [Windows compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49214251320/artifacts/16718952133)
matched all nine programs, receipts and message resource inputs in
the original compiler ZIPs and payload. The host replay restored 475
crate archives. The `reuse-1214-05` inventory and x64 features matched
the Git review. The source checks covered the half declaration,
13 upstream citations, 15 Windows notices and 53 excerpts from
81 ranges in 69 files across 30 compiled crates. The `d1ef8a39` disc
keeps the original drivers from `1b0b2dc1`.

Both 1,225,777,152-byte compiler discs matched SHA-256
`d278697871e04773e823b906251754079c1c14867b7081f40b243363b8ef682e`.
Their `files/inputs.json` files matched
`a5ba7dcaa3d2a69b4c0db478c6ec4a7f0dc73e8bfbe7eebcf5e98f75a732b68a`.
All 77 host tests passed, including seven MSI readback tests.
The supervisor checked the installation ISO and prepared a seed and
a 160 MiB result volume without starting Windows. See `compiler-kit-01.json`,
`upstream-checks.json`, `media-comparison.json` and
`candidate-media/prepare-01/preparation.json` under
`artifacts/rust/prototype/0b717db/offline/windows-current`.

At `0c18cca7`, all nine files in the
[Windows compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49219571881/artifacts/16720479337)
matched the corresponding compiler ZIP and payload files. The host
replay restored 475 crate archives. The `reuse-1214-05` inventory and
x64 features matched the Git review. The source checks covered the
half declaration, 13 upstream citations, 15 Windows notices and 53
excerpts from 81 ranges in 69 files across 30 compiled crates.
The `0b717dbc` disc keeps the original drivers from `3c6afdaf`.

Both 1,225,787,392-byte compiler discs matched SHA-256
`e4e67e13ec3ff6b33cbd7035bedf6317d8fa4e501ebc5231b3f61300a355afe8`.
Their `files/inputs.json` files matched
`2197e1a455d538f6dcc774a8f9d933c3a884edd155960860e6d6bb9f6bf4c97d`.
All 77 host tests passed, including seven MSI readback tests.
The supervisor checked the installation ISO and prepared a seed and
a 160 MiB result volume without starting Windows. See `compiler-kit-01.json`,
`upstream-checks.json`, `media-comparison.json` and
`candidate-media/prepare-01/preparation.json` under
`artifacts/rust/prototype/0c18cca/offline/windows-current`.

At `01d41985`, all nine files in the
[Windows compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49222593780/artifacts/16722715219)
matched the corresponding compiler ZIP and payload files. The host
replay restored 475 crate archives. The `reuse-1214-05` inventory and
x64 features matched the Git review. The source checks covered the
half declaration, 13 upstream citations, 15 Windows notices and 53
excerpts from 81 ranges in 69 files across 30 compiled crates.
The `0c18cca7` disc keeps the original drivers from `64ac21d8`.

Both 1,225,787,392-byte compiler discs matched SHA-256
`a9a7e43350f7bc90f1d28afc900a979423f045d1ee7077507ab7597237235d91`.
Their `files/inputs.json` files matched
`899608657113a67ff0d2bb1fc8929fe382d8512cf8100798a65610376d85b1c8`.
All 77 host tests passed, including seven MSI readback tests.
The supervisor checked the installation ISO and prepared a seed and
a 160 MiB result volume without starting Windows. See `compiler-kit-01.json`,
`upstream-checks.json`, `media-comparison.json` and
`candidate-media/prepare-01/preparation.json` under
`artifacts/rust/prototype/01d4198/offline/windows-current`.

At `edbe2024`, all nine files in the
[Windows compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49235706885/artifacts/16727567931)
matched the corresponding compiler ZIP and payload files. The host
replay restored 475 crate archives. The `credit-edbe2024-01` inventory and
x64 features matched the Git review. The source checks covered the
half declaration, 13 upstream citations, 15 Windows notices and 53
excerpts from 81 ranges in 69 files across 30 compiled crates.
The separate zbus-lockstep README acknowledgement changed the combined
inventory to `c6221a5bde3bd8dd3794a5fa9ab57f8ff1e6b3651339efb49c5276490feec04f`.
Both Linux portable packages retained the 128-byte acknowledgement
and the 16-byte terms. Neither Windows portable package included the
crate or acknowledgement. The x64 Windows feature file was unchanged.
These byte checks leave the historical grant open. The `01d41985` disc
keeps the original drivers from `5399dd97`.

Both 1,225,830,400-byte compiler discs matched SHA-256
`1815847704f34f96e066b84196b24b4504819ca35b0c9492b91575925626e645`.
Their `files/inputs.json` files matched
`cbe4d7f51ff5c5b4fe9c7a0ba7588521416b6e6e0d92fdd05d308efaaa0d3bda`.
All 78 host tests passed, including seven MSI readback tests.
The supervisor checked the installation ISO and prepared a seed and
a 160 MiB result volume without starting Windows. See `compiler-kit-01.json`,
`upstream-checks.json`, `media-comparison.json`, `zbus-portable-01.json`
and `candidate-media/prepare-01/preparation.json` under
`artifacts/rust/prototype/edbe202/offline/windows-current`.

At `f20c4f99`, the nine members of the
[Windows compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49284650505/artifacts/16751810103)
matched the desktop, worker and event message inputs. The host replay
restored 475 crate archives. The inventory and x64 features from
`credit-edbe2024-01` matched this revision's Git review. The previous
`edbe2024` discs retain the four original drivers from `c14ddb12`.

The two 1,225,881,600-byte compiler discs matched SHA-256
`a3249e93e886a9648388f65a714445ca280295c1b12d10d4da01ad9e8dbfd6bb`.
Both input manifests matched
`49b6602a587f7488e7d490661405f83e89261daf75be89f6cd35a768cbf2639b`.
All 78 host tests passed. The supervisor verified the installation ISO
and prepared the seed and result volume without starting a guest.
See `compiler-kit-01.json` in
`artifacts/rust/prototype/f20c4f9/offline/windows-current` and the
[installer comparison](../../msi/offline-msi.md#preparation-at-f20c4f99).
The native compiler and installer runs require separate guests.

At `11ed12c4`, all nine files in the
[compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49296623346/artifacts/16759360351)
matched the desktop, worker and event message inputs. The offline replay
restored 475 crate archives. Both Windows source indexes still matched
`credit-edbe2024-01-ordinary`. The inventory and x64 features matched the
candidate. The four drivers from `ef471fa6` reproduced the previous
`f20c4f99` staging files.

Both 1,225,943,040-byte compiler discs matched SHA-256
`a902ce7b429d6aa267497e6e47047c3140f6edf7f8d8cf2d6af5be38c1edf73c`.
Both input manifests matched
`ba99a5a51b50749c11e985606c13687df0916e967a239f2fcbb7c0532e866712`.
PowerShell aborted during the first host test run under a virtual
memory limit. With a 256 MiB .NET heap limit instead, all 78 tests
passed. The supervisor verified the installation ISO and prepared
the provisioning media without starting Windows. See
`artifacts/rust/prototype/11ed12c/offline/windows-current/compiler-kit-01.json`
and the [MSI checks](../../msi/offline-msi.md#preparation-at-11ed12c4).
Both native comparisons still require separate guests.

At `7fb475ba`, all nine files in the
[compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49318156984/artifacts/16772930211)
matched the desktop, worker and event message inputs. The offline replay
restored 475 crate archives. Both Windows source indexes still matched
`credit-edbe2024-01-ordinary`. The inventory and x64 features matched the
candidate. The four drivers from `15daace9` reproduced the previous
`11ed12c4` staging files.

Both 1,225,984,000-byte compiler discs matched SHA-256
`b577f23af2be767da46e44a5524c54663174c48923dc92b108eb557703f8d5f4`.
Both input manifests matched
`83ffa4e11bb1d3a4b18fcc4ec2cae385116d4aadb97db7fcf6294ce86889b5f6`.
All 78 host tests passed with a 256 MiB .NET heap limit. The supervisor
verified the installation ISO and prepared the provisioning media
without starting Windows. See
`artifacts/rust/prototype/7fb475b/offline/windows-current/compiler-kit-01.json`
and the [MSI checks](../../msi/offline-msi.md#preparation-at-7fb475ba).
Both native comparisons still require separate guests.

At `567c8472`, all nine files in the
[compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49343428738/artifacts/16786348068)
matched the desktop, worker and event message inputs. The first offline
replay ended with status 143 before it wrote a source receipt. A fresh
replay restored all 475 crate archives. Both Windows source indexes matched
`credit-edbe2024-01-ordinary`. The inventory and x64 features matched the
candidate. The four drivers from `69a99569` reproduced the previous
`7fb475ba` staging files.

Both 1,226,004,480-byte compiler discs matched SHA-256
`c0d1acce454afff9bba901c73bf2597716ee937365a2d8adc923d263d7298bcb`.
Both input manifests matched
`b1b83978c57d9173f47eaae3f8b8653a06efeba594771f033ae151b31bc1fc47`.
All 78 host tests passed with a 256 MiB .NET heap limit. The supervisor
verified the installation ISO and prepared the provisioning media
without starting Windows. See
`artifacts/rust/prototype/567c847/offline/windows-current/compiler-kit-01.json`
and the [MSI checks](../../msi/offline-msi.md#preparation-at-567c8472).
Both native comparisons still require separate guests.

At `00ef48f4`, all nine files in the
[compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49368723206/artifacts/16799276901)
matched the desktop, worker and event message inputs. The offline replay
restored 475 crate archives. The compiler receipt and restored copy of
`rust/desktop/src/graphics.rs` matched the candidate Git file
(`9f0faa3c29319ce6e89fafaad586938260d0ec88fda2cfca068f5c0fa5b3cccd`, SHA-256).
Both Windows source indexes matched `credit-edbe2024-01-ordinary`.
The inventory and x64 features matched this revision.
The four drivers from `e59baeec` reproduced the previous
`567c8472` staging files.

Both 1,226,014,720-byte compiler discs matched SHA-256
`8d623601bf7b8c1f06aa5c4e7a9ee738a51ad391461d4ff28a426ed9f8ec888c`.
Both input manifests matched
`30bde49898f9ba75b017394f8384dfd459cde26d72d749c4626d97e520d2fbef`.
All 78 host tests passed with a 256 MiB .NET heap limit. The supervisor
verified the installation ISO and prepared the provisioning media
without starting Windows. See
`artifacts/rust/prototype/00ef48f/offline/windows-current/compiler-kit-01.json`
and the [MSI checks](../../msi/offline-msi.md#preparation-at-00ef48f4).
Both native comparisons still require separate guests.

At `bb98cf11`, all nine files in the
[x64 compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49470142472/artifacts/16846789340)
matched the desktop, worker and event message inputs. The offline replay
restored 475 crate archives. All 27 desktop sources in the compiler
receipt matched both the restored checkout and the original Git files,
including `src/platform_windows/appearance.rs`. The four drivers from
`b14fc689` matched both earlier `00ef48f4` stages.

We extracted and checked both 1,226,108,928-byte compiler discs.
Their SHA-256 was
`802a77debf68e63fe18ca41aebb51577f37a302f895c59993339d47f98444f05`.
Both input manifests matched
`937bd10a268f9ebec522d98f1fa869cd69a72fd2393dbdc2dbb721591983d48b`.
All 78 host tests passed with a 256 MiB .NET heap limit.
Both supervisors checked the installation ISO and prepared their
provisioning media without starting Windows. The record in
`artifacts/rust/prototype/bb98cf1/offline/windows-current/compiler-kit-01.json`
includes the [MSI preparation hashes](../../msi/offline-msi.md#preparation-at-bb98cf11).
Run the two native comparisons in separate guests.

At `37a79e77`, all nine files in the
[x64 compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49513191776/artifacts/16865243301)
matched the desktop, worker and event message inputs. The offline replay
restored 475 crate archives. All 28 desktop sources in the compiler
receipt matched the restored checkout and Git, including the new
`src/platform_linux/notices/portal.rs`. The four drivers at `99d7f5d1`
matched both earlier `bb98cf11` staging directories.

Both 1,226,211,328-byte compiler discs matched SHA-256
`981d9560c80e5f10e002d8255b085619bdac158a559051a925869e2f47a4be70`.
Their input manifests matched
`7b4044f26d03b0696e68bf6f04d21edbdcede8eb70a5f5ac67e40eb1fa975421`.
Every extracted file matched its staging copy. All 78 host tests passed
with a 256 MiB .NET heap limit. Both supervisors checked the installation
ISO and prepared their provisioning media without starting Windows.
See `artifacts/rust/prototype/37a79e7/offline/windows-current/compiler-kit-01.json`
and the [MSI preparation](../../msi/offline-msi.md#preparation-at-37a79e77).
Run the two native comparisons in separate guests.

At `2d37d918`, all nine files in the
[x64 compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49523445209/artifacts/16870638652)
matched the desktop, worker and event message inputs. The offline replay
restored 475 crate archives. All 28 desktop sources matched Git and
the compiler receipt. The four drivers from `075c0dfa` matched both
earlier `37a79e77` staging directories.

The [source credit review](../../../../../docs/status.md#source-credits-after-37a79e77)
changed the combined inventory. The file on both discs matched SHA-256
`cc1381eab8b9b057288d42aed4b1a1abbd4d4ec01b45043359b0939a9f472a7c`.
Its canonical JSON matched the candidate's `inventorySha256`. All eight
added comment ranges matched five files in the original crates. The
Windows x64 feature file was unchanged. Keep `source-comments.json`
with the compiler receipts in
`artifacts/rust/prototype/2d37d91/offline/windows-current`.

Both 1,226,254,336-byte discs matched SHA-256
`09a526b056ba302a11c347da8e6161ff48372c8cb7652ac3e81e726f4130d768`.
Both input manifests matched
`43f8e2ff228efe02b8217c519ee6aac58c02ca30c412953fb6bf678da394cf8d`.
Each extracted file matched its staging copy. All 79 host tests passed
with a 256 MiB .NET heap limit. Both supervisors verified the installation
ISO and prepared provisioning media without starting Windows. See
`compiler-kit-01.json` and the [MSI preparation](../../msi/offline-msi.md#preparation-at-2d37d918).
Run the two native comparisons in separate guests.

At `58d54666`, all nine files in the
[x64 compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49532569373/artifacts/16877102783)
matched the editor, worker and event message inputs. The offline replay
restored 475 crate archives. All 28 desktop sources matched Git and the
compiler receipt. The eight source comment ranges and the Windows x64
feature file matched the previous review. The four archived drivers at
`0db70431` matched both earlier `2d37d918` staging directories.

Both 1,226,274,816-byte compiler discs matched SHA-256
`f436fe2e1ba251b5a4b316ae66e35bbe4e23be6984cfc54fc7622a772db3bbed`.
Both input manifests matched
`0f2d8515a414e585837b61115586f0100081dc442070cd826e2a3c5928a5595f`.
All ten files extracted from each disc matched their staging copies. All
79 host tests passed with a 256 MiB .NET heap limit. See
`artifacts/rust/prototype/58d5466/offline/windows-current/compiler-kit-01.json`
and the [MSI preparation](../../msi/offline-msi.md#preparation-at-58d54666).
Both supervisors verified the installation ISO and prepared seed and result
media without starting Windows. Run each native comparison in a fresh guest.

At `f6ca516c`, all nine files in the
[x64 compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49539238070/artifacts/16880726467)
matched the editor, worker and event message inputs. The offline replay
restored 475 crate archives. All 28 desktop source files matched Git and
the compiler receipt. The eight source comment ranges and the Windows x64
features matched the previous review. Both earlier `58d54666` stages
matched the four archived drivers at `1b5656b6`.

The two 1,226,295,296-byte compiler discs were identical. Their SHA-256 was
`2118d662f0e956b083ba64aef49ba22bb7594ece4f6e0596b97b28794d14d127`.
Both input manifests matched
`19ccbd9c04859e6e930bb328920e8a3745407bd7d8608b806bf0d3479a0787bc`.
All ten files extracted from each disc matched their staging copies.
All 79 host tests passed with a 256 MiB .NET heap limit. See
`artifacts/rust/prototype/f6ca516/offline/windows-current/compiler-kit-01.json`
and the [MSI preparation](../../msi/offline-msi.md#preparation-at-f6ca516c).
Both supervisors verified the installation ISO and prepared seed and result
media without starting Windows. Run each native comparison in a fresh guest.

At `83b43f00`, all nine files in the
[x64 compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49690458492/artifacts/16949459729)
matched the editor, worker and event message inputs. The host replay
restored 475 crate archives. The 28 desktop source files matched Git
and the compiler receipt. The eight source comment ranges and the
Windows x64 feature set matched the earlier review. Both `f6ca516c`
stages matched the four drivers at `07ae5ed2`.

Both 1,226,387,456-byte compiler discs had SHA-256
`60787c5c99e7b59c91a7a2847c4d200f9f1508559ab8f32f4bd29311de68f78f`.
Both input manifests had SHA-256
`9470eb0870ddd1e54ef1db75746c5cb1a039098b664f15e044b8a524089b5622`.
The ten files extracted from each disc matched their staging copies.
All 79 host tests passed with a 256 MiB .NET heap limit.
See `artifacts/rust/prototype/83b43f0/offline/windows-current/compiler-kit-01.json`
and the [MSI preparation](../../msi/offline-msi.md#preparation-at-83b43f00).
Run the native compiler and MSI comparisons in separate disconnected guests.

At `ebfbe9f5`, the nine inputs in the
[x64 compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49699946393/artifacts/16956155146)
matched the editor, worker and event message files. The isolated host
replay restored 475 crate archives. All 28 desktop sources matched
Git and the compiler receipt. The eight source comment ranges and
the Windows x64 features matched the earlier review. Both `83b43f00`
stages matched the four drivers at `470e7612`.

Both 1,226,407,936-byte compiler discs had SHA-256
`bcc16a96db296d3e442d30065b5000310e85d1f3b64dda86a7eac45a7d8e4d51`.
Both input manifests had SHA-256
`2dbc618238fb080a79130ed2789191f7438d602baa7d08bd09fc6957d2a1762c`.
The ten files extracted from each disc matched their staging copies.
All 79 host tests passed with a 256 MiB .NET heap limit.
See `artifacts/rust/prototype/ebfbe9f/offline/windows-current/compiler-kit-01.json`
and the [MSI preparation](../../msi/offline-msi.md#preparation-at-ebfbe9f5).
Run the native compiler and MSI comparisons in separate disconnected guests.

At `bc7b7918`, all nine [compiler archive inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49845639446/artifacts/17022977158)
matched the original desktop, worker and Windows event resources. The host
restored 475 crate archives. All 28 desktop sources and eight source
comment ranges matched. Both `9bd98eb0` stages matched the four build
drivers in `5305ebd6`. The two new discs each contained ten verified
files and measured 1,226,520,576 bytes. All 79 host tests passed.

| File under `artifacts/rust/prototype/bc7b791/offline/windows-current` | SHA-256 |
| --- | --- |
| `candidate-media/compiler.iso` and repeat | `bfcd17bc1cf9d619ee7236a12f562829932ae0abd33cc78df54b734b39e7c4e4` |
| `candidate-media/files/inputs.json` and repeat | `26d0a19dd60e3999df194adfaf9346bdd358a6eb22b9263fa0cac67785dd2152` |
| `media-comparison.json` | `281ff393e2ed6deabfebfad8d10a9e0ce4d63213e9a505a2c59c55a341b0764a` |

The [MSI control](../../msi/offline-msi.md#preparation-at-bc7b7918) uses a separate
disc and fresh installation. These host checks establish the input bytes
for each offline run.

At `9bd98eb0`, all nine files in the
[x64 compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49710372592/artifacts/16961005377)
matched the editor, worker and event message inputs. The isolated host
replay restored 475 crate archives with `LC_ALL=C.UTF-8`. An earlier
attempt with `LC_ALL=C` failed while reading Unicode data as ASCII.
All 28 desktop sources matched Git and the compiler receipt. The eight
source comment ranges and the Windows x64 features matched the earlier
review. Both `ebfbe9f5` stages matched the four drivers at `4ed46e54`.

Both 1,226,428,416-byte compiler discs had SHA-256
`3b7ecf64d2a84e0f764a19484d35c081f96fe978e539895786457a5f5ef44c93`.
Both input manifests had SHA-256
`945c9c4cb4e6494894ac56b5943fddeefc4f04e9554d6fd40e8b38f72d104ab4`.
The ten files extracted from each disc matched their staging copies.
After comparison, local Btrfs reflinks replaced the duplicate stage and
the first stage's source TAR. Byte comparisons and SHA-256 checks passed
again on the separate files. See `storage-receipt.json` beside the kit.
All 79 host tests passed with a 256 MiB .NET heap limit.
See `artifacts/rust/prototype/9bd98eb/offline/windows-current/compiler-kit-01.json`
and the [MSI preparation](../../msi/offline-msi.md#preparation-at-9bd98eb0).
Run the native compiler and MSI comparisons in separate disconnected guests.

The `c4612411` discs use the drivers at
`a3326b356d98a70796e03bc98aa1f1704d370907`. All four files in both
staging directories matched those Git objects. The compiler discs
share the input receipt SHA-256
`6c76ac0ee9bf442908d763cd47de0e2ad3de98c9f36bee9eec6e50866f9fe8a4`.
The `25221fec` compiler and installer discs use the drivers at
`38239d22a85fc8545898a0f0ec8a5ebdf09ad841`.
The `db0ade09` compiler and installer discs use the drivers at
`03eafac939d8b83bbb40a11d2222d757bd4d3f46`. This includes the COFF
layout report and independent reconstruction of the message resource.
The `77569b9f` and `dab7a4d5` discs use the driver set at
`54b2613e8c7904be387aa05d6745b5645d8bbc42`, before the
[data section comparison](coff-inputs.md#compare-the-rust-objects-in-the-data-section).
The `08551812` DVD uses the extended checkout driver from
`918c0ecd5d35ea0f994f9953f4b104f8320ae4e1`. Before editing the drivers
for another candidate, add the latest measured set to `FROZEN_CANDIDATES`
with its Git commit and hashes from `inputs.json`. Check the selection
with [the driver tests](test_guest_media.py).
For a new candidate, add its measured source TAR, package receipt and
portable ZIP hashes to `guest_media.CANDIDATES` and its full revision to
`guest_checkout.CANDIDATES`. Retain all earlier driver sets. The new
stage uses the four current driver files and checks that its checkout
driver accepts the selected revision. After assembling the DVD, record
the ISO and `inputs.json` hashes in `guest_vm.CANDIDATE_MEDIA`. Check the
driver selection and media bindings before preparing the guest. Use
Python 3.13 with Pillow for the full host suite. The COFF path checks
require `ntpath.isreserved`, which Python 3.12 lacks.

```sh
python3.13 -B -m unittest discover -s tools/rust-qa/prototype/offline/windows -p 'test_*.py'
```

Keep the [Actions run ID and artifact digests](../../../../../docs/rust/candidate-artifacts.md)
with the evidence. Start with the [complete download checks](../../../../../docs/rust/windows-support-recovery.md)
and keep `verified.json` beside `archives/`. For new x64 kits the
[input verifier](candidate_inputs.py) requires separate project,
kit, payload and compiler records from one run. It compares all
eleven compiler files with both embedded program ZIPs and the
event and guard files in the payload. It also checks the three
accompanying notices against the compiler download before unpacking
the three build inputs and their sums. Keep the original ZIPs intact.
Use `--verify-compiler` to request the compiler check for older kits.
The historical example below used three downloads and nine compiler
files. The verifier checks the source TAR, compiler ZIPs, receipts,
packaged programs and SPDX inventory.
It verifies the unpacker against the candidate commit before the first run. Review the measured pins in `archive-checks.json`
before adding a candidate. Use a fresh destination.
Run the host replay in a UTF-8 locale. The Unicode table generator
reads UTF-8 source data using the locale encoding.

```bash
set -euo pipefail
umask 077
qa=tools/rust-qa/prototype/offline/windows
revision=07e3a7efc245916cccf2236985b6cb91d56fd93c
download=artifacts/rust/prototype/$revision/cloud-1219
base=artifacts/rust/prototype/${revision:0:7}/offline/windows-current
export LC_ALL=C.UTF-8
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH" CARGO_NET_OFFLINE=true
python3.13 -B "$qa/candidate_inputs.py" --revision "$revision" --verify-compiler \
  --verified "$download/verified.json" --output "$base"
(cd "$base/isolated" && python3.13 -B kit/replay.py --work replay)
```

At `07e3a7ef`, all nine files in the [compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50489928554/artifacts/17310798243)
matched the source and payload inputs. The host replay restored 475 crate
archives and checked 31 desktop and six shared tray source files.
The x64 Windows feature graph and inventory from the authenticated Linux
x64 input archive matched the Git review. Expect `nativeBuilt: false`
in `archive-checks.json` and `compiled: false` in
`isolated/replay/sources.json`. Set `download` to the corresponding local
directory when using a separate verified copy.

The private compiler DVD, MSI DVD and native guest runs were **not
performed in Cloud**. The private tool and Python ZIPs from `170eb55a`
are required locally. The guest supervisor rejects `07e3a7ef` in both
modes until the corresponding DVD and manifest have been measured and
registered. Keep the two guest runs separate. Never substitute the
excluded `56a25007` media.

For the historical `182d21a4` example only, set
`source_sha` and `payload_sha` to those SHA-256 values without the prefix.
The Bash example assumes the original Actions archives are in `archives`.
Use an empty destination for each extraction.

```bash
set -euo pipefail
umask 077
revision=182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d
qa=tools/rust-qa/prototype/offline/windows
archives=artifacts/rust/prototype/$revision/local-1213/archives
base=artifacts/rust/prototype/${revision:0:7}/offline/windows-current
source_zip=$archives/windows-x64-sources-$revision.zip
payload_zip=$archives/windows-payload-x64-$revision.zip
printf '%s  %s\n' "$source_sha" "$source_zip" "$payload_sha" "$payload_zip" | sha256sum --strict -c -
mkdir -p "$base"
mkdir "$base/isolated" "$base/payload"
unzip -q "$source_zip" -d "$base/isolated"
unzip -q "$payload_zip" -d "$base/payload"
(
  cd "$base/isolated"
  sha256sum --strict -c SHA256SUMS
  mkdir kit
  tar -xf windows-x64-sources.tar -C kit
  cmp kit/reference/portable-package.json ../payload/windows-package.json
  portable_sha=$(python3 -c 'import json; print(json.load(open("kit/kit.json"))["compilerArchives"]["package"])')
  printf '%s  %s\n' "$portable_sha" ../payload/immich-folder-watch-windows-x64.zip | sha256sum --strict -c -
  CARGO_NET_OFFLINE=true python3 -B kit/replay.py --work replay
)
```

Reuse only the tool and Python ZIPs from the
[verified 170eb55a stage](native-guest.md#rebuild-the-portable-update-at-170eb55a).
The stage manifest authenticates the 6,185 tool files as a single archive.
The candidate DVD gets its own source TAR, reviewed inventory and x64
feature graph. The assembler checks both compiler archives, both portable
assembly hashes and the selected Git review. The private DVD contains no
prebuilt product executables. Keep it local. Set `windows_iso` to the verified
Windows Server 2025 x64 installation ISO.

```bash
tools=artifacts/rust/prototype/170eb55/offline/windows-current/guest-media/files
review=artifacts/rust/combined-profile/runs/encoded-http-projection-02
case "$revision" in
  07e3a7efc245916cccf2236985b6cb91d56fd93c)
    review="$download/rust-linux-inputs-x86_64/combined-profile/runs/candidate" ;;
  473eca1e0359b33561aef7531243c9dc78895991|659dcc94dbef2d72ad33e375680aad1db17186ba|\
  6d89e7d45497f7c485250cc57811d31cc8cd56e1|fea47882d9e42d8743e26b331e1b099eb1ec18bf|\
  982ec3a9725a353a7140da1e1c8948528c978d6e)
    review=artifacts/rust/combined-profile/runs/fiat-1213-02 ;;
  e1b3b728279c123a30ac6ce01f2177bb688e5f4d)
    review=artifacts/rust/combined-profile/runs/upstream-1213-03 ;;
  e9d077f76a81cac14e33350b6c82d2c8d582cb66)
    review=artifacts/rust/combined-profile/runs/upstream-1213-04 ;;
  78c476695b51adba2a429bcdaad1e8462fb63ecc|600e58ab6a2d083fbb72faaf840f9a3d32cbd976|\
  1782c07f84f89d880aa7639234373b7d5db6f225)
    review=artifacts/rust/combined-profile/runs/upstream-1213-06 ;;
  b38fec328663985b84575b55d61cb08c5c904332|9153d990cc4868b043839c9288f9c14f4ef56579|\
  49418a6fdc5cf8088b27f03eabd72e73af66c2fe|a83ecf87cebfabf171644a777eec9df0002b400d|\
  49860d2b5153e6279359a7bc939666a216916aef|635d0c64ed1022f2ad0df6ce4316b3325ba34e7e|\
  d1ef8a39f8e51c0bc53666b2eacb09e37447d722|0b717dbc23217861094403bd0d29c20d08ca4e2e|\
  0c18cca72fdcdac1ca9908f3b77394f2d7177c62|01d419856ec34dfb4d6ad291c8882dbc5d7aa67f)
    review=artifacts/rust/combined-profile/runs/reuse-1214-05 ;;
  edbe202430b4232cd4c49c5e3728d214f0820b07|f20c4f99ec6b2361dfea179085f974b7c0ea2eac|\
  11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5|7fb475ba29d8080d4d36cf66206a2e1b81611cf0|\
  567c847299727fc1e7bd24791f043bf2f77c0102|00ef48f4fca976135323ff8f360a69aab3244cb1|\
  bb98cf11ca2b64e9f710f77fe8d7f1dbee013170|37a79e7706d19b9ec4c5e167e1f9dca2fa01c917)
    review=artifacts/rust/combined-profile/runs/credit-edbe2024-01 ;;
  2d37d9187c717f32d2100b5fd269165bedfc8515|58d546665ad7dd1b74c445563b025ea3dc1974db|\
  f6ca516cc64acf0c6591f03946548c9c3cc12851|83b43f00850439d494ff33454609e686cacbaa27|\
  ebfbe9f5d7c3e378711365d47216f0a448ed8cdc|9bd98eb0b94a4d401a4d246d66b240247d0b6395|\
  bc7b7918849bf5d16f182fd3b583315599b774b5|d0e8d92e854256ad7416fcade700aa41049c9293|\
  bcb582c189ec9a4f81e98ce75241614e716cdd5d|6db1b8ece884a478711654c55f791936b1730699|56a250079d0ebbe4f2751c9714648ad801ea706e)
    credits=artifacts/rust/prototype/37a79e7706d19b9ec4c5e167e1f9dca2fa01c917/local-1215/checks/source-credits-01
    review=$credits/profile/artifacts/rust/combined-profile/runs/confirmed-01 ;;
esac
media=$base/candidate-media
python3 -B "$qa/guest_media.py" --revision "$revision" --tools-from "$tools" \
  --review "$review" --output "$media/files" --iso "$media/compiler.iso"
repeat=$base/candidate-repeat
python3 -B "$qa/guest_media.py" --revision "$revision" --tools-from "$tools" \
  --review "$review" --output "$repeat/files" --iso "$repeat/compiler.iso"
cmp "$media/files/inputs.json" "$repeat/files/inputs.json"
cmp "$media/compiler.iso" "$repeat/compiler.iso"
sha256sum "$media/compiler.iso" "$media/files/inputs.json"
```

Both comparisons must exit zero. Record the two measured hashes in
`guest_vm.CANDIDATE_MEDIA` in the printed order. Update the matching
pending-media assertions in `test_guest_vm.py` when admitting each disc.
The original `07e3a7ef` compiler receipts confirm `presser 0.3.1` for
the desktop and `libc 0.2.191` with `default` and `std` for the worker.
Add the revision to `cargo_outputs.REVISIONS` alongside the measured
compiler DVD to collect both target archives during the build. Rerun
the Windows host test suite above before attempting guest preparation.

Once both digests are in `guest_vm.CANDIDATE_MEDIA`, use the
[media comparison](compare_media.py) for candidates restored through
`candidate_inputs.py`. It checks both stages against the pins, rejects
shared files and compares the original archive count and worker receipt
with the source kit. Keep `media-comparison.json` with the input records.

```bash
python3 -B "$qa/compare_media.py" --revision "$revision" --base "$base"
python_zip=$media/files/python.zip
guest=(python3 -B "$qa/guest_vm.py" --revision "$revision" --ram 3072
       --compiler-iso "$media/compiler.iso" --windows-iso "$windows_iso" --python "$python_zip")
attempt=01
case "$revision" in
  07e3a7efc245916cccf2236985b6cb91d56fd93c) guest+=(--observe-cargo-outputs) ;;
  d0e8d92e854256ad7416fcade700aa41049c9293) guest+=(--observe-cargo-outputs); attempt=02 ;;
  bcb582c189ec9a4f81e98ce75241614e716cdd5d|6db1b8ece884a478711654c55f791936b1730699|56a250079d0ebbe4f2751c9714648ad801ea706e)
    guest+=(--observe-cargo-outputs) ;;
esac
"${guest[@]}" --output "$media/prepare-$attempt" --prepare-only
```

The preparation checks the DVD, embedded Python, package
receipt and installation image and creates temporary provisioning media.
It leaves `guestStarted` false. After the
[local infrastructure checks](../../../windows-local/README.md) and once
the exclusive VM slot is free, start the fresh offline installation.
The supervisor automatically provisions the separate NTFS checkout on D.
For `07e3a7ef` and the historical controls with Cargo capture enabled, retain the
[two additional Cargo output records](cargo-outputs.md)
from that same build. Use a fresh attempt number for any repeat.

```bash
run=$base/guest-build/native-01
"${guest[@]}" --output "$run"
python3 -B "$qa/compare_native.py" "$run" \
  "$base/payload/immich-folder-watch-windows-x64.zip" \
  "$base/isolated/kit/reference/portable-package.json" > "$run/comparison.json"
```

Check `verified.json` and `comparison.json` for the standard account,
source revision, physical checkout, both linker captures, the three
executable and compiler receipt comparisons, ZIP digest, guest shutdown
and encrypted disk disposal. A ZIP assembled on the host from the returned
programs has a separate result. Different DEFLATE implementations such as
zlib and zlib-ng can encode identical members differently. Preserve both
archive hashes and report the native result independently.

### Offline MSI reconstruction at `07e3a7ef`

The [private MSI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50489928554/artifacts/17311164724)
and [linked outputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50489928554/artifacts/17311482350)
contained identical copies of `prototype.msi` and `build.json`. On Linux,
restoring the full 2,436-commit first-parent history and using the
original process guard receipt reproduced the packaging recipe for
`0.2.2436`. The event DLL and compiler receipt matched the payload.
The disconnected Windows link and independent DLL build remain untested.

Use the full local checkout, the authenticated `download` directory and
the private `tools` directory above. Set `wix` to the verified WiX SDK
NuGet package. Follow [Prepare on Linux](../../msi/offline-msi.md#prepare-on-linux)
with the following inputs in place of its historical revision and paths.
Keep the full repository history and both DVD copies private.

```bash
revision=07e3a7efc245916cccf2236985b6cb91d56fd93c
inputs="$download"
compiler="$tools"
msi=tools/rust-qa/prototype/msi
work="$inputs/checks/msi-control-prep"
python3.13 -B "$msi/test_offline_msi.py"
python3.13 -B "$msi/offline_msi.py" --revision "$revision" \
  "$inputs/archives/windows-payload-x64-$revision.zip" \
  "$inputs/private-rust-msi-x64/build.json" "$compiler" "$wix" "$work/files"
```

Continue at `export TZ=UTC` in the linked procedure. Repeat the staging,
timestamp normalization, ISO build and readback with a fresh `work`
directory. Both `inputs.json` files and both ISOs must match byte for byte.
Register the measured ISO and manifest digests in `guest_vm.MSI_BUILDS`
with the matching collection directory, message tools, bootstrap and
`offline_msi.UPDATE_2436` hashes. Remove only this revision from
`PENDING_MSI_MEDIA` and rerun `test_guest_vm.py MsiReadbackTests`.
Then use the [MSI guest procedure](../../msi/offline-msi.md#run-the-archived-disc-in-the-local-windows-x64-guest)
with the same `revision` and `inputs`. Require `nativeMsiByteIdentical: true`,
matching event messages and byte-identical copies of the original MSI
and build receipt. Check guest shutdown and encrypted disk disposal.

### Offline inputs for `25221fec`

Set `revision` to `25221fec504d627563d0a3a29d1b8dc0cbdf080f` for the
[Windows x64 archives](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49085539906).
The isolated replay restored the source kit. Two independent preparations
matched byte for byte. The supervisor created a 160 MiB seed with
`--prepare-only`. The native offline build still needs a fresh guest.

| File in `25221fe/offline/windows-current` | SHA-256 |
| --- | --- |
| `candidate-media/compiler.iso` | `73b6c08b865f3e1ed0e849b8d365172b0d8687048b4ac60bf2dfbfcaea355f83` |
| `candidate-media/files/inputs.json` | `3db1fd79d9b03f9f228c9819254ceb436e2c2fa4962360d748dccf075f9b59f4` |
| `media-comparison.json` | `ee2db0b5352dc0d35f27829d8614c28ee61d948c13706e7ba2d6e811332493ea` |

### Offline inputs for `db0ade09`

Set `revision` to `db0ade092c6d1b91a3b24a41c5075acbea7eb93c` for the
[Windows x64 archives](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49082302786).
The isolated replay restored the source kit. Two independent preparations
matched, including the COFF object observer. With `--prepare-only` the
supervisor created a 160 MiB seed without starting a guest. Windows
compilation and comparison remain separate from this input check.

| File in `db0ade0/offline/windows-current` | SHA-256 |
| --- | --- |
| `candidate-media/compiler.iso` | `fec0869b3dbc8c2c9789a08fadcdf2c8ad1edf70ccf0d4ad7f7e3e5017cd42fe` |
| `candidate-media/files/inputs.json` | `2eb86778add00323b2fb0774d26b2322ca830f3219208480a895281d09b9463b` |
| `media-comparison.json` | `996d6fffc24c6973205ce6efa8e026f28ee383b44e833299f3ae91869848abcb` |

### Offline inputs for `dab7a4d5`

Set `revision` to `dab7a4d5637924fb013f96e0e300b31bbb11ae06` for the
[interruption control](../../../../../docs/rust/candidate-artifacts.md#import-interruption-control-at-dab7a4d5).
The isolated source replay passed. Two preparations reproduced the
same DVD and manifest. The supervisor verified its inputs and prepared
the seed with `--prepare-only`. This did not run the Windows compiler.
The [separate installer disc](../../msi/offline-msi.md) takes the
original portable package as input.

| File in `dab7a4d/offline/windows-current` | SHA-256 |
| --- | --- |
| `candidate-media/compiler.iso` | `c9cb9e69cba06fa716a38333f0eb4dc3b85112206f0546aed79fbb2427d0ee7a` |
| `candidate-media/files/inputs.json` | `5b0ac6f093c3b4c4fa73b6ba4642580f14d1e0413ca300d16a096a24c59e42b4` |
| `media-comparison.json` | `69fedc74402a8f8fc0586570a1091b1a63d771407ef8e7dd85847852d48e19a6` |

### Offline inputs for `77569b9f`

In the candidate procedure above set `revision` to
`77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e`. The two
[Windows archives](../../../../../docs/rust/candidate-artifacts.md#first-installer-with-the-rust-process-guard-at-77569b9f)
restored 475 registry archives and the original source receipt on Linux.
Two independent staging directories gave identical inputs and DVD
images. The native compiler run is still required. Use the separate
[installer build](../../msi/offline-msi.md) to check the final MSI
from the original payload.

| File in `77569b9/offline/windows-current` | SHA-256 |
| --- | --- |
| `candidate-media/compiler.iso` | `21d1660c65e6c5f037c3d349c6b4f7319ce0858df96e200ee7a4d5e38658964b` |
| `candidate-media/files/inputs.json` | `96b3e6d363111c2d7f418eb24f466ad3be5675821aa4ac393cb753ac9ea5da8a` |
| `media-comparison.json` | `627347e03e29b5688376dd18c5936459bdb341de87c507a74dedef2ed31ad8ed` |

### Offline inputs for `0bbaf0d7`

Windows run `49053375310` produced both inputs. The package receipt in
the source kit matched the full payload receipt, including all ten
portable members. The Linux replay checked out
`0bbaf0d7ec7cb127a6aab2251c7729a70b2f4d4b`, restored 475 registry
archives and reproduced the worker source receipt. The kit separately
includes the three text renderer crates and `hyper-util`.

The two DVD assemblies passed readback and matched byte for byte at
1,224,458,240 bytes each. The [comparison](compare_media.py) also checked
all nine input files in each stage. The native compiler result belongs
to the subsequent Windows guest run.

| Input | SHA-256 |
|---|---|
| Actions source ZIP `16650503957` | `24a2f854ddb3b00c5ac54b2b0cb821b6012a4f49737d6023497d0b359b3a460e` |
| Actions payload ZIP `16650684224` | `54c0a98633bb116b3d2392c4df5c0544af8cf69eec7b98e3442e3e48a11c9e45` |
| `windows-x64-sources.tar` | `6baf9f01b09a765b58c6add7b119fb4dc7403c282e131523b61bd27c95bee0e8` |
| `windows-package.json` | `d51cfc1e5cae08929a016eba0ec86c89f927adb749dd71ccb111e1e299ba3cb3` |
| Portable ZIP | `f5630df13bd79f35d68e70aca6289d7bef6695c6a0b941538d096d37c859083c` |
| `inputs.json` | `e3df61feda1b40577ed1703f292c3fe4ab5872aaf3d18b720737729af81df5c7` |
| `compiler.iso` | `2d9e7f4a803bc7c3e38329535c8d586a1c17c4cae15bfa98e02d3cf88c708240` |

### Offline inputs for `08551812`

In Windows run `49049565872`, the source and payload archives yielded
identical copies of the full package receipt. On Linux, Rust 1.100.0
restored 475 original archives and reproduced the worker source receipt.
Two independent assemblies passed DVD readback and the byte comparisons
above. Each ISO has 1,224,396,800 bytes. These checks cover the inputs
to the native build. Check the guest result separately.

| Input | SHA-256 |
|---|---|
| Actions source ZIP `16648902918` | `5b82f4e7b2ca42a9f168835210db19901af1b4a77bbb3a2a753b0cd49d605a3f` |
| Actions payload ZIP `16649790480` | `714d62923d07c9edb19cb511cfdf8f977dd0d16dddd29a6aabf9c11467ecc38b` |
| `windows-x64-sources.tar` | `333a566409aa77d1c4ec4fb68f8650de5505aeffee97fa28bcb6a9a9fe86d436` |
| `windows-package.json` | `d34a0eaee1fc25a96aa4e9593d99d8a4acc917fa5f9a711a5dc17c245c25d24b` |
| Portable ZIP | `e5be00b4d0da88a2b51ef99ba4456fa9aca962db87c4a157e986626ab91f8078` |
| `inputs.json` | `20792c020c12fdeb45599cabc41a74c9a0411c9b6777d5ff66292a6d94678e3b` |
| `compiler.iso` | `e8a989ae4476726157304ea3104b6865ad3811fa34888d058b0e528ce462eaba` |

## Native compilation and comparison

These instructions apply to historical kits with all three programs
compiled for MSVC. Start a Windows x64 Visual Studio developer shell with the native compiler,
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
