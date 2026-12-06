# Local Rust Flatpak on GNOME x64

The test bundle uses the shipping ID `io.github.voltkraft.immich-folder-watch`
and the `master` Flatpak branch. Use a fresh GNOME test account or VM with
Freedesktop Platform 26.08 (x86_64). Use a synthetic folder and a private
Immich server for transfers. The editor runs `/app/bin/immich-folder-watch`
and starts the worker beside it.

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
