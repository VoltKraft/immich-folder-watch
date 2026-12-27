# Repository Guidance

## Project entry

Immich Folder Watch is an established .NET 10 desktop application for Windows
(WPF) and Linux (Avalonia). It watches and synchronizes local media through the
Immich API; it must never write directly to Immich storage. See
[README.md](README.md) for product usage and [the project brief](docs/project.md)
for the existing architecture, canonical specifications, and selected scope.
The project is initialized. Preserve its implementation, data, and history;
do not restart template onboarding or infer a new product plan from maintenance.
The [Rust rewrite plan](docs/rust-rewrite-plan.md) and
[desktop standard](docs/rust-desktop-standard.md) govern the selected
`M-RUST-IMPLEMENTATION-20261114` goal: RW-01 through RW-07 form one complete
implementation assignment. Follow the [Rust release targets](docs/project.md#rust-release-targets)
and [acceptance record](docs/rust/acceptance.md). Windows ARM64 and Linux ARM64
are experimental. Only a successful release package build is required for
each. The ARM64 runtime procedures below are optional. Record observations
separately from build results and keep native x64 checks mandatory.

RW-08/publication is excluded. Existing .NET rules continue to apply to the shipping reference product.
Keep Rust rewrite planning and development on the dedicated `rewrite/rust` branch;
`main` retains the shipping .NET baseline until a separately selected integration.

Before substantive project work:

1. Read [the project brief](docs/project.md) for scope, active milestone,
   requirements, acceptance criteria, and project-specific boundaries.
2. Read [the status](docs/status.md) for progress, evidence, blockers, and the
   next action. Verify relevant live state before relying on recorded progress.
3. Read the shared [documentation](docs/guidelines/documentation.md) and
   [collaboration](docs/guidelines/collaboration.md) rules.
4. Read every domain guide applicable to the task, including mixed work:
   [software](docs/guidelines/software.md), [CAD](docs/guidelines/cad.md), and
   [3D printing](docs/guidelines/3d-printing.md). CAD automation scripts also
   require the software guide. Read applicable nested repository instructions.

These are required reads, not optional links. Load detailed referenced evidence
when needed; do not reread unrelated archives on every continuation.
Use [document ownership and precedence](docs/guidelines/documentation.md#document-ownership-and-precedence)
to reconcile project decisions, defaults, and recorded state.

For Codex Cloud, follow the [Rust setup and handoff](docs/rust/codex-cloud.md).
Check the [portable regression tests](docs/rust/codex-cloud.md#portable-regression-tests)
without relying on local package archives or profiles.
Use only this repository on `rewrite/rust` and the existing draft PR. Read
the [working agreements](#working-agreements), [goal rules](#short-prompts-and-goals),
[handoff rules](#validation-and-handoff) and applicable
[engineering rules](#project-specific-engineering-rules) below even if the
initial instruction excerpt ends early. Keep Windows x64 tests on the local
VM and record native checks still needed for the exact revision.

## Rust validation by change

For an x64 package review, [verify the embedded editor fonts](tools/rust-qa/prototype/offline/package-fonts.md)
against the revision's original files, notices and SPDX references in
the portable archives, Flatpak and MSI.
For packages with the Fiat authors list, [compare the four notice inventories](tools/rust-qa/prototype/offline/notice-inventory.md)
with their original archives, installed payloads and shared source evidence.
When the package revision contains the [reviewed source credits](tools/rust-qa/combined-profile/source-credits.json),
verify the original archive, owner, comment offsets and installed text
for each target. Compare the [additional upstream files](docs/rust/rw02-combined-notices.md#reviewed-author-comments-and-upstream-files)
with the candidate tree. Recheck earlier packages against their own trees.
For [REUSE metadata and additional author comments](docs/rust/rw02-combined-notices.md#reuse-metadata-and-additional-author-comments),
check the original half declaration on all four targets and both libxcb test credits on Linux.
Keep outstanding SPDX conclusions separate from these byte comparisons.
Use [individual file review](tools/rust-qa/prototype/offline/notice-inventory.md#trace-the-open-records-to-individual-files)
to check source ranges and cross-crate protocol grants against the original archives.
For the [replacement shader](tools/rust-qa/prototype/offline/notice-excerpt-index.md#replacement-shader),
match its reconstruction on all four targets and keep it separate from protocol grants.
For the [01d41985 Cargo ledger](tools/rust-qa/prototype/offline/cargo-review-ledger.md),
compare the four notice inventories and eight compiler roles. Keep the
separate README acknowledgement outside the count of packaged excerpts.
For the [17 remaining single-range Cargo entries](tools/rust-qa/prototype/offline/cargo-single-ranges.md),
repeat the comparison against the candidate's own file review. Keep
the byte comparisons separate from license conclusions.
Use the [Cargo link comparison](tools/rust-qa/prototype/offline/cargo-link-evidence.md)
to match each open record to the compiler roles and x64 linker evidence.
For Windows libraries with the same target name, check the
[cached Cargo output](tools/rust-qa/prototype/offline/cargo-link-evidence.md#match-windows-libraries-with-the-same-target-name)
against each captured archive by filename and digest.
Keep ambiguous Windows archive versions and member names separate from
Linux retained sections and from SPDX conclusions.
For the [Cargo review](tools/rust-qa/prototype/offline/cargo-inventory.md),
match all eight program and target lists to their compiler receipts.
Retain the duplicate warnings and check their parent requirements.
For the [source comparison](docs/rust/cargo-notice-review-56a25007.md),
count each Cargo name and version once across the five groups. Check
target variants separately and count Plasma's XML mappings once.
Keep source matches distinct from SPDX conclusions.
Compare the [zbus-lockstep acknowledgement](tools/rust-qa/prototype/offline/notice-inventory.md#check-the-zbus-lockstep-readme-acknowledgement)
with the original crate on both historical Linux targets. Verify its
absence on Windows. After the [AT-SPI backport](docs/rust/zbus-lockstep-resolution.md)
verify absence of all three retired sources in both kits and all four
production graphs. Keep historical grants separate from byte comparisons.
Check the [six upstream files](docs/rust/rw02-combined-notices.md#upstream-notices-for-four-rust-ports-and-adaptations)
and the [Tectonic header](docs/rust/rw02-combined-notices.md#tectonic-credit-in-cfg_aliases)
against the original citations and the notices for each target that includes the crate.
Replay the [Cargo source decisions](docs/rust/cargo-license-decisions.md)
against the locked originals and the new package worksheet. Verify the
[MSI document conclusions](tools/rust-qa/prototype/msi/inventory.md#portable-documents-in-the-guarded-installer)
against the candidate's actual guide, license text, revision and digests.
[Replay the supplemental credits](docs/rust/cargo-notice-review-07e3a7ef.md#replay-the-notice-generator)
against the four original notice archives using the historical inventory.
Keep current inputs separate. Include `--review-17` in the
[combined review](docs/rust/cargo-notice-review-07e3a7ef.md#offline-replay).
For [ordinary kits](docs/rust/cargo-regular-2.md) check both upstream
identity and the eleven modified archives. From `2d29029e` also verify
the [twelfth archive and both licenses](docs/rust/regular-base64.md).
From `8a82ffcb` require the [14 modified archives](docs/rust/regular-fixtures.md)
in all three regular kits. Reject retained originals
and verify the projected vendor trees, target notices and XML feature
guard. Keep historical kits and license decisions separate. Check
installed notices and Linux relink materials before distribution.
For new Rust installers use the [Linux driver](tools/rust-qa/prototype/msi/linux/README.md)
and [Rust writer](tools/rust-msi/README.md) with the locked dependencies.
Repeat both Windows builds, compare both independent database and CAB
readbacks and keep x64 installation on the disconnected local VM.
The following WiX build instructions apply to historical replay only.
For [WiX source builds](docs/rust/wix-framework-probe.md), distinguish
managed compilation, the [compile-only helper comparison](docs/rust/wix-framework-probe.md#observed-helper-builds)
and [SDK assembly](docs/rust/wix-sdk-build.md) from the
[synthetic MSI checks](docs/rust/wix-sdk-build.md#synthetic-msi-qualification).
Check [Microsoft inputs](docs/rust/wix-microsoft.md) and prior operator
obligations separately. Do not install the synthetic fixtures.
Keep Windows x64 execution on the local VM. Retain only the JSON
receipts for WiX compilation in Actions. Check both [SDK layouts](docs/rust/wix-sdk-build.md#full-and-reduced-sdk-checks)
and [host versions](docs/rust/wix-host-rights.md) separately. Use only
the pinned reduced SDK with `--private` for historical WiX comparisons.
Check the [modified generator](docs/rust/wix-sdk-build.md#private-database-generator)
before binding and [compare the validation fields and residual text](docs/rust/wix-readback.md)
on both products. Keep the original SDK receipts with their own revisions.
For [current x64 recipient outputs](docs/rust/recipient-outputs.md)
compare the inner Windows portable ZIP separately from the outer
payload. Keep reconstructed starter metadata distinct from the original
native record and verify the Linux bundle by importing it offline.
For [experimental ARM64 support](docs/rust/recipient-outputs.md#experimental-arm64-support-on-linux)
check the two Linux links per DLL against their own target and keep
the reconstructed guard record separate from Windows build evidence.

For [current private recipient inputs](docs/rust/recipient-inputs.md)
verify both public Git selections independently. Match the effective
WiX TAR, tree, project pack and comparison mode. Recheck the native
report at binding and retain the separate private recipient.json.
Preserve the 179-file SDK
only for the [local VM binding](docs/rust/wix-candidate-rebuild.md#native-comparison-still-required).
Keep edited and diagnostic packages separate.
For [configuration notice diagnostics](docs/rust/wix-sdk-notices.md)
check the three Framework configurations and both synthetic targets
with `wix_sdk_notices.py`. For the [hosted comment comparison](docs/rust/wix-sdk-notices.md#hosted-comment-comparison)
use `wix_sdk_comments.py` to reconstruct the [edited ZIP](docs/rust/wix-edited-texts.md)
from public inputs. Verify all seven edited files, the [40 API values](docs/rust/wix-mask-review.md#regenerate-the-remaining-definitions)
from windows-sys and its exact MIT notice. Compare four fresh DUtil
objects on all three targets. Check the separate working directory
control without linking its objects. For private operator review
[match installer listings and media](docs/rust/operator-inventory.md#match-windows-installer-listings-to-sources-and-media).
Keep the five additional
Microsoft inputs confined to the full layout. Distinguish the upstream
TAR and both temporary subsets. Review the [remaining declarations](docs/rust/wix-mask-review.md)
separately. Preserve the product builder and its pins
for the original replay. For the [corrected offline comparison](docs/rust/recipient-notices-e2845a6c.md)
check both projections separately and limit product binding to the
disconnected local x64 VM. Keep only the report and log.
For the [direct compiler](docs/rust/recipient-direct-e2845a6c.md)
verify all 34 files and the retained native sources and terms. For
the [edited CLI comparison](docs/rust/wix-edited-cli.md) acquire the 857
originals separately or use the [public recipes](docs/rust/wix-project-texts.md).
Check the [helper headers](docs/rust/wix-runtime-e2845a6c.md#check-the-edited-helper-inputs)
and verify the alternative native receipt and
Microsoft MIT text. For the [editable .NET 10 comparison](docs/rust/wix-edited-cli.md#prepare-editable-net-10-sources)
check the separate 856-entry manifest, rebuild from the two
toolchains alone and exercise a declared edit in a copy.
Keep these Linux build comparisons private.
Keep projections and diagnostic bindings outside the original replay.
For the [original offline SDK](docs/rust/wix-sdk-offline-e2845a6c.md)
keep the Linux managed patch in the disposable checkout. Compare the
161 paths and five assembly groups. Reserve the full 179-file SDK and
fixture checks for the licensed disconnected Windows x64 VM.
For the [selected SDK sources](docs/rust/wix-sdk-selected.md) compare
all 1,029 original files and retain the distinct input archive hash.
Read the [historical cubes](docs/rust/wix-cub.md) as data only.
Verify the native guard, both [product receipts](tools/rust-qa/prototype/msi/private_receipts.py)
and the [offline x64 recipe](tools/rust-qa/prototype/msi/offline-msi.md#offline-check-with-the-source-built-sdk).
For the [0caf8165 MSI license review](docs/rust/msi-license-0caf8165.md)
reproduce both starters and guards from generated imports. Compare the
supplemental SPDX records separately from the original companions.
Trace [embedded program texts](docs/rust/msi-embedded-terms.md) and
[installed notices](docs/rust/msi-notice-terms.md) to the same MSI before
adding observations. For [LLVM-MinGW packages](docs/rust/windows-gnullvm.md)
replay the actual editor and worker links on Linux for both targets.
Check the native [starter](tools/rust-qa/prototype/msi/rebuild-imports.md#starter-for-llvm-mingw-packages)
separately. Never run these images in Cloud. Use the actual installed
file hashes and [companion](tools/rust-qa/prototype/msi/inventory.md)
for each license review. Compare the [current MSI evidence](docs/rust/msi-llvm-review.md)
with [Rust target libraries](docs/rust/windows-rust-std.md) and
[CRT and unwind inputs](docs/rust/mingw-rights.md). Keep trial and earlier MSVC evidence separate.
Verify the [runtime credits](docs/rust/windows-rust-std.md#windows-runtime-credit-file)
inside each new Windows notice archive. Preserve historical notice bytes
and the IETF code grant when checking the prose reference.
Keep [the x64 BSD notices](docs/rust/windows-division-notice.txt)
in the portable and installed x64 notice ZIP. Supply them separately
with the c77a5a00 predecessor. Verify their [source chain](docs/rust/windows-rust-std.md#accompanying-division-notice)
and the [ZIP composition](docs/rust/msi-notice-terms.md#spdx-file-decision-for-the-installed-zip)
separately. Keep conclusions tied to their specific files and builds.
Follow the [editor controls](docs/rust/msi-editor-terms.md) and
[worker checks](docs/rust/msi-worker-terms.md) before applying conclusions
to optimized Windows builds. Verify [installer membership](tools/rust-qa/prototype/msi/installer_terms.py)
including the embedded action separately from the companion sources.
For the [35097ab0 reconciliation](docs/rust/msi-rights-35097ab0.md)
check mapped data as well as code and compare generated database text
separately from the cabinet. Preserve the original companions.
For the [6860e960 pair](docs/rust/msi-rights-6860e960.md) reconcile the
complete database string pool, the previous excerpt decisions and
each new product's own application and notice hashes.
Use the [supplemental rights checks](docs/rust/msi-coverage-6860e960.md)
to count overlapping archive reviews once and to compare sequence
choices with both the Windows Installer references and WiX source.
Reproduce the [private SPDX supplements](docs/rust/msi-spdx-6860e960.md)
separately. Keep partial copyright text distinct from file conclusions.
For new portable and installer documents check the paired generator
revision and preserve historical creator strings on replay.
For the [range decisions](docs/rust/msi-snippets-6860e960.md) verify
the document hashes as well as the one-based inclusive SPDX ranges
against each cabinet. Check [database selection](docs/rust/msi-schema-scope.md)
and [operator inputs](docs/rust/wix-operator-scope.md) separately.
Keep [prior operator use](docs/rust/wix-operator-history.md) separate.
For the [copying decisions](docs/rust/msi-obligations-6860e960.md)
verify both portable application links, use the matching range reader
mode and preserve the original installer and transfer hashes.
For [named support links](docs/rust/msi-operator-obligations.md#regular-packaging)
verify generated definitions, the Rust-only message build and the named
MSI export separately from historical SDK and ordinal receipts.
For the [paired MSI decisions](docs/rust/msi-decisions-e2845a6c.md), keep
the original companions, pin the correct review and verify the separate
SPDX files against each cabinet with `--decisions` and its product revision.
Recheck both program links, repeated byte ranges and the notice manifest
before transferring a selection. Operator rights require separate records.
Before using [candidate or VM artifacts](docs/rust/candidate-access-e2845a6c.md),
check actual repository visibility and recipient access. Keep the public
upload guards in place and verify them with `tools/tests/test_workflow_security.py`.
A skipped build supplies no package evidence. For [candidate uploads](docs/rust/candidate-access-e2845a6c.md#retention-for-new-candidate-runs)
check the first attempt, shared Windows clock and actual source and
program listing times. Include intermediate copies after failures.
For new Windows candidates verify the [early project](tools/rust-qa/prototype/offline/candidate-project.md)
before the mixed x64 kit. Check both architectures and keep the upstream
cache out of the upload. Check the [restored project](docs/rust/windows-project-recovery.md)
with the exact revision and preserve all four x64 compiler results separately.
For [source receipts](docs/rust/candidate-project-receipts.md) keep both
raw service listings and use the exact workflow revision. Check the
Linux architecture, program windows and all embedded project packs.
Keep the original ZIPs, receipts and private operator records outside Git.
For [Windows support and compiler recovery](docs/rust/windows-support-recovery.md)
check the program downloads against the early project, portable
notices and both MSI stages. Verify the three attachments on the
mixed x64 kit before extracting its original inputs. Give the
historical WiX reader only its six support inputs in a separate
directory. Preserve the complete downloads elsewhere.
For the [single-commit trial](docs/rust/public-project-dabdd611.md)
keep anonymous recovery distinct from authenticated ZIP delivery.
Verify [both MSI download stages](docs/rust/candidate-project-receipts.md#verify-both-msi-downloads-and-the-x64-recipe)
and recompute the version from full history before using the report
in an isolated one-commit guest. Keep the regular builder unchanged.
Run native binding only on the licensed disconnected Windows x64 VM.
For the [regular Linux archive](docs/rust/linux-recovery-9694c2ee.md)
compare both workflow TAR pins. Use the product tree to select the
regular archive count. Preserve the earlier 14-change trials separately.
Relink the editor and Notebook in a disposable build cache. Check the
[standalone MSVC uploads](docs/rust/notebook-downloads.md#restore-both-standalone-msvc-notice-archives)
separately. Verify their own project packs, platform-specific notices,
actual compiler inputs and operator rights.
For [recipient trials](docs/rust/source-duties-e2845a6c.md)
distinguish the original archive, the [filtered inputs](docs/rust/base64-projection-e2845a6c.md)
and any additional history. For [public Linux inputs](docs/rust/linux-public-e2845a6c.md)
verify the observer and product commits and all 486 inputs without a QA
transfer. Keep the acquisition cache separate. The [Ubuntu job](.github/workflows/rust-linux-public-replay.yaml)
has no uploads. Check the [rebuilt Flatpak](docs/rust/linux-public-e2845a6c.md#check-a-rebuilt-flatpak-without-the-actions-archives)
with `--rebuilt` separately from historical imports. Compare the [Linux relink](docs/rust/linux-recipient-e2845a6c.md)
and [Windows rebuild](docs/rust/windows-recipient-e2845a6c.md) separately.
For the [Windows x64 public trial](docs/rust/windows-public-e2845a6c.md)
verify the five tool archives and all image digests. Keep regenerated
compiler records separate from the original MSI binding inputs.
For [installer input reconstruction](docs/rust/windows-installer-public-e2845a6c.md)
retain the original working path inside the namespace. Verify both
portable assemblies and the independent four-file comparison. The
historical MSI hash is an input until the authorized native rebuild.
For [public MSI recipient records](docs/rust/recipient-record-e2845a6c.md#public-reconstruction-records)
check the four binding files alongside all 22 public inputs. Compare
the actual received MSI to the output of that rebuild.
Keep the [private SDK supplement](docs/rust/recipient-sdk-e2845a6c.md)
with the corresponding public record. Preserve both raw pack hashes
and the effective source archive identity. For both WiX text selections
[reconstruct the archive](docs/rust/recipient-sdk-e2845a6c.md#reconstruct-the-source-archive)
at capture and repeat with `--replay-area` at review. Verify the .NET and Visual
Studio reports at capture and review. Keep tool rights, origin and
actual recipient access separate from report hashes.
Repeat the [Windows support and notice checks](docs/rust/wix-reference-terms.md#windows-support-and-notices)
without Linux build media for both Windows-only preflights. Compare
[web sample terms](docs/rust/wix-web-fixtures.md#repeat-privately)
only against the operator's full TAR. Keep the project license and
source notices beside the SDK inputs. Check historical raw pack
matches even when the complete SDK receipts differ.
For [Windows source edits](docs/rust/windows-modifications-e2845a6c.md)
use the product's fixed staging path and keep the VM worker separate.
For [both Windows payloads](docs/rust/windows-payloads-e2845a6c.md)
retain the seven additional records and separate the new compiler
receipts from the packaged originals. Check the [embedded source
fixtures](docs/rust/source-duties-e2845a6c.md#prebuilt-files-in-the-source-archives)
and [Windows import sources](docs/rust/windows-imports-e2845a6c.md).
For a new product [export the matched selection](docs/rust/regular-fixtures.md#microsoft-import-sources-and-permissions)
from the candidate records. Rebuild all three GNU LLVM archives in a
separate guest without the original libraries.
Check [historical Util sources](docs/rust/wix-util-sources-e2845a6c.md)
separately from retained symbols. Check the [Windows update](docs/rust/wix-update.md),
[Candle metadata](docs/rust/wix-candle-sources.md#which-firegiant-inputs-still-need-confirmation)
and [nested test actions](docs/rust/wix-util-downloads.md#actions-inside-the-historical-test-packages)
as historical inputs without executing them. Distinguish [Burn payloads](docs/rust/wix-burn-fixtures.md)
from references. Keep the full TAR off recipient media and test the
[original text profiles](docs/rust/wix-selected-texts.md) separately.
For the [DTF comparison](docs/rust/wix-dtf-trial.md), compare the
two changed library paths before correcting the configurations.
Keep the original SDK and local guest checks separate.
For the [FireGiant comparison](docs/rust/wix-candle-sources.md#repeat-on-linux)
compile the distribution class separately and check the 3.11.1 control.
For a later [assessment listing](docs/rust/assessment-access-e2845a6c.md#compare-a-later-listing)
compare the original TSVs with `--baseline`. Keep agreements, the [operator worksheet](docs/rust/candidate-access-e2845a6c.md#private-operator-worksheet)
and the detailed access inventory outside Git.
[Compare private working copies](docs/rust/operator-inventory.md#compare-private-working-copies)
against every frozen worksheet. Check the referenced evidence separately.

For a [Linux x64 object comparison](tools/rust-qa/prototype/offline/native-provenance.md),
match the hosted link record to the original package revision and check
the SQLite and ring sources against their packaged notices.
Check the [ring assembly generators](tools/rust-qa/prototype/offline/assembly-regeneration.md)
in isolation against the original x64 ELF sources.

For changes to the product renderer, compare the ordinary GNOME editor
with and without [a single lost Vulkan submission](tools/rust-qa/prototype/README.md#restore-the-editor-after-graphics-device-loss).
Use the [loader queue dispatchers](tools/rust-qa/graphics/queue_loader.rs)
when the replacement device returns different function addresses.
Keep the original observer results and check the matching one- or two-loss build.
Check [first device creation](tools/rust-qa/prototype/gnome_first_device.md)
with one refused request and with both requests refused.
For terminal window errors, [hold both startup workers](tools/rust-qa/prototype/gnome_first_device.md#startup-exit-without-a-display)
and verify child completion in both orders on Linux.
Check the draft, keyboard focus, new surface, original watcher and Quit.
Repeat with `--outage`, `--second-loss` and both [confirmed import](tools/rust-qa/prototype/gnome_graphics_import.py)
outcomes. Verify the original owner while waiting and one import on completion.
Run the [Orca traversal](tools/rust-qa/prototype/gnome_reader.md) and
[IBus composition](tools/rust-qa/prototype/gnome_ime.py) on the paired package.
Move the [same Wayland editor across two scales](tools/rust-qa/prototype/gnome-mixed-dpi.md).
Check keyboard focus, draft edits and rendered pixels on both monitors.
For a [local GNOME pair](tools/rust-qa/performance/product/README.md#private-x64-packages),
match both portable images to the selected Flatpak before testing Close and Open.
Use the [installed GNOME comparison](tools/rust-qa/performance/product/README.md)
on an otherwise idle host. Keep Xwayland timings separate from Wayland trials.
On the local Windows x64 VM compare the ordinary editor with the separate
[device recovery fixture](tools/rust-qa/windows-device-recovery/README.md).
Check CPU retry and device loss with the editor both visible and hidden.

For [Unicode filter migration](docs/rust/acceptance.md#filter-selection-at-55eead68),
compare the raw lists and both .NET loader results on separate profiles.
Keep Save and scan observations separate from direct YAML imports.
For changes to scan counts, switch between English and German after a
completed scan. Check the last scan under its own heading before a new
report arrives. Repeat the [pending failure and recovery](tools/rust-qa/prototype/gnome_album_poll.py)
on GNOME and compare the ordinary German Windows x64 editor on NTFS.
Keep worker reports and saved activity separate from translated desktop text.
For manual scan notifications, [keep a file changing until the deadline](tools/rust-qa/prototype/README.md#manual-scan-with-a-file-still-changing).
Count both warning and completion messages before and after the retry.
On the [local Windows desktop](tools/rust-qa/windows-local/desktop-connection/README.md#manual-scan-in-two-languages-on-windows),
check the warning and final completion in Explorer and the scan error and
counts in the same paused editor in English, German and English again.
For changes to settings lists, check the Language combo box's expanded
state through Windows UI Automation. Expand, collapse and reopen it in
both languages before choosing a value.

For [historical input comparisons](docs/rust/candidate-source-clocks.md)
[compare the early Windows originals](docs/rust/early-windows.md)
against their own compiler and source records. Keep availability,
tool grants and independent recovery separate. Verify
the [Notebook compiler](tools/rust-qa/desktop-consumer/README.md#repeat-the-windows-compiler-check)
before staging future native Windows images.
For changes to the reusable tray and desktop lifecycle, run
[Job Notebook](tools/rust-qa/desktop-consumer/README.md) beside the ordinary
product on GNOME and the local Windows VM. Check the hidden job, saved setting,
tray Open and Quit, and activation of the correct profile after restart.
For changes to [shared filesystem paths](docs/rust-desktop-standard.md#rds-10-proving-reuse),
run the [handle tests](rust/crates/safe-fs/tests/handles.rs) with two recovery
areas and a separate settings name. Check the existing product path through
interrupted album recovery and the original settings lock on Linux.
On Wayland [queue Close and Open together](tools/rust-qa/prototype/gnome-rapid-activation.md).
Check the draft, original watcher and first upload on the new surface.
For [Restart followed by Quit](tools/rust-qa/prototype/gnome_quit_check.md#quit-and-a-queued-tray-restart),
compare the ordinary editor and a busy main thread. Check the start and
stop counts before relaunch and after the last upload returns.
During [Quit with a pending check](tools/rust-qa/prototype/gnome_quit_check.md),
try starting another watcher after the first one exits. On the local
[Windows desktop](tools/rust-qa/prototype/shipping-handover/windows/tray-minimized.md),
check minimized Close and Open, then Quit before the saved check returns.
On a third profile compare background and ordinary secondary launches,
then use the native menu to Quit with a pending check. Replay older
one- and two-profile observations with their own versions.
Also compare [pausing during a check and restoring without a tray](tools/rust-qa/prototype/gnome_quit_check.md#pause-during-a-check-and-restore-without-a-tray).
Check Scan availability on Wayland, then live logs and Settings after
the original X11 window returns without an activation request.
For login startup changes, [quit while an approved change is being written](tools/rust-qa/prototype/gnome-login-quit.md).
Verify the saved file identity and checked setting on the next launch.
The [first functional prototype](docs/project.md#first-functional-rust-prototype)
prioritizes end-to-end product behavior on Windows x64 and Linux x64 with GNOME.
Use the [native product entry points and private profile](docs/rust/prototype.md)
for the prototype's folder, upload, download and restart checks. Build the
[Linux pair from its Git revision](tools/rust-qa/prototype/README.md) and run the
Windows pair from the same commit on the local VM. The
[local Windows VM guide](tools/rust-qa/windows-local/README.md) records
the December 4 backing-image checksum finding and its impact on the next guest run.
Build candidate packages from one commit on `rewrite/rust` with the
[MSI](.github/workflows/rust-candidate-windows.yaml) and
[Flatpak](.github/workflows/rust-candidate-linux.yaml) workflows. Both
trigger on changes to their respective workflow file. Keep Windows x64
execution on the local VM. Label both ARM64 builds experimental.
For the [local Rust Flatpak](tools/rust-qa/prototype/flatpak/README.md),
use a fresh test installation to check the normal desktop launch, second
activation, transfer history through an update and ordinary uninstall.
For [GNOME menu activation and repair](tools/rust-qa/prototype/flatpak/README.md#open-the-installed-app-from-the-gnome-grid-and-repair-it),
compare the installed icon, worker and transfer before and after repair.
Check the absent icon and retained profile after removal.
If the desktop account cannot register watches, keep the fresh-Shell
control and [check live refresh in the isolated guest](tools/rust-qa/prototype/flatpak/menu-guest/README.md).
For [the local x64 package](tools/rust-qa/prototype/flatpak/menu-guest/README.md#private-x64-packages)
verify the selected revision’s Fedora medium, host input record and
matching observer revision before starting the guest. Keep the
excluded control in its own private directory. Compare the 15 drivers
at `04b07ae3` and `45924d7e` with their respective trees. Use
`media-09` with the corresponding package and host report.
Keep the earlier private packages paired with `media-08`.
For [Flatpak login on Fedora](tools/rust-qa/prototype/flatpak/login-guest/README.md),
verify the signed runtime exports and selected bundle before boot.
For the [private login checks](tools/rust-qa/prototype/flatpak/login-guest/README.md#private-x64-packages)
keep both preflights separate from completed logins.
After logout, allow Return only while the same local GDM greeter
remains alone on seat0. Stop sending keys when the session changes.
Check the automatic start in the second GDM session before opening the editor.
For [logout during an upload](tools/rust-qa/prototype/flatpak/login-guest/README.md#end-the-session-during-an-upload),
check the held reply in the second session, the saved mapping before
the third login and the late arrival after login in the isolated guest.
For changes to session shutdown, [cancel the first logout and confirm the second](tools/rust-qa/prototype/README.md#cancel-and-confirm-logout-on-a-private-desktop).
Check both watcher lifetimes, the held reply and the saved transfer.
For [unavailable camera folders](tools/rust-qa/prototype/flatpak/mount-check/README.md)
compare the native mount, granted directory and stock lock refusal.
For changes to an existing chooser-selected source, run the stock portal's
[folder repair comparison](tools/rust-qa/prototype/flatpak/README.md#use-an-external-test-folder).
Check the user's explicit folder grant, both originals and a normal restart.
For a path edit with [existing transfer history](tools/rust-qa/prototype/flatpak/README.md#existing-transfer-history-after-a-path-change),
use the qualified Documents provider and test upload-all and a named mirror.
Repeat both with `--interrupt-portal-save`. Compare the previous row IDs,
the exact originals, the account clock and refusal of a replacement directory.
Use the
[isolated Immich server fixture](tools/rust-qa/prototype/immich_server.py)
to verify real transfer bytes and recoverable trash. Repeat the
[GNOME first launch against Immich](tools/rust-qa/prototype/README.md#gnome-first-launch-with-immich-342)
with the extracted desktop and confirm one original after restart. For
[interrupted fresh profile creation](tools/rust-qa/prototype/README.md#restart-an-interrupted-first-launch-on-gnome),
open the same directory in the native editor and verify the first transfer
and its saved mapping on the next launch. For
[HTTPS first launch](tools/rust-qa/prototype/README.md#first-upload-over-https-with-system-trust),
compare the unknown-issuer refusal and the accepted original with the
HTTP exception off on GNOME and the local Windows x64 VM. For a
[video upload](tools/rust-qa/prototype/README.md#transfer-a-video-over-https),
observe the filename in Overview while the request is in progress, then
retrieve the complete original from Immich before and after restart. Exercise the
[three folder modes in one profile](tools/rust-qa/prototype/README.md#pause-and-resume-all-three-folder-modes)
on GNOME and the local Windows x64 VM. Compare photos added during the pause
with a new arrival after monitoring resumes, then reopen the desktop.
Exercise the
[cross-source download order](tools/rust-qa/prototype/download_order.py) and
[overlapping folders and concurrent changes](tools/rust-qa/prototype/overlap_delete.py)
with the packaged worker on both x64 systems. For
[remote timestamps without an offset](tools/rust-qa/prototype/README.md#remote-timestamps-without-an-offset),
compare the signed or installed .NET worker with the native Rust package
across the two clock changes. Check download order, file times and identities
after a second start, including both NTFS time attributes on the local VM.
Pass the older worker with `--upgrade-from` to check repaired on-disk times
and transfer history for files downloaded before the update. For
[unavailable originals](tools/rust-qa/prototype/README.md#unavailable-originals-in-a-one-file-download-batch),
check a one-file batch across two albums through recovery in the same watcher.
For changes to the [download space reserve](tools/rust-qa/prototype/download_reserve_stream.py),
compare empty and interrupted originals at the limit with the signed worker.
Check the filename, localized guidance and automatic retry on both x64 desktops.
Measure original requests while a second drive receives a photo. After a
[partial download](tools/rust-qa/prototype/download_reserve_partial_retry.py),
check space recovery, a replacement ID and a shorter original. Exercise
[album removal during the wait](tools/rust-qa/prototype/reserve_retry_immich.py)
against isolated Immich alongside an independent upload.
For changes to the bidirectional folder editor, compare its named and unnamed
album scope on [GNOME](tools/rust-qa/prototype/README.md#named-bidirectional-album-on-gnome)
and [Windows](tools/rust-qa/prototype/shipping-handover/windows/README.md#receive-a-newly-published-album-original-on-the-windows-desktop).
For a missing named album, verify the current Overview and recovery on
[GNOME](tools/rust-qa/prototype/README.md#a-named-album-is-missing-on-gnome)
and [Windows](tools/rust-qa/prototype/shipping-handover/windows/README.md#a-configured-album-is-missing-on-windows).
Check a second upload inbox and deferred cleanup against
[isolated Immich](tools/rust-qa/prototype/missing_album_immich.py).
On GNOME edit an exclusion that matches a literal backslash in a root filename
and check the album and the local original across restart.
When changing remote filename handling, verify an independently published
Linux basename with a literal backslash, a regular photo in the same album
and the [incomplete library inventory](tools/rust-qa/prototype/remote_filenames.py).
Check that Windows keeps a previously mapped file when it skips the remote name.
For a mirror with the album field empty, upload and download one photo each
in the root and in an album folder. Check all four server IDs, memberships,
local file identities and repeat transfers after restart on
[GNOME](tools/rust-qa/prototype/README.md#unnamed-library-mirror-on-gnome) and
[Windows](tools/rust-qa/prototype/shipping-handover/windows/README.md#sync-unassigned-and-album-originals-on-the-windows-desktop).
Verify [album removal](tools/rust-qa/prototype/album_unassign.py),
[ongoing connectivity](tools/rust-qa/prototype/connection_status.py) and
[native filesystem wakeups](tools/rust-qa/prototype/native_watch.py) through the ordinary worker.
For [background connection history](tools/rust-qa/prototype/connection_history.py),
compare the saved log levels after a failing request and a successful fallback.
Check [request timeouts](tools/rust-qa/prototype/connection_deadline.py) and
[Stop with an upload in progress](tools/rust-qa/prototype/connection_stop.py) on both x64 workers.
On GNOME use `--check-logs connection-history` to reopen the outage and recovery in the session log.
For Windows use the [standard-user desktop observer](tools/rust-qa/prototype/shipping-handover/windows/connection_history_ui.py).
For [upload ordering](tools/rust-qa/prototype/README.md#upload-order-when-local-modification-times-match),
observe two equal-time photos admitted in separate scans, a due retry and a
later edit to an already queued photo. Compare the uploaded bytes, current
file time and mappings through restart on GNOME and local Windows x64.
For [upload batches](tools/rust-qa/prototype/README.md#upload-batch-interval-and-size),
compare a single photo, a full batch and the next single photo against
the shipping worker. Check the visible pending count, HTTP times and
transfer history after restart on both x64 desktops.
If GNOME cannot register a native watch, use the
[isolated batch trial](tools/rust-qa/prototype/gnome-inventory-uid.md#observe-the-upload-batch-interval).
For [overlapping batches](tools/rust-qa/prototype/upload_batch_overlap.py),
compare one and two photos in identical and nested folders in both
source orders. Check the stable pending count, timing, requests, album
and mapping after restart. Keep the failed control at `98cc6afe`.
For [overlapping upload folders](tools/rust-qa/prototype/README.md#one-original-selected-by-two-upload-folders),
compare both source orders with the signed worker and reopen the older prototype's duplicate mappings.
For [different mount paths to one original](tools/rust-qa/prototype/README.md#two-mount-paths-to-the-same-original),
test both source orders, edit through the second path and compare both
mapping identities on restart. Check independent directories separately.
For [a different subfolder during an upload](tools/rust-qa/prototype/README.md#a-different-subfolder-during-an-upload),
check the replacement after a fresh inventory in the same watcher,
the original in the moved folder and the next cold start.
For [different originals sharing a filename](tools/rust-qa/prototype/README.md#different-originals-sharing-a-filename),
check the selected bytes, persisted asset ID and filename on both native filesystems.
For [albums sharing a local directory](tools/rust-qa/prototype/README.md#albums-sharing-a-local-directory),
check independent uploads and downloads, the original directory identity after the titles diverge,
and the owned album after a local directory replacement.
For [large album mirrors](tools/rust-qa/prototype/README.md#unnamed-library-mirror-on-gnome),
compare 512 and 513 direct folders on each x64 filesystem. Check a root
upload, both downloads, album ownership and an ordinary GNOME restart.
Run the [local Windows comparison](tools/rust-qa/windows-local/desktop-connection/README.md#guided-switch-from-installed-wpf-and-return)
in the same standard account as the second guided profile import.
For [backslashes in Linux album directories](tools/rust-qa/prototype/README.md#backslashes-in-linux-album-directories),
compare the signed .NET import with the upgrade of a real older Rust mirror.
Check both album IDs, the original directory and file identities, and retention
of the old mappings while another process holds the SQLite writer. Check
the private recovery receipt against a same-size replacement after restart.
Reopen a stopped copy with the signed Linux worker using `--return-to-shipping`.
On [local Windows x64](tools/rust-qa/prototype/shipping-handover/windows/README.md#a-backslash-and-an-underscore-in-windows-album-titles),
compare a fresh profile with the extra album left by the former Rust worker.
For [reserved album titles](tools/rust-qa/prototype/README.md#reserved-album-titles-in-the-library-mirror),
check independent downloads and the previously mapped folder through a
remote rename, a cold restart and recovery on GNOME and the local NTFS guest.
For [local deletion with independent upload inboxes](tools/rust-qa/prototype/README.md#local-mirror-deletion-with-independent-upload-inboxes),
verify the exact soft-trash request and all surviving mappings after restart.
Exercise copies appearing during the global album query and local comparison.
For [replacement during the deletion interval](tools/rust-qa/prototype/README.md#replacement-during-the-deletion-interval),
keep the same watcher through expiry. Check a late original, cleanup
after an album switch and the confirmed unlink with and without its
private receipt. Compare the signed worker and both source orders.
For [remote trash while editing](tools/rust-qa/prototype/README.md#edits-during-remote-trash),
verify the held original, recovery copy and rolled-back mapping on both x64 workers.
For [membership removal in a large album](tools/rust-qa/prototype/README.md#removing-a-photo-from-a-large-immich-album),
check the original local file in recovery, edits through an open handle and
the asset's surviving membership in another Immich album.
When [membership returns before the local move](tools/rust-qa/prototype/README.md#restoring-membership-before-the-local-move),
check an edit that restores the prior timestamp, an unchanged original
and an identical replacement on both x64 workers. Check the original
file identity and both mappings after two fresh starts.
For a membership change while the watcher is stopped, reopen the packaged
[GNOME editor](tools/rust-qa/prototype/README.md#album-membership-changes-while-gnome-is-closed)
and the [local Windows editor](tools/rust-qa/windows-local/desktop-connection/README.md#album-membership-changed-while-windows-was-offline).
Compare the recovery file, the unaffected
album and the [cold-start controls](tools/rust-qa/prototype/cold_album_membership.py).
On Linux, reopen the same [private ext4 image](tools/rust-qa/prototype/offline_membership_remount.py)
after detaching and reattaching it. Compare the recovered inode and the surviving album.
If the desktop cannot attach the loop device, run the same trial in the
[offline Noble guest](tools/rust-qa/prototype/README.md#remount-in-a-disposable-linux-guest).
Distinguish guest filesystem recovery from host desktop permissions.
For [process loss before the recovery move](tools/rust-qa/prototype/offline_membership_interruption.py),
compare the first two scans with the duplicate upload and album assignment at `5ec834d`.
Repeat with `--after-move` and an edited recovery file. Check the original
mapping through all three Linux directory errors with `--check-flush`.
Verify the [first-start marker](tools/rust-qa/prototype/shipping-handover/README.md)
also refuses a second failed flush. Check the original
older worker's mark after `--wait-expiry` and both ordinary GNOME relaunches
against private Immich using `--named-mirror interrupted-removal`. Run the
[local NTFS interruption trial](tools/rust-qa/windows-local/desktop-connection/membership_interruption.py)
with the archived control. Record the observed filesystem and SQLite boundary.
For a stop during the commit, retain the native database and rollback journal.
Compare two starts of that profile with two starts after a completed commit.
Use the [recorded NTFS database pair](tools/rust-qa/prototype/rollback_recovery.py)
on both workers, then check a new upload and its checkpoint. On GNOME also run
the [journal interruption](tools/rust-qa/prototype/README.md#a-rollback-journal-left-before-sqlite-writes-the-database)
with the ordinary editor and private Immich.
When the main database already has changed pages, run the
[GNOME hot journal comparison](tools/rust-qa/prototype/README.md#a-rollback-journal-after-sqlite-writes-database-pages).
Check the original row IDs on a disposable recovered copy before reopening the desktop.
Verify that passive inspection preserves both files and that the running editor
shows the recovered account time. Repeat the [installed WPF handover](tools/rust-qa/windows-local/desktop-connection/README.md)
with the interrupted profile on the local x64 guest.
Check the [four Linux disk-full cases](tools/rust-qa/prototype/hot_journal_space.py)
before and after freeing space in the same profile.
For same-folder rename changes, run the [257-photo trial](tools/rust-qa/prototype/large_folder_moves.py)
and verify [local removal beyond the first 256 files](tools/rust-qa/prototype/large_folder_deletion.py)
against a surviving outside link, a replacement and a restarted watcher.
If the desktop account cannot register an inotify watch, retain its
diagnostic and repeat the [GNOME deletion with a separate UID](tools/rust-qa/prototype/gnome-inventory-uid.md#remove-the-257th-photo).
For the [corresponding Immich comparison](tools/rust-qa/prototype/gnome-inventory-uid.md#verify-the-originals-against-immich)
verify all 257 original downloads, including the trashed photo.
For [large upload folders](tools/rust-qa/prototype/README.md#upload-all-from-a-large-local-folder),
check the filtered source, the first ordered batch of 100,001 JPEGs and the
reopened mapping history on both packaged x64 workers. On GNOME use
`--large-upload-folder` for the desktop upload and restart against Immich.
For a [bidirectional folder with many excluded files](tools/rust-qa/prototype/large_sync_inventory.py),
compare the signed worker with the two packaged x64 workers. Check the
100,000-entry boundary, both originals, interrupted server inventory and
the mappings on restart. Use `--named-mirror large-filtered` for GNOME
and `--sync-inventory-control` with the guided second import on Windows.
For [large saved histories](tools/rust-qa/prototype/README.md#large-histories-in-an-active-mirror),
test excluded mappings on the active account and source, including the
row and byte limits, filter edits, duplicate IDs and a malformed last
row. Keep the retired-account import and active mirror checks separate.
On both x64 platforms check [large album histories and local renames](tools/rust-qa/prototype/README.md#large-album-histories-and-local-renames).
Confirm the independent root and album downloads, the original IDs after
renaming a folder or photo, and the refusal to move unrelated content.
On Linux also check the former underscore and literal backslash directories.
For [NTFS rename observations](tools/rust-qa/prototype/README.md#same-folder-renames-without-a-notification),
compare the 257th download on a periodic-only mirror and a watched
mirror. Record a refused direct folder rename separately from the
comparison that temporarily moves the synthetic children.
For a [remote album rename with 257 active files](tools/rust-qa/prototype/README.md#remote-rename-of-an-album-with-257-active-files),
check the original binding through two blocked moves and the successful
retry. On NTFS rename the last download twice before the next inventory
can reopen the intermediate name.
For [a saved mapping at the rename destination](tools/rust-qa/prototype/README.md#a-saved-mapping-at-the-rename-destination),
verify two refusals in both directions, the original lease and both files.
Revert the name and retry with a vacant target in the same watcher.
On the [local NTFS guest](tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md),
cancel a classic delete disposition on both the
first and 257th files and inspect the same open handle through cancellation.
For a newly downloaded 257th file, verify that the worker holds it at the
first completion report and after an immediate move the last unlink reaches
only the mapped asset. Exercise a failed handoff with an independent file at
the published name, including a retry with matching bytes and timestamp.
For overlapping sources return an independent file to the original name
during the other source's download, then move it out before the next scan.
Run the rename trial
with `--guards` on each packaged x64 worker. For folder-mode edits or release
checks, also exercise `--check-startup-settings` on the private GNOME desktop.
For a newly added folder, check the root and a child before opting into
subfolders and again after restarting the editor on each x64 desktop.
If a single empty test directory hits the host inotify limit, use the
[separate GNOME test account](tools/rust-qa/prototype/gnome-folder-scope-uid.md)
and verify the root and child watches before checking uploads.
For the [album suggested for a new upload folder](tools/rust-qa/prototype/README.md#album-names-when-adding-a-folder),
compare the first folder choice, a custom name, an explicitly cleared name
and a switch to bidirectional sync. Check each photo's album after restart.
For the [local Windows first launch against Immich](tools/rust-qa/prototype/shipping-handover/windows/README.md#windows-first-launch-against-immich-342),
compare the server's original and album membership with the NTFS mapping
before and after relaunch. On a fresh guest, use the
[disposable Windows desktop and private API peer](tools/rust-qa/windows-local/desktop-connection/README.md#first-launch-with-a-private-immich-server)
and verify the standard user's result and normal guest shutdown.
For changes to the [portable Windows starter](tools/rust-qa/windows-local/desktop-connection/README.md#portable-start-on-a-fresh-windows-desktop),
use a clean guest without the Visual C++ redistributable and check
the editor, transfers and restart with the system UCRT. Use the old
dialog and installation control only with an archived MSVC pair.
For [source exclusions](tools/rust-qa/prototype/README.md#filename-and-directory-exclusions-from-a-net-profile),
compare the signed .NET filter with the uploaded bytes and saved rows on both x64 platforms.
For changes to filter entry in the editor, type comma- and semicolon-separated
values in the ordinary desktop and check the saved lists and uploaded originals
after restart on GNOME and Windows x64.
For permission display changes, use the [delayed GNOME check](tools/rust-qa/prototype/gnome_permissions.py)
and [Windows live settings trial](tools/rust-qa/prototype/windows_live_apply.py)
to verify which draft receives a late worker result.
Compare optional and required permission denials through **Save and apply** on
[GNOME](tools/rust-qa/prototype/README.md#optional-and-required-immich-permissions-on-gnome)
and [Windows](tools/rust-qa/prototype/shipping-handover/windows/README.md#optional-and-required-album-permissions-on-windows).
Check the reason, the original watcher and the saved folder after restart.
For a [saved connection check with a disconnected folder](tools/rust-qa/prototype/offline_connection_check.py),
compare a valid and a revoked key, the saved revision and the next upload
after reconnecting the folder on both x64 platforms.
On [Windows x64](tools/rust-qa/windows-local/desktop-connection/README.md#check-a-saved-connection-with-a-detached-folder),
wait for a failed scan with the test drive absent. Check the original
watcher, an independent inbox, two refusals of a replacement directory
and the first transfer from the original directory after reattachment.
For changes to saved API key display, reopen both a fresh profile and a
retired .NET test profile on [GNOME](tools/rust-qa/prototype/README.md#show-the-saved-api-key-on-gnome)
and [Windows x64](tools/rust-qa/prototype/shipping-handover/windows/README.md#show-the-saved-api-key-on-windows).
Check explicit reveal, replacement, stale settings and the imported transfer history.
For manual scans, change the saved settings while monitoring is paused.
Check the refused scan, explicit reload and subsequent transfer on
[GNOME](tools/rust-qa/prototype/README.md#manual-scan-with-externally-saved-settings)
and [Windows](tools/rust-qa/prototype/shipping-handover/windows/README.md#manual-scan-after-an-external-folder-change).
For changes to album polling, check the [disconnected watcher and local upload deadline](tools/rust-qa/prototype/remote_poll.py)
and use the isolated Immich fixture to compare delivery with scoped and realtime-capable keys.
When the Linux host user has exhausted its inotify quota, run this worker trial with
[`native_watch_container.py --remote-poll`](tools/rust-qa/prototype/native_watch_container.py) under a separate UID.
For [recent deletions across mirrors](tools/rust-qa/prototype/README.md#recent-deletions-across-two-mirrors),
check both source orders before and after expiry on both x64 workers.
Compare a shared ID, a path without an ID and a separate matching basename.
On the [local NTFS guest](tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#recent-deletions-across-two-folders)
verify all six imports, their clocks and the original file identities.
For a [post-transfer recovery copy](docs/rust/prototype.md#recover-a-saved-state-after-transfers),
compare both generations through the [shipping readers](tools/rust-qa/prototype/checkpoint.py).
Exercise a [Linux bind mount](tools/rust-qa/prototype/checkpoint_mount.py) and the
inherited NTFS permissions on the local x64 VM. For a
[checkpoint after a local deletion](tools/rust-qa/prototype/checkpoint_deletion.py),
verify the recoverable Immich trash request and read both generations with
the shipping mapping and account-clock readers. If inotify is exhausted,
use the [separate UID trial](tools/rust-qa/prototype/README.md#read-both-sides-of-a-recoverable-deletion).
Run the [uploadNew stop and restart test](tools/rust-qa/prototype/upload_new_stop.py)
and the [final inventory of new arrivals](tools/rust-qa/prototype/upload_new_final_inventory.py)
with the packaged worker after a change to pending uploads. Use `--reorder-from`
with the previous worker to verify a saved queue across reordered filters, an
album changed and restored before restart, and a replaced original. For a
legacy queue left behind by a previously selected account or source, use
[`--legacy-scope-from`](tools/rust-qa/prototype/upload_new_legacy_scope.py).
On Linux [hold the first successful upload response](tools/rust-qa/prototype/upload_new_held_reply.py)
while editing or replacing the file. Check the original bytes at the
peer, the saved mapping after restart and the second scan.
For [edits with an earlier mapping](tools/rust-qa/prototype/upload_new_held_edits.py)
repeat all six cases with periodic scans and with native watches.
Compare the uploaded versions, the saved IDs and the next scan,
including the interrupted request and committed controls.
For [edits during a mapping commit](tools/rust-qa/prototype/upload_new_commit_edits.py)
hold an SQLite reader through journal creation. Compare in-place edits,
replacement, a previous mapping, continued watching and both controls.
Use periodic and native watches on Linux and the
[local NTFS trial](tools/rust-qa/windows-local/desktop-connection/README.md#edit-during-an-upload-mapping-commit)
on Windows. Check request order and both scans after Stop.
For [edits with a busy mapping or an overlapping album](tools/rust-qa/prototype/upload_new_mapping_edits.py)
release the SQLite lock before and after Stop in separate trials.
Check the edit before the refused file, the album asset ID on the
first scan and no further upload on the second scan.
After a rejected upload and a busy lookup, check that the original
watcher transfers the edit before Stop.
If the desktop account cannot register the 16 native watches, run
the [isolated GNOME inventory](tools/rust-qa/prototype/gnome-inventory-uid.md)
and verify the seventeenth source across Stop and two starts.
For [large upload-new folders](tools/rust-qa/prototype/README.md#upload-new-arrivals-in-a-large-local-folder),
check a live arrival and an arrival just before Stop on both x64 workers.
On GNOME use `--large-upload-folder new` to verify the first baseline and restart against Immich.
For [in-place changes in recursive Linux folders](tools/rust-qa/prototype/README.md#in-place-changes-in-a-large-recursive-upload-folder),
compare the signed worker and the extracted Ubuntu package at 256 and 1,024
subdirectories. Check same-size edits with the old timestamp and the upload history after restart.
Exercise the normal Save and apply path with reordered filters on
[GNOME](tools/rust-qa/prototype/gnome_pending_filters.py) and
[Windows](tools/rust-qa/prototype/shipping-handover/windows/pending_filters.py).
For a
[writable restart of the shipping desktop](tools/rust-qa/prototype/shipping-handover/README.md),
select the later checkpoint after a remote date correction and observe the
new download, preserved clock on restart and original file identities.
For an [in-place Flatpak handover](tools/rust-qa/prototype/shipping-handover/same-profile.md),
verify refusal without the original writer lock, its identity through both
scans and the returning desktop's recovery of the Rust transfer from the WAL.
For [read-only profile inspection](docs/rust/prototype.md#inspect-a-net-test-profile),
exercise the ordinary worker beside a [synthetic active SQLite writer](tools/rust-qa/prototype/inspect_legacy.py).
For the [x64 installed-profile switch](docs/rust/prototype.md#switch-from-the-installed-net-application),
verify retirement of the original package, the first Rust scan and a second launch with the same imported state.
On the [fresh Windows guest](tools/rust-qa/prototype/shipping-handover/windows/README.md#guided-round-trip-on-a-fresh-windows-desktop),
read the first Rust transfer and its exact account time in the returning WPF session
before adding a third photo. Check the next WPF start for repeated uploads.
For [WPF and Rust in two sessions](tools/rust-qa/windows-local/desktop-connection/README.md#wpf-and-rust-in-two-sessions-of-the-same-windows-account),
check the original owner, both transfer histories and normal guest cleanup.
For the [photo exchange between the two x64 desktops](tools/rust-qa/prototype/README.md#exchange-photos-between-gnome-and-windows),
start both packaged editors against the same disposable Immich album.
Use the [fresh guest and private GNOME session](tools/rust-qa/windows-local/desktop-connection/README.md#exchange-photos-with-a-private-gnome-desktop)
and verify removal of the encrypted guest disk and temporary profile.
Compare original bytes, asset IDs, and repeat transfers after restart on both sides.
For changes to portable login startup, register the previous archive, then
open the update from a different directory on [GNOME](tools/rust-qa/prototype/README.md#moving-a-portable-update-with-login-startup-enabled)
and [Windows x64](tools/rust-qa/windows-local/desktop-connection/README.md#updating-the-portable-directory-with-login-startup-enabled).
Check the executable and profile selected by the native startup entry.
For a [private MSI update with native event messages](tools/rust-qa/windows-local/desktop-connection/README.md#update-an-installation-with-native-event-messages),
compare the installed shortcut and message component owner with each MSI.
Check both repairs, the live update refusal and the saved history after removal.
Keep the [standalone and candidate upgrades](tools/rust-qa/windows-local/desktop-connection/README.md#test-the-two-private-x64-candidate-installers)
in separate guests. Rebuild the [archived x64 sources](tools/rust-qa/prototype/offline/windows/README.md#rebuild-a-pinned-candidate-in-the-local-x64-guest)
offline and keep the [WiX input comparison](tools/rust-qa/prototype/msi/inventory.md#compare-the-x64-ucrt-and-count-outstanding-data)
separate from any redistribution decision.
For changes to the [private MSI process check](tools/rust-qa/prototype/msi/process-guard.md),
compare the extracted Binary stream with both native builds. Verify
refusal during GUI and worker-only operation, then repeat after Quit.
For a [signed Flatpak update](tools/rust-qa/prototype/flatpak/README.md#authorize-an-installed-x64-successor),
reproduce the previous helper before proposing a new package.
When the [installed handover](tools/rust-qa/prototype/shipping-handover/installed_receipt.py)
stops at the process check, verify both live executable probes and
the separate profile lock refusal after Quit.
For changes to the first-import dialog, exercise `--guided-import` with
the signed Flatpak donor and the guided switch on the local Windows guest.
Check the source and destination shown before consent, refusal while the old
package is installed, and reopening the imported transfer history.
For changes to interrupted import recovery, run the same GNOME trial with
the [original `52b44ec` staging worker](tools/rust-qa/prototype/shipping-handover/README.md#import-into-a-writable-gnome-profile-and-return-to-net)
and verify the original donor and database family across recovery.
When changing desktop profile selection, use the signed Flatpak switch with
`--ordinary-launch` and the [local Windows switch](tools/rust-qa/prototype/shipping-handover/windows/README.md#ordinary-launch-after-a-manual-profile-import).
Check foreground and background launch, explicit activation of the same editor
and recovery after the registered destination is temporarily unavailable.
For a return copy prepared in Settings, run the signed Flatpak import with
[`--desktop-export`](tools/rust-qa/prototype/shipping-handover/README.md#prepare-the-net-return-in-the-gnome-editor)
and the local MSI switch with
[`--trial guided-return`](tools/rust-qa/windows-local/desktop-connection/README.md#prepare-the-wpf-return-in-settings).
Reject an upload, retry in the same editor and reopen the exported pair in .NET.
For a second import after newer .NET transfers, exercise the
[signed GNOME handover](tools/rust-qa/prototype/shipping-handover/README.md#import-an-updated-net-profile-on-gnome)
and the [local Windows handover](tools/rust-qa/prototype/shipping-handover/windows/README.md#import-again-after-returning-to-wpf).
Verify the former profile and its backups, the new transfer clock, refusal of
the previous login selection and an ordinary restart after one new upload.
For a [changed donor after an interrupted Save](tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#import-a-newer-profile-after-an-interrupted-save),
verify all three NTFS replacement positions and the retained settings.
For a [changed donor after staging](tools/rust-qa/prototype/shipping-handover/windows/repeat-import-changed-donor.md),
check the two separate confirmations and the login shortcut after reopening.
For changes to portable Linux import admission, run both
[signed reentry trials](tools/rust-qa/prototype/shipping-handover/legacy_reentry.md).
Check normal profile selection while monitoring, the original settings
and database during the refused startup, and recovery after Stop.
For [loss of the first registration](tools/rust-qa/prototype/shipping-handover/README.md#lose-the-first-registration-during-an-upload),
keep the original upload in flight. Compare the number of submitted
originals, acknowledgements and retained mappings with the older worker.
Check both the default and a chosen destination before registration.
Use `--case manual` for a published custom name, including a change
of data home during the request and a stopped writer. Use `--case crowded`
after a refused first import with 4,097 unrelated files.
For [interrupted successor imports](tools/rust-qa/prototype/shipping-handover/README.md#import-an-updated-net-profile-on-gnome),
repeat the reservation flush failure and change the data home. Compare
both earlier confirmations with the same staged copy and a restored
active folder, including an older worker's original receipt.
If the [retained .NET profile changes after the interruption](tools/rust-qa/prototype/shipping-handover/changed-donor.md),
repeat both flush failures with a metadata change, edited YAML and a
committed WAL. Check separate confirmation of preservation and import,
refusal to monitor the retained copy and the four tables after restart.
For a [first import interrupted before publication](tools/rust-qa/prototype/shipping-handover/changed-donor.md#first-import-before-publication),
test both registration writes and a second interruption while keeping
the copy. Verify separate confirmations and the inactive original.
Run both [first-generation restart trials](tools/rust-qa/prototype/shipping-handover/changed-donor.md#restart-with-the-first-donor-generation).
Check an interrupted settings save and the disappearance of a temporary
journal before and after the second import's registry link is written.
For [database changes before Save](tools/rust-qa/prototype/README.md#database-changes-before-save),
check the draft against the current catalog in all three journal states.
Compare the untouched settings on refusal and the backup on success.
For [older imported databases](tools/rust-qa/prototype/README.md#older-databases-before-the-first-watcher),
compare the account time before Save and after startup. Check the
unchanged donor, first backup, row IDs and tombstone in all eight cases.
For [a changed .NET donor and interrupted Rust Save](tools/rust-qa/prototype/shipping-handover/changed-donor.md#new-net-transfers-or-settings-after-an-interrupted-save),
compare both sides of the settings exchange with newer YAML and committed
WAL rows. Verify the retained settings, receipts and backup identities.
Also compare [independent transfers at the same row number](tools/rust-qa/prototype/shipping-handover/changed-donor.md#independent-transfer-histories)
in the original Rust profile and the updated .NET donor.
Run the [GNOME recovery dialog comparison](tools/rust-qa/prototype/shipping-handover/gnome-changed-donor.md)
in both languages and verify that only the fresh destination starts a watcher.
For changes to import reservations, also check an unrelated link beside
the proposed destination, both missing predecessor directories and the
[late log reservation](tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#keep-private-profiles-out-of-media-cleanup).
After WPF removal, compare access to the original configuration before,
during and after each imported Windows session.
For the previous login entry, check cancellation and explicit removal in
Settings on both x64 desktops. Preserve an entry replaced during confirmation,
then verify the current generation starts from its own login entry.
On Windows, enable the original login shortcut through the editor, capture
its target and arguments, and replay them after the second import.
For abrupt loss during this switch, stop the [Linux guest](tools/rust-qa/prototype/shipping-handover/powercut-linux/README.md)
and [fresh encrypted Windows guest](tools/rust-qa/windows-local/desktop-connection/powercut/README.md)
after the import acknowledgement and after a later checkpoint. Compare the
original receipt, asset IDs and next scan across cold boots.
Keep the [earlier Windows overlay procedure](tools/rust-qa/prototype/shipping-handover/windows/README.md#power-loss-after-the-acknowledged-import-and-the-first-rust-transfer)
for interpreting archived receipts. Do not boot either retired chain.
Run the Windows `accepted` comparison on another fresh installation.
For an [upload accepted before the local mapping](tools/rust-qa/prototype/README.md#retrying-an-upload-already-accepted-by-immich),
observe the original at the peer before stopping the worker. Compare the
returned duplicate ID with the first remote asset, its album and the local
mapping, and count the bodies actually sent on retry.
For [local cleanup after upload](tools/rust-qa/prototype/README.md#retrying-local-deletion-after-a-verified-upload),
restore write access or release the NTFS reader in the running watcher. Check
the transfer time while cleanup is pending, the original and a replacement at
the same name, and a temporary refusal of the server original after restart.
With a [shared writer](tools/rust-qa/prototype/cleanup_open_writer.md),
hold the original open for two cleanup retries. Check the account clock,
the equal-size edit with restored time, both originals and a quiet restart
on Linux and on the local NTFS desktop.
After turning deletion off, check unchanged and edited bytes, a refused
album assignment and the new-file baseline after an offline replacement.
Before a [.NET return](tools/rust-qa/prototype/cleanup_open_writer.md#export-the-selected-files-after-a-blocked-cleanup),
compare the export with and without the edited file selected. Check
the original export, both clocks and an unchanged selected control.
Repeat the [host writer and portal grant](tools/rust-qa/prototype/flatpak/README.md#a-writer-outside-the-documents-portal)
with both the stock provider and the private shared-lock control.
When both overlapping sources request cleanup, [check the album IDs](tools/rust-qa/prototype/overlap_cleanup_albums.py)
after a same-size, same-time replacement and after a refused assignment.
For [transfer history after the server reply](tools/rust-qa/prototype/README.md#transfer-history-after-immich-returns-the-asset-id),
compare the previous worker's two SQLite commits with a refused mapping on
the current package. Check both the upload and the published download on
GNOME Linux x64 and the local Windows x64 guest.
For system color changes, run the [GNOME appearance trial](tools/rust-qa/prototype/gnome_appearance.py)
and the [Windows contrast trial](tools/rust-qa/prototype/shipping-handover/windows/contrast.py)
with the packaged desktops. Check the original window across theme changes and restoration.
For error notification actions, click the real shell warning while the editor
is hidden on [GNOME](tools/rust-qa/prototype/gnome_failure_notification.py)
and [Windows x64](tools/rust-qa/prototype/shipping-handover/windows/notification_action.py).
Check the selected page, current error, unsaved draft and original watcher.
On GNOME also click the [album permission warning](tools/rust-qa/prototype/gnome_access_notification.py)
and verify the denied permission on Connection.
Exercise [independent profiles and notification-service restart](tools/rust-qa/prototype/notification_profiles.py).
For a delivery failure, verify the running watcher and unsaved draft while
[GNOME](tools/rust-qa/prototype/gnome_notification_delivery.py) or
[Windows x64](tools/rust-qa/prototype/shipping-handover/windows/notification_delivery.py)
refuses a notice. Check the editor after the next accepted notice and
exercise [invalid and late service replies](tools/rust-qa/prototype/notification_replies.py).
For overlapping synchronization and access warnings, run both orders on
[GNOME](tools/rust-qa/prototype/gnome_distinct_notifications.py) and
[local Windows x64](tools/rust-qa/prototype/shipping-handover/windows/notification_order.py).
Check both current diagnoses and the control transfer. On Linux, compare
the [next five-minute warning](tools/rust-qa/prototype/notification_replacement.py)
after retaining it, dismissing it or restarting its notification service.
When changing folder selection, reorder two saved sources while the editor
is open on [GNOME](tools/rust-qa/prototype/gnome_folder_selection.py) and
[Windows x64](tools/rust-qa/prototype/shipping-handover/windows/folder_selection.py).
Check the selected path after reload and each photo's album after a subsequent
edit, upload and restart.
When removing a watched source, check its existing files and account
history, cancellation, live apply and an ordinary restart on
[GNOME](tools/rust-qa/prototype/gnome_folder_removal.py) and
[local Windows x64](tools/rust-qa/prototype/shipping-handover/windows/folder_removal.py).
Undo an album edit in the remaining row and verify its next upload.
Compare a locally rejected empty draft with a real permission denial
and re-add a [named mirror on isolated Immich](tools/rust-qa/prototype/removed_folder_immich.py).
For the [GNOME Open logs test](tools/rust-qa/prototype/gnome_logs.py), check
the previous session's exact activity line and one new upload in the same
open window, with the original watcher and an unsaved edit. Compare the
file manager's directory URI with the saved relative path. On Windows,
also exercise the internal viewer, Event Viewer and Explorer on the local VM.
For intermittent Flatpak failures compare [immediate and delayed Open logs](tools/rust-qa/prototype/flatpak/installed-logs/README.md#compare-immediate-and-delayed-open-logs)
in fresh GNOME sessions. Check the measured wait, portal response and actual directory.
For changes to [live history](tools/rust-qa/prototype/live_log.py), read
across a UTC day boundary and a partial UTF-8 write, temporarily replace
the active directory and verify both the restored history and masked live errors.
For [individual transfer logs](tools/rust-qa/prototype/README.md#read-individual-transfers-after-restarting-the-desktop),
check two pairs of identically named photos after restarting each x64
desktop. Compare each log entry with the committed mapping and verify that
a later refused mapping produces only a failure for the affected file.
When changing external file logging, repeat the [signed Flatpak import](tools/rust-qa/prototype/shipping-handover/README.md#import-into-a-writable-gnome-profile-and-return-to-net)
with `--import-file-logs` and the [local Windows log test](tools/rust-qa/prototype/shipping-handover/windows/README.md#open-the-saved-log-destination-on-windows).
Check that the original .NET daily file retains its identity and contents.
During Windows MSI handover, use the [installed WPF image trial](tools/rust-qa/instance/cross-session/transaction/image-sharing.md)
to verify exclusion through rollback and commit on the local x64 guest.
For album membership changes with other sources configured, check the
separate upload inbox against the isolated Immich server and the alias cases
in the album removal fixture. For GNOME chooser grants, exercise the
[ordinary desktop](tools/rust-qa/prototype/gnome_desktop.py) with a private
Documents portal. Compare Overview file errors after restart with the saved
grant in worker activity. For the [Windows file error trial](tools/rust-qa/prototype/windows_file_error.py),
compare the active filename, the full NTFS path reported after a refused
upload and the saved log from that session.

## From brainstorming to implementation

- For new project work, the user discusses an idea. Codex owns
  filling and maintaining the project brief, status, and project README; never
  require the user to fill out the templates or supply formal acceptance criteria.
- During brainstorming, explore options and ask only questions that materially
  affect the plan. Derive draft requirements, milestones, acceptance checks, and
  applicable domain rules from the discussion and available evidence. Keep
  alternatives and assumptions distinct from the user's chosen direction.
- Persist meaningful planning results in the existing documents when the active
  mode permits edits. If Plan mode or read-only restrictions prohibit writing,
  retain a self-contained proposed plan in the chat and disclose that it is not
  saved to the repository. Once edits are allowed, persist it before implementation.
- A request to implement or work on a concrete, selected plan is sufficient
  direction to record that plan and begin; do not require a separate form-filling
  or approval round.
  Carry forward existing decisions, select the first actionable milestone, and
  initialize status yourself. Ask only about unresolved essentials for dependent
  work, and do not implement merely because an idea was mentioned.
- Fill only what is relevant now. Mark irrelevant fields as not applicable and
  keep nonblocking unknowns explicit. Inspect tools and commands as needed; do
  not fabricate values to make the documents look complete.
- When beginning implementation of a concrete project, automatically perform the
  [one-time template cleanup](docs/guidelines/documentation.md#one-time-template-cleanup)
  and record completion in the status document. Skip it during brainstorming,
  template maintenance, or when already completed; respect writing restrictions.

## Working agreements

- Automatically select and use suitable agents when their contribution improves
  the task under the [collaboration rules](docs/guidelines/collaboration.md#automatic-agent-selection).
  No special prompt or manual agent selection is required. Keep simple tasks
  local, retain the default model for uncertain assignments, and coordinate
  exclusive access to shared applications.
- Follow established conventions, keep changes focused, and preserve unrelated
  user changes. Do not manually edit generated, vendored, or lock files unless
  required by the task; prefer modifying their source or generating tool.
- Derive tools, structure, and commands from checked-in files and verified
  environment state. Do not invent a stack, installed application, or capability.
- Keep requirements in the project brief and progress in the status document.
  Link to authoritative detailed specifications rather than duplicating them.
- Keep AGENTS.md current automatically throughout the project, without a separate
  user prompt. When project context, structure, tooling, responsibilities, or
  referenced workflows change, update its concise description and relevant links
  in the same change. This ongoing maintenance continues after template cleanup.
  Preserve all general working rules and required reading obligations; do not
  remove or weaken them while adapting project-specific guidance. Keep detailed
  requirements in the project brief and progress in the status document, and
  verify updated descriptions and links against the actual project state.
- Distinguish assumptions, user reports, prepared work, executed changes, and
  verified results. Record unknowns and their impact; continue independent work
  when missing information does not prevent it.
- Existing authorization remains valid. A short prompt grants no additional
  permission for external publication, unrelated resources, or machine operation.
- Before adding or updating dependencies, verify their licenses from
  authoritative sources against the repository license and intended distribution.
  Do not add incompatible or unverifiable dependencies. If needed for the task,
  explain the dependency, license concern, and compatible alternatives first.
- Write repository documentation, comments, docstrings, API documentation, TODOs,
  explanatory example text, logs, changelogs, and commit messages in English.

## Short prompts and goals

- Interpret "work on the project", "continue the project", and equivalent
  requests in the user's language as continuing the active milestone in the
  project brief. Choose the next useful, authorized action from verified state.
- Resolve missing context under the onboarding workflow above. A saved brainstorm
  is not a selected implementation plan. If the selected plan is ready but no
  milestone is active, select its first ready milestone and record the selection.
  Ready means its outcome, acceptance evidence, boundaries, and prerequisites are
  clear enough for the next action; resolve only missing essentials first.
  A concrete scoped task, such as template maintenance, proceeds within its own
  scope without initializing an unrelated project.
- After a milestone is completed, end that assignment with evidence and a next
  step. On a subsequent user continuation request, select the next ready milestone
  within the selected plan and recorded implementation scope, using its order and
  dependencies. If no clear next milestone exists, help resolve that choice;
  if the plan is finished, report
  completion instead of inventing work. Never use this rule to retarget an
  unfinished goal or bypass a prerequisite.
- Start Goal mode only when the user explicitly requests a goal. For a new goal,
  resolve the active milestone to its stable ID, concrete outcome, acceptance
  criteria, evidence requirements, and boundaries. Record this run's reference
  in the status document. Do not silently follow a changed active-milestone
  pointer or weaken criteria to finish. Surface material scope changes.
- A project document does not activate a goal or transfer an active goal to a
  new chat. Follow the available goal controls and their lifecycle rules; verify
  the actual goal state before continuing an existing run. If those controls are
  unavailable, disclose that and do not claim Goal mode is active.
- At completion, report evidence against the selected milestone. Do not
  automatically expand the assignment to later milestones. If blocked, record
  the missing prerequisite and the concrete next action needed to resume;
  continue independent work within scope when possible.

## Validation and handoff

- Automatically save work in the applications being used and create local Git
  commits at meaningful checkpoints under the
  [saving and commit rules](docs/guidelines/collaboration.md#saving-and-commit-checkpoints).
  This is standing authorization within the task scope; do not ask again for
  routine saves or local commits. Respect active mode and permission restrictions.
- Run the smallest relevant validation first; broaden checks when justified.
  Review the final diff and artifact set for unintended changes.
- Update relevant checks and documentation with behavior, interface,
  configuration, dependency, command, or operational changes. Follow the shared
  [documentation and release rules](docs/guidelines/documentation.md).
- Update the status after meaningful progress and before handoff: evidence,
  revision, checks and their results, unresolved questions, and next action.
  The uninitialized reusable template keeps brief/status uninitialized and
  CHANGELOG.md as an empty project scaffold, recording template-only work in Git.
  This repository is already initialized: later template-workflow updates must
  preserve its populated records and product history, and update its actual status.
- Completion requires the requested deliverables, relevant passing checks, and
  updated documentation. Disclose checks that failed or could not run. Digital
  validation alone does not establish physical fit, strength, or safe operation.

## Project-specific engineering rules

- Rust work follows the selected [desktop standard](docs/rust-desktop-standard.md)
  and stage gates. Keep first-party runtime and GUI code in Rust, with domain,
  synchronization, storage and native adapters independent of egui. The C# oracle
  is development-only. Use synthetic isolated profiles; do not read personal
  configuration/media or connect to production Immich. Audit exact dependencies,
  features, native libraries and fonts before adoption; pin compiler and lockfile.
  A build cannot replace required native x64 runtime or GUI evidence.
  Independently review filesystem, migration and final integration.
  Use the [worker activity reference](docs/development.md#download-activity-backups-and-restart)
  and [native Rust backup trials](tools/rust-qa/storage/README.md#restore-after-a-synthetic-download)
  for synthetic downloads, uploads, deletions and interrupted timestamp repairs.
  Each restarted C# worker consumes the sealed backup from the
  [product backup example](rust/crates/ifw-persistence/examples/worker_snapshot.rs).
  Retain the two native executables and match the returned database to the worker's xUnit result.
  Before initializing an older SQLite layout, use the [pre-migration backup](docs/rust/acceptance.md#rw-03-backup-before-initializing-an-older-profile)
  on the admitted database and verify its original version and optional tables.
  For [initialization of existing databases](tools/rust-qa/storage/README.md#initialization-of-existing-databases),
  compare a [clean last WAL close](docs/rust/acceptance.md#opening-the-original-database-after-a-clean-wal-shutdown)
  with an account clock committed only in an existing WAL. For older schemas,
  compare both Rust starts and their backups with the shipping initializer, including the account clock after a metadata-only edit.
  For [replaced WAL files](docs/rust/local-f685f996.md#replacement-during-shutdown-or-settings-restart),
  test both names before close and both settings decisions on Linux.
  For [startup and download checks](docs/rust/local-089b679d.md#two-linux-data-consistency-failures)
  move the selected WAL and index before initialization and during backup.
  Check the restored clock and upload count. Repeat the four
  [download publication cases](tools/rust-qa/prototype/README.md#edits-during-download-publication)
  with the Linux x64 package. Check NTFS separately.
  For [interrupted download repairs](tools/rust-qa/prototype/README.md#interrupted-download-date-repair)
  compare immediate restart with a return to the original selection
  after four filter and album changes. Check the pending journal first.
  For [interrupted startup](docs/rust/local-9019aa6c.md#regression-tests)
  abandon the writer before starting its thread. Also combine a lost
  pair with a settings reservation during restart. Remove only the
  reservation before checking that the clock read still fails.
  Remove or copy the pair during the restart callback and check the last
  sealed generation before allowing another startup.
  Compare [ordinary shutdown and checkpoint](tools/rust-qa/prototype/README.md#sqlite-files-at-watcher-shutdown)
  after a committed upload. Confirm the original clock and a single upload
  on retry. On Linux x64 include `--separated-pair --busy-checkpoint`.
  Run [the export and error cases](tools/rust-qa/prototype/worker_wal_export.py)
  with the same worker. Restore both originals after the four refused
  attempts per profile. Check the empty WAL separately after HTTP 503.
  Check the worker's lock before and after moving both files with a
  live reader. Compare the intact pair under the same reader lock.
  Before returning both originals check repeated reads, Scan, Save,
  Watch and an independent restore copy. Keep the 12 earlier controls
  separate. Check the queued tray restart on GNOME and the published
  settings callback on both x64 platforms.
  For [paired recovery](tools/rust-qa/storage/README.md#restoring-the-configuration-and-database-together),
  pass the digest of the independently validated YAML bytes to the initializer.
  Verify a subsequent save is refused before SQLite or backup reservation, then reopen the restored profile with both shipping readers.
  Compare [local Save and Apply validation](docs/rust/acceptance.md#rw-03-local-save-and-apply-validation)
  on synthetic profiles against the shipping validator for the same host.
  Use the [signed apply observer](tools/rust-qa/config-validation/apply-sequence/check.py)
  to check cancellation, the on-disk configuration and callback order through restart.
  For the [API key fallback](docs/rust/acceptance.md#shipping-api-key-fallback),
  verify the empty multipart body and its per-request boundary on the original
  and relinked programs. Compare their requests, outcomes and redirect observations.
  Exercise the ten [Save and Apply permissions](docs/rust/acceptance.md#individual-immich-permissions)
  on the original draft and check the methods, routes and body bytes on the private TLS peer.
  Check [server reachability and the first API key request](docs/rust/acceptance.md#reachability-and-first-key-check-on-the-apply-draft)
  against the same normalized draft and observe the real requests on the private loopback peers.
  Run the [ordinary application TLS test](tools/rust-qa/config-validation/apply-connection/README.md)
  with the reviewed workspace sources and synthetic YAML on the native target.
  Verify the edited URL and key at the peer and when reopening the serialized draft.
  Pass the checked profile directory to the [desktop settings session](rust/apps/immich-folder-watch/src/settings_session.rs)
  and verify the original file again after the asynchronous check.
  On unattended Windows observe the TLS refusal with the default system trust.
  Use the disposable desktop for the successful test with its temporary public CA.
  Compare [watch and retry settings](tools/rust-qa/config-validation/README.md) after typed YAML loading when changing their validation.
  Check watch-source diagnostics on the [native paired recovery profiles](tools/rust-qa/storage/README.md#restoring-the-configuration-and-database-together),
  including the order of path and extension errors after normalization.
  Build the [product YAML reader](rust/crates/ifw-persistence/src/config_yaml.rs)
  with the reviewed Cargo directory source and its original notices.
  Exercise the read-only result of a lossy decode before permitting edits.
  Check [account transfer history](tools/rust-qa/storage/README.md#recording-successful-transfers) with
  both native stores writing the same profile and with simultaneous completions.
  Check [tombstone expiry](docs/rust/acceptance.md#rw-03-expiration-of-stored-tombstones)
  at the 100 ns boundary in both path modes against the host's shipping fixtures.
  For an [imported 120-second tombstone](tools/rust-qa/prototype/shipping-handover/imported_tombstone.md),
  save a language change before the first scan. Check the replacement upload
  and the refusal after replacing the staged database with an identical copy.
  Repeat [above the history limit](tools/rust-qa/prototype/shipping-handover/imported_tombstone.md#large-first-backup)
  with the original package and its successor. Check both scans and the seal.
  Compare the [populated large history](tools/rust-qa/prototype/shipping-handover/large-populated.md)
  with the freelist case. Check all 320,000 historical rows, their row IDs
  and account time, and the replacement on the active account after restart.
  [Reconstruct the retired account](tools/rust-qa/prototype/shipping-handover/large-populated.md#independent-history-check)
  independently of the SQL generator.
  Repeat with [all 320,000 mappings on the active source](tools/rust-qa/prototype/shipping-handover/large-populated.md#keep-the-entire-history-on-the-active-source).
  Check the excluded rows, expired mark in the first backup and exact
  account time after the replacement uploads.
  Repeat with the removal mark and account time committed only in the
  donor WAL. Compare the standalone imported database against the
  committed view and check that all original donor files survive.
  [Interrupt the first start](tools/rust-qa/prototype/shipping-handover/imported_interruption.md)
  after reservation, after publishing the snapshot and after sealing the
  first backup. Also stop while both hard links to the snapshot or manifest
  exist. Compare both file identities and bytes after two restarts with
  the controls and an identical database replacement. For a
  [large WAL import](tools/rust-qa/prototype/shipping-handover/imported_tombstone.md#interrupt-a-large-wal-import-before-the-first-seal)
  also check the original database after two refused starts with its
  replacement. Preserve both intervening backups and the complete
  replacement database family. After [a backward clock change](tools/rust-qa/prototype/shipping-handover/imported_clock.md)
  check four restarts and seven distinct sealed backups in each profile.
  For [ordinary mapping writes](tools/rust-qa/storage/README.md#exchanging-ordinary-mapped-entries),
  run both writer orders and verify row IDs, the pending repair and account history after reopen.
  For [source and individual file reads](docs/rust/acceptance.md#rw-03-source-and-file-mapping-reads),
  compare the original SQLite key order, all eleven shipping fields and complete
  failure of a source query with a malformed selected row.
  For [pending timestamp repairs](docs/rust/acceptance.md#rw-03-reading-pending-timestamp-repairs),
  check journals without mappings, the original key order and source identity
  under both the reading profile and a qualified historical writer.
  For [queued repair writes](docs/rust/acceptance.md#rw-03-queued-timestamp-repair-writes),
  compare receipts, the original mapping and adjacent journals after each
  commit or rejection with the shipping store.
  For [single-mapping deletion](docs/rust/acceptance.md#rw-03-removing-one-file-mapping),
  check repeat deletion, surviving pending repairs and the physical row IDs
  in other accounts and sources against the released store.
  Exercise a [checked editor preparation](docs/rust/acceptance.md#preparing-the-checked-editor-draft)
  with the complete access result for the same apply attempt. For a
  [drained worker backup](docs/rust/acceptance.md#recovery-after-draining-the-application-worker)
  retain the pre-start and post-activity generations and the C# readback of the latter.
  For [Linux launch exclusion](docs/rust/rw02-instance.md#linux-launch-endpoint-in-the-product),
  run both signed start orders and the same-profile comparison with a separate runtime directory.
  For [application storage startup](tools/rust-qa/storage/README.md#starting-and-restarting-application-storage),
  use the approved on-disk configuration and a private profile with legacy writers excluded.
  Check the first and second process, backup contents, status order and lock release.
  A pre-existing `settings-transactions` entry in that profile requires inspection
  before editor admission, storage startup or a drained worker backup.
  For a [checked proposal in private storage](docs/rust/acceptance.md#private-copy-of-a-checked-settings-change),
  reopen it in a new process with the independently selected backup root,
  profile ID and sequence. Observe the live SQLite files from another process.
  On Windows check that the second NTFS name identifies the held proposal
  and that an occupied witness name preserves its file.
  For [discarding a private proposal](docs/rust/acceptance.md#discarding-a-private-settings-proposal),
  check the original file through an already open reader. Exercise the drained writer
  and the newly opened editor with the existing profile lock.
  For [continuing the drained worker](docs/rust/acceptance.md#continuing-the-original-storage-session-after-discard),
  retain the original connection and album token and verify that the old queue stays closed.
  Exercise the [reservation in the original profile](docs/rust/acceptance.md#reserved-settings-entry-in-the-active-profile)
  with the original YAML still in place.
  The [RW-02 stack decision](docs/rust/rw02-stack-decision.md) records the
  qualified components, native resource limits and remaining desktop checks.
  Follow the [Windows import-library reconstruction](docs/rust/rw02-windows-imports.md)
  for the native x64 winit and ARM64 transport consumers.
  Native log adapters use the [isolated host tests](docs/rust/rw02-platform-logs.md);
  the [development guide](docs/development.md#rust-feasibility-workspace)
  lists the other native feasibility entry points.
  The [retained Windows window comparison](docs/rust/rw02-windows-window.md)
  reconstructs its eframe and winit sources and measures against the same
  host's WPF references. Preserve the native results, both library receipts,
  compiler stream and source archive together. For the [ordinary ARM64 editor](tools/rust-qa/gui/windows-arm64/README.md),
  retain its actual DX12 surface capabilities, presentation mode and HWND across healthy Close and Open.
  Exercise ordinary second-launch,
  the [foreground keyboard launch](docs/rust/rw02-instance.md#second-launch-from-a-foreground-test-window)
  and actual Shell activation for the same retained executable. Verify its
  [ordinary filename after reopening](docs/rust/rw02-windows-text.md#ordinary-filename-on-the-reopened-retained-hwnd)
  with the native glyph and editing observer. Exercise the [focused selection
  across an ordinary second launch](docs/rust/rw02-windows-text.md#backward-filename-selection-across-an-ordinary-x64-second-launch)
  with the original first keystroke on the reopened editor. Use the same retained executable for
  [mixed-DPI and RDP observations](docs/rust/rw02-windows-display.md#required-observations-on-a-disposable-native-desktop)
  on a disposable Windows test desktop.
  For the [mixed-direction assessment](docs/rust/rw02-font-coverage.md#candidate-inputs-and-integration),
  test HTTP 503 recovery and rejection of altered inputs separately
  from visual editing and font coverage.
  Select the [archived x64 CPU executable](docs/rust/rw02-windows-display.md#display-checks-with-the-measured-x64-cpu-executable)
  for display checks of the renderer that passed the WPF limits and device recovery.
  For the [ordinary retained x64 editor](tools/rust-qa/windows-local/cpu-painter.md#retained-ordinary-editor-at-4176ed7),
  use one compiler revision for the local WPF comparison, device-loss and RDP trials.
  Record visible and hidden loss separately with the [ordinary recovery observer](tools/rust-qa/windows-cpu-paint/recovery/README.md#ordinary-retained-editor-on-the-local-windows-x64-console).
- The [Rust feasibility workspace](rust/Cargo.toml) uses a checksum-pinned native
  toolchain. Assign every workspace member a role in the
  [Cargo dependency check](tools/rust-qa/workspace-boundaries/check.py).
  The [Rust CodeQL workflow](docs/development.md#rust-foundation-codeql)
  checks semantic coverage of the workspace under the Linux and Windows
  configurations on the rewrite draft PR.
  For a [target-specific module](docs/rust/local-04b07ae3.md#codeql-coverage)
  check active and skipped coverage on both targets. Run the
  [private portal test](docs/rust/codex-cloud.md#portable-regression-tests)
  separately from the ordinary desktop suite.
  Run the [product persistence comparison](tools/rust-qa/storage/README.md#rw-03-product-snapshot-reader)
  against the signed worker backups when changing the v1 reader. Check both the
  shipping store's readback and the Rust reader's returned rows when changing
  [album ownership operations](docs/rust/acceptance.md#rw-03-album-ownership-and-repair-records).
  Exercise the [application ownership session](docs/rust/acceptance.md#rw-03-album-ownership-on-the-active-storage-worker)
  on the configured source across startup revocation, an ID-checked move and restart.
  Compare timestamp and duplicate-field handling against the [shipping repair
  journal reader](tools/rust-qa/storage/repair-codec/README.md) when changing its Rust codec.
  Exercise [repair saves and completion](tools/rust-qa/storage/README.md#product-timestamp-repair-transactions)
  against the shipping store in both path case modes. Verify the mapping and
  pending journal after a failed SQLite commit.
  For [product WAL backups](tools/rust-qa/storage/README.md#product-wal-backups),
  check the original WAL generations and reopen private copies through the
  shipping store. Run Windows x64 readback in the local VM.
  Follow the [native test commands](docs/development.md#rust-feasibility-workspace)
  and retain source-bound observations for each target in the acceptance record.
  Preserve the [source-reviewed GUI notices and font pins](docs/rust/rw02-gui-dependencies.md)
  when changing the candidate desktop profile.
  Check the [Windows startup language](tools/rust-qa/gui/windows-language/README.md)
  against the shipping known-folder and UI-culture selection. Observe the
  first editor and the original Explorer menu on the disposable account.
  Build the ordinary Linux GUI with its [reviewed AccessKit directory source](tools/rust-qa/gui/flatpak-accessibility/README.md#cargo-directory-source-for-the-normal-compiler)
  and keep its Cargo target cache separate from the stock control.
  Run the [Windows x64 YAML exchange in the local guest](tools/rust-qa/windows-local/yaml.md).
  For [Save and Apply path comparisons](tools/rust-qa/storage/README.md#restoring-the-configuration-and-database-together),
  retain the editing spellings and reopen the runtime YAML from a second private directory.
  Keep [YAML source filtering and byte-level C# readback](docs/rust/rw02-yaml.md),
  the [100- and 300-folder profiles](docs/rust/rw02-yaml.md#ordinary-profiles-with-100-and-300-folders),
  [physical Unicode separators saved by .NET](docs/rust/rw02-yaml.md#physical-unicode-breaks-in-shipping-saves),
  [type conversion of repeated configuration properties](docs/rust/rw02-yaml.md#repeated-properties-in-the-shipping-configuration),
  [alias scope across skipped configuration properties](docs/rust/rw02-yaml.md#anchors-on-recognized-and-skipped-properties) and the
  [private portal comparison](docs/rust/rw02-portal-upstream.md) reproducible.
  Compare [Linux file modification ticks](docs/rust/rw02-legacy.md#linux-file-modification-times)
  using metadata from the held file. Verify [legacy upload identities](docs/rust/rw02-legacy.md#legacy-upload-identities-from-the-held-file)
  and the rewound retry body against the C# multipart cases. For realtime changes, verify the
  [disconnect packets observed by the peer](docs/rust/rw02-realtime-transport.md#stopping-an-established-session).
  Compare a rejected first join and a rejected reconnect with the
  [shipping client on the stock Socket.IO server](tools/rust-qa/realtime/stock-socketio/README.md).
  Use the [transport workflow](.github/workflows/rust-realtime.yaml) on
  Windows ARM64 and both Linux targets. For comparison with the x64 shipping
  MSI, use the [compiler archive on the local VM](tools/rust-qa/windows-local/README.md#workspace-and-network).
  Use the [private bundle and directory](docs/rust/rw02-realtime-transport.md#linux-platform-trust-with-private-certificates)
  for the Linux platform-verifier trials. For [Linux HTTPS proxy routing](docs/rust/rw02-realtime-transport.md#linux-proxy-selection-for-rest-and-realtime),
  verify the CONNECT authority, the route taken by authenticated origin
  requests, and the direct connection when the endpoint is in `NO_PROXY`.
  For [authenticated plaintext proxy routes](docs/rust/rw02-linux-basic-proxy.md),
  compare both ends of the CONNECT with the signed Linux client.
  Include the [UTF-8 realm](docs/rust/rw02-linux-basic-proxy.md#localized-digest-realm)
  when changing challenge parsing or the Digest response bytes.
  For a detached FUSE name, check the current grant and follow the
  [reader's original directory handle to the album](docs/rust/rw02-portal-noble.md#walking-the-album-through-the-readers-original-grant).
  Use the [offline Noble guest](tools/rust-qa/portal-noble/installed/README.md)
  for host-package installation and rollback feasibility. Archive the stock,
  patched and restored service observations from the same guest.
  Preserve the [combined source and offline relink evidence](docs/rust/rw02-combined-profile.md),
  its [target-specific SPDX inventories](docs/rust/rw02-combined-sbom.md), the
  [original native notices](docs/rust/rw02-combined-notices.md) and the
  original backups in the [two-language storage fault fixture](docs/rust/rw02-storage-faults.md).
  Use the [native Ubuntu comparison](.github/workflows/rust-linux-ordinary-combined.yaml)
  to exercise the ordinary editor on X11 and Wayland and the storage and
  transport executable built from the same frozen dependency graph.
  For Windows x64, preserve [both native compiler outputs](tools/rust-qa/combined-profile/ordinary/windows/README.md)
  and exercise the programs on the [local Windows guest](tools/rust-qa/windows-local/README.md#ordinary-editor-and-transportstorage-from-one-windows-x64-build).
  After a first-party change included in the combined programs, reproduce the
  [ordinary source selection](tools/rust-qa/combined-profile/ordinary/windows/README.md#reproduce-or-update-the-source-index)
  and regenerate both Windows indexes from its verified receipt.
  The [native Windows ARM64 comparison](.github/workflows/rust-windows-arm64-ordinary-combined.yaml)
  builds both ARM64 programs together and observes the editor on its original desktop.
  For a [schema version committed only in the WAL](docs/rust/rw02-storage-inputs.md#schema-version-in-a-quiescent-wal),
  keep the fixture writer stopped and verify the original database and sidecars after refusal.
  On Windows x64 run the [original storage binaries in the local VM](tools/rust-qa/windows-local/storage.md).
  For the [fresh storage guest](tools/rust-qa/windows-local/storage.md#fresh-windows-installation-at-659dcc94),
  compare the two DVD assemblies and check the returned files against
  the serial report after normal shutdown.
  Bind hosted notices to the Actions digest of the native compiler receipt.
  For a [standard-user writer trial](docs/rust/rw02-cross-session.md),
  use the tested native writer and its identity oracle in two sessions of
  the same account. Verify the Actions digest before reusing a hosted build.
  Read back the [hosted ARM64 writer events and profile cleanup](tools/rust-qa/instance/cross-session/hosted-arm64/README.md)
  separately for the interactive and batch logon trial.
  For a private Linux Save and Apply, retain the [original and published YAML
  identities](docs/rust/acceptance.md#applying-checked-settings-on-a-private-linux-profile)
  with the sealed SQLite generation. Recover only the independently selected transaction.
  For a [private Windows original reservation](docs/rust/acceptance.md#reserving-the-original-configuration-on-a-private-ntfs-profile),
  verify the original file ID, receipt and single-link readback after withdrawal.
  For [Windows settings publication](docs/rust/acceptance.md#applying-checked-settings-on-a-private-windows-profile),
  verify both native file identities, the private receipt and the same-lock worker restart.
  When a private host already holds the writer, transfer its lease through
  `StorageSession::start_with_writer` and check the competing processes at
  acquisition, after drain, after publication and during worker restart.
  For an [abrupt Linux guest restart](tools/rust-qa/storage/publication-powercut/README.md),
  use the signed disposable guest and the original Ubuntu compiler archive.
  Compare the acknowledged snapshot with generation 402 after the next boot.
  For the [Windows x64 abrupt-restart trial](tools/rust-qa/windows-local/publication-powercut/README.md),
  check both NTFS file identities and both sealed generations after reboot
  on separate disposable WAL and DELETE overlays.
  Compare a retained NTFS settings reader with the [extended rename trial](tools/rust-qa/instance/cross-session/retained-rename/README.md)
  on the local x64 VM. For a running Linux deployment, use the [signed apphost
  launch comparison](tools/rust-qa/instance/flatpak-apphost/README.md) on private storage.
  Use the [installed WPF handover trial](tools/rust-qa/instance/cross-session/wpf-handover.md)
  to follow a normal tray Quit on the original RDP desktop before Rust acquires the writer.
  Use the [read-only MSI preflight](tools/rust-qa/instance/cross-session/installed-writer.md)
  to identify the shipping installation with its editor closed or open.
  Run every feasible Windows x64 rewrite test on the [local disposable
  VM](tools/rust-qa/windows-local/README.md). Use the shared
  [QEMU launch helper](tools/rust-qa/windows-local/guest_slot.py) for one
  guest at a time. Use 2048 MiB by default and stay within 3072 MiB
  unless the trial needs the [December 6 exception](docs/project.md#m-rust-implementation-20261114)
  allowing up to 4096 MiB. Keep the host reserve and record the actual
  allocation. The x64 Actions jobs compile inputs.
  For [offline desktop tests with identical provisioning](tools/rust-qa/windows-local/desktop-connection/README.md#offline-desktop-tests-from-one-cold-snapshot),
  reuse a verified cold snapshot before the first standard login. Check
  the isolated copy and its disposal for each test.
  For a [local portable pair](tools/rust-qa/windows-local/desktop-connection/candidate_pair.py),
  verify the ZIP, editor and worker against the repeated package. Keep
  the separate MSI, Job Notebook and recovery fixture checks.
  For [089b679d](docs/rust/local-089b679d.md#windows-desktop-inputs),
  [04b07ae3](docs/rust/local-04b07ae3.md#windows-desktop-inputs)
  and [45924d7e](docs/rust/local-45924d7e.md#windows-desktop-inputs)
  match the separate diagnostic compiler before the 22 desktop cases.
  Require the current sign-out scripts and the complete NTFS edit set.
  For a [console sign-out during upload](tools/rust-qa/windows-local/desktop-connection/session_end.md),
  check the pending request before sign-out and both mappings after the
  second login. Verify the standard account on the guest display before
  allowing the supervisor to enter its temporary password.
  For [installed WPF handovers](tools/rust-qa/windows-local/desktop-connection/guided-snapshot.md),
  group only trials with identical pre-login installation steps.
  The [mixed batch](tools/rust-qa/windows-local/desktop-connection/README.md#additional-offline-and-immich-tests-from-a-cold-snapshot)
  checks the separate local graphics diagnostic against its original
  compiler and editor before device recovery at `44fb4fa4` or the
  historical controls `98cc6afe`, `0e273981`, `38ed921d`, `107e3955` and
  `20c5c34d`. For
  [busy mapping reads](tools/rust-qa/prototype/upload_new_mapping_edits.py),
  check both lock release times, the overlapping album and a live
  retry after the last refusal on Linux and NTFS. With an
  [incomplete recursive inventory](tools/rust-qa/prototype/upload_new_incomplete_owner.py),
  check both source orders. Verify the independent photo, unchanged
  original mapping and edited asset after recovery. At `44fb4fa4`,
  [replay all 22 selected cases](tools/rust-qa/windows-local/desktop-connection/README.md#additional-offline-and-immich-tests-from-a-cold-snapshot).
  Check one report for each full two-file batch and verify the row
  IDs, timestamps and assignment counts across restart. The batch
  also supports [editor pipe loss](tools/rust-qa/windows-local/desktop-connection/README.md#loss-of-the-editor-during-upload-on-windows),
  an unchanged NTFS download and startup without a tray. Compare the
  [four exit cases](tools/rust-qa/prototype/editor-disconnect.md) on both
  packaged x64 workers. Check the first upload and the late arrival
  through two restarts. On Linux x64 also [block the final report](tools/rust-qa/prototype/editor-disconnect.md#linux-x64-stop-after-a-committed-upload)
  and check the queue after the first mapping commits and the worker exits.
  On GNOME verify the [project link](tools/rust-qa/prototype/gnome-release-link.md)
  with the offline receiver.
  For the [local SMB trial](docs/development.md#encrypted-smb-without-an-external-network),
  match the guest's encrypted connection to its server-side open file.
  On the [fresh x64 guest](tools/rust-qa/windows-local/desktop-connection/README.md#exercise-a-private-unc-share-on-the-fresh-windows-guest)
  use the package's own workspace archive and check that the remote
  filesystem refuses to certify a final unlink.
  Compare the [NTFS transfer checks](tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#transfer-checks-in-the-same-standard-account)
  with the Linux x64 package built at the same revision.
  For the [initial WAL index on NTFS](tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#check-the-initial-wal-index),
  verify the two integration programs against their own compiler records.
  Check all six additional tests separately from the SMB observations.
  For a [large import on NTFS](tools/rust-qa/windows-local/desktop-connection/ntfs-unlink.md#restart-after-importing-a-large-database),
  check the sealed first backup, unchanged donor and single upload across
  both starts alongside the ordinary hard-link and reservation trial.
  Run the [combined Windows x64 profile](tools/rust-qa/windows-local/README.md#combined-native-profile)
  from its original compiler archive in that guest.
  Use the [GUI compiler and guest harnesses](tools/rust-qa/windows-local/README.md#ordinary-gui-and-native-gui-test-executables)
  for the ordinary x64 GUI.
  The [native feasibility workflow](.github/workflows/rust-feasibility.yaml) owns
  Windows ARM64 VHD recovery. The desktop assessment owns Linux tmpfs recovery.
  The [system appearance](docs/rust/rw02-appearance.md) and
  [Plasma tray](docs/rust/rw02-plasma.md) observers run on disposable desktops.
  Check the [older GTK contrast setting](docs/rust/rw02-appearance.md#high-contrast-on-older-ubuntu-settings-portals)
  through the private Settings portal when changing Linux appearance.
  The Windows contrast supervisor owns the temporary setting and verifies its
  restoration even if the bounded native capture worker exits. Verify the
  [original GUI window on its held private desktop](docs/rust/rw02-appearance.md#contrast-publisher-on-the-private-desktop-at-4e3dbc4)
  before changing the palette. With an unnamed original scheme, retain the
  read-only [Windows contrast baseline](docs/rust/rw02-appearance.md#windows-contrast-baseline-and-restoration-at-f155b65).
  The Plasma fixture uses separate audited Ubuntu package sets for x64 and
  ARM64. The [native Plasma jobs](.github/workflows/rust-linux-plasma.yaml)
  run the matching GUI, worker and panel on both architectures.
  For a [watcher that exports its interface late](tools/rust-qa/gui/delayed-watcher/README.md),
  keep the same D-Bus owner through rejection, registration and reopening the original window.
  For [Linux tray menu changes](docs/rust/rw02-plasma.md#open-restart-and-quit-from-the-plasma-menu),
  follow the original GUI and both inventory workers through the three
  Plasma menu selections after the private KDED watcher reloads.
  Use the dedicated native service fixtures with disposable profiles.
  Compare [Linux background arguments](docs/rust/rw02-instance.md#linux-background-arguments-on-the-primary-and-secondary)
  on a fresh desktop with and without a watcher and on the existing hidden primary.
  For [installed Windows activation](tools/rust-qa/windows-msi-interop/reverse/README.md)
  and [live worker backup](docs/development.md#installed-windows-worker-backup),
  use the pinned 3.0.4 menu helper and verify the worker's own shutdown log.
  The [Windows tray check](docs/rust/rw02-windows-services.md) requires an
  owned desktop, a visible synthetic icon and a matching native Shell callback.
  Use the [tray rectangle and HICON measurements](docs/rust/rw02-windows-services.md#sampling-the-explorer-tray-rectangle-at-989bb33)
  to compare the supplied icon with the pixels on the original Explorer surface.
  For a registered x64 icon with no visible marker at the returned rectangle,
  use the [taskbar color comparison](docs/rust/rw02-windows-services.md#comparing-marker-colors-across-the-original-x64-taskbar).
  The [Windows Server 2022 check](https://github.com/VoltKraft/immich-folder-watch/blob/a051d46abf139c33bcd4e7c1f74f229b7fe5d6fe/.github/workflows/rust-windows-shell-2022.yaml)
  previously ran the same retained tray and canonical contrast subjects on its original desktop.
  For [Quit after tray loss](tools/rust-qa/gui/tray-loss-quit.md), follow the
  original worker through window close, ordinary reopen and keyboard Quit.
  On Windows exercise the [visible fallback button](docs/rust/rw02-windows-services.md#partial-windows-tray-registration)
  on a private input desktop after a genuine Shell refusal.
  Verify the primary GUI's [Shell callback and worker lifetime](docs/rust/rw02-windows-services.md#primary-gui-and-shell-callback)
  when changing the shared receiver or launcher. On the [classic x64 toolbar](docs/rust/rw02-windows-services.md#identifying-a-classic-notification-toolbar-button),
  match the accessible button and physical marker before its default action.
  Exercise [Open, Restart and Quit](tools/rust-qa/windows-launcher/tray-menu.md)
  through the real Explorer menu with the primary's input pipe held open.
  Compare the provider and receiver performance counters when ordering a fast callback.
  For a registered icon without a rectangle, follow the [ordinary second launch](docs/rust/rw02-windows-services.md#ordinary-launch-when-the-registered-icon-has-no-rectangle)
  on the same hidden primary.
  Verify visible Windows
  notifications on the [original disposable desktop](docs/rust/rw02-windows-services.md#late-notification-on-the-original-desktop).
  The separate [WinRT history trial](tools/rust-qa/windows-services/toast-history.md)
  scopes posting, readback and removal to the test shortcut's app identity.
  Match a [visible WinRT popup](tools/rust-qa/windows-services/toast-history.md#visible-normal-winrt-popup)
  to the ordinary sender's timed call and the exact title and body shown by the Shell.
  Use the [fresh ARM64 console](tools/rust-qa/windows-services/toast-history.md#first-notification-on-a-fresh-windows-arm64-console)
  to compare early notification history, physical labels and the post-test Settings readback.
  Use the [archived native sender](tools/rust-qa/windows-services/toast-history.md#original-sender-on-a-disposable-windows-x64-vm)
  for the isolated x64 console. For the [ARM64 banner](tools/rust-qa/windows-services/toast-history.md#visible-normal-winrt-popup),
  replay the separate screen capture against the notification history from the same job.
  Preserve the [original job CPU and member working sets](docs/rust/rw02-windows-window.md#process-accounting-for-the-same-host-wpf-budget)
  in the three-trial WPF budget. On the local Windows x64 VM use the [installed WPF and ordinary GUI comparison](tools/rust-qa/windows-local/performance.md) with the original ETW observers. Compare Windows renderer timings with the same host's WPF reference and
  run the [packaged Windows comparison](tools/rust-qa/windows-local/desktop-connection/product_budget/README.md)
  and the [installed GNOME comparison](tools/rust-qa/performance/product/README.md)
  without a concurrent build. Preserve missing scan and presentation results.
  Qualify the [GDI control](tools/rust-qa/windows-gdi-control/README.md)
  with observed screen pixels and independent file activity.
  Use the [Windows x64 frame observer](tools/rust-qa/windows-frame-cost/README.md)
  to diagnose scan response delays. Compare the ordinary GUI with the same-host WPF limits.
  Replay the [frame-ready message wait](tools/rust-qa/windows-frame-cost/README.md#one-shot-frame-readiness-in-the-windows-message-loop)
  against the original close, file reads, DXGI presents and reopened editor on that host.
  For the [Windows x64 transition comparison](tools/rust-qa/windows-warm-window/dwm-transitions.md),
  retain the per-window API outcome, file and frame timings, and editor pixels
  alongside the three WPF and ordinary retained trials on the same host.
  Run the [full-view GDI comparison](tools/rust-qa/windows-gdi-present/README.md)
  on the same x64 desktop and retain its real editor pixels, GDI transfers,
  [buffer reuse and map timings](tools/rust-qa/windows-gdi-present/README.md#reusing-the-mapped-readback-buffer)
  and file observations.
  The separate [CPU paint comparison](tools/rust-qa/windows-cpu-paint/README.md)
  uses the retained meshes and atlas. Preserve its original crate notices,
  native adapter decision, compiler outputs, real editor pixels and same-host WPF limits.
  For the ordinary x64 GUI, use the [desktop compiler and local VM](tools/rust-qa/windows-local/README.md).
  Bind the actual painter graph and source archive to the executable.
  The paired Explorer builds use the stock wgpu renderer to compare window lifetimes.
  Verify a partial texture update remains visible in the [native wgpu handoff](tools/rust-qa/windows-cpu-paint/handoff/README.md).
  Exercise [device recovery](tools/rust-qa/windows-cpu-paint/recovery/README.md)
  with the measured CPU executable and its original inventory worker.
  For the ordinary x64 editor, use the window lifetime in the verified
  compiler receipt when measuring [local WPF limits](tools/rust-qa/windows-local/performance.md)
  and [display changes](docs/rust/rw02-windows-display.md#retained-build-observations).
  For the separate [deferred-frame trial](tools/rust-qa/windows-frame-cost/README.md#deferred-readiness-on-the-windows-x64-cpu-adapter),
  retain the native renderer trace and the changed pixels on the reopened window.
  Keep the integrated Linux and Windows inventory subjects bound to the
  [reviewed worker sources](tools/rust-qa/performance/worker-inputs.json).
  Check the [installed worker measurements](docs/rust/local-45924d7e.md#installed-linux-worker-measurements)
  separately on both Ubuntu architectures and Fedora 45 x64. Keep the
  original digests for earlier source manifests. The
  [portal dialog and Flatpak fixture](docs/rust/rw02-portal-dialog.md) controls
  a private desktop and installs only into its disposable test repository.
  Verify [installed editor speech and focus](tools/rust-qa/gui/flatpak/README.md#screen-reader-comparison-on-installed-refs)
  through the test Flatpak's own accessibility proxy with the original package permissions.
  For [escaped directory names](docs/rust/rw02-portal-dialog.md#opening-and-revoking-a-directory-with-an-escaped-name),
  verify the returned grant and a surviving control grant in the same fresh process after revocation.
  For [saved watch subfolders](docs/rust/rw02-portal-dialog.md#reopening-a-subfolder-of-an-existing-grant),
  verify the held directory's label with and without a session bus, then revoke its parent grant.
  Verify [visible GNOME notifications on ARM64](docs/rust/rw02-portal-dialog.md#visible-gnome-notifications-on-linux-arm64)
  against the installed sender, Shell owner and original screen captures.
  Verify [ordinary Linux second launches](docs/rust/rw02-instance.md#ordinary-second-launch-of-the-linux-gui)
  with the real executable and the original window, bus owner and inventory worker.
  For the [installed test Flatpak](docs/rust/rw02-instance.md#second-launch-through-the-installed-flatpak),
  distinguish the D-Bus proxy PID from the GUI's outer and sandbox PIDs.
  Verify [tray delivery across watcher replacement](docs/rust/rw02-instance.md#tray-watcher-replacement-and-menu-delivery-through-the-installed-flatpak)
  against the original proxy and reopened window. The [native Plasma menu](docs/rust/rw02-plasma.md#native-ubuntu-tray-menu-and-worker-restart-at-9487dbe)
  also exercises worker restart on Ubuntu x64 and ARM64.
  For an [installed tray restart with live inventory](docs/rust/rw02-instance.md#restart-and-quit-from-the-installed-rust-tray-with-live-inventory),
  verify both worker identities, the replacement scans and the return to the signed GUI.
  Run [old/new activation checks](docs/rust/rw02-instance.md) against the pinned
  shipping sources. The actual Windows IPC names require a disposable runner.
  For [Windows WPF-primary activation](tools/rust-qa/windows-msi-interop/reverse/README.md),
  keep the two ordinary console results and the private ARM64 result identifiable.
  Follow the original WPF window and verify restoration of the input desktop.
  For Linux installed worker continuity, run the [signed second launch while
  the Rust GUI inventories synthetic files](docs/rust/rw02-instance.md#installed-shipping-launch-during-a-rust-inventory).
  Exercise the opposite launch order during a [configured shipping upload](docs/rust/rw02-instance.md#rust-startup-during-a-signed-worker-upload)
  with the isolated loopback peer and retain the final SQLite row.
  For the [signed worker's restart from Rust's live backup](docs/development.md#installed-flatpak-worker-backup-on-fedora-x64),
  retain the original main/WAL pair and both installed processes' asset requests.
  Bind each [signed Flatpak Quit](docs/rust/rw01-storage-contract.md#menu-shutdown-after-an-installed-linux-restore)
  to its menu owner, sandbox proxy and original process exit.
  The [Ubuntu installed handover](docs/development.md#installed-worker-handover-on-native-ubuntu-runners)
  uses the signed native Platform and GL extension with source-bound GUI,
  worker and backup executables on the matching runner.
  For the [installed Linux pairing](docs/rust/rw02-instance.md#shipping-launch-while-the-rust-flatpak-owns-the-endpoint),
  exercise both start orders and the return to the signed shipping GUI
  after the Rust primary has drained and released its endpoint.
  The [installed 3.0.4 reference](docs/rust/rw01-installed-packages.md) uses
  original release packages, disposable installs and the synthetic legacy corpus.
  For an [equal-size edit between worker runs](docs/rust/rw01-behavior-contract.md#equal-size-edit-between-two-installed-worker-runs),
  retain both post-Quit databases and the original multipart attempts for each file.
  For the [installed Windows second launch](docs/rust/rw02-instance.md#ordinary-launch-of-the-installed-windows-application-with-rust-running),
  follow the installed executable, original Rust HWND and inventory worker
  through the close and reopen on the same disposable desktop.
  For the [x64 single-file trace](tools/rust-qa/windows-msi-interop/file-trace.md),
  retain the four session counter samples and both completed worker queries.
  Run the [opposite start order](tools/rust-qa/windows-msi-interop/reverse/README.md)
  on its own runner and retain the original WPF activation evidence before Quit.
  For the [installed Windows worker backup](docs/development.md#installed-windows-worker-backup),
  preserve the original main/WAL pair and both WPF processes' PNG requests.
  The additional ARM64 private-desktop trial must bind both installed
  processes and Quit helpers to its desktop and verify return to the
  original unlocked console.
  The [two normal Flatpak starts](docs/rust/rw01-installed-packages.md#two-ordinary-launches-of-the-installed-linux-x64-reference) use the separately signed original commit.
  For [native Ubuntu launch trials](docs/rust/rw01-installed-packages.md#signed-native-launch-inputs-on-ubuntu-x64-and-arm64),
  retain the signed application and both runtime receipts with the original
  sandbox, apphost and X11 observations.
  The [two installed refs](docs/rust/rw02-instance.md#shipping-flatpak-and-rust-probe-in-two-installed-refs)
  distinguish a shared socket name from verified activation across Flatpak PID namespaces.
  Exercise [Rust startup with the signed legacy Flatpak running](docs/rust/rw02-instance.md#rust-startup-while-the-shipping-flatpak-is-running) before changing Linux instance admission.
  Preserve the [worker rollback fixtures](docs/development.md#repair-and-deletion-after-restoring-the-worker-database)
  and their external media, journal, peer request and assembly evidence.
  The [native FAT adapter check](docs/rust/rw02-storage-faults.md) runs only
  after the eight recovery cases on the owned Windows test volume. Preserve
  the separate provider outcome, volume readback and cleanup evidence.
  The [stored-key assessment](docs/rust/rw02-legacy.md#stored-sqlite-identities-across-two-casing-profiles)
  uses the complete casing table emitted by each C# writer and preserves
  original SQLite keys across both qualified profiles. The [shipping C# upsert after rollback](docs/rust/rw02-legacy.md#first-c-upsert-after-rollback)
  checks for duplicate entries when the rollback runtime uses a different table.
  The [native insert trial](docs/rust/rw02-legacy.md#native-shipping-upserts-after-a-concordant-rust-insert)
  follows the new row through both shipping upserts and compares all stored ROWIDs.
- Preserve the per-user security model, portal-based Linux folder access, .NET 10,
  and Windows/Linux compatibility unless the selected task explicitly changes it.
  Keep Core independent of UI/runtime hosts; keep HTTP and realtime API-version
  changes in `ImmichFolderWatch.Immich`, separate from watcher orchestration.
- Follow [development commands and test prerequisites](docs/development.md).
  Use the SDK selected by [global.json](global.json). The full solution/test
  workflow requires Windows; Linux uses the Avalonia host, portable Core tests,
  and Linux GUI/protocol tests. A documented command is not evidence of execution.
  Builds generate branding from `assets/branding/logo.svg`; .NET analyzers run
  during builds. No separate repository formatter or lint command is established.
- The Linux UI uses a source-built reduced Avalonia variant; follow the
  [framework build and audit contract](docs/reduced-avalonia.md). Preserve immutable
  source pins, exclusive private package mapping, exact compiler/provenance checks
  and offline reconstruction. Framework updates require source-level license review.
- Dependabot configuration in [`.github/dependabot.yml`](.github/dependabot.yml)
  covers NuGet and GitHub Actions. The rewrite also defines weekly Cargo
  version checks for its [product workspace](rust/Cargo.toml), targeting
  `rewrite/rust`. Follow the [dependency-update workflow](docs/development.md#dependency-updates)
  for license review, coordinated packaging pins and validation before merging updates.
- Use four-space C# indentation, file-scoped namespaces, PascalCase types/public
  members, camelCase locals/parameters, and `Async` suffixes. Preserve enabled
  nullable reference types, implicit usings, and analyzers in Directory.Build.props.
- Security regression coverage and known residual risks are tracked in
  [the security remediation record](docs/security-remediation-20261109.md). Preserve
  HTTPS-by-default policy, bounded transfers, exact-ID album authorization, and the
  [handle-bound watch-root contract](docs/watch-root-security.md) when changing sync behavior.
- Windows MSI upgrades must close the app or abort before old-product removal,
  and keep removal inside the rollback transaction. Preserve the compiled-MSI
  gate in `packaging/windows/Test-InstallerUpgradeContract.ps1`; follow the
  [upgrade validation contract](packaging/windows/README.md#upgrade-process-safety).
  Static/package checks do not establish a successful installed Windows upgrade.
- Tests use xUnit and Coverlet. Match platform scope, mirror production namespaces,
  name classes `*Tests`, and use descriptive case names. Add regression coverage
  for behavior changes. Await durable worker persistence before stopping workers
  or removing test databases, as described in the development guide. Avoid live
  Immich dependencies unless an integration check is explicitly scoped and authorized.
- Do not commit or manually edit generated `artifacts/`, `bin/`, or `obj/` output.
  Never commit API keys, private URLs, credentials, or sanitized-looking real secrets.
  Follow [SECURITY.md](SECURITY.md) for private vulnerability reporting. Verify
  dependencies against the repository's **AGPL-3.0-only** license and intended
  distribution; retain the existing attribution and license evidence.
- Prefer focused Conventional Commit subjects. PRs explain intent/user impact,
  linked issues, validation, and documentation/migration effects. Include screenshots
  for visible WPF/Avalonia changes. Keep independent changes separately reviewable.

## Project release procedure

[Directory.Build.props](Directory.Build.props) owns `<Version>` and corresponding
`MAJOR.MINOR.PATCH.0` assembly/file versions. Releases use stable
`MAJOR.MINOR.PATCH` and `vMAJOR.MINOR.PATCH` tags. Never reuse or alter a released
version. The compatibility contract covers user-visible behavior, configuration,
CLI options, persistent formats, and supported integrations. Increment MAJOR for
incompatible changes, MINOR for compatible features/capabilities, and PATCH for
compatible bug, security, documentation, packaging, or maintenance fixes.

Routine local checkpoints stay under `Unreleased` and do not bump product versions.
For an explicitly selected release, follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
and the platform-specific [Windows](packaging/windows/README.md) and
[Flatpak](packaging/flatpak/README.md) instructions. From the repository root, run
`tools/release/bump-version.sh MAJOR.MINOR.PATCH`, complete its generated changelog
section, then run
`python3 tools/update-appstream.py MAJOR.MINOR.PATCH --metainfo packaging/flatpak/io.github.voltkraft.immich-folder-watch.metainfo.xml`.
Review all version references before a release commit with subject
`release: vMAJOR.MINOR.PATCH`. Reserve this subject for actual release preparation.
Prerelease identifiers or build metadata require adapting and validating all
release/packaging automation first. Local commits do not authorize publication.

GitHub Pages Flatpak distribution uses the existing published bundles; see the
[repository deployment guide](packaging/flatpak/pages.md). Keep its persistent
GPG identity, both architectures, signature verification and existing release
assets intact. Candidate builds must not be published to the stable repository.
