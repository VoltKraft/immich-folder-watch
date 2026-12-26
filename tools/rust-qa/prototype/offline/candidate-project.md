# Verify the early Windows project download

Use only in an authorized private trial. A new complete pair of Linux
and Windows runs has 23 downloads. For Windows obtain the original
`windows-project-sources-<sha>` ZIP and check its byte count and SHA-256
against the authenticated listing and a separately trusted candidate
manifest. Record run ID, attempt, recipient access, creation and expiry.
Use the listing and manifest procedure in docs/rust/candidate-project-receipts.md.
For a Rust MSI use a trusted Linux x64 observer with the matching
writer and reader sources, full product history, Python 3.13 or later,
`msiinfo` and `7z`. The current `candidate_receipt.py` compares the
linked and final MSIs for both targets, reads the embedded action and
cabinet, checks the portable inputs and regenerates the companions.
The project report records the inner portable ZIP and the outer
payload separately. This import reads the writer digest from the
authenticated build record. Rebuild the writer separately for the
offline comparison. No Windows program runs during import.

With the trusted observer checkout, authenticated receipt, original
ZIP and a fresh destination use the following command.

```bash
python3 -IB tools/rust-qa/prototype/offline/candidate_project.py restore \
  "$REVISION" "$VERIFIED_JSON" "$ZIP" "$PROJECT"
```

Expect six regular files after a successful check. Keep the
ZIP itself outside. Obtain the full trusted product commit separately.

For the Linux-built Rust MSI follow tools/rust-qa/prototype/msi/linux/README.md.
Keep the original listing, ZIP and matching full checkout. The single
commit in the pack cannot supply the private MSI version. The 486
regular inputs below omit the separate windows-rs source selection,
Rust toolchain and target archives, LLVM-MinGW and the locked crates
for tools/rust-msi. Obtain and verify those separately. Use the
matching product revision for the build and the approved observer
revision for the independent offline x64 replay.

## Separate public availability test

For a public commit containing this reader, an independent recipient
can also regenerate all six files without the provider ZIP. Keep the
original ZIP and its receipt separately for any delivery claim.
Use a fresh guest as below, with no credentials or preconfigured Git
remotes. Set REVISION from the independently authenticated product
record. Stop on any error or missing upstream. Record the date,
network conditions, Git version and both pack hashes. A successful
probe cannot show that a past recipient could retrieve this source.

```bash
set -eu
umask 077
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0
[[ $REVISION =~ ^[a-f0-9]{40}$ ]]
probe=$(mktemp -d)
PROJECT=$probe/early
git init -q --template= -b rewrite/rust "$probe/tree"
(
  cd "$probe/tree"
  git -c credential.helper= -c http.extraHeader= -c http.followRedirects=false \
    fetch --no-tags --no-recurse-submodules --depth=1 \
    https://github.com/VoltKraft/immich-folder-watch.git "$REVISION"
  test "$(git rev-parse FETCH_HEAD)" = "$REVISION"
  git -c core.autocrlf=false checkout -q --detach "$REVISION"
  git fsck --full --no-dangling
  test "$(git rev-list --count HEAD)" = 1
  test -z "$(git status --porcelain --ignored)"
  git rev-parse HEAD HEAD^{tree}
  /usr/bin/python3 -IB tools/rust-qa/prototype/offline/candidate_project.py \
    prepare "$REVISION" "$PROJECT"
  sha256sum "$PROJECT"/*
)
```

Continue with PROJECT set to the regenerated directory. Compare
the revision, tree, plan, license and guide to the authenticated
download when available. Git may compress the same objects differently.
Never replace the recorded digest of an original with a regenerated one.

## Restore one project tree

Use an isolated Ubuntu 24.04 x64 guest with Git, Bash, coreutils,
Python 3.12 and curl. Set PROJECT to the absolute extracted directory
and REVISION to the trusted 40-character commit. Start with a new
account, no Git alternates, prior checkout, Actions credentials, Cargo
registry or producer cache. Allow HTTPS to the upstreams for fetch only.
Use a private temporary volume with at least 2 GiB free.

```bash
set -euo pipefail
umask 077
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
[[ $REVISION =~ ^[a-f0-9]{40}$ && $PROJECT = /* ]]
(cd "$PROJECT" && sha256sum --strict -c SHA256SUMS)
cmp "$PROJECT/REVISION.txt" <(printf '%s\n' "$REVISION")
work=$(mktemp -d)
git init -q --template= "$work/project"
cd "$work/project"
printf '%s\n' "$REVISION" > .git/shallow
git index-pack --stdin < "$PROJECT/project.pack"
git checkout -q --detach "$REVISION"
git fsck --full --no-dangling
test "$(git rev-list --count HEAD)" = 1
reader=tools/rust-qa/prototype/offline/candidate_project.py
/usr/bin/python3 -IB "$reader" fetch "$PROJECT" "$work/downloads"
```

Disconnect the guest network and continue in the same shell.

```bash
/usr/bin/python3 -IB "$reader" verify "$PROJECT" "$work/downloads"
```

Expect the product commit, 486 inputs, 14 changes and reduced TAR SHA-256
`bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a`.
The plan covers 485 HTTPS inputs and one patch in this tree. Its SHA-256
is `168db92d7537aa04508c75c64dfe2247619aa9a99fcf1eb822d32b41c4eef80d`.
Keep the private cache separate. The verifier deletes its temporary TAR.
Retain the result and failures. Recheck availability throughout access.

## Regular dependency TAR

For a project containing tools/rust-qa/prototype/offline/kit_base64.py
also run the following command offline from the restored project root.

```bash
python3.13 -IB tools/rust-qa/prototype/offline/candidate_linux.py \
  "$REVISION" "$PROJECT" "$work/downloads" "$work/originals.tar"
```

Check the digest against the Linux workflow at that revision. Expect
486 inputs. For a project containing tools/rust-qa/prototype/offline/kit_fixtures.py
require 14 modified archives and the same TAR digest as the trial above.
Follow docs/rust/regular-fixtures.md to check the Windows x64 rebuild,
Linux relinking and notice archives. Keep the other prebuilt files
subject to separate rights checks. Earlier base64-only projections
used twelve modified archives and retained the six fixtures.

## Separate Windows Notebook notices

The LLVM-MinGW Job Notebook uses the notice archive from the same
revision's Windows x64 portable ZIP. Compare both copies and the
separate NOTEBOOK-NOTICE.txt and compiler record. Follow "Repeat the
Windows compiler check" in tools/rust-qa/desktop-consumer/README.md.

For historical MSVC Notebook downloads use a separate restored tree with
the same authenticated downloads. Remain offline. Install the pinned
Linux Rust tools as described in docs/rust/notebook-downloads.md and
run from the project root in a disposable guest. The command creates
local GUI inputs and needs an empty GUI cache.

```bash
python3.13 -IB tools/rust-qa/prototype/offline/notebook_windows.py \
  --project "$PROJECT" "$work/downloads" "$work/third-party-notices.zip"
```

Compare this file with third-party-notices.zip inside the verified
standalone download. Check all remaining native inputs and access
separately. Start other trials in new trees.

## Microsoft import library sources

For independent acquisition from Git use windows/git_imports.py as in
docs/rust/recipient-inputs.md. It needs neither full upstream TAR.
Keep the downloaded libraries out of the regeneration guest.

For a separate operator comparison use the following procedure.
Follow docs/rust/regular-fixtures.md from the observer checkout with
the product commit available. Use windows/candidate_terms.py with
--import-sources and fresh private output paths. Preserve the two
Microsoft license texts. Rebuild the three GNU LLVM archives in a
second offline guest without the upstream binary libraries. Review the
host and downstream grants separately.

## Historical WiX source trial

Only for earlier WiX-built installers, restore the six files from the
project ZIP and an independently authenticated full Windows listing.
Follow "Check the retrieved installer sources" in
docs/rust/candidate-project-receipts.md. The acquisition plan omits
the edited WiX texts and build tools.

For the private 179-file SDK comparison see docs/rust/wix-candidate-rebuild.md
in the restored tree. Use the same revision, a fresh guest and the public
WiX text selection with the separate MIT text. Acquire the icon, packages
and authorized toolchains separately. The early project includes the
scripts but does not contain the WiX tree or grant Microsoft host rights.
Keep the source and build records separate from product installation tests.

In the local Windows x64 VM follow the native instructions in
docs/rust/wix-candidate-rebuild.md. Use --save-private only during
the unedited native build. Check the actual TAR and saved package
using wix_recipient_subset.py before binding. Use --match native
with the trusted revision, tree and project pack digest. Supply the
same pair, subset and original native report to --wix with --rebuild.
Retain the separate recipient.json and logs privately.

## What still needs to accompany a program

The pack includes the project tree, tracked test data, fonts, licenses
and scripts. No generated program ZIP, fetched archive or reconstructed
TAR is uploaded here. The plan alone cannot supply missing upstream
bytes. Verify authorized access to all corresponding modified sources,
target tools and libraries, build and installation scripts, relink
materials and notices before allowing any program downloads. The reduced
inputs still include import libraries and object code. Review those
separately. Do not redistribute an acquisition cache as a source offer.

For current builds keep the mixed x64 source kit, both original compiler
ZIPs, original receipts, matching payload and installer downloads.
Compare against the selected revision and authenticated producer records.
Follow tools/rust-qa/prototype/msi/linux/README.md for the clean build
and offline checks. Preserve the fresh compiler records separately.

## Historical WiX reconstruction

For earlier installers follow docs/rust/windows-project-recovery.md.
Obtain the first-parent build number from verified full history.
In a one-commit observer supply that number
to recipient_installer.py with --first-parent-count for the limited
x64 comparison. Authenticate it independently of both ZIPs. The full
import still needs the history. For a private WiX MSI use the observer's
authenticated projects.json or the separate installer-inputs.json
with --local-inputs and tools/rust-qa/prototype/msi/recipient_candidate.py
in a fresh one-commit checkout. See docs/rust/candidate-project-receipts.md
for commands. Preserve the mixed x64 kit separately.
The frozen procedures in docs/rust/windows-public-e2845a6c.md and
docs/rust/windows-installer-public-e2845a6c.md apply only to that
historical product. Record independently rebuilt and modified programs,
installation and access evidence separately for each delivery. This
check alone establishes neither a successful rebuild nor permission to
operate Microsoft tools or distribute WiX, Microsoft or project files.
