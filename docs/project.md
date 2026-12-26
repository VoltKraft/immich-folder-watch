# Project Brief

## Identity and outcome

- Project: **Immich Folder Watch** (`immich-folder-watch`), an existing desktop
  application for people uploading or synchronizing local media with Immich.
- Applicable domain: Software. CAD and 3D printing are not part of the current
  product; their retained guides apply only if future work introduces those domains.
- Product baseline: published `3.0.4` at `4149763`, matching
  [Directory.Build.props](../Directory.Build.props), delivers the verified MSI
  protection and WinGet metadata correction. Deployed installations remain
  separate evidence.
- Brief revision: `IFW-BRIEF-20261225-02`.
- Rust rewrite branch: `rewrite/rust`, selected by the user on 2026-11-14 for
  all subsequent rewrite work. Planning commit `c123ce9` is preserved there;
  local `main` retains the preceding shipping baseline `19dcbaf`.
- Plan maturity: Rust analysis completed; the user's explicit 2026-11-14 follow-up
  selects the complete RW-01 through RW-07 implementation and reusable foundation.
  Release 3.0.4 remains the shipping reference. Native acceptance is outstanding.
- Active milestone: `M-RUST-IMPLEMENTATION-20261114`. RW-01 met its reference
  gate on 2026-11-20. RW-02 platform qualification and independent RW-03
  foundation work are in progress under the same milestone.
- Development environment: prepare [Codex Cloud](rust/codex-cloud.md) for
  source work and automated Linux checks on `rewrite/rust`. The user selected
  this move on December 12. Keep native desktop checks on the designated
  test systems and record the exact revision for each handoff.
- Implementation request / scope: The attached 2026-11-14 implementation request
  supersedes the earlier analysis-only boundary for RW-01 through RW-07. The
  [Rust release targets](#rust-release-targets) reflect the user's subsequent
  decision on ARM64. Historical scope: On 2026-11-14 the user requested repository
  analysis, GUI evaluation, architecture, a reusable technical standard and a
  stepwise full Rust migration plan, explicitly without implementation. See the
  selected analysis contract below. The follow-up selects moving these changes
  to `rewrite/rust` and using that branch for further work. Earlier scope: the Windows MSI correction,
  push and installed-upgrade checks below. The prior WinGet icon correction
  and submission scope is retained as history. The 2026-11-10 request to implement
  Dependabot selects the repository configuration and maintenance documentation
  described below. Earlier security scope is retained as history: the user's
  2026-11-09 request to
  investigate every open Codex Security Cloud finding, consolidate verified fixes
  and documented unresolved items into one PR, and validate the result; the
  2026-11-10 follow-up explicitly requires complete directory-race remediation
  with subagents and regression tests in that same PR, without merging. The earlier
  distribution assignment remains preserved in its milestone and status history.
- Requirement source: The explicit 2026-11-14 full implementation Goal request,
  the 2026-11-14 Rust analysis request, its clarification of
  Rust-only application code, and existing product/security/packaging contracts.
  The completed contributor-workflow migration remains recorded below.

## First functional Rust prototype

On November 30 the user prioritized a feature-complete prototype on Windows
x64 and Linux x64 with GNOME. ARM builds, other Linux desktops and polish
can follow. The first deliverable should be a runnable application on each
of these two desktops, with known issues listed alongside the builds.

The first proposed demonstration starts at the normal product entry point.
Connect to an isolated Immich test server, select and save a watched folder,
add a synthetic photo, observe its upload and restart the app. The saved
folder and upload status must survive, and the photo must appear only once
on the server. Then exercise `uploadNew`, `uploadAll` and bidirectional
sync through that same application, including album changes, downloads,
retries and authorized deletions. The overview, folder editor, connection,
settings, logs and background controls must operate the actual worker.
The [product parity requirements](rust-rewrite-plan.md) define the rest of
the feature scope.

The installed-profile switch on Windows x64 and Linux x64 GNOME preserves the
old settings and synchronization state in a writable Rust copy. Its recovery
check covers abrupt guest loss once the import is acknowledged and again
after a later transfer checkpoint. On restart the same destination must open,
the original and new asset mappings must survive, and the next scan must send
neither photo again. If Immich accepted the upload before Rust received
the asset ID, restarting must recover the same remote asset, finish the
requested album assignment and record the successful transfer. Preserve a
local original selected for removal until the returned asset can be verified.
After a user imports an installed profile, launching the portable desktop
without arguments should reopen that selected copy. Foreground activation
and background start should reach the same profile. A missing or invalid
registered import should offer recovery in the desktop. An explicit
`--profile` remains available for separate profiles.
After a portable update to a different directory, opening the new copy
with the same profile should update its existing login entry. Verify the
next background launch uses the new editor and worker and reopens the
same transfer history on Windows x64 and Linux x64 with GNOME. Preserve
disabled startup and entries belonging to other profiles.
On the first foreground launch, a user with a retained MSI or Flatpak profile
can confirm the initial import from the desktop. Show the source and proposed
destination before creating the copy. A refusal must keep the original
settings and synchronization history recoverable. An interrupted publication
may resume from the desktop when the original staging identity can be verified.
After a return to .NET and further transfers, the next foreground handover
must show both Rust destinations, retain the previous settings, database and
backups, and reopen the new history without sending earlier photos again.
Settings should identify a login entry for the immediately preceding import,
show its profile before removal and preserve any replacement made after the
prompt opened. Starting the newer profile at login remains a separate choice.
[Operator procedure](rust/prototype.md#switch-from-the-installed-net-application).

Known cosmetic defects and platform-specific refinements can accompany the
prototype. Errors that lose user data, delete the wrong asset or silently
discard saved settings require a fix or safe failure in the affected flow.
Use the local Windows x64 VM and a native x64 GNOME desktop to verify it.
The [release matrix](#rust-release-targets), second desktop consumer and
full x64 upgrade and rollback qualification belong to the later release candidate.

## M-RUST-IMPLEMENTATION-20261114

Selected on 2026-11-14 by the user's explicit full implementation request.
This is one overall milestone with RW-01 through RW-07 as ordered work packages,
not seven separately selected goals. The [rewrite plan](rust-rewrite-plan.md)
owns their detailed prerequisites and exit evidence; the
[acceptance record](rust/acceptance.md) maps them to actual checks. Complete
the next eligible package autonomously under the
[current target requirements](#rust-release-targets). The goal must not
complete at a prototype, partial feature, or merely prepared workflow.

Outcome: a fully functional Rust release candidate for Windows and Linux x64
with experimental ARM64 builds, preserving product behavior/data/security and proving a reusable
desktop foundation through an isolated second consumer. The existing .NET app
remains a behavioral oracle throughout; the candidate cannot require its runtime.
egui/eframe is the preferred candidate, subject to the [RW-02 feasibility decision](rust/rw02-stack-decision.md). Normal
implementation decisions are delegated; fundamental changes require documented
failed requirements and an evidence-based alternative, without relaxing criteria.
The [combined dependency profile](rust/rw02-combined-profile.md) records the
selected feasibility inputs, exact target features and offline reconstruction.
The [native evidence matrix](rust/acceptance.md#native-evidence-matrix)
tracks their observed coverage across all four targets.

On November 23 the user selected an isolated installation and rollback
trial for Ubuntu's Documents portal. Its scope is feasibility of the file
lock through a real application grant. Distribution approval and any
commitment to maintaining host packages require a separate decision.

On November 27 the user assigned all Windows tests feasible on the local
Server 2025 x64 VM to that VM. New GitHub jobs may compile x64 test inputs.
Windows ARM64 and both Linux architectures keep their native Actions jobs.
Previously started mixed-platform runs may finish.
[Execution and evidence](../tools/rust-qa/windows-local/README.md).

On December 6 the user allowed up to 4 GiB of RAM for the local Windows VM
when a test needs it. The usual allocation is 2 GiB. Keep the host memory
reserve in place and record the actual guest allocation with each run.

On November 29 the user selected continued compatibility with Linux HTTP
Digest proxies offering MD5 or SHA-256. On December 26 the user reaffirmed
this choice and explicitly kept both findings open. Both CodeQL password-hashing
findings for the protocol response remain open for candidate acceptance.
The Rust CodeQL gate continues to fail on reported findings.
[Decision and evidence](rust/acceptance.md#linux-digest-proxy-findings).

### Rust release targets

On 2026-12-12 the user designated **Windows ARM64 and Linux ARM64 as
experimental** because suitable test systems are unavailable. This replaces
the original four-platform runtime requirement. The November 28 decision
had postponed Windows ARM64 tests but still required them before acceptance.

| Rust target | Release status | Required platform evidence |
| --- | --- | --- |
| Windows x64 | Primary | Successful MSI build and native application, desktop and installer checks on the local x64 VM |
| Linux x64 | Primary | Successful x86_64 Flatpak build and native application, desktop and package checks, with GNOME first |
| Windows ARM64 | Experimental | Successful ARM64 MSI build only |
| Linux ARM64 | Experimental | Successful aarch64 Flatpak build only |

Build all four packages from the same release revision. A missing or failed
ARM64 package build blocks release. ARM64 runtime, GUI, migration, installation,
performance and second-consumer tests are optional throughout RW-01–RW-07.
Missing or failed ARM64-only tests do not block acceptance. Record their
actual results separately from build success. Label both ARM64 packages
experimental in release notes and download listings.

The x64 checks, shared security and licensing requirements, and publication
boundaries remain unchanged. This decision applies only to the Rust rewrite.

### Windows tooling for the first Rust release

On 2026-12-26 the owner moved the toolchain change forward subject
to a positive license review. The [review](rust/windows-tooling-review.md)
supports that choice. After the report the owner directed implementation
before the first release. This supersedes the December 25 deferral.

Keep the [existing LLVM-MinGW builds](rust/windows-gnullvm.md#regular-private-packages)
for the editor and worker. Replace remaining proprietary build steps
for the Rust candidate and its required tests. Generate both MSIs
with a Linux build tool using `rust-msi` and `rust-cab` in place of
WiX. Keep the Windows operating system, native installer tests and
the shipping .NET reference separate from the build tools.

This change is in scope for RW-01 through RW-07. The four package
targets, x64 checks, licensing and reconstruction requirements remain
in force. Publication still requires separate authorization.

### External recipient test

On 2026-12-25 the owner removed the independent external recipient
test from RW-01 through RW-07. No third party needs to receive or
rebuild a package for acceptance. This decision supersedes earlier
requests for that trial. Record it as waived.

RI-AC08 still requires offline reconstruction on both x64 platforms.
Keep the independent technical reviews, tool and distribution rights,
source and notice checks, and evidence of access for actual transfers.
No new transfer or publication is authorized.

### Rust acceptance criteria

Apply the [target requirements](#rust-release-targets) to each criterion
below. A missing required result keeps the criterion open.

| ID | Required result and evidence |
| --- | --- |
| RI-AC01 | RW-01 through RW-07 meet every prerequisite/exit gate in the plan; all PAR-01 through PAR-10 behaviors are implemented and verified against synthetic baseline cases. Test doubles never substitute for production functionality. |
| RI-AC02 | All first-party application and GUI runtime code is Rust. No WebView, JavaScript frontend, Electron or .NET runtime. Reviewed native OS libraries and SQLite are allowed. Build the Windows and Linux x64 and ARM64 packages from one revision. |
| RI-AC03 | Existing YAML and all SQLite state survive both C#→Rust and Rust→C# reads/writes: identities, repairs, tombstones, exact album provenance and transfer history. Consistent backups include WAL; crash, write failure and full-disk recovery pass. Unknown formats fail without destructive bootstrap. |
| RI-AC04 | Handle-bound authorization covers reads, enumeration, absence, deletion, staging, publication, rename and timestamps, with no path fallback. Complete inventory and exact-ID authorization gates, startup revocation, live-file deletion authority, HTTPS/explicit HTTP, origin/redirect and streaming/time/message limits meet or exceed the reference. Independent boundary and call-site review plus adversarial native tests pass. |
| RI-AC05 | One controlled per-user writer, including same Windows user across sessions and old/new interoperation; bounded channels, supervised tasks, durable shutdown and DB ownership. Native tray/reconnect, autostart, notifications, background/activation and logging pass platform tests. |
| RI-AC06 | Full UI/draft/apply/status/error/log flows, DE/EN, keyboard, accessibility, DPI and Unicode/IME pass. Hidden startup, close/reopen/Quit, tray/portal denial, GPU failure and actually tested fallbacks pass on both x64 targets. Visible/hidden resource budgets are selected from same-machine baseline measurements and verified. |
| RI-AC07 | Generic desktop crates stay independent of Immich/its profile. An isolated second desktop application proves lifecycle, settings, logs and synthetic background work on both x64 targets. Domain/sync/storage/platform interfaces remain independent of egui types. |
| RI-AC08 | Automated builds produce four candidate packages. On both x64 targets, offline reconstruction and actual installation, upgrade, repair, uninstall and rollback after synthetic upload/download/deletion/repair activity pass. A database restore is never represented as undoing external side effects. |
| RI-AC09 | Exact compiler, lockfile, feature/transitive/native/font graph and build inputs are pinned/audited for AGPL-3.0-only distribution. Notices, license inventory, SBOM and source/reconstruction artifacts exist. No inspection/control server is included in production. |
| RI-AC10 | Independent migration and final integration reviews have no unresolved acceptance-blocking findings. Documentation, commits, draft PR, artifact manifest and acceptance matrix accurately distinguish executed/pass/fail/unavailable evidence. |

Authorization and boundaries for this goal:

- Work only on `rewrite/rust` in this existing repository; preserve history and
  unrelated changes. Do not modify/merge `main`, force-push or rewrite published history.
- Local saves/commits, pushes only to the existing origin's `rewrite/rust`, one
  draft PR against `main`, and associated candidate Actions are authorized.
  Audit workflow triggers before the first push and retain publication isolation.
- No release tags, GitHub Releases, stable Pages/Flatpak distribution, WinGet or
  Flathub submission, production installation, signing-identity modification or
  changes to existing published artifacts. RW-08 needs a separate assignment.
- Synthetic media and isolated test profiles only; no personal media, production
  configuration/database or production Immich. Isolated installer/migration test
  systems are permitted. Use suitable agents with exclusive file ownership;
  the primary owns shared decisions, integration, records and commits.
- Existing .NET rules continue to govern the reference implementation; Rust
  follows the [desktop standard](rust-desktop-standard.md). No product version
  bump is selected; implementation checkpoints remain under Unreleased.
- Unavailable required native environments or external prerequisites are explicit missing
  evidence. Continue independent work but do not bypass gates or mark the goal
  complete. The actual Goal controls own active/blocked/complete state; status
  records the run reference rather than implicitly activating future chats.

## M-RUST-ANALYSIS-20261114

Completed for analysis/documentation; see [validation and handoff](status.md#rust-rewrite-analysis-and-standard-proposal-2026-11-14).
Historical analysis contract; implementation is now selected by the milestone
above. Its analysis-only constraints describe the earlier completed assignment.

Selected outcome: assess the existing application and recommend a concrete full
Rust rewrite architecture and staged migration, also usable as the basis for
future desktop applications. Deliver the [detailed analysis/plan](rust-rewrite-plan.md)
and [proposed Rust Desktop Standard](rust-desktop-standard.md), preserving product
history and distinguishing proposed design from implemented capability.

| ID | Selected requirement / acceptance |
| --- | --- |
| RUST-AC01 | Inventory actual feature, architecture, configuration, SQLite, security and distribution contracts against local baseline `19dcbaf`; identify migration/rollback risks and source evidence. |
| RUST-AC02 | Evaluate egui/eframe against credible alternatives using current primary sources, including exact-source licenses, fonts/features, accessibility, background lifecycle and ARM64 constraints. |
| RUST-AC03 | Design first-party application and GUI entirely in Rust, without WebView/JavaScript/Electron. User explicitly permits native OS libraries and SQLite dependencies. |
| RUST-AC04 | Preserve Windows/Linux x64/ARM64, AGPL-3.0-only, functions/config/SQLite data, portal/per-user boundaries and at-least-equivalent filesystem/data-loss protections; cover tray/autostart/notifications/background operation. |
| RUST-AC05 | Define reusable boundaries/project structure, automated GitHub Actions builds/tests/distribution, phased dependencies, observable acceptance gates and controlled cutover/rollback. |
| RUST-AC06 | Save and review planning documents and relevant entry/status links; no Rust scaffold, source/dependency/workflow change, installation, live Immich use, push or publication. |

Design recommendation, pending feasibility evidence: egui/eframe as the first GUI
candidate, independent application/domain layers, one supervised per-user process,
native platform adapters, compatible YAML/SQLite codecs, and an isolated handle-based
filesystem boundary. This is a proposed replacement for the existing .NET stack;
the .NET preservation rules continue to govern the shipping code. The future
implementation may change the stack only after that work is explicitly selected.
No first-party implementation, version change or release was authorized by that
analysis assignment; the implementation selection above supersedes only the
RW-01 through RW-07 implementation restriction.

RW-00 maps to this completed analysis milestone. RW-01 through RW-07 are now
selected work packages; RW-08 remains unselected. Native spikes, exact dependency/
font clearance and runtime acceptance are mandatory evidence, not inherited passes.

## M-RELEASE-3.0.4-20261113

Published at immutable `4149763` with all four assets and passing CI/Release
workflows. Final MSI verification documentation `2726821` was pushed with the
release. WinGet workflow passes and PR #479776 is submitted; external checks and
merge are pending. See [release evidence](status.md#release-304-published-and-winget-submitted-2026-11-13).

The user explicitly selects publishing 3.0.4 with the MSI correction, pushing the
outstanding verification documentation, and checking release CI and the WinGet
submission. Preserve the established four-artifact release pipeline, immutable
tags, signed Flatpak distribution, dependency pins and per-user data. This is a
compatible packaging patch; no configuration migration or dependency update.

Acceptance: consistent 3.0.4 product/assembly/AppStream/changelog metadata; pushed
release commit including documentation checkpoint 2726821; exact-revision CI and
release builds pass; four artifacts are published under a new v3.0.4 tag; verify
the WinGet workflow and resulting PR, distinguishing submission from catalog
publication. Retain the tested boundary: close the application through tray Quit
before retrying a guarded upgrade; automatic MSI shutdown remains unverified.

## M-WINDOWS-UPGRADE-RUNTIME-20261113

Completed scoped implementation/verification at pushed `6c62d70`: all eight CI
jobs and CodeQL pass. The Windows test proves safe refusal with running 3.0.3,
all 439 baseline files retained, normal tray Quit, successful retry, all 439
candidate payload hashes, preserved user data and app-local-runtime startup.
Automatic MSI shutdown and post-reboot/ARM64 installed behavior are not proven;
no reboot was required or performed. See [status evidence](status.md#windows-msi-correction-pushed-and-exercised-2026-11-13).
No release was selected during that completed validation assignment.

The user selected investigating and correcting missing runtime files after a
UniGetUI upgrade to 3.0.3. Repair restored application startup; the previous
version is unknown. The published MSI includes the files, but sequences explicit
application closure after old-product removal. Correct that verified ordering
weakness and guard against removing files while the application remains running.
Keep old-product removal inside the rollback transaction. Validate actual MSI
sequence during packaging and add regression tests. Preserve per-user data,
architecture support and published artifacts. Follow-up authorization explicitly
selects pushing the correction, Windows CI and an actual upgrade with the old
application running on an isolated Windows runner. No new release is selected.

Acceptance: safe close/abort ordering before removal, regression coverage and a
compiled-MSI packaging guard; document executed checks and Windows upgrade-test
limitations. Do not equate a plausible in-use-file mechanism with a proven account
of the user's incident without the original upgrade log. Additional upgrade or
reboot scenarios remain unverified until executed on Windows.

## M-WINGET-ICON-ROLLBACK-20261111

Completed at pushed `80d0f0c`: restricted fields removed, 12 focused tests and
three manifest schemas pass; exact-head CI passes all eight jobs, CodeQL all four
analyses and NuGet succeeds. PR #477862 is closed without merge. Earlier icon
implementation/publication records below are superseded by this correction.

The user selected correcting the generator, closing rejected WinGet PR #477862,
pushing the correction and checking CI. Remove manual icon metadata and its
requirement from the generator; retain regression coverage that no `Icons` can
be emitted even from legacy icon-bearing input. Preserve installer metadata,
versions, release assets and the embedded MSI icon. No UniGetUI contribution or
new release is selected. Acceptance: focused tests and schema checks pass, PR
confirmed closed without merge, exact pushed revision passes CI/CodeQL or a
concrete external blocker is reported. Preserve the earlier investigation history.

## M-WINGET-ICON-PUBLISH-20261111

Published at `6d05b17`; CodeQL/NuGet and seven CI jobs pass. One Pages artifact
job failed and its targeted retry is queued. WinGet PR #477862 remains open with
`FieldRequireVerifiedPublisher` failure. Official policy says icon metadata must
not be manually authored in PRs; the implemented approach must be revised before
a future WinGet release submission. See [current evidence](status.md).

The user explicitly authorized pushing the generator correction to the project
repository and checking CI and WinGet PR #477862. Publish the validated local
history without rewriting remote history, including its preceding release and
icon investigation records. Verify CI/CodeQL on the exact pushed revision and
report external WinGet checks and acceptance separately. No version bump, new
release, upstream merge or installed-app operation is selected.

## M-WINGET-ICON-20261111

Completed: generator regression and schema checks pass; metadata-only
[WinGet PR #477862](https://github.com/microsoft/winget-pkgs/pull/477862) is open.
Follow-up hosted validation rejected `Icons` under publisher policy; the earlier
schema-only acceptance does not establish a usable catalog correction.
Actual client rendering remains unverified.

The user selected implementing and testing icon metadata in the WinGet generator
and submitting the same correction for the current published version, 3.0.3.
Use the existing project PNG at an immutable public source revision with its
verified SHA-256. Preserve installer URLs, hashes, product codes, architectures,
versions and existing release assets. No application release or installation.

Acceptance: generated default-locale manifests contain schema-valid icon metadata;
regression tests cover invalid metadata and output; public PNG bytes/dimensions
and all three manifest schemas validate; submit a metadata-only WinGet PR for
3.0.3 and verify its diff. External merge and actual UniGetUI display are separate
acceptance evidence. Keep the generator correction locally committed; no project
main push is selected by the WinGet submission request.

## M-RELEASE-303-20261111

Completed: #32 merged as `3740ce0`; v3.0.3 is published from `e0d1c40`. Main and
exact-release CI/CodeQL passed, all four public assets were hash-verified, both
Linux bundles passed component/provenance/license audits, and both Windows MSIs
passed static version/architecture/component checks. Signed Pages pulls verify
3.0.3 on both architectures. WinGet #477698 is submitted and awaits external
acceptance; Flathub preparation/native builds pass with submission disabled.
Auto-merge remains disabled. [Final release evidence](release-3.0.3.md).

The user explicitly authorized merging #32, checking the result and publishing a
new release. Reverify the reviewed head, merge with the head guard, preserve local
documentation history, and require successful main CI/CodeQL before publishing
compatible patch v3.0.3. This supersedes the previous no-merge/no-release boundary
for #32; automatic merging remains disabled.

Acceptance: merged reviewed implementation; exact-revision main and release CI,
four CodeQL analyses and NuGet submission; consistent 3.0.3 / 3.0.3.0 versions,
changelog and AppStream; successful x64/ARM64 Windows MSI and Linux Flatpak builds;
immutable tag and complete public assets; reduced DLL/provenance/notices audited
in both published Linux bundles; signed Pages pulls on both architectures using
the existing key. Report WinGet submission and Flathub preparation separately
from external acceptance. Preserve existing releases, security contracts and
user data; no application installation or live Immich connection.

## M-PR32-REDUCED-AVALONIA-20261111

Completed for preparation and validation at PR head `ce0b711`. The user explicitly
selected auditing shipped components, reconstructing reduced Avalonia and fixing
D-Bus, followed by CI/CodeQL. Actual v3.0.2 Linux bundles confirm the existing
component issue; Windows packages contain no Avalonia implementation.

Acceptance is met in the PR: pinned reproducible reduced 12.1.6.1 packages,
retained attribution, D-Bus 0.94.1, exclusive private mapping, regression coverage,
Windows/Linux and both native Flatpak builds, actual candidate binary/provenance
and notice checks, all eight CI jobs, four CodeQL analyses and NuGet submission.
AGPL-3.0-only, .NET 10, platform/portal/security contracts remain intact.

Follow-up authorization selected merge and release. #32 is merged as `3740ce0`;
automatic merging stays disabled. Existing v3.0.2 assets are unchanged, and the
published v3.0.3 release distributes the correction.
No live desktop installation or Immich acceptance is claimed. The implementation
and detailed preparation records are merged into main; final release evidence
is saved locally after publication.
[Final verification](dependabot-pr32-20261111.md).

## M-RELEASE-302-20261111

Completed: v3.0.2 published from `df48398` with all four verified public assets.
Exact-revision CI/CodeQL and all release/distribution workflows passed; signed
Pages pulls verify 3.0.2 on both architectures. WinGet #477568 is submitted and
awaits external acceptance; Flathub builds pass with submission disabled. #32
remains open/license-blocked and auto-merge disabled. Final evidence is saved
locally after the published tag; no product changes remain unreleased.

The user explicitly authorized creating the current release with all new main
changes. Prepare and publish v3.0.2 from main `8d7afba`, including the previously
reviewed merges and documentation. This is a compatible patch release; preserve
configuration, persistence, platform support and the existing security contract.

Acceptance: consistent product/assembly/AppStream versions and release notes;
passing exact-revision CI and CodeQL; successful x64/ARM64 Windows MSI and
x86_64/aarch64 Flatpak release builds; immutable tag and complete public assets;
verified signed Pages distribution. Record WinGet submission and Flathub
preparation separately from external acceptance. Keep #32 open/license-blocked,
automatic merging disabled, and existing releases/signing identity intact.
[Release verification](release-3.0.2.md) owns execution evidence.

## M-DOC-PUBLISH-20261111

Completed: final evidence and related documentation were published as `ef6f394`.
Explicit CI 43025624807 passes all eight jobs, CodeQL 43025461040 passes all four
languages, and NuGet submission succeeds. The closing evidence update remains
documentation only, with identical product/workflow content. No release created.
[Publication evidence](dependabot-remaining-merges-20261111.md#documentation-publication-follow-up).

The user explicitly authorized publishing the final verification documentation
on main and checking CI. This includes the accumulated, related maintenance and
release-evidence history; the net change is documentation only. Preserve history
and existing safeguards, verify the pushed revision, and explicitly dispatch the
existing CI workflow because its path filter skips documentation-only pushes.
Keep #32 open/license-blocked and automatic merging disabled.

The user also asked whether a new release is worthwhile. Recommend a compatible
patch release, v3.0.2, based on the YAML string-preservation fix and reviewed
maintenance/dependency updates since v3.0.1. This recommendation does not select
version changes, a tag, release creation or publication. Existing release v3.0.1
remains immutable.

## M-REMAINING-MERGE-20261111

Completed: all seven selected PRs merged through `efeda2f`; final main CI,
four CodeQL analyses and NuGet submission pass. Automatic release follow-up
correctly skips existing v3.0.1. #32 remains open/license-blocked and auto-merge
disabled. [Final evidence](dependabot-remaining-merges-20261111.md).

The user explicitly authorized merging and checking the seven prepared PRs
#38/#39/#40/#42/#43/#44/#45. Reverify exact heads and successful checks, merge
without bypass or automatic merging, resolve integration conflicts without
losing reviewed changes, and verify final main CI/CodeQL and release follow-up.
Keep #32 open/license-blocked and auto-merge disabled. No version bump, new
release, manual deployment or publication of accumulated local documentation
is selected. Preserve local documentation history and record actual outcomes.

## M-REMAINING-PRS-20261111

Completed: all seven selected PRs are pushed, OPEN/CLEAN and pass their current
CI/CodeQL checks. Compatibility fixes, exact-source license notices and
independent SocketIO security review are recorded in the
[final verification record](dependabot-remaining-prs-20261111.md).
No merge or publication occurred; #32 remains excluded and auto-merge disabled.

The user selected work on all remaining open PRs except #32. Live inventory selects
#38 checkout, #39 github-script, #40 setup-dotnet, #42 Hosting, #43 SocketIOClient,
#44 Svg.Skia and #45 YamlDotNet, against main `a82216d`.

- Review exact upstream/source and transitive licenses before accepting upgrades.
- Refresh each PR without rewriting history, repair compatibility/packaging/CI
  issues and validate consequential changes with focused regression coverage.
- Require successful exact-head CI and CodeQL, or record a concrete blocker without
  weakening security or license requirements. Keep independently reviewable PRs.
- Push only the selected existing PR branches and update their evidence. No merge,
  release, deployment, live Immich access or auto-merge activation. #32 stays blocked.

## M-DEPENDABOT-IGNORE-20261111

Completed: #41 merged as `a82216d`; actual-parser reproduction and fresh hosted
NuGet run passed with the intended rule. Main CI/CodeQL passed. Separate
Dependabot duplicate-PR warnings and initial automatic rebase errors remain
recorded in [the verification report](dependabot-ignore-20261111.md); #32 remains
license-blocked and auto-merge disabled.

The user selected correcting the xUnit ignore requirement and verifying hosted
Dependabot NuGet runs. Prepare a scoped PR; default-branch execution follows
separate merge authorization after validation. The user then explicitly
authorized merging #41 and verifying the hosted NuGet runs; merge `a82216d`
activates the correction.

- Preserve the absolute xunit.v3 exclusion of versions >= 4.0.0, including its
  security-update scope; do not change package versions or other update settings.
- Validate YAML and the targeted diff, then verify the general NuGet job and
  existing Avalonia PR refresh no longer fail on the requirement parser.
- Record actual hosted outcomes and any independent blockers. Keep #32 open and
  license-blocked, automatic merging disabled and release v3.0.1 unchanged.

## M-PR34-MERGE-20261111

Completed: #34 merged as `eeba23d`; all eight main CI jobs and all four CodeQL
analyses passed. Release publication was correctly skipped. A separate pre-existing
xUnit ignore-range parse error was identified in automatic NuGet updater jobs;
it remains a maintenance follow-up, not an application CI failure.

The user authorized merging #34 and checking main. Merge only the verified head,
without bypassing checks; verify main CI, CodeQL and automatic release follow-up.
Keep #32 open/blocked, auto-merge disabled and published v3.0.1 unchanged.
Record actual results in [PR #34 evidence](dependabot-pr34-20261111.md).

## M-PR34-20261111

Completed: refreshed PR #34 at `1a4722c`; all 14 current-head checks succeeded,
branding/license review passed, and GitHub reports clean mergeability. Historical
queued Dependabot checks are not current-head checks; their internal cause remains
unknown. See [renewed evidence](dependabot-pr34-20261111.md). No merge or release.

The user selected refreshing and validating PR #34, without merging or releasing.

- P34-AC01: Integrate current main without force-pushing; preserve the build-only
  SkiaSharp 4.155.0 proposal and application runtime dependency isolation.
- P34-AC02: Renew exact-package license review and validate generated branding
  against the current main baseline, including PNG pixels and ICO frames.
- P34-AC03: Verify all current-head CI and CodeQL checks and investigate the
  separate Dependabot configuration validator. Record service limitations honestly;
  do not fabricate checks or weaken protection to clear a queued check.
- P34-AC04: Leave #32 open/blocked, auto-merge disabled and v3.0.1 unchanged.
  A merge requires a separate user decision.

## M-PR37-20261111

Completed: the user selected refreshing and validating PR #37 without merging.
Integrated current main, reviewed exact upstream MIT licenses/compatibility and
added a read-only CI artifact round trip with synthetic data. All eight CI jobs,
four CodeQL analyses and all 14 PR checks passed at `d79d3f3`.
See [PR #37 evidence](dependabot-pr37-20261111.md). Production deployment is not
claimed. Follow-up authorization: the user selected merging #37 and verifying
main CI/CodeQL. The merge was executed as `2a9a96d`; all eight main CI jobs and CodeQL passed.
#32/#34 remain deferred and
automatic merging stays disabled. Earlier no-merge scope below is historical.

- User selected completing the preparation of PR #37: update against current main,
  verify upstream licenses/compatibility and obtain successful CI/CodeQL. No merge.
- P37-AC01: Preserve the proposed SHA-pinned upload-pages-artifact v5 update and
  integrate current main without rewriting branch history or including #32/#34.
- P37-AC02: Exercise the actual Pages upload and artifact download using harmless
  fixtures; validate tar layout, bytes, hidden-file policy and dereferenced links.
  Use read-only repository permissions with no deployment, signing secret or Pages
  environment. Distinguish artifact validation from a real Pages deployment.
- P37-AC03: Verify all PR-head CI/CodeQL checks and record license/source evidence.
  Keep #32 blocked, #34 deferred, auto-merge disabled and release v3.0.1 unchanged.

## M-RELEASE-301-20261111

Completed: v3.0.1 published from `1ab0748`; exact-head CI/CodeQL, all four release
assets and signed Flatpak distribution verified. See [release evidence](release-3.0.1.md).
External WinGet acceptance and Flathub onboarding are not claimed as complete.

- User explicitly selected creation and publication of v3.0.1 containing all
  changes on main at baseline `bb13a33`. This authorizes release preparation,
  pushing the release commit and the existing release/distribution automation.
- R301-AC01: Bump unified product/assembly/file versions, complete release notes
  and regenerate AppStream metadata for 2026-11-11 (Europe/Berlin). Preserve
  prior releases, compatibility requirements and dependency license evidence.
- R301-AC02: Pass exact-commit CI and CodeQL, build all four Windows/Linux
  x64/ARM64 assets, and verify the immutable tag and published stable release.
- R301-AC03: Verify the signed Flatpak Pages distribution and report downstream
  WinGet/Flathub workflow results separately from external acceptance.
- R301-AC04: Leave #32 open/blocked, #34 open/deferred, automatic merging disabled;
  no additional dependency update, live Immich access or installed app changes.

## Release checkout hardening (2026-11-10)

- Follow-up authorization: push the validated fix to main and verify CI, CodeQL
  and both alert states. Keep #32/#34 open and automatic merging disabled.

- User requested verification and remediation of CodeQL alerts #11/#12 in
  `release.yaml`. Both flag repository script execution after the Flatpak job's
  dynamic checkout. Scope: focused workflow hardening, regression tests and docs.
- Require an explicit trusted default-branch checkout before Flatpak scripts run;
  reject a different release target before executing repository code, preserving
  matching source, SDK, offline dependency feed and manifest inputs.
- Preserve existing release gates, immutable target data, least-privilege tokens,
  versions and published assets. Keep #32 blocked, #34 deferred and auto-merge off.
- Validate the guard with real local Git histories and run workflow/manifest
  regression checks. Hosted CodeQL resolution requires a later published scan;
  do not dismiss alerts or trigger publication to manufacture that evidence.

## Selected dependency maintenance (2026-11-10)

### Documentation publication (2026-11-10)

- User explicitly authorized pushing the accumulated local documentation to main
  and verifying the resulting CI. This supersedes earlier local-only boundaries
  for the dependency-maintenance records.
- Publish the reviewed documentation history without rewriting remote history;
  verify CI and CodeQL on the pushed revision. Keep #32 open/blocked, #34
  open/deferred and automatic merging disabled.

### Remaining Actions PR merges (2026-11-10)

- User selected merging the successfully reviewed/refreshed #28/#29/#30/#31,
  leaving #34's configuration-check recovery open for now. This supersedes the
  earlier no-merge boundary only for these four Actions PRs.
- Verify exact heads/checks, preserve branch rules, merge manually, and verify
  final main CI. Leave #32 open/blocked and #34 open/deferred; retain disabled
  auto-merge. No version bump, manual release or publication workflow dispatch.
- Complete: all four merged; final main CI and CodeQL passed. #32/#34 stay open.

### Dependabot configuration-check recovery (2026-11-10)

- User authorized investigating and recovering #34's queued Dependabot-owned
  configuration check, preserving #32's block and disabled auto-merge; no merges.
- Validate the exact config, distinguish service dispatch from application CI,
  attempt a supported retry and, if unavailable, retrigger validation without
  changing configuration semantics. Verify the resulting current-head check plus
  CI/CodeQL; do not fabricate a status or weaken required checks.
- Outcome: repository validation passes; recovery is externally blocked on the
  owning GitHub service. See [diagnosis](dependabot-config-check-20261110.md).

### M-DEPENDABOT-REFRESH-20261110

- User explicitly authorized updating #28/#29/#30/#31/#34 with current remote
  main and obtaining successful CI and CodeQL checks. This supersedes the earlier
  read-only boundary for these branches only; keep PRs unmerged and auto-merge off.
- DCR-AC01: Preserve each reviewed proposal and integrate current main without
  force-pushing, altering unrelated branches or publishing local main records.
- DCR-AC02: Verify all six CI jobs plus CodeQL's four language analyses and
  aggregate assessment on each exact updated head. Investigate and correct scoped
  failures without disabling checks, assertions or license/security safeguards.
- DCR-AC03: Confirm #32 stays unchanged/open/blocked and auto-merge disabled;
  record exact revisions and evidence. No release, deployment or live Immich use.

### Remaining Dependabot review (2026-11-10)

- User selected a read-only remote review of #28, #29, #30, #31 and #34 for
  compatibility, authoritative license provenance and exact-head CI results.
- Compare proposed action/package changes with current use sites and distribution
  obligations; distinguish exercised CI paths from publication-only workflows and
  historical PR validation from integration with current main.
- Record findings and unresolved prerequisites locally. Do not merge, push PR
  changes, publish, or trigger deployment. Keep #32 open/blocked and automatic
  merging disabled. This review does not select a new implementation milestone.

### M-DEPENDABOT-CI-20261110

Updated authorization on 2026-11-10: merge the successfully validated PRs #27,
#33, #35 and #36. This supersedes their earlier no-merge boundary. Keep #32 open
and blocked, leave automatic merging disabled, preserve checks/branch rules and
verify the resulting merge records. Resolve any integration conflicts without
discarding reviewed changes; no release/version bump is selected.

- Original scope before the selective merge authorization: investigation and fixes for PRs #27, #32,
  #33, #35 and #36; no merges. Scoped corrections and CI validation stay on the
  existing PR branches, with no release/version bump or live Immich access.
- DCI-AC01: Identify failed-job causes on exact PR heads and preserve checks,
  security contracts, license guards and unrelated changes.
- DCI-AC02: Fix #27's concurrent deletion propagation with a deterministic
  regression; review exact Microsoft package license/notice sources for #33/#36;
  keep #35's test framework compatible with the Avalonia headless extension.
- DCI-AC03: Validate locally where applicable, independently review consequential
  fixes, push scoped commits to existing PRs and verify their CI before the separately
  authorized selective merges.
- DCI-AC04: Explicit follow-up decision: leave #32 open and blocked on Avalonia
  component licensing. Record technical downgrade failure and license evidence;
  do not approve the package or expand into a reduced Avalonia build.

- DCI-AC05: Merge only #27/#33/#35/#36 after successful exact-head checks;
  verify merge commits, keep #32 open and preserve disabled auto-merge.

### M-DEPENDABOT-20261110

- Outcome: Dependabot proposes reviewed updates for NuGet dependencies and pinned
  GitHub Actions, using weekly checks and bounded pull-request volume.
- DB-AC01: Cover all application/test projects and the branding generator, plus
  all GitHub Actions workflows. Group related NuGet packages to keep coordinated
  updates together; retain proposals for major upgrades for explicit review.
- DB-AC02: Validate configuration syntax/schema and manifest coverage; review
  compatibility with existing PR CI and preserve action SHA pins, read-only PR
  permissions, license review and platform validation requirements.
- DB-AC03: Document scheduling, review obligations, manually maintained packaging
  inputs and activation on the default branch. Update status and save a local commit.
- DB-AC04: The user's follow-up on 2026-11-10 authorizes pushing the configuration
  to the default branch, enabling Dependabot alerts and security updates, and
  keeping automatic merging disabled. Verify remote content and read back settings.
- Boundary: Configuration, documentation and the explicitly authorized GitHub
  settings/push only. No dependency/version changes or merging of update PRs.
  Disable repository auto-merge and preserve manual review. Hosted bot execution
  is separate evidence from successful activation and push.
- Canonical operational guidance: [Dependency updates](development.md#dependency-updates).

## Selected security remediation (2026-11-09)

Updated authorization on 2026-11-10: the user requested updating the version and
then merging PR #26. This supersedes the earlier no-version/no-merge boundary for
this PR. The existing successful-main-CI release automation remains in place and
will build/publish the new version after merge; no separate manual tag or release
dispatch is required.

### M-VERSION-MERGE-20261110

- Select `3.0.0`: requiring HTTPS by default changes the configuration contract
  for existing HTTP installations, so the repository's SemVer policy requires a
  major version. The currently published release is `v2.11.3`; `v3.0.0` is unused.
- VM-AC01: Update the unified product/assembly/file versions through the checked-in
  bump tool, complete changelog migration notes and regenerate AppStream metadata.
- VM-AC02: Review version consistency and release metadata; pass relevant local
  checks and all PR CI jobs on the exact version-preparation commit.
- VM-AC03: Mark PR #26 ready and merge the validated head without bypassing branch
  rules. Verify the merge and report the automatic release workflow separately
  from actual publication. Preserve the documented external rescan limitation.

The attached user request selects all open Codex Security Cloud findings for the
current repository, `VoltKraft/immich-folder-watch`, on the latest `main` baseline.
It authorizes one branch `security/remediate-all-findings`, scoped commits, a push,
and exactly one consolidated PR titled `security: remediate Codex Security Cloud findings`.
Use a draft if validation is incomplete or significant risks remain. Do not merge,
release, alter published assets, or contact a live Immich installation.

### M-SECURITY-REMEDIATION-20261109

- SEC-AC01: Retrieve every available open finding and full evidence across severities;
  inspect existing patches, deduplicate root causes, and record individual dispositions.
- SEC-AC02: Address actionable root causes with focused changes and regression tests;
  document unsafe-to-fix cases and residual risks without marking them fixed.
- SEC-AC03: Run relevant Linux portable/UI tests, builds/analyzers and workflow checks;
  independently review the combined diff. Windows-only checks require CI evidence.
- SEC-AC04: Rescan the updated commit/branch if the available service supports it;
  record target revision and any inability to scan the PR branch.
- SEC-AC05: Deliver one PR with all finding IDs/severities/dispositions, dependency,
  validation and rescan results, limitations and reviewer actions.
- Compatibility exception explicitly approved on 2026-11-09: require HTTPS by
  default; existing HTTP installations must explicitly opt into insecure transport.
  Preserve the option and provide migration guidance. No version/release bump here.
- Scan choice approved: the service's offered model with `xhigh` reasoning, as in
  the original scan. This is not a model choice for local subagents.

The historical distribution-only scope below describes the completed milestone;
security remediation additionally authorizes the application and CI changes above.

### M-WATCH-ROOT-ATOMICITY-20261110

The user explicitly requested complete remediation of `csf_77f3e84ec9b70e5aff765235`
on 2026-11-10, with subagents, regression tests and updates to existing PR #26.
This supersedes the prior partial-fix acceptance for this finding only. No merge,
release, version change, live Immich access or stable Flatpak publication.

- WR-AC01: Pin authorized root identity for the worker lifetime. Sensitive reads,
  deletion, download staging/finalization, timestamp changes and relevant directory
  operations must use no-follow handle-bound access, never a validated pathname
  reopened after an attacker can replace a component.
- WR-AC02: Retain Linux portal mounts and Windows compatibility; reject unsafe or
  unsupported filesystem operations before touching untrusted targets. No fallback
  to check-then-open paths is allowed at sensitive sinks.
- WR-AC03: Add deterministic race regressions for root/intermediate/leaf replacement,
  upload, cleanup and download lifecycle; verify outside sentinel contents and
  metadata remain untouched. Exercise Linux locally and Windows in CI.
- WR-AC04: Independently review the complete boundary and integrated call sites,
  pass relevant regression suites/builds, update documentation and the same PR.
  Native ARM64/UNC runtime and external rescan limits remain explicitly separate.

## Historical distribution scope and boundaries

- Preserve application sources, user configuration/data, API behavior, application
  dependencies, license/attribution, versions and release history. Extend only
  packaging/distribution automation for the selected milestone.
- Maintain API-only Immich integration; never write directly to Immich storage.
  Preserve per-user security and Linux portal folder access.
- Authorized location: This repository. Local recovery copies and scoped local
  checkpoint commits are covered by the user's migration and checkpoint instructions.
- External actions: The current distribution request covers configuring and
  publishing the requested GitHub Pages Flatpak repository and workflows using
  existing published bundles. On 2026-11-07 the user explicitly approved storing
  the private signing key as an Actions secret in `VoltKraft/immich-folder-watch`,
  pushing the changes, activating Pages, and verifying the live distribution.
  No new product release, tag
  replacement, Immich access, live synchronization or personal app installation
  is included. The older migration itself authorized no external publication.
- Keep `.git` configuration/history, nested checkouts under `worktrees/`, ignored
  build caches, and unrelated user changes intact. Do not launch the app against
  personal media to validate documentation.
- Dependency and distribution constraints: **AGPL-3.0-only**, with existing notices
  in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) and platform license catalogs.
  No dependency is added or updated by the migration.
- Generated artifacts: `artifacts/`, `bin/`, `obj/`, and packaging caches derive
  from tracked sources and tooling. Do not edit them manually. The migration's
  local recovery bundle under `artifacts/` is a separate ignored maintenance record.

## Requirements

Detailed product contracts remain in their existing authoritative documents.
The following historical requirements define the completed migration and ongoing
workflow. The current distribution requirements are in its milestone below.

| ID | Requirement | Source | Verification |
| --- | --- | --- | --- |
| IFW-WF-01 | Maintain project scope in this brief and actual evidence/next action in status; support short continuation prompts without manual forms. | User's template workflow and migration request | Entry/ownership/link review |
| IFW-WF-02 | Retain project-specific architecture, security, compatibility, licensing, test, and release rules alongside the general working rules. | Existing AGENTS.md and product documentation | Before/after instruction review |
| IFW-WF-03 | Use focused agents automatically when useful; inherit default model/effort except bounded mechanical helpers; leave concurrency at the Codex default. | Selected template configuration | TOML parsing and role/default comparison |
| IFW-WF-04 | Save work and create scoped local checkpoints; preserve unrelated files and recover originals of migrated files. | User's checkpoint and safe-migration instructions | SHA-256 manifest, backup, final diff, local commit |

## Milestones and acceptance

### M-TEMPLATE-MIGRATION-20261016 - Adopt the current contributor workflow

- Outcome: Initialized project records and current working rules/profile routing
  integrated with the established application, without changing product behavior.
- Requirements: `IFW-WF-01` through `IFW-WF-04`.
- Deliverables: [AGENTS.md](../AGENTS.md), this brief, [status](status.md),
  [shared guidelines](guidelines), [agent configuration](../.codex), README links,
  an Unreleased contributor-workflow note, and [migration provenance](template-migration.md).
- Dependencies: Inspect the existing checkout and protect current content before writing.
- Steps: Compare current rules, prepare a scoped overlay, review it, back up
  originals, apply guarded file changes, verify preservation, and checkpoint locally.
- Completion boundary: Documentation/configuration migration only. Runtime,
  desktop, packaging, and live Immich validation are not claimed or required by
  this documentation-only change. Future behavior changes retain normal test obligations.

| Criterion ID | Observable acceptance condition | Evidence |
| --- | --- | --- |
| TM-AC01 | Product sources, build/packaging configuration, version metadata, license assets, and existing detailed docs are unchanged; existing README/changelog content survives the additive notes. | Before/after hashes and scoped diff |
| TM-AC02 | Required reading, project-specific safeguards, saves/commits, cleanup, ongoing AGENTS maintenance, short prompts, and explicit Goal lifecycle are coherent. | Independent review and local link checks |
| TM-AC03 | The resulting 34 roles/config parse; default inheritance, the two bounded helper overrides, and absence of a project concurrency cap match the selected template. | TOML/static comparison; no claim of live client reload |
| TM-AC04 | Original replaced/retired files are recoverable; status distinguishes actual checks from historical QA and defines a truthful next action. | Recovery manifest, final review, local checkpoint or disclosed save limitation |

### M-FLATPAK-PAGES-20261107 - Add an updateable Flatpak repository

- Outcome: A signed, multiarchitecture OSTree repository on GitHub Pages, with
  `.flatpakrepo` and `.flatpakref` entry points, while retaining release bundles.
- Distribution branch: Preserve the published bundles' `master` Flatpak branch;
  only published stable SemVer releases may feed it (not CI candidate builds).
- Automation: Import both architecture bundles from the latest published release;
  serialize deployments and refuse stale/manual older-release publication.
  Explicitly dispatch after releases created by `GITHUB_TOKEN`.
- Trust: Use a persistent repository-specific GPG key, sign commits and summary,
  and embed its public key in both installation descriptors. Never commit private keys.
- Storage: Rebuild the current snapshot from published bundles; no historical
  repository or generated binary Git branch. Enforce the Pages 1 GB site limit.
- Acceptance: `FP-AC01` real signed two-architecture import and descriptor validation;
  `FP-AC02` isolated client signature verification and update discovery;
  `FP-AC03` automated tests and workflow review, preserving existing release assets;
  `FP-AC04` deployment and live descriptor/repository checks, or explicitly recorded
  external blocker; `FP-AC05` setup, migration, recovery and installation docs.
- Completion boundary: No app behavior or product-version change; no Flathub
  submission changes, native UI test, or connection to Immich is required.

The security, distribution and dependency milestones above preserve their
historical scope. Current selection is the Rust implementation milestone at the top.

## Structure and tools

| Area | Responsibility / authoritative source |
| --- | --- |
| `src/ImmichFolderWatch.Core` | Configuration, watching, sync state, logging, platform abstractions; independent of UI/runtime hosts |
| `src/ImmichFolderWatch.Immich` | Immich HTTP and realtime integration; isolates API-version changes |
| `src/ImmichFolderWatch.App.Shared` | Shared view models, models, services, localization |
| `src/ImmichFolderWatch.App` | Windows WPF host and platform services |
| `src/ImmichFolderWatch.App.Linux` | Linux Avalonia host and portal integration |
| `src/ImmichFolderWatch.Tests.Core`, `src/ImmichFolderWatch.Tests`, `src/ImmichFolderWatch.Tests.Linux` | Portable, Windows-specific, and Linux GUI/protocol tests respectively |
| `packaging/`, `assets/`, `tools/` | Distribution definitions, authoritative branding sources, maintenance/build utilities |

The required SDK is selected by [global.json](../global.json): `10.0.401` with
roll-forward disabled (verified 2026-11-14). This is a repository requirement,
not confirmation of an installed SDK. Inspect available runtimes/tools before using them.

### Commands and manual workflows

Run project commands from the repository root. [Development](development.md)
owns restore/build/run/test commands, test prerequisites, branding generation,
and CI relationships. The complete solution uses Windows; Linux work uses the
Avalonia app plus both portable and Linux GUI/protocol test projects. Isolated
D-Bus tests need the Linux tools documented there. Build/restore can write caches
and retrieve dependencies; running the app can access configured media and Immich.
There is no separate established lint/format command; builds run .NET analyzers.

Packaging procedures remain in the [Windows](../packaging/windows/README.md),
[Flatpak](../packaging/flatpak/README.md), [WinGet](../packaging/winget/README.md),
and [Flathub](../packaging/flatpak/flathub/README.md) guides. Release preparation
and stable-version compatibility rules are in [AGENTS.md](../AGENTS.md#project-release-procedure).
Do not duplicate their command lists or run publication as routine validation.

## Canonical specifications and evidence

- [Architecture](architecture.md): component boundaries and significant design decisions.
- [Rust rewrite plan](rust-rewrite-plan.md) and [reusable desktop standard](rust-desktop-standard.md):
  selected RW-01 through RW-07 design and mandatory gates; actual evidence in the
  [acceptance record](rust/acceptance.md).
- [Configuration](configuration.md): settings, modes, permissions, persistence,
  and deletion semantics. Bidirectional sync has consequential deletion behavior.
- [User interface](user-interface.md), [Windows installation](installation-windows.md),
  [Linux installation](installation-linux.md), and [troubleshooting](troubleshooting.md).
- [Linux parity](qa/linux-parity.md), [smoke checklist](qa/linux-smoke.md), and
  [Flathub preparation](qa/flathub-preparation.md): historical evidence and explicit
  remaining acceptance boundaries; recheck their dates/revisions before relying on them.
- [Migration record](template-migration.md): source revision, adaptations, recovery,
  and verification limits. Current progress belongs only in [status](status.md).

## Decisions and assumptions

| ID | Decision / assumption | Source and impact |
| --- | --- | --- |
| IFW-D01 | Existing product specifications take precedence over generic template defaults. | Migration request to preserve the started project; no stack or architecture reset |
| IFW-D02 | CAD/printing profiles and guides remain available but are not applicable to current application work. | Existing software-only scope; no new fabrication work |
| IFW-D03 | The imported role files omit `sandbox_mode`; permissions remain inherited from the parent. | Current official configuration documentation linked in the migration record; read-only instructions still bind review roles |
| IFW-D04 | No next product milestone is inferred from historical QA/publication documents. | No selected subsequent plan found in the inspected repository; resolve the user's next desired change first |
