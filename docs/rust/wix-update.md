# Windows 8.1 update in the historical WiX source companions

**All 24 final archives from Windows runs 2–13 carried a complete
Microsoft update. No right to redistribute that update has been
established.** This is an additional item for the operator alongside
the [144 merge and validation file occurrences](wix-util-downloads.md#embedded-compiler-notices).
It does not change the [two current MSI conclusions](msi-decisions-e2845a6c.md).

## How the update got there

The [original archive comparison](wix-util-downloads.md) authenticated
50 ZIPs, including 24 final archives with the same full WiX 6.0.2
source TAR. The [offline reader](../../tools/rust-qa/prototype/msi/wix_update.py)
checks that report and TAR and lists the 24 affected artifact IDs.
It does not fetch the archives again. The 26 intermediate ZIPs carried
no companion. Counts here describe listed files. Actual access and
recipients remain unknown.

The [WiX integration test](https://github.com/wixtoolset/wix/blob/b3f340393117094a75ea8ced77f2357e4aa095e7/src/wix/test/WixToolsetTest.CoreIntegration/BurnRemotePayloadSubcommandFixture.cs#L303-L325)
reads `TestData/.Data/Windows8.1-KB2937592-x86.msu`. Within the same
test project, `TestData/MsuPackage/data/test.msu` is a 27-byte text
placeholder. Checking just the second path would miss the update.

On December 21, 2026 the 309,544 bytes matched the file served by
[Microsoft Download Center](https://www.microsoft.com/en-us/download/details.aspx?id=42327).
The [Microsoft support table](https://support.microsoft.com/en-us/windows/windows-rt-8-1-windows-8-1-and-windows-server-2012-r2-update-april-2014)
for the April 2014 update set KB2919355 lists both matching hashes
for the x86 member KB2937592. SHA-256 is
`af4622499f3a054c8eef2ced379b24f95af95eca1b8582c22935ed6ceddd1553`.
The reader also compares Microsoft's original SHA-1 field.

The MSU contains four entries, including two cabinets. `WSUSSCAN.cab`
contains `package.cab` with 4,952 catalog entries. The catalog entry
`extended/2858` agrees with the 145,828-byte payload cabinet and its
SHA-256 `95a0f4441dfe338389dcb34dd85ad03aac17e06a4f40788da12b8dcdec706337`.
The payload contains 248 entries. The servicing XML, `core/2858` and
`update.mum` identify `Package_for_KB2937592`, x86, version 6.3.1.0.
The latter two identify Microsoft Corporation and describe a Feature Pack.

Across all 5,205 entries including nested containers, the name and
content search returned no match for EULA, license agreement, license
terms, terms of use or redistribution. It ignored case and NUL bytes
and also checked “licence agreement”. The search cannot rule out other
wording, encodings, external terms or missing documentation. No PA30
delta was reconstructed (47 entries). No signature verification,
installation or Windows execution took place.

## Operator decision

1. Preserve the acquisition route, date, original file digest, agreements,
   actual audience and any corrective action separately for these copies.
   Identify the party permitted to supply the update, the relevant versions
   and any authorization for onward distribution in an unrelated archive.
   The SDK REDIST entries and WiX MS-RL do not supply that evidence.
2. The Software section of [Microsoft's Terms of Use](https://www.microsoft.com/en-us/legal/terms-of-use)
   dated February 7, 2022 requires express permission in the accompanying
   license to copy software to another location for further reproduction
   or redistribution. These are the Download Center service terms checked
   during review. Establish separately what applied to the actual GitHub
   acquisition and the original distributor. The [Update Catalog FAQ](https://www.catalog.update.microsoft.com/Faq.aspx#Terms)
   points to any accompanying terms and potentially the original software
   agreement where none accompany the update. The current [license finder](https://www.microsoft.com/en-us/useterms/)
   limits its coverage to supported products. It supplied no Windows 8.1
   agreement in this review. Obtain the relevant historical edition,
   channel and territory terms or a separate permission.
3. Do not resupply the unfiltered TAR. For the action, start from the
   [245 selected Util texts](wix-util-sources-e2845a6c.md) and include
   any other required sources and notices. Preserve the [modified WiX
   recipe](source-duties-e2845a6c.md) with authorized inputs. Check actual
   provision to earlier recipients separately. A new filtered selection
   cannot establish earlier permission or delivery.

Both SDK staging traces (1,029 and 1,034 inputs) and the Util selection
excluded both MSU paths. The complete update digest matches none of the
179 SDK member hashes or 13 payload hashes per product at `e2845a6c`.
These checks cover selected inputs and whole-file hashes. They make no
claim about unrelated archives, transformed bytes or earlier access.

## Repeat offline

Use Linux x64, Python 3.12 or 3.13, Bash, coreutils and the system
`libarchive.so.13` with CAB support (tested on Debian 13 with
libarchive 3.7.4). Use an isolated account and private scratch space.
Set `report` to the original [50-ZIP report](wix-util-downloads.md#recheck-privately),
`source` to the verified WiX 6.0.2 TAR, and `transfer` to the
[private QA ZIP](candidate-e2845a6c.md#verify-the-transfer) or its
`archives` directory. Disconnect before running from the observer root.
The historical report must retain its original bytes.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
work=$(mktemp -d)
export TMPDIR="$work"
python3 -IB -m unittest discover -s "$m" -p test_wix_update.py
python3 -IB "$m/wix_update.py" "$report" "$source" "$transfer" > "$work/update.json"
echo "234fd6aa34b274bcc0b7c6a3e2da1e29f68b7307eb32c91403b2351461b1e5ab  $work/update.json" | sha256sum --strict -c -
```

Only if a separately authorized copy of the exact x86 MSU is available
locally, set `reference` to it and repeat the byte comparison. Leave
the file outside any kit. A digest match does not establish a grant.

```bash
python3 -IB "$m/wix_update.py" "$report" "$source" "$transfer" --reference "$reference" > "$work/compared.json"
echo "8a82116e84de7ea124a735dc2c13289d91400947b930fa50bb57d743b60bc191  $work/compared.json" | sha256sum --strict -c -
```

Both Python versions reproduced both reports. Only
`externalBytesCompared` changes. Expect `accessVerified=false` and
`distributionApproved=false` in both.
