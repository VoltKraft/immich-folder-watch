# Early Windows downloads and Microsoft inputs

**All 56 original ZIPs matched their listed sizes and SHA-256 digests.**
These are the [50 programs listed 3–400 seconds before any input
at the same revision and six without a listing](candidate-source-clocks.md).
Keep all 56 operator cases open. The clock describes GitHub metadata.
A recipient might have used a different channel. The check cannot
identify who could download at the time or what they received.

## Contents and source directions

The [reader](../../tools/rust-qa/prototype/offline/early_windows.py)
at `e42291e0` checked 18 preserved originals and 38 additional GitHub
downloads on December 21, 2026. No program was executed. The 32 compiler
ZIPs, 14 support ZIPs and nine Notebook ZIPs contain only programs and
JSON records. None contains a separate project source kit, AGPL text
or notice archive. The worker's `sources.json` records metadata.
The files themselves are still needed.

The remaining ARM64 payload in [run 45](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49176426708)
was listed 24 seconds early. The message DLL, three portable programs
and four records match that run's ARM64 compiler ZIP byte for byte.
All ten inner checksums, the revision and project AGPL text matched.
The third-party ZIP has 1,591 entries, including a 302-package SPDX
document. Its Microsoft ARM64 MSVC crate is marked MIT. Both MIT and
Apache texts match the crate. All three executable conclusions remain
`NOASSERTION` in that historical document.

The [old guide](https://github.com/VoltKraft/immich-folder-watch/blob/b38fec328663985b84575b55d61cb08c5c904332/docs/rust/prototype.md)
links to `candidate-artifacts.md` and `candidate-checks.md` as
siblings. Neither exists in the portable ZIP. The release requirement
link names the commit but does not identify a source download.
[Current directions](prototype.md#find-the-matching-build-inputs)
and [regressions](../../tools/rust-qa/prototype/test_package_guide.py)
already cover detached guides. Preserve the historical bytes.
Record the actual source directions available beside each download
and any later correction separately. Do not assign new directions
to past copies.

## Rights evidence by role

The 55 non-payload originals have 179 program entries. Counting the
four payload copies gives 183 appearances and 79 distinct image hashes.
Keep repeated appearances because their access periods can differ.
The table excludes those four copies. Counts of imports are per image.

| Role | Images | Receipt or dependency evidence | VC / UCRT imports | Names matching the target MSVC import library |
| --- | ---: | --- | ---: | ---: |
| ARM64 editor | 29 | Compiled windows_aarch64_msvc 0.52.6 | 9 / 70 | 284 |
| x64 editor | 3 | Compiled windows_x86_64_msvc 0.52.6 | 9 / 80 | 288 |
| ARM64 worker | 29 | Compiled windows_aarch64_msvc 0.52.6 | 12 / 38 | 208 |
| x64 worker | 3 | Compiled windows-link 0.2.1 and windows-sys 0.61.2 | 12 / 39 | 211 |
| x64 Notebook | 9 | windows_x86_64_msvc 0.52.6 in resolution only | 9 / 79 | 255 |

For each revision the reader checked the relevant Cargo locks,
editor and tray source lists, Notebook first-party inputs, helper
sources and message definitions where present. Worker checks cover
the lock, compiler units and executable digest. The x64 worker lock
contains the import crate, yet no target library unit for it occurs
in those three receipts. Even 211 matching names cannot establish use.
Both reference libraries have 20,551 DLL and function pairs each.
The four checked crates have identical MIT and Apache texts.
These facts support [Microsoft attribution review](microsoft-operator-e2845a6c.md#windows-test-files).
They do not identify retained startup objects. Preserve link maps,
tool terms, runtime provenance and any applicable redistribution grants
for each actual transfer. Do not substitute current LLVM-MinGW product
records for earlier MSVC builds.

Of 46 starters, 42 record SDK libraries. Of 14 guards, ten do.
The other four starters and four guards record generated imports in
runs 92 and 93. For 42 message DLLs the records list `mc.exe`,
`rc.exe` and `rust-lld.exe`. Four list only `rust-lld.exe`.
None imports a DLL. Tool use and redistribution of tool files are
separate questions. Keep SDK and generated library hashes with the
corresponding receipts. The reader does not authenticate the installed
SDK or the signing party.

None of these 56 downloads supplies an MSI or WiX SDK. At the 39
revisions, later workflow link commands refer once to SDK and Util
(run 13), 29 times to the packaged SDK alone and nine times to the
source-built SDK. A command in a workflow cannot prove it ran.
Match the [historical WiX records](wix-operator-e2845a6c.md#historical-util-copies)
to actual access, operator, dates, exemption or coverage and any
separate distribution of modified files. Retain the [two distinct
source obligations](wix-operator-e2845a6c.md#two-different-source-obligations).

## Repeat with private records

Use a Debian 13 x64 observer, Git with the full project history,
Python 3.13, Bash, Info-ZIP, GNU coreutils and four original crates
in `cache`. Use the two target MSVC crates at 0.52.6 and the two
x64 worker crates above. Use an isolated directory and set `records`
to the private evidence directory. Keep downloads outside the checkout.
Use the original GitHub Actions ZIPs in `downloads` named `ID.zip`
without recompression. The GitHub connector supplied the additional
copies. The optional GitHub CLI retrieval below was not run. An
expired or unavailable original remains a gap for that observer.

```bash
set -euo pipefail
umask 077
d=$(mktemp -d)
proof="$records/IFW-e42291e0-early-windows.zip"
echo "2527f5343e6cfb6a6535d0f0a1084067f78f206b939a2bf8b2094a6360b03eb4  $proof" | sha256sum --strict -c -
unzip -q "$proof" -d "$d"
(cd "$d" && sha256sum --strict -c SHA256SUMS)
```

Only for missing files with authorized read access, while available,
use a new temporary file for each response.

```bash
while read -r id; do
  if [[ ! -e "$downloads/$id.zip" ]]; then
    file=$(mktemp "$downloads/transfer.XXXXXXXX")
    gh api "repos/VoltKraft/immich-folder-watch/actions/artifacts/$id/zip" > "$file"
    ln "$file" "$downloads/$id.zip"
  fi
done < "$d/order"
```

Disconnect and run from the observer checkout. Expect eight tests,
56 rows after the header and silent comparisons. The private index
keeps the original seven operator columns empty. Use a separate
working copy of the [operator worksheet](operator-inventory.md) to
record externally supported findings.

```bash
qa=tools/rust-qa/prototype/offline
python3.13 -IB "$qa/test_early_windows.py"
python3.13 -IB "$qa/early_windows.py" "$d/access.json" "$downloads" "$cache" > "$d/verified.json"
cmp "$d/report.json" "$d/verified.json"
python3.13 -IB "$d/index.py" "$records/IFW-e2845a6c-operator-evidence.zip" "$d/verified.json" > "$d/verified.tsv"
cmp "$d/priorities.tsv" "$d/verified.tsv"
wc -l "$d/verified.tsv"
```

## Recheck without a local repository or crate cache in the guest

Use the same extracted evidence directory, a checkout containing
`e42291e0` for exporting the observer tools, merged `/usr`,
Git 2.56.1, curl, tar and Bubblewrap with nested user and network
namespaces. Allow several GiB for disposable files. Review the
scripts first. The outer guest fetches the 39 exact Git commits
without credential helpers and four public crates. The inner guest
has no network and receives the original program bytes through a
pipe. The reader needs both `kit-sources.json` and
`rust/toolchain-inputs.json` at import time. The first attempts
without those observer files failed before comparison.

```bash
source "$d/observer"
cp "$d/report.json" "$d/python3.json"
mkfifo "$d/supply"
(while read -r id; do cat "$downloads/$id.zip"; done < "$d/order") > "$d/supply" &
writer=$!
trap 'kill "$writer" 2>/dev/null || true' EXIT
source "$d/do-public"
wait "$writer"
trap - EXIT
```

The Cloud fed authenticated bytes from memory in the same order.
The file-based feeder above was not run. The two offline checks
with Python 3.12 and 3.13 and the fresh Git and crate comparison
all returned SHA-256
`6d63421223892abac0fb2b1653268664437a17c673f48a6088d6a86ef88f68f9`.
The private report excludes original programs. Preserve authorized
originals separately. No rebuild or rights conclusion follows from
this comparison.

## What the recipient must still demonstrate

Check [source scope and access](source-duties-e2845a6c.md#what-still-needs-to-accompany-the-work)
for the actual channel and period. For a network offer under AGPL
§6(d), verify equivalent access without additional charge, clear
directions next to the object code if another server is used, and
availability for the required period. Record the corresponding
revision, dependency and tool inputs, patches and build and
installation scripts. Record actual corrections separately.
An operator grant for Microsoft tools and a WiX fee exemption
cannot establish that the sources were available.

For the current frozen product use the [three separate x64 trials](source-duties-e2845a6c.md#separate-the-three-x64-trials)
and [private candidate checks](candidate-checks.md). A separate
recipient must record the obtainable inputs, rebuild and change
results, output hashes and discrepancies. For Windows require the
licensed disconnected x64 guest including the native WiX paths.
Keep the [notice experiment](wix-candidate-trial.md) separate.
No native Windows build, independent recipient test, GNOME
acceptance, confirmation of historical delivery or external
clearance was performed here.
