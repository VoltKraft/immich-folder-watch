# Local Rust Flatpak on GNOME x64

The test bundle uses the shipping ID `io.github.voltkraft.immich-folder-watch`
and the `master` Flatpak branch. Use a fresh GNOME test account or VM with
Freedesktop Platform 26.08 (x86_64). Use a synthetic folder and a private
Immich server for transfers. The editor runs `/app/bin/immich-folder-watch`
and starts the worker beside it.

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

If this bundle was installed over the .NET Flatpak, open the editor to
see the existing profile path. Quit all sessions, use the uninstall
command above to retain your test data, then open the portable Rust
application and confirm **Import profile**. Keep the donor directory for
the [return to .NET](../../../../docs/rust/prototype.md#switch-from-the-installed-net-application).

## Use an external test folder

Select the folder in the editor's chooser. On a GNOME Documents portal
which supports shared file locks, the watcher can use the resulting grant.
If the activity log reports that the folder lacks shared file locks, quit
the app and grant this test account's Flatpak access to the specific folder.
For example, for an existing test folder in Pictures, run

```sh
flatpak override --user --filesystem="$HOME/Pictures/IFW-Test" io.github.voltkraft.immich-folder-watch
```

Reopen the editor. In **Folders**, enter that folder's absolute path as
text in **Local folder**, then choose **Save and apply**. The app can read
and write the granted directory. A neighboring directory stayed inaccessible
in the native trial.

## Build from a portable archive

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

## Exercise an installed update

On the x64 GNOME QA host, use two bundles and their adjacent `build.json`
files. The harness starts a private GNOME Shell, session bus and Immich
server, installs both versions in sequence and checks the retained profile.
The isolated runtime uses the installed Freedesktop Platform and GL
extension. Select a fresh output directory for each run.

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
