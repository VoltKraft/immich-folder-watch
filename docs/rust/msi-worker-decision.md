# License decision for the two installed workers

For the [original 6860e960 pair](candidate-6860e960.md) conclude
**AGPL-3.0-only for the combined worker** and the **conjunction of
20 terms on x64 or 19 on experimental ARM64 for file 11**. Keep the
seven extracted definitions per image with the expression. Leave
`copyrightText` at `NOASSERTION`. The available credits identify many
holders without supplying an exhaustive file copyright statement.
The result supersedes the open worker field in the
[earlier assessment](msi-obligations-6860e960.md) for a new supplement.
Preserve the original files, private companion and earlier reports.

## Why these are program files

Each installer supplies the same worker as its paired portable
application. The compiler and replay hashes,
Cargo source records and external SPDX link tie each image to the
`immich-folder-watch` source. The root and seven other project crates
all contributed mapped Rust code. The Windows worker is a single
linked executable with 17 application objects, a startup path into
its code section, and internal data consumed by its routines.

The [comparison](../../tools/rust-qa/prototype/msi/worker_decision.py)
checks the section layout, absence of an additional resource directory
and the entire extent through the COFF symbol and string tables and
final zero padding. All 23 [reviewed data ranges](msi-snippets-6860e960.md)
per worker fall in initialized read-only data. The seven Brotli
ranges serve the decoder, three width tables serve character lookup
and thirteen ICU4X ranges supply normalization and character properties.
The corresponding routines are present in both images. These findings
and the complete link inventory support treating this as one program
with incorporated material. Independently reusable data retains its
permissions. The separate installed ZIP and other MSI files have
their own decisions.

[AGPL sections 5(c), 6 and 7](../../LICENSE) govern the combined
program and object code while preserving applicable constituent
conditions. [SPDX 8.5 and 8.7](https://spdx.github.io/spdx-spec/v2.3.1/file-information/)
call for the reviewer's reasoned file determination and explanation.
Under [Annex D](https://spdx.github.io/spdx-spec/v2.3.1/SPDX-license-expressions/)
`AND` records simultaneous terms applicable to their respective
parts when copying the image. No alternative license for the whole
program or transfer of title is implied. The assessment uses the
reviewed linked library selections, including their required bundled
permissions. It cannot identify every source line after optimization.

## File terms

Use all common rows plus the corresponding target row. The generated
`targets[architecture].licenseConcluded` in `worker.json` contains
the complete expression in SPDX syntax. Preserve its `licenseComments`
and `hasExtractedLicensingInfos` with that field.

| Basis | Applicable terms |
| --- | --- |
| Combined program and project changes | `AGPL-3.0-only` |
| Libraries, ports and data | `MIT`, `Apache-2.0`, `BSD-3-Clause`, `ISC`, `ICU`, `Unicode-3.0` |
| TLS and native code | `LicenseRef-webpki-plural`, `LicenseRef-untrusted-0.9.0`, `LicenseRef-ring-public-domain`, `blessing` |
| Runtime and bundled portions | `Apache-2.0 WITH LLVM-exception`, `BSD-2-Clause`, `SunPro`, `LicenseRef-Sun-2004` |
| MinGW runtime | `ZPL-2.1`, `LicenseRef-MinGW-w64-PD`, `LicenseRef-MinGW-w64-pseudo-reloc` |
| x64 additions | `SMLNJ`, `LicenseRef-MinGW-w64-Marshall` |
| Experimental ARM64 addition | `LicenseRef-CryptoPP-public-domain` |

### Coverage and limits

| Checked material | x64 | ARM64 |
| --- | ---: | ---: |
| Link inputs, including startup, imports and application objects | 184 | 186 |
| Cargo archive inputs contributing direct Rust text | 66 | 64 |
| Further archives with names in symbols / with data ranges | 23 / 2 | 23 / 2 |
| Additional ARM64 caller / remaining conditional inputs | 0 / 29 | 1 / 32 |
| Inactive paths in linked archives | 6 | 5 |
| Target libraries absent from the link / host-only inputs | 2 / 20 | 3 / 20 |
| Cargo credit assignments / distinct paths | 930 / 887 | 958 / 900 |
| Rust runtime archives / mapped native objects including startup | 20 / 61 | 20 / 49 |

- The [Cargo selections](msi-worker-terms.md) distinguish source and
  image scope. The ledger records all 148 and 150 inputs, including
  the two reduced kits and the separate project changes. Keep all
  generated binding and macro credits. The conditions for the 23
  symbol matches and [remaining conditional inputs](msi-worker-obligations.md)
  are independently covered by other contributions. A name in a type
  parameter alone cannot add a term.
- Both workers have 26 futures-channel symbols, all for oneshot.
  Neither has a SmallRng or xoshiro marker. The reviewed caller paths
  support MIT for these portions. Keep BSD-2-Clause-Views for the
  queue and the xoshiro permission in the source materials. The review
  does not infer a separate use from compiler file lists alone.
  On ARM64 keep the Crypto++ statement for the selected NEON backend
  on the two verified caller paths. Preserve the compilation distinction.
- Keep the [historical ICU credit](cargo-data-review.md) with the
  collection and normalization libraries and the Unicode terms with
  the data. Preserve supporting documentation. The test examples,
  policy files and documentation excerpts retain their own source
  terms, including the IETF references.
- The [SQLite and ring objects](msi-worker-terms.md#bundled-sqlite-and-ring)
  account for 25 and 21 mapped objects. Preserve SQLite's blessing,
  the MIT binding and Go BSD terms. The Fossil delta feature was
  inactive. Preserve the separate BoringSSL and Fiat terms and bylines.
  The ring declaration accompanies the identified ref10 and vpaes
  donors. Keep the x64 Moon credit and ARM64 BSD notices. Record the
  exact TLS variants. No fallback right is inferred where a dedication
  is ineffective.
- Keep the [Rust runtime choices](windows-rust-std.md#select-the-rust-terms-per-executable)
  for each selected library and its bundled portions. Include the
  libm permissions at library scope without asserting a particular
  math routine survived. Preserve both Sun 2004 notice forms and
  the additional adler2 text. The runtime adler2 2.0.1 declares
  `0BSD OR MIT OR Apache-2.0`. We select MIT and retain the extra
  0BSD notice without adding a simultaneous obligation. The separate
  Cargo adler2 archive was absent from both links. Keep the
  [division attribution](windows-rust-std.md#accompanying-division-notice)
  in the x64 archive and supply the Kutch attribution separately on
  ARM64. Only x64 carries the additional BSD duty for that division
  adaptation.
- The remaining 36 and 28 native objects cover five unwind members
  each and the [startup and MinGW contributions](mingw-rights.md#matching-rights-to-material).
  Preserve the distinct dedications, ZPL notices, Lucent and Marshall
  conditions where applicable and MIT import credits. API imports
  leave host SDK and operator rights outside this decision.

### Duties before delivery

Retain every assigned credit, permission, disclaimer and applicable
NOTICE text with the distribution, including distinct donors under
identical grants. Identify changes and dates. Preserve origin,
non-endorsement, name and trademark limits, the Apache patent terms
and the LLVM exception. Supply complete Corresponding Source including
the exact generated inputs and scripts, installation information when
required, and any applicable modified-program network source offer.
Check interactive notices where applicable. Keep the original kit
conditions when conveying source materials.

[Recipient builds, local acceptance and operator records](msi-obligations-6860e960.md#still-required-locally)
were not verified by this review. `distributionApproved` remains false.
Reopen the decision for any changed image, component selection,
credits or new payload. A successor needs its own pinned reports.

## Repeat the decision

Use Linux, Bash, GNU coreutils and Python 3.12 and 3.13 from the
observer root. Set `transfers` to the directory holding the
[original private archives](candidate-artifacts.md#copying-decisions-at-6860e960)
with prefix `IFW-6860e960-` and suffixes `private-qa.zip`,
`msi-review.zip`, `msi-spdx.zip`, `msi-snippets.zip` and
`msi-obligations.zip`. Only the report needs these files.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
out=$(mktemp -d)
for v in python3.12 python3.13; do
  "$v" -IB -m unittest discover -s "$m" -p test_worker_decision.py
  "$v" -IB "$m/worker_decision.py" "$transfers" > "$out/$v.json"
done
cmp "$out/python3.12.json" "$out/python3.13.json"
echo "080d252f06311d7c82e5c1718ad89df2b3a08dae06d94062be3ac8887311f46c  $out/python3.13.json" | sha256sum --strict -c -
```

All six portable tests passed on each version. Both full reports matched.
