# Microsoft import libraries in the Windows source kit

**All eight windows-rs 0.52.6 import libraries in the registry inputs
and desktop vendor tree match their upstream copies.** A separate
Linux x64 build reproduced the three GNU LLVM libraries byte for byte
without the published libraries. This includes both architectures
selected by the [Windows applications](windows-gnullvm.md). The i686
variant is present in the source kit only.

## Terms and scope

The eight crates identify the same [Microsoft revision](https://github.com/microsoft/windows-rs/tree/db06b51c2ebb743efb544d40e3064efa49f28d38/crates/targets).
Each registry archive carries the expected target path and both
Microsoft license texts. Their copies in the compiled desktop source
tree also matched. Use the [MIT option](https://github.com/microsoft/windows-rs/blob/db06b51c2ebb743efb544d40e3064efa49f28d38/license-mit)
for these imports. Preserve the copyright and permission notice,
disclaimer, attribution and original alternative terms. The [WinMD
inputs](rw02-windows-imports.md#microsoft-sources-and-notices) are
explicitly offered under MIT or Apache-2.0. Keep their original README.

This determination covers Microsoft's windows-rs import descriptions
and their identified inputs. It does not cover the Windows system
libraries providing the functions, a Visual C++ runtime, the SDK,
the historical [WiX Util action](wix-util-host-e2845a6c.md) or transfer
of compiler tools. Review the [libloading fixtures](libloading-e2845a6c.md)
and [WebAssembly files](wit-bindgen-e2845a6c.md) separately even if the
application does not depend on them.

## Repeat the source selection

For a new Windows product [select from the early project and authenticated
crates](regular-fixtures.md#microsoft-import-sources-and-permissions).
The following command requires the historical filtered kit.

Use a private Linux x64 host with Python 3.13, Bash, GNU coreutils and
curl. In the reviewed observer checkout set `kit` to the absolute path
of the [filtered Windows TAR](windows-filtered-e2845a6c.md#stage-the-private-input).
Retrieve the public input separately. Keep the full upstream archive
private. Only the reviewed selection enters the second environment.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
rev=db06b51c2ebb743efb544d40e3064efa49f28d38
proof=tools/rust-qa/prototype/offline/windows/recipient_imports.py
curl -fsSL --proto '=https' --max-filesize 83886080 \
    "https://codeload.github.com/microsoft/windows-rs/tar.gz/$rev" -o "$area/windows-rs.tar.gz"
python3.13 -IB "$proof" select "$kit" "$area/windows-rs.tar.gz" "$area/sources.tar"
echo "eb6b8f174f2ae0c49b54e54bd991c6a6997f7dbc9d94b3de0a956b354026fbda  $area/sources.tar" | sha256sum --strict -c -
```

The [verifier](../../tools/rust-qa/prototype/offline/windows/recipient_imports.py)
checks the full archive SHA-256 against
`892494b5b1e5f1f63b9cd229074c048f184b33c07d5dda87f015308261e44329`
and the 396-file [prior selection](../../tools/rust-qa/windows-imports/inputs.py).
It adds the original GNU generator, its manifest and README. The
included `source-sha256.txt` covers the earlier 396 files. The new
TAR digest covers all 399 original files plus that manifest.

## Repeat without the original libraries

Use another disconnected Linux x64 environment with a host C linker,
tar, xz, Python 3.13, the [pinned Rust installation](../../rust/toolchain-inputs.json)
at `artifacts/rust/toolchain` and an absolute path `llvm` to the
[LLVM-MinGW archive](../../tools/rust-qa/prototype/gnullvm-inputs.json).
Allow 2 GiB of temporary space. Provide only the source TAR, the
two observer files `recipient_imports.py` and `coff_inputs.py` under
`tools/rust-qa/prototype/offline/windows`, the project directory
`tools/rust-qa/windows-imports` and `tools/rust-qa/realtime/hyper_util_source.py`
in their original locations. The last module is an import dependency
of the existing checker. Omitting it stopped the first isolated trial.

```bash
set -euo pipefail
umask 077
proof=tools/rust-qa/prototype/offline/windows/recipient_imports.py
python3.13 -IB "$proof" rebuild "$llvm" "$area/sources.tar"
```

**Verified offline.** The metadata reader matched 20,551 signatures in
371 libraries against all C baselines. Only the metadata part of the
shared Rust helper is compiled, leaving the workspace scanner out.
The [original generator](https://github.com/microsoft/windows-rs/blob/db06b51c2ebb743efb544d40e3064efa49f28d38/crates/tools/gnu/src/main.rs)
runs with its manifest version `0.52.0`. LLVM 23 initially produced
different digests. Each archive had two symbol index members. The
originals had one. All 21,664 ordered non-index member names and bodies
per target agreed. Repacking each generated archive with
`llvm-ar --format=gnu -M` preserved those entries and restored all
three expected file digests.

| Target | SHA-256 of both the published and regenerated library |
| --- | --- |
| x86_64_gnullvm | `7d7617eae9e20e8026c39861f3c59906772bc8370996b9de45d12f53e4c78465` |
| aarch64_gnullvm | `cd18bd02383f76d06385b08252519dc0244b56db48f40ac3f5a30dbc376156bc` |
| i686_gnullvm | `3c4f19addd23d359f1ec7664e902ce3cc587e526cd24c6e6f9ed183678295e1f` |

The two plain GNU and three MSVC variants were compared to upstream
only in this trial. No Windows program ran. Independent recipient
acquisition and availability of the sources remain unverified.
