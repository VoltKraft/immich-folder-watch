# Replacing one Wayland dependency in the native Linux x64 build

The [archive replay](../../../../.github/workflows/rust-linux-archive-replay.yaml)
uses the [original input ZIP](../../../../docs/rust/candidate-e2845a6c.sha256) for `e2845a6c`. Its compiler receipt identifies the
native host. The standalone `relink.py` command requires an Ubuntu source kit
and its verified build directory. This replay uses the same protocol edit
and source checks with the candidate's own native build tools.

After rebuilding the ordinary portable archive and Flatpak, the workflow
opens a second networkless namespace. It mounts the project read-only and
gives Cargo a disposable copy of the desktop target directory. In a fresh
source tree it adds the `ifw_local_relink` request to a copy of the blur
protocol from `wayland-protocols-plasma 0.3.12`. Cargo must change only that
registry entry to a path dependency and compile the same set of units.

For a successful run, check the three pinned package hashes and the full
archived manifest in the job log. The local file
`relink.json` records the original and modified XML and editor hashes,
the unchanged worker hash, the compiled dependency and the marker offset
in the stripped x64 ELF. Both original programs must lack the marker.
Only the digest of this receipt appears in the job log. The workflow discards
all generated files without uploading them or running the modified editor.
This check measures relinking only. It makes no licensing determination.

Run the local workflow checks from the repository root with
`python3 -IB -m unittest discover -s tools/tests -p 'test_linux*replay.py'`.
They check the scripts and pins. The hosted run supplies the binary evidence.
