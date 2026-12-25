# Project sources for 93 Windows candidate runs

**Review 56 downloads across 39 revisions first.** For 50, no
candidate input listing at that revision had started when the program
was listed. Six have no such listing at all. The [operator worksheet](operator-inventory.md)
remains the place for private evidence of access, permissions, notices,
actual delivery and any remedy. The [original download check](early-windows.md)
covers all 56 ZIPs, including the portable notices and detached
directions in run 45. This comparison adds no permissions.

## Compare the correct time intervals

The [reader](../../tools/rust-qa/prototype/offline/candidate_sources.py)
compares all 818 Windows program listings with 270 input listings at
the same full Git commit. It counts 87 Windows kits, 182 Linux input
ZIPs and [Linux's first mixed ZIP](candidate-access-e2845a6c.md#bundled-sources-in-linux-run-1).
It includes both Linux runs 34 and 35 at the same revision. Input
intervals overlap within each revision. No single listing spans the
whole interval of any of the 812 programs with a reference.

| Windows timing against its own x64 kit | Before every input | Within combined times | Expires after all inputs | No listing |
| --- | ---: | ---: | ---: | ---: |
| 350 earlier uploads | 47 | 299 | 4 | 0 |
| 28 without that kit | 3 | 4 | 15 | 6 |
| 440 remaining uploads | 0 | 8 | 432 | 0 |

The 29th [missing reference](candidate-access-e2845a6c.md#private-operator-worksheet)
is the Linux ARM64 program bundled with sources in run 1. Keep the
original classifications. Combining clocks identifies places to look
for shared project files. It cannot replace Windows build tools,
target-specific sources or contemporaneous instructions. At `e2845a6c`
the ARM64 and x64 support listings and x64 Notebook preceded even the
first Linux listing by 263, 87 and 84 seconds respectively. The final
x64 MSI still extended 435 seconds beyond the last input listing.

On December 21, 2026 the Cloud fetched the 93 commits anonymously into
an empty Git repository without the working checkout. Git integrity,
tree IDs and recursive tree listings matched the local observer. The
[donor reader](candidate-donors-e2845a6c.md) derived two sets of
external paths and digests. Runs 1–81 matched the 489 inputs retained
from 81. Runs 82–93 matched the 486 retained from 93. The reviewed
[projections](cargo-regular-2.md) matter even where names agree.
Do not supply these unfiltered acquisition caches as a source offer.
A fresh fetch establishes present access from one Cloud service only.

## Read the original downloads

The seven retained QA transfers from runs 81, 84, 87, 88, 89, 91
and 93 provided 21 input ZIPs. For each revision the three Git packs
matched byte for byte. External filenames and SHA-256 values matched
after removing directory differences and counting identical copies
once. This comparison does not imply identical TARs or toolchains.
The 31 Windows compiler, support and Notebook ZIPs contained 59 EXE,
46 DLL and 119 JSON entries. All 105 program occurrences matched
their compiler records and all 60 support entries recurred in the
corresponding compiler archives. No separate source or license file
was present in those 31 ZIPs.

Windows runs 90 and 92 and their corresponding Linux runs 95 and 97
produced no input listings. Six Windows programs or support archives
survived. The seventh ZIP below is a separate VM download. All seven
downloads matched their original sizes and SHA-256 values. No program
was executed.

| Revision | ARM64 support | x64 support | Notebook | Separate VM Notebook |
| --- | --- | --- | --- | --- |
| `c8d37c87` | 17371929205 | 17372078548 | 17372596389 | — |
| `162a2286` | 17382199950 | 17382094867 | 17382399441 | 17383305993 |

The four support archives contain a starter, guard and message DLL
each. Their import tables and source hashes matched the receipts.
Run 90 used SDK import libraries and `mc.exe` and `rc.exe`. Run 92
used generated imports and the Rust resource link. The guard changed
from ordinal 145 to `MsiSetPropertyW`. The two resource DLLs were
unchanged per architecture. No separate VC runtime appeared.

All three Notebook files reference nine VC and 79 UCRT functions
each. All 35 first-party files, lock and dependency graph agreed
with the records. The three images matched after masking only 737
temporary Cargo path components per file, the COFF timestamp, three
debug timestamps and the CodeView GUID in memory. Keep all original
hashes. The [new native check](../../tools/rust-qa/desktop-consumer/README.md#repeat-the-windows-compiler-check)
applies only to future builds. Review [static startup, tool grants and
runtime distribution](microsoft-operator-e2845a6c.md#windows-test-files)
separately. No product MSI or WiX binding resulted from either failed run.

## Repeat the private comparison

Use Debian 13 x64 with merged `/usr`, Git 2.56.1, GNU coreutils, Bash,
Python 3.13, Info-ZIP, xz and Bubblewrap with network and user namespaces.
Use an LF observer checkout with full local history. Set `records` to
the absolute directory containing the seven original private transfers,
the [two operator ZIPs](candidate-access-e2845a6c.md#private-evidence-archive),
`IFW-ae723beb-access-review.zip` and `IFW-2b5db408-source-readback.zip`.
Keep temporary storage private outside the checkout. The online step
contacts GitHub without credential helpers or checkout files. Use the
verified list of full IDs from the supplement.

```bash
set -euo pipefail
umask 077
proof=$(mktemp -d)
d=$(mktemp -d)
echo "bfc0a97e504ded7642c934990b8a8a1177802394dc222e1bfa3898d254b9aef6  $records/IFW-2b5db408-source-readback.zip" | sha256sum --strict -c -
unzip -q "$records/IFW-2b5db408-source-readback.zip" -d "$proof"
(cd "$proof" && sha256sum --strict -c SHA256SUMS)
unzip -p "$records/IFW-e2845a6c-operator-review.zip" candidate-access.json > "$d/snapshot.json"
unzip -p "$records/IFW-e2845a6c-operator-evidence.zip" worksheet.tsv > "$d/candidate.tsv"
unzip -p "$records/IFW-ae723beb-access-review.zip" worksheet.tsv.xz | xz -dc > "$d/base.tsv"
cp "$proof"/{anonymous,revisions,book.sh} "$d/"
source "$proof/public-repeat.sh"
cmp "$proof/trees.tsv" "$d/trees.tsv"
```

Set `downloads` to a private directory with the seven files above
named `ID.zip`. If a copy is missing and still available, use authorized
read access with GitHub CLI. Preserve existing copies.

```bash
set -C
for id in 17371929205 17372078548 17372596389 17382199950 17382094867 17382399441 17383305993; do
  if [[ ! -e "$downloads/$id.zip" ]]; then
    gh api "repos/VoltKraft/immich-folder-watch/actions/artifacts/$id/zip" > "$downloads/$id.zip"
  fi
done
set +C
```

Disconnect and continue in the same shell. Expect four tests, the
counts 451 later, 311 within, 50 earlier and six missing, and silent
comparisons. The tested downloads used the GitHub connector. The
CLI alternative above was not run.

```bash
qa=tools/rust-qa/prototype/offline
python3.13 -IB "$qa/test_candidate_sources.py"
python3.13 -IB "$qa/candidate_sources.py" "$d/snapshot.json" "$d/trees.tsv" "$records" "$d/clocks.tsv"
cmp "$proof/clocks.tsv" "$d/clocks.tsv"
python3.13 -IB "$proof/cross.py" "$records" "$d/candidate.tsv" > "$d/cross.json"
cmp "$proof/cross.json" "$d/cross.json"
python3.13 -IB "$proof/seven.py" "$downloads" "$d/base.tsv" > "$d/seven.json"
cmp "$proof/seven.json" "$d/seven.json"
```

## Rebuild the historical Notebook sources separately

For this diagnostic use the [verified Cloud inputs](codex-cloud.md)
including the reviewed GUI registry, prepared GUI texts and pinned
Linux x64 compiler. Set `inputs` to the absolute directory holding
[the two cross archives](windows-notebook-e2845a6c.md#reproduce-the-isolated-compile)
named `llvm.tar.xz` and `x86_64.tar.xz`. Allow 4 GiB temporary memory.
The runner creates a new offline namespace per revision. It uses
the original Git archive and the existing reviewed dependency cache.
No original EXE is an input.

```bash
source "$proof/book-repeat.sh"
for rev in 162a2286 c8d37c87; do
  cmp "$proof/build-$rev.log" "$d/build-$rev.log"
done
```

Both LLVM-MinGW builds produced SHA-256
`a62be44c6755dd0390386286eace9438764c465eec3b215c050a0aa192ea7b4e`,
zero VC and 95 UCRT imports. This uses `/registry` and a different
source preparation from the filtered `e2845a6c` trial. Keep that
trial's hash and both original MSVC builds separate. No native launch,
independent recipient acceptance or license clearance was performed.
