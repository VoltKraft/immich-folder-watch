# Individual rights by installed byte range in MSI 0.2.2518

The [private comparison](candidate-artifacts.md#individual-byte-ranges-at-6860e960)
adds **233 scoped license decisions per MSI** to the earlier
[SPDX review](msi-spdx-6860e960.md). Each range was read back from
the actual cabinet. All 678 x64 and 676 experimental ARM64 ranges
passed. Each product remains at `6860e9607a6d1a4e52ca5ead4f8699ad35b927c0`.
Keep the original installers and companions unchanged.

The [subsequent copying review](msi-obligations-6860e960.md)
reuses these decisions, checks the effect of the indirect inputs
and links both application records. Keep these earlier reader
commands and hashes for the original supplement.

| Installed file | Concluded ranges per target | Bytes in those ranges | Scope |
| --- | ---: | ---: | --- |
| Editor | 19 | 18,595,896 | Five complete fonts, four category tables, six identifier and width arrays, OpenType languages and three CRC and deflate arrays |
| Worker | 23 | 246,957 | Brotli dictionary and six table occurrences, three width tables and thirteen ICU byte literals |
| Notice ZIP | 191 | 123,906 | 186 source passages, two legal texts, ring index, inherited DXC text and MinGW dedication |

Additional detected license records cover **445 x64 and 443 ARM64**
notice members. They describe the grants found in those documents.
Do not count these detections as decisions on the wording of a license.
The byte counts measure only the stated scopes. Unmarked code can have
the same grant or a different one. Neither byte coverage nor the total
number of conditions measures release readiness.

## Decisions for the four open fields

**Editor.** The [indirect input review](msi-editor-terms.md#indirect-editor-inputs-at-6860e960)
accounts for 53 and 55 libraries with no direct text in the earlier
map. Two copies of the Unicode 16 category data in each editor cover
all 1,114,112 code points. Preserve Apache-2.0 and Unicode-3.0
for those portions and MIT for the surrounding epaint layout.
Preserve the W3C terms on the 36 cursor variants as well as MIT.
The [OpenType array](msi-editor-terms.md#what-survives-in-each-image)
uses MIT, the extracted HarfBuzz permission and CC0-1.0.
The [generator](../../tools/rust-qa/prototype/msi/msi_snippets.py)
checks both copies of the original HarfBuzz notice. It leaves out
individual shaping arrays whose combined set has multiple donors.
The precise scope of inlined palette code, generic library
contributions and the remaining donor boundaries is still open.

**Worker.** The [caller review](msi-worker-terms.md#worker-caller-decisions-at-6860e960)
found no active caller for `encoding_rs_io`, `encoding_rs`,
`simdutf8`, `sync_wrapper`, `scopeguard` and, on x64, `core_detect`.
Keep the grants in the sources. The other 29 and 33 indirect inputs
have conditional terms. In particular the Wiktionary example does
not add ShareAlike to the present ICU provider selection. Preserve
its credit with the sources. Resolve which conditional bodies remain
in the compiled file before asserting all applicable terms.

**Notice ZIP.** Keep the [primary excerpt decisions](msi-notice-terms.md#decisions-for-all-186-primary-excerpts)
with the [separate donor obligations](msi-donors.md). Apply the
[ring and DXC decisions](msi-notice-scope.md) to their accompanying
documentation, including the miniz row. Preserve all LLVM predecessor
notices and exceptions. The [Creative Commons policy](https://creativecommons.org/policies/)
applies CC0 to the two legal texts themselves. Thus the CC BY 4.0
text has a different detected and concluded license. The separate
HLSL contribution still requires attribution. Preserve the [MinGW
dedication](../../rust/audit/notices/mingw-w64-DISCLAIMER.PD) verbatim
under `LicenseRef-MinGW-Disclaimer-PD` for this file alone.
The standalone [Apache](msi-notice-terms.md#complete-standalone-apache-notices)
and [other texts](msi-notice-terms.md#other-standalone-notices-at-6860e960)
can travel intact with the relevant works under the conditions recorded
there. Independent adaptation of templates is outside this assessment.
Mapping the separate reproduction conditions of the entire collection,
including overlapping commentary and [mixed credits](msi-notice-terms.md#individual-terms-in-the-twenty-mixed-credits),
to a collective license expression remains open.

**MSI aggregate.** The [selection check](msi-schema-scope.md) reconciles
all 361 records per database. The 230 schema entries, 76 product records
and 55 sequence entries follow the project authoring and functional
binder rules. This resolves the record selection question for these
inputs. Retain the project grant for original packaging and the process
guard. No separate grant was identified for the mechanical selection.
The [investment question](msi-spdx-6860e960.md#physical-arrangement)
remains distinct. The twelve installed files, guard and four companion
records are accounted for separately. Keep nine installed conclusions,
`AGPL-3.0-only` as the declared project license and `NOASSERTION` for
the three complete files and each MSI. No distribution is approved.

## Brotli source comparison

The [decoder comparison](../../tools/rust-qa/prototype/msi/brotli_inputs.py)
uses Google's [pinned C sources](https://github.com/google/brotli/tree/ed738e842d2fbdf2d6459e39267a633c4a9b2f5d/c)
and the [Rust table reconstruction](msi-worker-terms.md#optimized-worker-literals-and-specializations).
The MIT header on `dictionary.c` covers the generated 122,784 bytes,
which match `dictionary.bin` and the dictionary embedded in each worker.
The document assigns MIT to that exact data. Retain the Dropbox
BSD-3-Clause and Google MIT terms for the decoder port.

* All 704 command records and 26 block lengths match after encoding
  the Rust field layout and filling unused entries with record zero.
  Each worker has two copies of the resulting 128-byte length table.
* The 2,048 context bytes agree. The declaration in `context.h` bears
  Google's MIT header. The definition in `context.c` has no separate
  header. Preserve the [Google text](../../tools/rust-qa/workspace-http/notices/google-brotli-LICENSE)
  and the 2013 credit with the Rust notices.
* The 217 bytes of length-prefixed strings describe 50 choices. Using
  NUL termination and reusing two suffixes gives 208 bytes. The last
  three entries point to offsets 9, 12 and 0. Resolving prefix and
  suffix indices and the operation numbers from `transform.h` reproduces
  all 121 three-byte transforms. The 10,939 bytes across five distinct
  tables occupy 11,067 bytes counting the extra block-length copy.

## Operator and native evidence

Both 1,024-byte [event resources](wix-operator-scope.md#event-log-dll)
reproduced without Windows SDK code. The regular WiX compiler selection
used none of the 38 [prebuilt assets](wix-operator-scope.md#wix-source-acquisition)
in the unfiltered source archive. Keep that archive and the SDK private.
No vendor SDK fee was identified for these two independent source builds.
The [prior vendor use record](wix-operator-history.md#private-decision-record)
still needs actual dates, responsible entity, purpose and coverage.
Confirm the [applicable hosted contracts](wix-host-rights.md#choose-the-agreement-for-the-hosted-jobs)
and the original starter and guard link rights. If relying on the SDK
distribution grant, verify the distributor's valid program notice and
the other [delivery conditions](wix-host-rights.md#before-any-external-transfer).

RI-AC09 remains open. Operator records, recipient rebuilds, native
[Windows x64 VM](candidate-6860e960.md#windows-x64) and
[GNOME x64](candidate-6860e960.md#gnome-x64) checks were **not run**
in this review. Follow the linked prerequisites, commands and
expectations with isolated profiles and synthetic media. ARM64 on both
platforms remains experimental with package builds sufficient.

## Reproduce the ranges

Use Linux x64, Bash, GNU coreutils, unzip, curl, Python 3.13, msitools
and 7-Zip with cabinet support. The independent reader used Python 3.12
with jsonschema and spdx-tools 0.8.3. From the observer root set
`transfer` to the directory containing the [verified original transfer](candidate-6860e960.md#verify-the-transfer)
and the three previous ZIPs `IFW-6860e960-msi-{review,rights,spdx}.zip`.
Set `bundle` to the verified [new evidence ZIP](candidate-artifacts.md#individual-byte-ranges-at-6860e960).
Regenerate its four pinned reports using the
[editor](msi-editor-terms.md#repeat-the-indirect-editor-checks),
[worker](msi-worker-terms.md#repeat-the-caller-check),
[archive](msi-notice-scope.md#repeat-the-comparison) and
[database](msi-schema-scope.md#reproduce-the-selection) procedures
or use the copies below.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
work=$(mktemp -d)
unzip -q "$bundle" -d "$work/check"
(cd "$work/check" && sha256sum --strict --check SHA256SUMS)
mkdir "$work/google"
url=https://raw.githubusercontent.com/google/brotli/ed738e842d2fbdf2d6459e39267a633c4a9b2f5d
for f in LICENSE c/common/{constants.c,context.c,context.h,dictionary.bin,dictionary.c,transform.c,transform.h} c/dec/prefix.h; do
  curl -fsSL "$url/$f" -o "$work/google/${f##*/}"
done
curl -fsSL https://raw.githubusercontent.com/spdx/spdx-spec/v2.3.1/schemas/spdx-schema.json -o "$work/schema"
python3 -m pip install --only-binary=:all: --target "$work/tools" spdx-tools==0.8.3 jsonschema
```

Offline, supply the already checked public files in `$work/google`,
the schema in `$work/schema` and the two libraries in `$work/tools`.
The generator pins the public and private inputs. The
[independent reader](../../tools/rust-qa/prototype/msi/check_snippets.py)
checks both document hashes, the SPDX schema and the parsed models.
It extracts the three files from each cabinet and reads every range
with the one-based inclusive offsets of [SPDX §9.3](https://spdx.github.io/spdx-spec/v2.3.1/snippet-information/#93-snippet-byte-range-field).
It also checks bounds, overlap and SHA-256. Sections 9.5 and 9.6
distinguish conclusions from observed text. Changed license choices
with unchanged bytes must fail the document hash check.

```bash
python3.13 -IB "$m/msi_snippets.py" "$transfer" "$work/google" \
  "$work/check/reports" "$work/reviewed" --created '2026-12-20T16:41:24Z'
for arch in x64 arm64; do
  cmp "$work/check/spdx/$arch.spdx.json" "$work/reviewed/$arch.spdx.json"
done
PYTHONPATH="$work/tools" python3 -B "$m/check_snippets.py" \
  "$transfer/IFW-6860e960-private-qa.zip" "$work/reviewed" "$work/schema"
python3.13 -IB -m unittest discover -s "$m" -p '*test*.py'
```

Expect byte-identical documents, 678 and 676 verified ranges with
233 concluded each. All 443 MSI tests passed on Python 3.12 and 3.13.
Both receipts remain private. Schema and range checks do not constitute
a legal determination about distribution.
