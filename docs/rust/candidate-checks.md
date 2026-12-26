# Private x64 candidate checks

For new Windows candidates follow the [Linux MSI build and independent
verification](../../tools/rust-qa/prototype/msi/linux/README.md).
Keep the two original package generations and check each receipt
against its own Git revision before the local upgrade test. The
following WiX and MSVC instructions apply only to historical builds.

For [239ac522](acceptance.md#package-checks-at-239ac522), use the
0.2.2862 selection for the Linux replay. Use a fresh disconnected x64
guest for the [clean installation](../../tools/rust-qa/windows-local/desktop-connection/README.md#install-the-successor-on-a-clean-system).
Keep the [restart](../../tools/rust-qa/windows-local/desktop-connection/README.md#restart-after-an-upgrade),
standalone 0.1.4 and WPF trials separate. The [Windows Core worker](../../tools/rust-qa/windows-local/core-worker/README.md)
can use private tmpfs staging and an encrypted disposable system disk.
Check every job's exit and the shutdown evidence, including interrupted
attempts. A successful disc preflight qualifies only the inputs.

## Historical Windows inputs

Before rebuilding the private WiX SDK, [verify the nine retained files](wix-candidate-rebuild.md#verify-the-retained-windows-notices).
Keep Microsoft tool authorization and notice comparisons separate.

Before import [check the MSI reader prerequisites](candidate-project-receipts.md#check-the-installed-files-against-the-msi).
Require 12 cabinet files and one embedded action from each actual
installer. [Match the sources to Git](candidate-project-receipts.md#match-the-installer-sources-to-git)
and retain all five local inputs for the offline comparison.
Keep installation and source delivery checks separate.

The [external recipient trial is waived](../project.md#external-recipient-test).
Start the Windows reconstruction by [restoring the early project ZIP](candidate-project-receipts.md#check-the-retrieved-installer-sources).
After the build, compare the actual Microsoft, WiX and project inputs
against that same pack and the x64 recipe.

Use the [two original x64 downloads](candidate-project-receipts.md#two-download-windows-x64-reconstruction)
for the separate offline comparison. Repeat the [Notebook startup comparison](notebook-downloads.md#check-native-notebook-startup-objects)
on the licensed Windows VM. Neither replaces the full operator import.

Keep [0e273981](local-0e273981.md#incomplete-owner-inventory) and
[98cc6afe](local-98cc6afe.md#overlapping-batch-failures) as failed controls.
Repeat the [incomplete inventory checks](../../tools/rust-qa/prototype/upload_new_incomplete_owner.py)
in both source orders and the [12 batch cases](../../tools/rust-qa/prototype/upload_batch_overlap.py)
on the rebuilt pair. Select that revision's local
receipts for the [live menu](../../tools/rust-qa/prototype/flatpak/menu-guest/README.md#private-x64-packages)
and [login](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#private-x64-packages)
tests. Use the x64 ZIP from the same commit for the
[Windows trials](../../tools/rust-qa/windows-local/desktop-connection/README.md#additional-offline-and-immich-tests-from-a-cold-snapshot).
Follow the [new product requirements](recovery-9694c2ee.md) and
[open comparisons](acceptance.md#local-parity-at-0e273981).
Retain [107e3955](local-20c5c34d.md#checks-at-107e3955) and
[38ed921d](local-38ed921d.md) as earlier controls. Check the four
[mapping trials](../../tools/rust-qa/prototype/upload_new_mapping_edits.py)
on both x64 workers, including the live retry without a restart.
Keep revision-specific commands and digests below with their original
controls. Use observer `d4606e35` or a
reviewed descendant for the [regular source and notice checks](regular-fixtures.md).
Record the observer and product commits separately. Compare the
[eight imports and three regenerated GNU LLVM archives](regular-fixtures.md#microsoft-import-sources-and-permissions)
before reviewing the Windows link records.
Verify the [complete private downloads](candidate-project-receipts.md#verify-a-new-private-candidate)
and both source archive pins first. Use the [Debian trial](linux-recovery-9694c2ee.md)
for comparison only. The standalone [MSVC desktop](../../tools/rust-qa/prototype/offline/desktop-gui.md)
and [Notebook](notebook-downloads.md#separate-windows-x64-gui-download)
have their own download checks. No native results are inferred from them.

Verify the [MSI directions](candidate-project-receipts.md#check-the-wix-source-directions)
on both downloads. Compare the [three files](msi-decisions-e2845a6c.md#recheck-the-three-payload-files-before-a-new-msi-decision)
with each authenticated inner portable ZIP. Preserve the controls and
actual recipient outputs separately. Verify each new cabinet, embedded
action and package decision against its own product hash.

Check the [Notebook import report](notebook-downloads.md#what-to-verify-on-a-new-private-run)
before testing on Windows. Verify the actual installed runtime, startup
files and module loads on the licensed x64 guest. Do not copy a
runtime from a build host. Preserve historical test archives for
[operator review](operator-inventory.md#later-windows-assessment-jobs)
without executing them.

Test [standalone Linux recovery](regular-fixtures.md#standalone-linux-source-download)
without either program and check [the five embedded fonts](../../tools/rust-qa/prototype/offline/package-fonts.md#new-private-imports)
from the authenticated import. After native binding [verify the
returned report](recipient-outputs.md#verify-the-returned-windows-binding)
against all five local files. Keep SDK bytes on the authorized VM.

For current packages [verify the six source pointers and complete x64 kit](candidate-project-receipts.md#verify-source-directions-and-the-windows-kit)
before extracting any program. Check `linuxDirections` for both Linux
architectures, `payloadTexts` in both Windows compiler results and
`windowsKitContents.files=500`. Require a separate access log from
a recipient and a comparison of the delivered Microsoft imports.

For the recipient MSI use [the five local files](recipient-outputs.md#rebuild-the-two-installer-dlls)
with `--local-inputs`. Check `usedLocalInputs=true` separately from
`rebuilt=true`. The former identifies the inputs and the latter records
the native links. Keep the original ZIP for the operator checks.

[Compare all five x64 outputs](recipient-outputs.md) against the
same verified import. Keep compiler, link and package records distinct.
The cross-linked starter uses reconstructed Windows metadata.
It cannot serve as the native compiler record.

From `13cff805` require the [complete comparison](recipient-inputs.md#complete-comparison-at-13cff805)
and `--wix` alongside `--rebuild`. Keep the unmodified native report,
original SDK hash, both product hashes and separate `recipient.json`.
A managed comparison cannot qualify the native product.

For products from `8d59f015` test the [source-only Git acquisitions](recipient-inputs.md)
without the operator archives. On the [local Windows VM](wix-candidate-rebuild.md#native-comparison-still-required)
verify the actual subset and retain the checked SDK for the separate
[product binding](candidate-project-receipts.md#disconnected-windows-x64-binding).
Keep the reports with the same project pack.

For new packages use the [support and compiler checks](windows-support-recovery.md)
on the original downloads. Verify the seven-member mixed kit and
all twelve Linux links. Keep the six support files in a separate
directory for the historical WiX receipt verifier.

For products containing `dabdd611` use the [MSI source and version checks](candidate-project-receipts.md#verify-both-msi-downloads-and-the-x64-recipe)
on both downloads and repeat the x64 binding in the licensed VM.
Compare the original and the [regenerated project](public-project-dabdd611.md).
Record actual access by an independent person separately. Keep the
native installer and signed desktop tests pending until performed.

Before the [Windows VM](candidate-e2845a6c.md#windows-x64) and
[signed GNOME update](#signed-update-at-e2845a6c), run these synthetic
reader tests on the Linux host with Python 3.12 or 3.13.

```bash
set -euo pipefail
unset PYTHONOPTIMIZE
w=tools/rust-qa/prototype/shipping-handover
vm=tools/rust-qa/windows-local/desktop-connection
for script in "$w/test_installed_receipt.py" "$w/test_signed_restart.py" \
  "$vm/test_candidate_msi_pair.py" "$vm/test_prototype_msi_event_update.py" \
  "$vm/test_prototype_msi_worker.py"; do
  python3 -IB -m unittest discover -s "${script%/*}" -p "${script##*/}"
done
```

Expect 47 tests including the live process and lock comparison.
Both MSI observers must stop before producing evidence
when run with `-O`. On GNOME retain `inputs.json` and `result.json`
for each route. Require the seven origin controls, six successful .NET
exits, actual refusal reasons and a single final permission probe.
Preserve incomplete or failed runs. An earlier success summary alone
cannot establish these results.

For the updated private x64 candidate jobs check [both standalone
Notebook archives](notebook-downloads.md) and include
`--notebook-report "$area/notebooks.json"` in the receipt command.
Compare the [rebuilt MSVC notices](notebook-downloads.md#use-a-clean-project)
with the candidate download. Keep the separate Windows GUI job and
frozen downloads unchanged.

For future private builds compare the [early project](../../tools/rust-qa/prototype/offline/candidate-project.md) with both
architectures and verify the [listing times](candidate-access-e2845a6c.md#retention-for-new-candidate-runs).
Use the [receipt and import commands](candidate-project-receipts.md#verify-a-new-private-candidate)
before opening the early project ZIP. Do not expect this additional
ZIP for the frozen candidate. Use the
[separate compiler trial](windows-project-recovery.md) for early inputs.

For the [single-commit WiX check](wix-candidate-rebuild.md) use the
same verified early project. Confirm 1,033 texts and all 1,029
reconstructed inputs. Verify the 179-file SDK separately in the
disconnected x64 VM. Keep its temporary subset hash distinct from
the workflow TAR and the 193-file diagnostic package.

For the [edited WiX diagnostic](wix-candidate-rebuild.md#edited-source-and-credit-comparison)
use `--edited` with the reviewed ZIP only. Check the four source
notices, 40 generated values, all three credited configurations and
the separate corrected package digest. Preserve the regular pins.

Use the [extra notice and generator checks](wix-candidate-trial.md)
only on disposable edited inputs. Verify 162 managed files on Linux
and the 180-file comparison on the licensed Windows VM. Never use
these packages to build a product.

For builds with [named support imports](msi-operator-obligations.md#regular-packaging)
verify the new compiler receipts and run the [native export check](msi-operator-obligations.md#native-checks-still-outstanding)
before the installer tests. Keep each product with its own revision.

Keep [e2845a6c](candidate-e2845a6c.md) for historical Windows x64 and
GNOME x64 comparisons. Verify the
[original files](candidate-artifacts.md#named-imports-at-e2845a6c)
and record the observer checkout separately. Use [6860e960](candidate-6860e960.md)
for both historical x64 upgrades. Keep [0caf8165](candidate-0caf8165.md) for the
older MSVC control. Exclude `162a2286`, `c8d37c87`, `56a25007`, `e21ffcf5` and `df6299b1`.
Verify the [division notice](windows-division-notice.txt) in both x64
generations and in the current x64 notice archive after repair.

Use the [historical acceptance and parity tables](acceptance.md#acceptance-at-e2845a6c)
as a checklist. Record new results separately. The [recipient GNOME run](linux-recipient-e2845a6c.md#gnome-checks-after-reconstruction)
starts from the recipient’s Ubuntu build in a separate test account.

Read the [correction to the packaged source directions](source-duties-e2845a6c.md#correction-to-the-packaged-source-directions)
before reconstructing `e2845a6c`. Keep the original guides intact.

For later native Notebook builds run the [two-path Windows test](../../tools/rust-qa/desktop-consumer/README.md#repeat-the-windows-compiler-check)
on the local VM. Retain the original `e2845a6c` Notebook for acceptance.
For the [56 early or missing input listings](candidate-source-clocks.md)
[verify each archived ZIP](early-windows.md#repeat-with-private-records)
and record the actual download and source locations separately.

Repeat the [private companion comparison](candidate-access-e2845a6c.md#repeat-with-private-records)
to confirm the builder's missing imports and their recovery from the
matching project pack. Keep the complete Windows build and a separate
recipient's results with the actual handoff.

For new recipient evidence use the [evidence readers](recipient-record-e2845a6c.md#stage-the-evidence-readers)
from `dde66eac`. Include `recipient_subset.py` beside the other
scripts. For selected and edited WiX inputs repeat the
[local archive comparison](recipient-sdk-e2845a6c.md#operator-verification)
with `--replay-area`. Keep the two guest JSON files with the
[SDK supplement](recipient-sdk-e2845a6c.md#capture-after-a-fresh-native-build).
Require both host reports again at operator review.

For RI-AC09 check [access to earlier downloads](candidate-access-e2845a6c.md)
before transferring anything. Review [source duties](source-duties-e2845a6c.md),
[Microsoft](microsoft-operator-e2845a6c.md) and [WiX](wix-operator-e2845a6c.md)
separately. Repeat the [Linux reconstruction and relink](linux-recipient-e2845a6c.md)
and [Windows source trial](windows-recipient-e2845a6c.md) on independent
hosts. Preserve the difference between original and filtered inputs.
Use the [Windows payload reconstruction](windows-payloads-e2845a6c.md)
for both architectures and the [import reconstruction](windows-imports-e2845a6c.md)
for the Microsoft metadata. Check [bundled fixtures](source-duties-e2845a6c.md#prebuilt-files-in-the-source-archives)
before supplying any kit. Prepare the [29 checked files](source-duties-e2845a6c.md#prepare-the-reduced-trial-directories)
and compare the [Windows](windows-fixtures-e2845a6c.md) and
[Linux](linux-fixtures-e2845a6c.md) variants without the six files
separately. For the five x64
members supported by the [private recipient observer](recipient-record-e2845a6c.md)
retain the receipt and actual access evidence outside Git.
Run the separate [corrected WiX comparison](recipient-notices-e2845a6c.md)
only as a diagnostic. For the [direct compiler](recipient-direct-e2845a6c.md)
compare both projections and the 34 extracted files offline. Reserve
the two synthetic targets and the x64 product comparison for a separate
licensed disconnected guest. Keep both the historical replay and local
installation checks tied to the original installer.
For [public inputs](recipient-record-e2845a6c.md#public-reconstruction-records)
use `--public` for capture and verification. For MSI recipients retain
the four native binding inputs together with the 22 Windows files.
For a matching public MSI record run the [SDK comparison](recipient-sdk-e2845a6c.md)
before disposing of the guest. [Prepare the Windows tools](windows-installer-public-e2845a6c.md)
before disconnection. Build the SDK once and pass that same output to
[native binding](windows-recipient-e2845a6c.md#repeat-native-binding-without-earlier-commits).
[Stage evidence readers](recipient-record-e2845a6c.md#stage-the-evidence-readers)
before disconnection. Record the actual source route, including any
[edited texts](wix-edited-texts.md). Review matching raw packs even
when the effective source digest differs. The disconnected historical SDK and
independent acquisition remain pending. Record the ZIP origin and
check the [40 generated declarations](wix-mask-review.md#regenerate-the-remaining-definitions)
and the fourth source notice for `edited`. Record both bootstrap hashes
and the 52-file receipt for [public preparation](wix-project-texts.md).
Compare [PE fields and masks](wix-mask-review.md#pe-layout-and-two-permission-masks). Review earlier header and
diagram copies separately. Keep the [857-text direct build](wix-edited-cli.md)
outside the historical SDK comparison. For a modification test of the
[12-file variant](wix-edited-cli.md#prepare-editable-net-10-sources),
check the edited manifest and retain the original and modified logs.
Use [the hosted records](wix-sdk-notices.md#hosted-comment-comparison)
only for the corrected diagnostic builds. Both recreate the edited ZIP
from the full TAR.
Use the [strict import check](linux-public-e2845a6c.md#check-a-rebuilt-flatpak-without-the-actions-archives)
for the rebuilt Linux files. Check [Linux run 1](candidate-access-e2845a6c.md#bundled-sources-in-linux-run-1)
as a mixed download.
Repeat the [Windows edits](windows-modifications-e2845a6c.md)
and [Notebook label change](windows-notebook-e2845a6c.md#change-a-label-from-the-filtered-source-kit)
in separate disposable copies. For historical gaps check
[the six incomplete runs](candidate-recovery-e2845a6c.md) and
[Util sources](wix-util-sources-e2845a6c.md) against the original records.
Use the [50-download check](wix-util-downloads.md#recheck-privately)
for original links, final companions and both older Candle compilers.
Match [historical action sources](wix-action-documents.md) and the
[FireGiant action](wix-ui-history.md) separately. Reconcile the
[351 Windows listings](operator-inventory.md#match-windows-installer-listings-to-sources-and-media)
with actual access, notices, rights and delivery records.
Run the [Burn comparison](wix-burn-fixtures.md#repeat-the-archive-checks)
privately and the [selected text reconstruction](wix-selected-texts.md#disconnected-recipient-check)
without any historical TAR on the recipient system.
For the [managed-only trial](wix-dtf-trial.md#acquire-only-the-managed-originals)
fetch the originals and verify the separate SimpleJson notice before
disconnection. Keep its results separate from the actual product SDK.
Repeat the [historical archive comparison](wix-candle-sources.md#repeat-the-archive-checks)
and the [separate generator trial](wix-candle-sources.md#generator-check-on-windows)
only in disposable profiles.
Compare the [notice-preserving SDK diagnostics](wix-sdk-notices.md)
separately from the original product receipts.
For the historical Symbolizer reference repeat the [managed build](wix3-library.md#repeat-without-product-access)
and the [comparison with the archived library](wix3-library.md#compare-with-the-original-release).
Use the [joint source preparation](source-duties-e2845a6c.md#stage-the-filtered-inputs-together)
and [three private trial folders](source-duties-e2845a6c.md#separate-the-three-x64-trials)
for [Windows](windows-filtered-e2845a6c.md), [Linux](linux-recipient-e2845a6c.md#standalone-filtered-reconstruction)
and [WiX](wix-recipient-e2845a6c.md#restore-the-compiler-trial-without-an-observer-checkout).
For Linux x64 also [reconstruct the eight inputs from public sources](linux-public-e2845a6c.md#prepare-without-producer-access)
and keep historical host comparisons with the archived trial.
Use the same inputs for the [offline Windows x64 cross-build](windows-public-e2845a6c.md).
Check both replayed links and all three support files. Reconstruct
[the x64 installer inputs](windows-installer-public-e2845a6c.md) and
check the four-file handoff in isolation. Use the separate [payload
records](windows-payloads-e2845a6c.md) for the two-architecture trial.
Recreate [both WiX text selections and the native helper](wix-upstream-e2845a6c.md#run-disconnected)
without a prepared kit. Save the native receipt and [recompile all 30
external objects](wix-runtime-e2845a6c.md#what-the-recipient-needs).
Compare both hashes and retain the header evidence separately. Verify [package acquisition and authority](wix-nuget-e2845a6c.md#service-and-package-terms)
before a managed build. Record [independent access](wix-upstream-e2845a6c.md#evidence-still-needed).
For the [original product SDK](wix-sdk-offline-e2845a6c.md) check the
nine inputs, 113 staged or reconstructed files and all 26 managed
outputs. Require the complete 179-file SDK and fixture results on the
Windows VM before product binding.
For the separate [empty DTF resource experiment](wix-dtf-trial.md#disconnected-linux-comparison)
check 25 unchanged assemblies and 33 common CLI files. Repeat the
[guest lookups and invalid database test](wix-dtf-trial.md#local-windows-test-still-required)
in the licensed disconnected VM. Leave the historical SDK pins intact.
For [selected SDK inputs](wix-sdk-selected.md) compare all 1,029 files,
record the actual archive digest and check the native compilation
separately. Keep the [historical validation streams](wix-cub.md)
out of this trial.
Check the [21 support DLLs](wix-mingw-e2845a6c.md#compare-the-21-support-dlls)
against the original compiler and the LLVM-MinGW build with Windows
support. Keep the [NuGet compiler trial](wix-nuget-e2845a6c.md)
and its [Windows binding checks](wix-nuget-e2845a6c.md#windows-binding-still-required)
separate. For the [direct .NET 10 variant](wix-net10-e2845a6c.md)
repeat the [VM library and binding checks](wix-net10-e2845a6c.md#windows-x64-still-required)
without a NuGet restore. Separately [rebuild from editable inputs](wix-edit-e2845a6c.md#rebuild-without-producer-binaries)
on Linux. Keep both modified outputs outside package builds. The
product packages still require their original compiler.
Repeat the [SQLite bootstrap reconstruction](sqlite-helpers-e2845a6c.md#repeat-the-private-trial)
with [separate helpers](sqlite-helpers-e2845a6c.md#separate-sqlite-helper-downloads)
and the [filtered build and refusal controls](sqlite-variant-e2845a6c.md).
Prepare the [44 alternative workspace programs](windows-workspace-kit-e2845a6c.md)
and [verify their guest logs](windows-workspace-guest-e2845a6c.md) separately.
Keep the [notice supplement](windows-vm-notices-e2845a6c.md) with those
programs and the [six VM tools](windows-vm-kit-e2845a6c.md). Run the
[private transport, worker and endpoint checks](windows-vm-guest-e2845a6c.md)
and the [two Notebook sessions](windows-notebook-e2845a6c.md#optional-replacement-trial-on-local-windows-x64)
on separate disposable snapshots.
Keep [Linux Notebook relinking](notebook-recipient-e2845a6c.md),
the [51 Windows test alternatives](microsoft-operator-e2845a6c.md#replacement-options-for-all-51-programs)
and the [separate WiX helper and fixture tests](wix-mingw-e2845a6c.md#local-windows-x64-check-still-required)
apart from the original application checks. **None of the Windows alternatives
has run in the VM.** Review the
[expanded archive inventory](assessment-access-e2845a6c.md) and
[recheck unfinished runs](delayed-assessments.md#repeat-privately) promptly.
The [single-commit recipe](windows-recipient-e2845a6c.md#single-commit-x64-installer-recipe)
avoids a transfer of Git history for the x64 installer comparison.

For RI-AC09 repeat the [four-target comparison](candidate-e2845a6c.md#check-the-product-without-installing-it)
and the [installed notice checks](cargo-regular-2.md#remaining-local-checks).
Verify the [new file and package decisions](msi-decisions-e2845a6c.md)
for both builds. Keep the following evidence chain for the predecessor.
Repeat the [individual rights comparison](msi-rights-6860e960.md#repeat-the-paired-comparison)
and [additional file and package checks](msi-coverage-6860e960.md#repeat-the-checks)
on both Windows targets. [Recreate the separate SPDX documents](msi-spdx-6860e960.md#reproduce-the-review)
and compare both digests. Repeat the [SPDX range check](msi-snippets-6860e960.md#reproduce-the-ranges)
using the actual cabinets. Preserve the original MSI bytes. Repeat the
[additional range and application checks](msi-obligations-6860e960.md#reproduce-the-review)
with `--obligations`. Check [visible notices](msi-notice-obligations.md#operator-checks)
and separate [future support links from prior operator use](msi-operator-obligations.md). Record
[program copyright evidence](wix-host-rights.md#copyright-evidence-in-the-delivered-images)
after x64 installation and repair if relying on the SDK linked-output grant.
The earlier Cloud failure of the [notebook mount check](candidate-6860e960.md#gnome-x64)
was followed by a successful namespace run on the `8158e5d4` and `0e3c3fb4` observers.
Repeat the native mount checks on the product.
Verify the [LLVM-MinGW programs and notice ZIP](msi-llvm-review.md)
and [Linux relink materials](wayland-source-decisions.md). Keep
[the historical supplemental review](msi-license-0caf8165.md)
with the previous installers. The [independent SDK](wix-sdk-build.md#full-and-reduced-sdk-checks)
has separate compilation and binding records. Keep fixtures out of
installation tests. Resolve [past vendor use](wix-operator-history.md)
and [Microsoft rights](wix-host-rights.md) privately.

### Excluded package at 56a25007

The [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50349548905)
and [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50349548914)
builds passed at `56a250079d0ebbe4f2751c9714648ad801ea706e`.
[The blocked summary comparison](../status.md#stop-during-a-committed-upload-after-56a25007) disqualified `56a25007`. The first local fix passed nine Linux trials. A [full pipe](../status.md#cloud-validation-after-the-full-pipe-fix) exposed a second blocked write.

The [package parity table](candidate-56a25007-parity.md) covers the
application-selected recovery and settings paths. The previous x64
results are controls. This package is excluded from release consideration.

[All 777 Rust tests](../status.md#private-packages-at-56a25007) passed. Two Fedora builds reproduced the inventory worker and receipt. Both experimental ARM64 package builds passed.

[All four builds and the runtime comparison](../status.md#verified-package-inputs-at-56a25007) passed. GNOME passed 29 local cases and their independent replay.

[The GNOME and independent build comparisons](../status.md#gnome-and-independent-builds-at-56a25007) passed. Two Ubuntu runs measured identical workers per architecture. The corrected worker selection passed on Ubuntu x64.

[All 271 open Cargo keys](../status.md#cargo-source-comparison-at-56a25007) have source comparisons. RI-AC09 remains open for license decisions, including the separate installer records.

[The 26 handovers and 21 Flatpak cases](../status.md#flatpak-and-profile-handover-at-56a25007) have successful reports. Opening the log directory intermittently failed on both packages. Both installed returns are recorded separately below.

[46 Linux worker cases and four interrupted trash profiles](../status.md#linux-short-comparisons-and-interrupted-trash-at-56a25007) passed. The Windows comparison is prepared.

[Both installed Linux returns](../status.md#installed-signed-returns-at-56a25007) preserved the original row IDs. The second update recovered after interruption.

[All 23 local Windows x64 desktop cases](../status.md#windows-snapshot-series-at-56a25007) passed on one verified snapshot and passed replay. Local installer and further NTFS trials remain open.

[The large Linux histories](../status.md#large-linux-imports-and-recovery-at-56a25007) preserved 320,000 mappings. All 20 import interruptions and four full-volume comparisons passed.

[17 album interruption checks and seven cold cases](../status.md#linux-album-interruption-and-cold-starts-at-56a25007) passed. Two initial counts differed from a periodic-only run. Both workers agreed with watches active.

[All 118 Linux worker comparisons and eleven Xwayland limits](../status.md#linux-worker-and-installed-performance-at-56a25007) passed. The signed .NET control needed one retry at shutdown.

[Both offline Windows rebuilds](../status.md#offline-windows-zip-and-msi-at-56a25007) reproduced the original ZIP and MSI. The packaged guide needs the linked correction.

[Six WPF snapshot cases and Linux recovery](../status.md#wpf-imports-and-linux-recovery-at-56a25007) passed. Two Linux .NET readers checked six exports each. Both power-loss sequences passed.

**[The GNOME logout trial](../status.md#gnome-logout-with-a-late-arrival-at-56a25007) failed.** The third login missed the late upload. The ordinary login trial with Immich passed.

### Package controls at 6db1b8ec

The [Linux](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50237958277)
and [Windows](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50237958281)
private builds passed at `6db1b8ece884a478711654c55f791936b1730699`.
The [replacement checks](candidate-6db1b8ec-parity.md) require both x64 platforms.
The [Documents correction](../status.md#transient-documents-name-at-bcb582c1)
passed 2,000 local watcher starts and 20,000 directory selections.
The previous package is disqualified.

[All four packages and 772 Rust tests](../status.md#private-packages-and-camera-restart-at-6db1b8ec) passed. Camera restart passed 200 fresh profiles and 12 desktop trials. Native acceptance remains open.

[Runtime and hosted reconstructions](../status.md#runtime-and-hosted-reconstructions-at-6db1b8ec) passed. RI-AC02 is satisfied. Native installation and the separate license review remain open.

[Windows Core and Linux worker histories](../status.md#windows-core-and-linux-worker-histories-at-6db1b8ec) passed 32 Windows comparisons and 80 Linux cases. The first stock Documents mount check ran out of host watches.

[All 23 Windows snapshot cases](../status.md#windows-desktop-replay-at-6db1b8ec) passed individual replay across two batches. Installer, handover, restart after power loss and performance tests remain open.

[Large Linux imports and recovery](../status.md#large-imports-and-selected-history-at-6db1b8ec) passed. The 100,000 selected mapping limit per source still applies. Windows import checks remain open.

[118 Linux worker cases and two GNOME login trials](../status.md#linux-worker-matrix-and-gnome-logins-at-6db1b8ec) passed the functional checks. One strict route comparison differed by an optional ping.

[GNOME camera and desktop comparisons](../status.md#gnome-camera-and-desktop-comparisons-at-6db1b8ec) passed 32 cases, 64 additional steps and the camera repeat. Both x64 Job Notebook trials passed. Shared filesystem paths remain under review.

[GNOME folder edits and MSI comparison](../status.md#gnome-folder-edits-and-msi-comparison-at-6db1b8ec) passed 28 host cases, a separate album retry and both installer inventories. The first host album result lacked a native watch.

[Four Windows WPF controls](../status.md#windows-wpf-snapshot-controls-at-6db1b8ec) passed. The next revision moves product paths out of the generic filesystem layer and requires new packages.

## Earlier packages and controls

All [four private packages at `bcb582c1`](candidate-artifacts.md#gnome-session-monitor-at-bcb582c1)
passed their builds, including both experimental ARM64 targets.
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50179356996) passed.
[CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50179356954)
was cancelled. The [current parity table](candidate-bcb582c1-parity.md) lists the outstanding x64 checks.

[Three GNOME sessions](../status.md#gnome-logout-with-a-pending-upload-at-bcb582c1) passed at `bcb582c1`. The confirmed upload survived logout and the late arrival transferred once.

[All 769 Linux tests](../status.md#isolated-linux-x64-suites-at-bcb582c1) passed on the candidate tree, including six new desktop tests and two worker tests.

The [private upgrade helper](../status.md#private-upgrade-helper-for-bcb582c1) passed its input and unit checks. Installed handovers remain open.

Both [Windows media preparations and the ordinary GNOME login](../status.md#package-and-installation-inputs-at-bcb582c1) passed. Windows guest compilation and installation remain open.

[RI-AC02](../status.md#independent-runtime-review-at-bcb582c1) passed for the new package. Native installation and performance checks are separate.

[Source and font comparisons](../status.md#cargo-trees-and-bundled-fonts-at-bcb582c1) passed. The 271 Cargo license conclusions remain open.

[All 20 Linux interruption checks](../status.md#linux-account-time-after-interruption-at-bcb582c1) passed on a fresh repeat, including recovery with the candidate after an older writer stopped.

[Both hosted x64 reconstructions](../status.md#hosted-x64-reconstruction-and-source-records-at-bcb582c1) passed. Two Windows compiler observations and the RI-AC09 license decisions remain open.

[Both MSI inventories](../status.md#windows-installer-contents-at-bcb582c1) passed two comparisons and 68 host tests. The installer guest runs remain open.

[Windows sign-out and recovery](../status.md#windows-logout-during-an-upload-at-bcb582c1) passed on the first cold restore with two originals and a quiet final scan.

[Windows pipe loss, a locked original and offline album recovery](../status.md#inventory-worker-measurements-and-windows-recovery-at-bcb582c1) passed. The corrected inventory observer passed 29 host tests.

[Four Linux interruption cases](../status.md#watcher-loss-during-soft-trash-at-bcb582c1) preserved the correct originals and sent one soft-trash request per profile.

[Eight Windows restores](../status.md#windows-album-interruptions-and-permission-checks-at-bcb582c1) passed individual replay, including the album move, connection history and permission cases.

[Fifteen Windows restores](../status.md#windows-editor-accessibility-and-ntfs-uploads-at-bcb582c1) passed individual replay, including NVDA, English and German, disconnected folders and in-place NTFS edits.

[Four private Immich comparisons](../status.md#windows-first-uploads-and-shared-album-originals-at-bcb582c1) passed on Windows. The 19 completed restores passed individual readback.

[All 23 Windows desktop restores](../status.md#complete-windows-desktop-snapshot-batch-at-bcb582c1) passed with no observer retries. The common disk and all children were removed.

[Three large Linux imports](../status.md#large-linux-imports-and-signed-readback-at-bcb582c1) preserved all 320,000 historical rows and their IDs. Both return readers agreed on the closed copies.

[One Windows Core session](../status.md#windows-core-and-interrupted-trash-at-bcb582c1) passed 28 regular results and four interrupted soft-trash cases. Both full readbacks agreed.

[Two GNOME series](../status.md#gnome-folder-grants-and-live-menu-at-bcb582c1) have 61 verified results. One initial watcher failure remains unexplained after seven successful repeats. Live menu refresh passed.

[GNOME lifecycle, graphics and accessibility](../status.md#gnome-lifecycle-and-mount-restart-at-bcb582c1) passed. RI-AC07 passed on both x64 desktops. An intermittent watcher startup failure blocks qualification.

[A transient Documents name](../status.md#transient-documents-name-at-bcb582c1) disqualified `bcb582c1`. The local correction passed 2,000 worker starts. The replacement packages require fresh verification.

[Fedora logout during upload](../status.md#missed-arrival-during-fedora-logout-at-d0e8d92e) disqualified `d0e8d92e`.

All [four private packages at `d0e8d92e`](candidate-artifacts.md#editor-disconnect-at-d0e8d92e)
passed their builds, including the experimental ARM64 targets.
[CI](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50066337956) passed.
[CodeQL](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50066338237)
failed at the analysis step on both x64 targets. Native qualification remains open.

The [Linux x64 correction at `d0e8d92e`](../status.md#packaged-linux-worker-after-editor-exit-at-d0e8d92e) passed twelve upload interruptions and the file move checks.

The [independent package and runtime review](../status.md#private-packages-and-runtime-at-d0e8d92e) passed RI-AC02.

[GNOME lifecycle, graphics, accessibility and Job Notebook](../status.md#gnome-activation-and-accessibility-at-d0e8d92e) passed on the portable x64 pair.

[Cargo sources, notices and fonts](../status.md#cargo-trees-and-packaged-notices-at-d0e8d92e) passed the technical comparisons. The 271 Cargo licensing conclusions remain open.

The [private Flatpak helper](../status.md#private-flatpak-helper-inputs-at-d0e8d92e) passed its offline checks and both signed handovers.

[Large Linux imports](../status.md#large-linux-imports-at-d0e8d92e) passed all eight report comparisons, including 20 interruptions.

[Windows compiler and MSI media](../status.md#windows-installer-and-compiler-inputs-at-d0e8d92e) passed staging, including both upgrade paths. Guest builds and installation remain open.

[All 761 Linux tests](../status.md#isolated-linux-x64-suites-at-d0e8d92e) passed on the candidate tree.

[All 15 archived .NET profile imports](../status.md#archived-signed-profiles-at-d0e8d92e) passed on Linux x64.

[Eleven Immich worker cases and both signed Flatpak returns](../status.md#signed-flatpak-returns-and-isolated-immich-at-d0e8d92e) passed on Linux x64.

The [active Linux mirror](../status.md#active-linux-mirror-at-d0e8d92e) preserved 320,000 mappings through an upload, a download and restart.

[Windows editor loss](../status.md#windows-editor-loss-and-ntfs-inputs-at-d0e8d92e) passed on the first cold snapshot. The large NTFS trial has since passed native replay.

[All 106 packaged Linux worker checks](../status.md#linux-worker-comparisons-at-d0e8d92e) passed, including 22 longer comparisons.

[The 45 portable GNOME checks](../status.md#gnome-folders-and-recovery-at-d0e8d92e) passed, including both SQLite interruptions.

The [Windows x64 reference build](../status.md#windows-link-reference-at-d0e8d92e) now targets the candidate compiler records.

The [Linux reconstruction and checkpoint readback](../status.md#linux-rebuild-and-checkpoint-readback-at-d0e8d92e) passed on the candidate files.

[Windows NTFS read protection and installer comparisons](../status.md#windows-locked-original-and-installer-inputs-at-d0e8d92e) passed on the candidate files.

[Linux mount, menu and login preparation](../status.md#isolated-linux-desktop-inputs-at-d0e8d92e) passed. Live menu refresh and GDM login remain open.

The [Windows reference compiler](../status.md#windows-reference-compiler-and-graphics-preparation-at-d0e8d92e) reproduced both programs and both compiler receipts.

The [tray fallback observer](../status.md#windows-test-dvd-layout-at-d0e8d92e) stopped before product launch. The corrected DVD passed readback and the repeat reached the editor.

The [Cargo link comparison](../status.md#cargo-dependencies-and-x64-link-evidence-at-d0e8d92e) traced 1,045 program relationships. RI-AC09 remains open.

[Eighteen installed Flatpak cases and two update controls](../status.md#installed-flatpak-tests-at-d0e8d92e) passed. Live menu refresh is still open.

[The Windows Cargo observer](../status.md#windows-cargo-archive-matching-at-d0e8d92e) passed the offline controls.

[Sixteen GNOME album and folder checks](../status.md#gnome-album-mirrors-and-folder-grants-at-d0e8d92e) passed on the portable pair.

[The second Windows reference build](../status.md#windows-cargo-versions-at-d0e8d92e) resolved all eight version assignments.

[Linux journal, full volume and album recovery](../status.md#linux-recovery-and-interrupted-album-changes-at-d0e8d92e) passed. The first periodic scan differed from the watched controls.

[The GNOME session-end observer](../status.md#fedora-logout-and-login-preparation-at-d0e8d92e) passed host tests and both preflights. Guest runs remain open.

[Six GNOME notifications, four native watcher trials and 257 live originals](../status.md#gnome-notifications-and-large-directory-deletion-at-d0e8d92e) passed.

[GNOME mount recovery](../status.md#disconnected-gnome-folders-at-d0e8d92e) passed on the direct path and through the test Documents provider.

[Desktop performance and Windows power loss](../status.md#desktop-measurement-inputs-at-d0e8d92e) passed input checks. Windows measurements and power cuts remain open.

[All 26 Linux handover cases](../status.md#signed-linux-handovers-at-d0e8d92e) passed, including German and English restarts around Save.

[Six portable GNOME updates](../status.md#portable-gnome-login-at-d0e8d92e) passed with 14 transfers, including an imported profile with the old editor still running.

[Twelve additional Linux worker trials](../status.md#additional-linux-worker-trials-at-d0e8d92e) passed, including 18 album changes and recursive uploadNew with 1,024 subdirectories.

[Six cold Windows desktops](../status.md#first-six-cold-windows-checks-at-d0e8d92e) passed individual replay. This series stopped at the eleventh child.

[Independent Linux migration review and signed Core readback](../status.md#independent-linux-migration-review-at-d0e8d92e) confirmed 320,000 historical mappings plus a new transfer.

[Four Cargo source comparisons](../status.md#cargo-notice-sources-by-group-at-d0e8d92e) covered 7,196 notice occurrences. Additional references and all 271 SPDX conclusions remain open.

[All eleven installed Linux desktop limits](../status.md#installed-gnome-resource-comparison-at-d0e8d92e) passed on Xwayland. The Windows comparison remains open.

[Ten Windows cases](../status.md#windows-notification-observer-and-cold-copies-at-d0e8d92e) passed individual replay. After a timeout the observer began refreshing the Shell process list.

[All 18 Windows desktop cases](../status.md#windows-manual-scan-and-private-servers-at-d0e8d92e) passed individual replay across two bases, including the visible pending warning and completion.

[Linux restart tests](../status.md#immediate-linux-writer-restart-at-d0e8d92e) reproduced the parallel failure three times. All 35 library repeats passed with the restart cases in separate processes.

[All 20 Linux clock comparisons](../status.md#linux-account-clock-and-upgrade-interruptions-at-d0e8d92e) passed, including eight live interruptions between the older worker's writes.

[Windows large imports and active NTFS history](../status.md#windows-large-imports-and-active-ntfs-history-at-d0e8d92e) passed on the candidate. Both donors survived and the active mirror retained 320,000 mappings.

[The Windows clock comparison](../status.md#windows-clock-observation-after-the-third-snapshot-series) missed the old commit interval. The revised observer passed host tests. Native replay remains open.

[The independent NTFS review](../status.md#independent-ntfs-migration-readback-at-d0e8d92e) distinguished the two large donor files from the active 320,000-row mirror. RI-AC03 remains open.

[Windows album names, graphics and Job Notebook](../status.md#windows-album-names-graphics-and-job-notebook-at-d0e8d92e) passed separate readback. RI-AC07 passed. The first sign-out trial stopped before logoff.

[The second Windows clock run](../status.md#second-windows-clock-observation-at-d0e8d92e) missed 16 old-worker intervals. The revised NTFS observer still needs a native trial.

[The Linux remount and both power-loss tests](../status.md#linux-remount-and-guest-power-loss-at-d0e8d92e) passed on the packaged worker.

[GDM login and activation](../status.md#fedora-login-and-the-held-upload-observer-at-d0e8d92e) passed on Fedora. The first held-upload trial stopped before a photo was added.

[The live menu test](../status.md#live-gnome-menu-refresh-at-d0e8d92e) passed on GNOME Shell 51.2 in the separate Fedora guest.

[The Linux relink preflight](../status.md#changed-wayland-protocol-preflight-at-d0e8d92e) passed. The modified executable still needs a hosted build.

[The optional Windows compiler observation](../status.md#windows-build-observation-for-presser-and-libc-at-d0e8d92e) passed preparation. Native output verification remains open.

[The second Fedora logout run](../status.md#fedora-first-scan-and-periodic-ping-at-d0e8d92e) stopped before the held upload. A separate worker control passed.

[The native Linux relink](../status.md#linux-desktop-linked-with-a-changed-wayland-protocol-at-d0e8d92e) passed on the archived sources. All 295 editor compiler units matched.

[Windows sign-out, all 20 clock cases and three notification checks](../status.md#windows-logout-and-commit-recovery-at-d0e8d92e) passed on two independent copies of one verified snapshot.

[Notification timing and routing](../status.md#warning-intervals-and-notification-identities-at-d0e8d92e) passed on the two x64 editors within the observed cases.

[The Linux logout correction](../status.md#linux-session-shutdown-after-d0e8d92e) passed the private portal control. The new Flatpak also passed the GDM trial.

[Loss of the editor during upload](../status.md#editor-disconnect-during-upload-at-bc7b7918) disqualified the earlier `bc7b7918` package.

The [four packages at `bc7b7918`](../status.md#windows-hidden-editor-packages-at-bc7b7918),
[758 Linux tests](../status.md#isolated-rust-tests-at-bc7b7918)
and [package observer checks](../status.md#package-observer-checks-for-bc7b7918) passed.
The [Windows and Xwayland comparisons](../status.md#desktop-performance-at-bc7b7918)
each passed all 11 limits. The [inventory and Flatpak helper](../status.md#cargo-comparisons-and-flatpak-helper-at-bc7b7918)
passed their technical checks. The [large Linux imports](../status.md#linux-large-imports-at-bc7b7918),
[GNOME activation and accessibility](../status.md#gnome-activation-and-accessibility-at-bc7b7918)
and [Windows offline media](../status.md#windows-offline-media-at-bc7b7918) passed.
The [independent runtime review](../status.md#independent-runtime-review-at-bc7b7918) passed RI-AC02.
Both [large NTFS imports and active history](../status.md#windows-large-imports-and-active-ntfs-history-at-bc7b7918)
and [45 GNOME cases](../status.md#gnome-desktop-and-menu-at-bc7b7918) passed.
The [second WPF import and filtered NTFS mirror](../status.md#second-wpf-import-and-large-filtered-ntfs-mirror-at-bc7b7918),
[106 Linux worker comparisons and 18 of 19 installed Flatpak cases](../status.md#linux-worker-and-installed-flatpak-checks-at-bc7b7918)
passed. The [live GNOME menu repeat](../status.md#live-gnome-menu-and-desktop-returns-at-bc7b7918)
completed case 19. All [11 Immich worker cases and both signed returns](../status.md#linux-worker-transfers-and-signed-returns-at-bc7b7918)
and the [reconstruction readback](../status.md#independent-reconstruction-readback-at-bc7b7918)
passed. The [offline Windows compiler](../status.md#native-windows-offline-compiler-at-bc7b7918)
reproduced the exact ZIP. [GNOME and remount tests](../status.md#gnome-notifications-and-linux-recovery-at-bc7b7918)
and [snapshot and recovery checks](../status.md#snapshot-handover-and-database-recovery-at-bc7b7918) passed.
[Changed donors and interrupted settings](../status.md#changed-donor-and-interrupted-settings-at-bc7b7918),
[both Ubuntu power cuts](../status.md#ubuntu-guest-power-loss-at-bc7b7918)
and [Fedora menu and login](../status.md#fedora-menu-and-login-at-bc7b7918) passed.
The [offline Windows MSI](../status.md#native-windows-offline-msi-at-bc7b7918)
matched byte for byte. The [portable update and shared Linux return](../status.md#portable-update-and-shared-linux-return-at-bc7b7918)
and [Windows observer tests](../status.md#windows-return-and-album-observers-for-bc7b7918) passed.
[All 20 Windows clock cases and Explorer delivery](../status.md#windows-clocks-and-explorer-delivery-at-bc7b7918) passed.
[NTFS album recovery and Job Notebook](../status.md#ntfs-album-recovery-and-job-notebook-at-bc7b7918)
passed. RI-AC07 passed on both x64 platforms. The [paired Windows and
GNOME exchange](../status.md#paired-windows-and-gnome-exchange-at-bc7b7918)
passed. The [16 additional GNOME cases](../status.md#gnome-mirrors-and-grants-at-bc7b7918),
[installer companion and starter](../status.md#installer-companion-and-portable-starter-at-bc7b7918)
and [remaining Cargo archive comparisons](../status.md#remaining-cargo-trees-at-bc7b7918)
passed. The [five reconstructed trees](../status.md#five-reconstructed-cargo-trees-at-bc7b7918),
[migration readback](../status.md#migration-evidence-review-at-bc7b7918)
and [five portable GNOME updates](../status.md#portable-gnome-login-at-bc7b7918)
passed. The [Windows recovery replay](../status.md#windows-recovery-replay-at-b9bc46ca)
passed on earlier controls. The [Linux target archive readback](../status.md#linux-target-archive-readback-at-bc7b7918)
and [Linux checkpoint and return tests](../status.md#linux-checkpoints-and-divergent-histories-at-bc7b7918)
passed. [Eight Windows snapshot trials](../status.md#additional-windows-snapshot-trials-at-bc7b7918),
[both MSI upgrades](../status.md#windows-msi-upgrades-to-022335),
[both WPF returns](../status.md#windows-checkpoint-return-at-bc7b7918)
and [NTFS journal and first-profile recovery](../status.md#ntfs-journals-and-first-start-at-bc7b7918)
passed. [Windows rollback, contrast, the second session and seven
snapshot trials](../status.md#windows-rollback-and-seven-snapshot-trials-at-bc7b7918) passed.
[Mixed DPI, Japanese IME, 513 album folders and upload batches](../status.md#windows-display-and-ntfs-batches-at-bc7b7918)
passed. The first SMB guest failed before the Rust tests.
[Portable service migration](../status.md#portable-windows-service-migration-at-bc7b7918)
passed, including a competing session and a private Immich upload.
[Installed service migration and 33 Windows filesystem checks](../status.md#windows-service-successor-and-smb-at-bc7b7918)
passed, including installer rollback and encrypted loopback SMB.
[Windows graphics recovery](../status.md#windows-device-recovery-at-bc7b7918)
passed with an ordinary control and four separate diagnostic cases.
[Portable update, three folder modes and second Windows login](../status.md#portable-windows-update-and-second-login-at-bc7b7918)
passed, including the first subsequent upload.
RI-AC08 passed the installation and return review on both x64 platforms.
[Linux metadata and the GNOME release link](../status.md#linux-metadata-and-release-link-at-bc7b7918) passed.
[Windows COFF readback](../status.md#windows-coff-inputs-at-bc7b7918) matched both executables and identified intermediate differences.
[Three Windows power cuts](../status.md#windows-guest-power-loss-at-bc7b7918) preserved the imported history and one copy of each original.
Both x64 reviews, CodeQL and license conclusions remain open.

The [four packages at `586c6c36`](../status.md#windows-retained-activation-packages-at-586c6c36)
and [752 Linux tests](../status.md#isolated-rust-tests-at-586c6c36) passed.
The [Windows comparison](../status.md#windows-performance-at-586c6c36) passed eight limits.
Idle reopen and both scan limits remain open. The [inventory and Flatpak
checks](../status.md#cargo-and-flatpak-verification-at-586c6c36) passed.
The [paired GNOME and Windows exchange](../status.md#paired-windows-and-gnome-exchange-at-586c6c36),
[HTTPS photo](../status.md#first-windows-https-upload-at-586c6c36) and
[HTTPS video](../status.md#windows-https-video-at-586c6c36) passed.
Both [large NTFS imports](../status.md#windows-large-imports-and-ntfs-checks-at-586c6c36),
[106 Linux worker comparisons](../status.md#full-linux-worker-comparison-at-586c6c36)
and the [portable update and login test](../status.md#windows-portable-update-and-three-folders-at-586c6c36)
passed. The [GNOME activation and accessibility tests](../status.md#gnome-activation-and-journal-fallback-at-586c6c36)
and [second WPF import with a filtered mirror](../status.md#windows-second-import-and-filtered-mirror-at-586c6c36)
also passed. All [11 Linux worker trials against Immich](../status.md#linux-transfers-against-immich-at-586c6c36)
passed on their first attempt. The [large Linux import and readback](../status.md#linux-import-interruptions-and-full-readback-at-586c6c36),
[45 GNOME cases](../status.md#gnome-desktop-suite-at-586c6c36),
[signed returns and 11 Xwayland limits](../status.md#linux-signed-desktop-and-installed-performance-at-586c6c36),
[513 Windows album folders](../status.md#windows-large-album-directories-at-586c6c36)
and [disconnected Windows source](../status.md#windows-disconnected-source-at-586c6c36) passed.
Both [MSI upgrades to 0.2.2326](../status.md#two-msi-upgrades-to-022326),
the [installed Flatpak comparisons](../status.md#installed-flatpak-comparisons-at-586c6c36)
and the [signed desktop return](../status.md#signed-flatpak-return-at-586c6c36) passed.
The [separate Visual diagnostic](../status.md#dx12-visual-diagnostic-at-586c6c36)
still missed the scan reopen limit and cannot qualify the package.
Both native x64 reviews, [CodeQL on both targets](../status.md#codeql-job-status-at-586c6c36-and-9bf06624)
and license conclusions remain open.

The [four packages at `89770be3`](../status.md#windows-software-redraw-packages-at-89770be3)
and [751 Linux tests](../status.md#isolated-rust-tests-at-89770be3) passed.
The [Windows comparison](../status.md#windows-performance-at-89770be3) passed nine limits.
Both reopen times exceeded the limits on the local Windows guest.

The [four packages at `eb9e9adb`](../status.md#windows-scan-rendering-packages-at-eb9e9adb),
[748 Rust tests](../status.md#isolated-rust-and-windows-observer-tests-at-eb9e9adb)
and [GNOME menu checks](../status.md#flatpak-menu-refresh-at-eb9e9adb) passed.
The [Windows comparison](../status.md#windows-performance-at-eb9e9adb) passed nine
limits and exceeded both scan limits in the local VM.

The [four builds at `3c272064`](../status.md#windows-tray-activation-packages-at-3c272064)
and [745 Rust tests](../status.md#isolated-rust-and-windows-observer-tests-at-3c272064)
passed. The [GNOME grid and reconstruction checks](../status.md#gnome-grid-and-package-reconstruction-at-3c272064)
passed. The [first complete Windows measurement](../status.md#first-complete-windows-comparison-at-3c272064)
passed ten limits and exceeded the idle reopen limit by 1.407 ms. The
[idle-host repeat](../status.md#windows-scan-latency-at-3c272064) exceeded both scan
limits. The following build changes the Windows editor and watcher priority.

The [four packages at `9bd98eb0`](candidate-artifacts.md#windows-deletion-paths-at-9bd98eb0)
and the [Linux return and interruption tests](../status.md#private-candidate-packages-and-import-checks-at-9bd98eb0)
passed. The [Linux test suites, NTFS preparations and Flatpak controls](../status.md#linux-suites-and-ntfs-test-preparation-at-9bd98eb0)
passed. The [independent runtime review and Linux reconstruction](../status.md#independent-runtime-review-at-9bd98eb0)
also passed. The [45 GNOME cases, large histories and offline media](../status.md#gnome-large-histories-and-offline-inputs-at-9bd98eb0)
and [second GNOME login](../status.md#second-gnome-login-at-9bd98eb0)
passed. The [Immich and desktop returns](../status.md#immich-transfers-and-signed-desktop-returns-at-9bd98eb0)
and [106 worker comparisons and 11 Xwayland limits](../status.md#linux-workers-and-installed-performance-at-9bd98eb0)
passed. After the [first NTFS comparison](../status.md#first-windows-deletion-comparison-at-9bd98eb0),
the [fresh Windows run](../status.md#windows-peer-deletion-and-large-histories-at-9bd98eb0)
passed the deletion comparison, both large imports and the active history.
The [Windows performance comparison](../status.md#windows-performance-at-9bd98eb0)
failed five of eleven limits. Test the subsequent tray and rendering
changes on a new package.
A [Linux launch comparison](../status.md#concurrent-linux-launch-and-restart-controls-after-9bd98eb0)
exposed a collision in the standalone compatibility probe. Its fix
and the isolated restart test are subsequent changes. Both x64
platforms still need native acceptance. Linux CodeQL remains open.

The [four packages at `ebfbe9f5`](candidate-artifacts.md#album-recovery-on-a-replaced-drive-at-ebfbe9f5)
passed the [build, archive and live GNOME menu checks](../status.md#four-private-packages-and-live-gnome-menu-at-ebfbe9f5).
Both experimental ARM64 builds and the [independent runtime review](../status.md#independent-runtime-review-at-ebfbe9f5)
passed. The [Linux interruption tests](../status.md#linux-interruption-and-retry-controls-at-ebfbe9f5),
[first desktop and Flatpak checks](../status.md#first-13-gnome-and-18-flatpak-checks-at-ebfbe9f5)
and [inventory and offline media checks](../status.md#source-inventories-and-offline-media-at-ebfbe9f5)
passed. The [populated .NET return](../status.md#returning-320000-historical-mappings-to-net-at-ebfbe9f5)
and [Job Notebook on GNOME](../status.md#job-notebook-on-gnome-at-ebfbe9f5)
passed. The [extended GNOME checks](../status.md#gnome-lifecycle-and-graphics-at-ebfbe9f5)
also passed. After the [first NTFS interruption](../status.md#first-windows-ntfs-run-at-ebfbe9f5),
the [full repeat](../status.md#complete-windows-ntfs-run-at-ebfbe9f5)
passed both large imports and the active history.
A [Windows path comparison](../status.md#windows-comparison-of-a-pending-deletion-before-the-first-upload-scan)
requires the comparison with an unopened upload peer on NTFS.
The [106 worker comparisons and 45 GNOME trials](../status.md#106-worker-comparisons-and-45-gnome-trials-at-ebfbe9f5)
passed.

The [four packages at `83b43f00`](candidate-artifacts.md#disconnected-windows-drives-at-83b43f00)
passed the [build and archive checks](../status.md#four-private-packages-at-83b43f00).
The [734 Linux tests](../status.md#linux-test-suites-at-83b43f00),
[import recovery](../status.md#initial-linux-imports-and-desktop-checks-at-83b43f00),
[large histories](../status.md#linux-history-and-worker-checks-at-83b43f00),
[native GNOME and portal checks](../status.md#native-gnome-and-portal-checks-at-83b43f00)
and the [runtime review](../status.md#independent-runtime-review-at-83b43f00)
passed. The [Windows drive comparison](../status.md#windows-drive-recovery-at-83b43f00)
and [hosted reconstructions](../status.md#hosted-reconstructions-at-83b43f00)
passed. The [service migration and 106 worker comparisons](../status.md#service-migration-and-106-worker-comparisons-at-83b43f00)
also passed.

The [Linux suites and Windows observer tests](../status.md#offline-linux-suites-and-windows-observers-at-ebfbe9f5)
passed for the [startup recovery fix](../status.md#album-marker-expiry-after-the-83b43f00-review).
At `ebfbe9f5` the [large imports and Flatpak controls](../status.md#large-imports-and-flatpak-controls-at-ebfbe9f5)
and [GNOME HTTPS video transfer](../status.md#https-video-on-gnome-at-ebfbe9f5)
passed. The host could not register an export watch. The Fedora
guest verified live refresh. Both large Windows imports passed in the full repeat.

Keep [the four packages at `f6ca516c`](candidate-artifacts.md#login-checkbox-confirmation-at-f6ca516c) as controls.
The [Linux test suites](../status.md#offline-linux-test-suites-at-f6ca516c)
passed 728 cases, including all four TLS cases and the notebook bind mount.
Both [installed login trials](../status.md#confirmed-login-changes-at-f6ca516c)
and the [import retry checks](../status.md#import-recovery-on-the-f6ca516c-worker)
passed. The [GNOME transfer tests](../status.md#gnome-transfers-and-desktop-recovery-at-f6ca516c)
and [both Linux power-loss cases](../status.md#import-recovery-across-linux-boots-at-f6ca516c)
passed. The [large donor import](../status.md#large-donor-after-sqlite-rollback-at-f6ca516c)
passed after SQLite rollback. The [profile and cleanup checks](../status.md#interrupted-profile-creation-and-cleanup-at-f6ca516c)
and [transfer clock checks](../status.md#transfer-clocks-after-a-refused-mapping-at-f6ca516c)
passed on Linux.
The [106 worker comparisons](../status.md#all-106-linux-worker-comparisons-at-f6ca516c),
[ext4 remount and eleven private Immich checks](../status.md#linux-remount-installed-launch-and-private-immich-at-f6ca516c)
passed on Linux. The [album recovery and signed snapshots](../status.md#album-recovery-and-signed-snapshots-at-f6ca516c),
[download reserve and ordering](../status.md#download-reserve-and-ordering-at-f6ca516c)
and [settings and mixed folder deletion](../status.md#settings-and-mixed-folder-deletion-at-f6ca516c)
checks also passed. Both live host menu trials timed out.
[Both Windows imports](../status.md#large-windows-imports-and-a-separate-timeout-at-f6ca516c)
passed. The [full NTFS repeat](../status.md#complete-windows-ntfs-run-at-f6ca516c)
passed at 4096 MiB. The 320,000-row restart took 24.268 seconds under
the same 180-second limit it exceeded at 3072 MiB.
The [live menu](../status.md#live-gnome-menu-in-the-fedora-guest-at-f6ca516c)
and [GDM login](../status.md#gdm-login-across-two-wayland-sessions-at-f6ca516c)
passed in separate Fedora guests. Use the reviewed `media-07` for the
menu after the December 15 RPM updates. The [installed Linux comparison](../status.md#installed-linux-resource-comparison-at-f6ca516c)
passed all eleven limits. Complete the Windows comparison.
Private MSI upgrades to 0.2.2277 from [0.2.2273](../status.md#private-windows-msi-upgrade-to-022277)
and [0.1.4](../status.md#windows-msi-upgrade-from-014-at-f6ca516c) passed.
Use [the x64 coverage table](acceptance.md#x64-coverage-at-f6ca516c)
to distinguish worker results from desktop tests. [Job Notebook](../status.md#job-notebook-during-a-second-hidden-job-at-f6ca516c)
passed twice alongside the GNOME editor. The [Windows consumer](../status.md#job-notebook-on-windows-x64-at-f6ca516c)
also passed with unchanged product settings and history.
The [language and scan](../status.md#language-switching-and-manual-scan-on-windows-at-f6ca516c),
[connection history](../status.md#connection-history-on-windows-at-f6ca516c),
[mixed DPI](../status.md#windows-mixed-dpi-at-f6ca516c),
[NVDA](../status.md#english-and-german-nvda-traversal-at-f6ca516c)
and [Japanese input](../status.md#japanese-text-entry-on-windows-at-f6ca516c)
trials passed in five separate Windows x64 guests.
The [independent runtime review](../status.md#independent-runtime-review-at-f6ca516c)
passed RI-AC02. The [migration review](../status.md#independent-large-profile-migration-review-at-f6ca516c)
confirmed the large imports. The [second WPF import and large mirror](../status.md#second-guided-import-and-large-ntfs-mirror-at-f6ca516c)
and [512 and 513 album directories](../status.md#album-directory-limit-on-windows-at-f6ca516c)
passed in separate guests. The album comparison needed one observer retry.
Windows recovered after [import and checkpoint power loss](../status.md#windows-power-loss-after-import-and-transfer-at-f6ca516c)
and [loss of the server response](../status.md#windows-power-loss-after-server-acceptance-at-f6ca516c).
The [return from Settings](../status.md#preparing-a-wpf-return-from-settings-at-f6ca516c),
[contrast and cancellation](../status.md#windows-contrast-and-cancellation-at-f6ca516c)
and [WPF and Rust in separate sessions](../status.md#wpf-and-rust-in-separate-windows-sessions-at-f6ca516c)
passed. The [interrupted SQLite writes](../status.md#interrupted-sqlite-writes-and-low-space-on-windows-at-f6ca516c),
[first profile](../status.md#interrupted-first-windows-profile-at-f6ca516c),
[batch timing](../status.md#windows-upload-batch-timing-at-f6ca516c),
[interrupted album recovery](../status.md#interrupted-album-recovery-and-sqlite-replay-on-windows-at-f6ca516c)
and [membership change while closed](../status.md#windows-album-membership-while-closed-at-f6ca516c)
passed. The [disconnected drive](../status.md#watcher-exited-with-a-disconnected-windows-drive-at-f6ca516c)
stopped the watcher in all four attempts. The [corrected package](../status.md#windows-drive-recovery-at-83b43f00)
passed the extended test.
Use the [fresh encrypted guest](../../tools/rust-qa/windows-local/desktop-connection/powercut/README.md) for new power loss tests.

Keep [`58d54666`](candidate-artifacts.md#retry-after-a-locked-checkpoint-at-58d54666)
as the [missing disable request control](../status.md#signed-switches-and-intermittent-login-action-at-58d54666).
Its [packaged retry](../status.md#packaged-retry-after-a-locked-checkpoint-at-58d54666)
and [Linux recovery](../status.md#active-histories-and-recovery-on-linux-at-58d54666) passed.

After the [locked import fix](../status.md#retry-a-temporarily-locked-import-backup),
run [both database sizes](../../tools/rust-qa/prototype/shipping-handover/imported_interruption.md#retry-a-sealed-import-in-the-same-watcher)
with and without the lock. Check the original watcher and two fresh starts.

Retain [the four packages at `2d37d918`](candidate-artifacts.md#additional-source-credits-at-2d37d918).
The [four notice comparisons](../status.md#private-packages-at-2d37d918)
include eight new comment ranges. The [Linux history trials](../status.md#active-histories-and-offline-inventories-at-2d37d918)
and [signed profile updates](../status.md#signed-profile-updates-at-2d37d918) passed.
Check the installed copies, private MSI upgrades, graphical login and
native transfers on the current packages.

Retain [the four packages at `37a79e77`](candidate-artifacts.md#flatpak-login-and-notifications-at-37a79e77) as controls.
The [installed login and notification repeats](../status.md#installed-login-and-notifications-at-37a79e77)
passed. The [live menu and repair](../status.md#live-gnome-menu-and-installed-folder-history-at-37a79e77)
and [GDM login cycle](../status.md#gnome-login-across-two-gdm-sessions-at-37a79e77)
passed in separate guests. The [Linux interrupted imports](../status.md#interrupted-imports-and-active-histories-at-37a79e77)
and [native watches](../status.md#native-filesystem-events-at-37a79e77)
passed. Repeat the [prior NTFS comparison](../status.md#native-windows-ntfs-control-at-bb98cf11)
with the new package. Continue x64 desktop, performance and installer checks.

Keep the [four packages at `bb98cf11`](candidate-artifacts.md#desktop-platform-services-at-bb98cf11)
as controls for the [login refusal](../status.md#flatpak-login-refusal-after-a-fast-change)
and [notification](../status.md#flatpak-notifications-and-the-issuing-profile)
failures in the installed Flatpak.
The [installed Xwayland comparison and mount trials](../status.md#installed-comparison-and-disconnected-folders-at-bb98cf11)
and [interrupted Linux imports](../status.md#recovery-and-large-imports-at-bb98cf11)
passed. Both [installed profile switches](../status.md#signed-profile-updates-at-bb98cf11),
[six signed returns](../status.md#six-signed-linux-returns-at-bb98cf11)
and [14 Flatpak trials](../status.md#linux-flatpak-and-archive-checks-at-bb98cf11)
passed. The [live menu trial](../status.md#live-gnome-menu-at-bb98cf11)
passed in the isolated guest.
The [Windows contrast repeat](../status.md#windows-contrast-and-wpf-return-at-bb98cf11)
passed with one verified Quit click and a full WPF return.
Check Windows x64 on a fresh encrypted disk.
Use the [verified packages at `00ef48f4`](../status.md#private-packages-at-00ef48f4) as controls.
The [installed comparison](../status.md#installed-close-latency-at-00ef48f4)
passed all eleven limits. The Linux package passed both history sizes and
all 32 intervening starts. The [extended NTFS comparison](../status.md#native-windows-x64-at-00ef48f4)
passed, including all 28 imports. The [Windows three-folder repeat](../status.md#windows-permission-and-login-repeat-at-00ef48f4)
passed after the focus observer change. The [paired exchange](../status.md#paired-desktop-exchange-at-00ef48f4),
[Windows rebuild](../status.md#native-windows-compiler-comparison-at-00ef48f4)
and [offline MSI comparison](../status.md#native-msi-comparison-at-00ef48f4)
passed. The [MSI upgrades from 0.2.2231 and standalone 0.1.4](../status.md#windows-installer-upgrades-at-00ef48f4)
passed in separate guests. The [power loss and ext4 checks](../status.md#power-loss-and-ext4-remount-at-00ef48f4)
passed. Keep the earlier packages as controls for the failures below.

For the [Windows repeat import](../../tools/rust-qa/prototype/shipping-handover/windows/repeat-import-changed-donor.md)
use the [updated guest and verifier](../status.md#windows-changed-donor-inputs-at-00ef48f4).
The [full Windows verification](../status.md#windows-repeat-import-and-filtered-sync-at-00ef48f4)
passed `repeat.changedFirst` with both login history checks,
`repeat.changedDonor` and the filtered sync inventory. The [512/513
album comparison](../status.md#windows-512-and-513-album-directories-at-00ef48f4)
passed in a separate guest. The [cross-session WPF handover](../status.md#windows-console-and-remote-session-at-00ef48f4)
and [mixed DPI](../status.md#windows-mixed-dpi-at-00ef48f4) passed on Windows.
The [NVDA trial](../status.md#windows-screen-reader-at-00ef48f4)
and [Japanese composition](../status.md#windows-japanese-input-at-00ef48f4)
passed in separate guests. The [desktop export](../status.md#windows-return-from-settings-at-00ef48f4),
[NTFS recovery with little free space](../status.md#windows-interrupted-import-database-at-00ef48f4),
[interrupted membership removal](../status.md#windows-interrupted-album-recovery-at-00ef48f4)
and [first profile with 24 KiB free](../status.md#windows-first-profile-with-little-free-space-at-00ef48f4)
passed with the same package.
On Linux both [signed reentry trials and the busy tray restart](../status.md#busy-tray-restart-and-signed-reentry-at-00ef48f4)
passed, along with the [supplementary GNOME transfers](../status.md#remaining-gnome-trials-at-00ef48f4).

Use `f69ded14` for the [vacant name regression](../status.md#vacant-excluded-name-at-f69ded14).
In [the 513-row case](../../tools/rust-qa/prototype/active_history_guards.py),
the old PNG name is filtered and vacant. Verify one JPEG download
after expiry, removal of the old row and one unchanged file on restart.
Repeat the 100,001-row filter change and the occupied cases below.

Retain `7fb475ba` for the [failure after an intervening start](../status.md#intervening-starts-at-7fb475ba).
Run all 32 [intervening start cases](../../tools/rust-qa/prototype/selection_gap.py)
with the Linux package. The [NTFS observer](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#replacement-during-the-deletion-interval)
now requires 28 imports, three local removals and six cross-folder cases.
Check both deletion intervals with a start on an unrelated folder before
restoring the mirror and enabling cleanup in its parent.

Retain `11ed12c4` as the [library and inbox failure control](../status.md#library-switch-and-overlapping-cleanup-failures-at-11ed12c4).
For `7fb475ba` repeat the [unlisted destination and second edit](../../tools/rust-qa/prototype/README.md#replacement-during-the-deletion-interval)
with both a named album and the whole library. Check the last membership
removal and the duplicate ID in both source orders. On local NTFS require
20 imports, three local removals and six cross-folder cases.
The [Linux x64 comparisons](../status.md#linux-switch-and-duplicate-comparisons-at-7fb475ba)
and the [Windows NTFS run](../status.md#native-windows-x64-at-7fb475ba)
passed, including both large NTFS imports and the active 320,000 rows.

At `11ed12c4` the original checks passed.
The [Linux worker](../status.md#linux-x64-replacement-and-history-checks-at-11ed12c4)
passed both orders with the original deadline. On [local NTFS](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#replacement-during-the-deletion-interval)
the archived observer had 16 imports, three local removals and six
cross-folder cases. Keep both the exact and one-tick-longer intervals.
The [local guest](../status.md#native-windows-x64-and-flatpak-comparisons-at-11ed12c4)
passed both intervals, both large imports and the active 320,000-row trial.
Retain `98a2b39f` for the [empty album failure](../status.md#empty-album-failure-at-98a2b39f).

For `98a2b39f`, repeat the [replacement and cleanup checks](../../tools/rust-qa/prototype/README.md#replacement-during-the-deletion-interval)
on both x64 platforms. Keep `f20c4f99` as the [failure control](../status.md#replacement-and-selection-failures-at-f20c4f99).
Reverse the source order and publish the former original both before
and after the replacement. Require its first download after expiry in
the same watcher. Preserve the edited photo across the album switch,
including cleanup by the other inbox. After a confirmed local unlink,
compare the running and restarted workers with a private copy missing
the completion receipt. Only the latter should report the ambiguous name.

For `f20c4f99`, compare both source orders after a confirmed import
on [Linux](../../tools/rust-qa/prototype/README.md#recent-deletions-across-two-mirrors)
and [Windows](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#recent-deletions-across-two-folders).
Verify two starts before expiry, the first download and another restart.
A matching basename at an independent path must remain available.
The [Linux imports](../status.md#linux-deletion-expiry-and-overlapping-inbox-at-f20c4f99)
and [320,000-row trial](../status.md#linux-package-history-and-imports-at-f20c4f99)
passed. The [Windows comparison](../status.md#complete-ntfs-comparison-at-f20c4f99)
passed with 4,096 MiB and the original deadline.

For `edbe2024` compare the [first NTFS scan timeout](../status.md#first-ntfs-run-at-01d41985)
and the [missing original read](../status.md#second-ntfs-run-at-01d41985)
with one full guest run. Keep the 180-second worker limit and record
the first scan, download and restart separately. Require the offline
edit's held file, content mismatch and exactly one original read.
The [first attempt](../status.md#first-ntfs-run-at-edbe2024) met those
offline edit requirements but exceeded the deadline on the large active
history. The [second attempt](../status.md#second-ntfs-run-at-edbe2024)
also timed out at 3,072 MiB. The [complete 4,096 MiB run](../status.md#complete-ntfs-run-at-edbe2024)
passed both cases with the original deadline. Preserve the guest RAM
allocation and the [backup and request timings](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#active-source-history-after-a-filter-change)
when comparing runs. Keep direct directory moves separate from moves
that required parking.

Use `0b717dbc` as the [lost ownership control](../status.md#blocked-album-moves-at-0b717dbc).
Repeat the [257-file remote album move](../../tools/rust-qa/prototype/README.md#remote-rename-of-an-album-with-257-active-files)
on both corrected x64 packages. On NTFS, verify the live handle and
the second immediate file rename before the next album inventory.

Repeat the [two failed Windows renames](../status.md#native-windows-checks-at-635d0c64)
with `00ef48f4`. Include the [periodic mirror](../../tools/rust-qa/prototype/README.md#same-folder-renames-without-a-notification)
and verify the original file and parent in the library test. Compare
the 257th photo on NTFS and Linux. Report every direct folder refusal
independently of the subsequent synthetic comparison.

Use `635d0c64` for the [conflicting album rename](../../tools/rust-qa/prototype/README.md#a-saved-mapping-at-the-rename-destination).
Exercise both directions with the replacement on both x64 filesystems.
Verify both rows before and after the second refusal, then retry with
a different name in the original watcher.

Use `49860d2b` to reproduce the [whole-library and rename failures](../../tools/rust-qa/prototype/README.md#large-album-histories-and-local-renames).
Repeat on `00ef48f4` with 100,001 excluded mappings in a single
album and 100,000 excluded files beside a renamed photo. Verify each
original, the unrelated download, row IDs, occupied folder refusal,
the new title and the live ownership record after a local rename.

Use `a83ecf87` as the control for the [active mirror histories](../../tools/rust-qa/prototype/README.md#large-histories-in-an-active-mirror).
Repeat the [populated WAL import](../../tools/rust-qa/prototype/shipping-handover/large-populated.md#keep-the-entire-history-on-the-active-source)
with both the retired and active account. Verify transfers on the
same active source after excluding its older files. Run the 513-row
conflict and malformed-record tests and both filter changes with the
saved membership. On Linux keep 10,000 excluded remote IDs in the
same album. Repeat the [two desktop controls](../../tools/rust-qa/prototype/gnome_quit_check.md#pause-during-a-check-and-restore-without-a-tray)
and [Job Notebook](../../tools/rust-qa/desktop-consumer/README.md) with
the replacement pair. Keep the Xwayland observations distinct from
Windows taskbar and Wayland results.

For `00ef48f4`, repeat the [first import after a donor change](../../tools/rust-qa/prototype/shipping-handover/changed-donor.md#first-import-before-publication)
and [both GNOME dialogs](../../tools/rust-qa/prototype/shipping-handover/gnome-changed-donor.md)
in English and German. Check both registry writes and confirm that
only the separately approved new destination starts a watcher. On both x64 platforms check the login history
after the new confirmation. Require the exact new selection and no
previous login profile. Repeat after reopening on Windows. The
`49418a6f` Linux control must reproduce the missing destination error.

Use the [four packages at 00ef48f4](candidate-artifacts.md#x11-remap-at-00ef48f4)
for the current run. The older examples below identify their own inputs.
Keep the earlier results separate and use fresh profiles with the following
substitutions for this revision.

- On Windows x64, use the [00ef48f4 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49368693681/artifacts/16799211760)
  with SHA-256 `74bc28aef1f00d5e016ebbf114325e3cc4348f41ef6d116fb60c8e2687690f2d`.
  Run the [five active history cases](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md),
  both conflict directions, the large album and file rename cases, both
  large NTFS imports, the three interrupted Save positions
  and both [guided imports with a changed donor](../../tools/rust-qa/prototype/shipping-handover/windows/repeat-import-changed-donor.md).
- For the [two MSI upgrades](#repeat-the-private-msi-upgrade), use 0.1.4
  and [0.2.2231](candidate-artifacts.md#vacant-excluded-names-at-567c8472)
  in separate guests. Use the 0.2.2237 MSI and portable pair in each.
  Match the full revision `00ef48f4fca976135323ff8f360a69aab3244cb1`,
  ProductCode `{B79E051B-0BA9-51A0-A240-6FD75EC3A70F}`, the eleven
  inventoried files and the separate event message DLL against the
  original 0.2.2237 receipt. Use the [prepared media](../../tools/rust-qa/prototype/msi/offline-msi.md#preparation-at-00ef48f4)
  for the independent installer build.
- On Linux x64, keep `cf96c667` as the older bundle for rollback.
  Set `newer_bundle` to the verified `00ef48f4` Flatpak. Repeat the
  [combined Save and donor checks](#linux-x64-with-gnome), including
  the first transfer and the next writable start. Match the desktop,
  worker and Job Notebook with their own build receipts.

Use `b38fec32` as the earlier album recovery control.
On both x64 workers, [restore album membership during recovery](../../tools/rust-qa/prototype/README.md#restoring-membership-before-the-local-move).
Check the conflict on two fresh starts after a same-size edit with the
original file time. Save the edit outside the mirror and restore the
original bytes in place. Compare the next two starts with replacement
by another file containing identical bytes. Keep both mappings and the
second album copy throughout.

Use the [original archives](candidate-artifacts.md) for each control.
For a new package compare the program and test input hashes with its
own build receipts before reusing a result. In particular, repeat the
[notice inventory](../../tools/rust-qa/prototype/offline/notice-inventory.md)
with the [13 Linux and ten Windows files](rw02-combined-notices.md#xkb-and-parser-credits)
from `e9d077f7`. Check the expected
Cargo owner of each text in every target. Record outstanding license
decisions separately from these byte comparisons.

From the [source credit update](rw02-combined-notices.md#reviewed-author-comments-and-upstream-files)
onward, expect 20 upstream files per Linux package and 15 per Windows
package. Check the original comment locations against all four payloads
and the ring attribution map against the Linux link record. Keep the
earlier counts for the archived packages up to and including `47f0cd28`.
After `1782c07f`, compare the [REUSE file and additional comments](rw02-combined-notices.md#reuse-metadata-and-additional-author-comments)
with the authenticated source kit. Require the exact half declaration
on all targets and both test locations for x11rb-protocol on Linux.
When the [combined review](../../tools/rust-qa/combined-profile/review.json)
includes the [zbus-lockstep acknowledgement](../../tools/rust-qa/prototype/offline/notice-inventory.md#check-the-zbus-lockstep-readme-acknowledgement),
check the original 128 bytes in both Linux archives and the installed
payload. Verify the Windows inventories omit the crate. Compare with
`01d41985` and keep the historical grant open.

Use `fea47882` as the [manual scan control](../../tools/rust-qa/prototype/README.md#manual-scan-with-a-file-still-changing).
Require a single warning for the incomplete scan and a single completion
after a successful retry. Switch the paused editor between English and
German. Check the exact counts under the last scan heading on GNOME and
in the local Windows x64 editor. At `f6f4ace6` the German heading still
had an English error below it. Check the diagnostic under the current
heading before retrying. Keep the editor open for both language changes.
Use the [standalone Windows language trial](../../tools/rust-qa/windows-local/desktop-connection/README.md#manual-scan-in-two-languages-on-windows)
for the pending file. The portable login test checks the two saved
languages in separate profiles and leaves this additional test out.
At `e1b3b728` [the pointer path passed but Expand failed](../status.md#windows-manual-scan-and-language-control-at-e1b3b728).
In the successor require UI Automation to expand, collapse and reopen
the Language combo box in each direction without a pointer fallback.

Use the [installed Flatpak history comparison](../../tools/rust-qa/prototype/flatpak/README.md#existing-transfer-history-after-a-path-change)
with `6d89e7d4` as the failing control. Require two preserved rows in
upload-all and three in the named mirror. Check each standard path edit
and repeat both with a competing SQLite writer. A replacement directory
must leave the receipt in place until the original is restored.

Use `659dcc94` as the [queued Restart and Quit control](../../tools/rust-qa/prototype/gnome_quit_check.md#quit-and-a-queued-tray-restart).
Repeat the normal and busy schedules. Both must retain the saved album
and all three mappings with no fourth watcher. On local Windows x64,
include the tray restart check during the portable update.

Compare [large imports](../../tools/rust-qa/prototype/shipping-handover/imported_tombstone.md#large-first-backup)
with the `473eca1e` control. Check a replacement after an exact 120-second
mark with and without a settings change and repeat with a one-tick offset.
A substituted database must still prevent the upload.
For the [WAL comparison](../status.md#large-wal-imports-and-successor-recovery-at-47f0cd28)
use the same package and run the corrected worker with `--wal` and
`--large --wal`. Verify the original main database has the live row
and that the committed view has the removal mark. Compare the first
sealed snapshot and both scans with the standalone controls.

For [`fea47882`](candidate-artifacts.md#direct-folder-history-at-fea47882),
use the [original Windows workspace archive](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49133086262/artifacts/16684516984) and the
[two NTFS restart profiles](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#restart-after-importing-a-large-database).
Require the large donor, first seal and both local originals to survive
one replacement upload and a second scan without another transfer.
For the [localized diagnostics package](candidate-artifacts.md#localized-diagnostics-at-982ec3a9)
use the [matching Windows workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49140651969/artifacts/16687653123)
with SHA-256 `a1141fbf652c432b518aee429b16348417e4edcceca747d532e81cb29f713e26`.
For `e1b3b728` use the [Windows workspace from the same commit](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49143851721/artifacts/16689372041)
with SHA-256 `5f93d12ac17b73692076e80e4c55f82ede3b54a541cad26b678f876d8e580efb`.
Compare the 14 shared Python inputs with the [Linux transfer run](../status.md#large-imports-and-linux-recovery-at-e1b3b728)
before accepting the Windows results.
For `e9d077f7` use the [corresponding Windows workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49148573430/artifacts/16691101562)
with SHA-256 `4abaf90b7753668deb3c9fdc23353895a9e937ab494d3abc5c0a58ed0a8f2285`.
Verify the [XKB and parser credits](rw02-combined-notices.md#xkb-and-parser-credits)
on both Linux targets. Both Windows inventories should have the shared
permissions and credits without the Linux-only owners.

Use [a98ebe9e](candidate-artifacts.md#return-scope-and-cleanup-history-at-a98ebe9e)
for the [unsealed snapshot](../../tools/rust-qa/prototype/shipping-handover/imported_interruption.md)
and [backward clock](../../tools/rust-qa/prototype/shipping-handover/imported_clock.md)
controls. Confirm the two refused scans and both occupied generations.
Use `9334ec76` with `--links-control` for the two interrupted hard links.
With `473eca1e`, verify all nine cases, including both names of
each retained file, the new seal, refusal after a database substitution
and all seven generations after four restarts. Repeat the four link
cases with [committed WAL pages](../../tools/rust-qa/prototype/shipping-handover/imported_interruption.md#import-committed-wal-pages-before-the-two-hard-link-stops).
Compare the [packaged Linux results](../status.md#packaged-linux-restart-at-473eca1e)
with the separate [NTFS restart fixture](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md)
and its synthetic reservation. Leave the host and guest clocks unchanged.
Repeat the [native transfer suite](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#transfer-checks-in-the-same-standard-account)
including the separate single scan on both systems.

Use [8eb2be54](candidate-artifacts.md#first-scan-and-graphics-recovery-at-8eb2be54)
as the Linux [shared writer](../../tools/rust-qa/prototype/cleanup_open_writer.md)
control. Verify the replacement in one scan, a running watcher, the
stock GNOME Documents portal and the local NTFS transfer suite. Compare
the committed time, retention through a write with restored timestamp,
both server originals and the first quiet restart. Keep the old control
separate from the two earlier import and graphics checks.
Use the [Documents portal comparison](../../tools/rust-qa/prototype/flatpak/README.md#a-writer-outside-the-documents-portal)
without a development override on the replacement. Both providers
must preserve edits. The provider with shared locks must upload the edit
on the first scan after disabling deletion. Include the four
`--keep-after-upload` cases on the local NTFS guest.
Run [`--export-after-cleanup`](../../tools/rust-qa/prototype/cleanup_open_writer.md#export-the-selected-files-after-a-blocked-cleanup)
on the replacement. Check the selection warning before the desktop
export on both systems. Keep the two exported files and restart the
shipping application in a separate handover trial.

Use `c4612411` for the [first backup interruption](../../tools/rust-qa/prototype/shipping-handover/imported_interruption.md)
control. Compare the next package before and after the first seal,
including an identical database replacement after process loss.
Repeat the [pre-scan language change](../../tools/rust-qa/prototype/shipping-handover/imported_tombstone.md)
and the [cold graphics start](../../tools/rust-qa/prototype/gnome_first_device.md).
Check one refusal and two refusals separately from a later device loss.

Use the [0.2.2028 packages](candidate-artifacts.md#tray-focus-and-import-retry-at-25221fec)
as the prior Windows installer and Linux control for the
[29th profile import](../../tools/rust-qa/prototype/shipping-handover/receipt_limit.md).
The older Linux worker leaves an unpublished stage. Require an unchanged
parent and a successful retry on the replacement. Repeat the
[Japanese album edit](../../tools/rust-qa/prototype/shipping-handover/windows/product-ime.md)
on a fresh Windows desktop. Record Escape separately from commit, save,
reopen and capability restoration. Check the two-session
[service migration](../../tools/rust-qa/windows-local/desktop-connection/README.md)
with both packaged workers using the same profile.

Use the [0.2.2020 packages](candidate-artifacts.md#portable-startup-protection-at-db0ade09)
as the portable Linux startup control and Windows upgrade predecessor.
For the [tray focus failure](../status.md#windows-tray-focus-after-minimizing-at-df8cb56f)
run the same [Windows observer](../../tools/rust-qa/prototype/shipping-handover/windows/tray-minimized.md)
on the replacement release pair with matching Job Notebook. Require the
original foreground HWND and field focus without any observer activation.
Repeat the signed Linux startup check, second import, Settings return,
installed update and resource comparison on the same replacement revision.
Verify both independent x64 reference links and [native Linux source notices](../../tools/rust-qa/prototype/offline/native-provenance.md)
against that revision's original archives.
Compare the [eight Cargo lists](../../tools/rust-qa/prototype/offline/cargo-inventory.md)
with the portable notices and the compiler receipts. Review all duplicate
versions with their active parent requirements.

Use the [0.2.2017 packages](candidate-artifacts.md#desktop-shutdown-checks-at-df8cb56f)
as the desktop shutdown control. Repeat the [signed Linux startup check](../../tools/rust-qa/prototype/shipping-handover/legacy_reentry.md)
on the rebuilt pair. Verify the default and explicit profile while the
watcher holds the original settings. Run the signed second import, return
copy and installed Flatpak switch as separate trials. On Windows check
[minimized Close and pending Quit](../../tools/rust-qa/prototype/shipping-handover/windows/tray-minimized.md)
with Job Notebook, then retry NVDA with the corrected path. Track
the failed desktop reference link independently of the worker and MSI.

Use `5f8f3644` as the [early exit control](../status.md#closing-and-reopening-the-wayland-editor).
On the next shared release revision, run the [Close and Open pair](../../tools/rust-qa/prototype/gnome-rapid-activation.md)
and [Quit during login startup](../../tools/rust-qa/prototype/gnome-login-quit.md).
Check the draft, original watcher and new upload on Wayland, then check
the login file after restart. Move the [same window between scales](../../tools/rust-qa/prototype/gnome-mixed-dpi.md).
On both desktops check closing a minimized editor and Quit with a connection
check still pending. Verify tray, Job Notebook, login, resource limits and
the repeat import on the exact pair. The [first Windows reader attempt](../status.md#windows-screen-reader-cleanup-at-b97c7ae0)
did not establish a speech result. Check profile cleanup separately from
the program directory on the disposable disk.

The [0.2.2002 packages](candidate-artifacts.md#reserved-name-control-at-6fb3f711)
predate the [manual-name correction](../status.md#reserved-first-import-names-and-old-profiles).
On the next package repeat all five Linux first-import cases including
[`--case reserved --stage-from /older`](../../tools/rust-qa/prototype/shipping-handover/README.md#lose-the-first-registration-during-an-upload).
On Windows require both NTFS spellings to be refused before publishing
anything during the guided repeat. Use a fresh guest for each of the
[NVDA](../../tools/rust-qa/prototype/shipping-handover/windows/screen-reader.md),
[Japanese IME](../../tools/rust-qa/prototype/shipping-handover/windows/product-ime.md)
and [mixed DPI](../../tools/rust-qa/windows-local/desktop-connection/product-display.md)
trials. Retain the guest capability restoration result and the two
actual DPI readings in their respective reports.

Use the [0.2.1996 packages](candidate-artifacts.md#background-startup-control-at-b97c7ae0)
as controls for the [background startup correction](../status.md#tray-availability-during-background-startup).
On each replacement x64 desktop check initial visibility, tray restart,
activation, login startup, Job Notebook and the installed resource limits.
Repeat the [Linux import checks](../status.md#packaged-linux-imports-at-b97c7ae0)
and the Windows guided repeat import. For the isolated Windows share,
record the first native open error or successful marker read before
counting any product operations.

Use `9c2f5565` for the [manual first import and large directory controls](../status.md#manual-import-and-crowded-data-directory-at-9c2f5565).
Run [the three first registration cases and the repeat import](../../tools/rust-qa/prototype/shipping-handover/README.md#lose-the-first-registration-during-an-upload)
on the replacement. Require a single upload with the alternate data home,
refusal after shutdown in the same parent and a normal launch among
4,097 unrelated files. In the repeat case, verify the next import in
the original parent and a second data home after changing the donor
language. On Windows check the manual name with the
original NTFS identities and an unavailable transfer lock during the
guided second handover. Record the lock test separately from a live upload.

Use the [0.2.1978 packages](candidate-artifacts.md#first-registration-control-at-63f54660)
as controls. The x64 ProductCode is `{5A3C51E0-7BCC-5B98-BD65-168DC6F27D7C}`.
For the [first registration comparison](../../tools/rust-qa/prototype/shipping-handover/README.md#lose-the-first-registration-during-an-upload),
check two competing uploads on the original Linux worker and only one
on the replacement. Check both file IDs and 14 refusals in the
[Windows repeat handover](../../tools/rust-qa/prototype/shipping-handover/windows/README.md#missing-first-receipt-with-a-local-reservation).
Repeat the [GNOME comparison](../../tools/rust-qa/performance/product/README.md)
without other builds or a running guest. Keep the existing thresholds.

Use the [0.2.1965 packages](candidate-artifacts.md#import-interruption-control-at-dab7a4d5)
to reproduce the two [interrupted imports](../status.md#two-further-import-interruptions-at-dab7a4d5).
On the replacement worker, repeat the [Linux flush and WAL trials](../../tools/rust-qa/prototype/shipping-handover/README.md#import-an-updated-net-profile-on-gnome)
and the [Windows second import](../../tools/rust-qa/prototype/shipping-handover/windows/README.md#import-again-after-returning-to-wpf).
Verify the two pre-index records separately when the other one is
damaged. Check both names before registration with the original claim
set aside. Preserve the private copy and repeat the consent check.

The [first MSI pair with the Rust guard](candidate-artifacts.md#first-installer-with-the-rust-process-guard-at-77569b9f)
uses version 0.2.1948. The x64 ProductCode is
`{3D7C1986-4D6F-513A-97C6-8191794DD3E5}`. Check 0.2.1932 and the
standalone 0.1.4 predecessor on separate fresh guests. Use the x64
0.2.1948 ZIP and its matching receipt for both comparisons.

In both guided second imports, check the interrupted copy before
confirmation. Compare its path in the dialog and its identity after
the next restart on [GNOME](../../tools/rust-qa/prototype/shipping-handover/README.md#import-an-updated-net-profile-on-gnome)
and [Windows](../../tools/rust-qa/prototype/shipping-handover/windows/README.md#import-again-after-returning-to-wpf).
The older Windows and Linux workers at `0bbaf0d7` can leave a pending
third import with only a local reservation in the second profile.
Remove the initial registration temporarily and check that explicit
profiles cannot use the reserved paths.

Use `77569b9f` to reproduce the [disconnected registration](../status.md#disconnected-reservations-at-77569b9f).
For the replacement, require the four disconnected cases on the packaged
Linux worker and six refusals in the guided second import on both desktops.
Verify both registration file IDs and the resumed scan with the original
four mappings. Use `--check-build-language` with the portable Windows
trial to exercise the DE and EN keyboard paths on the local console.

Repeat the [offline predecessor and stage checks](../../tools/rust-qa/prototype/shipping-handover/README.md)
and the [installed X11 comparison](../../tools/rust-qa/performance/product/README.md)
on the replacement pair. Verify the [embedded MSI process check](../../tools/rust-qa/prototype/msi/process-guard.md)
against each architecture's build record before testing live refusal on x64.
Keep earlier package measurements and inventory records separate.

Use the [0bbaf0d7 packages](candidate-artifacts.md#successor-reservation-packages-at-0bbaf0d7)
for native verification after the reservation change. Pair the original
Linux x64 bundle with the separate host helper at `856a79d0`. Use the
Windows x64 0.2.1932 portable receipt and the matching workspace ZIP for
the [NTFS comparison](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md)
and the [private UNC check](../../tools/rust-qa/windows-local/desktop-connection/README.md#exercise-a-private-unc-share-on-the-fresh-windows-guest).
Use separate fresh guests for the 0.1.4 and 0.2.1917 predecessors.
The x64 0.2.1932 ProductCode is `{76B7CAC1-A752-5FF2-BBDC-04FDA96D3C25}`.

Use `08551812640401294e09668d7d0e70f6f52bc3ea` as a control for the
[active directory recovery and desktop performance checks](../status.md#packaged-import-and-graphics-checks-at-08551812).
Use its own verified x64 package receipts on each system. The separate
Linux host helper at `ab0b7922` accepts this precise Flatpak. Keep
the [installed comparison](../../tools/rust-qa/performance/product/README.md)
free of concurrent builds and VMs. Both products have the same two
scan launches per trial, with the original 25 ms cadence and thresholds.

Use the [recovery control](candidate-artifacts.md#recovery-control-at-bfeb00c3)
for the NTFS comparison with the [first replacement](candidate-artifacts.md#replacement-build-at-a531bdfd).
The [next control](candidate-artifacts.md#import-controls-at-448d53b9)
includes the repeated graphics recovery and WPF admission changes.
Use it to reproduce the [idle repaint and interrupted import failures](../status.md#installed-gnome-comparison-at-448d53b9).
For acceptance repeat the full x64 sequence on the same corrected revision.
For the original comparisons below use `182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d` with disposable
accounts, synthetic photos and an isolated Immich server. The
[acceptance record](acceptance.md#candidate-build-evidence) distinguishes
the automated results from the outstanding checks. This is a private
test build. The Flatpak uses the shipping ID. Never point either build
at a production profile or server.

Save the [original Actions archives](candidate-artifacts.md) and their SHA-256 values before the
historical 14-day retention period expires. For future builds observe
the [shorter program window](candidate-access-e2845a6c.md#retention-for-new-candidate-runs). Verify each download against the Actions
digest before extraction. Match the Git revision in the receipts, then
compare the installed files with the package inventory. Keep the results
under a fresh directory per run. Record OS, session, storage, GPU, scale,
build, timestamps, expected and actual outcomes. Keep credentials, settings,
database contents and raw desktop recordings out of issue reports.

## Windows x64

**Local Windows trials pending.** Start with the [e2845a6c handover](candidate-e2845a6c.md)
and [verified downloads](candidate-artifacts.md#named-imports-at-e2845a6c).
Use this revision's x64 ZIP and repeated build receipt for the
[current procedure](#current-windows-procedure). Record the observer
commit separately. Each [installed upgrade](#repeat-the-private-msi-upgrade)
needs a fresh guest. Never use `56a25007` as a target.

### Earlier Windows controls

For [`bc7b7918`](candidate-artifacts.md#windows-hidden-editor-at-bc7b7918)
use the verified ZIP and double-build receipt with the
[offline desktop batch](../../tools/rust-qa/windows-local/desktop-connection/README.md#offline-desktop-tests-from-one-cold-snapshot).
Keep the [paired exchange](../status.md#paired-windows-and-gnome-exchange-at-bc7b7918)
and both [installed upgrades](#repeat-the-private-msi-upgrade) on separate
fresh systems. The installed x64 ProductCode is
`{45F87F4C-C3F7-57F7-9932-0888A23BA479}` for version 0.2.2335.

For `1782c07f` use the [Windows workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49165585455/artifacts/16698745279)
with SHA-256 `02cfb97ac1b99fb6bc0501c39a967532c05594807d79e7c8042e8ea51030ed4d`.
Repeat both [large imports](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#restart-after-importing-a-large-database)
and verify [all three Save positions](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#import-a-newer-profile-after-an-interrupted-save)
including the linked original. The [Linux comparison](../status.md#large-imports-and-combined-recovery-at-1782c07f)
checks the two sides of the exchange. Use another clean guest to check
[two confirmations after WPF transfers](../../tools/rust-qa/prototype/shipping-handover/windows/repeat-import-changed-donor.md).
Reconcile the saved login shortcut against the previous working profile,
the preserved copy and the newly confirmed destination.

For `600e58ab` use the [Windows workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49163138264/artifacts/16697346273)
with SHA-256 `393454eb2be8150b0c64cb8f112214b031597b6971797ad704c07467642dfe67`.
Use the [three NTFS profiles](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#restart-after-importing-a-large-database)
on a fresh encrypted disk. Compare all mapping and account fields,
row IDs, timestamps, settings and the reservation on both starts.
Use the [Linux removal marks](../status.md#large-imports-and-settings-recovery-at-600e58ab)
as a separate comparison. Check the [guided second import](../../tools/rust-qa/windows-local/desktop-connection/README.md#repeat-the-import-after-wpf-transfers)
on the standard desktop after returning to WPF.

For `78c47669` use the [Windows workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49155964593/artifacts/16694168286)
with SHA-256 `7c679181ffd72ab32c5f1986d41f54a4796f320ab9619027d06fa52a2121c0cb`.
Repeat the [NTFS comparison](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#restart-after-importing-a-large-database)
with three separate profiles. Require both the standalone and the
WAL-only large removal marks. Compare each replacement and its
original donor after two starts with the [Linux result](../status.md#large-imports-on-linux-at-78c47669).
Use the [two MSI upgrade pairs](../status.md#package-checks-at-78c47669)
in separate guests for 0.2.2121 and standalone 0.1.4 to 0.2.2126.
Independently check the [compiler disc](../../tools/rust-qa/prototype/offline/windows/README.md)
and [MSI disc](../../tools/rust-qa/prototype/msi/offline-msi.md#preparation-at-78c47669)
in disconnected guests.

For [47f0cd28](candidate-artifacts.md#accessible-settings-lists-at-47f0cd28)
use [the matching workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49152485266/artifacts/16692696897)
with SHA-256 `18a7498212703e04443ceb27f6bf6f5972ad6be98224d32667a17fdf294cb3ed`.
The [installer input review](../status.md#package-checks-at-47f0cd28)
matched both upgrades to 0.2.2121. Use 0.2.2113 and standalone 0.1.4
as separate predecessors. The [hosted replay](../status.md#independent-x64-reconstruction-at-47f0cd28)
does not establish that either installer works in the guest.

For [e9d077f7](candidate-artifacts.md#xkb-and-parser-credits-at-e9d077f7)
upgrade 0.2.2105 to 0.2.2113. Start again in a separate guest from
standalone 0.1.4. The [host checks](../status.md#package-checks-at-e9d077f7)
matched both inputs. Verify the live refusals, both repairs, the upgrade
after Quit and retained history after removal. Rebuild the
[offline MSI](../../tools/rust-qa/prototype/msi/offline-msi.md#preparation-at-e9d077f7)
on a third disk.

For [e1b3b728](candidate-artifacts.md#seven-upstream-files-at-e1b3b728)
use the [0.2.2099 predecessor](candidate-artifacts.md#localized-diagnostics-at-982ec3a9)
for 0.2.2105. Repeat with standalone 0.1.4 in a separate guest. The
host verifier matched both pairs to the new portable ZIP. Check both
repairs, refusal while either process is running, the normal upgrade
after Quit and the retained history after removal. Keep the
[offline MSI comparison](../../tools/rust-qa/prototype/msi/offline-msi.md#preparation-at-e1b3b728)
separate from these two trials.

For [fea47882](candidate-artifacts.md#direct-folder-history-at-fea47882),
use 0.2.2079 from [6d89e7d4](candidate-artifacts.md#tray-restart-and-quit-at-6d89e7d4)
as the predecessor for 0.2.2091. Repeat with standalone 0.1.4 on a
second fresh disk. Both pairs passed the [host verifier](../../tools/rust-qa/windows-local/desktop-connection/candidate_msi_pair.py)
with the 0.2.2091 portable ZIP and receipt. Require both live refusals,
both repairs and the saved history after removal. Keep the older
examples below on their own package revisions.

For [659dcc94](candidate-artifacts.md#large-import-recovery-at-659dcc94),
run the [private installer comparison](#repeat-the-private-msi-upgrade)
from 0.2.2061 to 0.2.2071, then from 0.1.4 to 0.2.2071 on a separate
fresh disk. The host verified both installer and receipt pairs against
the new portable ZIP. Check the two live refusals, both repairs, all
three mappings and the saved history after uninstall. Keep the
[offline assembly](../../tools/rust-qa/prototype/msi/offline-msi.md#preparation-at-659dcc94)
separate from these installation checks.

For `473eca1e` use the [0.2.2061 successor](candidate-artifacts.md#interrupted-backup-publication-at-473eca1e)
and the 0.2.2038 predecessor from `c4612411`. Repeat the
[private installer comparison](#repeat-the-private-msi-upgrade)
with this pair and its own 0.2.2061 portable ZIP and receipt. Use
a separate fresh guest for 0.1.4 to 0.2.2061. Both input pairs passed
the host verifier. Keep the following older examples bound to their
original revisions.

For the earlier replacement comparison use 0.2.1877 as the predecessor and 0.2.1895
as the successor. Run the separate 0.1.4 to 0.2.1895 comparison on a new
disk. In both cases use the successor's own ZIP and receipt. The x64
0.2.1895 ProductCode is `{7E3733A2-435D-59E3-AEDD-880CADCAD340}`.
For the original 0.2.1877 check, use revision
`182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d` and ProductCode
`{2DFF1320-AE0D-5E5D-AA59-61CC789818F2}`. The PowerShell example
below checks 0.2.2526.

### Current Windows procedure

Use the [Server 2025 Desktop Experience VM guide](../../tools/rust-qa/windows-local/README.md)
and a healthy backing on reliable storage. Exclude both backing chains
with recorded Btrfs errors. Use a standard account for desktop operation.
Keep MSI administration in the disposable VM.

Extract the [x64 payload, compiler, sources and final MSI](../../tools/rust-qa/prototype/msi/README.md#compile-a-current-x64-and-experimental-arm64-pair)
from the [Windows run](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456759)
following the handover. Keep `windows-package.json` with the ZIP and use
the separate `desktop-consumer-windows-x64` build for Job Notebook.

Run from the Linux checkout with Bash. Use the verified German Windows
Server 2025 x64 Desktop Experience ISO and embedded Python ZIP as
`windows_iso` and `python_zip`. Reserve at least 51 GiB of healthy local
storage for each encrypted VM and run one VM at a time. Use only disposable
profiles, synthetic media and the local Immich peer. Set `vc_redist_x64`
to the signed installer for the MSVC predecessors. Keep it out of the
fresh LLVM-MinGW launch and MSI upgrade tests.

```bash
set -euo pipefail
umask 077
revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243
controls="$PWD/artifacts/rust/prototype"
area="$controls/$revision/cloud-50667456778"
vm=tools/rust-qa/windows-local/desktop-connection
driver="$vm/install.py"
product_zip="$area/windows-payload-x64/immich-folder-watch-windows-x64.zip"
package_receipt="$area/windows-payload-x64/windows-package.json"
notebook_compiler_output="$area/desktop-consumer-windows-x64"
mkdir -p "$area/checks"
results=$(mktemp -d "$area/checks/windows-XXXXXXXX")
echo "$results"
python3 -B "$driver" "$windows_iso" "$python_zip" "$product_zip" "$package_receipt" \
  "$results/clean" --trial three-folders --storage encrypted-local --system-ucrt
```

For this trial and the next portable update, use a second terminal and
the host's printed `scratch` directory. Set `new_evidence` there to the
absolute path of the current run (`$results/clean` or `$results/portable-login`).
When `desktop-ready.json` appears, use the [three-folder observer](../../tools/rust-qa/windows-local/desktop-connection/README.md#three-folder-modes).

```bash
touch "$scratch/load-observer"
# Wait for observerDiscSha256 and seven photo digests in inputs.json.
python3 -B tools/rust-qa/windows-local/desktop-connection/three_folder_peer.py \
  "$scratch/immich.sock" "$new_evidence"
```

The [fresh desktop](../../tools/rust-qa/windows-local/desktop-connection/README.md#portable-start-on-a-fresh-windows-desktop)
must launch twice through the packaged starter without a download prompt.
Check the explicit and default profiles, six server checkpoints and five
editor and worker observations of `C:\Windows\System32\ucrtbase.dll`.
Require the same system DLL before and after the trial, no VC installation,
normal Quit and complete guest cleanup.

1. Repeat the [LLVM-MinGW and starter reconstruction](../../tools/rust-qa/prototype/offline/windows/README.md#rebuild-the-llvm-mingw-applications-and-native-starter).
   Compare both applications and the starter against this revision's original digests.
2. Follow the [portable login update](../../tools/rust-qa/windows-local/desktop-connection/README.md#updating-the-portable-directory-with-login-startup-enabled).
   Use the [0caf8165 ZIP and receipt](candidate-artifacts.md#source-built-installer-at-0caf8165)
   from the additional MSVC control in the transfer. Use a fresh VM and private peer.

   ```sh
   control=windows-payload-x64-0caf81653c615fa148419f7e68d19b46aa8a39ba.zip
   echo "1404bdeb8a18fb6f635ae5edcec5f099413b28d25f5bfab504a2575e5e4e16fb  $area/extra/$control" | sha256sum --strict --check -
   previous=$(mktemp -d "$area/checks/msvc-XXXXXXXX")
   unzip -q "$area/extra/$control" -d "$previous"
   previous_zip="$previous/immich-folder-watch-windows-x64.zip"
   previous_receipt="$previous/windows-package.json"
   echo "018fc3ae3b3668e01b55553a065157d7dc416f565f2c3716f7a932fe328a1348  $previous_zip" | sha256sum --strict --check -
   echo "9c02c9ed120f671b900e6b9471d890e3b2414117a7e53f4ae2e855466fa2b7c9  $vc_redist_x64" | sha256sum --strict --check -
   python3 -B "$driver" "$windows_iso" "$python_zip" "$product_zip" "$package_receipt" "$results/portable-login" \
     --trial three-folders --storage encrypted-local \
     --portable-update-from "$previous_zip" "$previous_receipt" "$vc_redist_x64" \
     --check-launch-aliases --check-portable-login-peer --check-cleanup-permissions \
     --consumer-build "$notebook_compiler_output"
   ```

   Expect system VCRUNTIME140 in the predecessor and system UCRT in
   the relocated editor and worker. Verify the Startup shortcut, one writer
   after sign-in, all five asset IDs and a new upload. Check the hidden
   job, independent settings, tray activation, Quit and restart of both
   applications.
3. Exercise the [installed update](../../tools/rust-qa/prototype/msi/README.md#exercise-an-installed-update)
   from the [previous standalone 0.1.4 MSI](../status.md#private-windows-x64-installer)
   with SHA-256 `229326ecac51f4f6ad9d2dad862c733888819040630ac8cee1e45757c9e46374`.
   Confirm refusal during
   active monitoring, repair of a missing worker, a clean upgrade after
   Quit, the expected Start menu entry and [Event Viewer messages](../../tools/rust-qa/prototype/msi/README.md#native-messages-in-the-windows-event-viewer).
   Disable login startup, uninstall and check that registration and
   binaries are gone while settings, photos and transfer history remain.
   The private 0.2 series does not upgrade the published WPF product.
   Keep the separate WPF and service migration recipes bound to their
   approved packages. Never substitute this MSI for a pinned helper input.
4. Check NTFS junctions, mixed-case paths, alternate spellings of the
   import staging name and the retired service profile. Exercise a second
   session belonging to the same user, including old and new processes.
   Verify [writer exclusion](rw02-cross-session.md) and graceful stop.
5. On local NTFS use the [same-revision workspace and native observer](../../tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md)
   to run the workspace test
   `unlink_windows::tests::query_the_original_object_through_move_and_removal_of_both_names`.
   Confirm that the held object reports a remaining accessible link until
   the final name disappears. Record any OS error and the operation that
   triggered it. Run the [large album tests](../../tools/rust-qa/prototype/README.md)
   with immediate and delayed move, a surviving link and cancellation of
   a pending deletion. Only a confirmed final unlink may trash the asset.

Use the [x64 workspace](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456696/artifacts/17383157024)
and [original upload peer](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49699946393/artifacts/16956025900)
in `$area/extra` from the [verified transfer](candidate-e2845a6c.md#verify-the-transfer). Place the [8fb49b5 clock control](candidate-07e3a7ef-parity.md#windows-x64)
under `$controls/8fb49b5/windows-x64`.

```bash
peer="$area/extra/windows-payload-x64-ebfbe9f5d7c3e378711365d47216f0a448ed8cdc.zip"
echo "e813cfb20badcaa613a648345aeb04ec06522108f440238712ac90e0ace821c1  $peer" | sha256sum --strict --check -
export IFW_NTFS_PEER_CONTROL="$results/peer"
unzip -q "$peer" -d "$IFW_NTFS_PEER_CONTROL"
workspace_zip="$area/extra/rust-workspace-windows-x64-$revision.zip"
actions_sha256=e7441f8353ba73304181d120527e9f609fc2b20c7f548d3fa11e91cb20aec01e
python3 -B "$driver" "$windows_iso" "$python_zip" "$product_zip" "$package_receipt" \
  "$results/ntfs" --storage encrypted-local --guest-ram-mib 4096 \
  --trial ntfs-unlink --unlink-workspace "$workspace_zip" "$actions_sha256"
cases=(session-end clock-notifications album-names desktop-consumer)
inputs=("$product_zip" "$package_receipt" "$results/windows-desktop")
python3 -B "$vm/snapshot_batch.py" "$windows_iso" "$python_zip" "${inputs[@]}" \
  "${cases[@]}" --controls "$controls" --ram 3072
python3 -B "$vm/verify_snapshot_batch.py" "${inputs[@]}" "${cases[@]}" \
  --controls "$controls" --ram 3072
```

Expect one late upload after sign-out, clock recovery, distinct album
mappings and independent Job Notebook settings. Run the [18 additional
offline and Immich cases](../../tools/rust-qa/windows-local/desktop-connection/README.md#additional-offline-and-immich-tests-from-a-cold-snapshot)
with `windows_package="$product_zip"`, `windows_receipt="$package_receipt"`
and `new_evidence="$results/mixed"`. Require replay to verify saved transfer
history, private peer cleanup and guest shutdown. Run [device loss](device-recovery-e2845a6c.md) separately from these 22
cases. If the earlier clock control is missing, [split the four
cases](candidate-e2845a6c.md#windows-x64) and report the gap.

### Repeat the private MSI upgrade

Run this additional check on a fresh VM. Keep the 0.1.4 compatibility
trial above separate. Extract the [0.2.2518 predecessor](candidate-artifacts.md#wix-database-at-6860e960)
and [0.2.2526 candidate](candidate-artifacts.md#named-imports-at-e2845a6c)
into separate directories. Verify both archive and package digests.
Set `old` and `new` to those directories. Use the 0.2.2526 portable
ZIP and `windows-package.json` for both runs. The previous
[0.2.2264](candidate-artifacts.md#flatpak-login-and-notifications-at-37a79e77)
to [0.2.2269](candidate-artifacts.md#additional-source-credits-at-2d37d918)
comparison uses its own successor ZIP and receipt. The earlier 0.2.1870 to
0.2.1877 comparison belongs to the [cloud controls](candidate-artifacts.md#private-cloud-test-copies).

Follow the [VM observer procedure](../../tools/rust-qa/windows-local/desktop-connection/README.md#test-the-two-private-x64-candidate-installers)
during installation. When `desktop-ready.json` appears, run
`touch "$scratch/load-observer"` in the second terminal using the new
scratch path. Run the verifier after shutdown. Leave the VC++ installer out
of the 0.2.2518 to 0.2.2526 trial. Require `vcInstalled` false and both
registry views empty in `installer/runtime.json`. The system
`ucrtbase.dll` SHA-256 must match `systemUcrtSha256` in each of the
seven stage receipts.

```sh
vm=tools/rust-qa/windows-local/desktop-connection
msi_evidence="$results/upgrade"
python3 -B "$vm/install.py" "$windows_iso" "$python_zip" "$product_zip" "$package_receipt" "$msi_evidence" \
  --trial prototype-msi --storage encrypted-local --guest-ram-mib 3072 \
  --prototype-ucrt-inputs "$old/prototype.msi" "$old/build.json" \
    "$new/prototype.msi" "$new/build.json"
python3 -B "$vm/prototype_msi_disc.py" "$msi_evidence"
```

For the second guest, set `standalone` to the directory containing the
original 0.1.4 `prototype.msi` and `build.json`. Supply the verified
VC++ installer for this MSVC predecessor. Repeat the `load-observer`
step with the new scratch directory.

```sh
msi_evidence="$results/standalone"
python3 -B "$vm/install.py" "$windows_iso" "$python_zip" "$product_zip" "$package_receipt" "$msi_evidence" \
  --trial prototype-msi --storage encrypted-local --guest-ram-mib 3072 \
  --prototype-candidate-inputs "$standalone/prototype.msi" "$standalone/build.json" \
    "$new/prototype.msi" "$new/build.json" "$vc_redist_x64"
python3 -B "$vm/prototype_msi_disc.py" "$msi_evidence"
```

Check for Installer error 1603 during the two deliberate live-process trials.
For a package with the Rust process guard, check both the open editor
and the watcher alone. Verify the same worker PID, start time, shortcut,
photos and history before and after the second refusal.
Both repairs must restore the worker and message DLL. Check the owner
of the event source after each operation. Require three distinct uploads
and unchanged original files, settings and transfer records after removal.

### Verify the Windows installation

After the upgrade and again after repairing the new version, run this
read-only comparison in 64-bit PowerShell from the directory containing
the verified x64 `prototype.msi` and `build.json`. Both input hashes must
match. Require eleven files with the exact names in the application
directory, including hidden entries in the count. Reject reparse points
on the two input files, the two installation directories and the twelve
installed files. Other shared components may coexist in Common Files.
For historical VM evidence use the observer revision that created it.
Check the version and product code
in Windows Installer separately. Match the template, modified WiX generator,
SDK and compiler to the verified successor receipt. For a separate
check of the installed predecessor, use its [original helper](../../tools/rust-qa/windows-local/desktop-connection/prototype_msi_installed_2518.ps1).
The check also opens the installed notice archive read-only. Require one exact copy of each pxfm, Vello,
MinGW-w64 and LLVM attribution, the LGPL reference, the Rust runtime
credits, the ABNF grant with its IETF Trust Legal Provisions reference,
and the indexed division notice with both BSD grants.
Keep the older test helpers pinned to
their respective historical packages.

The [guest observer](../../tools/rust-qa/windows-local/desktop-connection/prototype_msi_installed.ps1)
runs the comparison for this revision from the protected new MSI directory.
The [installer supervisor](../../tools/rust-qa/windows-local/desktop-connection/prototype_msi_system.py)
also queries Windows Installer for the version registered under the product code.
Require `installedCheck.msiExportMatched` in both `upgrade.json` and
`repair-update.json`. On the isolated x64 guest the named export
`MsiSetPropertyW` must resolve to the same address as ordinal 145
in the system MSI library.
The [WiX declaration](../../tools/rust-qa/prototype/msi/NativeEventLog.wxs)
places the event resource in the shared 64-bit Common Files folder.

```powershell
$ErrorActionPreference = 'Stop'
function Assert-DirectItem([string]$path, [bool]$directory = $false) {
    $item = Get-Item -LiteralPath $path -Force
    if ($item.PSIsContainer -ne $directory -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Unexpected type or linked path at $path"
    }
}
Assert-DirectItem .\prototype.msi
Assert-DirectItem .\build.json
if ((Get-FileHash -LiteralPath .\prototype.msi).Hash -ne 'ea46cf2f49b6ba6db53ab561aaaa81f4d3d0571d4f0177fcb2d274a463755eff' -or
    (Get-FileHash -LiteralPath .\build.json).Hash -ne '052ddd22895152515ad2541beef7595b7d8b589d46747d838280600ce735c75c') {
    throw 'Unexpected installer input'
}
$record = Get-Content -LiteralPath .\build.json -Raw | ConvertFrom-Json
if ($record.revision -ne 'e2845a6cfe4b4f342c2170cfa41317ab2933a243' -or
    $record.productCode -ne '{A47BC22C-DF79-5202-9C06-FBFCF36AE8DD}' -or
    $record.sdkSha256 -ne '2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0' -or
    $record.sourceBinder.host -ne 'x64' -or
    $record.PSObject.Properties.Name -contains 'utilSha256' -or
    @($record.sourceBinder.PSObject.Properties).Count -ne 5 -or
    $record.sourceBinder.creator -cne 'WiX Dev Build (6.0.2.0)' -or
    $record.sourceBinder.sourceSha256 -ne '9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30' -or
    $record.sourceBinder.generatorSha256 -ne '53d3398cb0d43bb597f7cdb1630f43ae87f15d2263e743ba36c4642ac9a21e01' -or
    $record.processGuard.revision -ne $record.revision -or
    $record.processGuard.sha256 -ne '89c249c0f7ae67db9c6d8d1ad84c306a115d2d69895a46e29a4b82e0f3483657' -or
    $record.processGuard.repeatedSha256 -ne $record.processGuard.sha256 -or
    $record.processGuard.importBuilderSha256 -ne '793e2a744bf8b89dfdb07452c9f5915554cfd346835d4951b2b3ec138badac8d' -or
    $record.processGuard.PSObject.Properties.Name -contains 'sdkImportLibrarySha256' -or
    @($record.processGuard.generatedImportSha256.PSObject.Properties).Count -ne 2 -or
    $record.processGuard.generatedImportSha256.'kernel32.dll' -ne 'c1d8938bd0d25552b90fc6658fa7f62ee4526ceb868617828b3f46ef9555011b' -or
    $record.processGuard.generatedImportSha256.'msi.dll' -ne '0604b3c73a69239a1e69189653edf28c4d3b3ccbf6af850587b0ddb415a7917f' -or
    (@($record.processGuard.imports.'msi.dll') -join ',') -cne 'MsiSetPropertyW' -or
    $record.templateSha256 -ne '9d7e9556451fb2d85b1f70559f46e5a073a7f0eea12332a46d62dc80903e8a53' -or
    $record.applicationTarget -ne 'x86_64-pc-windows-gnullvm' -or
    $record.sourceBinder.compilerSha256 -ne 'a4f739ab7144cf1c420dcf3d2c377ea992fedfb72f0abb6b535bd537c5bb6b94' -or
    $record.version -ne '0.2.2526' -or $record.architecture -ne 'x64') {
    throw 'Unexpected installer receipt'
}
$installed = Join-Path $env:ProgramFiles 'Immich Folder Watch Rust Prototype'
Assert-DirectItem $installed $true
$expected = @($record.files.PSObject.Properties)
$actual = @(Get-ChildItem -LiteralPath $installed -Force)
if ($expected.Count -ne 11 -or $actual.Count -ne 11) { throw 'Unexpected file inventory' }
foreach ($entry in $expected) {
    if ($actual.Name -cnotcontains $entry.Name) { throw 'Unexpected file inventory' }
    $file = Join-Path $installed $entry.Name
    Assert-DirectItem $file
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $entry.Value) {
        throw "Unexpected file content in $file"
    }
}
$shared = Join-Path $env:CommonProgramFiles 'Immich Folder Watch'
Assert-DirectItem $shared $true
$dll = Join-Path $shared $record.eventMessages.name
Assert-DirectItem $dll
if ((Get-FileHash -LiteralPath $dll -Algorithm SHA256).Hash -ne $record.eventMessages.sha256) {
    throw 'Unexpected event message library'
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$credits = @{
    'repository/docs/rust/windows-division-notice.txt' = '98f5cf62d06475ed574207a73c0abafd645e37dcec46eb810b25d6ad1c71465c'
    'repository/rust/audit/notices/rust-runtime-credits.txt' = '255666dd04fbb2f5549d820ce947ca808b3a89a0ce45910049b66bbb273735e3'
    'repository/rust/audit/notices/native-supplement.md' = '0b941eb4ca6a7058b557598a8aa4682bfbcf65c3f5dbbd775460daa15119c419'
    'repository/rust/audit/notices/mingw-w64-COPYING.MinGW-w64-runtime.txt' = '1db8da07b436c68833c0673ffee3d9fcb2526047f3820b81661865dfedc79a1f'
    'repository/rust/audit/notices/mingw-w64-COPYING' = '99a69660981156c21336fdb5661f89341b013c94e4bf9e1c7467b4745718397f'
    'repository/rust/audit/notices/mingw-w64-DISCLAIMER' = '039ed6b4f31bb7fb97e733170b58cc435335352e4745734fcfd113877fdaf340'
    'repository/rust/audit/notices/mingw-w64-DISCLAIMER.PD' = '87f33608570312a0f2a9745edcb2527275df813b13982e8c3b3f893d88a4141a'
    'repository/rust/audit/notices/mingw-w64-credits.txt' = '5ac099477f676dfe026931bc126040f532dfec38cd1a0eaa0552758289573f49'
    'repository/tools/rust-qa/portal-reference/LICENSE.upstream-LGPL-2.1.txt' = '5749785c8bdefafcb5d798270ed0a967036fe2ca63dcedade1627565dfef81d2'
    'repository/rust/audit/notices/llvm-23.1.8-libunwind-LICENSE.TXT' = 'b5efebcaca80879234098e52d1725e6d9eb8fb96a19fce625d39184b705f7b6d'
    'repository/rust/audit/notices/llvm-23.1.8-clang-LICENSE.TXT' = 'ebcd9bbf783a73d05c53ba4d586b8d5813dcdf3bbec50265860ccc885e606f47'
    'repository/rust/audit/notices/pxfm-credits.txt' = 'e34eb34dd9f9c7c5d76fa45443a39a89b209a22d0201aa26007d1e1fb4fec8e8'
    'repository/rust/audit/notices/vello-credits.txt' = 'ef11e0e5e9647ebbb86aa4ab0780621750965ecdf7f8c3e23ff9d385f633b574'
}
$notices = [IO.Compression.ZipFile]::OpenRead((Join-Path $installed 'third-party-notices.zip'))
try {
    function Get-CreditEntry([string]$name) {
        $items = @($notices.Entries | Where-Object { $_.FullName.Replace('\', '/') -eq $name })
        if ($items.Count -ne 1 -or $items[0].FullName -cne $name) {
            throw "Missing or ambiguous installed attribution for $name"
        }
        return $items[0]
    }
    $index = Get-CreditEntry 'NOTICE.txt'
    $reader = [IO.StreamReader]::new($index.Open())
    try {
        $division = 'repository/docs/rust/windows-division-notice.txt'
        $lines = @($reader.ReadToEnd() -split '\r?\n' | Where-Object { $_.Replace('\', '/') -eq $division })
        if ($lines.Count -ne 1 -or $lines[0] -cne $division) {
            throw 'Missing or ambiguous installed attribution in NOTICE.txt'
        }
    } finally { $reader.Dispose() }
    foreach ($name in $credits.Keys) {
        $stream = (Get-CreditEntry $name).Open()
        try {
            if ((Get-FileHash -InputStream $stream -Algorithm SHA256).Hash -ne $credits[$name]) {
                throw "Changed installed attribution for $name"
            }
        } finally { $stream.Dispose() }
    }
} finally { $notices.Dispose() }
'All twelve installed files match the verified build receipt.'
```

## Linux x64 with GNOME

### GNOME at e2845a6c

**Local trials pending.** Use only the original x64 files from
[Linux run 50667456778](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456778).
Confirm the [original archive digests](candidate-artifacts.md#named-imports-at-e2845a6c).
Run the observers from the updated `rewrite/rust` checkout. Record its
commit separately. Follow the [transfer verification](candidate-e2845a6c.md#verify-the-transfer)
to extract the portable, Flatpak and Linux input archives below `$area`.
Keep the predecessor ZIPs under `previous` for the [signed trial](#signed-update-at-e2845a6c).
Use a disposable account, synthetic photos and a fresh output path for each run.

```bash
set -eu
umask 077
revision=e2845a6cfe4b4f342c2170cfa41317ab2933a243
area="$PWD/artifacts/rust/prototype/$revision/cloud-50667456778"
qa=tools/rust-qa/prototype
login_case=test_named_candidate
fp=$qa/flatpak
results=$(mktemp -d "$area/checks.XXXXXXXX")
git rev-parse HEAD > "$results/observer-revision"
archive="$area/rust-portable-x86_64/immich-folder-watch-linux-x64.tar.gz"
bundle="$area/rust-flatpak-x86_64/immich-folder-watch.flatpak"
receipt=33452c892a73844b012d4e565f8b6dace97222bf3f5dec8f62c200431a7b4bb8
printf '%s  %s\n' "$receipt" "${bundle%/*}/build.json" \
  307239585e618e20ad6657d302e8837bb1495e55fcb9dd705c0526fb10346713 "$bundle" \
  3dbf1289448fd81513c9a674582526973a0a8cace5555c10b3078ecc4952dd08 "$archive" | sha256sum --strict --check -
tar -xzf "$archive" -C "$results"
bin="$results/immich-folder-watch-linux-x64"
(cd "$bin" && sha256sum --strict --check SHA256SUMS)
test "$(cat "$bin/REVISION.txt")" = "$revision"
exe="$bin/immich-folder-watch"
worker="$bin/immich-folder-watch-worker"
```

Compare the shared native supplement, including the IETF Trust
reference and code grant, to the package source. Confirm that the
Windows x64 division notice is absent from the Linux archive.

```bash
native=rust/audit/notices/native-supplement.md
unzip -p "$bin/third-party-notices.zip" "repository/$native" > "$results/native.md"
git show "$revision:$native" | cmp - "$results/native.md"
unzip -Z1 "$bin/third-party-notices.zip" > "$results/members"
if grep -Fxq 'repository/docs/rust/windows-division-notice.txt' "$results/members"; then exit 1; fi
```

Continue directly with the [desktop trials](#native-and-installed-gnome-checks)
using these variables. Skip the historical setup below.

### GNOME at 6860e960

**Local trials pending.** Use only the original x64 files from
[Linux run 50641816357](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50641816357).
Confirm the [original archive digests](candidate-artifacts.md#wix-database-at-6860e960).
Run the observers from the updated `rewrite/rust` checkout. Record its
commit separately. Follow the [transfer verification](candidate-6860e960.md#verify-the-transfer)
to extract the portable, Flatpak and Linux input archives below `$area`.
Keep the predecessor ZIPs under `previous` for the [signed trial](#signed-update-at-6860e960).
Use a disposable account, synthetic photos and a fresh output path for each run.

```bash
set -eu
umask 077
revision=6860e9607a6d1a4e52ca5ead4f8699ad35b927c0
area="$PWD/artifacts/rust/prototype/$revision/cloud-50641816357"
qa=tools/rust-qa/prototype
login_case=test_database_candidate
fp=$qa/flatpak
results=$(mktemp -d "$area/checks.XXXXXXXX")
git rev-parse HEAD > "$results/observer-revision"
archive="$area/rust-portable-x86_64/immich-folder-watch-linux-x64.tar.gz"
bundle="$area/rust-flatpak-x86_64/immich-folder-watch.flatpak"
receipt=e890248b271bb0f85412253b2df3afc080d593c56d59819190e094f7db5795ab
printf '%s  %s\n' "$receipt" "${bundle%/*}/build.json" \
  0933d83a812a5a1d583b2c9fe12780e06f951b34fe50c9345674f8a30e9b3f3c "$bundle" \
  0aef0d8458dcb1100bc015182c791ea44e945b455b46e83606c2b8e5529e57f8 "$archive" | sha256sum --strict --check -
tar -xzf "$archive" -C "$results"
bin="$results/immich-folder-watch-linux-x64"
(cd "$bin" && sha256sum --strict --check SHA256SUMS)
test "$(cat "$bin/REVISION.txt")" = "$revision"
exe="$bin/immich-folder-watch"
worker="$bin/immich-folder-watch-worker"
```

Compare the shared native supplement, including the IETF Trust
reference and code grant, to the package source. Confirm that the
Windows x64 division notice is absent from the Linux archive.

```bash
native=rust/audit/notices/native-supplement.md
unzip -p "$bin/third-party-notices.zip" "repository/$native" > "$results/native.md"
git show "$revision:$native" | cmp - "$results/native.md"
unzip -Z1 "$bin/third-party-notices.zip" > "$results/members"
if grep -Fxq 'repository/docs/rust/windows-division-notice.txt' "$results/members"; then exit 1; fi
```

Continue directly with the [desktop trials](#native-and-installed-gnome-checks)
using these variables. Skip the historical setup below.

### GNOME at 35097ab0

**Historical control.** The signed transition at this revision requires
the helper checkout at `8158e5d4`. Use the original x64 files from
[Linux run 50623587776](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50623587776).
Confirm the [original archive digests](candidate-artifacts.md#division-credits-at-35097ab0).
Run the observers from the updated `rewrite/rust` checkout. Record its
commit separately. For this procedure extract the verified portable and
Flatpak Actions archives below `$area` into their respective artifact
directories, preserving the original filenames. Use a disposable account,
synthetic photos and a fresh output path for each run.

```bash
set -eu
umask 077
revision=35097ab0763ca096a4f72f31693caed26507bf6c
area="$PWD/artifacts/rust/prototype/$revision/cloud-50623587776"
qa=tools/rust-qa/prototype
login_case=test_division_candidate
fp=$qa/flatpak
results=$(mktemp -d "$area/checks.XXXXXXXX")
git rev-parse HEAD > "$results/observer-revision"
archive="$area/rust-portable-x86_64/immich-folder-watch-linux-x64.tar.gz"
bundle="$area/rust-flatpak-x86_64/immich-folder-watch.flatpak"
receipt=bb0a8c1b7beddbf34bf58870b21232cef69d7222fcf87c0219e90c249b2da3aa
printf '%s  %s\n' "$receipt" "${bundle%/*}/build.json" \
  a5466d8bdc8e28b6f0396ee60380fe67aad08f2cca627529638ab7f358fbfcb5 "$bundle" \
  c4f699a4194f8fca084b2af522836b68eff15a22bd33ff97c4ae47ac75940c15 "$archive" | sha256sum --strict --check -
tar -xzf "$archive" -C "$results"
bin="$results/immich-folder-watch-linux-x64"
(cd "$bin" && sha256sum --strict --check SHA256SUMS)
test "$(cat "$bin/REVISION.txt")" = "$revision"
exe="$bin/immich-folder-watch"
worker="$bin/immich-folder-watch-worker"
```

Compare the shared native supplement, including the IETF Trust
reference and code grant, to the package source. Confirm that the
Windows x64 division notice is absent from the Linux archive.

```bash
native=rust/audit/notices/native-supplement.md
unzip -p "$bin/third-party-notices.zip" "repository/$native" > "$results/native.md"
git show "$revision:$native" | cmp - "$results/native.md"
unzip -Z1 "$bin/third-party-notices.zip" > "$results/members"
if grep -Fxq 'repository/docs/rust/windows-division-notice.txt' "$results/members"; then exit 1; fi
```

Continue directly with the [desktop trials](#native-and-installed-gnome-checks)
using these variables. Skip the historical setup below.

### GNOME at c77a5a00

**Historical control.** The signed transition at this revision requires
the helper checkout at `1edbda7a`. Use the original x64 files from
[Linux run 50553290308](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50553290308).
Confirm the [original archive digests](candidate-artifacts.md#runtime-credits-at-c77a5a00).
Run the observers from the updated `rewrite/rust` checkout. Record its
commit separately. For this procedure extract the verified portable and
Flatpak Actions archives below `$area` into their respective artifact
directories, preserving the original filenames. Use a disposable account,
synthetic photos and a fresh output path for each run.

```bash
set -eu
umask 077
revision=c77a5a00379ad3899d7860458a85ad81f07f77d2
area="$PWD/artifacts/rust/prototype/$revision/cloud-50553290308"
qa=tools/rust-qa/prototype
login_case=test_runtime_candidate
fp=$qa/flatpak
results=$(mktemp -d "$area/checks.XXXXXXXX")
git rev-parse HEAD > "$results/observer-revision"
archive="$area/rust-portable-x86_64/immich-folder-watch-linux-x64.tar.gz"
bundle="$area/rust-flatpak-x86_64/immich-folder-watch.flatpak"
receipt=c219166ae69e5a94572768148aae0f38de87005f738e3fc2ed7a8c4105631eb7
printf '%s  %s\n' "$receipt" "${bundle%/*}/build.json" \
  eeab3d699a691412b0906d188ff7699bb3b3703378c348fdb3af1bb7997c4d87 "$bundle" \
  6c12baf1644425071bceaa530e63ab45c1f2ef99e066c29d293f2f72bc76798b "$archive" | sha256sum --strict --check -
tar -xzf "$archive" -C "$results"
bin="$results/immich-folder-watch-linux-x64"
(cd "$bin" && sha256sum --strict --check SHA256SUMS)
test "$(cat "$bin/REVISION.txt")" = "$revision"
exe="$bin/immich-folder-watch"
worker="$bin/immich-folder-watch-worker"
```

Check the updated IETF Trust reference and code grant. In the verified
Linux notices the shared native supplement must match the package
source. Keep the Windows Rust runtime credits with the Windows targets.

```bash
native=rust/audit/notices/native-supplement.md
unzip -p "$bin/third-party-notices.zip" "repository/$native" > "$results/native.md"
git show "$revision:$native" | cmp - "$results/native.md"
```

Continue directly with the [desktop trials](#native-and-installed-gnome-checks)
using these variables. Skip the historical setup below.

### GNOME at af03720d

**Historical control.** Start here only to repeat the previous tests.
Keep the `af03720d` helper and observers for its original transitions.
Use only the original x64 files from
[Linux run 50549451511](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50549451511).
Run the observers from the updated `rewrite/rust` checkout. Record its
commit separately. For this procedure extract the verified portable and
Flatpak Actions archives below `$area` into their respective artifact
directories, preserving the original filenames. Use a disposable account,
synthetic photos and a fresh output path for each run.

```bash
set -eu
umask 077
revision=af03720db80a6bea63d3183c8def3a8851b4f468
area="$PWD/artifacts/rust/prototype/$revision/cloud-50549451511"
qa=tools/rust-qa/prototype
login_case=test_paired_candidate
fp=$qa/flatpak
results=$(mktemp -d "$area/checks.XXXXXXXX")
git rev-parse HEAD > "$results/observer-revision"
archive="$area/rust-portable-x86_64/immich-folder-watch-linux-x64.tar.gz"
bundle="$area/rust-flatpak-x86_64/immich-folder-watch.flatpak"
receipt=11fc058a978f6381dd0e284254734104fd8980fcfb6071d14964cab03d8b91c5
printf '%s  %s\n' "$receipt" "${bundle%/*}/build.json" \
  dbc461969079482aee13836694d2dca7a797599e423c5319806c01ee47f8529b "$bundle" \
  c2ae94c1b669a42b79dcc721ff2629a1c6280812f03ca5f5bf9bbbe7947bbfa5 "$archive" | sha256sum --strict --check -
tar -xzf "$archive" -C "$results"
bin="$results/immich-folder-watch-linux-x64"
(cd "$bin" && sha256sum --strict --check SHA256SUMS)
test "$(cat "$bin/REVISION.txt")" = "$revision"
exe="$bin/immich-folder-watch"
worker="$bin/immich-folder-watch-worker"
```

### Native and installed GNOME checks

Use the variables from **one** setup block above. Run
the desktop, login and camera checks, then use the signed update
procedure for the selected revision.

Use a native x64 GNOME Wayland test system with Shell 51, Mutter, AT-SPI,
Python GObject, PipeWire, WirePlumber, Flatpak, OSTree, the system's
signed Freedesktop Platform and GL 26.08, Bubblewrap, private user
namespaces, FUSE, Documents, Nautilus, journald and `dbus-monitor`.
The [live grid](../../tools/rust-qa/prototype/flatpak/README.md#open-the-installed-app-from-the-gnome-grid-and-repair-it)
also needs the [pinned Immich 3.4.2 Docker fixture](../../tools/rust-qa/prototype/immich_server.py).
The other installed trials below use private loopback peers.

```bash
/usr/bin/python3 -B "$qa/gnome_desktop.py" --exe "$exe" --output "$results/desktop" \
  --check-autostart --check-chooser --check-tray
/usr/bin/python3 -B "$qa/gnome_release_link.py" --exe "$exe" --output "$results/link"
/usr/bin/python3 -B "$fp/gnome_trial.py" --mode installed-tray --output "$results/tray" "$bundle"
/usr/bin/python3 -B "$fp/gnome_trial.py" --mode menu-repair --receipt-sha256 "$receipt" \
  --output "$results/menu" "$bundle"
for delay in 0 2; do
  /usr/bin/python3 -B "$fp/gnome_trial.py" --mode installed-logs --logs-delay "$delay" \
    --output "$results/logs-$delay" "$bundle"
done
```

Check autostart, chooser, hidden tray and activation. The release link
must reach the private receiver once. In the same Shell require the
original editor and watcher on reactivation before and after repair, one
upload, unchanged IDs and removal from the grid with profile and photo
intact. If watches are exhausted, preserve the failure. A repeat with
`--cold-menu` and a new output directory only checks fresh Shells.
The fallback menu guest needs its own reviewed live `inputs.json` before
it can accept this revision. At both [log delays](../../tools/rust-qa/prototype/flatpak/installed-logs/README.md#compare-immediate-and-delayed-open-logs),
check the watcher PID, priority 6, the directory inode, successful portal
reply and exact Nautilus URI. Preserve timeouts even if a retry passes.

#### Login and mount checks

Run the [ordinary Fedora login and held upload](../../tools/rust-qa/prototype/flatpak/login-guest/README.md#another-reviewed-package-on-the-same-runtime)
on a dedicated host after preparing the pinned Fedora 45 Live ISO, signed
runtime exports, original menu inputs and guest storage. Reserve one
guest slot. Keep the host signed in. Choose unused attempt numbers and
check each preflight before running the corresponding launch command.

```bash
guest=$fp/login-guest
out="$PWD/artifacts/rust/prototype/00ef48f4fca976135323ff8f360a69aab3244cb1/local-1214/checks/login-guest-prepare-01"
python3 -IB -m unittest discover -s "$guest" -p test_login.py -k "$login_case"
python3 -IB -m unittest discover -s "$guest" -p test_end_upload.py
env HOME="$out" TMPDIR="$out" python3 -IB "$guest/launch.py" --revision "$revision" --attempt 1
# After checking both signed runtime commits and the application receipt
python3 -IB "$guest/launch.py" --revision "$revision" --attempt 1 --launch
env HOME="$out" TMPDIR="$out" python3 -IB "$guest/launch.py" --revision "$revision" --attempt 1 --logout-upload
# After checking logoutUpload=true and the held-reply fixture
python3 -IB "$guest/launch.py" --revision "$revision" --attempt 1 --logout-upload --launch
```

Require the original profile before activation on login two, then the
same editor after activation. In the separate logout trial require the
confirmed mapping before login three, one POST for `late.png` within 55
seconds, an empty subsequent scan and unchanged originals.

For the [private camera mount](../../tools/rust-qa/prototype/flatpak/mount-check/README.md),
use util-linux, iproute2 and private mount and network namespaces.
The Documents trials additionally need the reviewed providers.
The synthetic probe passed in a private Cloud namespace using
`mount(2)` for the bind operation. Repeat the probe on the local host
with the ordinary test account before running the three desktop cases.

```bash
mount=$fp/mount-check
provider=artifacts/rust/portal-reference-build/sdk-flock-03/build/document-portal/xdg-document-portal
python3 -B "$mount/run.py" --mode probe --output "$results/probe"
python3 -B "$mount/run.py" --mode native --exe "$exe" --output "$results/native"
python3 -B "$mount/run.py" --mode documents --patched-documents "$provider" --exe "$exe" --output "$results/granted"
python3 -B "$mount/run.py" --mode stock-38 --exe "$exe" --output "$results/refused"
```

Check two distinct mount IDs and a missing-folder diagnostic. Native
and granted paths must preserve the first row and transfer the late
arrival once. Stock error 38 must leave zero mappings. These trials use
the portable pair. Check physical removal and installed grants separately.

#### Signed update at e2845a6c

**Local compilation and signed trial pending.** The product's helper
accepts the previous `6860e960` package. Use a separate reviewed helper
commit for the new target. Repeat the
[proposal check](../../tools/rust-qa/prototype/flatpak/README.md#authorize-an-installed-x64-successor)
with `inventory` pointing to the verified combined-profile
`inventory.json` beside its target graph. Use the reviewed crate and font
caches, Flatpak, OSTree, `desktop-file-validate` and PyGObject for the system Python.

```bash
inventory="$area/rust-linux-inputs-x86_64/combined-profile/runs/candidate/inventory.json"
/usr/bin/python3 -B "$fp/helper_pins.py" --revision "$revision" --receipt-sha256 "$receipt" \
  --archive "$archive" --bundle "$bundle" --notices "$inventory" --output "$results/update.patch"
printf '%s  %s\n' e73b18f4016c25dd8a6012ac7bfeedb8cac5342d8cdecf03372cebb1256d13f2 "$results/update.patch" | sha256sum --strict --check -
```

The Cloud reimport matched OSTree commit
`36d76b91576309fd4e709c0d754842abf15066a47c7577555ac3d181da532525`. The proposal
passed `git apply --check` against the product sources. In a separate
copy the reverse check and formatting passed. Use the reviewed helper
checkout for the signed trial. Verify the patch there and require the
initial package and `6860e960` upgrade tests to pass.

```bash
git apply --reverse --check "$results/update.patch"
python3 tools/codex-cloud/ifw.py worker --bin immich-folder-watch-flatpak-upgrade
helper_revision=$(git log -1 --format=%H -- rust/apps/immich-folder-watch/src/flatpak_upgrade/linux.rs)
git merge-base --is-ancestor "$revision" "$helper_revision"
git diff --exit-code "$helper_revision" -- rust/apps/immich-folder-watch/src/flatpak_upgrade
```

Use the [qualified Ubuntu host compiler](../../tools/rust-qa/prototype/README.md)
and [signed .NET 3.0.4 test origin](../../tools/rust-qa/prototype/shipping-handover/README.md#update-the-installed-rust-profile-a-second-time).
The original Ubuntu 24.04.5 x64 base archive and 108 compiler packages
under `artifacts/rust/gui-noble-native` were unavailable in Cloud.
Place the two [6860e960 Linux x64 archives](candidate-artifacts.md#wix-database-at-6860e960)
from the transfer's `previous/` directory in `$area/previous`. Keep each
Flatpak with its own `build.json`.

```bash
prior=6860e9607a6d1a4e52ca5ead4f8699ad35b927c0
prev="$area/previous"
first="$results/predecessor"
mkdir "$first"
printf '%s  %s\n' \
  57e806dd88b00548aeec71e75d08bccf5272f013687572a0c65adc3f7d06ac3e "$prev/rust-flatpak-x86_64-$prior.zip" \
  c2b2d30d3ab21a17fe9a9c61c54f11b2a5e11f759a2d531d88bd9d9b9723e558 "$prev/rust-portable-x86_64-$prior.zip" | sha256sum --strict --check -
unzip -q "$prev/rust-flatpak-x86_64-$prior.zip" build.json immich-folder-watch.flatpak -d "$first"
unzip -p "$prev/rust-portable-x86_64-$prior.zip" immich-folder-watch-linux-x64.tar.gz | tar -xz -C "$first"
first_bundle="$first/immich-folder-watch.flatpak"
first_worker="$first/immich-folder-watch-linux-x64/immich-folder-watch-worker"
(cd "${first_worker%/*}" && sha256sum --strict --check SHA256SUMS)
test "$(cat "${first_worker%/*}/REVISION.txt")" = "$prior"
```

With the reviewed December 2 Platform and GL pair append
`--local-runtime-update` to each `linux.py` command.

```bash
handover=$qa/shipping-handover
python3 -B "$qa/build_linux.py" 502e6057fc67d4fb94c0b2039b33dd76f6da858b \
  --ubuntu --host-only --output "$results/first-helper"
python3 -B "$qa/build_linux.py" "$helper_revision" --ubuntu --host-only --output "$results/helper"
first_host="$results/first-helper/immich-folder-watch-flatpak-upgrade"
next_host="$results/helper/immich-folder-watch-flatpak-upgrade"
python3 -B "$handover/linux.py" "$worker" --installed-flatpak "$bundle" \
  --guarded-flatpak-updater "$next_host" --signed-origin-update --installed-profile-copy --output "$results/direct"
python3 -B "$handover/installed_receipt.py" --revision "$revision" "$results/direct"
python3 -B "$handover/linux.py" "$first_worker" --installed-flatpak "$first_bundle" \
  --guarded-flatpak-updater "$first_host" --signed-origin-update --installed-profile-copy \
  --installed-profile-successor "$bundle" --profile-successor-updater "$next_host" --output "$results/installed"
python3 -B "$handover/installed_receipt.py" --revision "$revision" --upgrade "$results/installed"
```

Require refusal while a watcher holds the profile, recovery of the
interrupted adjacent update, stable row IDs and three distinct uploads
on direct import or four on upgrade, including the final .NET transfer.

#### Signed update at 6860e960

**Local compilation and signed trial pending.** The product's helper
accepts the previous `35097ab0` package. Use a separate reviewed helper
commit for the new target. Repeat the
[proposal check](../../tools/rust-qa/prototype/flatpak/README.md#authorize-an-installed-x64-successor)
with `inventory` pointing to the verified combined-profile
`inventory.json` beside its target graph. Use the reviewed crate and font
caches, Flatpak, OSTree and `desktop-file-validate`.

```bash
inventory="$area/rust-linux-inputs-x86_64/combined-profile/runs/candidate/inventory.json"
python3 -B "$fp/helper_pins.py" --revision "$revision" --receipt-sha256 "$receipt" \
  --archive "$archive" --bundle "$bundle" --notices "$inventory" --output "$results/update.patch"
printf '%s  %s\n' 3ccad5631e707712a8f8cba9635bb233f7b1d0dd9e8937563d3646a1b4578064 "$results/update.patch" | sha256sum --strict --check -
```

The Cloud reimport matched OSTree commit
`3acf0ed84af66de63734c80fca007be3fd62a200550e62caab6dd791140ee67b`. The proposal
passed `git apply --check` against the product sources. In a separate
copy the reverse check and formatting passed. Use the reviewed helper
checkout for the signed trial. Verify the patch there and require the
initial package and `35097ab0` upgrade tests to pass.

```bash
git apply --reverse --check "$results/update.patch"
python3 tools/codex-cloud/ifw.py worker --bin immich-folder-watch-flatpak-upgrade
helper_revision=$(git log -1 --format=%H -- rust/apps/immich-folder-watch/src/flatpak_upgrade/linux.rs)
git merge-base --is-ancestor "$revision" "$helper_revision"
git diff --exit-code "$helper_revision" -- rust/apps/immich-folder-watch/src/flatpak_upgrade
```

Use the [qualified Ubuntu host compiler](../../tools/rust-qa/prototype/README.md)
and [signed .NET 3.0.4 test origin](../../tools/rust-qa/prototype/shipping-handover/README.md#update-the-installed-rust-profile-a-second-time).
The original Ubuntu 24.04.5 x64 base archive and 108 compiler packages
under `artifacts/rust/gui-noble-native` were unavailable in Cloud.
Place the two [35097ab0 Linux x64 archives](candidate-artifacts.md#division-credits-at-35097ab0)
from the transfer's `previous/` directory in `$area/previous`. Keep each
Flatpak with its own `build.json`.

```bash
prior=35097ab0763ca096a4f72f31693caed26507bf6c
prev="$area/previous"
first="$results/predecessor"
mkdir "$first"
printf '%s  %s\n' \
  e78de68ce84cb64cfa1e99bf45be14e8f94cf76cab44f46d3ab4aed711b12940 "$prev/rust-flatpak-x86_64-$prior.zip" \
  c9b93a36476c3a86a21617e11f0cf47de55707126a6ea7eb287130b694b2669e "$prev/rust-portable-x86_64-$prior.zip" | sha256sum --strict --check -
unzip -q "$prev/rust-flatpak-x86_64-$prior.zip" build.json immich-folder-watch.flatpak -d "$first"
unzip -p "$prev/rust-portable-x86_64-$prior.zip" immich-folder-watch-linux-x64.tar.gz | tar -xz -C "$first"
first_bundle="$first/immich-folder-watch.flatpak"
first_worker="$first/immich-folder-watch-linux-x64/immich-folder-watch-worker"
(cd "${first_worker%/*}" && sha256sum --strict --check SHA256SUMS)
test "$(cat "${first_worker%/*}/REVISION.txt")" = "$prior"
```

With the reviewed December 2 Platform and GL pair append
`--local-runtime-update` to each `linux.py` command.

```bash
handover=$qa/shipping-handover
python3 -B "$qa/build_linux.py" 8158e5d4d9b142f9bf76ee7723c9eef11c83a29d \
  --ubuntu --host-only --output "$results/first-helper"
python3 -B "$qa/build_linux.py" "$helper_revision" --ubuntu --host-only --output "$results/helper"
first_host="$results/first-helper/immich-folder-watch-flatpak-upgrade"
next_host="$results/helper/immich-folder-watch-flatpak-upgrade"
python3 -B "$handover/linux.py" "$worker" --installed-flatpak "$bundle" \
  --guarded-flatpak-updater "$next_host" --signed-origin-update --installed-profile-copy --output "$results/direct"
python3 -B "$handover/installed_receipt.py" --revision "$revision" "$results/direct"
python3 -B "$handover/linux.py" "$first_worker" --installed-flatpak "$first_bundle" \
  --guarded-flatpak-updater "$first_host" --signed-origin-update --installed-profile-copy \
  --installed-profile-successor "$bundle" --profile-successor-updater "$next_host" --output "$results/installed"
python3 -B "$handover/installed_receipt.py" --revision "$revision" --upgrade "$results/installed"
```

Require refusal while a watcher holds the profile, recovery of the
interrupted adjacent update, stable row IDs and three distinct uploads
on direct import or four on upgrade, including the final .NET transfer.

#### Signed update at 35097ab0

**Historical trial.** Use the helper checkout at
`8158e5d4d9b142f9bf76ee7723c9eef11c83a29d` for this pair only. The product's helper
accepts the previous `c77a5a00` package. Use a separate reviewed helper
commit for the new target. Repeat the
[proposal check](../../tools/rust-qa/prototype/flatpak/README.md#authorize-an-installed-x64-successor)
with `inventory` pointing to the verified combined-profile
`inventory.json` beside its target graph. Use the reviewed crate and font
caches, Flatpak, OSTree and `desktop-file-validate`.

```bash
inventory="$area/rust-linux-inputs-x86_64/combined-profile/runs/candidate/inventory.json"
python3 -B "$fp/helper_pins.py" --revision "$revision" --receipt-sha256 "$receipt" \
  --archive "$archive" --bundle "$bundle" --notices "$inventory" --output "$results/update.patch"
printf '%s  %s\n' ad0ed534348b9f49fa42efefba2ae13b66c2229ad3437320557e2622f62c32aa "$results/update.patch" | sha256sum --strict --check -
```

The Cloud reimport matched OSTree commit
`c0b60abe71e410e2433f87d92bdb0c9f811e955f10a5de2367b7e50222f9ccaa`. The proposal
passed `git apply --check` against the product sources. In a separate
copy the reverse check and formatting passed. Use the reviewed helper
checkout for the signed trial. Verify the patch there and require the
initial package and `c77a5a00` upgrade tests to pass.

```bash
git apply --reverse --check "$results/update.patch"
python3 tools/codex-cloud/ifw.py worker --bin immich-folder-watch-flatpak-upgrade
helper_revision=$(git log -1 --format=%H -- rust/apps/immich-folder-watch/src/flatpak_upgrade/linux.rs)
test -n "$helper_revision"
```

Use the [qualified Ubuntu host compiler](../../tools/rust-qa/prototype/README.md)
and [signed .NET 3.0.4 test origin](../../tools/rust-qa/prototype/shipping-handover/README.md#update-the-installed-rust-profile-a-second-time).
The original Ubuntu 24.04.5 x64 base archive and 108 compiler packages
under `artifacts/rust/gui-noble-native` were unavailable in Cloud.
Place the two [c77a5a00 Linux x64 archives](candidate-artifacts.md#runtime-credits-at-c77a5a00)
from the transfer's `previous/` directory in `$area/previous`. Keep each
Flatpak with its own `build.json`.

```bash
prior=c77a5a00379ad3899d7860458a85ad81f07f77d2
prev="$area/previous"
first="$results/predecessor"
mkdir "$first"
printf '%s  %s\n' \
  34b86339b7e68c74de8a300cf1d26a1a793c95cec551e41e691a5f0189e5becc "$prev/rust-flatpak-x86_64-$prior.zip" \
  29dc86c9cd64ae4ffdcbc7fd5a3bd9833293eb68e2fade8fb14229c09361b5ae "$prev/rust-portable-x86_64-$prior.zip" | sha256sum --strict --check -
unzip -q "$prev/rust-flatpak-x86_64-$prior.zip" build.json immich-folder-watch.flatpak -d "$first"
unzip -p "$prev/rust-portable-x86_64-$prior.zip" immich-folder-watch-linux-x64.tar.gz | tar -xz -C "$first"
first_bundle="$first/immich-folder-watch.flatpak"
first_worker="$first/immich-folder-watch-linux-x64/immich-folder-watch-worker"
(cd "${first_worker%/*}" && sha256sum --strict --check SHA256SUMS)
test "$(cat "${first_worker%/*}/REVISION.txt")" = "$prior"
```

With the reviewed December 2 Platform and GL pair append
`--local-runtime-update` to each `linux.py` command.

```bash
handover=$qa/shipping-handover
python3 -B "$qa/build_linux.py" 1edbda7a5e71f18bcdd4b41d57d6497d62da3fcd \
  --ubuntu --host-only --output "$results/first-helper"
python3 -B "$qa/build_linux.py" "$helper_revision" --ubuntu --host-only --output "$results/helper"
first_host="$results/first-helper/immich-folder-watch-flatpak-upgrade"
next_host="$results/helper/immich-folder-watch-flatpak-upgrade"
python3 -B "$handover/linux.py" "$worker" --installed-flatpak "$bundle" \
  --guarded-flatpak-updater "$next_host" --signed-origin-update --installed-profile-copy --output "$results/direct"
python3 -B "$handover/installed_receipt.py" --revision "$revision" "$results/direct"
python3 -B "$handover/linux.py" "$first_worker" --installed-flatpak "$first_bundle" \
  --guarded-flatpak-updater "$first_host" --signed-origin-update --installed-profile-copy \
  --installed-profile-successor "$bundle" --profile-successor-updater "$next_host" --output "$results/installed"
python3 -B "$handover/installed_receipt.py" --revision "$revision" --upgrade "$results/installed"
```

Require refusal while a watcher holds the profile, recovery of the
interrupted adjacent update, stable row IDs and three distinct uploads
on direct import or four on upgrade, including the final .NET transfer.

#### Signed update at c77a5a00

**Historical trial.** Use the helper checkout at
`1edbda7a5e71f18bcdd4b41d57d6497d62da3fcd` for this pair only. The product's helper
accepts the previous `af03720d` package. Use a separate reviewed helper
commit for the new target. Repeat the
[proposal check](../../tools/rust-qa/prototype/flatpak/README.md#authorize-an-installed-x64-successor)
with `inventory` pointing to the verified combined-profile
`inventory.json` beside its target graph. Use the reviewed crate and font
caches, Flatpak, OSTree and `desktop-file-validate`.

```bash
python3 -B "$fp/helper_pins.py" --revision "$revision" --receipt-sha256 "$receipt" \
  --archive "$archive" --bundle "$bundle" --notices "$inventory" --output "$results/update.patch"
printf '%s  %s\n' 5118769c571e7f2e45c4511549f7ece98e0aabcb264ece6ad2ff6dd160522194 "$results/update.patch" | sha256sum --strict --check -
```

The Cloud reimport matched OSTree commit
`8faf1dfbd9dcb11eda6fd788934e51421f541d90614862d181b9a7120d5d5297`. The proposal
passed `git apply --check` against the product sources. In an isolated
copy with the proposal applied, the reverse check, formatting and all
71 helper tests passed, including the upgrade from `af03720d`. Use the
separate reviewed helper commit for the signed trial. From that checkout
verify the change and repeat the tests.

```bash
git apply --reverse --check "$results/update.patch"
python3 tools/codex-cloud/ifw.py worker --bin immich-folder-watch-flatpak-upgrade
helper_revision=$(git log -1 --format=%H -- rust/apps/immich-folder-watch/src/flatpak_upgrade/linux.rs)
test -n "$helper_revision"
```

Use the [qualified Ubuntu host compiler](../../tools/rust-qa/prototype/README.md)
and [signed .NET 3.0.4 test origin](../../tools/rust-qa/prototype/shipping-handover/README.md#update-the-installed-rust-profile-a-second-time).
The original Ubuntu 24.04.5 x64 base archive and 108 compiler packages
under `artifacts/rust/gui-noble-native` were unavailable in Cloud.
Place the two [af03720d Linux x64 archives](candidate-artifacts.md#llvm-mingw-at-af03720d)
from the transfer's `previous/` directory in `$area/previous`. Keep each
Flatpak with its own `build.json`.

```bash
prior=af03720db80a6bea63d3183c8def3a8851b4f468
prev="$area/previous"
first="$results/predecessor"
mkdir "$first"
printf '%s  %s\n' \
  86a56b914a4d038d83676ab14962dacab3b3269f92bc388fec352d485ec6e130 "$prev/rust-flatpak-x86_64-$prior.zip" \
  81af0303805935e89410b644294273afecc76aa34f4648fbf495c1fa1ce4da43 "$prev/rust-portable-x86_64-$prior.zip" | sha256sum --strict --check -
unzip -q "$prev/rust-flatpak-x86_64-$prior.zip" build.json immich-folder-watch.flatpak -d "$first"
unzip -p "$prev/rust-portable-x86_64-$prior.zip" immich-folder-watch-linux-x64.tar.gz | tar -xz -C "$first"
first_bundle="$first/immich-folder-watch.flatpak"
first_worker="$first/immich-folder-watch-linux-x64/immich-folder-watch-worker"
(cd "${first_worker%/*}" && sha256sum --strict --check SHA256SUMS)
test "$(cat "${first_worker%/*}/REVISION.txt")" = "$prior"
```

With the reviewed December 2 Platform and GL pair append
`--local-runtime-update` to each `linux.py` command.

```bash
handover=$qa/shipping-handover
python3 -B "$qa/build_linux.py" 2d10de2477a6bde6d50d0aebfc8705c22faa2e84 \
  --ubuntu --host-only --output "$results/first-helper"
python3 -B "$qa/build_linux.py" "$helper_revision" --ubuntu --host-only --output "$results/helper"
first_host="$results/first-helper/immich-folder-watch-flatpak-upgrade"
next_host="$results/helper/immich-folder-watch-flatpak-upgrade"
python3 -B "$handover/linux.py" "$worker" --installed-flatpak "$bundle" \
  --guarded-flatpak-updater "$next_host" --signed-origin-update --installed-profile-copy --output "$results/direct"
python3 -B "$handover/installed_receipt.py" --revision "$revision" "$results/direct"
python3 -B "$handover/linux.py" "$first_worker" --installed-flatpak "$first_bundle" \
  --guarded-flatpak-updater "$first_host" --signed-origin-update --installed-profile-copy \
  --installed-profile-successor "$bundle" --profile-successor-updater "$next_host" --output "$results/installed"
python3 -B "$handover/installed_receipt.py" --revision "$revision" --upgrade "$results/installed"
```

Require refusal while a watcher holds the profile, recovery of the
interrupted adjacent update, stable row IDs and three distinct uploads
on direct import or four on upgrade, including the final .NET transfer.

#### Signed update at af03720d

**Historical trial.** Use the helper checkout at
`2d10de2477a6bde6d50d0aebfc8705c22faa2e84` for this pair only.
The original package checkout accepts successors through `07e3a7ef`.
At the observer root reproduce the
[review proposal](../../tools/rust-qa/prototype/flatpak/README.md#authorize-an-installed-x64-successor)
using the verified `inventory.json` (`$inventory`), its adjacent target
graph, the offline crate and font caches and a full Git checkout.

```bash
python3 -B "$fp/helper_pins.py" --revision "$revision" --receipt-sha256 "$receipt" \
  --archive "$archive" --bundle "$bundle" --notices "$inventory" --output "$results/update.patch"
git apply --reverse --check "$results/update.patch"
python3 tools/codex-cloud/ifw.py worker --bin immich-folder-watch-flatpak-upgrade
helper_revision=$(git log -1 --format=%H -- rust/apps/immich-folder-watch/src/flatpak_upgrade/linux.rs)
test -n "$helper_revision"
sha256sum "$results/update.patch"
```

The Cloud reimport matched OSTree commit
`bed94374e30a3d6f2e53f377af2d7b76ea0d03339c3aa6a4b081db79ad4d9336`.
The patch passed `git apply --check` before application and
`git apply --reverse --check` afterwards. Its SHA-256 is
`da46b4ad0a31ba5db81122b2872f48270c3ce0850291dc466315989309bf9cd2`.
All 69 helper tests passed, including the initial selection and
`07e3a7ef` to `af03720d` transition. Use the reviewed helper commit
from this handover and confirm the printed patch hash. Stop if the
checkout has later changes to the helper. The qualified Ubuntu build
requires the original `ubuntu-base-24.04.5-amd64.tar.gz` and 108 compiler
packages under `artifacts/rust/gui-noble-native`. Those inputs were
absent in Cloud. Neither helper was built with those inputs here.
Use the [qualified Ubuntu host compiler](../../tools/rust-qa/prototype/README.md)
and [signed .NET 3.0.4 test origin](../../tools/rust-qa/prototype/shipping-handover/README.md#update-the-installed-rust-profile-a-second-time).
Use the original [07e3a7ef x64 worker and Flatpak](candidate-artifacts.md#upload-stop-at-07e3a7ef)
for `first_worker` and `first_bundle`. Leave each bundle beside its
own receipt. For the reviewed December 2 Platform and GL pair append
`--local-runtime-update` to both `linux.py` commands.

```bash
handover=$qa/shipping-handover
python3 -B "$qa/build_linux.py" 7f3802cdbb1c4a9dcb7cfe669ce0487244bfdf8f \
  --ubuntu --host-only --output "$results/first-helper"
python3 -B "$qa/build_linux.py" "$helper_revision" --ubuntu --host-only --output "$results/helper"
first_host="$results/first-helper/immich-folder-watch-flatpak-upgrade"
next_host="$results/helper/immich-folder-watch-flatpak-upgrade"
python3 -B "$handover/linux.py" "$worker" --installed-flatpak "$bundle" \
  --guarded-flatpak-updater "$next_host" --signed-origin-update --installed-profile-copy --output "$results/direct"
python3 -B "$handover/installed_receipt.py" --revision "$revision" "$results/direct"
python3 -B "$handover/linux.py" "$first_worker" --installed-flatpak "$first_bundle" \
  --guarded-flatpak-updater "$first_host" --signed-origin-update --installed-profile-copy \
  --installed-profile-successor "$bundle" --profile-successor-updater "$next_host" --output "$results/installed"
python3 -B "$handover/installed_receipt.py" --revision "$revision" --upgrade "$results/installed"
```

Require refusal while a watcher holds the profile, recovery of the
interrupted adjacent update, stable row IDs and three distinct uploads
on direct import or four on upgrade, including the final .NET transfer.

### Earlier GNOME controls

See the [0caf8165 handover](candidate-0caf8165.md#gnome-x64).
The following older comparisons retain their original revision pins.

At `1782c07f`, repeat the [four combined failures at 600e58ab](../status.md#changed-donor-after-an-interrupted-save-at-600e58ab)
in addition to the sixteen earlier worker cases. Test both sides of
the settings exchange in each language on GNOME. Verify the [retained
database and latest donor](../status.md#populated-history-and-native-folder-scope-at-1782c07f)
before and after confirming the new profile. Record the first watcher
and its first transfer separately from registration and preservation.

For `600e58ab`, check the [populated history](../status.md#populated-history-and-desktop-recovery-at-600e58ab)
and both interruption points in each language with the matching desktop
and worker. Keep the four first-generation restart cases separate from
the twelve changed-source and resumption cases.

Use a fresh GNOME Wayland account with the signed Freedesktop Platform
and GL extension 26.08. Retain the matching portable tarball, Flatpak,
`build.json`, original source inputs and separate Job Notebook.
Verify `SHA256SUMS` inside the extracted program directory and compare
`REVISION.txt` with the candidate commit. Follow the [native input extraction](../../tools/rust-qa/prototype/flatpak/README.md#native-package-builds)
for the Actions archive. It contains a project pack, original crate and
font inputs and native package versions. Supply the pinned toolchain and
the host packages separately. Compare the three SHA-256 values for the
portable archive, Flatpak and receipt with the [archive reconstruction](candidate-artifacts.md#linux-x64-archive-reconstruction).
Use the [standalone offline procedure](../../tools/rust-qa/prototype/offline/README.md)
only with its separate kit containing `kit.json` and `rebuild.py`.
Record the first differing input or file on a mismatch.

For the update trial, use the [earlier x64 Flatpak and receipt](https://github.com/VoltKraft/immich-folder-watch/actions/runs/48994759256/artifacts/16625678188)
from `cf96c667` as a control. The Linux Cloud test ZIP includes this
archive under `control/`. Save the Actions copy before
2026-12-26 16:08 UTC. Its ZIP SHA-256 is
`bb48596b3b0ecf1faed0ee5e88071ddc0b4e6602e25d772749e2a1894426ccc8`
and the bundle SHA-256 is
`e3e457cb315c0c7872d7394c094b6867547fcb37e49c4aaaad37cc10a98070a4`.
Set `older_bundle` and `newer_bundle` to the extracted Flatpaks at
`cf96c667` and `182d21a4`, each beside its own `build.json`. The control
predates the import recovery fixes. Use it only to test package
replacement, rollback and retention in this disposable Rust profile.
Use the separate migration trials for older application formats.

1. Run the [native GNOME harness](../../tools/rust-qa/prototype/README.md#gnome-first-launch-with-immich-342)
   and [second desktop application](../../tools/rust-qa/desktop-consumer/README.md#native-checks)
   with the same package revision. Use the [corrected test driver](https://github.com/VoltKraft/immich-folder-watch/commit/0bb1010f6c32ddb6f8d30d93c8b134bde717b87c)
   or its successor for the three-mode check. GNOME 46 may complete a
   typed folder path to its only photo. Select the empty folder before
   adding the initial photos. Both must exist before Save and apply.
   For each check use a fresh output directory.
   Run the storage test on a Linux host with `strace`, Python SQLite,
   `setpriv`, `ip`, private user and mount namespaces and 4 KiB pages.
   Set `bin` to the extracted program directory and `results` to an
   empty evidence directory.

   ```sh
   qa=tools/rust-qa/prototype
   python3 -IB "$qa/hot_journal_space.py" "$bin/immich-folder-watch-worker" --fresh > "$results/recovery.json"
   python3 -B "$qa/gnome_desktop.py" --exe "$bin/immich-folder-watch" --output "$results/first" --real-server
   python3 -B "$qa/gnome_desktop.py" --exe "$bin/immich-folder-watch" --output "$results/modes" --real-server --three-modes
   python3 -B "$qa/flatpak/gnome_trial.py" --mode single-folder --output "$results/direct" "$newer_bundle"
   python3 -B "$qa/flatpak/gnome_trial.py" --mode repair-portal --output "$results/repair" "$newer_bundle"
   python3 -B "$qa/flatpak/gnome_trial.py" --check-rollback --mode update --output "$results/update" "$older_bundle" "$newer_bundle"
   ```

   Check `update/result.json` for both `rollback` and `reapply`. The control
   must show the candidate's existing transfers, upload one more photo
   and then yield to the same candidate commit. The final restart must
   retain the extra mapping without another transfer. Verify that
   uninstall retains the resulting profile. Compare with the
   [six-session report](candidate-artifacts.md#gnome-package-rollback-receipts).
   For the stock portal with error 38, one camera file must remain
   untransferred. Require zero failures after correcting its grant in
   the separate repair trial. On that same stock portal, run the
   [extended trial](../../tools/rust-qa/prototype/flatpak/README.md#native-package-builds)
   in a fresh installation by adding `--check-trash-rollback` to the
   update command and selecting another output directory. Verify
   `retainedTombstone`, `trash-rollback` and `trash-reapply`. The chosen
   asset must still be in the server trash. Verify the four remaining
   server originals against the local files. Compare the original reads,
   final rows and expiry with the [ten-session result](candidate-artifacts.md#gnome-rollback-after-grant-repair-and-deletion).

2. Follow the [installation and update guide](../../tools/rust-qa/prototype/flatpak/README.md#install-in-the-test-account).
   Start from the application menu, sign out and back in with startup
   enabled, activate a second time and restart the tray during a transfer.
   Repeat the [tray replacement during upload](../../tools/rust-qa/prototype/flatpak/README.md#restart-the-installed-tray-during-an-upload),
   [portal refusals](../../tools/rust-qa/prototype/flatpak/installed-portal.md),
   [journal and file manager](../../tools/rust-qa/prototype/flatpak/installed-logs/README.md)
   and [notification action](../../tools/rust-qa/prototype/flatpak/installed-notification.md).
   In the [graphical login cycle](../../tools/rust-qa/prototype/flatpak/login-guest/README.md),
   require the second activation to restore the original editor window.
   Check the stock Documents portal's file locking limitation. Follow
   the [single-directory grant](../../tools/rust-qa/prototype/flatpak/README.md#use-an-external-test-folder)
   and verify both originals, retained mappings and restart. Leave other
   folders inaccessible. The [private installed switches](../status.md#installed-flatpak-repair-and-signed-updates-at-edbe2024)
   passed for `edbe2024`. The app grid and removal were verified on fresh
   Shell processes. At `00ef48f4` the [live grid](../status.md#live-gnome-grid-at-00ef48f4)
   also passed in a single Shell. Keep login and menu evidence separate.
3. Verify file and database identities after update, repair and removal.
   Confirm that the app disappears from the menu and the profile remains.
   Test mounts and unavailable folders with both native and portal paths.
   The [private mount trials](../status.md#gnome-folder-disconnection-at-00ef48f4)
   used the extracted application. Keep the positive grant and the stock
   lock refusal separate from installed sandbox results.
4. Repeat `gnome_desktop.py --exe DESKTOP --output NEW_DIRECTORY --check-appearance`.
   Confirm all five appearance states, especially a fast switch from
   high-contrast dark to high-contrast light. Keep the same watcher and
   check a single upload. Use a GNOME session with the Settings portal
   and Nautilus for the log location check.

### Return to the signed Linux desktop

Before the desktop switch, repeat the [archived profile checks](../status.md#archived-profiles-and-registration-at-78c47669)
and [large WAL interruption cases](../status.md#interrupted-large-imports-at-78c47669).
Preserve all backup generations when checking a substituted database.
Repeat the [populated history comparison](../../tools/rust-qa/prototype/shipping-handover/large-populated.md),
the [full historical return to .NET](../../tools/rust-qa/prototype/shipping-handover/large_populated_return.md)
and the [changed donor comparison](../../tools/rust-qa/prototype/shipping-handover/changed-donor.md).
Check both confirmation dialogs in the foreground. Preserve the staged
copy without monitoring it. Decline the subsequent offer and reopen it
before importing the newer .NET state into a fresh destination.
Exercise [both restart commands](../../tools/rust-qa/prototype/shipping-handover/changed-donor.md#restart-with-the-first-donor-generation)
with an interrupted Save and a removed journal. Check the batch size and
all transfer rows after reopening the selected profile.
Use [the combined Save and donor comparison](../../tools/rust-qa/prototype/shipping-handover/changed-donor.md#new-net-transfers-or-settings-after-an-interrupted-save)
with the `600e58ab` worker as the blocked control. Compare every settings
witness before and after accepting a new destination.

Use the [signed 3.0.4 fixture and reviewed runtime](../../tools/rust-qa/prototype/shipping-handover/README.md#import-into-a-writable-gnome-profile-and-return-to-net)
in a disposable account. Keep the matching extracted portable pair in
`bin` and its matching `bundle` beside the original `build.json`. If
returning from historical controls, repeat the [current setup](#gnome-at-e2845a6c).
These
commands run separate private installations against a loopback peer.
On systems with the [reviewed December 2 Platform and GL pair](../../tools/rust-qa/prototype/shipping-handover/README.md#update-the-installed-rust-profile-a-second-time),
add `--local-runtime-update` to each invocation of `linux.py`.

```sh
qa=tools/rust-qa/prototype/shipping-handover
python3 -B "$qa/linux.py" "$bin/immich-folder-watch-worker" --import-profile "$bin/immich-folder-watch" --output "$results/portable-return"
python3 -B "$qa/import_receipt.py" "$results/portable-return"
python3 -B "$qa/linux.py" "$bin/immich-folder-watch-worker" --installed-flatpak "$bundle" --portable-after-update --output "$results/updated-return"
python3 -B "$qa/import_receipt.py" "$results/updated-return"
```

Compare with the [two Cloud receipts](candidate-artifacts.md#signed-desktop-and-portable-rust-profile).
Expect mapping counts 1, 2, 2 on import and 1, 2, 3 after the update
and a third upload in .NET. Check both languages, refusal to copy into
the unguarded Flatpak and the original profile after uninstall. Keep
the private output directories local. Share only the compact receipts.
Repeat the separate [WAL return](../../tools/rust-qa/prototype/shipping-handover/same-profile.md)
and verify the original lock, both mappings after return and the
single mapping in the copy without the WAL.

## Both x64 desktops

The [paired exchange at edbe2024](../status.md#paired-desktop-exchange-at-edbe2024)
passed on the fourth observer attempt. Repeat the
[three-photo exchange](../../tools/rust-qa/windows-local/desktop-connection/README.md#exchange-photos-with-a-private-gnome-desktop)
when the package changes. Preserve the original and retry input hashes.

- Verify the [operator flows](prototype.md) with all three folder modes,
  an interrupted transfer, remote trash, simultaneous local edits,
  album removal and timestamp repair. Check original bytes, asset IDs,
  mapping counts, repaired times, tombstones and retry after restart.
  Confirm the original can be recovered. A database restore cannot undo
  uploads, deletions or changes on another computer.
- Change the API URL without supplying a new key. Check local refusal
  before any request to the new address. Deny original downloads and
  verify the inbox file remains. Reject a draft while watching and
  confirm that Overview still shows saved values until Apply succeeds.
- Repeat the [late import comparison](../../tools/rust-qa/prototype/README.md)
  with disposable profiles. Verify that a directory claimed during a
  running watch stops it before upload or removal of private settings.
- Verify DE and EN, keyboard, screen reader, IME, high contrast, mixed
  DPI, GPU failure and recovery, resume and hidden operation. Record
  same-machine resource measurements against the shipping application.
- On a fresh account, import into a new directory within an existing
  independent test profile. Check the original profile ID and settings
  after reopening the parent. Interrupt a later import before the
  registry switch. Both the proposed destination and its staging directory
  must refuse a new child profile. Resume and compare the donor, receipt,
  mappings and retained copies. On Linux repeat the [flush and WAL checks](../../tools/rust-qa/prototype/shipping-handover/README.md).
- On Linux, repeat the [signed snapshot check](../../tools/rust-qa/prototype/shipping-handover/README.md#import-the-archived-signed-worker-profiles)
  before the installed handover. Keep the matched WAL and SHM together.
- Exercise shutdown during transfer, full disk, interrupted Apply, restore
  and supported old/new profile handovers with WAL. Check exact retained
  files and mappings on both sides. Retain recovery generations for review.
