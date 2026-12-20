# Additional rights evidence for MSI 0.2.2518

The [original pair](msi-rights-6860e960.md) at
`6860e9607a6d1a4e52ca5ead4f8699ad35b927c0` still has **nine of twelve
installed file conclusions per target**. Keep the three whole files
and each package at `NOASSERTION`. Retain the declared project license
`AGPL-3.0-only`. This private review supplements the original companion
files without modifying them. RI-AC09 remains open.

The [subsequent SPDX review](msi-spdx-6860e960.md) covers the blend
and outline checks, indirect worker inputs, 34 MIT files, donor
passages, ZIP ordering and physical table layout.

## File decisions

- **[Editor](msi-editor-terms.md#inlined-rendering-at-6860e960).**
  Retain Google and tiny-skia BSD notices, blurrr and Vello MIT terms,
  HarfRust MIT and the HarfBuzz and Unicode terms. Eight additional
  shaping arrays occupy 974 bytes per executable. Preserve the two
  differences in combining classes. Follow the other optimized blend
  variants and outline processing back to their own source grants.
- **[Worker](msi-worker-terms.md#optimized-worker-literals-and-specializations).**
  Preserve Google and Dropbox credits for the five Brotli tables
  (11,067 bytes per executable), allocator BSD terms and the listed
  formatter and callback MIT grants. The eleven symbols, four callback
  addresses and split diagnostic identify particular contributions.
  Resolve other transformed literals and inlined bodies separately.
- **Notice archive.** Retain all original notices and companion material.
  The [member inventory](../../tools/rust-qa/prototype/msi/msi_coverage.py)
  accounts for every installed member. Its counts measure paths reviewed.
  A decision to reproduce a notice unchanged with a work does not
  automatically grant the same license over the notice itself.

| First applicable review | x64 | Experimental ARM64 |
| --- | ---: | ---: |
| Generated files | 3 | 3 |
| [Source excerpts](msi-notice-terms.md#selected-excerpts-and-composite-terms-at-35097ab0) | 1,130 | 1,129 |
| [Mixed documents](msi-notice-terms.md#individual-terms-in-the-twenty-mixed-credits) | 20 | 20 |
| [Composite documents](msi-composites.md) | 13 | 12 |
| [Other standalone documents](msi-notice-terms.md#other-standalone-notices-at-6860e960) | 266 | 265 |
| [Standalone Apache documents](msi-notice-terms.md#complete-standalone-apache-notices) | 180 | 179 |
| Rust runtime credit collection | 1 | 1 |
| Other members of the 40 earlier selections | 36 | 36 |
| **Distinct paths** | **1,649** | **1,645** |

The earlier selections include `NOTICE.txt`, `cfg_aliases`'s `NOTICES.md`,
`libc-resolution.md` and `reduced-sources.md`. Count these four once.
The comparison retains both review references. The 54 or 50 composite
passages include the two historical rustc-hash matches in type-map.
Both ZIPs also carry the 2015 Rust Project Developers credit.

Of 49 excerpts without linked credits in the earlier report, 44 are
source locations (42 FreeBSD and two musl) and two are bare identifiers
used in source. Preserve them as provenance. The remaining three include
the 2025 `TG` port credit on line 2 of `src/math/fma.rs`,
`src/math/generic/fma.rs` and `src/math/generic/sqrt.rs` in the actual
libm 0.2.16 source projection. Keep those lines with the **complete**
`crates/libm-0.2.16/LICENSE.txt` under the MIT selection for the port.
This leaves the original routines' terms intact. Do not expand initials
into an inferred copyright holder.

For the collective ZIP, separate the project's generated documentation,
license wording supplied with each work, and independently licensed
source excerpts. Preserve the [limits on donor attribution](msi-notice-terms.md)
including excerpts whose sole authorship cannot be established from
the surrounding crate. The 34 MIT files per target without a preceding
attribution require their accompanying credits to travel with them.
An expression for the whole ZIP still needs to reflect these distinct
permissions and any original selection or arrangement. A count of paths
cannot establish that expression.

## Installer database and package

The [origin comparison](../../tools/rust-qa/prototype/msi/msi_origin.py)
reopens both original installers. Per product there are **234 strings
with 887 references**. Matching the [Windows Installer tables](https://learn.microsoft.com/en-us/windows/win32/msi/database-tables)
covers all 20 tables and 104 columns in field order. The MsiFileHash grid
spells the last field `Hashpart4`. Accept `HashPart4` only with the
corresponding definition on the same page. All nine properties occur
in Microsoft references. One, `UpgradeCode`, also names a column.

Each distinct string has one primary group. There are 84 schema names,
18 validation values including the [four sets](wix-readback.md#origins-of-the-four-allowed-value-lists),
27 standard actions, eight other property names, 47 matches to project
attributes, seven installer fields, 13 generated keys, 14 GUIDs, 12
short and long name pairs and four upgrade expressions. The earlier
report retains every field use, with product and version normalized.

Of 55 scheduled actions per MSI, **47** match the name and number in
the corresponding Microsoft example and in the
[WiX defaults](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/api/wix/WixToolset.Data/WindowsInstaller/WindowsInstallerStandard.cs).
The five other defaults are `FindRelatedProducts` at 25 and
`MigrateFeatureStates` at 1200 in both install sequences and
`ValidateProductID` at 700 in the UI sequence. The examples describe
possible sequences. They do not mandate every position.

The [project guards](../../tools/rust-qa/prototype/msi/candidate.py)
occupy 1398 and 1399 before `InstallValidate` at 1400. The project's
[upgrade schedule](../../tools/rust-qa/prototype/msi/Prototype.wxs)
puts `RemoveExistingProducts` at 1501 after `InstallInitialize` at 1500.
Both guard conditions match the generated project input.

**Decision for these items.** Preserve project terms for original
project text. The functional names, field values and order checks
identify no additional standalone WiX text grant to assign to these
tokens. Keep the [modified SDK obligations](wix-sdk-build.md#private-database-generator)
separate. Assess any original selection, arrangement or other copied
expression before combining these findings with the three outstanding
files. For example, where German law applies, distinguish
[original works](https://www.gesetze-im-internet.de/urhg/__2.html),
[collections](https://www.gesetze-im-internet.de/urhg/__4.html) and
[program expression and underlying principles](https://www.gesetze-im-internet.de/urhg/__69a.html).
This review assumes no particular governing law.

## Repeat the checks

Use a private Linux x64 directory, Bash, Git with the full product
commit, Python 3.13, GNU coreutils, unzip, curl, msitools and 7-Zip
with Compound support. From the observer root set `archives` to the
original private QA ZIP, `evidence` to the earlier MSI review ZIP and
`addendum` to the rights ZIP. [Verify all three before extraction](candidate-artifacts.md#wix-database-at-6860e960).
The following comparison runs offline. It authenticates six input
reports, checks the installed hashes and reopens the libm source kit.

```bash
set -euo pipefail
umask 077
work=$(mktemp -d)
m=tools/rust-qa/prototype/msi
unzip -q "$addendum" -d "$work/check"
(cd "$work/check" && sha256sum --strict --check SHA256SUMS)
reports="$work/check/reports"
python3.13 -IB -m unittest discover -s "$m" -p '*test*.py'
for pass in 1 2; do
  python3.13 -IB "$m/msi_coverage.py" "$archives" "$evidence" "$reports" > "$work/$pass.json"
  cmp "$reports/coverage.json" "$work/$pass.json"
done
echo "b3ae2314d5cf6241e75413a93064b25c39b5e89c1c9cb002795f659e9f383cd9  $work/2.json" | sha256sum --strict --check -
```

Expect passing tests and two identical reports. To regenerate the
inputs use the linked editor, worker, standalone, composite and
[operator instructions](wix-host-rights.md#copyright-evidence-in-the-delivered-images).
For the sixth report continue in the same shell with network access
to Microsoft Learn and the public WiX source archive. A changed web
table or input requires review. No vendor binaries are downloaded.

```bash
mkdir "$work/schema"
base=https://learn.microsoft.com/en-us/windows/win32/msi
for page in database-tables standard-actions-reference property-reference securecustomproperties \
  {adminexecutesequence,adminuisequence,advtexecutesequence,binary,component,customaction,directory,feature,featurecomponents,file,installexecutesequence,installuisequence,launchcondition,media,msifilehash,property,registry,shortcut,upgrade,-validation}-table \
  suggested-{adminexecutesequence,adminuisequence,advtexecutesequence,installexecutesequence,installuisequence}; do
  curl -fsSL "$base/$page" -o "$work/schema/$page.html"
done
wix=b3f340393117094a75ea8ced77f2357e4aa095e7
curl -fsSL "https://codeload.github.com/wixtoolset/wix/tar.gz/$wix" -o "$work/wix.tar.gz"
python3.13 -IB "$m/msi_origin.py" "$archives" "$work/schema" "$work/wix.tar.gz" > "$work/origin.json"
cmp "$reports/origin.json" "$work/origin.json"
```

Expect identical results. No Windows program ran. The
[operator's historical use](wix-operator-history.md#earlier-windows-jobs-on-pr-46),
[host and output rights](wix-host-rights.md#before-any-external-transfer)
and the [private decision record](wix-operator-history.md#private-decision-record)
remain separate. No distribution approval. Native [Windows x64 and
GNOME acceptance](candidate-6860e960.md) including installed notice
inspection, repair, upgrades and recipient builds **has not run**.
ARM64 requires only the successful experimental package builds.
