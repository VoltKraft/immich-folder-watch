# Historical WiX 6.0.2 Util action sources

The first 13 Windows runs need a [separate access and rights review](wix-operator-e2845a6c.md#timing-of-the-first-13-windows-runs).
The [private selector](../../tools/rust-qa/prototype/msi/util_sources.py)
reproduced 245 original text files and one JSON index from the pinned
[WiX revision](https://github.com/wixtoolset/wix/tree/b3f340393117094a75ea8ced77f2357e4aa095e7).
The current e2845a6c installer uses its own Rust guard. Leave that
installer, the historical companions and their SPDX conclusions intact.

## Repeat the source selection

Use Bash, Python 3.11+, GNU coreutils and a private filesystem with
hard links. Set `source_tar` to the operator's retained WiX source TAR.
Work offline from the current observer checkout. The command creates
a new ZIP and refuses to replace an existing one. Treat the archived
build commands as evidence. Do not execute them or restore packages.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
d=$(mktemp -d)
echo "9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30  $source_tar" | sha256sum --strict -c -
python3 -IB -m unittest discover -s "$m" -p test_util_sources.py
python3 -IB "$m/util_sources.py" "$source_tar" --private-output "$d/util.zip" > "$d/record.json"
echo "704a449165ff8dafa8c7347f894d6f6ff86ce261154d9ad7f3ce31a5ec7b4540  $d/util.zip" | sha256sum --strict -c -
python3 -IB "$m/util_sources.py" "$source_tar" --verify "$d/util.zip" | cmp "$d/record.json" -
```

Python 3.12 and 3.13 on Linux passed eight synthetic tests and
independently produced the same 2,772,303-byte ZIP and JSON record.
Expect `distributionApproved=false` and `pdbComparison=null`.
The original files retain their paths, notices and line endings.
The index records each SHA-256 and a second digest for the Windows
CRLF form of all 189 C++ and header files.

| Native project | C++ files | Headers | Additional headers outside its project list |
| --- | ---: | ---: | --- |
| Util action | 30 | 11 | `utilca.h` |
| DUtil | 69 | 64 | `iis7util.h`, `rmutil.h`, `sczutil.h`, `uncutil.h` |
| WcaUtil | 8 | 6 | None |

All five additional headers occur in quoted includes. The shared
`src/ext/caDecor.h` brings the total to 82 headers. DUtil includes
the conditional `sceutil.cpp` source for builds with SQL CE headers.
The project lists cover more files than an individual link needs.
The selection includes native projects, package definitions,
version templates, build properties and scripts, the Util action
template, x64 and ARM64 wrappers and the US English strings. It
preserves the full `LICENSE.TXT` and `OSMFEULA.txt` separately.
It excludes prebuilt images, libraries, keys, symbols, validation
cubes and NuGet packages. It cannot build the entire extension
independently. Other managed projects, the bootstrapper, test assets,
some localizations, toolchains and generated build values are outside
its scope.

## Match the historical copies

The templates name `Binary.Wix4UtilCA_X64` and `Binary.Wix4UtilCA_A64`.
The three relevant entry points match the native export list and
the corresponding definitions in `CheckReboot.cpp` and `CloseApps.cpp`.
For every historical MSI, check the exact stream and action digest
against the [original linked-input comparison](../../tools/rust-qa/prototype/msi/linked-inputs.md#observed-in-the-upstream-artifacts).
That comparison matched 130 WiX source paths per architecture to
the original TAR. Its summary does not identify every selected path.

**Not run here** was a new comparison with the actual PDBs. Only if the
operator has independently confirmed authorized use of an already
retained WiX 6.0.2 release ZIP, set `retained_release` to its path and
repeat the following offline. No vendor archive is needed above.

```bash
python3 -IB "$m/util_sources.py" "$source_tar" --verify "$d/util.zip" \
  --retained-release "$retained_release" > "$d/symbols.json"
```

Expect 130 matching CRLF source digests under each of
`pdbComparison.x64.matched` and `pdbComparison.ARM64.matched`.
The observer checks the original release ZIP digest, reads the two
PDBs in memory and maps DUtil and WcaUtil package headers to their
source paths. Retain the report privately. A missing path or checksum
difference requires review. This step does not repeat the DLL, library
or relocation checks, identify every generated input, or reproduce
the historical binaries.

For any covered distribution, [MS-RL §3](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/LICENSE.TXT#L21-L28)
requires provision to recipients of the source for each file containing
WiX code and the complete license. Keep that source under MS-RL,
retain copyright, patent, trademark and attribution notices, and
verify compatible compiled terms. Check the trademark and patent
limits. Confirm actual versions, changes, recipients and source access
before relying on any selection. Keep the historical DLL conclusion
at `NOASSERTION`. Microsoft static contributions, the operator's
[earlier vendor use](wix-operator-history.md) and actual source
delivery still need separate evidence. No transfer was made.
