# WiX database and residual text checks

Use the [readback tool](../../tools/rust-qa/prototype/msi/validation_readback.py)
after both private links. It combines the [managed control](msi-rights-35097ab0.md#alternative-tested-before-database-creation)
with a search for the original WiX text in the two new installers. The
tool opens files read-only, writes a temporary cabinet in a private
directory and emits a separate JSON report. It never installs an MSI
or runs a Windows image.

## Results for both MSI 0.2.2518 products

The [x64 and ARM64 readbacks](candidate-artifacts.md#wix-database-at-6860e960)
passed twice. The 106 rows retain all nine other fields and have zero
populated descriptions. Both databases use the project comment.
No searched text remained in the raw bytes, 27 compound streams,
12 cabinet members per target or 1,649 x64 and 1,645 ARM64 notice entries.

Each string pool changed from 322 live strings with 991 references to
234 strings with 887 references. The reduction matches the 88 distinct
descriptions and their 104 occurrences. The default summary comment
was a separate field. The [full comparison](#account-for-the-retained-strings)
found no unexpected change in the remaining strings or their field counts.

## Repeat the comparison

Use Linux x64, Bash, Python 3.13, `msiinfo` from msitools, `7z` with
Compound and Cab support, jq and GNU coreutils. Start at the observer
repository root. Set `area` to the verified extracted candidate
directory, `revision` to its full Git commit and `prior` to the
[separate 35097ab0 transfer](candidate-35097ab0.md#verify-the-transfer).
Keep both directories private. Verify each new MSI against its original
download, repeated link receipt and [package inventory](../../tools/rust-qa/prototype/msi/inventory.md)
before this check.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
out=$(mktemp -d)
x64="$area/private-rust-msi-x64/prototype.msi"
arm64="$area/private-rust-msi-arm64-experimental/prototype.msi"
reference="$prior/private-rust-msi-x64/prototype.msi"
python3.13 -IB -m unittest discover -s "$m" -p test_validation_readback.py
for pass in 1 2; do
  python3.13 -IB "$m/validation_readback.py" "$x64" "$arm64" --reference "$reference" > "$out/$pass.json"
done
cmp "$out/1.json" "$out/2.json"
jq -e --arg rev "$revision" --arg x "$(sha256sum "$x64" | cut -d' ' -f1)" \
  --arg a "$(sha256sum "$arm64" | cut -d' ' -f1)" '
  .targets.x64.msiSha256 == $x and .targets.arm64.msiSha256 == $a and
  .descriptionsChecked == 88 and .defaultCommentPrefixChecked and
  all(.targets[]; .revision == $rev and .rowCount == 106 and .descriptions == 0 and
    .compoundStreams == 27 and .cabinetFiles == 12 and .residualMatches == 0)' "$out/1.json"
cp "$out/1.json" "$out/validation.json"
```

Expect eight portable tests to pass, identical JSON files and `true`.
Compare `noticeMembers` against the individual notice inventories. The
reference is the original x64 MSI 0.2.2511, SHA-256
`9c96c963b8ea9fcaf31354d848e9b2277a0715c5bfce44eb13d6c298bf739c0f`.
The original ARM64 MSI had identical validation rows. Using the reference
as either new input must fail. Empty exported descriptions alone are insufficient.
An earlier disposable copy still contained old text after clearing the
description column.

## Evidence and limits

- Sort the ten-field rows by the unique table and column pair.
  Keep all 106 rows including blank fields. The original report digest
  covers 104 populated descriptions. The required control digest
  `1ce5480e18be00bf9e8965eb72a7ec417ee1a4ca902b923152a5812fa3ac6a09`
  covers the same keys and constraints with every description empty.
  Check summary field 6 against `Immich Folder Watch private setup` and
  field 7 against the expected platform and language.
- Search for the 88 distinct complete descriptions and the common
  default comment prefix in Windows-1252 and UTF-16LE. Inspect the raw
  file, all reassembled compound streams including `!_StringData`, all
  twelve decompressed cabinet members and the individual notice ZIP
  members. Compare the summary, guard and cabinet streams with a second
  extraction through msitools. Verify the same product revision in both
  cabinets.
- A match warrants investigation, including possible incidental use of
  a short phrase. A clean result excludes those exact sequences in the
  checked representations. It cannot rule out fragments, translations
  or other generated material. Keep the [SDK rights](wix-sdk-build.md),
  operator records, licensing of individual works and native Windows
  x64 installation checks separate.

## Account for the retained strings

Use the [pool comparison](../../tools/rust-qa/prototype/msi/msi_strings.py)
with the [original pairs](msi-rights-6860e960.md#repeat-the-paired-comparison).
It checks the two product receipts, both repeated-link hashes and the
digest of every input ZIP against its own revision. Run from the
observer root with identical locale and timezone for all four exports.

For these databases the string pool uses UTF-8, short string identifiers
and no long strings. The observer consumes all bytes in `!_StringData`
and compares each reference count to the exports of the 20 stored tables,
the table names and 104 column definitions. The two additional validation
rows describe the virtual summary information table. Empty pool slots
carry no bytes or references. The binary stream has a separate readback.
A zero count with stored text, duplicate text, missing occurrence or
unreferenced suffix fails the check. Export `Binary` only in a private
temporary directory because msitools can materialize the action stream.

For comparison only, remove the old description references after checking
the pinned original rows. Substitute the corresponding receipt values
for the product code and version in both products. Keep the table, field
and occurrence count of every other string. Check the package code
against the receipt, check each comment and require every remaining
summary field to match the predecessor on that architecture.

The remaining entries include identifiers, short filenames, registry
paths, standard action names, conditions, category names and allowed
value lists. Retain the project refusal messages from the
[template](../../tools/rust-qa/prototype/msi/Prototype.wxs) and
[architecture check](../../tools/rust-qa/prototype/msi/candidate.py).
The visible installer creator still identifies WiX. The unchanged value
lists include the ordered categories for `_Validation.Category` and the
numeric codes for `Feature.Attributes`. The comparison records these
schema choices explicitly. It does not decide the protectability of a
particular arrangement of functional entries.

### Origins of the four allowed value lists

All four nonempty `Set` fields can be checked against the Windows
Installer database specification independently of WiX.

| Field | Independent check |
| --- | --- |
| [Feature.Attributes](https://learn.microsoft.com/en-us/windows/win32/msi/feature-table) | Enumerate 0–63. Remove masks containing both 4 and 8, both 8 and 32, or both 1 and 2. FavorLocal is zero. The 30 remaining values match in increasing order. Root and child constraints still apply when selecting an actual feature. |
| [Shortcut.ShowCmd](https://learn.microsoft.com/en-us/windows/win32/msi/shortcut-table) | The three specified show commands are 1, 3 and 7. |
| [_Validation.Nullable](https://learn.microsoft.com/en-us/windows/win32/msi/-validation-table) | Y and N indicate whether the column permits a null value. |
| [_Validation.Category](https://learn.microsoft.com/en-us/windows/win32/msi/column-data-types) | The 26 column types match as a set, using `Guid` for GUID and `TimeDate` for Time/Date. The order differs from the Microsoft page. The separate row comparison preserves the original order. |

This identifies the content as field constraints. No Microsoft explanatory
paragraph is needed to reproduce these lists. Preserve the observed
ordering and the independent [review of the modified SDK](wix-sdk-build.md#private-database-generator).
