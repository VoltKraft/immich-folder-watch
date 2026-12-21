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

1. Expect nine Windows files and eleven Linux files. Both carry the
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
4. Windows also carries NOTEBOOK-NOTICE.txt and third-party-notices.zip.
   [Rebuild the notices](#rebuild-the-windows-notices-independently) and
   check the actual VC startup objects, SDK inputs and runtime rights.
   Older seven-file staging lacks these two additions. No runtime DLL
   is included. The [LLVM-MinGW alternative](windows-notebook-e2845a6c.md)
   and separate Windows GUI job have their own downloads.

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

## Rebuild the Windows notices independently

The [reader](../../tools/rust-qa/prototype/offline/notebook_windows.py)
has two sources for the package list. The candidate job uses Cargo's
actual compiler stream. A recipient can use the frozen normal and build
graph without the executable, compiler receipt, product ZIP or original
producer registry. Both paths check the lock, GUI registry receipt, exact
package set, [package to notice assignments](../../tools/rust-qa/prototype/offline/notebook_inputs.py)
and complete ZIP. Any change requires review. This is a notice check
only. A matching list does not prove which native objects were linked.

### Use a clean project

Use a separate disposable Debian 13 x64 guest with Git, Bash, curl,
unzip, Python 3.13, the [pinned Linux Rust tools](windows-public-e2845a6c.md#prepare-the-tools)
and at least 2 GiB free. For the December 21, 2026 rehearsal use
`b91fde230548df6e9a06e24b9905a1bb75b8d9e3` in place of the older
revision in [the producer simulation](windows-project-recovery.md#check-the-initial-download).
For an actual private run import the authenticated same-run project.
Follow the [single-commit instructions](../../tools/rust-qa/prototype/offline/candidate-project.md#restore-one-project-tree)
including fetch and disconnected verification. Keep `PROJECT`, `work`
and the restored working directory. Mount the host toolchain at `/host`.
Remain offline. Use another clean tree for application builds.

```bash
set -euo pipefail
umask 077
export PATH=/host/bin:/usr/bin:/bin CARGO_NET_OFFLINE=true
export CARGO_HOME="$work/cargo"
qa=tools/rust-qa/prototype/offline
test "$(git rev-list --count HEAD)" = 1
test -z "$(git status --porcelain --ignored)"
python3.13 -IB "$qa/notebook_windows.py" --project "$PROJECT" \
  "$work/downloads" "$work/third-party-notices.zip"
unzip -tq "$work/third-party-notices.zip"
echo "a4a0746d17516982219c1ba866a795c4516acf0e1f932c0696c94461535b6ec6  $work/third-party-notices.zip" | sha256sum --strict -c -
```

For an actual new download set `notebook` to the verified standalone
Windows ZIP. Still on the recipient system, compare its notice file.

```bash
unzip -p "$notebook" third-party-notices.zip | cmp - "$work/third-party-notices.zip"
```

Expect no differences. Also read NOTEBOOK-NOTICE.txt and check the
revision. Use the actual Windows compiler record for a native trial.
Do not substitute a graph or older ZIP for this step.

### What the rehearsal established

The guest restored one revision from a locally prepared six-file
project. It acquired 485 remote inputs and the tracked patch without a
producer cache. After disconnection the 486 checks and 14 changes
reproduced the [reduced source TAR](../../tools/rust-qa/prototype/offline/candidate-project.md#restore-one-project-tree).
The standalone reader separately used the authenticated acquisitions
to recreate the regular GUI profile. The 2,822,758-byte notice ZIP
matched two earlier offline reads of a prepared profile under Python
3.12 and 3.13. Its 898 entries comprise the following material.

- One manifest covers Job Notebook and 137 dependencies. Four of
  these dependencies are project libraries.
- 878 distinct files include 247 crate files, 600 excerpts and
  31 project files. All 137 assignments and their bytes matched the
  corresponding subset of the MSVC product notices at `0caf8165`.
- 19 additional files include shared source, font, division and
  Rust runtime credits. The Rust text describes the GNU LLVM product.
  Check MSVC-specific contributions separately.
- For `windows_x86_64_msvc 0.52.6` the reader checks the original
  crate, both license files and `lib/windows.0.52.0.lib`. It includes
  only the two texts. The MIT option for this windows-rs input cannot
  establish Visual C++ startup, SDK or runtime rights.

Five later GNU LLVM product archives supplied 876 identical paths for
136 common packages. Their target import package differs. At `07e3a7ef`
846 paths matched and six package assignments differed. Review egui-wgpu,
libm, pxfm, read-fonts, vello_common and zerocopy against that earlier
lock and unreduced inputs. None of the seven original standalone ZIPs
contained the new archive. A staging test with inert bytes and a simulated
unit record produced nine files. **Not run** on native MSVC, with a new
hosted pair or by an independent person. No historical delivery, grant
or executable reproduction follows from this rehearsal.

### Repeat the operator comparison

Use the [Microsoft and WiX comparison](windows-project-recovery.md#verify-the-microsoft-and-wix-inputs)
with the rehearsal revision above, its own project and eight authenticated
crates. Python 3.12 and 3.13 agreed on report SHA-256
`d45290136c0d61b98083000472fd0f05664d7613e967c3392e56cb4ef6284694`.
All eight import libraries and both texts matched Microsoft sources.
The project MS-RL matched the full WiX license. Among 3,646 tracked
paths no complete blob matched a Merge DLL or validation database and
none began with MZ. This comparison excludes nested and partial copies.
Review the original tool acquisitions and the
[two source obligations](wix-operator-e2845a6c.md#two-different-source-obligations)
separately. Preserve the editable modified tools, notices and install
scripts for authorized recipients.

To compare all seven preserved pairs, use the same observer, pinned
Cargo and [transfer directory](candidate-project-receipts.md#repeat-the-historical-checks-offline).
Set `profile` to the prepared GUI profile with `registry-sources.json`
and the reviewed cache and sources under `registry`. Require the
matching reconstructed GUI text and font inputs in the checkout.
Use the private operator report in `records`. Stay offline.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
proof="$records/IFW-b91fde23-notebook-operator.zip"
echo "828c87c422a08a84b862a5e2333ef849323ae94f7eccd7ec55ab350c9a89b9bc  $proof" | sha256sum --strict -c -
unzip -q "$proof" -d "$area/report"
(cd "$area/report" && sha256sum --strict -c SHA256SUMS)
python3 -IB "$area/report/compare.py" "$records" "$profile/registry" >"$area/check.json"
cmp "$area/check.json" "$area/report/historical.json"
```

Expect identical results including the historical differences. This
report contains no product binaries, operator agreements or source kit.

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
