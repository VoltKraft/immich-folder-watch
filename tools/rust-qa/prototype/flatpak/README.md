# Private Rust Flatpak candidates

The test bundle uses the shipping ID `io.github.voltkraft.immich-folder-watch`
and the `master` Flatpak branch. Use a fresh GNOME test account or VM with
Freedesktop Platform 26.08 (x86_64). Use a synthetic folder and a private
Immich server for transfers. The editor runs `/app/bin/immich-folder-watch`
and starts the worker beside it.

## Native package builds

The [candidate workflow](../../../../.github/workflows/rust-candidate-linux.yaml)
builds x86_64 on Ubuntu 24.04 and experimental aarch64 on Ubuntu 24.04 ARM.
It runs when its workflow file changes on `rewrite/rust`. It has no publication
credentials. The unsigned candidate uses the shipping ID. **Use a disposable
account only.** ARM64 requires a successful package build. All installation,
desktop, migration and rollback checks below apply to x64.

Two separate x64 jobs download the same run's packages and use private
GNOME sessions and isolated Immich servers. The portable check covers
[setup through the chooser](../README.md#gnome-first-launch-with-immich-342).
The installed check verifies the signed Platform and GL extension on the
temporary runner, then uses the [single-folder trial](#exercise-an-installed-update).
Only the successful result JSON is retained from each desktop session.
Package builds, worker tests and these two desktop trials have separate
results. Still repeat the actual login, hardware, migration and rollback
steps on the local GNOME test system.

The [x64 replay](../../../../.github/workflows/rust-linux-candidate-replay.yaml)
rebuilds the previous control and the candidate on separate Ubuntu runners.
It pins both package revisions and their six SHA-256 values independently
of the revision that supplies the GNOME driver. Artifact names end in the
driver revision. When selecting a different package pair, update the two
revisions, digests and corresponding replay tests together. Compare
the candidate's three SHA-256 values with the ordinary run's portable
archive, Flatpak receipt and bundle before attributing the extra GNOME
results to that build. The replay checks retained history across update,
package rollback, repair of a portal folder grant and all three sync modes.
Run the [native checklist](../../../../docs/rust/candidate-checks.md#linux-x64-with-gnome)
with `--check-rollback --mode update` for the extra package switches.
The test restores the control commit on its private remote, reopens
the existing profile and uploads one new photo using the older version.
A normal update must then install the same candidate again. On both
switches it checks file identities, settings, mappings, account clock,
active editor and worker and the absence of repeated transfers.
Only the package changes. Both the local and remote originals must survive.
This covers two compatible Rust packages in an isolated installation.
The signed .NET handover below has different prerequisites.

Add `--check-trash-rollback` on a stock Documents portal without shared
file locking to test recovery after a mapping change. The installed
settings worker switches the blocked camera source to a direct grant.
The candidate must upload just that photo. With the watcher running,
the observer removes the synthetic photo created by the earlier version
and checks its Immich trash state. Both package switches must preserve
the exact tombstone, the other originals and their mappings. The trial
never restores an old database or empties the server trash.

The hosted jobs download the three pinned container images before the trials. The retry
delays for registry throttling total at most 150 seconds per image.
Desktop and worker failures stop their trial immediately.

Use a clean checkout at the candidate revision. Install the native tools
listed in the workflow, including the system Python GLib bindings. These
commands also work in a prepared checkout with the matching Rust toolchain.
Include `librsvg2-common` and the GdkPixbuf introspection package on Ubuntu
so Flatpak can validate the original scalable icon. The workflow loads the
SVG before compilation. Native builds remap the temporary project, registry
and target directory prefixes. The stripped ELF checks reject embedded
build paths. This leaves the isolated Ubuntu offline recipe unchanged.
The native release build records its staging name in the log. Cargo
includes the original remapping flags in code generation. For a repeat
use the same compiler, build inputs, checkout, temporary parent and target
paths. Set `--replay-stage` to the recorded basename. The candidate jobs
use the first eight commit digits as shown below. The builder refuses
pre-existing directories and links. Compare the archive and binaries
with a fresh build before claiming reproducibility.
For a fresh build, run `bash tools/rust-qa/install-toolchain.sh "$target"`
after setting `target` and before checking the compiler.

```sh
revision=$(git rev-parse HEAD)
arch=$(uname -m)
case "$arch" in
  x86_64) platform=linux-x64 ;;
  aarch64) platform=linux-arm64 ;;
  *) exit 1 ;;
esac
target="$arch-unknown-linux-gnu"
export PATH="$PWD/artifacts/rust/toolchain/bin:$PATH"
export CARGO_HOME="$PWD/artifacts/rust/cargo-home"
qa=tools/rust-qa
review=artifacts/rust/combined-profile/runs/candidate
out="artifacts/rust/candidate-$revision"
python3 -B "$qa/check-toolchain.py" "$target"
python3 -B "$qa/workspace_sources.py" "$target" --fetch > /dev/null
python3 -B -c 'import runpy; prepare = runpy.run_path("tools/codeql-rust/stage.py")["prepare_gui"]; prepare(True)'
python3 -B "$qa/native-notice-input.py" cache --fetch-missing
python3 -B "$qa/combined-profile/run.py" --output "$review"
python3 -B "$qa/prototype/build_linux.py" "$revision" --arch "$arch" \
  --replay-stage "ifw-prototype-build-$(printf '%.8s' "$revision")" \
  --notices "$review/inventory.json" --output "$out/portable"
archive="$out/portable/immich-folder-watch-$platform.tar.gz"
digest=$(sha256sum "$archive" | cut -d' ' -f1)
/usr/bin/python3 -B "$qa/prototype/flatpak/build.py" --arch "$arch" \
  --archive "$archive" --revision "$revision" --sha256 "$digest" \
  --notices "$review/inventory.json" --output "$out/flatpak"
```

Select fresh `review` and `out` directories. For offline use remove `--fetch`
and `--fetch-missing` and pass `False` to `prepare_gui`. Use a separate
native checkout for each architecture. Both package commands accept the
regenerated `inventory.json` with its adjacent target JSON. They verify the
source review and target graph against the selected commit, then reconstruct
the original notices and SPDX document from the actual compiler units. The
older x64 archive procedure below still accepts its pinned notice ZIP.

After uploading the Linux x64 package, the native runner extracts it and
checks the seven file hashes and source revision. It runs the extracted
worker against a disposable [Immich server](../immich_server.py) with
pinned images and an internal Docker network. In a second disposable
server it [withholds a successful upload reply](../accepted_upload.py)
or omits the returned ID. Verify a single original, its album, the retry
and the account clock before allowing inbox cleanup. Keep the separate
`rust-immich-linux-x64-` reports, including both profile comparisons. A successful package upload alone does
not verify transfers.

The [private jobs](../../../../docs/rust/candidate-access-e2845a6c.md#retention-for-new-candidate-runs)
request 14 days for inputs and JSON reports and 13 days for the
separate programs, including Job Notebook. Use a fresh run ID. Match the
architecture, full source revision and run ID. Verify each downloaded ZIP
against its Actions digest. Extract `rust-linux-inputs-…` first. It contains
`candidate/` with the native package versions, original inputs, project pack
and SHA-256 manifest. The source graph and reviewed inventory are under
`combined-profile/runs/candidate/`. Extract `rust-portable-…` into
`candidate/portable/` and `rust-flatpak-…` into `candidate/flatpak/` beside it.
Verify the hashes against the original job log and compare the revision in
`flatpak/build.json` with the intended commit. From `candidate/`, set
`revision` to that full commit and choose a new directory for the checkout.

```sh
sha256sum --check SHA256SUMS
git init --quiet --template= "$checkout"
printf '%s\n' "$revision" > "$checkout/.git/shallow"
git -C "$checkout" index-pack --stdin < project.pack
git -C "$checkout" checkout --quiet --detach "$revision"
tar -xf originals.tar -C "$checkout"
```

Use the matching [pinned compiler distribution](../../../../rust/toolchain-inputs.json)
and native build tools before repeating the offline steps. These host builds
record the native package set. For the separately qualified Ubuntu x64 compiler
and byte-for-byte reconstruction, see the [offline kit](../offline/README.md).

### Rebuild x64 from the archived candidate inputs

The [archive replay](../../../../.github/workflows/rust-linux-archive-replay.yaml)
starts in an empty workspace. It checks the [original source ZIP](https://github.com/VoltKraft/immich-folder-watch/actions/runs/50667456778/artifacts/17382729170)
for `e2845a6c` before restoring one Git commit and the archived inputs.
For the [earlier comparison](../../../../docs/rust/candidate-artifacts.md#linux-x64-archive-reconstruction)
use the workflow and input archive recorded at `97ef83ce`.
It ignores the previously generated dependency review. The only other
build prerequisites are the pinned Rust compiler and native Ubuntu tools.
With the network disconnected it reconstructs the source trees, graph
and notices before compiling, packaging and reimporting the Flatpak.

Compare the portable archive, Flatpak and receipt with the three
independently recorded digests and the full original manifest. The
workflow reports the comparison and discards the build directory without uploading artifacts. Identical
outputs alone do not prove that the two host package lists match. After
Actions retention expires, use the saved ZIP and the extraction commands
above. Keep the checkout and temporary paths identical for comparison.

### Restart the installed tray during an upload

Use the [isolated GNOME desktop](gnome_trial.py) with the original
Linux x64 bundle and its matching build receipt. Choose an unused
output directory. No host tray, personal profile or external Immich
server participates in this check.

```sh
umask 077
qa=tools/rust-qa/prototype/flatpak
python3 -B "$qa/gnome_trial.py" --mode installed-tray \
  --output "${results:?}/installed-tray" "${newer_bundle:?}"
```

The [observer](installed_tray.py) uses a synthetic user, a private
Wayland Shell and two successive StatusNotifierWatcher protocol peers.
The peers record registrations. They do not draw a panel. Confirm a
different watcher owner and the same editor connection while the
loopback server holds the first upload response. The closed editor must
stay hidden across the change. Use the exported DBusMenu to open it and
restart monitoring. The original worker must remain active until the
response is released. Check its replacement, the unchanged database
identity, one POST and one mapping. Relaunch the installed editor,
check one unchanged file and use the new menu's Quit action.

Run the [login cycle](login-guest/README.md), [portal refusals](installed-portal.md),
[notification action](installed-notification.md) and [journal and file
manager comparison](installed-logs/README.md) separately.

### Authorize an installed x64 successor

A new candidate initially supports a clean installation. The existing upgrade
helper only accepts specific verified bundles. Before the signed migration
trial, compare the reimported x86_64 `build.json` with the bundle bytes,
compiler receipt and expected sandbox permissions. Review `metadataSha256`
against the existing metadata pin. Keep earlier packages and add the verified
OSTree commit, bundle bytes, SHA-256 and both image digests to the
[initial successors](../../../../rust/apps/immich-folder-watch/src/flatpak_upgrade/linux.rs)
and [ordered writer updates](../../../../rust/apps/immich-folder-watch/src/flatpak_upgrade/writer_update.rs).
Extend the transition tests before building a separate helper from that
follow-up commit with the qualified Ubuntu x64 compiler.

For candidates with a reviewed helper baseline,
[helper_pins.py](helper_pins.py) repeats these checks and
writes a proposed diff for review. For `d0e8d92e` use the helper tree at
`dacaa2b7` and check the transition from `bc7b7918` as well as a first
installation from the signed desktop. The generator checks ancestry, the entire
helper directory and both source digests as a pair. Obtain the
receipt hash from the independently authenticated Actions ZIP. The
generator refuses a change to the original helper source or sandbox
policy. It only creates a new file at the requested output path.

For the successor to `e2845a6c`, check the two helper sources at
`43062a49`. Replaying the historical receipt must reproduce both
files exactly. The new proposal must preserve every earlier transition.
The [local replay](../../../../docs/rust/local-20c5c34d.md#signed-profile-handover)
uses a separate helper checkout. Keep its local pins out of the
product until the independent package check above passes.

```sh
python3 -B tools/rust-qa/prototype/flatpak/helper_pins.py \
  --revision "$full_revision" --receipt-sha256 "$receipt_sha256" \
  --archive "$portable_tar_gz" --bundle "$original_flatpak" \
  --notices "$review/inventory.json" --output "$proposed_patch"
git apply --check "$proposed_patch"
```

```sh
python3 -B tools/rust-qa/prototype/build_linux.py "$helper_revision" \
  --ubuntu --host-only --output "$helper_directory"
```

Use the new helper with the **original candidate bundle** in the
[signed two-package GNOME trial](../shipping-handover/README.md#update-the-installed-rust-profile-a-second-time).
Record both source revisions and digests, the refusal while the old watcher
runs, restart on the imported profile and the returning .NET transfer.
Keep this gate pending until the signed private-origin trial succeeds.

## Install in the test account

Open a terminal in the directory containing the bundle. Install the
bundle and launch the editor from the application menu or with Flatpak.

```sh
flatpak install --user --bundle ./immich-folder-watch.flatpak
flatpak run --user io.github.voltkraft.immich-folder-watch
```

In the editor, save the private Immich connection and a synthetic watched
folder. To update, use **Quit**, then run the following command from the
directory containing the newer bundle.

```sh
flatpak install --user --bundle --or-update ./immich-folder-watch.flatpak
```

Reopen the editor from the application menu. To remove the test application
and keep its settings and transfer history, use the ordinary uninstall command.

```sh
flatpak uninstall --user io.github.voltkraft.immich-folder-watch
```

If an ordinary bundle update was installed over the .NET Flatpak, open the editor to
see the existing profile path. Quit all sessions, use the uninstall
command above to retain your test data, then open the portable Rust
application and confirm **Import profile**. Keep the donor directory for
the [return to .NET](../../../../docs/rust/prototype.md#switch-from-the-installed-net-application).

## Switch from the shipping Flatpak in the test account

Start with the per-user .NET 3.0.4 installation and its synthetic test
profile. Use **Quit** in all its sessions. For the Rust Flatpak from
`170eb55a`, use the Linux x64 host helper from `2bcc140a`.
For `a9cc62d9`, use the helper from `5b3bf74e`. For
`6db0f777`, use the helper from `edf5c22e`. The private
signed origin must offer this exact build. For the earlier `d5d06cb0`
package, use the helper from `27b98e9c`. That helper also recognizes
`a75c82dc` for installations using that package.

```sh
./immich-folder-watch-flatpak-upgrade --prepare-profile-update --from-origin
./immich-folder-watch-flatpak-upgrade --park-profile
flatpak run --user io.github.voltkraft.immich-folder-watch
```

The first command verifies the package transaction and prints both YAML
paths. The second explicitly moves the original YAML to
`ifw-retired-config-v1` in its own directory. A directory now occupies
the old `config.yaml` name, so the former .NET desktop cannot save there.
The original SQLite database, media and relative folder paths retain
their locations. If a watched folder is outside the Flatpak's own data,
check that the test account has [granted access to that folder](#use-an-external-test-folder).
In the new editor, check the source and destination and
choose **Import profile**. An ordinary launch then opens the registered
writable copy. Its worker verifies the installed Flatpak commit and image
against the handover receipt each time it starts. For the next Rust version
use the [installed profile update](#update-the-installed-rust-app-with-its-imported-profile).

If the helper stops during the first command, rerun it in the same
account. It resumes the package selected for that profile. If the origin
has since advertised a different version, the original signed commit
must still be available. After the command succeeds, continue with
`--park-profile` and confirm the import in the editor.

To return with the latest transfers, prepare a return copy in Rust
Settings and keep the exported pair. Choose **Quit**. The first command
below explains which original will be restored. The second restores
the pre-import YAML and retains the Rust copy.

```sh
./immich-folder-watch-flatpak-upgrade --restore-parked-profile
./immich-folder-watch-flatpak-upgrade --restore-parked-profile --original-donor-keep-rust-copy
```

With both apps stopped, retain the original donor directory separately
and place the exported settings and database together at the .NET
profile location. Preserve any relative media or log directories at
their configured paths. Reopen the signed .NET application with that
pair to continue from the Rust transfer history. Restoring only the
pre-import YAML selects the original history.

## Update the installed Rust app with its imported profile

To update a registered profile from `a9cc62d9` to `170eb55a`, use the
Linux x64 host helper from `2bcc140a`. For `6db0f777` to `a9cc62d9`,
use the helper from `5b3bf74e`. For `d5d06cb0` to `6db0f777`, use the helper
from `edf5c22e`. For an update to `d5d06cb0`, use the helper from
`f7b404a9`. Quit the installed editor. When the same signed private
origin offers this update, run the following as the user who imported the
profile. The helper checks the installed editor, worker and origin before
authorizing the new worker to open the existing profile.

```sh
./immich-folder-watch-flatpak-upgrade --update-imported-profile --from-origin
flatpak run --user io.github.voltkraft.immich-folder-watch
```

The private GNOME Flatpak from `1311dc8c` records the profile selected in
Settings for GNOME's Background portal. The portal starts the installed
editor with `--portal-login`. The app retrieves the directory and, for an
imported profile, its registered selection token at startup. When upgrading
from an older per-profile confirmation, open the desired profile and choose
**Use this profile at login**. Other open profiles show their login setting
as off. Turning it off from an older window preserves the selected entry.

The `13e470e9` host helper accepts this Flatpak from an installation at
`a75c82dc` or `f0659bae` using the command below. If an earlier update
was interrupted, it verifies the signed intermediate commit and finishes
that transition before authorizing the latest package.
It can also resume when a signed intermediate release was installed between
the first attempt to update to this version and the retry.

To reproduce the update with two profiles, run the following on Linux x64.
Both commands require fresh output directories. The second uses a private
Immich server and invokes the login entry through GIO twice.

```sh
python3 -B tools/rust-qa/prototype/flatpak/gnome_trial.py \
  --mode login-control --output "$old_results" "$old_bundle"
python3 -B tools/rust-qa/prototype/flatpak/gnome_trial.py \
  --mode login-profiles --output "$new_results" "$old_bundle" "$new_bundle"
```

For the original private GNOME x64 update from `a75c82dc` to `f0659bae`, use the
host helper built from `3ec1f6a7`. Keep the registered profile, its donor
and the per-user Flatpak installation in their original locations. Once
the same signed test origin offers the next version, choose **Quit** in
the running editor and use the following command on the host.

```sh
./immich-folder-watch-flatpak-upgrade --update-imported-profile --from-origin
flatpak run --user io.github.voltkraft.immich-folder-watch
```

The helper checks the release offered by the original repository, the
installed binaries and the existing profile. It blocks the former worker
before asking Flatpak to replace the application. After the update, an
ordinary launch opens the same Rust profile with its current transfer
history. Keep the matching helper for a later return to .NET.

If the helper was interrupted, run the same command again. It checks which
package Flatpak installed before enabling its worker. An unfinished update
retains the profile and suspends transfers. Use this host command for
the package change when the imported profile is in use. The normal Flatpak
update command above applies to independent Rust profiles.

### Recover after Flatpak updated the application first

These commands apply to the private x64 packages above when regular Flatpak
updates have already installed `f0659bae` over `a75c82dc` and the profile
helper has never started that update. Quit Immich Folder Watch in each
session. Keep the existing per-user installation, registered Rust profile
and parked .NET donor. The same signed origin must retain the previous
commit and advertise the approved successor.

```sh
ref=app/io.github.voltkraft.immich-folder-watch/x86_64/master
flatpak --user info --show-origin "$ref"
flatpak --user info --show-commit "$ref"
flatpak --user update --no-deps --no-related \
  --commit=aa8a8822c5d41b043d263283965e183af92b96391ab67b91382fbbfffa14c7d7 "$ref"
./immich-folder-watch-flatpak-upgrade --update-imported-profile --from-origin
flatpak run --user "$ref"
```

The initial installed commit for this recovery is
`4719695a8c04b8c41d13a0cce4232c84b38983b4ade4a65c833709e846f61870`.
The explicit package rollback puts the authorized writer back in the
same installation. The helper can then verify the redeployed version,
record its actual deployment marker and update the existing profile.
If the signed earlier commit is unavailable, preserve the profile and
its donor until that package is available again.

To reproduce the native check, add `--recover-ordinary-update` to the
[two-package signed GNOME trial](../shipping-handover/README.md#update-the-installed-rust-profile-a-second-time).
The observer uses the regular Flatpak command to install the advertised
successor, checks the refused scan and host confirmation, redeploys the
earlier signed commit and repeats the protected update. The new Rust
desktop and returning .NET desktop each contribute one further original.

The December 7 run retained the registered profile and SQLite inodes
4205 and 4210. The earlier package's original deployment marker had
inode 3831. The authenticated rollback produced inode 5020, which the
host recorded when starting the protected update. The earlier worker
read two existing mappings with zero uploads. Four distinct originals
reached the private server across the full return to .NET.
The local receipt is
`artifacts/rust/prototype/f0659ba/checks/regular-update-rollback-1/result.json`
with SHA-256 `ae1369abc320302f2635870fb55d0f88bea1d06c8edcd5d259bf840410356bdd`.

### Recover after the helper recorded the previous deployment

The original `3ec1f6a7` helper can stop after recording the identity of
the installed Flatpak and before suspending transfers. A later regular
package update followed by a signed rollback can give the earlier
package a different deployment marker. The original helper then refuses
to continue. Keep the profile, its donor and the receipt in place. With
the signed earlier package installed and the same origin advertising the
successor, run `--update-imported-profile --from-origin` with the
`20e4581` host. It checks the signature on the earlier release before
replacing the unused receipt and retains that original receipt in
`unused-source-*.json`.

To exercise this case in the private GNOME trial, supply the corrected
host as `--profile-successor-updater` and add both
`--recover-ordinary-update` and `--interrupted-source-updater OLD_HOST`.
Use the archived `3ec1f6a7` executable for `OLD_HOST`. The observer stops
that process during its first origin check after writing and flushing the
source receipt. It verifies the absence of `returning.json`, performs the
ordinary update and signed rollback, then runs the original helper again.
A separate check temporarily removes the earlier commit's signature from
the private origin and verifies that the corrected host also refuses.
After the corrected helper updates the installation, the observer checks
the archived receipt's bytes and inode, the new deployment identity and
the same profile's transfer history through the return to .NET.

On December 7 the signed rollback changed the earlier package's deployment
inode from 3831 to 5089. The Ubuntu helper kept the original receipt at
inode 4878, and the registered profile and database kept inodes 4206 and
4211. The signed .NET desktop reopened all three existing mappings and
uploaded the fourth original once. The result is
`artifacts/rust/prototype/f0659ba/checks/interrupted-source-ubuntu-1/result.json`
with SHA-256 `34e9e659223b88725303d59ea450ad8fc5fb09262bf968a627bf3703c16610a3`.

## Use an external test folder

Select the folder in the editor's chooser. On a GNOME Documents portal
which supports shared file locks, the watcher can use the resulting grant.
If the activity log reports that the folder lacks shared file locks, quit
the app and grant this test account's Flatpak access to the specific folder.
For example, for an existing test folder in Pictures, run

```sh
flatpak override --user --filesystem="$HOME/Pictures/IFW-Test" io.github.voltkraft.immich-folder-watch
```

Reopen the editor. In **Folders**, select the existing source and check
**Edit folder path manually**. **Local folder** now shows the stored
Documents portal path. Replace it with the absolute path you granted, such
as `/home/alex/Pictures/IFW-Test`, and choose **Save and apply**. This
changes the path on that row and retains its mode, album and filters.
For a new source, type the granted path directly into **Local folder**.

If the chooser grant already works and the folder has synchronized photos,
you can keep the saved path when granting direct access. Changing the saved
path can repeat transfers for those photos. In the tested upload-all folder,
Immich received the photos again and returned their existing asset IDs.
In a named bidirectional folder, the worker fetched the existing originals
again. The files on disk and the Immich album kept their identities in both
trials. [Existing transfer history after a path change](#existing-transfer-history-after-a-path-change).

### A writer outside the Documents portal

For **Delete after upload**, a lease on the grant can miss a writer on
the original file. Keep cleanup off on these grants. To use local
cleanup, grant the specific host folder and select its direct path as
described above. Verify the local and server originals before changing
an existing source.

Run the [writer trial](portal_writer.py) in a fresh private GNOME
installation. Supply the verified x64 Flatpak and adjacent `build.json`,
a new evidence directory and the [reviewed private portal](../../../../docs/rust/rw02-portal-upstream.md#executed-build-and-fuse-evidence).
Each invocation creates its own home, installation, network namespace
and synthetic files. The temporary portal binding affects only that run.

```sh
set -eu
observer=tools/rust-qa/prototype/flatpak/gnome_trial.py
documents_binary=artifacts/rust/portal-reference-build/sdk-flock-03/build/document-portal/xdg-document-portal
python3 -B "$observer" --mode writer-cleanup --output "$results/stock" "$bundle"
python3 -B "$observer" --mode writer-cleanup --patched-documents "$documents_binary" \
  --output "$results/qualified" "$bundle"
```

Use `--mode writer-portal` for the provider comparison alone. It records
`writer.json` before, during and after a writable open of the host file.
The installed app must see the measured grant inode. A direct read lease
must fail while the writer is open. The result `host-writer-missed` means
the proxy still allowed a lease. A passed measurement establishes no
permission to remove the file. The ordinary repair trial also runs this
comparison.

In `writer-cleanup`, the installed worker contacts a synthetic loopback
peer. Require the stock portal's shared-lock refusal and an independent
upload. With the qualified portal require one verified upload, a visible
FUSE cleanup refusal, and the same mapping and account clock on restart.
The writer changes bytes without changing size and restores the original
timestamp. Check the original inode and retained edit after both refusals.
After disabling cleanup require immediate upload of the edit, both
originals on the peer, one current mapping and no further transfers.

For a development comparison add `--development-worker "$worker"`. The
test copies the read-only input into the disposable app data directory,
runs it with the installed permissions and records both worker hashes.
Use `--expect-stale-edit` only with the qualified portal to reproduce the
older worker's missed edit. That control requires one unchanged result
before advancing the timestamp and requiring the second upload.
For candidate evidence omit both options.

## Build from a portable archive

The local builder sets both the OSTree commit time and the unsigned bundle's
creation time to the Git commit time. It uses the system Python's GLib
bindings to read the OSTree superblock. Flatpak versions can emit the same shared resources and sockets in a different
order. The builder preserves the authorized lists in the order used by the
x64 upgrade helper. After import it checks the x64 metadata digest and
verifies the permissions and files on both architectures before making the
build directory available.
[OSTree static delta format](https://ostreedev.github.io/ostree/formats/).

To supply the installed package as well as the portable archive for an
offline rebuild, add `--flatpak "$bundle" "$bundle_sha256"` when
[assembling the Linux x64 source kit](../README.md). The kit checks the
original bundle against the portable programs, revision, compiler receipt
and license files. For an older bundle it also records its original creation
time. [Offline build instructions](../offline/README.md).

Use the [Linux portable build](../README.md) to produce an archive from
the desired Git revision. Supply the SHA-256 from the corresponding
package record and a fresh output directory.

```sh
python3 -B tools/rust-qa/prototype/flatpak/build.py \
  --archive "$archive" --revision "$revision" --sha256 "$expected_sha256" \
  --output "$output"
```

The build requires Git, Flatpak, OSTree and `desktop-file-validate`.
It creates `immich-folder-watch.flatpak`, a local OSTree repository and
`build.json`. The latter records the immutable commit, bundle checksum,
installed files and sandbox permissions after reimporting the bundle.

## Open the installed app from the GNOME grid and repair it

Use the x64 bundle, its adjacent `build.json` and the receipt digest
from the independently verified Actions archive. For the
[d0e8d92e package](../../../../docs/rust/candidate-artifacts.md#editor-disconnect-at-d0e8d92e)
run this from the repository root with a fresh results directory.

```sh
python3 -B tools/rust-qa/prototype/flatpak/gnome_trial.py \
  --mode menu-repair --output "$results/menu-repair" \
  --receipt-sha256 901894dee7d810ea50956e7ac067c9cad2e831df682a213dff36c8594f913686 \
  "$bundle"
```

The [observer](menu_repair.py) starts in the same disposable user,
Flatpak installation and private Immich fixture as the update test.
Its [test extension](menu_grid.js) runs only inside that GNOME Shell 51
session. It looks up the exported desktop file in the application
registry and calls the mapped grid icon's ordinary activation action.
The test hides the editor, invokes the same icon again and checks the
profile activation, reopened window and original editor and watcher PIDs.
It then quits, runs [Flatpak repair](https://docs.flatpak.org/en/latest/flatpak-command-reference.html#flatpak-repair)
with `--user` on the intact installation and repeats both activations.

Require the original deployment and images, one uploaded synthetic PNG,
one unchanged mapping and the same account clock. Compare the profile,
settings, database and photo identities and check the database bytes
across repair and uninstall. After removal, both the registry and the
grid must omit the app while the profile and photo remain. Inspect
`result.json` and, on a grid timeout, `last-grid.json`. This trial
does not click a pointer, sign out, test a damaged deployment or
modify the host's session or user installation.

The default trial requires live menu refresh in the same Shell process.
The `exportWatchErrno` field records whether a temporary inotify watch
could be registered on the private export directory before startup.
If the desktop account cannot register watches, keep the live result
and repeat the command with `--cold-menu` and another output directory.
This installs before starting GNOME and starts a second private Shell
on a new Wayland socket after uninstall. Compare `shellPid` and
`afterUninstallShellPid`. A successful `fresh-shell` result leaves
`liveMenuRefreshVerified` false. The two launches, repair, retained
data and absence of the removed app must pass in either mode.

For live refresh when the host has no watches left, use the
[isolated Fedora guest](menu-guest/README.md). Check the same Shell
before installation and after removal. Keep the two original readbacks
and both media checks with the result.

For an unavailable source, follow the [private mount comparison](mount-check/README.md).
It exercises native paths and explicit Documents grants with the
extracted application. Keep the installed sandbox results separate.

## Exercise an installed update

Use `--mode single-folder` for a normal candidate launch. The separate
`--mode denied` control reproduces the session bus refusal in the
original `bcd0876` bundle. It expects the old editor to exit with
`ServiceUnknown` within 20 seconds. An editor that stays open will
time out in that control. Use the ordinary launch and update trials
to verify its window, second activation, transfers and exit.

On the x64 GNOME QA host, use two bundles and their adjacent `build.json`
files. The harness starts a private GNOME Shell, session bus and Immich
server, installs both versions in sequence and checks the retained profile.
The isolated runtime uses the installed Freedesktop Platform and GL
extension. Use two builds of the installed editor (for example
`1311dc8c` and `1e88621d`). Both must advertise the Flatpak application
ID on Wayland. The historical control at `27f96a54` can also be used as
the predecessor and is checked against its original portable Wayland ID.
Select a fresh output directory for each run.

```sh
python3 -B tools/rust-qa/prototype/flatpak/gnome_trial.py \
  --mode update --output "$results/stock" "$older_bundle" "$newer_bundle"
```

For comparison with the reviewed lock-capable Documents portal, repeat with
`--patched-documents "$documents_binary"` and a new output directory.
The test binds that binary inside the private desktop namespace.
For the explicit single-directory grant, use

```sh
python3 -B tools/rust-qa/prototype/flatpak/gnome_trial.py \
  --mode single-folder --output "$results/direct" "$newer_bundle"
```

For an existing source saved through the chooser, run the archived
`6db0f777` bundle and the corrected bundle in separate fresh test accounts.

```sh
python3 -B tools/rust-qa/prototype/flatpak/gnome_trial.py \
  --mode repair-portal-control --output "$results/old-source" "$previous_bundle"
python3 -B tools/rust-qa/prototype/flatpak/gnome_trial.py \
  --mode repair-portal --output "$results/edited-source" "$corrected_bundle"
```

The stock Documents portal refuses the shared file lock. After granting
direct access to the single test directory, check the existing source in
**Folders**, its album and filters, the independent upload folder and
the originals returned by Immich after restart.

Add `--check-portal-undo` to the corrected run to focus the displayed
host path, switch to manual editing and type into the stored grant.
The private GNOME session delivers four Ctrl+Z presses. Each must
restore or retain the original grant before the path is replaced
and saved.

### Existing transfer history after a path change

Use the qualified lock-capable Documents portal to give a source real transfer
history before editing it. Run each mode in a fresh private GNOME installation.

```sh
for mode in uploadAll sync; do
  python3 -B tools/rust-qa/prototype/flatpak/gnome_trial.py \
    --mode repair-portal --check-portal-history "$mode" \
    --patched-documents "$documents_binary" \
    --output "$results/history-$mode" "$corrected_bundle"
done
```

Repeat both runs with `--interrupt-portal-save` and fresh output paths.
This variant uses the installed worker's Save command between desktop
sessions. First verify refusal of a trailing slash and a simultaneous
mode change, preserving the original YAML and history. Reserve the
SQLite writer with `BEGIN IMMEDIATE` so the change
cannot finish after the YAML exchange. Require the v3 receipt and the
original rows and account clock. Release the writer, keep the old folder
aside and create an empty one at its name. Reopening must refuse that
replacement and keep the receipt. Restore the original and reopen twice.
Compare every database field including row IDs, except the two source
columns that now have the direct path. Check for one new transfer in
each subsequent desktop session. Count original GETs as well as uploads.
Reusing a row cannot excuse a repeated download. In the ordinary runs, use **Save and
apply** in the running editor throughout.

The worker compares the raw `user.document-portal.host-path` value on
the opened grant to the selected absolute path. It keeps both directory
handles through the exchange. A backup copy of the receipt binds the
old and new configurations, target identity, database and mapping digest.
On a rollback database the plan also includes the pre-change page digest.
Run `cargo test --frozen -p ifw-persistence --test source_rebind` from
`rust/` for real process stops on either side of the first page write.
The installed writer contention trial and the SQLite subprocess test
exercise different interruption points.

In the installed `a9cc62d9` bundle with Immich 3.4.2, granting access while
keeping the saved path transferred only the newly added photo. After the path
edit, upload-all resent both existing photos and the named mirror fetched all
three existing originals. Each acquired a second active database row under
the direct path. The next launch transferred only its new photo. Both reports
record all four phases through `direct-reopened` and exit with a failed
`mappedPathRetained` check because the original rows still use the grant.
The reports are under `artifacts/rust/prototype/a9cc62d/checks/` in
`gnome-mapped-portal-uploadall` and `gnome-mapped-portal-sync`.

The corresponding signed .NET worker controls used two bind-mount paths for
the same directory and a local HTTP peer. They also recorded new rows under
the changed path and resent the existing upload-all photos. The .NET named
mirror made no additional original requests. These controls cover the worker's
path handling. The installed GNOME runs above also cover the chooser grant and
the editor's **Save and apply** action.
