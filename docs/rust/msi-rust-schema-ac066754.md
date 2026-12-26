# Rust installer database and cabinet at ac066754

**Both 0.2.2858 packages have an invalid advertisement sequence.**
At `ac066754` the [sequence writer](../../tools/rust-msi/src/sequences.rs)
shared the publication group with the ordinary installation. This put
`RegisterProduct` at 6100 in `AdvtExecuteSequence`. Microsoft
[limits the actions in that table](https://learn.microsoft.com/en-us/windows/win32/msi/advtexecutesequence-table)
and excludes this action. The correction at `239ac522` keeps registration
in `InstallExecuteSequence` alone. Repeat the checks against the corrected
products. A successful ordinary installation does not test advertisement.

## Database selection

The comparison used the [original x64 and experimental ARM64 products](candidate-artifacts.md#new-windows-builds).
The MSI, companion and payload identities remain specific to that build.
The [installed file assessment](msi-rust-ac066754.md) covers the separate
payload and process guard.

| Persistent rows per database | Count | Origin checked |
| --- | ---: | --- |
| `_Tables`, `_Columns`, `_Validation` | 20 + 104 + 104 | [Rust declarations](../../tools/rust-msi/src/database.rs) and the pinned MSI crate's column, category and package definitions |
| Properties, upgrades and launch conditions | 14 | Product identity, version bounds, architecture and policy |
| Directories, feature and feature membership | 19 | Six directories, one feature, twelve components assigned to it |
| Component, File and MsiFileHash | 36 | Component GUIDs, key paths, names, sizes, file order and four signed hash words per file |
| Media, Registry, Shortcut, Binary and CustomAction | 7 | Cabinet, two event values, shortcut, guard reference and two actions |
| Five sequence tables | 56 | Every action name, condition and position |
| **Total** | **360** | **All 22 table streams re-encoded byte for byte** |

The comparison recomputed the package UUID from the build inputs, the
product UUID from the revision and the version from first-parent history.
Eleven component GUIDs retain the [canonical path derivation](msi-schema-scope.md#what-the-product-selects).
The event DLL uses the reserved x64 GUID or its ARM64 family derivation.
The [stage manifest](../../tools/rust-qa/prototype/msi/linux_payload.py)
reproduced from cabinet bytes. Its Windows Installer hash words serve
file compatibility. The product and file identities use SHA-256.

Each database contains 225 distinct live strings with 874 references
and no unused pool slots. All strings are ASCII within code page 1252.
The x64 pool contains 3,808 text bytes and ARM64 contains 3,844.
The observer reconciled each use, including table and column names,
and reconstructed all twelve summary properties. Between architectures,
37 rows differ across seven tables. Only the subject, template and
package UUID differ in the summary.

Compared with the [earlier x64 package](candidate-artifacts.md#named-imports-at-e2845a6c),
102 of 104 column records and 70 of 104 current validation records
match exactly. The two sequence counters in [File](https://learn.microsoft.com/en-us/windows/win32/msi/file-table)
and [Media](https://learn.microsoft.com/en-us/windows/win32/msi/media-table)
now use 16-bit integers for twelve files. The [validation table](https://learn.microsoft.com/en-us/windows/win32/msi/-validation-table)
covers each persistent column once. The older two summary validation
rows are absent. Several numeric bounds, foreign keys and enumerations
are absent from the new metadata. The current row values passed the
earlier range, key and set comparisons, excluding the changed category
enumeration itself. All validation descriptions are empty.

## Changes affecting installation

The earlier x64 product had 55 sequence rows. Of those, 52 recur exactly
in both new products. Forty-seven match the examples for
[installation](https://learn.microsoft.com/en-us/windows/win32/msi/suggested-installexecutesequence),
[installation UI](https://learn.microsoft.com/en-us/windows/win32/msi/suggested-installuisequence),
[administrative installation](https://learn.microsoft.com/en-us/windows/win32/msi/suggested-adminexecutesequence),
[administrative UI](https://learn.microsoft.com/en-us/windows/win32/msi/suggested-adminuisequence)
and [advertisement](https://learn.microsoft.com/en-us/windows/win32/msi/suggested-advtexecutesequence).
The other five retain the [earlier search, migration and product ID choices](msi-coverage-6860e960.md#installer-database-and-package).
The three changed rows and the extra advertisement row account for the rest.

- The process check and refusal moved from 1398 and 1399 to 1390 and
  1395, still before validation at 1400. They use `IFW_PREVIOUS` for
  upgrades. Both custom action definitions match the earlier x64 rows.
- [Removal](https://learn.microsoft.com/en-us/windows/win32/msi/removeexistingproducts-action)
  remains at 1501, after initialization and before script generation.
  The new condition requires `IFW_PREVIOUS`. This placement alone
  supplies no native rollback observation.
- The [upgrade rows](https://learn.microsoft.com/en-us/windows/win32/msi/upgrade-table)
  no longer restrict the same family to language 1033. They migrate
  earlier versions and detect equal or newer versions using flags 258.
  The launch condition allows maintenance of the installed product.
  The other-architecture check remains in place.
- The current x64 component GUIDs, long paths, event registration and
  shortcut target match the predecessor. File key paths use project
  identifiers. Registry keys in the MSI table and short aliases changed.
  The three standard folders now use `.` as their default directory.

## Cabinet and supplier material

The [writer](../../tools/rust-msi/src/main.rs) creates one MSZIP folder
with twelve file keys, fixed timestamps and contiguous uncompressed
offsets. The observer checked each block checksum and decoded the
compressed stream independently, including the preceding dictionary.
All output bytes mapped to the twelve expected files. All compound
sectors and mini-sectors mapped to the container or its 27 streams.
Unused stream padding was zero. Four unused directory slots contained
only the empty-entry representation.

| Original product | CAB bytes | MSZIP blocks | Uncompressed bytes | Compound sectors / mini-sectors |
| --- | ---: | ---: | ---: | ---: |
| x64 | 27,588,457 | 1,751 | 57,344,743 | 6,749 / 212 |
| Experimental ARM64 | 26,713,240 | 1,644 | 53,848,569 | 6,535 / 213 |

**SPDX scope.** Retain `AGPL-3.0-only` for original project authoring,
including the selected policy, messages and action arrangement. The
comparison identified no further standalone expression for the mechanical
keys, table encoding, compression or cabinet layout. The MSI crate
supplies the standard title `Installation Database`, validation names,
`Y;N` and an ordered 27-category list. These are actual generated
strings. No writer executable, supplier source listing, WiX creator
string, WiX detection property or SDK validation prose appeared in
the database or cabinet framing.

The original `msi 0.11.1`, `cab 0.6.0` and `cfb 0.16.0` source archives
matched the [lockfile](../../tools/rust-msi/Cargo.lock) on both targets.
Their source files and shared [MIT](https://opensource.org/license/mit)
notice matched the local writer inputs. Keep that notice with the
[tool sources](windows-tooling-review.md). Treat the twelve cabinet files,
guard, whole-package expression, source delivery and operator history
separately. No package approval follows from the container comparison.

## Private replay

The original comparison and all 15 altered-input controls reproduced
byte for byte. The controls covered schema, pool, summary, registration,
action order, cabinet metadata, checksum and compressed content changes.
The original observer expects the erroneous advertisement row to
document the finding. Use the [corrected reader](../../tools/rust-qa/prototype/msi/rust_readback.py)
on subsequent products.

| Private record | SHA-256 |
| --- | --- |
| Database, supplier and cabinet comparison | `fb3c69f5ad766519de133826c0bf58e3fcbb968e116210470cbc8a0cbea5998b` |
| Rejected alterations | `cedf9d2857db05db0012175051e4cd62a24803f18104cb2ef0a2b48fe8fdf623` |
