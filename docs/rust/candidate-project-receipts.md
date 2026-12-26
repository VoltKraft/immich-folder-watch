# Verify candidate source downloads and their availability

Keep access and delivery records for actual transfers. The
[external recipient trial](../project.md#external-recipient-test)
was waived. The checks below establish what the preserved ZIPs contain
and what the service listed. They cannot establish who had access,
the terms of a transfer, who built the programs or a right to redistribute
anything. Keep the underlying downloads, account records and reports private.

Check the [standalone Notebook records](notebook-downloads.md)
separately. The [48-file check](#readback-of-all-34-late-linux-program-listings)
extends the initial 27-file comparison to every late Linux program.

## Which copies need attention

The [Linux timing check](../../tools/rust-qa/prototype/offline/linux_source_clocks.py)
uses the original [candidate worksheet](candidate-access-e2845a6c.md#private-operator-worksheet).
It retains the original target and run reference for each download.
Linux runs 34 and 35 shared a revision. The first mixed ARM64 ZIP in
run 1 included inputs and programs together. Count it once.

| Compared against same-commit listings | Linux programs expiring later | Overlapping listings span the period | Own bundled input |
| --- | ---: | ---: | ---: |
| Own target and original run | 475 | 0 | 1 |
| Own target across runs | 470 | 5 | 1 |
| Both Linux targets | 245 | 230 | 1 |
| All Linux and Windows inputs | 34 | 441 | 1 |

No single separate listing covered the whole period of any of the
475 programs. Investigate Linux runs 9, 22, 27, 30, 35, 84–88, 90
and 91 first. Nine x64 portable packages, nine x64 Flatpaks, nine
Notebook builds, three ARM64 portable packages and four ARM64 Flatpaks
were scheduled to outlast every listed input by 1–11 seconds.
The longest differences were for Notebook IDs `17328338480` and
`17333971082`. Compare the [56 early or missing Windows references](candidate-source-clocks.md)
separately. Do not combine source listings into a presumed delivery.

At `e2845a6c`, x64 portable, Flatpak and Notebook expiry followed
input `17382729170` by 4, 6 and 7 seconds. ARM64 portable and Flatpak
followed `17383376663` by 4 and 5 seconds. The Windows input
`17382843106` overlapped both Linux listings, but provides no evidence
of continuous recipient access to Linux build materials or relink tools.

## Readback of all 34 late Linux program listings

**The original contents are now accounted for. Independent access is
still open.** On December 21, 2026 the observer matched all 48 original
ZIPs (2,136,302,662 bytes) against fresh listings and the earlier
operator worksheet. The service reported all 48 as unexpired. These
are 34 programs whose scheduled expiry followed every source listing
for their revision, 13 source ZIPs and the other ARM64 portable archive
needed to check the run 86 Flatpak. None of the binaries was executed.

The [reader](../../tools/rust-qa/prototype/offline/linux_source_receipts.py)
checks the archived source lists against the six SHA-256 lines from
each of 13 successful build jobs. It also checks upload order and
digests, including nine extra Immich report digests from the worksheet.
Those nine reports were not downloaded here. All 13 portable TARs and
13 Flatpak files matched their build and source records. The nine
Notebook executables matched their separate compiler records.
The source checksums omit Notebook. See the [companion files](notebook-downloads.md#what-the-original-transfers-show)
and retain the historical missing-notice cases.

| Linux run | Source ZIPs | Regular paths per kit | Distinct names per kit | Result |
| --- | ---: | ---: | ---: | --- |
| 9, 22, 27, 30, 35 | 5 | 580 | 489 | Five different TAR hashes, same paths and bytes |
| 84 | 1 | 486 | 486 | Three projected archives |
| 85 | 1 | 486 | 486 | Nine projected archives |
| 86–88, 90, 91 | 6 | 486 | 486 | Eleven projected archives, identical TAR |

All acquisition names and contents matched the respective Cargo locks,
GUI and realtime pins and source modifications. Every project pack
restored the matching Git tree. Repacking each of the twelve revisions
from the full observer repository reproduced all 13 pack hashes with
Git 2.56.1. The two targets of run 86 share a commit. Linux runs 34
and 35 also share a commit. Use the actual run 35 downloads here,
including IDs `16680693537`, `16681705150` and `16681336821`. A shared
Git tree cannot substitute for the original download IDs.

### Repeat on a disconnected observer

Use the full branch checkout, Git, Bash, Python 3.12 or 3.13, unzip and
GNU coreutils. Set `records` to the private report and operator evidence
directory. Set `originals` to the 48 authenticated original ZIPs by
listing name with `.zip` appended. Keep originals separately from the
report, which contains selected listing fields, timestamped digest lines,
results and a repacking script. Confirm job IDs and log excerpts
against the service independently. Reserve 2 GiB of temporary space.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
proof="$records/IFW-6540aa21-linux-operator.zip"
echo "2da558646ea830b99f080ae9a58473e949f17aebdd2f3fbbb669e4f16252719d  $proof" | sha256sum --strict -c -
unzip -q "$proof" -d "$area/report"
(cd "$area/report" && sha256sum --strict -c SHA256SUMS)
(cd "$originals" && sha256sum --strict -c "$area/report/originals.sha256")
unzip -p "$records/IFW-e2845a6c-operator-evidence.zip" worksheet.tsv > "$area/worksheet.tsv"
qa=tools/rust-qa/prototype/offline
python3 -IB "$qa/linux_source_receipts.py" "$area/worksheet.tsv" \
    "$area/report/current.json" "$area/report/jobs.json" "$originals" > "$area/receipts.json"
cmp "$area/receipts.json" "$area/report/receipts.json"
python3 -IB "$area/report/repack.py" "$area/receipts.json" > "$area/repack.json"
cmp "$area/repack.json" "$area/report/repack.json"
```

Expect 13 results, SHA-256
`397a573bf949e3dfb9fc68b0695381e0722d730258d9bbd3d3e85df74f50fad3`
for `receipts.json` and twelve matching repacks. Investigate different
compression separately from a tree mismatch. A matching archive today
does not establish who had access in the 1–11 second intervals, what
was delivered or whether relink materials and permissions were available.
Obtain the [operator records](candidate-access-e2845a6c.md#private-operator-worksheet)
for each delivery. Keep `e21ffcf5` and `df6299b1` excluded from acceptance.

### Microsoft and WiX files in these Linux downloads

The thirteen acquisition TARs carry **144 copies of eight distinct
windows-rs 0.52.6 import crates**. Each of the five early kits had two
cache copies per target. Each later kit had one. Across every copy,
the library, Git revision and target path and both the MIT and Apache
license texts matched the [upstream comparison](windows-project-recovery.md#verify-the-microsoft-and-wix-inputs).
Keep the selected terms and credits with any permitted source transfer.
A Windows import crate in a build cache cannot establish a Linux runtime
dependency or rights for Visual Studio, VC startup objects or SDK media.

All twelve project trees referred to the WiX TAR hash. Four Windows
candidate workflow files contained it directly, at `63e61fd1`,
`2f369c87`, `e21ffcf5` and `df6299b1`. None of the twelve trees
contained an identical standalone copy of the four Merge DLLs or
two validation databases from that TAR, a file starting with `MZ`,
the later `wix_net10.py` recipe, or the full WiX license text after
whitespace normalization. This comparison checks tracked files. It
does not inspect every embedded resource, rule out shorter copied
passages or establish compliance for a separate download. Record actual
acquisition and any distribution of modified files under the
[WiX source rules](wix-operator-e2845a6c.md#two-different-source-obligations).
Keep the original candidate files intact.

Continue in the same shell after the checks above. Use the private
`IFW-95cd12f8-windows-recovery.zip` reference in `records` and set
`wix` to the authenticated upstream WiX 6.0.2 source TAR. The script
checks both inputs. Expect a byte-identical result, with
`distributionApproved` still false.

```bash
python3 -IB "$area/report/terms.py" "$area/receipts.json" "$originals" \
    "$records/IFW-95cd12f8-windows-recovery.zip" "$wix" > "$area/terms.json"
cmp "$area/terms.json" "$area/report/terms.json"
```

## Check the contents independently

On December 21, 2026 at 20:01 UTC, the GitHub connector returned
150 listings across 14 runs, all with `expired=false`. The IDs,
names, workflow records, sizes, digests and creation and expiration
times matched the retained listings. The 5,152,370,316 bytes of original
ZIPs in the seven private transfers matched both the listings and the
repository manifests. No recipient download was inferred.

The [project reader](../../tools/rust-qa/prototype/offline/candidate_packs.py)
restored all 21 Git packs separately with the listed revision as the
shallow root. The two Linux targets and the mixed Windows kit agreed on
the actual Git tree for each revision. All three pack byte hashes also
matched within each revision. Pack compression may differ on other hosts.

- For `07e3a7ef`, each Linux acquisition TAR contained 580 regular paths
  with 489 distinct basenames. Copies of the same name had identical
  bytes. The two TAR hashes differed. Their file order and modification
  times differed, while all regular paths and contents agreed. The
  Windows kit had the same 489 distinct names and contents.
- For `0caf8165`, `35097ab0`, `6860e960`, `af03720d`, `c77a5a00`
  and `e2845a6c` the three acquisition sets matched on 486 names
  and contents each. The two Linux input paths and hashes agreed per
  revision. Preserve the [filtered alternatives](source-duties-e2845a6c.md)
  separately from these original downloads.
- All 14 portable TARs, 14 Flatpaks and seven Notebook executables
  matched their Linux source or compiler records. A Notebook compiler
  record is internal to its own ZIP. It is not proof of an independent
  compilation. Keep the [Windows operator evidence](microsoft-operator-e2845a6c.md)
  and [WiX source and tool obligations](wix-operator-e2845a6c.md) separate.
  The corresponding project tree does not include every external SDK
  or establish historical host entitlement.

## Repeat the historical checks offline

Use a private Linux x64 host with Bash, Python 3.12 or 3.13, Git,
GNU coreutils and unzip. Use a full observer checkout on `rewrite/rust`
containing the seven revisions. Set `records` to the directory of the
seven authenticated `IFW-<short revision>-private-qa.zip` files, the
operator evidence ZIP and the report below. The checker reads the
original ZIPs in place. Reserve 2 GiB of temporary space. Disconnect
network access and use a new temporary directory.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
qa=tools/rust-qa/prototype/offline
proof="$records/IFW-18d3aa6f-source-receipts.zip"
echo "78ca21a2dc51967c513c85d194d29bf93dfeb6648d78d886ab188b852d35d369  $proof" | sha256sum --strict -c -
unzip -q "$proof" -d "$area/report"
(cd "$area/report" && sha256sum --strict -c SHA256SUMS)
unzip -p "$records/IFW-e2845a6c-operator-evidence.zip" worksheet.tsv > "$area/worksheet.tsv"
python3 -IB "$qa/linux_source_clocks.py" "$area/worksheet.tsv" "$area/linux.tsv"
cmp "$area/linux.tsv" "$area/report/linux.tsv"
python3 -IB "$area/report/repeat.py" "$records" > "$area/packs.jsonl"
cmp "$area/packs.jsonl" "$area/report/packs.jsonl"
```

Expect Linux TSV SHA-256 `497e6eb7ad3f295326dae62843751722308c7fd483e41b1a2a8009e07e964ca8`
and seven JSON lines with SHA-256
`f7e6f04644f8b3c25486269f6fa3df81888f9a6d2d2437c3dcf0cab050891047`.
Both Python versions reproduced the reports. The private evidence ZIP
contains the listing snapshots, replay reader, project license and reports.
Keep contracts and personal information outside it.

## Verify a new private candidate

For Linux-built Windows installers prepare the [Rust MSI observer](#rust-msi-downloads)
first. For older WiX products prepare the [historical MSI comparison](#check-the-installed-files-against-the-msi).
Use only authorized original downloads and an independently trusted
manifest for the complete product revision. Obtain both
fresh [Actions listings](candidate-access-e2845a6c.md#retention-for-new-candidate-runs)
and verify attempt, source, permissions and available periods separately.
Set `revision` to the full product commit, `archives` to the directory
of original ZIPs, `linux` and `windows` to the listing JSON files.
From the full observer checkout start in a fresh private area.

```bash
set -euo pipefail
umask 077
area=$(mktemp -d)
qa=tools/rust-qa/prototype/offline
manifest_args=()
```

By default the reader uses `docs/rust/candidate-<first eight commit digits>.sha256`
from the observer checkout. If this file exists, leave `manifest_args`
empty. An external file cannot override it.

For the first private import **before that file exists**, obtain the
independently reviewed ASCII manifest and its authenticated SHA-256
through a trusted channel. Require one line per ZIP with its lowercase
SHA-256, two spaces and the exact Actions name followed by `.zip`.
Set `manifest` to that file and `manifest_sha256` to its authenticated
lowercase digest. Computing the digest from the received file alone
cannot establish trust. Supply both options together in the same shell.

```bash
manifest_args=(--manifest "$manifest" --manifest-sha256 "$manifest_sha256")
```

For either route, continue with the same variables. Retain the manifest,
the independent digest evidence, both listings and all three JSON reports.

```bash
python3 -IB "$qa/candidate_receipt.py" "$revision" "$archives" "$linux" "$windows" \
    "${manifest_args[@]}" --require-unexpired --project-report "$area/projects.json" \
    --notebook-report "$area/notebooks.json" > "$area/verified.json"
python3 -IB "$qa/candidate_project.py" restore "$revision" "$area/verified.json" \
    "$archives/windows-project-sources-$revision.zip" "$area/early"
```

For [recipient output comparisons](recipient-outputs.md), retain
`installers.x64.portableSha256` for the inner ZIP and
`installers.x64.payloadSha256` for the original Actions archive.
The Linux x64 source hash map now includes `consumer-compiler.json`
when Notebook records are checked. Authenticate the complete new
report digest. Adding fields to a previously signed report invalidates
its digest.

A new set must have 23 exact names. The original workflow revision
determines which names are required. The Windows prerequisite must
cover all twelve later listings. Each Linux source listing must cover
its own portable package and Flatpak, plus Notebook on x64. Programs
may start in the same recorded second and must expire strictly earlier.
The three Linux JSON reports are excluded from the program comparison.
The optional `--require-unexpired` checks the saved service flags only.
Omit it for an archival readback after expiry. Never treat a stale
snapshot as proof of availability today.

For products containing `060f42a1` verify `windowsBinaries` on
both targets. At `9e158880` the report also requires `windowsKit`.
Compare the original notices, all seven nested program and build
files and the three x64 input hashes using the [Windows source
checks](windows-support-recovery.md). Keep all 23 ZIPs. The standalone
kit import uses records from the complete import and needs access to
the local workflow blob at that product revision.

Starting at `2d29029e` also compare [both cache layouts](regular-base64.md)
to the 486 paths and hashes derived from the authenticated early plan.
Use twelve substitutions until the product contains `kit_fixtures.py`.
Then require [fourteen](regular-fixtures.md) in both Linux TARs and the
Windows x64 kit. The public acquisition list keeps upstream checksums.
Even when the trial digest matches, authenticate all three deliveries.

The new receipt command checks all four packs before printing the
receipt. Both Linux input ZIPs must also reproduce the exact SHA-256
of `candidate/originals.tar` required by the Linux workflow at the
product commit. A missing or ambiguous check in that workflow requires
review. Matching extracted files alone cannot validate a repacked TAR.
For historical sets the additional pack check is requested
with `--project-report`. Across all 78 checked-in historical manifests,
72 matched the original 20 names and five matched the later 22.
The [19-file failed run](candidate-artifacts.md#replacement-build-at-a531bdfd)
remains incomplete. Its x64 Immich report was absent.

For a separate recipient an authenticated single project entry under
`windows-project-sources` in the same JSON format is sufficient for
`restore`. Authenticate the receipt independently of the ZIP. The
import rejects changed size or digest, invalid IDs, duplicate names,
links, unrelated members or mismatched Git contents before exposing the
directory. Set `PROJECT=$area/early` and `REVISION=$revision` for the
[isolated recovery](../../tools/rust-qa/prototype/offline/candidate-project.md)
and [compiler trial](windows-project-recovery.md). Record the real
recipient's results and [native tests](candidate-checks.md) separately.

The 23-file comparison passed on synthetic inputs. The import restored
the real `18d3aa6f` tree from a locally packaged ZIP with a synthetic
receipt. No private hosted 23-file run, recipient account, native
Windows installation or GNOME acceptance was exercised.

## Verify source directions and the Windows kit

Complete the [private import](#verify-a-new-private-candidate) first.
Use its observer checkout, archives, full revision and private area.
For the workflows with `candidate_linux_source.py stage` and
`candidate_binaries.py payload` the following checks run even when
the operator omits `--project-report`. Retain the report for the
recipient. Do not add files to earlier downloads.

- On both Linux targets the [reader](../../tools/rust-qa/prototype/offline/candidate_linux_source.py)
  requires `SOURCE.txt` next to the portable TAR and in the Flatpak
  ZIP. It checks both inner hashes and the Flatpak build record.
  Both texts must reproduce the same source ID, run, ZIP digest and
  project restoration commands. Compare `linuxDirections` with the two
  original listings. Keep the notices inside the programs.
- In both Windows payloads the loose message and process guard DLLs
  now travel with `LICENSE` and their own `SOURCE.txt`. The texts
  identify the early project, installer sources, two DLLs and two
  compiler records. Verify `windowsBinaries.<arch>.payloadTexts`.
  Keep both files with the download and outside the native MSI inputs.
- For mixed x64 kits with the three root attachments, the
  [TAR reader](../../tools/rust-qa/prototype/offline/candidate_windows_kit.py)
  checks `windowsKitContents` before accepting the import. Expect 500
  regular files. These include the 486 reviewed inputs, two pinned
  editable Cargo trees, eight reference files, the project pack,
  directions, replay script and manifest. The reader reconstructs the
  manifest and package record from the checked files, revision and
  other downloads. It also checks TAR headers and padding without
  extracting or running any supplied code. A second TAR, unlisted file
  or changed vendor archive invalidates the import even with new sums.

### Match the Microsoft files in the delivered kit

This comparison covers earlier kits with WiX inputs. For a Linux-built
Rust MSI go to [Rust MSI downloads](#rust-msi-downloads).

Use a disconnected Linux x64 observer with Python 3.13, Git, unzip
and at least 2 GiB free. Use the absolute paths to the eight matching
crates under `downloads`, the original windows-rs TAR under `windows_rs`
and the authorized WiX TAR under `wix` from the
[separate acquisition](windows-project-recovery.md#verify-the-microsoft-and-wix-inputs).
Set `projects_sha256` to the independently authenticated digest of
the complete `projects.json`. Continue in the same shell.

```bash
set -euo pipefail
umask 077
kit="$area/windows-x64-sources.tar"
test ! -e "$kit"
unzip -p "$archives/windows-x64-sources-$revision.zip" windows-x64-sources.tar > "$kit"
python3.13 -IB "$qa/windows/candidate_terms.py" "$revision" "$area/early" \
    "$downloads" "$windows_rs" "$wix" --windows-kit "$kit" \
    --projects "$area/projects.json" --projects-sha256 "$projects_sha256" \
    --import-sources "$area/import-sources.tar" > "$area/kit-terms.json"
sha256sum "$area/kit-terms.json" "$area/import-sources.tar"
```

Expect eight matching `windows_*` 0.52.6 targets in both the registry
and desktop tree. In `kitImports.workerFiles` expect 16 license files
and just `windows_aarch64_msvc-0.52.6/lib/windows.0.52.0.lib`. Across
these three copies that makes 17 library occurrences and 24 pairs of
MIT and Apache texts. Keep both texts. Apply the
[MIT selection](windows-imports-e2845a6c.md) only to the identified
imports. A file in a source delivery does not establish a link into
the worker or a grant for VC startup objects, SDKs or Windows images.
Repeat the [import rebuild](regular-fixtures.md#microsoft-import-sources-and-permissions)
and the [WiX comparisons](recipient-inputs.md) on their own inputs.
Expect `distributionApproved=false`.

For each of the six new source pointers, have an authorized ordinary
recipient open the URL with their own account during the actual
download window. Record the UTC time, permissions, source and binary
IDs, digest, failure or success, any restoration and the time access
ended. Keep evidence private. Check equivalent access at no extra
charge, editable changes and relinking materials throughout the
required period. Preserve an alternative source route if the chosen
delivery requires longer availability. Recheck the
[operator and recipient steps](recovery-9694c2ee.md#outstanding-operator-and-recipient-evidence).
A correct link cannot establish access or repair an earlier omission.

## Verify both MSI downloads and the x64 recipe

### Rust MSI downloads

Use the [current source directions](../../tools/rust-qa/prototype/offline/candidate-project.md)
and a trusted Linux x64 observer with the product's full history.
Use Python 3.13 or later, `msiinfo` and `7z`. During the
[full import](#verify-a-new-private-candidate), workflows invoking
`prototype/msi/linux.py` select the [Rust reader](../../tools/rust-qa/prototype/offline/candidate_rust_msi.py).
Compare each linked download with the matching final ZIP. Both must
contain identical copies of `prototype.msi`, `companion.zip`,
`build.json`, `SOURCE.txt`, `LICENSE` and the five-entry `SHA256SUMS`.
The original payload, project and both stages must belong to one run.
Check the version against the first-parent count. Verify the writer
source hashes against Git. An imported writer digest identifies the
recorded executable. It cannot establish how that executable was built.

At `239ac522` the local test used both actual installer pairs with
synthetic service metadata. It supplied no hosted downloads. Keep
the original early project README intact. Its WiX instructions are
obsolete for this product. Use the [Linux recipe](../../tools/rust-qa/prototype/msi/linux/README.md#verify-the-offline-x64-rebuild)
with `--product 2862` and a separate [writer cache](windows-tooling-review.md#writer-inputs-at-239ac522).
Only 20 of the 43 locked archive hashes occur in the 486 application
inputs. The other 23 include `msi`, `cab` and `cfb`. Preserve the
complete verified cache and its registry index for offline use.
Keep the [native installation](acceptance.md#installed-windows-pair-at-239ac522)
separate from both import and reconstruction.

### Historical WiX downloads

The remaining procedures in this section apply to the earlier WiX
workflow with `candidate_msi_source.py stage`.

For products including `dabdd611` the [Windows workflow](../../.github/workflows/rust-candidate-windows.yaml)
stages `SOURCE.txt` and the committed `LICENSE` next to each MSI before
uploading `windows-linked-<arch>`. It checks them again before inventory.
Each final `private-rust-msi-*` ZIP carries both unchanged, along with
the companion and a seven-entry `SHA256SUMS`. Keep intermediate downloads
even if inventory fails. These files are outside the installer. Preserve
them with the download and verify access separately for an extracted MSI.

Run [the full import](#verify-a-new-private-candidate) from a trusted
full-history observer. At this workflow revision the [reader](../../tools/rust-qa/prototype/offline/candidate_msi_source.py)
checks both architectures even without `--project-report`. Require
identical build, SDK, host, installer, license and directions across
both stages for each architecture. Check the original run ID, source
artifact ID and ZIP hash and independently recompute the first-parent
count. The [project report](../../tools/rust-qa/prototype/offline/candidate_receipt.py)
also records both outer payload digests. Earlier workflows have no
`installers` block. Keep their original readers and controls.

The current reader checks `sdk.json` and `host.json` during staging,
before inventory and during import. Each installer row retains
`sdkReceiptSha256`, `hostSha256` and the separate `sdkSha256` of
the normalized 179-file package. Reimport using the current reader if
any field is absent. The SDK comparison covers both synthetic targets,
compiler files, inputs, modified generator, managed references, native
tools and package identity. The two raw NuGet pack hashes can vary.
The check rejects a fixture in place of its product or an entire SDK
file matching an installed file or action. Byte equality cannot detect
every embedded portion.

The host record must describe the hosted Windows image family, Visual
Studio Enterprise release channel and consistent version fields. Record
image updates separately. A successful comparison establishes neither
who used an account nor an entitlement to operate or transfer the tools.
Check [Microsoft rights](microsoft-operator-e2845a6c.md) and
[WiX coverage](wix-operator-e2845a6c.md#evidence-only-the-operator-can-supply)
for the actual operator and dates.

The observer now regenerates each installer SPDX document from the
committed project, build, installed inventory, guard, portable notices
and application evidence. Require byte equality including license fields,
relationships, external reference and verification code. This check uses
the reported cabinet layout. The import now [compares the original MSI](#check-the-installed-files-against-the-msi)
as well. Keep the independent extraction and
[database comparison](msi-decisions-e2845a6c.md#repeat-the-successor-link-and-database-comparisons).
Both original companions at `e2845a6c` matched on December 22. On each
target both Python versions rejected a substituted package license,
removed file list, missing external reference, changed portable document
and modified application evidence. Preserve the original open conclusions
and record later decisions separately.

### Check the installed files against the MSI

For both the [full import](#verify-a-new-private-candidate) and the
[two-download x64 comparison](#two-download-windows-x64-reconstruction)
use an isolated Linux x64 observer with Git, Python 3.12 or 3.13,
`msiinfo` from msitools and 7-Zip with the Compound and Cab readers.
The control used 7-Zip 25.01. Use a private writable temporary volume
with at least 512 MiB free for this step, separate from the originals.
Keep the checkout and downloads read-only, disable networking and
use a fresh profile. Do not run the MSI or load its embedded DLL.
Check the tool installation first.

```bash
set -euo pipefail
umask 077
command -v msiinfo
formats=$(7z i)
grep -w Compound <<< "$formats"
grep -w Cab <<< "$formats"
```

The [reader](../../tools/rust-qa/prototype/msi/installer_readback.py)
runs automatically on the original final MSI. It requires a matching
product identity, recipe-derived package code and the same guard bytes
as in the payload or local build. The [physical layout check](../../tools/rust-qa/prototype/msi/msi_layout.py)
reconstructs all 22 tables and the summary. The raw cabinet, summary
and action stream must match between 7-Zip and msitools. The MSI's
12 installed files and one embedded guard are the 13 package members.
Keep the accompanying project sources separate.

- The four originals below have the same 20 fixed table digests.
  Only the version and product code are replaced with markers when
  comparing the 234 string IDs to each architecture's reference.
  A change in table selection, actions or wording requires a fresh
  comparison with the original authoring and the WiX generator.
- For `File`, check the original file selection and compare sizes to the
  actual cabinet. For `MsiFileHash`, recompute the four Windows Installer
  compatibility fields per member. Verify SHA-256 separately against the
  build. Compare complete inventory entries including the installation
  directory, cabinet ID, byte count and SPDX SHA-1. Check all embedded
  action fields including the registered entry point and source hashes.
- In the new report require `installers.<arch>.container` with
  `streams=27`, `tables=22`, `cabinetFiles=12` and SHA-256 values for
  the layout report, cabinet and guard. Keep the original MSI hash too.
  Use the original input ZIPs to regenerate a missing comparison.
  Inert placeholders used in earlier recipe tests cannot pass this step.

**Historical control.** Set `transfer` to the directory containing both
authenticated private QA ZIPs. From the full trusted observer checkout
run the following block offline. It reads only the corresponding payload
and final installer ZIPs from each transfer. The older downloads predate
the early project route. Keep their separate license assessments.

```bash
set -euo pipefail
umask 077
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_NO_REPLACE_OBJECTS=1
python3.13 -IB - "$transfer" <<'PY'
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile
sys.path.insert(0, str(Path('tools/rust-qa/prototype/offline').resolve()))
import candidate_msi_source as reader
with reader.spdx_modules():
    from archive_rights import original
for revision in ('6860e9607a6d1a4e52ca5ead4f8699ad35b927c0', 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'):
    ref = revision[:8]
    bundle = Path(sys.argv[1]) / f'IFW-{ref}-private-qa.zip'
    lines = Path(f'docs/rust/candidate-{ref}.sha256').read_text().splitlines()
    pins = {name: sha for sha, name in (line.split() for line in lines)}
    for arch, label in reader.LABELS.items():
        with ZipFile(BytesIO(original(bundle, f'windows-payload-{arch}-{revision}.zip', pins))) as payload:
            guard = payload.read('process-guard/process-guard.dll')
            portable = payload.read(f'immich-folder-watch-windows-{arch}.zip')
        with ZipFile(BytesIO(original(bundle, f'private-rust-msi-{label}-{revision}.zip', pins))) as final:
            facts = json.loads(final.read('build.json'), object_pairs_hook=reader.unique)
            reader.require((facts['architecture'], facts['revision']) == (arch, revision), 'Different installer')
            with ZipFile(BytesIO(final.read('companion.zip'))) as companion:
                report = json.loads(companion.read('inventory.json'), object_pairs_hook=reader.unique)
                if ref == 'e2845a6c':
                    checked = reader.check_companion(companion, facts, guard, portable)
                    reader.require(checked == report, 'Different companion')
            result = reader.readback(final.read('prototype.msi'), facts, report, guard)
        print(ref, arch, json.dumps(result, sort_keys=True))
PY
```

On December 22 the four results matched under Python 3.12 and 3.13.
At `e2845a6c` altering just the reported size of the notice ZIP or the
guard entry point passed the previous companion comparison. Both targets
rejected both changes with the physical check. This establishes which
bytes and actions the original packages contain. A new private build,
native installation, independent recipient comparison and evidence of
actual permissions and delivery remain **pending**.

### Match the installer sources to Git

Both [import routes](#check-the-installed-files-against-the-msi)
compare the guard source, guard builder and message definition from
the companion with Git blobs at the authenticated product commit.
Check the two MSI builders and the generator for named imports against
that same tree. The [reader](../../tools/rust-qa/prototype/offline/candidate_msi_source.py)
also checks the starter compiler record inside the portable ZIP with
the guard and event tool records. A Windows SDK or VC version claim
in the current event record requires investigation. A six-field
inventory must match the producer encoding and regenerated license
evidence. Keep later licensing decisions outside the original inventory.

The historical command above applies this extra comparison only to
`e2845a6c`. Its predecessor `6860e960` used SDK import libraries and
a different message compiler. Preserve its [separate Microsoft review](microsoft-operator-e2845a6c.md).
Both architectures at `e2845a6c` matched the six committed inputs
on December 22. The same comparison succeeded against an isolated
one-commit pack with build number 2526. Adding either
`distributionApproved=true` or `licenseConcluded=MIT` to the inventory
failed on both targets. No original archive was changed.

For source delivery keep the entire project pack. Besides the six
compared paths it supplies the message compiler, Windows code generation,
import readers and Rust toolchain manifest. Check the
[Microsoft input rights](microsoft-operator-e2845a6c.md#hosted-use-and-local-reproduction)
for every tool or runtime copy and retain the
[modified generator and notices](wix-operator-e2845a6c.md#two-different-source-obligations).
An import comparison cannot establish those rights or replace a
[working source route](source-duties-e2845a6c.md#check-the-route-available-to-the-recipient).

### Check the WiX source directions

With format 2 or 3 in the committed producer, both installer
stages on both targets must identify the WiX revision, recipes, modified
generator, complete MS-RL and the separate MIT text for SimpleJson.
The reader checks the 52-file recipe list and the additional source
preparation script against the product tree. Format 3 adds the
[two-download procedure](#two-download-windows-x64-reconstruction)
to x64. The reader retains format 2 for `56dae546`. Five earlier producers keep
their original directions. Never retrofit a downloaded ZIP.

In a clean guest run the [Git acquisition and disconnected text preparation](wix-candidate-rebuild.md#prepare-a-clean-project-and-editable-sources)
using the project from this same download. Set `linked` and `final` to
the verified intermediate and final ZIPs for one architecture. From the
same shell, after reconstructing `texts`, run this once per pair.

```bash
set -euo pipefail
python3 -IB - "$linked" "$final" "$texts" <<'PY'
import hashlib, json, pathlib, sys, zipfile
root = pathlib.Path(sys.argv[3])
sys.path.insert(0, str(pathlib.Path('tools/rust-qa/prototype/msi').resolve()))
import wix_candidate_sources
wix_candidate_sources.verify(root)
generator = 'adapted/src/wix/WixToolset.Core.WindowsInstaller/Bind/GenerateDatabaseCommand.cs'
pins = {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
        for name in ('SHA256SUMS', 'LICENSE.TXT', generator)}
for path in sys.argv[1:3]:
    with zipfile.ZipFile(path) as download:
        directions = download.read('SOURCE.txt').decode().splitlines()
        binder = json.loads(download.read('build.json'))['sourceBinder']
    for name, value in pins.items():
        key = 'tools/rust-qa/prototype/msi/WiX-6.0.2-LICENSE.txt' if name == 'LICENSE.TXT' else name
        if directions.count(f'SHA-256 {value}  {key}') != 1:
            raise ValueError('Check the supplied source for ' + name)
    if binder['generatorSha256'] != pins[generator]:
        raise ValueError('Different generator in installer build')
print('Both stages match the checked source selection')
PY
```

An anonymous December 22 control recovered 1,028 paths from 1,025 Git
blobs. Offline preparation verified 396 DTF messages, the edited
generator and all 1,033 texts including the full MS-RL. The two
`LICENSE.TXT` files serve different purposes. Keep the upstream WiX
license in the selection and the dotnet/standard MIT permission with
SimpleJson. Keep the corrected XML credit separate from the serialized
SDK configuration.

**Not run** against two actual new MSI downloads. Require an independent
recipient to demonstrate access using the same download rights. Preserve
each location, date, exact source and any remedy. The early project
contains recipes and the MS-RL. It does not contain the WiX tree.
Follow [both source obligations](wix-operator-e2845a6c.md#two-different-source-obligations)
for any authorized transfer. The MS-RL condition depends on the code
in each file. Merely running the compiler does not demonstrate that
an installer contains WiX code.

### Two-download Windows x64 reconstruction

**Pending with real new downloads and an independent recipient.** An
ordinary recipient can compare the x64 installer recipe without the
producer's reports, intermediate payloads, support ZIP or compiler kit.
The operator still needs the [full import](#verify-a-new-private-candidate)
for all four targets. Keep the two procedures and reports separate.

1. Use your own authorized account and empty profile. Authenticate the
   product commit, Windows workflow and attempt, and the complete raw
   13-entry Windows listing through an independent channel. Record
   its SHA-256, download times, permissions, failures and any replacement
   route privately. Keep both original ZIPs under their exact names,
   `windows-project-sources-<revision>.zip` and
   `private-rust-msi-x64-<revision>.zip`. Compare the directions beside
   the MSI with the available downloads while access is live. The reader
   accepts preserved expired records for forensic comparisons.
2. Prepare [msiinfo and 7-Zip](#check-the-installed-files-against-the-msi).
   On Linux x64 use Git, Bash, Python 3.13 and a trusted observer
   containing the product commit. With full history leave
   `first_parent_count` unset. For a trusted one-commit checkout of
   the product, authenticate the first-parent count separately.
   First [restore the early ZIP](#check-the-retrieved-installer-sources)
   and prepare the sources. Use a separate clean product tree
   from that authenticated commit to [build the portable ZIP](recipient-outputs.md#reassemble-windows-x64-on-linux)
   with `extra=()` and [both support DLLs](recipient-outputs.md#rebuild-the-two-installer-dlls).
   Obtain pinned dependencies independently. Retain the build reports.
   Run the comparison disconnected in the observer root. Set `revision`
   to the full product commit, `windows` to the listing path,
   `listing_sha256` to its separately trusted lowercase digest,
   `archives` to the two-ZIP directory and `work` to the build area.

**Before the one-commit run**, obtain the full commit and count
from an independently trusted full history. On that separate machine
confirm `git --no-replace-objects rev-parse --is-shallow-repository`
prints `false` and run
`git --no-replace-objects rev-list --first-parent --count "$revision"`.
Transfer the pair through an authenticated channel. Set
`first_parent_count` to that decimal number in the recipient shell.
Never derive this input from the MSI, its directions or the depth-one
history. If unavailable, use the full-history procedure. In the
one-commit checkout require `HEAD` to match the full product revision.
The limited report records `firstParentCount` and
`historyCountVerified=false` for an external value. Expect `true`
only when the observer counted the full history itself. The regular
producer and full import still require history.

```bash
set -euo pipefail
umask 077
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_NO_REPLACE_OBJECTS=1
area=$(mktemp -d)
qa=tools/rust-qa/prototype/offline
extra=()
if [[ $(git --no-replace-objects rev-parse --is-shallow-repository) == true ]]; then
    extra=(--first-parent-count "${first_parent_count:?authenticate the count separately}")
fi
python3.13 -IB "$qa/recipient_installer.py" "$revision" "$windows" "$archives" \
    "$work/out/local-inputs" "$area/x64" --listing-sha256 "$listing_sha256" "${extra[@]}" > "$area/report.sha256"
(cd "$area/x64" && sha256sum --strict -c ../report.sha256 && sha256sum project.pack build.json)
cp -R "$work/out/local-inputs" "$area/x64/"
```

The [reader](../../tools/rust-qa/prototype/offline/recipient_installer.py)
verifies the listing identities, order and expiry bounds for the two
downloads, restores the six project files, checks the committed license,
build number, SDK, host and source references and regenerates the installer
SPDX using the locally built portable ZIP and guard. Before issuing
the report it requires exactly that ZIP, both locally built DLLs and
both matching compiler records. Preserve the report digest separately.
Expect `scope=windows-x64-installer-only` and
`fullCandidateVerified=false`. No intermediate ZIP hash is implied.

3. [Compare the actual source inputs](#check-the-retrieved-installer-sources)
   with this report. Take a fresh copy of `$area/x64` to a disconnected guest. Authenticate
   the revision and report digest separately. Follow the
   [single-commit recipe](#offline-x64-comparison) and then the
   [licensed Windows procedure](#disconnected-windows-x64-binding)
   using **installer-inputs.json** in every place those commands read
   `projects.json`. Always select `--local-inputs`. Require all five local
   hashes, the version and package code. The native run must also match
   both MSI links to the original. For the [returned record](recipient-outputs.md#verify-the-returned-windows-binding)
   use the same limited report and omit Linux options. Expect
   `allFiveFilesMatched=false` for this Windows-only comparison.
4. Document actual [source provision](source-duties-e2845a6c.md#check-the-route-available-to-the-recipient),
   including all required editable inputs and tools, and [WiX materials](wix-operator-e2845a6c.md#two-different-source-obligations)
   separately. The two ZIPs alone omit dependencies and the edited SDK
   source tree. Check the complete MS-RL and retained notices for supplied
   WiX code. Keep Microsoft tools on authorized systems. Review each
   [host and runtime grant](microsoft-operator-e2845a6c.md#hosted-use-and-local-reproduction)
   before a transfer. A matching recipe cannot establish access, operator
   coverage, distribution permission or the identity of the builder.

**Earlier December 22 control before physical comparison.** Two synthetic Actions ZIPs for `440cff1e`
used the actual six project files, rebuilt portable and support files,
historical SDK and host records, synthetic cabinet IDs, an inert MSI
placeholder and a synthetic listing. Python 3.12 and 3.13 returned
identical reports. A clean one-commit checkout matched all five local
inputs, version `0.2.2740` and the package code offline. No Windows
binding, installation, new private candidate or third-party trial ran.

### Check the retrieved installer sources

For the [x64 recipe](#two-download-windows-x64-reconstruction), use the
[offline source reader](../../tools/rust-qa/prototype/offline/recipient_installer_sources.py)
in the trusted observer containing the product commit. It can restore the project before
the portable build. Keep its six files separate from the three-file
installer handoff. Obtain the complete authenticated listing and revision
as described above. Set absolute paths and reserve at least 2 GiB of
private scratch space for reconstruction, plus space for toolchains,
the clean builds and source acquisition.

**Before compiling**, from the observer root run the following with a
fresh destination. This step reads only the early ZIP and listing.
Verify the original digest independently, including the run attempt.

```bash
set -euo pipefail
umask 077
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_NO_REPLACE_OBJECTS=1
evidence=$(mktemp -d)
PROJECT=$evidence/early
REVISION=$revision
reader=tools/rust-qa/prototype/offline/recipient_installer_sources.py
python3.13 -IB "$reader" restore "$revision" "$windows" "$archives" "$PROJECT" \
    --listing-sha256 "$listing_sha256"
(cd "$PROJECT" && sha256sum --strict -c SHA256SUMS)
```

Keep the observer variables in this shell. In separate clean guests,
with no producer cache, prepare the following inputs. Use different
working directories for each procedure and preserve the original outputs.

- Follow the [single-commit restoration](../../tools/rust-qa/prototype/offline/candidate-project.md#restore-one-project-tree)
  using this `PROJECT` and `REVISION`. Keep the acquired `downloads`
  directory with the 485 public files and tracked patch.
- Obtain the [Microsoft selection and independent rebuild](recipient-inputs.md#microsoft-sources-from-git).
  Run the generator without access to the original libraries or crate
  cache. Preserve the unmodified `sources.tar` and `rebuilt.json`.
- Obtain the [editable WiX selection](wix-candidate-rebuild.md#prepare-a-clean-project-and-editable-sources).
  Keep the separate dotnet/standard `LICENSE.TXT` beside the `texts`
  directory under a common private path. Verify an unedited copy before
  testing changes. Do not include an SDK or operator TAR.

**After preparing the two-download report**, return to the observer and
disconnect networking. Set `handoff` to the x64 directory with the
original `installer-inputs.json`, `project.pack` and `build.json`.
Set `report_sha256` independently. Set `downloads`, `sources_tar`,
`rebuilt_json` and `wix_area` to the four inputs above. Retain build
logs independently of the output. Only accept a successful exit.

```bash
set -euo pipefail
umask 077
test ! -e "$evidence/sources.json"
python3.13 -IB "$reader" verify "$revision" "$PROJECT" "$downloads" \
    "$sources_tar" "$rebuilt_json" "$wix_area" "$handoff" \
    --report-sha256 "$report_sha256" > "$evidence/sources.json"
sha256sum "$evidence/sources.json"
```

| Comparison | Required result |
| --- | --- |
| Project | Same commit, tree, project pack, installer report, build receipt and expected MSI. All 486 inputs reconstruct the reduced TAR after 14 changes. |
| Microsoft | 399 selected source files and the generated manifest. The three GNU LLVM libraries and both license texts match the respective crates. Compare the 20,551 signatures with the separate regeneration log. |
| WiX | 1,028 upstream texts, three adaptations, README and SimpleJson notice. Check all 396 DTF messages, generator, expanded properties, original and serialized configuration, credited XML, full MS-RL, OSMF terms and separate MIT text. |

The [WiX comparison](../../tools/rust-qa/prototype/msi/recipient_wix_texts.py)
replays the edits from the originals. It records separate configuration
hashes because serialization drops the upstream XML credit. Review
the omission before any SDK transfer. The Microsoft check reads a
known rebuild record and compares its library digests to the actual
archives. That record alone cannot establish that the recipient ran
the generator. The five verification and approval flags stay false.
Check the remaining tools, headers, libraries, relink files, installation
instructions and permissions separately. Keep a dated record of actual
access problems and their resolution. Do not distribute the cache.

**December 22 rehearsal.** The observer based on `b2043076` restored
the synthetic `440cff1e` project ZIP and matched all six files against
fresh anonymous Git recovery. A separate disconnected guest regenerated
the three import libraries from the Git selection. Both Python versions
produced the same comparison SHA-256
`ef27611bd9759313c7da599b5a33ad7c269ea3dc8f7d5d1333a98467f3b67be4`.
This used the earlier locally assembled portable ZIP, regenerated support
files and an inert MSI placeholder. A new private product, licensed
Windows binding, independent recipient and proof of delivery remain
**unverified**.

### Check the x64 recipe

On the Linux observer, continue in the same shell after a successful
import. For the independent x64 build provide the verified project pack,
project report and final `build.json`. Retain the original outer
payload ZIP on the observer for a separate download check. Compare
every digest and authenticate the revision and report SHA-256
separately to the recipient.

```bash
handoff=$area/recipe
mkdir "$handoff"
cp "$area/early/project.pack" "$area/projects.json" "$handoff/"
unzip -p "$archives/private-rust-msi-x64-$revision.zip" build.json > "$handoff/build.json"
(cd "$handoff" && sha256sum project.pack projects.json build.json)
git --no-replace-objects rev-list --first-parent --count "$revision"
```

This subset tests the recipe. A recipient also needs the actual MSI,
complete corresponding sources and independent tools for a full trial.
Repeat the [application builds](windows-project-recovery.md#rebuild-two-windows-x64-applications)
and compare each inner program against the verified payload. Check
both stages' `SOURCE.txt` using the recipient account while programs
are available. Keep originals and the separately generated files apart.

### Offline x64 comparison

**New product and Windows binding not run.** On a clean disposable
Linux x64 guest with Git and Python 3.13, disconnect networking.
Start in the three-file directory. Add the independently prepared
[local-inputs directory](recipient-outputs.md#rebuild-the-two-installer-dlls)
beside the three files. Set `revision` and `report_sha256`
from the independent channel, using full lowercase hex values.
Verify the pack before executing restored code.

```bash
set -euo pipefail
umask 077
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
[[ $revision =~ ^[a-f0-9]{40}$ && $report_sha256 =~ ^[a-f0-9]{64}$ ]]
printf '%s  projects.json\n' "$report_sha256" | sha256sum --strict -c -
python3.13 -IB - "$revision" <<'PY'
import hashlib, json, pathlib, sys
data = json.loads(pathlib.Path('projects.json').read_bytes())
pin = data['sources']['windows-project-sources']['sha256']['project.pack']
with open('project.pack', 'rb') as f:
    if data['revision'] != sys.argv[1] or hashlib.file_digest(f, 'sha256').hexdigest() != pin:
        raise SystemExit('Different product or pack')
PY
mkdir recipe
git init -q --template= recipe
cd recipe
printf '%s\n' "$revision" > .git/shallow
git index-pack --stdin < ../project.pack
git -c core.autocrlf=false checkout -q --detach "$revision"
git fsck --full --no-dangling
python3.13 -IB tools/rust-qa/prototype/msi/recipient_candidate.py "$revision" \
    ../projects.json ../local-inputs ../build.json --report-sha256 "$report_sha256" \
    --local-inputs > ../recipe.json
```

Expect `recipeMatched=true`, `usedLocalInputs=true`, five SHA-256
values in `localInputs`, `rebuilt=false` and the verified version,
tree, package code and installer expectation. The [version provider](../../tools/rust-qa/prototype/msi/recipient_candidate.py)
uses only the separately checked build number in place of Git history.
It recalculates product and package identifiers with the unchanged
builder and normalizes Windows XML through the existing recipe reader.

For a separate control against the original download, use the same
command with the verified `windows-payload-x64-<revision>.zip` path
in place of `../local-inputs` and omit `--local-inputs`. Choose a
different report path. Expect `usedLocalInputs=false` and the original
outer ZIP hash. Keep the two results distinct.

### Disconnected Windows x64 binding

**Not run.** Use a fresh copy of the three files and the locally
rebuilt `local-inputs` directory on short local NTFS
paths, an authorized x64 Windows VM, Git, 64-bit Python 3.13 and
PowerShell 7.4 or newer. Disable all guest adapters. Prepare [native
Rust](windows-recipient-e2845a6c.md#prepare-native-rust-from-two-public-files)
and the [matching 179-file SDK](wix-candidate-rebuild.md#native-comparison-still-required)
from the current candidate. Keep the diagnostic SDK separate.
Use the [verified host session](wix-vs-inputs.md#windows-guest)
without a developer prompt and allow space for a second Rust tree.
With the current reader keep the [matching subset report](recipient-inputs.md#wix-subset-and-build-record)
and the native `--save-private` output on the same VM. Match the
project pack against the verified `projects.json` and retain the
effective subset hash separately from the producer reference.
Set `$subsetSha256` to the separately verified lowercase `sourceSha256`
from the effective WiX subset receipt. Set `$rust` to the verified Rust root
and `$sdk` to the absolute path
to `private.nupkg`. Keep `$pair`, `$subset` and `$native` from
the native comparison. Pass the original `native.json`, never a summary
or reformatted copy. From the handoff directory set `$revision` and
`$reportSha256` independently as above. Use an isolated profile.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
if ($revision -cnotmatch '^[a-f0-9]{40}$' -or $reportSha256 -cnotmatch '^[a-f0-9]{64}$') { throw 'Missing pins' }
if ((Get-FileHash projects.json).Hash -ne $reportSha256) { throw 'Different report' }
$data = Get-Content projects.json -Raw | ConvertFrom-Json
$pack = $data.sources.'windows-project-sources'.sha256.'project.pack'
if ($data.revision -ne $revision -or (Get-FileHash project.pack).Hash -ne $pack) { throw 'Wrong project' }
if ((Get-FileHash $sdk).Hash -ne '2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0') { throw 'Different SDK' }
New-Item -ItemType Directory native | Out-Null
git init -q --template= native
Set-Location native
Set-Content .git/shallow -Value ($revision + "`n") -NoNewline -Encoding ascii
cmd.exe /d /c 'git index-pack --stdin < ..\project.pack'
git -c core.autocrlf=false -c core.longpaths=true checkout -q --detach $revision
git fsck --full --no-dangling
py -3.13 -IB tools/rust-qa/prototype/msi/recipient_candidate.py $revision `
    ../projects.json ../local-inputs ../build.json --local-inputs --report-sha256 $reportSha256 `
    --rebuild $rust $sdk ../linked --wix $pair $subset $native
$bound = Get-Content ../linked/recipient.json -Raw | ConvertFrom-Json
$match = $bound.wixComparison
$inputs = @('immich-folder-watch-windows-x64.zip', 'message-resource/ImmichFolderWatchMessages.dll',
            'process-guard/process-guard.dll', 'process-guard/compiler.json', 'message-resource/compiler.json')
if (@($bound.localInputs.PSObject.Properties).Count -ne $inputs.Count) { throw 'Wrong input count' }
foreach ($name in $inputs) {
    if ($bound.localInputs.$name -ne (Get-FileHash -LiteralPath "../local-inputs/$name").Hash) {
        throw "Different local input $name"
    }
}
if ($bound.rebuilt -isnot [bool] -or !$bound.rebuilt -or
    $bound.recipeMatched -isnot [bool] -or !$bound.recipeMatched -or
    $bound.usedLocalInputs -isnot [bool] -or !$bound.usedLocalInputs -or
    $match.sdkBuilt -isnot [bool] -or !$match.sdkBuilt -or
    $subsetSha256 -cnotmatch '^[a-f0-9]{64}$' -or $match.sourceSha256 -cne $subsetSha256 -or
    $bound.localInputs.'immich-folder-watch-windows-x64.zip' -ne $data.installers.x64.portableSha256 -or
    $bound.reportSha256 -ne $reportSha256 -or $bound.tree -ne $data.tree -or
    $match.projectPackSha256 -ne $pack -or $match.comparisonMode -ne 'native' -or
    $match.verifiedSdkSha256 -ne (Get-FileHash $sdk).Hash -or
    $match.comparisonSha256 -ne (Get-FileHash $native).Hash) { throw 'Different binding record' }
if ((Get-FileHash ../linked/prototype.msi).Hash -ne $data.installers.x64.msiSha256) { throw 'Different MSI' }
if ((Get-FileHash ../linked/build.json).Hash -ne $data.installers.x64.buildSha256) { throw 'Different build' }
Get-FileHash ../linked/prototype.msi, ../linked/build.json, ../linked/recipient.json | Format-List Path, Hash
```

Record the SHA-256 of `recipient.json` separately for the
[return comparison](recipient-outputs.md#verify-the-returned-windows-binding).
Require `rebuilt=true`, two matching links and exact receipt and MSI
hashes. The reader repeats the source and SDK comparison before linking.
It writes `recipient.json` separately from compiler output after checking
both files. Its nested WiX report describes the SDK stage only. The
outer `rebuilt` field covers the two MSI links. With `--local-inputs`
the binder receives the locally assembled portable ZIP. It recompiles
the guard and uses the freshly linked native message DLL after a byte
comparison. It retains the verified producer-format compiler metadata
because the path and line endings affect the package identifier.
Keep the [application build logs](windows-project-recovery.md#rebuild-two-windows-x64-applications)
and install tests separately. Matching bytes alone cannot identify the builder.
Retain the output, warnings, failures and original downloaded
MSI hash privately. The comparison never installs the MSI. Run the
[separate acceptance tests](candidate-checks.md) on fresh snapshots.
