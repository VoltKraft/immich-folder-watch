# Compile both ordinary Windows x64 programs

The native x64 developer prompt builds `ifw-combined-assessment.exe` and the ordinary WARP
editor `native-gui-assessment.exe` in one offline Cargo invocation. The input is the x64 row of
the ordinary four-target selection. The seven selected files, source revision and Fedora x64
resolver receipt digest are in [source-index.json](source-index.json).

The x64 and ARM64 indices previously used the Fedora selection at `8c795b9`.
Its receipt has SHA-256 `160fc80626a72fac84d01c8d7d55e2c522cf6a9c8259cea7acea7a415838a5df`.
The embedded editor sources include the revised YAML manifest, normalized
configuration model and scalar scanner. All four targets kept their previous
registry packages, features, locks and original third-party notices.

The indices at `47b8db2` include the product's normalized YAML writer in
the embedded editor sources. The Fedora resolver receipt has SHA-256
`35017735837be65dfa0b6f17c35a94ee9b8cca728f0a24b4e005015ecb940da2`.
Two offline runs reproduced all 21 selection files byte for byte, and the
ordinary GUI graph check rebuilt and verified the report for each target.

The selection at `259ec5a` binds the runtime path model and the native
Windows short-name adapter. The ordinary resolver receipt has SHA-256
`b971f3da6afb6eeec9eb773417921a19bebdd8bf7e078bb37ec90d06db06364c`.
The inventory worker source index also includes the Windows adapter.
The native offline worker rebuild and Windows staging readback are recorded in
`artifacts/rust/rw03-yaml-legacy-path-selections/259ec5ae92cfd752d0235b4e0fc6f251a4649a7b/worker-verified.json`.

Use the pinned toolchain, a full rewrite checkout and the completed single-program compiler
baseline from the same job. In its x64 Visual Studio developer environment run

```powershell
python -B tools/rust-qa/combined-profile/ordinary/windows/compile_x64.py --baseline artifacts/rust/combined-profile/runs/local-x64-inputs --fetch --output artifacts/rust/combined-profile/runs/ordinary-x64-inputs
```

The output directory must be new. Initial acquisition uses the existing source and font pins.
The baseline inventory supplies the reviewed registry trees. The normal editor stager reconstructs the
retained window and painter from their original archives. The two clean lock resolutions, combined
feature graph, projected first-party inputs, renderer archive and notices must reproduce the seven
original files byte for byte. The complete resolution has 255 normal/build package identities and
624 edges. The checked source directories, SQLite configuration and five verified fonts are used
when compiling. Cargo uses two build jobs. Source and lock checks run again after the link.

The archive contains the following evidence.

- `bin/` holds both native PEs. Each has its own original MSVC `/dependents` output under `imports/`.
- `build.log` holds Cargo's original compiler stream. The compiler checks every manifest and target
  against the verified Cargo metadata. The portable [binary-target reader](cargo_witness.py) checks
  each program's package identity, manifest, entry source, native release output and completed build.
- `selection/` contains the seven reproduced originals. `project-sources.zip` preserves the first-party
  sources, generated manifests and lock, and project license. `compiler-units.json` records the actual
  units, features and native link directives. `x86_64-pc-windows-msvc.json` contains the target features
  used by the existing unit checker.
- `compiler.json` binds the native revision, run and attempt, original selection, both images and
  import reports, compiler version and every other archive member's digest. Runtime and desktop
  observations require the original archive on the local Windows VM.

## Reproduce or update the source index

At `5076c06d` both offline resolutions reproduced all 20 files and
receipt `95d550f5ae8e4ebeed31867a132e892b9477b80fbad47799cdca977635e4b741`.
Only the Windows adapter in safe-fs changed since `2953deb7` in the
84 ARM64 and 83 x64 project entries and the 24 worker inputs. The
other six selected files per target are unchanged.

At `2953deb7` the [ARM64 comparison](https://github.com/VoltKraft/immich-folder-watch/actions/runs/51461338897)
stopped at the project source list. Both Windows inventories include
the Linux adapter in safe-fs. The startup flush changed that file.
Two offline resolutions reproduced all 20 files and receipt
`bc35e2ac210cd3868e315e4d331d62e6488b7ce74526bb32c8859aec52e699bc`.
The 84 ARM64 and 83 x64 project entries each differ from `16859c15`
only at that adapter. The other six selected files on each target
still match. The [24 worker inputs](../../../performance/worker-inputs.json)
include the same change.

At `16859c15` both offline selections reproduced all 20 files and
receipt `47d60799f0a7eabf39ec07db80bc76daf0ec26ae38a21acbdae6844deea5f56b`.
The x64 CPU painter uses the projected egui-wgpu crate from the compiler
directory. Its archive, WGSL and staging script changed, updating
`cpu-source.zip` and `integrated-sources.json`. All seven ARM64 inputs
are unchanged. Both indexes refer to the same selection run.

At `499d6c01` two offline selections reproduced the same 20 files
and receipt `9fc0adacc478d9dcbbfbbce9aab9b2bed285670954fab19e43ad1661bdb0deb5`.
Regenerate both indexes together when the reviewed lock, additional
notices, project sources or retained driver changes. The ARM64 source
archive contains the GUI build driver. Its hash and the integrated
inventory changed when acquisition switched to pinned archives after
the AT-SPI backport. The separate Linux package at `01bab378` predates
that driver change. Use its own inputs for package replay.

At `4f1d3838` both offline selections reproduced the same 20 files
and receipt `8cbfd73e67fc681b7fe6f57f4576114ea0f1c43b41f05b028cd741b7f25a4ebb`.
The Windows project inventories pick up four safe-fs source changes.
The other six files on each Windows target are unchanged. The Linux
inventory also includes the earlier launch probe change at `0be2975e`.

At `58faa820` the retained registry and a fresh extraction of the cached
crates gave identical four-target output. The receipt SHA-256 is
`921758df4d05e5689ef96ec3fd8ee09116cb75e1b1dd1df8bb9214f7f9d0df4d`.
Compared with `de3531ce`, only the Linux safe-fs adapter hash changed in
the three project inventories. The other 17 files matched. Both Windows
indexes and the 24-entry worker list now identify this adapter.

At `de3531ce` the retained and freshly extracted registries produced
the same 20 files, with receipt SHA-256
`c49caac230ff37c221fbe08f102238bed0af1f70da2370caaaae42a25715957f`.
The only file change was the inventory reference in `profile.json`
for the [Fiat authors](../../../../../docs/rust/rw02-combined-notices.md#fiat-authors-for-ring-01714).
All seven members on each Windows target and all 24 worker inputs
matched. Each index now points to that source commit and receipt.

At `fea237c0` both offline selections gave receipt SHA-256
`5ca896c71a14cb8a992f8570930666a81b499c24c71f360b0440ed76cdca75da`.
All three project inventories changed only the SHA-256 of
`rust/crates/safe-fs/src/unlink_windows.rs` compared with `9f26e517`.
The generated Windows indices and inventory worker use this file.

At `9f26e517` the retained registry and a fresh extraction of the cached
crates produced identical selections with receipt SHA-256
`65e991004ae69189b20e6ffae431962461a41683f80e70d329edd59fe7d06848`.
Compared with `77ecfed4`, the three project inventories changed only
the safe-fs library and its Linux and Windows adapters. Both Windows
indices and the inventory worker now reference those sources.

At `77ecfed4`, the retained registry and a fresh extraction of the cached
crates produced the same 20 files for the four targets on Linux x64.
Both offline runs recorded receipt SHA-256
`4838c22faba4dc01cda122779122a08c1c9d7a379d38193952fcbef03312387d`.
Compared with `201f47dc`, only the three project inventories changed.
Each records the new hashes of `permissions.rs` and `requirements.rs`
under `rust/crates/ifw-immich/src/access/` from `e9113400`. Both Windows
indices accepted the two matching selections. Each verifier rejected
the other revision's inventory in both directions. See
`artifacts/rust/prototype/77ecfed/combined-selection/verified.json`.
This comparison covers source selection before native compilation.

For the recursive Linux upload-new watcher at `201f47dc`, two offline
resolvers on Linux x64 produced the same 20 files. One used the retained
registry and the other extracted the original crate archives. Both receipts
have SHA-256 `e080eb67aedad2121245c87ea1a6d90d2eddffbf0ca55ac03747c473d9721f21`.
Compared with `5dfa11b0`, only the three project inventories changed.
Each records the new Git contents of `safe-fs/src/watch.rs` and
`safe-fs/src/watch_linux.rs`. Both Windows verifiers accepted the matching
inventories and rejected the previous and current inventories against each
other's index. See `artifacts/rust/prototype/201f47d/combined-selection/verified.json`.

The album selection change in `42b85db5` added a method to
`tools/rust-qa/yaml/src/model.rs`. Both Windows renderers include that
file in their retained source archive. At `5dfa11b0`, two offline runs on
Linux x64 used the updated renderer pins. One run used the retained registry
and the other unpacked the original crates. All 20 files and the receipts
matched byte for byte. The receipt SHA-256 is
`5f7acb8150742264e5d48134f71fdfb82a981c01cb0fd4642863d8e77636dbd3`.

Compared with `24cdd746`, each of the three project inventories changed
only the SHA-256 of the committed `model.rs`. The two Windows renderer archives also
changed, along with the ARM64 record of its archive digest. Inside each
renderer archive, the retained ZIP reproduced all 27 members with only
`yaml/src/model.rs` changed. The x64 archive also carries the updated
source directly, and the ARM64 archive carries its updated hash. Both
Windows verifiers accepted the matching selections and rejected each
changed file presented on its own with the opposite index. The former
and current renderer pins also rejected the opposite retained archive.
The complete comparison and original receipt are in
`artifacts/rust/prototype/42b85db/combined-selection/`.

At `24cdd746`, a Linux x64 resolver using the retained registry and a second
resolver using freshly extracted crate archives produced identical bytes for
all 20 selection files. Both receipts have SHA-256
`1a0e275bb80e427fcc6b6ccd2abb47a3466f7384272ece2e9fb92adb65605601`.
Compared with `27b98e9c`, only the three first-party inventories changed.
Seven safe-fs source digests reflect Windows default-profile reservation
and filesystem notifications for edits to existing upload-new files.
The Windows x64 inventory now contains 83 files and ARM64 contains 84.
For each Windows target the verifier accepted the matching selection.
Applying the old index to the new inventory or the new index to the old
inventory reproduced the project-source mismatch.
See `artifacts/rust/prototype/24cdd74/combined-selection/verified.json`.

At `27b98e9c`, replaying the retained registry and independently unpacking
the original crates produced the same 20 files and receipt SHA-256
`13e876d00ecaa8bf39a3f66d0ec43d517f231aa04bd2e8b46783da759b9b2422`.
Since `1869f8e1`, the three project inventories changed only
`safe-fs/src/windows.rs` and `safe-fs/src/windows_private_directory.rs`.
Both hashes match the directory-handle changes in `d5d06cb0`. The four
target graphs, locks, renderer source archives and notices match the earlier
selection byte for byte. The baseline inventory digest separately reflects
the reviewed hyper-util change in `f3984084`. Both Windows verifiers reject
the old project inventory against the new selection and vice versa. The
comparison is in `artifacts/rust/prototype/27b98e9/combined-selection/verified.json`.

For the Windows service migration at `1869f8e1`, two offline selections on
Linux x64 reproduced the full set of 20 files and receipt SHA-256
`157cf6bc1209f7dabba40e9595a41195fd48724c44992cb6450842cd9e0aabcc`.
One run read the retained registry, the other unpacked the original archives.
Compared with `1e88621d`, the three first-party inventories changed only
`safe-fs/src/{lib,windows,windows_private_directory}.rs`. Both Windows locks,
renderer archives, notices and target graphs matched their prior bytes.
The initial migration at `02211ab1` has its own double replay, receipt
`0dd71d188b1bef0b4eb894c55cecdbfcd15e80d9d6630582295a50c1ae435467`.
The comparisons are under `artifacts/rust/prototype/{02211ab,1869f8e}/combined-selection/verified.json`.

At `a46f9ad` the download worker gained a free-space query on a held
directory. Among the 82 Windows x64 compiler inputs, only
`rust/crates/safe-fs/src/lib.rs` changed since `289cac0`. One offline
resolution used the retained registry and another unpacked the original
archives. The two produced identical bytes for all 20 selection files
and receipt SHA-256
`ae633f9c438d874a0fb445de4454c34c73b9de5dceed4478cf4db51ee952bece`.
The comparison is in `artifacts/rust/prototype/a46f9ad/combined-selection/verified.json`.

At `289cac0` the download-date conversion changed two of the 82 Windows
x64 first-party inputs, `ifw-legacy/src/timestamp.rs` and
`ifw-legacy/src/timestamp/repair.rs`. Both offline selections produced the
same 20 files, including all target graphs, notices and renderer archives.
Their receipt SHA-256 is
`56ddc6564fb286896f7a5ebbc0ffe01d6aa0ad36b15abd59479b7728081b82c2`.
See `artifacts/rust/prototype/289cac0/combined-selection/{verified,source-index-controls}.json`.

At `7ae4fb7`, changes to the safe-fs library and its Linux and Windows
adapters affected three hashes. Selections built from the retained inputs
and from fresh source archives agreed on all 20 files, including all 82
Windows x64 source entries. Their receipt SHA-256 is
`a71bbf279c11668bfa2a0d59a41f01c5866577989071157e444fbc81f8188ffe`.
The tray compiler also consumes the [inventory worker inputs](../../../performance/worker-inputs.json).
Two offline builds produced the same Linux inventory worker, SHA-256
`03d7a98fadf2acbe70ab7dab97590b9e67fc479f54c46f5c2e5f3e6cfc1cbc4a`.
See `artifacts/rust/prototype/7ae4fb7/combined-selection/{verified,worker-rebuild}.json`.

At `b74fa23` two independent offline selections reproduced all 20 files
after the shared YAML model exposed its invariant lowercase mapping. The
receipt SHA-256 is `bd26569eb9f3ff1272728081e95c1065f05c90a8c1cc4fba9ecf847c94add448`.
The original and rebuilt retained archives differed only in `yaml/src/model.rs`.
The four package and feature graphs, licenses and notices matched the
previous selection. See `artifacts/rust/unicode-filter-selection-02/source-replay.json`.

The final link-count check at `1260a87` changed only `unlink_windows.rs`
in the three source inventories. Both independent 20-file selections
have receipt SHA-256 `9e7747f47a8f16fd527e70983d8677be2e60a723edfd281635549a834b2b3631`.
Both clean Linux inventory worker builds reproduced the executable from
`ae21e02`. The two selections and builds are compared in
`artifacts/rust/large-album-unlink-selection-03/source-replay.json`.

At `332e097` the two Windows safe-fs files also distinguish a detached
NTFS name from a reversible disposition. The independently reconstructed
20-file selections have receipt SHA-256
`94fdcf33bbe90395ff0ed73d47d0f934fd4e9c1946b40348a019bdaa6c8e8025`.
Both Linux inventory worker builds reproduced the executable from
`ae21e02`. A private X11 session detected a new file in 4.786 seconds
with the window hidden. See `artifacts/rust/large-album-unlink-selection-02/source-replay.json`.

For last-link observations at `ae21e02`, two offline Fedora x64
resolutions reproduced all 20 files for the four targets. The receipt
has SHA-256 `c9070c0fa3041e75f7018169973720d89dd1c2ec8d10f0c0822fd37224dac1c4`.
Compared with `5418da6`, the three first-party inventories changed two
safe-fs source digests and added three files for unlink observation.
Two clean builds produced the same inventory worker, SHA-256
`a181979da68ae22eeabde1d8ecb9e8fa853821847f1bc755c99c16a846a10781`.
In a private X11 session the hidden worker found a new synthetic file
in 3.974 seconds and the editor reopened its original window. The
comparison is in `artifacts/rust/large-album-unlink-selection-01/source-replay.json`.

For installed-profile publication at `5418da6`, two offline Fedora x64
resolutions reproduced all 20 files of the four-target selection. Both receipts
have SHA-256 `83718e4e1da22b25ccad3a1ed24594d3156166450c05d41452abac1baa03c749`.
Compared with `8c3429f`, the three first-party inventories changed only the
digest of `rust/crates/safe-fs/src/linux.rs`. Two clean builds of the Fedora
inventory worker produced SHA-256 `afddda7fb066312ce1361297a280e344346e659d32ba11553bbc8e5e96b2ad02`.
In a private X11 session the worker found one new file while the editor was
hidden, and the editor reopened its original window. The selection comparison
is in `artifacts/rust/import-publication-source-selection-01/source-replay.json`.

The Windows profile-location guard at `8c3429f` adds Shell known-folder
lookup and a normalized directory-handle path to safe-fs. Two independent
offline selections reproduced all 20 files and receipt
`370c961dc11c6149df2102cc132bb4991108488a3dd83dece2d708d9bccb6460`.
Compared with `9c115b9`, each project inventory changed just the two
safe-fs source hashes for `lib.rs` and `windows.rs`. Both Linux x64
performance worker builds matched the previous binary. The original
selections are recorded in `artifacts/rust/shipping-guard-source-selection-01/source-replay.json`.

At `245af6b`, two offline Fedora x64 resolutions produced the same 20
selection files and receipt `264db7fad826bb74639e6f314580285b42241aafe98cd79c4a8c4cbc8d19cc0e`.
Relative to `77977c7`, each of the three project inventories contains new
hashes for `safe-fs/src/{lib,linux,windows}.rs`. These files supply native
file change times for the prototype upload queue. Both native performance
worker builds had SHA-256 `f4ce39a88729f2fe75939ada004d85f41a2d6777d45a58ada521dec6a047cbb0`.
The comparison is in `artifacts/rust/upload-new-stop-source-selection-01/source-replay.json`.

Two Fedora x64 offline resolutions at `d09bab4` qualified the desktop and worker
sources from `3770011`. One used the retained registry directory and the other
reconstructed the registry from reviewed archives. All 20 selected files matched.
The receipt SHA-256 was `df3bc538b80630e7ba25047914dc8ada3061a3a4dbdff0090706a60ddb027c8e`.
Both resolutions reproduced both Windows indexes. Compared with `c135d0d`, each
project inventory changed six Git source hashes: the four `safe-fs/src/{lib,linux,staging,windows}.rs`
files, `ifw-immich/src/realtime.rs` and `tools/rust-qa/yaml/src/model.rs`.
All four ordinary package and feature graphs, Cargo manifests, lockfiles and
third-party notices matched the previous selection.

The two renderer archives include the revised first-party YAML model. A recursive
member comparison traced every changed byte payload to that file or its digest.
The combined baseline also reproduced all 473 registry source trees. Against the
baseline at `fdd1daa`, the separately resolved realtime program now uses
`ifw-legacy` on all four targets and `sha2 0.11.1` on Windows. Both packages
were already in the combined selection.

The local originals and comparisons are under
`artifacts/rust/combined-profile/desktop-3770011-requalification/`. Its
`inventory-worker/` directory retains the earlier `53a02c1` source list and the
Fedora x64 worker rebuilt from `3770011`. Native Windows compiler output,
runtime observations and resource measurements require their own runs.

The private NTFS replacement and held-file creation at `c135d0d` produced
the same 20 files in two independent offline four-target resolutions.
Their receipt SHA-256 is `55a4eb18486c956ac0bd42cb174f6d2eeb7f0ac99b7e03c29eb6c58a0bb10706`.
Since `f0f463e`, only the three project inventories changed. Each records
the updated `safe-fs/src/lib.rs` and `safe-fs/src/windows.rs`.

For a legitimate change to projected first-party inputs, run the existing four-target
[ordinary resolver](../run.py) on native Linux x64. Keep its complete result and record the SHA-256
of its original `receipt.json`. Generate the proposed index with

```sh
python3 -B tools/rust-qa/combined-profile/ordinary/windows/source_index.py --original "$selection_directory" --receipt-sha256 "$original_receipt_sha256"
```

The generator verifies the supplied receipt digest and every x64 file before printing the index.
For the ARM64 index, repeat the command with `--target aarch64-pc-windows-msvc`
using the same selection and receipt.
Review source, graph and notice differences against the previous selection before committing an
updated index. The native compiler always reads the checked-in index. For the
selection at `41f4c91` both Windows indexes derive from receipt SHA-256
`bfc1f9d134f99c06d84b0d7995008246902e1460c2feaa949091f3fb062c44c7`.
The two Windows inventories and the Linux inventory each changed three
first-party entries under `rust/crates/safe-fs/src/`. All four graphs, their
locks, source archives and original notices matched the preceding selection.

For the profile lock at `18ef06a`, two offline four-target resolutions
produced receipt SHA-256
`763e3046c5da021b99fb55cc3d91a8d1e0246a44faef25de2f0a06c98364fada`.
Compared with the selection from `faf3255`, the Windows and Linux project
inventories changed the hashes of `safe-fs/src/lib.rs`, `linux.rs` and
`windows.rs`. The other six selection members on each Windows target were
byte-identical. The [inventory worker source list](../../../performance/worker-inputs.json)
contains the same three hashes.

For the settings reservation at `36c3a0a`, the ordinary resolver ran on
Fedora x64 with two separately retained registry directories. Both runs
produced the receipt `5c9a0e03842fa116fa6e0870d07ba15384031dc6e68fe1c217069217bceab977`.
Both Windows project inventories changed only the three reviewed
`safe-fs/src/{lib,linux,windows}.rs` hashes. Replacing those hashes with
the original Git file digests from `a0b06d0` reproduced both previous
inventory digests. The other six selection members on each target matched.

For the private settings hard-link reader at `f6d3f0d`, two Fedora x64
resolutions using independent offline registry directories produced receipt
SHA-256 `7dccb54376fc1e40c11504bd2f1ad9e950a82b4d3407ca3a847b1e766ac3ec1c`.
All 20 recorded files matched between runs. Compared with `36c3a0a`, only
the Linux and two Windows project source inventories changed. Each contains
the new Git hashes of `safe-fs/src/lib.rs`, `linux.rs` and `windows.rs`.
Both Windows source archives, their original notices and all four target
graphs and locks matched the previous selection.

For the private settings discard at `740a617`, both offline Fedora
resolutions produced receipt SHA-256
`f366f47d547df2f9b417d6403b0c1c64513ce5a42cc31e9fc4781349b81b70a2`.
Compared with `f6d3f0d`, the Linux and two Windows project inventories
changed the four Git source hashes for `safe-fs/src/{lib,linux,staging,windows}.rs`.
The other 17 selection files matched, including all four target graphs.

At `fc86f79` the Windows compilers rejected the previous project-source
inventory. Two Fedora resolutions rebuilt all four target selections from
separate offline registry directories. Both complete receipts have SHA-256
`e59cdba031e4f1e10f6ba53667a88b05a6d16d3b5098cb155fb45504431c9cb8`.
Only the three project inventories changed. Each contains the new Git
digests for `safe-fs/src/lib.rs` and `safe-fs/src/linux.rs`. The other
17 files, including all four target graphs and both Windows renderer
source archives, matched the preceding selection byte for byte.

For Windows private settings proposal creation at `1a9bce5`, two Fedora x64
runs using separate offline registries reproduced all 20 selection files.
Both receipts have SHA-256
`0b99b81352da87ee8a577d2e443363c3b55765fc7fca1802539d6c9cf419afde`.
Compared with `fc86f79`, the Linux and both Windows project inventories
each changed the digest of `rust/crates/safe-fs/src/windows.rs`. All four
dependency graphs, the locks, renderer archives and notices matched the
previous selection. The Fedora inventory worker's source receipt includes
the same updated file. Its executable matched the original Fedora worker
used for the installed Flatpak check at `fc86f79` byte for byte.

For the original settings witness on Windows at `f0f463e`, two independent
offline Cargo directories reproduced all 20 files of the four-target selection.
Both receipts have SHA-256
`0faa35be399f537087f27a7970b403f394e37a6c00792fb2d9cd24b69e56aa4b`.
Compared with `1a9bce5`, each of the three project inventories changed only
the Git digest of `rust/crates/safe-fs/src/windows.rs`. The four Cargo
graphs, locks, renderer archives and notices retained their previous bytes.
The measured Fedora x64 worker built in an empty target directory also
matched the previous worker executable. At `6f62fab` both native Ubuntu
compiler archives also matched their respective earlier worker and GUI
executables byte for byte. The installed observer accepts the new source
manifest with the measured executable for each architecture.
[Original Ubuntu archives](https://github.com/VoltKraft/immich-folder-watch/actions/runs/46329148149).

## Local Windows x64 result at `7660ed35`

The local trial verified all three Actions ZIP digests and their compiler inputs. A freshly
installed 3 GiB Windows Server 2025 guest ran both combined executables under a standard account.
Their storage results and five legacy upload cases matched. The ordinary editor and wgpu control
each restored the edited window and changed 177 pixels on the next edit. The guest also verified
the long and 8.3 NTFS paths of the saved log directory and shut down normally.
[Combined compiler archives](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47824085090) ·
[Tray compiler archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/47824085272).

The local evidence is under `artifacts/rust/prototype/1e88621/combined-native-windows/7660ed35/`.
`github-verified-inputs.json` identifies the original archives. `guest-fresh/verified.json` records
the desktop results. Under `sbom/x64/`, `baseline-verified.json` covers the separate baseline
executable and `ordinary-verified.json` covers both executables from the dual build. Two runs
produced identical SPDX documents and original notices for each build. The three executables each
contained the five reviewed Noto font files.

## Native Windows ARM64 editor and combined storage trial

The ARM64 selection from the same original Fedora receipt has 251 normal/build package
identities and 615 edges. Its editor uses the retained eframe and winit sources, the
ARM64 DX12 presentation policy and the reviewed text stack. The regenerated graph,
lock, notices, project sources and original `arm64-source.zip` must match that target's
[seven source pins](arm64-source-index.json). The ARM64 source-index generator uses
`--target aarch64-pc-windows-msvc`.

In the native ARM64 Visual Studio environment on the disposable rewrite runner, provide the
pinned toolchain and a completed baseline source/graph resolution. Then run

```powershell
python -B tools/rust-qa/combined-profile/ordinary/windows/native_arm64.py --baseline artifacts/rust/combined-profile/runs/aarch64-pc-windows-msvc --fetch --output artifacts/rust/combined-profile/runs/ordinary-arm64-inputs --observations artifacts/rust/combined-profile/runs/ordinary-arm64-observed
```

The compiler records two distinct ARM64 release targets and their import reports. Both
runtime fixtures use these exact PEs. The original Windows storage fixture opens a held
synthetic file, verifies the bundled SQLite source and options, performs a SQL round trip
and checks five upload-body identities after rewinding. The transport portion decodes a
WebSocket ping frame from memory and constructs an HTTPS request. Network exchanges have
their own [native transport fixture](../../../realtime/README.md).

The editor trial uses the ordinary unlocked input desktop. Its WinEvent observer follows
one owned HWND through native Close, a hidden interval and a synthetic Open. It records
reopening of the same HWND and DX12 device, the native presentation modes on a CPU adapter,
the applied frame latency when Mailbox is offered, and matching frame-pass counts at Quit.
The fixture runs with a private profile and closes its own process tree. The original
foreground log, desktop contexts, window events and image digests accompany `native.json`.
The separate compiler and observation directories must both be retained.

## Original fonts in native Windows images

Use the extracted original compiler archive and its authenticated `compiler.json` digest. The same
combined-profile `inventory.json` supplies the five source and license pins for both architectures.
The detached reader runs on Linux or Windows.

```sh
python3 -IB tools/rust-qa/combined-profile/ordinary/windows/pe_fonts.py "$compiler_directory" \
  --compiler-sha256 "$compiler_digest" --inventory "$baseline/inventory.json"
```

The reader follows the two actual executable targets in the Cargo stream and checks each PE
against its compiler digest and native architecture. It locates the complete bytes of each
reviewed font exactly once in each original file. Each match must lie wholly in the file-backed
part of a readable section with write and discard flags clear. The report includes the section,
file offset and relative virtual address. [Microsoft PE section layout](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#section-table-section-headers)

As controls, the separately built ordinary x64 editor at `8357fe7` and ARM64 editor at
`19bcd33` each contained the five original Noto font files in `.rdata`. The full CJK font
began at file offset 12,137,063 on x64 and 10,084,167 on ARM64. Both original editor images
matched the digests from their respective native performance runs.
[Windows x64 editor](../../../windows-local/performance.md#retained-ordinary-x64-editor-at-8357fe7) ·
[Windows ARM64 editor](../../../gui/windows-arm64/performance.md#native-presentation-and-window-clocks-at-19bcd33).
