# Reproducing the mixed MSI credits

For the [6860e960 pair](candidate-6860e960.md), keep the 20 mixed
documents intact with the relevant works. Both Windows x64 and
experimental ARM64 include the same nine supporting files checked here.
The [observer](../../tools/rust-qa/prototype/msi/notice_obligations.py)
assigns a basis for retaining each of the 213 previously indexed passages
and resolves 39 short notices to full terms by member, line where applicable
and SHA-256. These decisions address accompanying reproduction. They give
no permission to relicense the collection as a whole. Both notice ZIPs and
both packages remain `NOASSERTION`.

The counts below refer to passages, including repeats. A single passage can
contain several grants. The [earlier record](msi-notice-terms.md#reproduction-of-the-20-mixed-credit-files)
governs the intervening attributions, adaptations and links, including
Wiktionary and the conduct policy. The observer verifies complete files
against that record. Apply AGPL-3.0-only to the project's original prose
and changes, including the three introductory sections in plain text.

## What permits copying the text

| Passages | Basis and action |
| ---: | --- |
| 3 | Publisher permission for wording. Use the [CC0 dedication](https://creativecommons.org/policies/) for the two CC legal codes. Use [ISC's text permission](https://www.isc.org/licenses/) for the reconstructed render-tree wording. Preserve the actual copyright and warranty terms. |
| 6 | Document permission. The [2009 WHATWG grant](../../rust/audit/notices/dictionary-followup.md#quick-xml-v0410--optional-html-character-references) expressly permits reproduction. The [Pomax grant](../../rust/audit/notices/data-resolution.md#licenseref-pomax) includes all text. Keep the attribution and free location even for paid copies. Never claim wholesale authorship. Keep all four W3C full texts as described below. |
| 1 | Attributed RFC 6125 excerpt under [Trust section 3.c.iii](msi-notice-terms.md#reproduction-of-the-20-mixed-credit-files). Preserve the legend verbatim. Keep the separate ABNF conditions with the code component. |
| 1 | The original IJG README accompanies the port under its express inclusion requirement. Preserve the complete document. |
| 9 | FreeType covers original documentation and headers. Keep three full license copies and six additional Adobe clauses, including patent termination. |
| 108 | Associated documentation under the stated grants, including the inherited [NCSA index](msi-notice-scope.md#directx-shader-compiler). Apply the precise notice requirements below. |
| 39 | Copyright lines, headers and choices with distinct full terms. Keep both ends of each recorded link. This includes the XCB shared permission at line 558, the simdjson author list with Apache 2.0 and the Unicode IDNA credit with the separate Unicode license. |
| 29 | Accompanying license statements. Reproduce the actual terms supplied with copies as detailed below. |
| 11 | Dedications or unconditional permissions. Preserve the recorded origin and disclaimers. The Crypto++ individual-file dedication leaves Wei Dai's compilation copyright intact. |
| 3 | Composite passages. Apply the separate grants below to the respective portions. |
| 3 | Project introductions to the MinGW-w64, pxfm and Vello credits. |

**Documentation grants.** Preserve MIT copyrights and permission with
substantial portions. Four passages expressly require the following
paragraph too. These start at [native-followup line 215](../../rust/audit/notices/native-followup.md#libc-and-bytemuck),
[ports-supplement lines 366 and 391](../../rust/audit/notices/ports-supplement.md#keyboard-bindings)
and [data-followup line 622](../../rust/audit/notices/data-followup.md#compositexml).
The last passage combines Triplett's promotion restriction, Oracle's
following-paragraph clause and Packard's supporting-documentation and
advertising clauses. Retain all three and the other XCB restrictions.
Preserve both CORE-MATH variants including the original `exp_dRESS`
spelling. Keep both HarfBuzz disclaimer paragraphs. Include the ICU
and Packard copyright and permission in supporting documentation,
and the Lucent warranty disclaimer there as well. Keep Unicode's notices
with the copies, respecting name restrictions. Retain the entire Boost
statement since the accompanying documentation is text.

**Accompanying statements.** For the BSD notices keep every applicable
copyright, conditions and disclaimer in source and binary documentation.
Preserve the Fossil views clause and honor applicable non-endorsement
restrictions. Keep the Apache license, applicable notices including
Finagle's NOTICE and modification records. For ISC, webpki and Private
Octopus keep the respective copyright and permission in copies, including
each supplied disclaimer. Keep the Sun notices unaltered. Preserve Zlib
and libpng source notices, mark alterations and identify the origin.
These are the conditions for the accompanying copies. The review makes
no independent template-use determination for these 29 passages.

**Composite passages.** For [MinGW-w64](../../rust/audit/notices/mingw-w64-credits.txt#L49),
Marshall expressly allows redistribution and modification without copyright
restriction in each of the three headers, including the descriptive comments.
Keep the warranty paragraphs and all four runtime companions. The embedded
Lucent permission for the floating-point routines covers documentation
and requires the notices above. Keep all four date variants and avoid
advertising with Lucent's name. In [pxfm](../../rust/audit/notices/pxfm-credits.txt#L111)
retain Schultz’s FreeBSD two-clause grant, Sun’s preservation clause
and the entire libm text including MIT and musl. For the other passage keep the
[LLVM guidance, exceptions and legacy NCSA text](msi-notice-scope.md#llvm-commentary-and-license-transition).

## Operator checks

- [FreeType sections 0–3](../../rust/audit/notices/data-followup.md#ftltxt-for-the-cited-2024-cff-sources)
  cover original files including documentation subject to file-specific
  exceptions. Preserve the separate FTL.TXT matching `samples-8.md:248`.
  The 2024 CFF credit at `data-followup.md:1407` requires the other edition
  at line 1438, identical to `samples-8.md:422`. Keep both unaltered with
  the corresponding sources, changes and original copyrights. Retain
  the Team acknowledgement in binary documentation. Observe name-use
  restrictions and review any patent litigation against the Adobe clauses.
- [IJG conditions 1–3](../../rust/audit/notices/data-followup.md#jpeg-9areadme)
  require the README with source, unaltered copyright and no-warranty
  notice, documented changes, executable acknowledgement and acceptance
  of responsibility. Keep lines 150–156 and the CompuServe statement
  inside the README. For commercial products the vendor assumes warranty
  and liability claims. Avoid author and company names in advertising.
  The commercial-use limitation at lines 343–344 concerns the separately
  linked Wallace article. Neither ZIP has a member named for Wallace.
  This filename check cannot identify renamed works. Leave the external
  article outside the distribution.
- Verify that ordinary users can view the full
  [2015](../../rust/audit/notices/native-supplement.md#graphics-and-windowing) and
  [2023](../../rust/audit/notices/data-supplement.md#licenseref-w3c-2023) W3C texts,
  pre-existing notices, changes and short notice. Respect the written
  permission requirement for promotional use of names and marks.
  On isolated Windows x64 after installation, set `$install` to the actual
  application directory in a standard user's PowerShell session and run

  ```powershell
  $dest = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
  Expand-Archive -LiteralPath (Join-Path $install 'third-party-notices.zip') -DestinationPath $dest
  $credits = Join-Path $dest 'repository/rust/audit/notices'
  Select-String -Path "$credits/*.md" -SimpleMatch 'location viewable to users'
  Get-Content -LiteralPath "$credits/data-followup.md" -Encoding UTF8
  ```

  Expect four W3C matches and readable IJG and FreeType acknowledgements
  without elevation. This installed-user check and operator acceptance of
  obligations were **not performed**. ARM64 remains experimental.

## Repeat the offline review

Use Linux, Python 3.13, Bash and GNU coreutils from the observer root.
Set `transfer` to the directory containing the [verified private archives](candidate-artifacts.md).

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
d=$(mktemp -d)
python3.13 -IB -m unittest discover -s "$m" -p test_notice_obligations.py
python3.13 -IB "$m/notice_obligations.py" "$transfer/IFW-6860e960-private-qa.zip" \
  "$transfer/IFW-6860e960-msi-review.zip" > "$d/notice.json"
echo "ba306da7b207e56123f57ed112063ec00f411db003fbc91cb70dfbcfe2d77891  $d/notice.json" | sha256sum --strict -c -
```

Six tests passed. The check verified the original MSI receipts, portable
members and prior report for both products. It performs no cabinet
extraction, installation or distribution.
