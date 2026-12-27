# Selection of MSI database records at 6860e960

**Decision for the two private 0.2.2518 databases.** Apply `AGPL-3.0-only`
to the project's original installer authoring. The [selection check](../../tools/rust-qa/prototype/msi/schema_scope.py)
accounts for all 361 records in each x64 and experimental ARM64 database.
The project specifies the product features, policy and wording. The remaining
selection follows standard installer functions and the pinned binder's
rules. No further standalone license has been identified for these generated
keys or this selection of records. Keep the [SDK terms and modifications](wix-sdk-build.md#private-database-generator)
with the SDK. Neither the license on the binder's implementation nor a
right to redistribute that implementation follows from the generated fields.
The package remains `NOASSERTION` pending the constituent decisions.

## What the product selects

The Windows serialization of the [guarded template](../../tools/rust-qa/prototype/msi/candidate.py)
matched the SHA-256 in each native build receipt. Compare the selected
records by key and relevant field values, including repeated values. Use
the [physical reconstruction](msi-spdx-6860e960.md#physical-arrangement)
for order and full bytes. The table counts below are per product.

| Records | Selection basis |
| --- | --- |
| 49 | One `Main` feature references the eleven portable components and [one event component](../../tools/rust-qa/prototype/msi/NativeEventLog.wxs). Each has one `FeatureComponents` link, one `Component`, one `File` and one `MsiFileHash`. |
| 10 | Six directories including the generated root and three standard directories, one advertised shortcut, two HKLM event values and one embedded cabinet. |
| 14 | Nine properties including machine scope and the three secure detection names in one field. Three upgrade records handle older, newer and other-architecture products. Two launch conditions use project messages. |
| 3 | One embedded process guard, one call and one error action. |
| 55 | Five sequence tables determined as below. |
| 230 | Twenty table entries and 104 columns. The 106 validation keys cover the columns and two summary fields. |

The [MsiFileHash table](https://learn.microsoft.com/en-us/windows/win32/msi/msifilehash-table)
is optional for unversioned files. The binder covered all twelve. Each set
of four signed little-endian words matched the MD5 digest of the original
file, including the separately supplied message DLL. SHA-256 authenticates
the inputs. The observer independently reproduced eleven generated file
keys and two registry keys using the [identifier format](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core/Common.cs#L277-L296).
It also reproduced the [twelve short names](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core.WindowsInstaller/Bind/CreateWindowsInstallerDataFromIRCommand.cs#L1654-L1699)
for nine files, two directories and the shortcut. The original XML supplies
the event component GUID. The eleven other [component GUIDs](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core.WindowsInstaller/Bind/FinalizeComponentGuids.cs#L144-L181)
follow from the canonical installation paths encoded in UTF-16LE and the
binder's namespace. Each target uses its own directory name.

## Which choices WiX adds

The [symbol rules](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/WixToolset.Core.WindowsInstaller/Bind/SequenceActionsCommand.cs#L376-L607)
select **37 package defaults** plus **15 triggered actions**. Components
trigger both folder actions even without a `CreateFolder` table. Files,
launch conditions and registry writes each trigger two. The advertised
shortcut adds three. Upgrades add two searches and, with migration enabled
on the older-version row, two migrations. The five embedded fonts have no
standalone installer font registration. The [project](../../tools/rust-qa/prototype/msi/Prototype.wxs)
schedules removal of the preceding product and the generated template
schedules both guard actions. No other sequence member remains unexplained.

Of the [47 Microsoft example matches](msi-coverage-6860e960.md#installer-database-and-package),
36 are in the package defaults and 11 are triggered. The remaining automatic
positions are the UI product check and the four upgrade actions. These
are WiX policy choices. Windows Installer permits other valid selections.
The product carries the resulting functional action names, conditions and
positions without the C# rule bodies. This supports the limited selection
decision above. The comparison cannot decide [database investment rights](msi-spdx-6860e960.md#physical-arrangement),
operator entitlement or external distribution.

## Reproduce the selection

Use Linux, Python 3.13, GNU coreutils and `msiinfo` from msitools. From the
observer checkout set `archives` to the [verified private transfer](candidate-6860e960.md#verify-the-transfer)
ZIP and `wix` to the original pinned `wix.tar.gz` from the
[WiX source comparison](msi-coverage-6860e960.md#repeat-the-checks).
The following runs offline with temporary storage for one MSI at a time.

```bash
set -euo pipefail
umask 077
out=$(mktemp -d)
m=tools/rust-qa/prototype/msi
python3.13 -IB -m unittest discover -s "$m" -p test_schema_scope.py
for pass in 1 2; do
  python3.13 -IB "$m/schema_scope.py" "$archives" "$wix" > "$out/$pass.json"
done
cmp "$out/1.json" "$out/2.json"
echo "0aafd3305e2b7d6cec6a9978ca4f60012ddea96c3ee92435bb1ee70b71619ae0  $out/1.json" | sha256sum --strict -c -
```

All six controls passed. The two reports matched. No installation,
Windows execution or operator contract verification occurred in this check.
