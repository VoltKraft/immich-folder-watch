# License decision for the two MSI packages

This assessment covers the [private 0.2.2518 installers](candidate-artifacts.md#wix-database-at-6860e960)
at `6860e9607a6d1a4e52ca5ead4f8699ad35b927c0`. Keep the original
MSIs, SPDX companions and earlier supplements unchanged. Each SHA-256
identifies a separate product. Windows ARM64 remains experimental.

**Conclude both packages for intact delivery with their notices.**
Use the following conjunctions in a new private assessment. Each row
starts with the full File 13 expression in `supporting.json` for that
architecture. The last column counts terms in the resulting expression,
counting a license with its exception once.

| Installer | Append to the 44 notice ZIP terms | Package terms / local references |
| --- | --- | ---: |
| x64 | `AND LicenseRef-ring-public-domain AND LicenseRef-MinGW-w64-PD` | 46 / 19 |
| ARM64 | `AND LicenseRef-ring-public-domain AND LicenseRef-MinGW-w64-PD AND LicenseRef-CryptoPP-public-domain` | 47 / 20 |

Each term governs its own material. All twelve installed file fields
and the package field have a decision for each target in this review.
Distribution approval remains separate.

## What goes into the package conclusion

Keep `licenseDeclared` at `AGPL-3.0-only`. For the installer authoring,
embedded action and nine previously assessed installed files together,
the applicable expression is **`AGPL-3.0-only AND LicenseRef-FSF-Verbatim`**.
The installed `LICENSE` itself permits verbatim copies. Its text also
describes the program's license. These are distinct permissions.

| Scope in each installer supplement | Basis |
| --- | --- |
| Files 1, 4 and 8 | Project message DLL, README and starter under AGPL-3.0-only. |
| File 3 | Retain the FSF copying permission and unchanged document. |
| Files 5–7 and 9–10 | The revision, checksums and three generated compiler records retain `NONE` for their factual contents. |
| Files 11–13 | Use the separate [worker](msi-worker-decision.md), [editor](msi-editor-decision.md) and [accompanying archive](msi-excerpt-decisions.md) decisions for this architecture. |
| File 14 and the database | Include the embedded process guard and project packaging under AGPL-3.0-only. The guard executes from the MSI and stays outside the twelve installed files. |

The four records under `./project/` describe the message source, guard
source, guard builder and guard receipt. Keep them with the evidence.
Only the thirteen `CONTAINS` targets contribute files to this MSI.
The [portable links](msi-obligations-6860e960.md) establish provenance.
They do not place a second portable ZIP or a source SDK inside the MSI.

For each application [AGPL §5(c), §6 and §7](../../LICENSE) govern the
combined program, object-code delivery and applicable additional terms.
Preserve the grants on contributed code and independently licensed data.
The final paragraph of §5 allows separate works in an aggregate to
retain their own terms provided the compilation imposes no further
restrictions. In particular, keep the editor's five OFL fonts under
OFL-1.1 and the notice collection under its own copying conditions.

The [SPDX AND operator](https://spdx.github.io/spdx-spec/v2.3.1/SPDX-license-expressions/#d43-conjunctive-and-operator)
expresses simultaneous obligations on the respective portions. The
editor and worker together account for 33 terms on x64 and 32 on ARM64.
Both installer terms above already occur in the accompanying documents.
The worker supplies the ring declarations and, on ARM64 alone, the
[Crypto++ declaration](msi-worker-obligations.md#target-specific-chacha20-decision).
Keep these limited to the named inputs. Check the effect of dedications
in the recipient jurisdiction. `LicenseRef-MinGW-Disclaimer-PD` in the
ZIP and `LicenseRef-MinGW-w64-PD` on runtime material preserve two
references to the **same text**. They count as two identifiers in the
table. No identifier has conflicting extracted texts within either target.

[SPDX 2.3 §7.13](https://spdx.github.io/spdx-spec/v2.3.1/package-information/#713-concluded-license-field)
and [§8.5](https://spdx.github.io/spdx-spec/v2.3.1/file-information/#85-concluded-license-field)
call for a reasonably objective determination. Link records, source
choices and retained data can establish terms even without exact byte
boundaries for inlined code. A conditional input already covered by
an applicable grant can still require a distinct credit. The separate
§7.14 field describes detections. Preserve `NOASSERTION` there while the
detection list is partial.

## What the archive adds

The [path reconciliation](msi-coverage-6860e960.md#file-decisions)
accounts for 1,649 x64 and 1,645 ARM64 members. Apply the selections
only to the intact copies accompanying these works, including the
[composite documents](msi-composites.md), [mixed credits](msi-notice-obligations.md)
and [Rust runtime collection](windows-rust-std.md#windows-runtime-credit-file).
The following terms occur in the ZIP decision in addition to those
on the two programs.

* Preserve the FSF texts and the MinGW disclaimer. Keep the Granit
  inherited and current notices, including the copies in the indexes.
  CC0 on the SPDX data leaves those quoted terms intact. On ARM64 the
  Marshall and Lucent terms cover the included runtime documentation.
  The x64 images also carry those [runtime contributions](mingw-rights.md#matching-rights-to-material).
* Retain the CC BY 3.0 conduct credit, both distinct RFC excerpt
  references, the [WHATWG quotation](../../rust/audit/notices/dictionary-followup.md#quick-xml-v0410--optional-html-character-references)
  and the Private Octopus text. Preserve [XCB's supporting-documentation
  and promotion conditions](msi-notice-terms.md#selected-excerpts-and-composite-terms-at-35097ab0) even
  though Windows lacks the X11 backend. Keep the Adobe patent grant
  and litigation termination provisions alongside the FTL notices.
* Keep the IJG README and libpng notices. The [disabled modules](msi-editor-terms.md#codecs-and-arithmetic)
  illustrate why accompanying copies and executable terms differ.
  Keep the [views clause](https://github.com/spdx/license-list-data/blob/v3.27.0/json/details/BSD-2-Clause-Views.json)
  naming Vyukov. The [Fossil wording](cargo-native-followup.md#sqlite-bindings-and-the-fossil-import)
  adds contributors outside the variable field and needs its own reference.

Where a grant requires the full statement with the work, keep it under
that condition. Follow the [publisher permissions for Apache](msi-notice-terms.md#complete-standalone-apache-notices)
and [other accompanying texts](msi-notice-terms.md#other-standalone-notices-at-6860e960).
The MinGW instructions permit bundling its complete runtime notice,
including the Cephes discussion and references to Wine. Neither passage
establishes inclusion of those implementations. Standalone adaptation
of a license template or distribution of a referenced work needs its
own review.

## Database rights

The [361-record reconstruction](msi-spdx-6860e960.md#physical-arrangement)
and [selection review](msi-schema-scope.md) identify no additional
third-party grant for the database in these products. This assessment
uses the full judgments below for the EU analysis. It assumes no
particular operator jurisdiction.

* [Directive 96/9/EC, Articles 1 and 3](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A31996L0009)
  distinguish a collection of individually accessible independent
  materials, the software used to make it and rights in the contents.
  Even assuming a qualifying collection, [C-604/10, paragraphs 37–46](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A62010CJ0604)
  require creative selection or arrangement. Here the project supplies
  its own product policy and messages. The physical ordering follows
  encoded keys and field layouts. Of 55 scheduled actions, three come
  from project authoring. WiX supplies 37 defaults and 15 triggered
  entries. Some other sequences are possible. The [five automatic
  positions outside the Microsoft examples](msi-coverage-6860e960.md#installer-database-and-package)
  implement validation and upgrades. Their functional names and
  positions give no evidence of a separate creative arrangement.
  Both products omit the earlier WiX descriptions and default comment.
* Article 7 addresses substantial investment in obtaining, verifying or
  presenting contents. [C-203/02, paragraphs 29–36, 69–72 and 86–89](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A62002CJ0203)
  distinguish collecting existing independent materials from creating
  data. Costs of writing the binder or generating names and GUIDs alone
  cannot establish such investment. The 361 rows measure the **output**.
  They give no denominator for a quantitative comparison with a protected
  source collection and no measure of investment in the particular
  items taken. If a separate source database is identified, check
  its maker and eligibility under Article 11, substantial investment,
  the amount and significance extracted, cumulative reuse and permission.
  Preserve the WiX [MS-RL terms and changes](wix-sdk-build.md#private-database-generator)
  for the modified tool itself.

## Reconcile the package expressions

The [copying supplement](candidate-artifacts.md#copying-decisions-at-6860e960)
already contains **24 distinct identifiers** from concluded file and
snippet expressions per product, eight of them local references.
Five further identifiers occur in snippet detections alone relative
to that set. They illustrate why counting licenses in the ZIP cannot
determine package terms.

* For `0BSD`, retain the [hexf attribution](msi-donors.md) separately
  from adler2's text. For `BSL-1.0`, check the selected error-code and
  clipboard-win contributions. For `W3C-20150513`, the [36 cursor
  definitions](msi-editor-terms.md#cursors-color-and-flag-formatting)
  give independent evidence of use.
* `ZPL-2.1` applies to [MinGW runtime material](mingw-rights.md#matching-rights-to-material).
  Preserve the separate public-domain and pseudo-relocation notices,
  plus the Marshall and Lucent terms on x64. Keep the LLVM exception
  attached to the relevant [runtime grants](windows-rust-std.md#select-the-rust-terms-per-executable).
* Both portable inventories report `Unlicense OR MIT` for byteorder-lite
  and memchr. Retain both alternatives. The editor's Unlicense selection
  has independent support in [emath's AHEasing adaptation](cargo-ports-review.md#rust-and-mit-comparisons).

On Linux with Bash, GNU coreutils and Python 3.13, set `transfer` to the
private transfer directory. Set `reports` to a directory containing the
verified [editor.json](msi-editor-decision.md#repeat-the-review),
[worker.json](msi-worker-decision.md#repeat-the-decision) and
[supporting.json](msi-excerpt-decisions.md#repeat-the-offline-review).
Use each review's own `python3.13.json` for the first two files.
This read-only cross-check
applies only to these simple conjunctions. A successor with alternative
offers in the conclusions would need a full SPDX expression parser.

```bash
set -euo pipefail
bundle="$transfer/IFW-6860e960-msi-obligations.zip"
echo "188ec22f4407774f275aac595a68565994b95e525e39a8361e72118d4912860d  $bundle" | sha256sum --strict -c -
python3.13 -IB - "$bundle" "$reports" <<'PY'
import json, sys, zipfile
from pathlib import Path
results = [json.loads((Path(sys.argv[2]) / (k + '.json')).read_bytes())
           for k in ('editor', 'worker', 'supporting')]
with zipfile.ZipFile(sys.argv[1]) as z:
    for arch in ('x64', 'arm64'):
        doc = json.loads(z.read('spdx/' + arch + '.spdx.json'))
        ids = {r['relatedSpdxElement'] for r in doc['relationships']
               if r['spdxElementId'] == 'SPDXRef-Installer' and r['relationshipType'] == 'CONTAINS'}
        files = [f for f in doc['files'] if f['SPDXID'] in ids]
        assert len(files) == len(ids) == 13
        assert all(s['snippetFromFile'] in ids for s in doc['snippets'])
        terms = {t for r in files + doc['snippets'] for t in r['licenseConcluded'].split(' AND ')}
        terms -= {'NONE', 'NOASSERTION'}
        refs = {t for t in terms if t.startswith('LicenseRef-')}
        assert refs == {r['licenseId'] for r in doc['hasExtractedLicensingInfos']}
        seen = {t for s in doc['snippets'] for t in s.get('licenseInfoInSnippets', [])}
        assert (len(terms), len(refs)) == (24, 8)
        assert seen - terms == {'0BSD', 'ZPL-2.1', 'BSL-1.0', 'W3C-20150513', 'Unlicense'}
        rows = [r['targets'][arch] for r in results]
        assert all(dict(algorithm='SHA256', checksumValue=r['msiSha256'])
                   in doc['packages'][0]['checksums'] for r in rows)
        grants = {}
        for r in [doc, *rows]:
            for entry in r['hasExtractedLicensingInfos']:
                key, txt = entry['licenseId'], entry['extractedText']
                assert txt and grants.setdefault(key, txt) == txt
        editor, worker, notices = [{t.strip('()') for t in r['licenseConcluded'].split(' AND ')}
                                   for r in rows]
        package = editor | worker | notices | {'AGPL-3.0-only', 'LicenseRef-FSF-Verbatim'}
        assert set(grants) == {t for t in package if t.startswith('LicenseRef-')}
        print(arch, len(editor | worker), len(notices), len(package), len(grants), sorted(package - notices))
PY
```

The comparison returned `x64 33 44 46 19` and `arm64 32 44 47 20`,
each followed by the additional terms in the first table.
Use the [cabinet and range checks](msi-obligations-6860e960.md#reproduce-the-review)
for actual bytes and digests.

## Before any transfer or successor build

These are license findings only. The [operator checks](msi-operator-obligations.md#decisions-for-the-operator)
include historical Microsoft SDK and WiX use. Named imports on a later
build cannot change earlier receipts. For a successor repeat the
membership, database, target-specific links, credit and file comparisons
against its own hashes, including the starter, action and message DLL.
Review changes to the declaration, source offers or copying conditions
before reusing any selection.

[Native Windows and GNOME x64 acceptance, recipient reconstruction](msi-obligations-6860e960.md#still-required-locally)
and [authority for external transfer](wix-host-rights.md#before-any-external-transfer)
remain unverified in this assessment. Check corresponding source and any
required installation information, notices, rights in modifications and
any applicable AGPL §13 offer. RI-AC09 remains open. No distribution is approved.
