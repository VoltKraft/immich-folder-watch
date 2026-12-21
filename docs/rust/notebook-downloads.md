# Standalone Job Notebook downloads

The two private candidate workflows now put source directions and
license texts in the same ZIP as each x64 test program. Keep the ZIP
with its build, source, notice and access records. **RI-AC09 is open.**
The Windows program still uses MSVC. No recipient access, host license,
external distribution or historical remedy follows from these checks.

## What to verify on a new private run

Use the [candidate receipt command](candidate-project-receipts.md#verify-a-new-private-candidate)
with both fresh listings, all 23 ZIPs and the independently trusted
manifest. Include `--notebook-report "$area/notebooks.json"`.
The checker reads the original workflow from Git. New candidate receipts
require both [Notebook checks](../../tools/rust-qa/prototype/offline/notebook_receipt.py)
even when the optional report is omitted. For the seven historical
transfers request the report explicitly. Preserve their original ZIPs.

1. Expect seven Windows files and eleven Linux files. Both carry the
   program, compiler record, project LICENSE, OFL-1.1.txt, GPL-3.0.txt,
   BUILD.md and SOURCE.txt. Compare the source ZIP name, SHA-256,
   run and artifact link to the authenticated same-run listing.
   The Windows reference is the early project ZIP. Linux references the
   x86_64 inputs. Retain the source materials separately beyond expiry.
2. Check both compiler records against the product tree, including
   the 35 first-party files, lock, Noto font, target, resolved features
   and executable. Expect 235 compiled packages on Linux and 138 on
   Windows including the root. Reconcile any difference with the
   actual Cargo stream. The Windows count is a [graph expectation](job-notebook-isolation.md)
   pending native compilation. The Windows report records the direct
   imports, SDK and VC tools versions and pinned linker hash.
3. Linux also carries NOTEBOOK-NOTICE.txt, blur.xml, LGPL-2.1-or-later.txt
   and the matching desktop and worker notice ZIP. The [staging check](../../tools/rust-qa/prototype/offline/notebook_sources.py)
   compares compiled units and features against the two product programs
   and checks the corresponding notice bytes. The archive is a superset.
   Keep the modified protocol, source and relink materials available.
4. Reconcile all Windows dependencies and notices separately, including
   VC startup objects and SDK inputs. No runtime DLL or complete Windows
   third-party notice archive is included here. Do not apply the
   [LLVM-MinGW alternative](windows-notebook-e2845a6c.md) to this MSVC
   executable. The separate Windows GUI workflow has its own downloads.

**Not run** on a new private hosted pair. Before any authorized delivery
have an independent recipient follow SOURCE.txt using only the access
available with the program. Verify the listed digest, complete project,
dependencies, changes, scripts, notices and authorized target tools.
Record account scope, access dates, terms, failures and any replacement
access privately. A time-limited link or a successful producer test
cannot establish continuous availability. Follow the [Windows import](../../tools/rust-qa/prototype/offline/candidate-project.md)
and [native rebuild](../../tools/rust-qa/desktop-consumer/README.md#repeat-the-windows-compiler-check)
in two clean directories. Preserve both compiler records and link maps.
Check the loaded VC runtime on the licensed Windows x64 VM. On Linux
repeat the [rebuild and relink](notebook-recipient-e2845a6c.md#rebuild-and-relink)
on the frozen revision only. Use the actual new commit and fresh hashes
for a new trial. Run the [native checks](candidate-checks.md) with
synthetic media and separate empty profiles. These steps remain open.

## What the original transfers show

On December 21, 2026 two disconnected Python versions verified the
seven [preserved transfers](candidate-project-receipts.md#check-the-contents-independently).
All 14 Notebook ZIPs contained just the executable and compiler record.
No historical compiler unit stream was recovered from them.

- All seven Windows images had the same 344 direct imports after
  comparing by name, including nine from VCRUNTIME140.dll and 79
  from six UCRT API sets. The 27 library spellings give 24 names
  ignoring case. Import order varies. No runtime DLL was included.
  Check the [actual Microsoft grant](microsoft-operator-e2845a6c.md#windows-test-files)
  and static contributions for each image, separately from both MSIs.
- The 14 same-run Windows link ZIPs bound both MSI byte hashes to the
  repeated build records. The two at `07e3a7ef` reference the vendor
  WiX package. Check historical use, support or exemption for the
  actual entity and dates. The other twelve identify the WiX 6.0.2
  source TAR, a 179-file SDK and 34-file compiler. Their recorded
  layouts had no Merge or CUB entries. Eight earlier records used
  the first layout and four at `6860e960` and `e2845a6c` recorded
  the modified generator. All twelve linked records name the same
  GitHub-hosted Visual Studio Enterprise image `20261213.340.1`.
  The host record describes the link job. It does not identify a
  license for a separate compiler job. Inspect [operator evidence](wix-operator-e2845a6c.md#evidence-only-the-operator-can-supply)
  and the [two source obligations](wix-operator-e2845a6c.md#two-different-source-obligations).
  No original SDK package or diagnostic 193-file SDK was inferred
  from a recorded layout.
- For the [34 Linux programs](candidate-project-receipts.md#which-copies-need-attention),
  48 refreshed listing entries matched the private worksheet, including
  13 source entries and one additional ARM64 portable reference for
  run 86. All were listed unexpired. Of these, 27 ZIPs were read back
  by digest. They cover 22 affected programs, the additional portable
  reference and four source inputs. The [complete readback](candidate-project-receipts.md#readback-of-all-34-late-linux-program-listings)
  subsequently checked all twelve remaining program ZIPs and nine
  additional source ZIPs. Keep both historical reports separate.
- The nine affected Notebook ZIPs had no companion texts. Their images
  each contained four KWin blur references. All nine separate portable
  notice archives contained the protocol XML, LGPL, project and font
  texts. Only the six later ones included the checked GPL copy at
  `repository/tools/rust-qa/storage-faults/windows-image/COPYING.dosfstools`.
  For `6d89e7d4` the three affected downloads came from Linux run 35.
  The same-named programs in the checked-in manifest came from run 34.
  Never substitute one for the other.
- For runs 84, 85 and both targets of 86 the four Git packs restored
  the original trees. Each set of 486 acquisition names and digests
  matched the corresponding lock and projection decisions. The portable
  and Flatpak hashes matched the source checksums. The Notebook hashes
  were in separate compiler records. With the independently reconstructed
  Linux unit record at `e2845a6c`, the new checker accepted 286 units
  from 235 packages and reproduced the four additional notice files.
  This used an earlier local rebuild and the preserved portable archive.

## Repeat the readback

Use the [private host and seven transfers](candidate-project-receipts.md#repeat-the-historical-checks-offline).
Set `records` as there, `originals` to the directory of the 27 separately
authenticated Linux ZIPs with original names and `units` to the
[reconstructed units.json](notebook-recipient-e2845a6c.md#rebuild-and-relink).
The private report contains the scripts, listings and checksums, without
the original programs or operator agreements. Run from the observer
checkout without network access or Python optimization.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
proof="$records/IFW-8a99ee18-notebook-receipts.zip"
echo "40f009a4dd73f1d80696cf0eeace744a474fe6b10293c3d220c18644b15882bb  $proof" | sha256sum --strict -c -
unzip -q "$proof" -d "$area/report"
(cd "$area/report" && sha256sum --strict -c SHA256SUMS)
unzip -p "$records/IFW-e2845a6c-operator-evidence.zip" worksheet.tsv > "$area/worksheet.tsv"
python3 -IB "$area/report/paired.py" "$records" > "$area/paired.jsonl"
cmp "$area/paired.jsonl" "$area/report/paired.jsonl"
(cd "$originals" && sha256sum --strict -c "$area/report/originals.sha256")
for name in history kits; do
    report=$name
    if [[ $name == history ]]; then report=books; fi
    python3 -IB "$area/report/$name.py" "$area/worksheet.tsv" "$originals" > "$area/$report.jsonl"
    cmp "$area/$report.jsonl" "$area/report/$report.jsonl"
done
python3 -IB "$area/report/trial.py" "$records/IFW-e2845a6c-private-qa.zip" "$units" > "$area/trial.txt"
cmp "$area/trial.txt" "$area/report/trial.txt"
```

Expect seven paired results, nine Notebook comparisons, four source
records and no differences. Keep missing downloads open. Recheck
recipient access and notices separately for each delivery.
