# Reproduce the starter and process guard without the Windows SDK

For the [private 0caf8165 packages](../../../../docs/rust/candidate-0caf8165.md)
a Linux x64 build reproduced every byte of both starters and both
process guards. The [observer](rebuild_imports.py) cross-compiles one
Rust source per image and generates the import libraries from interface
names, numeric hints and one ordinal. No Windows program runs. This
comparison leaves the native compiler receipts, MSIs and companions
unchanged.

## Repeat the comparison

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
| [Starter](../../../../rust/apps/windows-portable-start/main.rs) | x64 | 5632 | `ff2b67b58482f29a85600fb48ed37fd0338b0660558fdf256830f92b9a6e3d45` |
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
