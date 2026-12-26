# Windows build tools for the first Rust candidate

The [December 26 decision](../project.md#windows-tooling-for-the-first-rust-release)
brings the migration into RW-01 through RW-07. The licensing review
supports a Linux build using LLVM-MinGW and a separate Rust packaging
tool. No per-seat fee, revenue threshold or commercial-use restriction
was found in the selected open-source terms. This is a tooling choice.
The [first implementation](../../tools/rust-msi/README.md) has passed
diagnostic checks. Native package validation and distribution review remain open.

## Why change now

The [Build Tools 2026 terms](https://visualstudio.microsoft.com/license-terms/vs2026-ga-diagnostic-buildtools/)
still match the [reviewed document](microsoft-operator-e2845a6c.md).
Sections 1 and 2 distinguish full application builds from compilation
of specific third-party open-source C++ dependencies. The latter
exception does not establish a basis for the entire current process.
Keep prior use and [WiX binary terms](https://github.com/wixtoolset/wix/blob/v6.0.2/OSMFEULA.txt)
separate. Changing future inputs cannot resolve past obligations.

## What the portable build already does

The [da922da4 x64 ZIP](local-da922da4.md) contains the starter,
editor and worker and no separate DLL. Static inspection confirmed all
three executable hashes. The editor and worker use the Windows GNU LLVM
target and import Windows CRT contracts. The starter uses generated
imports. The [system UCRT](https://learn.microsoft.com/en-us/cpp/windows/universal-crt-deployment)
remains a Windows prerequisite. Keep Microsoft runtime and SDK files
out of the payload.

The nested notice ZIP contained 1,649 entries. The five MinGW files,
two LLVM licenses and x64 division notice matched the product sources
byte for byte. The Rust runtime credit also matched the source file. The Microsoft
import notice was present. This sample covers only that x64 portable build.
The [LLVM-MinGW ISC grant](https://github.com/mstorsjo/llvm-mingw/blob/20261215/LICENSE.txt)
covers its own scripts and wrappers. Apply the [LLVM exceptions](https://llvm.org/LICENSE.txt)
and [MinGW component terms](mingw-rights.md) to their actual inputs.
Repeat the link and installed notice review on each new architecture.

## Packaging dependency review

The separate metadata trial used Cargo 1.100.0 on Linux x64 and
the default features of both libraries. It added no project dependency
and built no executable. Both original archives carry the same
[MIT license](https://opensource.org/license/mit) from Matthew D. Steele.

| Crate | Original archive SHA-256 |
| --- | --- |
| [msi 0.11.1](https://docs.rs/crate/msi/0.11.1) | `d152e3015f63c656d51617047e0516ffa055874fc11e7bdbda83b7a96cb84354` |
| [cab 0.6.0](https://docs.rs/crate/cab/0.6.0) | `171228650e6721d5acc0868a462cd864f49ac5f64e4a42cde270406e64e404d2` |

The isolated lockfile had SHA-256
`257636729474b627c15adb671f92b62c965b2cf137dc4824d247a8f2b667f4dd`.
All 43 external archive hashes matched the lockfile. The separate
inventory reproduced 87 recorded license and credit file hashes. The Linux normal and build
dependency tree selected 25 of those packages, including both direct
dependencies. All offer an MIT option. Preserve the additional
BSD-3-Clause terms for WHATWG data in [encoding_rs 0.8.44](https://docs.rs/crate/encoding_rs/0.8.44).
If distributing the full source set, include the [Unicode terms](https://www.unicode.org/license.txt)
for the inactive unicode-ident package and review bundled samples
separately. Recheck the real lockfile, features and corresponding
notices when integrating the tool.

MIT permits commercial use. Retain the copyright and permission
notices with copies or substantial portions of the libraries.
Generating an archive alone does not put its contents under MIT.
Provide the matching generator and scripts needed to build and install
the program with the [AGPL source](https://spdx.org/licenses/AGPL-3.0-only.html).

## Integrated generator

The [writer lockfile](../../tools/rust-msi/Cargo.lock) has SHA-256
`c99b2d110921ba0d25fb20e1a442d90e8a5b0a1d12c7db7c6f0ea7c8a1c50d30`.
All 43 external names, versions and archive digests matched the metadata
trial. The Linux normal and build graph has 25 external packages.
The writer also declares time and uuid directly for fixed timestamps
and package identity. Keep the original license files with the sources.

## Implementation and verification checklist

1. Review the [Windows workflow](../../.github/workflows/rust-candidate-windows.yaml)
   and active CI triggers before the next push. Move Job Notebook and
   the required Windows test binaries to verified Linux cross-builds.
   Update receipt readers such as [the guest installer](../../tools/rust-qa/windows-local/desktop-connection/install.py)
   to check the selected target, sources, revision and executables.
   Retain the historical readers and public upload restrictions.
2. Write a Linux-only generator using [MSI tables and streams](https://docs.rs/msi/0.11.1/msi/struct.Package.html)
   and [CAB writing](https://docs.rs/cab/latest/cab/). Start with MSZIP
   or uncompressed data. LZX support is read-only. Derive the
   [database](https://learn.microsoft.com/en-us/windows/win32/msi/database-tables)
   from the product requirements. Preserve component identity, upgrade
   and downgrade rules, the [Rust process guard and event resource](msi-operator-obligations.md#regular-packaging).
   Avoid copying old WiX output, SDK validation media or binary helpers.
3. Build x64 and experimental ARM64 twice, read both databases and
   cabinets independently and compare their contents with the input
   manifests. Check installation, upgrade, repair, rollback,
   uninstall and profile preservation in the offline Windows x64 VM.
   Recheck offline reconstruction, notices, provenance and all four
   required packages at one revision. Keep the two open Linux Digest
   findings and the historical rights review visible.
