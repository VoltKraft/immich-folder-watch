# WiX 6.0.2 installer action inputs

The [MSI inventory](inventory.md) checks the embedded installer DLL against
the pinned Util extension. The following independent check covers both DLLs
in that extension. It does not install or run anything from WiX.

Use Python 3.11 or later with the original [Util extension](https://api.nuget.org/v3-flatcontainer/wixtoolset.util.wixext/6.0.2/wixtoolset.util.wixext.6.0.2.nupkg),
[WiX sources](https://codeload.github.com/wixtoolset/wix/tar.gz/b3f340393117094a75ea8ced77f2357e4aa095e7)
and [release artifacts.zip](https://github.com/wixtoolset/wix/releases/download/v6.0.2/artifacts.zip).
The checker pins all three SHA-256 values before inspecting the archives.

```sh
python3 -B tools/rust-qa/prototype/msi/linked_inputs.py \
  "$wix_util_nupkg" "$wix_source_tar_gz" "$wix_release_zip"
```

Add `--x64 "$x64_msi" --arm64 "$arm64_msi"` on Linux with `msiinfo` to
compare the two MSI streams directly. A null `msiSha256` means no MSI
was supplied for that row. Retain the output beside each verified
`companion.zip` and compare the MSI and action hashes with `inventory.json`.

## Observed in the upstream artifacts

| Target | Installer DLL SHA-256 | PDB section contributions |
| --- | --- | ---: |
| x64 | `54febbd1f0a3875df16a4b88621cc0a10729b3c94b9a68639aab27d36fe39381` | 4,573 |
| ARM64 | `c621fa148e401a8c71b77f59108988a37dd1a204f3224b2a4af2e557b2a63576` | 4,376 |

Both DLLs match their copies in the upstream release. In each case,
`utilca.pdb` from `wix-pdbs.1.0.0.zip` matches the DLL's machine, CodeView
identifier and age, and all seven PE section headers. The export addresses
of `WixCloseApplications` and `WixCloseApplicationsDeferred` fall in
`CloseApps.obj`. `WixCheckRebootRequired` falls in `CheckReboot.obj`.
See [the action project](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/ext/Util/ca/utilca.vcxproj)
and [exports](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/ext/Util/ca/utilca.def).

For each platform, 130 distinct WiX paths match the PDB's SHA-256 source
records after CRLF conversion. These include the headers reached through
the DUtil and WcaUtil NuGet packages. Their release libraries contain the
names of all 18 DUtil and seven WcaUtil modules recorded in each PDB.
All three packages identify the same source revision and carry identical
binary terms. The checker reports library digests and per-library module
counts.

## Matching the library code

The comparison starts with the object member recorded in the PDB.
It compares same-sized COFF text sections against the DLL, excluding
four bytes per relocation. This covers 47,276 of 56,532 bytes on x64
and 44,560 of 59,116 bytes on ARM64. Where more than one section has
the same remaining bytes, the checker requires a function symbol at
the exact start of the linked code and at offset zero in exactly one
candidate section. It rejects reuse of a section in the same member.

| Target | Library | Linked contributions | Unique by bytes | Resolved by symbol |
| --- | --- | ---: | ---: | ---: |
| x64 | DUtil | 115 | 102 | 13 |
| x64 | WcaUtil | 74 | 71 | 3 |
| ARM64 | DUtil | 116 | 102 | 14 |
| ARM64 | WcaUtil | 73 | 68 | 5 |

The checker reads public function records (`S_PUB32`) in the PDB.
For example, the x64 `strutil.obj` candidates at offset 128752 in
the DLL text section are 55 and 81. Only section 55 defines
`StrAllocConcat` at its start. Nine private initializers in
`regutil.obj` on each architecture require the local procedure record
(`S_LPROC32`), including its length. For these pinned inputs only,
the variable name in the PDB maps to the corresponding MSVC
`??__E…@@YAXXZ` initializer. The matcher records the member, offset,
candidate section numbers, selected section and matching names under
`symbolMatches`. COFF section numbers start at one.

Both original MSIs from the [private build](../../../../docs/rust/candidate-artifacts.md#installer-files)
produced a combined JSON Lines receipt with SHA-256
`81afb785a7df15cd8f6f8609e69095ec2c0358163ebd958d3dc4cd6f37ccae08`
on Linux with both MSI arguments. This identifies all 189 text
contributions from these two libraries on each platform. It leaves
relocation values, non-code sections and other libraries unverified.

## Remaining review

- The PDBs also identify MSVC 14.44.35207 and Windows SDK 10.0.26100.0
  inputs including `libcmt`, `libvcruntime`, `libucrt` and
  `legacy_stdio_wide_specifiers`. Obtain exact library and generated input
  provenance, verify object contributions and review applicable redistribution
  terms. The ARM64 PDB records two checksums for the relative path
  `onecore/external/shared/inc/winerror.h` across Microsoft modules.
  Neither checksum is a WiX source discrepancy.
- Keep the installer DLL's SPDX conclusion at `NOASSERTION`. Review source
  delivery, attribution and notices under the [source license](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/LICENSE.TXT)
  and assess the [binary agreement](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/OSMFEULA.txt)
  sections 1–4 for the intended use. The companion retains both texts and
  the source archive. This evidence makes no fee or distribution determination.
