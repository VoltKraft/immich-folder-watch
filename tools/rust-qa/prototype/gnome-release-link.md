# Open the project releases link on GNOME

[gnome_release_link.py](gnome_release_link.py) runs the unchanged
`d0e8d92e` or `bc7b7918` Linux x64 editor and worker on a private GNOME Wayland desktop.
Use the extracted release pair with its original `REVISION.txt` and
`compiler.json`. Both executable hashes must match the pinned build.
Use a new output directory for each attempt.

The host needs Bubblewrap with user namespaces, software Vulkan,
GNOME Shell, AT-SPI with PyGObject, PipeWire, WirePlumber and the
GStreamer PipeWire plugin, as in the [Quit trial](gnome_quit_check.md).

```sh
set -eu
p=artifacts/rust/prototype/d0e8d92e854256ad7416fcade700aa41049c9293/local-1217
python3 -B tools/rust-qa/prototype/test_gnome_release_link.py
python3 -B tools/rust-qa/prototype/gnome_release_link.py \
  --exe "$p/linux/immich-folder-watch-linux-x64/immich-folder-watch" \
  --output "$p/checks/gnome-release-link-01"
```

The launcher creates a synthetic home, empty English profile, private
session bus and a network namespace with only loopback. Only the editor
and its children get a search path containing the temporary `xdg-open`
receiver. It records process IDs and arguments in the synthetic home.
It never starts a browser or sends a request.

The trial maximizes the editor, opens **Settings** through AT-SPI and
locates the **Open project releases** link. It checks that no handoff
has occurred. Mutter must then report a primary button press and release
at the center of the link on the editor surface. The receiver must run
once with the editor as parent and the single argument
`https://github.com/VoltKraft/immich-folder-watch/releases`.
**Quit** must exit with status zero and preserve the configuration bytes.

`inputs.json` records the package, fixture and driver hashes.
`result.json` records the desktop, click, dispatch, exit and removal
of the private scratch directory. This covers dispatch of the offline
fallback URL. Online release selection, tag links and browser navigation
require separate evidence.
