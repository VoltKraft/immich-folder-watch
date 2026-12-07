# Portable Windows x64 sources

This kit corresponds to the three executable files in the portable ZIP from
`cb1668f976fc7ac9593d7769a20c7487e1959be0`. The ZIP SHA-256 is
`6cfcd9ba8dd71e60d6c673a736c1206ec13f7f04c54de3fd433e3945f5cacf60`.
It carries the original Git commit, four Cargo locks, 472 original registry
archives, the reviewed GUI inputs including fonts, the private hyper-util
source and patch inputs, both filtered Cargo vendor trees, the exact portable
notices/SPDX, and the original native compiler receipts. The latter distinguish
the 162 editor units and 159 worker units, including host-side build tools.
`kit.json` lists hashes of the kit files. The archive's SHA-256 identifies
that manifest and the complete distribution. The original executable images
are available separately in the tested ZIP.

## Create the kit in the project checkout

Use the verified compiler archives and locally prepared vendor caches. The
creator reads the original Git objects and the project input caches. The
output file must be new.

```sh
base=artifacts/rust/prototype/cb1668f
python3 -B tools/rust-qa/prototype/offline/windows/kit.py \
  --package "$base/windows-x64/immich-folder-watch-windows-x64.zip" \
  --desktop "$base/windows-compiler/desktop.zip" \
  --worker "$base/windows-compiler/worker.zip" \
  --output "$base/offline/windows-x64-sources.tar"
```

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

## Native compilation and comparison

Start a Windows x64 Visual Studio developer shell with the native compiler,
headers, libraries and linker on PATH. Use Rust's native x64 MSVC distribution
as pinned in the restored `rust/toolchain-inputs.json`. Its complete archive
SHA-256 is `8c9dabd0a03ebb9d9b8f64fc5298b22ce3c5de7c80e38a075fcc6d81a0e1e7ec`.
The SDK is `10.0.26100.0`. The starter's `reference/starter.json` supplies the
exact `link.exe` and three OS import-library hashes, Rust version and host.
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
returns failure and leaves the images for examination. The original PE
headers and debug entries contain link-time timestamps. The editor and worker
also contain CodeView identifiers and absolute compiler source paths. An
offline source check does not establish a byte-identical native PE rebuild.
The portable ZIP and the MSI remain separate deliverables.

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
$env:IFW_BUILD_REVISION = 'cb1668f976fc7ac9593d7769a20c7487e1959be0'
cargo build --frozen --release --target x86_64-pc-windows-msvc --manifest-path rust\desktop\Cargo.toml
```

For changes to the worker select `C:\ifw-work\worker-cargo`, switch to
`C:\ifw-work\project\rust` and use
`cargo build --frozen --release --target x86_64-pc-windows-msvc -p immich-folder-watch --bin immich-folder-watch-worker`.
