# Reproduce the starter and process guard without the Windows SDK

For the [private 0caf8165 packages](../../../../docs/rust/candidate-0caf8165.md)
a Linux x64 build reproduced every byte of both starters and both
process guards. The [observer](rebuild_imports.py) cross-compiles one
Rust source per image and generates the import libraries from interface
names, numeric hints and one ordinal. No Windows program runs. This
comparison leaves the native compiler receipts, MSIs and companions
unchanged.

## Starter for LLVM-MinGW packages

The current [starter](../../../../rust/apps/windows-portable-start/main.rs)
uses a single Rust object and Windows system imports. The editor and
worker use LLVM-MinGW. The starter retains the MSVC Rust target and
`/nodefaultlib`. It checks the sibling worker and editor, passes the
original command line to the editor and handles incomplete ZIPs in
English and German. It no longer loads `VCRUNTIME140.dll`, offers a
download or links `shell32.lib`.

The [Windows builder](../build_windows_launcher.py) requires exactly
eight named imports from `kernel32.dll` and `MessageBoxW` from
`user32.dll`, no delayed imports and these reviewed SHA-256 values.
The source SHA-256 is
`95725b11d7f8aee37c0c582537a566965273a8a6d8cf79bd480079ce96f8894f`.

| Starter | Bytes | Linux link with generated imports |
| --- | ---: | --- |
| x64 | 4,096 | `b821b3c5fddfc843b43b659f96beff0a73742690a58bb4965bd701aa9da02142` |
| Experimental ARM64 | 4,096 | `215211c17a2649acb7a84c678442b37e5b8b36199ded573c4fe55ab0e47418b9` |

On Linux x64 use the pinned toolchain and two Rust standard library
archives described [below](#repeat-the-comparison). Set `ruststd` to
their directory. This check needs no candidate ZIP or SDK.

```bash
set -euo pipefail
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
m=tools/rust-qa/prototype/msi
app=rust/apps/windows-portable-start/Cargo.toml
cargo test --manifest-path "$app" --frozen
python3.13 -IB -m unittest discover -s "$m" -p test_rebuild_imports.py
out=$(mktemp -d)
python3.13 -IB "$m/rebuild_imports.py" --current-starter "$ruststd" > "$out/starter.json"
echo "77170df439d08b5a4e7c2e754954b2bbb9c81c1a31587a14cdba42c34dfd7dff  $out/starter.json" | sha256sum --strict --check -
```

Three Rust path tests and seven observer tests passed. Two Linux runs
produced identical reports. Both targets retained the corresponding
original SDK import hints for those nine names. The zero-hint control
differed only at those hints. Using the production source path and
remapping options with the older generated kernel and user libraries
also produced both digests. Check the actual Windows receipts against
these results. A different hint, compiler or source needs a new review.

**Native startup remains untested here.** Use the [local Windows
desktop](../../windows-local/desktop-connection/README.md#portable-start-on-a-fresh-windows-desktop)
with a fresh standard account and no VC runtime. Check launch from
a path containing spaces, an explicit disposable profile, incomplete
ZIP handling and Quit. Keep the old download dialog trial for old
packages only. ARM64 acceptance requires a package build only.

## Repeat the comparison

For the historical run keep `0caf8165` available in local Git. The
observer reads the two pinned source files from that revision.
Use Linux x64, Bash, Python 3.13 with xz support, curl, jq, GNU coreutils
and the [pinned Rust 1.100.0 installation](../../../../docs/rust/codex-cloud.md#prepare-the-environment)
under `artifacts/rust/toolchain`. Supply `--toolchain` for another
installation directory with identical compiler, driver, LLVM and linker.
Set `area` and `results` as in the
[transfer check](../../../../docs/rust/candidate-0caf8165.md#verify-the-transfer).
Only the two original `windows-payload` ZIPs are read here. Repeat the
[separate cabinet and Binary stream check](../../../../docs/rust/candidate-0caf8165.md#check-the-product-without-installing-it)
to bind these inputs to the two MSIs.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p test_rebuild_imports.py
ruststd=$(mktemp -d "$results/rust-std-XXXXXXXX")
for target in x86_64-pc-windows-msvc aarch64-pc-windows-msvc; do
  url=$(jq -er --arg t "$target" '.targets[$t]["rust-std"].url' rust/toolchain-inputs.json)
  curl -fsSL --proto '=https' "$url" -o "$ruststd/$target.tar.xz"
done
python3.13 -IB "$m/rebuild_imports.py" "$area/archives" "$ruststd" > "$results/imports.json"
echo "a669a8ec018df80286693495e934f51bdbc5892ec120a3e770eba2b8461c1bb9  $results/imports.json" | sha256sum --strict --check -
```

With those two [target archives](../../../../rust/toolchain-inputs.json)
already present, repeat the last two commands offline. The script
checks the SHA-256 pins before reading the inputs. Each temporary
sysroot contains just the `core` and `compiler_builtins` metadata
(`.rmeta`). The compiler can inline code from metadata. The link uses
`/nodefaultlib`, one project object and the import libraries generated
by Linux `rust-lld -flavor link /lib`. No `.rlib`, CRT, SDK library
or native Windows linker is required. The observer deletes its temporary
builds and emits JSON only after all comparisons pass.

## Observed results

Two runs produced the same report. An independent read of
`prototype.cab` and `Binary.IfwProcessGuard` in both authenticated
MSIs matched the original payloads.

| Image | Target | Bytes | SHA-256 |
| --- | --- | ---: | --- |
| [Starter](https://github.com/VoltKraft/immich-folder-watch/blob/0caf81653c615fa148419f7e68d19b46aa8a39ba/rust/apps/windows-portable-start/main.rs) | x64 | 5632 | `ff2b67b58482f29a85600fb48ed37fd0338b0660558fdf256830f92b9a6e3d45` |
| Starter | Experimental ARM64 | 5632 | `cf1b23fe313d2839195193d3dff70207d19ba68f7bb7555a4a3206f957aca1bf` |
| [Guard](process_guard.rs) | x64 | 2560 | `4eae4154cf01481a9766a5321586518693f133ecf2b3701dc359f282aa3200fe` |
| Guard | Experimental ARM64 | 2560 | `319efefa96d7f36e9f620988f704e0e9d21ef14410c565e6a3f4545cb0207b18` |

For each image a second link omitted all named import hints from the
generated module definitions. The only changes were the expected
two-byte [hint fields](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#hintname-table)
becoming zero for the twelve starter names and five guard names.
The guard kept the [MSI ordinal 145](process-guard.md#build-and-verification)
in both links. These controls distinguish the name lookup hints from
ordinal imports. Keep the zero-hint builds out of the installation.

The [repository declaration](../../../../README.md#license) covers
the first-party programs under `AGPL-3.0-only`. Retain the Rust MIT
permission and attribution for any inlined Rust code. The exact
`LICENSE-MIT` from both target distributions (SHA-256
`b71bd43a069ca0641a9ecfe585ca7b3c53b5cc1608f8b68321168698e28b5ea1`)
appears in each of `native-followup.md`, `portable-source-credits.md`
and `ports-supplement.md` under `repository/rust/audit/notices/` in
both original notice ZIPs. Preserve these terms with the guard even
if the installed payload is later separated from it.

This result establishes an independent build route for these four
images. The original [starter](../build_windows_launcher.py) and
[guard](process_guard.py) builds used Microsoft SDK libraries.
Review [the operator's actual grants](../../../../docs/rust/wix-host-rights.md)
for those builds and any distribution. The comparison does not address
the editor, worker, event resource, WiX compiler, native installation
or the license of the whole MSI.
