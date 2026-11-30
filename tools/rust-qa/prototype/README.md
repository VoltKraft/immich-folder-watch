# Local x64 Linux prototype

From the repository root, select a commit containing the Rust worker and
desktop and build both executables in Cargo release mode.

```sh
revision=$(git rev-parse HEAD)
out="artifacts/rust/prototype/$revision/linux-x64"
python3 -B tools/rust-qa/prototype/build_linux.py "$revision" --ubuntu --output "$out"
```

The builder extracts a fresh `git archive` of the requested commit. It uses
the native compiler from `artifacts/rust/toolchain` and checks the host and
compiler identity against that commit. The required local inputs are the
[ordinary GUI sources, reviewed registry and fonts](../gui/flatpak-accessibility/README.md),
the [reviewed workspace directory source](../storage/README.md) and the
[Linux x64 notice archive](../../../docs/rust/rw02-combined-notices.md).
Both Cargo invocations use the frozen locks. The compiler receipt identifies
the source archive, dependency inputs, release profile, executable hashes and
modes. The archive includes this receipt, the commit, the instructions from
that commit and a checksum list.

The `--ubuntu` build reconstructs the Ubuntu 24.04.5 x64 native compiler
userspace from the local base image and its 108 original compiler packages
under `artifacts/rust/gui-noble-native`. It checks their SHA-256 values
and compiles offline with Bubblewrap. The host compiler option also works
by omitting `--ubuntu`. Each variant keeps separate desktop and worker
compiler caches because their reviewed source directories differ. Read
the archive's README for each executable's GLIBC imports and linked libraries.

To verify the archive and exercise the shipped pair on a private GNOME
Wayland session, use a new directory.

```sh
trial=$(mktemp -d)
tar -xzf "$out/immich-folder-watch-linux-x64.tar.gz" -C "$trial"
bin="$trial/immich-folder-watch-linux-x64"
(cd "$bin" && sha256sum -c SHA256SUMS)
python3 -B tools/rust-qa/prototype/gnome_desktop.py \
  --exe "$bin/immich-folder-watch" --output "$out/gnome" --check-autostart --check-chooser
```

The native harness uses GNOME Shell, PipeWire, WirePlumber, GStreamer, the
Mutter RemoteDesktop and ScreenCast interfaces, Python GObject bindings
with AT-SPI, and Pillow. It starts disposable services, profiles and local
HTTP peers. The JSON report records the hashes of the two tested executables.
The native chooser trial uses the GNOME FileChooser portal backend. It
selects a directory with spaces, checks the returned edit and saves it.
The scan completion notification is correlated to the running editor's
process ID on the private session bus.

The worker flow also exercises the upload inbox on native Windows and Linux.
It replaces a previously uploaded synthetic file with another of the same size
and modification time before reopening in `uploadNew` mode. The peer reads
the replacement bytes before the worker removes that file. An unrelated
pre-existing photo stays in the inbox.
